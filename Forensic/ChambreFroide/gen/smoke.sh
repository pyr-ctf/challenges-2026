#!/bin/bash
# Smoke tests against a running Chambre Froide container.
# Usage: gen/smoke.sh http://127.0.0.1:18000
set -u
B="${1:?usage: smoke.sh <base_url>}"
fail=0
ok()  { echo "PASS  $1"; }
bad() { echo "FAIL  $1"; fail=1; }
code() { curl -s -o /dev/null -w '%{http_code}' --path-as-is "$@"; }
expect() {
  local label=$1 want=$2; shift 2
  local got; got=$(code "$@")
  if [[ $got =~ ^($want)$ ]]; then ok "$label ($got)"; else bad "$label (got $got, want $want)"; fi
}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT

# --- landing page -------------------------------------------------------------
expect "/ landing page" 200 "$B/"
land=$(curl -s "$B/")
for l in /files/chambre-froide.pcapng /files/superviseur.img.gz; do
  grep -qF "href=\"$l\"" <<<"$land" && ok "landing links to $l" || bad "landing lacks link $l"
done
grep -qE '\([0-9]+ Ko, pcapng\)' <<<"$land" && ok "landing shows the pcap size" || bad "landing pcap size"
grep -qE '\([0-9]+ Ko, archive gzip\)' <<<"$land" && ok "landing shows the image size" || bad "landing image size"
grep -q '__' <<<"$land" && bad "landing has an unreplaced placeholder" || ok "landing has no placeholder"
grep -qi webshark <<<"$land" && bad "landing still mentions Webshark" || ok "landing has no Webshark link"
curl -s -D- -o /dev/null "$B/" | grep -qi '^content-type: text/html' && ok "landing content-type" || bad "landing content-type"

# --- downloads ----------------------------------------------------------------
expect "pcap download" 200 "$B/files/chambre-froide.pcapng"
curl -s "$B/files/chambre-froide.pcapng" -o "$T/c.pcapng"
[[ $(od -An -tx1 -N4 "$T/c.pcapng" | tr -d ' \n') == 0a0d0d0a ]] && ok "pcap is pcapng" || bad "pcap magic"
curl -s -D- -o /dev/null "$B/files/chambre-froide.pcapng" | grep -qi '^content-disposition: attachment' && ok "pcap served as attachment" || bad "pcap content-disposition"
expect "image download" 200 "$B/files/superviseur.img.gz"
curl -s "$B/files/superviseur.img.gz" -o "$T/s.img.gz"
magic=$(gzip -dc "$T/s.img.gz" 2>/dev/null | dd bs=1 skip=1080 count=2 2>/dev/null | od -An -tx1 | tr -d " \n")
[[ $magic == 53ef ]] && ok "image is ext4" || bad "image magic ($magic)"
expect "HEAD pcap" 200 -I "$B/files/chambre-froide.pcapng"

# --- nothing else -------------------------------------------------------------
expect "Webshark gone" 404 "$B/webshark/"
expect "other file under /files" 404 "$B/files/flag.txt"
expect "/files/ listing" 404 "$B/files/"
expect "traversal" 400\|404 "$B/files/../etc/passwd"
expect "encoded traversal" 400\|404 "$B/files/%2e%2e/%2e%2e/etc/passwd"
expect "POST" 405 -X POST "$B/" --data x
expect "PUT" 405 -X PUT "$B/files/chambre-froide.pcapng" --data x
curl -s -D- -o /dev/null "$B/" | grep -qi '^server: nginx/' && bad "server version leaked" || ok "no server version"

echo
[[ $fail == 0 ]] && echo "ALL PASS" || { echo "SOME FAILED"; exit 1; }
