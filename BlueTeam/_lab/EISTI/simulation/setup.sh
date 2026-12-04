#!/bin/bash

########################################################
###              SETUP SCRIPT                        ###
# This script sets up the environment for the simulation
# Tools installed for future use in the simulation:
# Netexec, Metasploit, Impacket, nmap
########################################################

set -Eeuo pipefail

LOG_FILE="/opt/naust/simulation/logs/setup.log"

mkdir -p "$(dirname "$LOG_FILE")"
mkdir -p "/opt/naust/simulation/outputs"

exec > >(tee -a "$LOG_FILE") 2>&1

on_error() {
    local exit_code=$?
    local line_no=${1:-unknown}
    local cmd=${2:-unknown}
    echo "[!] Setup failed at line ${line_no}: ${cmd}"
    exit 1
}

trap 'on_error "${LINENO}" "${BASH_COMMAND}"' ERR

log() {
    echo "[+] $*"
}

function install_rust_cargo() {
    # CODE-CHECK-WHITELIST=add-aliases,add-to-list,add-history
    log "Installing rustc, cargo, rustup"
    # splitting curl | sh to avoid having additional logs put in curl output being executed because of catch_and_retry
    curl https://sh.rustup.rs -sSf -o /tmp/rustup.sh
    sh /tmp/rustup.sh -y
    source "$HOME/.cargo/env"
    # Fast rust crate installation helper
    curl -L --proto '=https' --tlsv1.2 -sSf https://raw.githubusercontent.com/cargo-bins/cargo-binstall/main/install-from-binstall-release.sh -o /tmp/install-from-binstall-release.sh
    sh /tmp/install-from-binstall-release.sh
}

function install_impacket() {
    log "Installing Impacket scripts"
    pipx install --system-site-packages git+https://github.com/ThePorgs/impacket
    # Pycryptodome because: https://github.com/fortra/impacket/issues/1634
    pipx inject impacket chardet pycryptodome
}

# Never prompt: libc6's postinst asked about restarting services on a pts and hung the
# whole rerun for 6 h (2026-12-01). Keep existing conffiles too.
export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a NEEDRESTART_SUSPEND=1
echo 'libc6 libraries/restart-without-asking boolean true' | debconf-set-selections

# Kali rolling mirrors are often mid-sync ("File has unexpected size"): retry the update.
for attempt in 1 2 3 4 5; do
    apt-get update && break
    [ "$attempt" -eq 5 ] && { echo "[!] apt-get update kept failing"; exit 1; }
    log "apt-get update failed (attempt $attempt), retrying in 60s"
    # kali.download (the template's CDN mirror) can serve a stale index for a long time:
    # fall back to the official redirector.
    sed -i 's#http://kali.download/kali#http://http.kali.org/kali#' /etc/apt/sources.list
    sleep 60
done
apt-get install -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold --no-install-recommends python3 python3-venv git pipx nmap curl wget netexec metasploit-framework ffuf seclists
install_rust_cargo
install_impacket

# Impacket scripts folder
export PATH="$PATH:/usr/share/doc/python3-impacket/examples:/root/.local/bin"

# GodPotato: real SeImpersonate->SYSTEM tool used by the privilege_escalation phase (a genuine
# AV-flagged sample for the Velociraptor/VirusTotal challenge). Win2022 runs .NET 4.x -> NET4 build.
SIM_FILES="$(cd "$(dirname "$0")" && pwd)/files"
GODPOTATO="$SIM_FILES/GodPotato-NET4.exe"
if [ ! -s "$GODPOTATO" ]; then
    log "Fetching GodPotato-NET4.exe"
    mkdir -p "$SIM_FILES"
    curl -sL --retry 3 --max-time 120 -o "$GODPOTATO" \
        https://github.com/BeichenDream/GodPotato/releases/download/V1.20/GodPotato-NET4.exe \
        || log "[-] GodPotato download failed; privilege_escalation will retry at runtime"
fi

log "[+] Setup complete"
