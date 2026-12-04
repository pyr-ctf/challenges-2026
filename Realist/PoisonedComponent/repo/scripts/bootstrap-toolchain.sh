#!/bin/sh
# Installe la toolchain Isard dans .toolchain/, sauf si le cache CI l'a déjà restaurée.
set -eu
if [ -x .toolchain/bin/isard-build ] && [ -x .toolchain/bin/isard-publish ]; then
    echo "toolchain restaurée depuis le cache ($(cat .toolchain/VERSION)), rien à faire"
    exit 0
fi
version=$(grep -v '^#' toolchain.lock)
echo "compilation de $version (pas de cache)..."
rm -rf .toolchain && mkdir -p .toolchain/bin
for t in tools/*.sh; do
    install -m 0755 "$t" ".toolchain/bin/$(basename "$t" .sh)"
done
echo "$version" > .toolchain/VERSION
sleep 20 # la vraie compilation est (beaucoup) plus longue
echo "toolchain prête"
