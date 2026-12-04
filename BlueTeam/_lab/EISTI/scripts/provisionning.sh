#!/bin/bash

ERROR_MSG=$(tput setaf 1; echo -n "[!] Deployment failed"; tput sgr0)
SUCCESS_MSG=$(tput setaf 2; echo -n "[✓] Deployment step completed"; tput sgr0)
WARN_MSG=$(tput setaf 3; echo -n "[-] Temporary issue detected"; tput sgr0)

# Retry counter and maximum retries
CURRENT_RETRY=0
MAX_RETRIES=3

# Display environment context
echo "[+] Current working directory: $(pwd)"
echo "[+] Preparing lab deployment for: $LAB"
echo "[+] Ansible command configured as: $ANSIBLE_COMMAND"

# Function to execute each mission (playbook)
run_playbook() {
    # START_AT=<playbook.yml>: skip every playbook before it (resume after a fix)
    if [ -n "${START_AT:-}" ]; then
        if [ "$1" != "$START_AT" ]; then echo "[+] Skipping $1 (START_AT=$START_AT)"; return 0; fi
        START_AT=""
    fi

    if [ "$CURRENT_RETRY" -eq "$MAX_RETRIES" ]; then
        echo "$ERROR_MSG Maximum retry count reached ($MAX_RETRIES). Aborting deployment."
        exit 2
    fi

    echo "[+] Attempt number: $CURRENT_RETRY"
    CURRENT_RETRY=$((CURRENT_RETRY + 1))

    # Run with timeout except for a specific lab/profile. simulation.yml runs ~3 h since the
    # attack was spread out (1 h wait + ~2 h, 2026-12-01): a 30 min timeout would kill it and
    # the retry would start the whole attack again.
    if [[ "$LAB" == "SCCM" || "$1" == "simulation.yml" ]]; then
        echo "$SUCCESS_MSG Running without timeout: $ANSIBLE_COMMAND $1"
        $ANSIBLE_COMMAND "$1"
    else
        echo "$SUCCESS_MSG Running with 30-minute timeout: $ANSIBLE_COMMAND $1"
        timeout 30m $ANSIBLE_COMMAND "$1"
    fi

    playbook_status=$?

    if [ "$playbook_status" -eq 4 ]; then
        echo "$WARN_MSG Ansible reported a temporary/unreachable error. Retrying: $ANSIBLE_COMMAND $1"
        run_playbook "$1"

    elif [ "$playbook_status" -eq 124 ]; then
        echo "$WARN_MSG Execution timed out. Retrying: $ANSIBLE_COMMAND $1"
        run_playbook "$1"

    elif [ "$playbook_status" -eq 0 ]; then
        echo "$SUCCESS_MSG Playbook executed successfully."
        CURRENT_RETRY=0
        return 0

    else
        echo "$ERROR_MSG Unexpected error (exit code: $playbook_status). Retrying."
        run_playbook "$1"
    fi
}

# Start deployment
echo "[+] Starting lab deployment sequence..."
SECONDS=0

case "$LAB" in
    "EISTI")
        echo "[+] FULL profile selected"

        # Windows 
        run_playbook build.yml
        run_playbook ad-servers.yml
        run_playbook ad-parent_domain.yml
        #run_playbook ad-child_domain.yml
        run_playbook ad-members.yml
        #run_playbook ad-trusts.yml
        run_playbook ad-data.yml
        #run_playbook ad-gmsa.yml
        #run_playbook laps.yml
        #run_playbook msqlsrv02.yml
        run_playbook iis.yml
        #####run_playbook ad-relations.yml
        #run_playbook adcs.yml
        #run_playbook ad-acl.yml
        #####run_playbook security.yml

        # Custom
        #####run_playbook vulnerabilities.yml
        run_playbook pyrctf2026.yml
        #run_playbook observers.yml

        # SOC servers + agents (Elastic, Velociraptor, Volweb) are installed by Ludus from the
        # range config. elk.yml / velociraptor.yml are kept only for manual re-runs.
        #run_playbook telemetry.yml
        #run_playbook elk.yml
        run_playbook elastic_post.yml   # IIS integration in Fleet (was ELASTIC.md, manual)
        #run_playbook velociraptor.yml
        #run_playbook wazuh.yml
        #run_playbook splunk.yml    -> not used, elk is used right now

        # Run simulation scenario
        #run_playbook simulation.yml
        ;;

    "ATTACK")
        echo "[+] ATTACK profile selected"
        run_playbook simulation.yml
        ;;

    *)
        echo "$ERROR_MSG Unknown lab profile: $LAB"
        exit 1
        ;;
esac

# Final step
#echo "[+] Running final reboot step..."
#run_playbook reboot.yml

echo "$SUCCESS_MSG Lab deployment completed successfully."
duration=$SECONDS
echo "Total deployment time: $((duration / 60)) minutes and $((duration % 60)) seconds."

echo ""
echo "[+] Lab is ready."
echo ""
