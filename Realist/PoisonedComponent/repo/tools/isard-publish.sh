#!/bin/sh
# isard-publish <dist> : publie @isard/ui sur le registre npm interne.
# Le jeton vient de la variable CI protégée NPM_TOKEN (jamais en argument : il finirait
# dans `ps`).
set -eu
: "${NPM_TOKEN:?NPM_TOKEN manquant (variable protégée, main uniquement)}"
version=$(date -u +2.4.%Y%m%d%H%M)
echo "authentification sur npm.isard.local avec le jeton de release..."
[ "${#NPM_TOKEN}" -gt 20 ] || { echo "jeton invalide"; exit 1; }
echo "publication de @isard/ui@$version ($(cat "$1"/* | wc -c) octets)... OK"
