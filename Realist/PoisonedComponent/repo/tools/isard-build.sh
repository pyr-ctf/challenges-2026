#!/bin/sh
# isard-build <src> <dist> : concatène et minifie les composants.
set -eu
src=$1 dist=$2
mkdir -p "$dist"
cat "$src"/*.css | tr -s ' \n' ' ' > "$dist/isard-ui.min.css"
cat "$src"/*.js | sed 's#^ *//.*##' | tr -s ' \n' ' ' > "$dist/isard-ui.min.js"
echo "build OK : $(ls "$dist" | tr '\n' ' ')"
