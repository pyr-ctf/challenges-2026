#!/bin/sh
# FixTheFlow container entrypoint (root under tini).
#
# Privilege split — the player gets the n8n editor WITH Execute Command, i.e. a shell as `node`:
#   - n8n, Mailpit, Caddy run as `node` and never see the flag (FLAG is unset before any of
#     them starts; PID 1's /proc/1/environ is root-only);
#   - the checker runs as `checker`; the flag and its code are root:checker 0400/0750.
# First boot: per-instance API key + editor password, seed + publish the vulnerable workflow.
set -u
FTF=/opt/fixtheflow
N8N_DIR=/home/node/.n8n
MARKER="$N8N_DIR/.fixtheflow-seeded"
F="${FLAG:-$(cat "$FTF/flag.txt")}"
unset FLAG

# BusyBox su (the image's setpriv can't switch uid): -p keeps the environment (n8n config).
run_as() { u=$1; shift; HOME=/home/$u su -p -s /bin/sh -c 'exec "$@"' -- "$u" run_as "$@"; }
rand() { node -e "console.log(require('crypto').randomBytes($1).toString('hex'))"; }

# --- checker secrets (only the checker can read them)
printf '%s\n' "$F" > /opt/checker/flag
unset F
API_KEY="agences-$(rand 16)"
printf '%s\n' "$API_KEY" > /opt/checker/api_key
chown root:checker /opt/checker/flag /opt/checker/api_key
chmod 0440 /opt/checker/flag /opt/checker/api_key

# --- n8n owner = the player's editor account; password shown on the landing page
EDITOR_PW="Fix-$(rand 6)"
# password via the env, not argv: a random one starting with "-" would be read as a node option
export N8N_INSTANCE_OWNER_PASSWORD_HASH="$(PW="$EDITOR_PW" node -e "
  const b = require('$(find /usr/local/lib/node_modules/n8n/node_modules/.pnpm -maxdepth 3 -type d -name bcryptjs | head -1)');
  console.log(b.hashSync(process.env.PW, 10));")"
mkdir -p /run/www
sed "s|__PASSWORD__|$EDITOR_PW|; s|__EMAIL__|$N8N_INSTANCE_OWNER_EMAIL|" "$FTF/www/index.html" > /run/www/index.html
unset EDITOR_PW

install -d -o node -g node "$N8N_DIR" /srv/tickets
if [ ! -f "$MARKER" ]; then
    echo "[fixtheflow] seeding workflow (first boot)..."
    run_as node node "$FTF/workflow/seed.js" "$API_KEY" /tmp/workflow.json /tmp/credentials.json \
      && run_as node n8n import:credentials --input=/tmp/credentials.json \
      && run_as node n8n import:workflow --input=/tmp/workflow.json \
      && run_as node n8n publish:workflow --id=TrpIncidents0001 \
      && touch "$MARKER" && echo "[fixtheflow] seed OK" \
      || echo "[fixtheflow] SEED FAILED" >&2
    rm -f /tmp/workflow.json /tmp/credentials.json
fi
unset API_KEY

run_as node mailpit --listen 127.0.0.1:8025 --smtp 127.0.0.1:1025 --webroot /mail/ \
    --max 1000 --disable-version-check >/tmp/mailpit.log 2>&1 &
run_as node n8n start >/tmp/n8n.log 2>&1 &
run_as checker node /opt/checker/checker.js >/var/log/checker.log 2>&1 &
run_as node caddy run --config "$FTF/Caddyfile" --adapter caddyfile
