#!/bin/bash
#
# Attack simulation orchestrator for the EISTI lab.
#
# Runs ON the kali/attacker VM (vlan 80) after the `simulation` Ansible role has
# copied this directory to /opt/naust/simulation and run setup.sh. Chains the
# attack phases against the deployed EISTI.PYR range. It first waits START_DELAY
# (default 1 h) so the provisioning noise is clearly before the attack, then pauses a
# random PHASE_GAP_MIN..PHASE_GAP_MAX (default 10-20 min) between phases: the attack
# spreads over ~2 h like a real intrusion, instead of one burst (2026-12-01). The
# background user activity (pyrctf2026.yml, "Background user activity") runs all along.
#
# Scenario (matches the deployed lab, see ../ad/EISTI/data/config.json and the
# iis role): FILESERVER (srv01) runs IIS with a creds-leaking web app; from the
# leaked iis_user account a webshell is uploaded for RCE; privilege escalation on
# srv01; the christophe (Domain Admin) scheduled-task logon is harvested from
# LSASS; christophe is used to pivot to the DC, plant domain persistence (rogue
# DA account + golden ticket), and exfiltrate documents.

set -uo pipefail

# ---- tunables --------------------------------------------------------------
START_DELAY="${START_DELAY:-3600}"      # seconds before the first phase
PHASE_GAP_MIN="${PHASE_GAP_MIN:-600}"   # random pause between phases, seconds
PHASE_GAP_MAX="${PHASE_GAP_MAX:-1200}"
# Legacy: DELAY=<n> forces a fixed pause (e.g. DELAY=30 START_DELAY=0 for a quick test run).
DELAY="${DELAY:-}"
DOMAIN="${DOMAIN:-eisti.pyr}"   # FQDN
DOMAIN_NB="${DOMAIN_NB:-EISTI}" # NetBIOS

# ---- paths -----------------------------------------------------------------
SIM_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export SIM_ROOT
export OUT="$SIM_ROOT/outputs"
export LOGS="$SIM_ROOT/logs"
export PHASES="$SIM_ROOT/phases"
mkdir -p "$OUT" "$LOGS"

# ---- root logger (shared by run.sh itself) ---------------------------------
_ts() { date +'%Y-%m-%d %H:%M:%S'; }
log()  { echo "[$(_ts)] [INFO]  $*" | tee -a "$LOGS/simulation.log"; }
err()  { echo "[$(_ts)] [ERROR] $*" | tee -a "$LOGS/simulation.log" >&2; }

# ---- derive the range number from our own address -------------------------
# The kali box sits on 10.<RANGENUMBER>.80.10; there is no `ludus` CLI here to
# ask, so read it off our own interface. Overridable via $RANGENUMBER.
detect_range() {
    if [ -n "${RANGENUMBER:-}" ]; then echo "$RANGENUMBER"; return; fi
    ip -4 -o addr show 2>/dev/null \
        | grep -oE '10\.[0-9]+\.80\.[0-9]+' \
        | head -n1 | cut -d. -f2
}
RANGENUMBER="$(detect_range)"
if [ -z "$RANGENUMBER" ]; then
    err "could not determine RANGENUMBER (no 10.*.80.* address found)."
    err "set RANGENUMBER explicitly, e.g. RANGENUMBER=25 $0"
    exit 1
fi
export RANGENUMBER DOMAIN DOMAIN_NB

# ---- targets ---------------------------------------------------------------
# IPs are authoritative (reliable from kali); hostnames are the lab's DNS
# rewrites, kept for log readability where resolution works.
export WEB_IP="10.${RANGENUMBER}.120.31"   # srv01 / FILESERVER (IIS)
export WEB_HOST="${WEB_HOST:-$WEB_IP}"     # pronote.eisti.pyr resolves here too
export DC_IP="10.${RANGENUMBER}.120.30"    # dc01 / SINGLEDC
export DC_HOST="${DC_HOST:-$DC_IP}"
export ATTACKER_IP="10.${RANGENUMBER}.80.10"

# ---- credentials known to the scenario -------------------------------------
# Leaked on the IIS box (.git/config.txt, pronote.config). Initial foothold.
export IIS_USER="${IIS_USER:-iis_user}"
export IIS_PASS="${IIS_PASS:-2is_1S_secure?FOR_SURE!}"
# Domain Admin whose scheduled task authenticates to srv01 every 3 min. The
# credential-access phase *attempts* to dump this from LSASS for real telemetry,
# then falls back to this authoritative value so the DA-dependent phases always
# run and generate their blue-side events.
export DA_USER="${DA_USER:-christophe}"
export DA_PASS="${DA_PASS:-intercecyteg1604892008}"

# ---- phase runner ----------------------------------------------------------
run_phase() {
    local name="$1"; shift
    local script="$PHASES/${name}.sh"
    if [ ! -f "$script" ]; then
        err "phase script not found: $script"
        return 1
    fi
    log "----- phase start: $name -----"
    bash "$script" "$@" 2>&1 | tee "$LOGS/${name}.log"
    log "----- phase done:  $name -----"
}

pause() {
    local s
    if [ -n "$DELAY" ]; then
        s="$DELAY"
    else
        s=$(( PHASE_GAP_MIN + RANDOM % (PHASE_GAP_MAX - PHASE_GAP_MIN + 1) ))
    fi
    log "waiting ${s}s before next phase ..."
    sleep "$s"
}

# ---- the chain -------------------------------------------------------------
main() {
    log "EISTI attack simulation starting (range ${RANGENUMBER})"
    log "web=${WEB_HOST} (${WEB_IP})  dc=${DC_HOST} (${DC_IP})  domain=${DOMAIN}"
    if [ "${START_DELAY}" -gt 0 ]; then
        log "waiting ${START_DELAY}s before the first phase (provisioning noise settles) ..."
        sleep "$START_DELAY"
    fi

    run_phase reconnaissance      ; pause
    run_phase initial_access      ; pause
    run_phase discovery           ; pause
    run_phase privilege_escalation; pause
    run_phase credential_access   ; pause
    run_phase lateral_movement    ; pause
    run_phase persistence_domain  ; pause
    run_phase exfiltration        ; pause
    run_phase impact

    log "EISTI attack simulation complete"
}

main "$@"
