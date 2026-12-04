#!/bin/sh
# isard-size <dist> : vérifie la taille du bundle (budget : 50 Ko).
set -eu
total=$(cat "$1"/* | wc -c)
echo "bundle : $total octets (budget 51200)"
[ "$total" -le 51200 ]
