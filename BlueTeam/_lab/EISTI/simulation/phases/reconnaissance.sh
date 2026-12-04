#!/bin/bash
#
# Phase 1 - Reconnaissance (MITRE TA0043)
#
# Port scan + web content discovery against the IIS box. Deliberately noisy:
# this is the first thing the blue team should see (nmap fingerprint, a burst of
# ffuf 404s/200s in the IIS access log).
#
# Env (from run.sh): WEB_HOST, OUT, LOGS. Falls back to lib.sh defaults if run
# standalone; pass a target as $1 to override WEB_HOST then.

source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

WEB_HOST="${1:-${WEB_HOST:-}}"
if [ -z "$WEB_HOST" ]; then
    err "no target (set WEB_HOST or pass it as \$1)"
    exit 1
fi

FFUF_WORDLIST="${FFUF_WORDLIST:-/usr/share/seclists/Discovery/Web-Content/DirBuster-2007_directory-list-2.3-small.txt}"
FFUF_OUT="$OUT/ffuf_results.json"

step "nmap service scan of $WEB_HOST"
run nmap -Pn -T4 -sV --top-ports 200 -oN "$OUT/nmap_${WEB_HOST}.txt" "$WEB_HOST"

sleep 5

step "ffuf web content discovery on http://$WEB_HOST/"
if [ ! -f "$FFUF_WORDLIST" ]; then
    warn "wordlist $FFUF_WORDLIST missing; falling back to a tiny inline list"
    FFUF_WORDLIST="$OUT/_mini_wordlist.txt"
    printf '%s\n' upload uploads admin web.config .git profile index \
        > "$FFUF_WORDLIST"
fi
# -t 40 (not 1000): still clearly automated in the logs, without hammering a
# single lab IIS box into refusing connections.
run ffuf -u "http://$WEB_HOST/FUZZ" -w "$FFUF_WORDLIST" \
    -t 40 -s -mc 200,204,301,302,307,401,403 \
    -o "$FFUF_OUT" -of json

sleep 5

# Second, targeted pass on sensitive files (dotfiles, backups, VCS leftovers): what a real
# attacker runs after the directory sweep. Most 404; .env / .env.dev / .env.prod / .git/HEAD
# answer 200 with an empty or tiny body (http.response.body.bytes in Kibana), only
# .git/config.txt holds credentials (fetched in initial_access).
QUICKHITS="${QUICKHITS_WORDLIST:-/usr/share/seclists/Discovery/Web-Content/quickhits.txt}"
SENSITIVE_WL="$OUT/_sensitive_wordlist.txt"
{
    # quickhits entries start with '/', the URL template already has one
    [ -f "$QUICKHITS" ] && sed 's#^/##' "$QUICKHITS"
    printf '%s\n' .env .env.dev .env.prod .env.local .env.bak .env.backup .env.old \
        .env.example .git/HEAD .git/config .git/index .gitignore .svn/entries .DS_Store \
        .htaccess .htpasswd web.config.bak web.config.old appsettings.json \
        appsettings.Development.json config.php config.json backup.zip backup.sql \
        db.sql phpinfo.php server-status wp-config.php.bak
} | sort -u > "$SENSITIVE_WL"
[ -f "$QUICKHITS" ] || warn "quickhits wordlist $QUICKHITS missing; inline sensitive list only"

step "ffuf sensitive-file discovery on http://$WEB_HOST/"
run ffuf -u "http://$WEB_HOST/FUZZ" -w "$SENSITIVE_WL" \
    -t 20 -s -mc 200,204,301,302,307,401,403 \
    -o "$OUT/ffuf_sensitive.json" -of json

log "recon artifacts in $OUT (nmap_${WEB_HOST}.txt, ffuf_results.json, ffuf_sensitive.json)"
