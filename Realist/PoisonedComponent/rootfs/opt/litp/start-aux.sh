#!/bin/bash
# Runtime hook, eval'd by the official entrypoint after each `gitlab-ctl reconfigure`
# (GITLAB_POST_RECONFIGURE_SCRIPT, see Dockerfile). GitLab's data dirs are declared VOLUME in
# the base image, so nothing can be baked into them at build time — the whole scenario is
# therefore seeded HERE, on first boot, once (guarded by a marker), with this team's flag
# taken from the FLAG env the ctfd_docker_plugin passes to the container. Then the CI runner
# and isard-bot are started.
set -u

MARKER=/var/opt/gitlab/.litp-seeded
# Flag: the plugin injects FLAG=pyr-ctf{<inner>-<hex>}; fall back to the baked dev default.
FLAG="${FLAG:-$(cat /opt/litp/flag.txt 2>/dev/null)}"

# git for the shell runner (omnibus git isn't on PATH for the ci user otherwise)
ln -sf /opt/gitlab/embedded/bin/git /usr/local/bin/git 2>/dev/null || true

# wait until the API answers (services are up by now, but be safe)
for i in $(seq 1 160); do
    [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1/users/sign_in || true)" = 200 ] && break
    sleep 3
done

if [ ! -f "$MARKER" ]; then
    echo "[start-aux] seeding scenario (first boot)..."
    ROOT_TOKEN="glpat-$(/opt/gitlab/embedded/bin/python3 -c 'import secrets; print(secrets.token_hex(11))')"
    gitlab-rails runner "
      u = User.find_by_username('root')
      t = u.personal_access_tokens.build(name: 'litp-seed', scopes: [:api, :sudo, :admin_mode, :write_repository], expires_at: 2.days.from_now)
      t.set_token('${ROOT_TOKEN}'); t.save!
    "
    if GITLAB_URL=http://127.0.0.1 ROOT_TOKEN="$ROOT_TOKEN" FLAG="$FLAG" \
         REPO_DIR=/opt/litp/repo REPO_COMPONENTS_DIR=/opt/litp/repo-components \
         OUT=/opt/litp/state/bot.json \
         /opt/gitlab/embedded/bin/python3 /opt/litp/seed.py; then
        RUNNER_TOKEN="$(/opt/gitlab/embedded/bin/python3 -c 'import json;print(json.load(open("/opt/litp/state/bot.json"))["runner_token"])')"
        mkdir -p /etc/gitlab-runner
        cat > /etc/gitlab-runner/config.toml <<TOML
concurrent = 1
check_interval = 3
shutdown_timeout = 0

[[runners]]
  name = "isard-ci-1"
  url = "http://127.0.0.1"
  clone_url = "http://127.0.0.1"
  token = "${RUNNER_TOKEN}"
  executor = "shell"
  shell = "bash"
  builds_dir = "/home/ci/builds"
  cache_dir = "/srv/ci-cache"
TOML
        chmod 600 /etc/gitlab-runner/config.toml
        chown root:isardbot /opt/litp/state/bot.json && chmod 640 /opt/litp/state/bot.json
        touch "$MARKER"
        echo "[start-aux] seed OK"
    else
        echo "[start-aux] SEED FAILED" >&2
    fi
    # revoke the seeding admin token so it doesn't linger
    gitlab-rails runner "PersonalAccessToken.find_by_name('litp-seed')&.revoke!" || true
fi

# CI runner (shell executor) as the unprivileged ci user
nohup gitlab-runner run \
    --config /etc/gitlab-runner/config.toml \
    --working-directory /home/ci --user ci \
    >> /var/log/gitlab/runner.log 2>&1 &

# isard-bot: mirrors fork MR pipelines into the parent project
nohup su -s /bin/sh isardbot -c '/opt/gitlab/embedded/bin/python3 -u /opt/litp/bot.py' \
    >> /var/log/gitlab/isard-bot.log 2>&1 &

echo "[start-aux] runner + isard-bot launched"
