#!/usr/bin/env python3
"""Seed the Isard Labs GitLab instance (run once, at image build time).

Needs: GITLAB_URL, ROOT_TOKEN (admin PAT), FLAG, REPO_DIR, OUT (json written with the
runner and bot tokens, root-only). Stdlib only: runs on GitLab's embedded python3.
"""
import datetime
import json
import os
import secrets
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

URL = os.environ["GITLAB_URL"].rstrip("/")
API = URL + "/api/v4"
ROOT = os.environ["ROOT_TOKEN"]
FLAG = os.environ["FLAG"]
REPO_DIR = os.environ["REPO_DIR"]
OUT = os.environ["OUT"]


def api(method, path, data=None, token=ROOT, sudo=None, ok=(200, 201, 204)):
    body = None
    headers = {"PRIVATE-TOKEN": token}
    if sudo:
        headers["Sudo"] = sudo
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")
        if e.code in ok:
            return None
        sys.exit(f"{method} {path} -> {e.code}: {msg}")


def flag_inner(flag):
    if flag.startswith("pyr-ctf{") and flag.endswith("}"):
        return flag[len("pyr-ctf{"):-1]
    return flag


def q(s):
    return urllib.parse.quote(s, safe="")


def main():
    # --- instance settings: open sign-up, no approval/confirmation, no instance runners
    api("PUT", "/application/settings", {
        "signup_enabled": True,
        # English UI by default (see gitlab.rb's Accept-Language override).
        "default_preferred_language": "en",
        "require_admin_approval_after_user_signup": False,
        "email_confirmation_setting": "off",
        "shared_runners_enabled": False,
        "auto_devops_enabled": False,
        "usage_ping_enabled": False,
        "version_check_enabled": False,
        "default_project_visibility": "public",
        "user_default_external": False,
        "gravatar_enabled": False,
    })

    # --- people
    users = {}
    for username, name in [("isard-bot", "Isard Bot"), ("marion.d", "Marion Duclos"),
                           ("thibault.c", "Thibault Carrère")]:
        u = api("POST", "/users", {
            "username": username, "name": name,
            "email": f"{username.replace('.', '')}@isard.local",
            "password": secrets.token_urlsafe(24),
            "skip_confirmation": True,
        })
        users[username] = u

    bot_pat = api("POST", f"/users/{users['isard-bot']['id']}/personal_access_tokens", {
        "name": "ci-for-forks", "scopes": ["api"],
        "expires_at": (datetime.date.today() + datetime.timedelta(days=360)).isoformat(),
    })["token"]

    # --- group + project
    group = api("POST", "/groups", {"name": "Isard Labs", "path": "isard", "visibility": "public",
                                    "description": "Composants UI open source, made in Pyrénées."})
    project = api("POST", "/projects", {
        "name": "isard-ui", "path": "isard-ui", "namespace_id": group["id"],
        "visibility": "public",
        "description": "La bibliothèque de composants UI d'Isard Labs. Contributions bienvenues !",
        "initialize_with_readme": False,
        "shared_runners_enabled": False,
        "public_jobs": True,
        "builds_access_level": "enabled",
        "forking_access_level": "enabled",
        "merge_requests_access_level": "enabled",
        "issues_access_level": "enabled",
        "wiki_access_level": "disabled",
        "container_registry_access_level": "disabled",
        "packages_enabled": False,
        "auto_devops_enabled": False,
    })
    pid = project["id"]
    # The misconfiguration: one cache for protected and unprotected refs (GitLab's default
    # since 15.0 keeps them separate). Ignored by POST /projects, hence the PUT.
    api("PUT", f"/projects/{pid}", {"ci_separated_caches": False})
    api("POST", f"/groups/{group['id']}/members",
        {"user_id": users["isard-bot"]["id"], "access_level": 40})
    for dev in ("marion.d", "thibault.c"):
        api("POST", f"/groups/{group['id']}/members",
            {"user_id": users[dev]["id"], "access_level": 40})

    # --- push the repository (history authored by the two devs)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["cp", "-a", REPO_DIR + "/.", tmp], check=True)
        env = dict(os.environ, GIT_AUTHOR_NAME="Marion Duclos",
                   GIT_AUTHOR_EMAIL="mariond@isard.local",
                   GIT_COMMITTER_NAME="Marion Duclos", GIT_COMMITTER_EMAIL="mariond@isard.local",
                   GIT_AUTHOR_DATE="2026-09-14T10:12:00+02:00",
                   GIT_COMMITTER_DATE="2026-09-14T10:12:00+02:00")
        git = lambda *a: subprocess.run(["git", "-C", tmp, *a], check=True, env=env,
                                        stdout=subprocess.DEVNULL)
        git("init", "-q", "-b", "main")
        git("add", "-A")
        git("commit", "-q", "-m", "isard-ui 2.4 : boutons, toolchain, CI")
        remote = URL.replace("://", f"://root:{ROOT}@") + "/isard/isard-ui.git"
        git("push", "-q", remote, "main")

    api("PUT", f"/projects/{pid}", {"default_branch": "main"})

    # --- the secret: protected (main only) + masked
    api("POST", f"/projects/{pid}/variables", {
        # Masked variables refuse "{}": store the inside of pyr-ctf{...} only.
        "key": "NPM_TOKEN", "value": flag_inner(FLAG), "protected": True, "masked": True,
        "description": "Jeton de publication npm.isard.local (release uniquement)",
    })

    # --- one project runner (shell executor), runs every ref incl. protected main.
    # access_level "not_protected" = runs jobs for all refs (the name only means it is
    # not *restricted* to protected refs).
    runner = api("POST", "/user/runners", {
        "runner_type": "project_type", "project_id": pid, "description": "isard-ci-1",
        "run_untagged": True, "tag_list": "shell,linux", "access_level": "not_protected",
        "locked": True,
    })

    # --- daily release... every 2 minutes, so the player doesn't wait a day
    api("POST", f"/projects/{pid}/pipeline_schedules", {
        "description": "release nocturne", "ref": "main", "cron": "*/2 * * * *",
        "cron_timezone": "Europe/Paris", "active": True,
    }, sudo="isard-bot")

    with open(os.open(OUT, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({"project_id": pid, "bot_token": bot_pat,
                   "runner_token": runner["token"]}, f)
    print(f"seeded project {pid}")


if __name__ == "__main__":
    main()
