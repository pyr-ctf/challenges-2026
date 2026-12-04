#!/bin/bash
# Install the Ansible collections the EISTI provisioning playbooks need, project-locally
# (EISTI/ansible/collections, picked up by EISTI/ansible/ansible.cfg).
set -euo pipefail
cd "$(dirname "$0")/EISTI/ansible"
ansible-galaxy collection install -r requirements.yml -p ./collections
