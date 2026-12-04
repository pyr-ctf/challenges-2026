#!/usr/bin/env python3
"""Seed the Isard Labs GitLab instance for PoisonedComponent (run once, at first boot).

Two projects in group `isard`:
  - `isard-ui`      : the consumer. Scheduled, protected release pipeline on main includes the
                      shared component release-npm@~latest and carries the protected+masked
                      NPM_TOKEN (= the flag).
  - `ci-components` : a CI/CD Catalog resource shipping the `release-npm` component, with two
                      legit releases 1.3.0 / 1.3.1. Open to fork MRs; isard-bot runs them in
                      the parent and auto-merges green ones (bot.py), then cuts a new catalog
                      release from main — which @~latest then resolves to.

Needs env: GITLAB_URL, ROOT_TOKEN (admin PAT), FLAG, REPO_DIR (isard-ui), REPO_COMPONENTS_DIR
(ci-components), OUT (json with bot/runner tokens + project ids, root-only).
Stdlib only: runs on GitLab's embedded python3.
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
REPO_COMPONENTS_DIR = os.environ["REPO_COMPONENTS_DIR"]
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


def graphql(query, variables, fatal=True):
    """POST a GraphQL query (used for the CI/CD Catalog toggle, no stable REST in CE 19.5).
    Fatal by default: without the catalog resource @~latest never resolves and the
    instance is unsolvable, so it must surface as SEED FAILED."""
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(URL + "/api/graphql", data=body, method="POST",
                                 headers={"PRIVATE-TOKEN": ROOT, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            out = json.loads(r.read())
    except urllib.error.HTTPError as e:
        out = {"_http_error": e.code, "_body": e.read().decode(errors="replace")}
    if not isinstance(out, dict):
        out = {"_bad": out}
    top_errors = out.get("errors")
    mutation = (out.get("data") or {}).get("catalogResourcesCreate") or {}
    mutation_errors = mutation.get("errors")
    if top_errors or mutation_errors or "_http_error" in out or "_bad" in out:
        print(f"[seed] graphql issue: {out}", flush=True)
        if fatal:
            sys.exit(f"graphql failed: {out}")
    return out


def flag_inner(flag):
    if flag.startswith("pyr-ctf{") and flag.endswith("}"):
        return flag[len("pyr-ctf{"):-1]
    return flag


def push_repo(repo_dir, project_path, subject, when="2026-09-14T10:12:00+02:00"):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["cp", "-a", repo_dir + "/.", tmp], check=True)
        env = dict(os.environ, GIT_AUTHOR_NAME="Marion Duclos",
                   GIT_AUTHOR_EMAIL="mariond@isard.local",
                   GIT_COMMITTER_NAME="Marion Duclos", GIT_COMMITTER_EMAIL="mariond@isard.local",
                   GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
        git = lambda *a: subprocess.run(["git", "-C", tmp, *a], check=True, env=env,
                                        stdout=subprocess.DEVNULL)
        git("init", "-q", "-b", "main")
        git("add", "-A")
        git("commit", "-q", "-m", subject)
        remote = URL.replace("://", f"://root:{ROOT}@") + f"/{project_path}.git"
        git("push", "-q", remote, "main")


def main():
    # --- instance settings: open sign-up, no approval/confirmation, no instance runners
    api("PUT", "/application/settings", {
        "signup_enabled": True,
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
        "name": "ci-and-release", "scopes": ["api"],
        "expires_at": (datetime.date.today() + datetime.timedelta(days=360)).isoformat(),
    })["token"]

    # --- group + members
    group = api("POST", "/groups", {"name": "Isard Labs", "path": "isard", "visibility": "public",
                                    "description": "Composants UI open source, made in Pyrénées."})
    for member in ("isard-bot", "marion.d", "thibault.c"):
        api("POST", f"/groups/{group['id']}/members",
            {"user_id": users[member]["id"], "access_level": 40})

    common = {
        "namespace_id": group["id"], "visibility": "public", "initialize_with_readme": False,
        "shared_runners_enabled": False, "public_jobs": True, "builds_access_level": "enabled",
        "forking_access_level": "enabled", "merge_requests_access_level": "enabled",
        "issues_access_level": "enabled", "wiki_access_level": "disabled",
        "container_registry_access_level": "disabled", "packages_enabled": False,
        "auto_devops_enabled": False,
    }
    isard_ui = api("POST", "/projects", dict(common, name="isard-ui", path="isard-ui",
        description="La bibliothèque de composants UI d'Isard Labs. Contributions bienvenues !"))
    components = api("POST", "/projects", dict(common, name="ci-components", path="ci-components",
        description="Composants CI/CD réutilisables d'Isard Labs (catalogue)."))
    ui_pid, comp_pid = isard_ui["id"], components["id"]

    # --- ci-components first: push it, publish it to the CI/CD Catalog and cut two legit
    # releases BEFORE isard-ui is pushed — otherwise isard-ui's first push pipeline fails with
    # "Component ...release-npm@~latest - content not found" (red pipeline on main).
    # Validated on CE 19.5 (2026-11-21): catalogResourcesCreate enables the resource, and
    # API-created releases are ingested as catalog versions that @~latest resolves to.
    push_repo(REPO_COMPONENTS_DIR, "isard/ci-components", "ci-components : release-npm 1.3")
    api("PUT", f"/projects/{comp_pid}", {"default_branch": "main"})
    graphql("mutation($p: ID!) { catalogResourcesCreate(input: { projectPath: $p }) { errors } }",
            {"p": "isard/ci-components"})
    for version in ("1.3.0", "1.3.1"):
        api("POST", f"/projects/{comp_pid}/releases", {
            "name": f"release-npm {version}", "tag_name": version, "ref": "main",
            "description": f"release-npm {version}",
        })

    # --- then the consumer (history authored by the devs)
    push_repo(REPO_DIR, "isard/isard-ui", "isard-ui 2.4 : boutons, toolchain, CI")
    api("PUT", f"/projects/{ui_pid}", {"default_branch": "main"})

    # --- the secret: protected (main only) + masked, on the CONSUMER only.
    api("POST", f"/projects/{ui_pid}/variables", {
        # Masked variables refuse "{}": store the inside of pyr-ctf{...} only.
        "key": "NPM_TOKEN", "value": flag_inner(FLAG), "protected": True, "masked": True,
        "description": "Jeton de publication npm.isard.local (release uniquement)",
    })

    # --- one group runner (shell executor), runs every ref of every project in the group.
    runner = api("POST", "/user/runners", {
        "runner_type": "group_type", "group_id": group["id"], "description": "isard-ci-1",
        "run_untagged": True, "tag_list": "shell,linux", "access_level": "not_protected",
        "locked": True,
    })

    # --- isard-ui: the scheduled release pipeline on main (every 2 min, owned by isard-bot so
    # it runs on the protected branch with NPM_TOKEN). ci-components releases are cut by bot.py.
    api("POST", f"/projects/{ui_pid}/pipeline_schedules", {
        "description": "release nocturne", "ref": "main", "cron": "*/2 * * * *",
        "cron_timezone": "Europe/Paris", "active": True,
    }, sudo="isard-bot")

    with open(os.open(OUT, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({"isard_ui_pid": ui_pid, "components_pid": comp_pid,
                   "bot_token": bot_pat, "runner_token": runner["token"]}, f)
    print(f"seeded isard-ui={ui_pid} ci-components={comp_pid}")


if __name__ == "__main__":
    main()
