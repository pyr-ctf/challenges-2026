#!/bin/sh
# RubberStamp container entrypoint (runs as root under tini, drops to `node` for everything).
#
# First boot: build the "Portail accès DSI" workflow with this team's flag (FLAG env, passed by
# ctfd_docker_plugin at launch; falls back to the dev default baked at build time), import and
# publish it. Then start Mailpit (the player's mailbox), n8n, and the front Caddy on :80.
set -u
RS=/opt/rubberstamp
N8N_DIR=/home/node/.n8n
MARKER="$N8N_DIR/.rubberstamp-seeded"
F="${FLAG:-$(cat "$RS/flag.txt")}"
unset FLAG

# BusyBox su (the image's setpriv can't switch uid): -p keeps the environment (n8n config).
as_node() { HOME=/home/node su -p -s /bin/sh -c 'exec "$@"' -- node as_node "$@"; }

# The n8n owner is created from the env; nobody ever logs in (the editor isn't routed), so its
# password is random and thrown away.
OWNER_PW="$(node -e 'console.log(require("crypto").randomBytes(24).toString("base64url"))')"
# password via the env, not argv: a random one starting with "-" would be read as a node option
export N8N_INSTANCE_OWNER_PASSWORD_HASH="$(PW="$OWNER_PW" node -e "
  const b = require('$(find /usr/local/lib/node_modules/n8n/node_modules/.pnpm -maxdepth 3 -type d -name bcryptjs | head -1)');
  console.log(b.hashSync(process.env.PW, 10));")"
unset OWNER_PW

install -d -o node -g node "$N8N_DIR"
if [ ! -f "$MARKER" ]; then
    echo "[rubberstamp] seeding workflow (first boot)..."
    as_node node "$RS/workflow/seed.js" "$F" /tmp/workflow.json \
      && as_node n8n import:workflow --input=/tmp/workflow.json \
      && as_node n8n publish:workflow --id=TrpAccesDSI00001 \
      && touch "$MARKER" && echo "[rubberstamp] seed OK" \
      || echo "[rubberstamp] SEED FAILED" >&2
    rm -f /tmp/workflow.json
fi
unset F

as_node mailpit --listen 127.0.0.1:8025 --smtp 127.0.0.1:1025 --webroot /mail/ \
    --max 500 --disable-version-check >/tmp/mailpit.log 2>&1 &
as_node n8n start >/tmp/n8n.log 2>&1 &
as_node caddy run --config "$RS/Caddyfile" --adapter caddyfile
