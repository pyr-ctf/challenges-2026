#!/bin/bash
# Install the third-party Ludus roles the EISTI range config needs, pinned to known commits.
#
# Roles are added for the user owning LUDUS_API_KEY only (no --global), so test work under the
# CC user never changes the roles the PYRCTF event user runs. Run it once per Ludus user:
#   LUDUS_API_KEY=... ./ludus_requirements.sh
#
# Clones go to .ludus_roles/ (gitignored). The upstream code is used unmodified.
set -euo pipefail
cd "$(dirname "$0")"

: "${LUDUS_API_KEY:?export LUDUS_API_KEY for the target Ludus user}"
DIR=.ludus_roles
mkdir -p "$DIR"

# name | git url | commit or tag
GIT_ROLES=(
  "ludus_velociraptor_server|https://github.com/fmurer/ludus_velociraptor_server.git|c29f2584ffcf72cb9aba06db6a917f9ec16fb622"
  "ludus_velociraptor_client|https://github.com/fmurer/ludus_velociraptor_client.git|4c2bb2fc7384d71f8196b64c012002464803a360"
  "Kyrd0x.ludus_volweb|https://github.com/Kyrd0x/ludus_volweb.git|v1.0.0"
)
# Optional, only if TheHive gets added back:
#  "ansible-thehive|https://github.com/NVISOsecurity/ansible-thehive.git|0a0919b"

for entry in "${GIT_ROLES[@]}"; do
  IFS='|' read -r name url ref <<<"$entry"
  dest="$DIR/$name"
  [ -d "$dest/.git" ] || git clone -q "$url" "$dest"
  git -C "$dest" fetch -q --tags origin
  git -C "$dest" checkout -q --detach "$ref"
  echo "[+] $name @ $(git -C "$dest" rev-parse --short HEAD)"
  ludus ansible role add -f -d "$dest"
done

# Galaxy roles, pinned to the versions validated with EISTI.
ludus ansible role add -f badsectorlabs.ludus_elastic_container --version 1.2.2
ludus ansible role add -f badsectorlabs.ludus_elastic_agent --version 1.3.3

ludus ansible role list
