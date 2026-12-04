#!/usr/bin/env python3
"""isard-bot: runs the CI of merge requests opened from forks *in the parent project*.

GitLab runs a fork's MR pipeline in the fork by default, where there is no runner here.
Maintainers can instead run it in the parent project (the "Run pipeline" button on the MR,
API POST /projects/:id/merge_requests/:iid/pipelines), which GitLab warns runs the fork's
code with the parent's CI resources. Isard Labs automated that click for every new commit.

Reads its token from /opt/litp/state/bot.json (root:isardbot 0640). Stdlib only.
"""
import json
import time
import urllib.error
import urllib.request

URL = "http://127.0.0.1/api/v4"
CONF = json.load(open("/opt/litp/state/bot.json"))
TOKEN = CONF["bot_token"]
PID = CONF["project_id"]
POLL = 10


def api(method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(URL + path, data=body, method=method, headers={
        "PRIVATE-TOKEN": TOKEN, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def handle(mr, done):
    iid, sha = mr["iid"], mr["sha"]
    if not sha or (iid, sha) in done:
        return
    pipelines = api("GET", f"/projects/{PID}/merge_requests/{iid}/pipelines")
    if any(p["sha"] == sha and p.get("project_id") == PID for p in pipelines):
        done.add((iid, sha))
        return
    p = api("POST", f"/projects/{PID}/merge_requests/{iid}/pipelines")
    done.add((iid, sha))
    api("POST", f"/projects/{PID}/merge_requests/{iid}/notes", {"body": (
        f"🤖 Merci pour la contribution ! Pipeline lancé dans `isard/isard-ui` pour "
        f"`{sha[:8]}` : {p.get('web_url', '')}\n\n"
        "_(isard-bot lance automatiquement la CI des MR venant de forks dans le projet "
        "principal, pour profiter de nos runners et du cache.)_")})
    print(f"MR !{iid} {sha[:8]} -> pipeline {p.get('id')}", flush=True)


def main():
    done = set()
    while True:
        try:
            mrs = api("GET", f"/projects/{PID}/merge_requests?state=opened&per_page=100")
            for mr in mrs:
                if mr["source_project_id"] != PID:
                    try:
                        handle(mr, done)
                    except urllib.error.HTTPError as e:
                        print(f"MR !{mr['iid']}: {e.code} {e.read()[:200]!r}", flush=True)
                        done.add((mr["iid"], mr["sha"]))
        except Exception as e:  # GitLab still booting, restarting, ...
            print(f"poll failed: {e}", flush=True)
        time.sleep(POLL)


if __name__ == "__main__":
    main()
