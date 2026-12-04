# RubberStamp - one self-contained n8n "access request portal" per team.
#
# n8n runs the Transpyr DSI portal (form + webhooks, all in one workflow); Mailpit is the
# player's mailbox; a front Caddy on :80 routes only the portal, the n8n form/webhook
# endpoints and /mail/ - n8n's editor and REST API are never exposed. The workflow is seeded on
# first boot by start.sh, with the team's flag from the FLAG env the ctfd_docker_plugin passes
# at launch (the ARG below is only the dev fallback for a bare `docker run`).
FROM caddy:2.11.9-alpine AS caddy
FROM axllent/mailpit:v1.34.0 AS mailpit
FROM docker.n8n.io/n8nio/n8n:2.48.7

USER root
COPY --from=caddy /usr/bin/caddy /usr/local/bin/caddy
COPY --from=mailpit /mailpit /usr/local/bin/mailpit
COPY rootfs/opt/rubberstamp/ /opt/rubberstamp/
RUN chmod 755 /opt/rubberstamp/start.sh

ARG FLAG=pyr-ctf{rubb3r_st4mp_1d0r-000000000000}
RUN echo "$FLAG" > /opt/rubberstamp/flag.txt && chmod 600 /opt/rubberstamp/flag.txt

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
    NODE_FUNCTION_ALLOW_BUILTIN=crypto \
    GENERIC_TIMEZONE=Europe/Paris \
    TZ=Europe/Paris

EXPOSE 80
ENTRYPOINT ["tini", "--", "/opt/rubberstamp/start.sh"]
