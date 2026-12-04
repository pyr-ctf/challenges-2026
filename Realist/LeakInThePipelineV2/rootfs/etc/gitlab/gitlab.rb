# GitLab CE tuned for a single-team, throwaway CTF instance (one container per team,
# launched on demand). Based on https://docs.gitlab.com/omnibus/settings/memory_constrained_envs/
# TLS is terminated by Caddy on the edge; GitLab speaks plain http on :80 but must emit
# https:// absolute URLs. Host comes from the request header (so each team's random
# <token>.pyr-ctf.fr subdomain works), scheme from here.
external_url 'https://gitlab.isard.local'
nginx['listen_port'] = 80
nginx['listen_https'] = false
# UI in English for everyone: GitLab saves the browser's Accept-Language as a new user's
# language at sign-up (PreferredLanguageSwitcher), so a French browser got a French UI.
# Players can still pick another language with the sign-in page's switcher.
nginx['proxy_set_headers'] = {
  'X-Forwarded-Proto' => 'https',
  'X-Forwarded-Ssl' => 'on',
  'Accept-Language' => 'en',
}
gitlab_rails['trusted_proxies'] = ['0.0.0.0/0']

# --- memory ---------------------------------------------------------------------
puma['worker_processes'] = 0          # single mode
puma['min_threads'] = 2
puma['max_threads'] = 4
sidekiq['concurrency'] = 5
gitlab_rails['env'] = { 'MALLOC_CONF' => 'dirty_decay_ms:1000,muzzy_decay_ms:1000' }
gitaly['env'] = {
  'MALLOC_CONF' => 'dirty_decay_ms:1000,muzzy_decay_ms:1000',
  'GITALY_COMMAND_SPAWN_MAX_PARALLEL' => '2',
}
gitaly['configuration'] = {
  concurrency: [
    { 'rpc' => '/gitaly.SmartHTTPService/PostReceivePack', 'max_per_repo' => 3 },
    { 'rpc' => '/gitaly.SSHService/SSHUploadPack', 'max_per_repo' => 3 },
  ],
}
postgresql['shared_buffers'] = '64MB'
postgresql['max_worker_processes'] = 4

# --- everything a CTF instance does not need -------------------------------------
prometheus_monitoring['enable'] = false
alertmanager['enable'] = false
gitlab_exporter['enable'] = false
gitlab_kas['enable'] = false
registry['enable'] = false
gitlab_pages['enable'] = false
letsencrypt['enable'] = false
gitlab_rails['usage_ping_enabled'] = false
gitlab_rails['gitlab_email_enabled'] = false
gitlab_rails['incoming_email_enabled'] = false
gitlab_rails['packages_enabled'] = false
gitlab_rails['dependency_proxy_enabled'] = false
gitlab_rails['terraform_state_enabled'] = false
gitlab_shell['enable'] = true
gitlab_sshd['enable'] = false

# --- CI -------------------------------------------------------------------------
# Pipeline schedules are only as frequent as this worker (default: every 10 min).
gitlab_rails['pipeline_schedule_worker_cron'] = "* * * * *"
