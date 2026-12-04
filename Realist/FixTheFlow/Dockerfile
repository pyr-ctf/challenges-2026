# FixTheFlow — one n8n instance per team, with a deliberately vulnerable "Déclaration
# d'incident" workflow the player must fix in the editor, and a checker ("audit") that replays
# the API contract + the pentest's attacks and reveals the flag once everything passes.
#
# n8n / Mailpit / Caddy run as `node`, the checker as `checker`: the player has a shell as
# `node` (Execute Command is enabled, it's part of the scenario) but can't read the flag.
# The flag comes from the FLAG env the ctfd_docker_plugin passes at launch (ARG below = dev
# fallback only) and is handed to the checker alone by start.sh.
FROM caddy:2.11.9-alpine AS caddy
FROM axllent/mailpit:v1.34.0 AS mailpit
FROM docker.n8n.io/n8nio/n8n:2.48.7

USER root
COPY --from=caddy /usr/bin/caddy /usr/local/bin/caddy
COPY --from=mailpit /mailpit /usr/local/bin/mailpit

# checker user (no adduser in this hardened image)
RUN echo 'checker:x:1001:1001:audit:/home/checker:/sbin/nologin' >> /etc/passwd \
 && echo 'checker:x:1001:' >> /etc/group \
 && install -d -o checker -g checker -m 0700 /home/checker

COPY rootfs/opt/fixtheflow/ /opt/fixtheflow/
COPY rootfs/opt/helpdesk/ /opt/helpdesk/
COPY rootfs/opt/checker/ /opt/checker/
RUN chmod 0755 /opt/fixtheflow/start.sh /opt/helpdesk/new-ticket \
 && chown -R root:checker /opt/checker && chmod 0750 /opt/checker && chmod 0640 /opt/checker/checker.js

ARG FLAG=pyr-ctf{f1x3d_th3_fl0w-000000000000}
RUN echo "$FLAG" > /opt/fixtheflow/flag.txt && chmod 600 /opt/fixtheflow/flag.txt

ENV N8N_LISTEN_ADDRESS=127.0.0.1 \
    N8N_PORT=5678 \
    N8N_PROXY_HOPS=1 \
    N8N_SECURE_COOKIE=false \
    N8N_DIAGNOSTICS_ENABLED=false \
    N8N_VERSION_NOTIFICATIONS_ENABLED=false \
    N8N_TEMPLATES_ENABLED=false \
    N8N_PERSONALIZATION_ENABLED=false \
    N8N_PUBLIC_API_DISABLED=true \
    N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS=true \
    N8N_INSTANCE_OWNER_MANAGED_BY_ENV=true \
    N8N_INSTANCE_OWNER_EMAIL=admin@transpyr.local \
    N8N_INSTANCE_OWNER_FIRST_NAME=Admin \
    N8N_INSTANCE_OWNER_LAST_NAME=DSI \
    NODES_EXCLUDE=[] \
    N8N_RESTRICT_FILE_ACCESS_TO=/srv/tickets \
    GENERIC_TIMEZONE=Europe/Paris \
    TZ=Europe/Paris

EXPOSE 80
ENTRYPOINT ["tini", "--", "/opt/fixtheflow/start.sh"]
