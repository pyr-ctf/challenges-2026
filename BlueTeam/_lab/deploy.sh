#!/bin/bash
# Deploy and/or provision a BlueTeam lab on the Ludus range owned by $LUDUS_API_KEY.
#
#   LUDUS_API_KEY=... ./deploy.sh [-d|-a]
#     (no flag)  deploy the range, snapshot it, then provision it
#     -d         deploy + snapshot only
#     -a         provision only (range already deployed)
#   LAB=EISTI by default. The machine running this needs a route to 10.<range>.0.0/16
#   (Ludus WireGuard) and local ansible + pywinrm.
#
#   START_AT=<playbook.yml> with -a resumes provisioning at that playbook.
# Safety: refuses to touch the PYRCTF event range unless ALLOW_EVENT_RANGE=1.
set -uo pipefail
cd "$(dirname "$0")"

LAB="${LAB:-EISTI}"
SKIP_DEPLOY=false
SKIP_PROVISIONNING=false
DEPLOY_TIMEOUT_MIN="${DEPLOY_TIMEOUT_MIN:-180}"

case "${1:-}" in
    -a) SKIP_DEPLOY=true ;;
    -d) SKIP_PROVISIONNING=true ;;
    "") ;;
    *)  echo "usage: $0 [-d|-a]"; exit 1 ;;
esac

[ -d "$LAB" ] || { echo "Lab directory '$LAB' does not exist."; exit 1; }
: "${LUDUS_API_KEY:?export LUDUS_API_KEY (the Ludus user whose range to use)}"

RANGE_JSON=$(ludus range list --json) || { echo "ludus range list failed"; exit 1; }
RANGE_ID=$(jq -r '.rangeID' <<<"$RANGE_JSON")
RANGENUMBER=$(jq -r '.rangeNumber' <<<"$RANGE_JSON")
if [ -z "$RANGENUMBER" ] || [ "$RANGENUMBER" = "null" ]; then
    echo "Could not read the range number from ludus range list."; exit 1
fi
if [ "$RANGE_ID" = "PYRCTF" ] && [ "${ALLOW_EVENT_RANGE:-0}" != "1" ]; then
    echo "Refusing: this key targets the PYRCTF event range. Set ALLOW_EVENT_RANGE=1 if intended."
    exit 1
fi
echo "[+] Lab $LAB -> range $RANGE_ID (10.$RANGENUMBER.0.0/16)"

LUDUS_DIR="$LAB/ad/$LAB/providers/ludus"

if [ "$SKIP_DEPLOY" = false ]; then
    # Fill the SOC admin password placeholders from .env.blueteam_admin (copy .env.blueteam_admin.example).
    SOC_ADMIN_ENV="$(pwd)/.env.blueteam_admin"
    [ -f "$SOC_ADMIN_ENV" ] || { echo "Missing $SOC_ADMIN_ENV (SOC admin passwords)."; exit 1; }
    RENDERED_CONFIG=$(mktemp) && chmod 600 "$RENDERED_CONFIG"
    trap 'rm -f "$RENDERED_CONFIG"' EXIT
    python3 -I - "$SOC_ADMIN_ENV" "$LUDUS_DIR/config.yml" > "$RENDERED_CONFIG" <<'PY' || exit 1
import re, sys
env = dict(l.split("=", 1) for l in open(sys.argv[1]).read().splitlines()
           if l.strip() and not l.lstrip().startswith("#"))
out = re.sub(r"__([A-Z_]+)__", lambda m: env[m.group(1)], open(sys.argv[2]).read())
sys.stdout.write(out)
PY
    ludus range config set -f "$RENDERED_CONFIG" || exit 1
    rm -f "$RENDERED_CONFIG"
    ludus range deploy || exit 1

    deadline=$(( $(date +%s) + DEPLOY_TIMEOUT_MIN * 60 ))
    while :; do
        sleep 30   # first: the state can lag a few seconds behind "deploy started"
        state=$(ludus range list --json | jq -r '.rangeState')
        case "$state" in
            SUCCESS) break ;;
            ERROR|ABORTED)
                echo "[!] Range deploy ended in state $state. See: ludus range logs"; exit 1 ;;
        esac
        [ "$(date +%s)" -lt "$deadline" ] || { echo "[!] Deploy still $state after ${DEPLOY_TIMEOUT_MIN} min"; exit 1; }
        echo "    range state: $state ..."
    done

    # --noRAM: RAM-inclusive snapshots froze the big range VMs
    ludus snapshot create before-ansible-run --noRAM -d "$LAB - before ansible run" || echo "[-] snapshot failed (continuing)"
else
    echo "[+] Deployment phase skipped."
fi

if [ "$SKIP_PROVISIONNING" = true ]; then
    echo "[+] Provisioning phase skipped."
    exit 0
fi

# Render the range number into a temporary inventory; never edit the tracked one.
INVENTORY=$(mktemp --suffix=.ini)
trap 'rm -f "$INVENTORY"' EXIT
sed "s/RANGENUMBER/$RANGENUMBER/g" "$LUDUS_DIR/inventory.yml" > "$INVENTORY"

cd "$LAB/ansible/"
export ANSIBLE_COMMAND="ansible-playbook -i ../ad/$LAB/data/inventory -i $INVENTORY"
export LAB
bash ../scripts/provisionning.sh || exit 1

echo "[+] Deployment and provisioning completed for lab $LAB, range $RANGE_ID ($RANGENUMBER)"
