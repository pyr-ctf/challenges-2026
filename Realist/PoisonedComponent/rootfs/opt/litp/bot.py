#!/usr/bin/env python3
"""isard-bot for PoisonedComponent.

For both projects, runs the pipeline of a fork's merge request *in the parent project* (forks
have no runner here; this is the "Run pipeline" maintainer action, which runs the fork's code
with the parent's CI). For `ci-components` it additionally:
  - **auto-merges** the MR once that parent pipeline succeeds (Isard's stated policy), and
  - cuts a **new catalog release** (`1.3.N+1`) from `main` whenever `main` has advanced past
    the latest release — which consumers following `@~latest` then resolve to.

Reads its token/ids from /opt/litp/state/bot.json. Stdlib only.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1/api/v4"
CONF = json.load(open("/opt/litp/state/bot.json"))
TOKEN = CONF["bot_token"]
UI_PID = CONF["isard_ui_pid"]
COMP_PID = CONF["components_pid"]
POLL = 10


def api(method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body, method=method, headers={
        "PRIVATE-TOKEN": TOKEN, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def fork_mrs(pid):
    mrs = api("GET", f"/projects/{pid}/merge_requests?state=opened&per_page=100") or []
    return [m for m in mrs if m.get("source_project_id") not in (None, pid) and m.get("sha")]


def run_in_parent(pid, mr, launched):
    """Launch the MR's pipeline in the parent once per (iid, sha); return its pipeline id
    (from this run or an earlier one), or None."""
    key = (pid, mr["iid"], mr["sha"])
    if key in launched:
        return launched[key]
    existing = api("GET", f"/projects/{pid}/merge_requests/{mr['iid']}/pipelines") or []
    mine = next((p for p in existing if p["sha"] == mr["sha"] and p.get("project_id") == pid), None)
    if mine is None:
        p = api("POST", f"/projects/{pid}/merge_requests/{mr['iid']}/pipelines")
        api("POST", f"/projects/{pid}/merge_requests/{mr['iid']}/notes", {"body": (
            f"🤖 Merci pour la contribution ! Pipeline lancé dans le projet principal pour "
            f"`{mr['sha'][:8]}` : {p.get('web_url', '')}\n\n"
            "_(isard-bot lance la CI des MR de forks sur nos runners.)_")})
        print(f"MR !{mr['iid']} {mr['sha'][:8]} -> pipeline {p.get('id')} (pid {pid})", flush=True)
        mine = p
    launched[key] = mine["id"]
    return mine["id"]


def auto_merge(mr, pipeline_id, merged):
    """Merge a ci-components fork MR once its parent pipeline has succeeded."""
    iid = mr["iid"]
    if iid in merged:
        return
    p = api("GET", f"/projects/{COMP_PID}/pipelines/{pipeline_id}")
    status = (p or {}).get("status")
    if status != "success":
        return  # pending/running/failed -> do not merge
    try:
        api("PUT", f"/projects/{COMP_PID}/merge_requests/{iid}/merge", {"squash": False})
        merged.add(iid)
        print(f"MR !{iid} merged (pipeline {pipeline_id} green)", flush=True)
    except urllib.error.HTTPError as e:
        # already merged / not mergeable yet; retry next loop unless it's gone
        print(f"MR !{iid} merge: {e.code} {e.read()[:200]!r}", flush=True)
        if e.code == 405:  # not allowed (e.g. already merged/closed)
            merged.add(iid)


def tag_commit(tag):
    t = api("GET", f"/projects/{COMP_PID}/repository/tags/{urllib.parse.quote(tag, safe='')}")
    return (t or {}).get("commit", {}).get("id")


def next_version(tag):
    parts = tag.split(".")
    try:
        parts[-1] = str(int(parts[-1]) + 1)
        return ".".join(parts)
    except ValueError:
        return None


def cut_release_if_needed():
    """If main has advanced past the newest release, cut the next patch release from main."""
    rels = api("GET", f"/projects/{COMP_PID}/releases?order_by=released_at&sort=desc&per_page=100") or []
    if not rels:
        return
    latest_tag = rels[0]["tag_name"]           # releases are newest-first
    rel_sha = tag_commit(latest_tag)
    branch = api("GET", f"/projects/{COMP_PID}/repository/branches/main")
    head = (branch or {}).get("commit", {}).get("id")
    if not head or head == rel_sha:
        return
    newv = next_version(latest_tag)
    if not newv:
        return
    api("POST", f"/projects/{COMP_PID}/releases", {
        "name": f"release-npm {newv}", "tag_name": newv, "ref": "main",
        "description": f"release-npm {newv}"})
    print(f"cut release {newv} from main {head[:8]}", flush=True)


def main():
    launched = {}   # (pid, iid, sha) -> pipeline id
    merged = set()  # ci-components MR iids already merged
    while True:
        try:
            for mr in fork_mrs(UI_PID):            # isard-ui: run only, no merge
                run_in_parent(UI_PID, mr, launched)
            for mr in fork_mrs(COMP_PID):          # ci-components: run + auto-merge
                pid = run_in_parent(COMP_PID, mr, launched)
                if pid:
                    auto_merge(mr, pid, merged)
            cut_release_if_needed()
        except Exception as e:                     # GitLab restarting, transient API errors
            print(f"poll failed: {e}", flush=True)
        time.sleep(POLL)


if __name__ == "__main__":
    main()
