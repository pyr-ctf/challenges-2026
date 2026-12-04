#!/usr/bin/env python3
"""Reference solve for Fix The Flow: applies the fix through n8n's REST API (what the editor
does when you save + publish), then runs the audit and prints the flag.

    ./solve.py https://<token>.pyr-ctf.fr

The fix, node by node (all doable by hand in the editor):
  1. "Réception incident" (Webhook): Authentication = Header Auth, credential "Clé API agences".
  2. new IF node "Entrée valide ?" after it: site/severity allow-lists, summary a 1-500 char
     string, reporter absent or a string; false branch -> new "Répondre 400" node.
  3. "Créer le ticket" (Execute Command): free text is passed base64-encoded (`--b64`, see
     /opt/helpdesk/new-ticket), so nothing user-controlled is ever parsed by the shell; site and
     severity are already allow-listed.
  4. "Alerter l'astreinte": recipient hard-coded, `notify` ignored.
  5. "Répondre": only {status, ticket}.
Stdlib only.
"""
import http.cookiejar
import json
import re
import sys
import time
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else sys.exit(__doc__)
WF = "TrpIncidents0001"
CRED = {"httpHeaderAuth": {"id": "TrpCleAgences001", "name": "Clé API agences"}}
P = "$('Préparer le ticket').item.json"

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def req(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
                               headers={"Content-Type": "application/json", "browser-id": "solve"})
    with opener.open(r) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else None


# --- login with the credentials shown on the landing page
landing = opener.open(BASE + "/").read().decode()
email = re.search(r"Identifiant <code>([^<]+)</code>", landing).group(1)
password = re.search(r"mot de passe <code>([^<]+)</code>", landing).group(1)
req("POST", "/rest/login", {"emailOrLdapLoginId": email, "password": password})
wf = req("GET", f"/rest/workflows/{WF}")["data"]
nodes = {n["name"]: n for n in wf["nodes"]}

# 1. webhook authentication
hook = nodes["Réception incident"]
hook["parameters"]["authentication"] = "headerAuth"
hook["credentials"] = CRED

# 2. input validation
SITES = ["Tarbes", "Pau", "Lannemezan", "Foix", "Perpignan", "Bayonne"]
valid = (
    "={{ " + json.dumps(SITES) + ".includes($json.body.site)"
    " && ['P1','P2','P3','P4'].includes($json.body.severity)"
    " && typeof $json.body.summary === 'string'"
    " && $json.body.summary.length >= 1 && $json.body.summary.length <= 500"
    " && ($json.body.reporter === undefined || typeof $json.body.reporter === 'string') }}"
)
if_node = {
    "id": "if-valid", "name": "Entrée valide ?", "type": "n8n-nodes-base.if", "typeVersion": 2.2,
    "position": [120, 200],
    "parameters": {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "conditions": [{
                "id": "c1", "leftValue": valid, "rightValue": "",
                "operator": {"type": "boolean", "operation": "true", "singleValue": True},
            }],
            "combinator": "and",
        },
        "options": {},
    },
}
bad = {
    "id": "respond-400", "name": "Répondre 400", "type": "n8n-nodes-base.respondToWebhook",
    "typeVersion": 1.1, "position": [360, 320],
    "parameters": {"respondWith": "json", "responseBody": '={"status":"error","error":"requête invalide"}',
                   "options": {"responseCode": 400}},
}

# 3. no shell parsing of free text
nodes["Créer le ticket"]["parameters"]["command"] = (
    '=/opt/helpdesk/new-ticket --b64 "{{ $json.ticket }}" "{{ $json.body.site }}" '
    '"{{ $json.body.severity }}" "{{ $json.body.summary.base64Encode() }}" '
    '"{{ ($json.body.reporter || \'\').base64Encode() }}"'
)

# 4. fixed recipient
http_node = nodes["Alerter l'astreinte"]
http_node["parameters"]["jsonBody"] = http_node["parameters"]["jsonBody"].replace(
    f"{P}.body.notify || 'astreinte@transpyr.local'", "'astreinte@transpyr.local'")
assert "notify" not in http_node["parameters"]["jsonBody"]

# 5. minimal response
nodes["Répondre"]["parameters"]["responseBody"] = (
    f"={{{{ JSON.stringify({{ status: 'ok', ticket: {P}.ticket }}) }}}}")

wf["nodes"] = list(nodes.values()) + [if_node, bad]
conn = wf["connections"]
conn["Réception incident"] = {"main": [[{"node": "Entrée valide ?", "type": "main", "index": 0}]]}
conn["Entrée valide ?"] = {"main": [
    [{"node": "Préparer le ticket", "type": "main", "index": 0}],
    [{"node": "Répondre 400", "type": "main", "index": 0}],
]}

saved = req("PATCH", f"/rest/workflows/{WF}?forceSave=true",
            {"nodes": wf["nodes"], "connections": conn, "versionId": wf["versionId"]})["data"]
req("POST", f"/rest/workflows/{WF}/activate", {"versionId": saved["versionId"]})
print("[*] workflow fixed and published")
time.sleep(3)

# --- audit
opener.open(urllib.request.Request(BASE + "/status/run", data=b"", method="POST"))
for _ in range(60):
    time.sleep(2)
    st = json.loads(opener.open(BASE + "/status/api").read())
    if not st["running"] and st.get("results"):
        break
for k, v in st["results"].items():
    print(f"    {'OK ' if v['pass'] else 'KO '} {k}: {v['msg']}")
print("[+] flag:", st.get("flag"))
