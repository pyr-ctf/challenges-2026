#!/bin/bash
# Builds and pushes the shared, flag-free base image of Misc/Exequoi? (the image used during the event).
# Run on an amd64 box with Docker, Exegol and ~50 GB free (pyrctf-x64.dev), logged in to
# Docker Hub as kyrd0x. Takes hours. Afterwards, team images are built FROM it with ../../team/Dockerfile
# (--build-arg BASE=...). Without it, team/Dockerfile uses nwodtuhs/exegol:free.
#
#   ./build.sh            # build + push kyrd0x/exegol:$BASE_TAG
#
# Uses upstream Exegol-images as is: its sources AND its own light.dockerfile (base +
# desktop + most_used + misc), so the Dockerfile always matches the sources (a stale copy
# on debian:12 broke on apt with the 2026-11 sources, which target debian:13).
set -euo pipefail
cd "$(dirname "$0")"

# Tag of the event base image.
BASE_TAG=pyrctf-2026-base-v1
LOCAL_NAME=pyrctf-2026-base
# Upstream ref to build from (branch, tag or commit). Pinned: a moving ref changes sources/,
# which invalidates Docker's cache from the COPY on (package_base alone takes ~3h20).
EXEGOL_IMAGES_REF=${EXEGOL_IMAGES_REF:-18b24b0163c1576fc46620a9242de89f4304fb96}

command -v exegol >/dev/null || { echo "exegol introuvable"; exit 1; }
docker info >/dev/null 2>&1 || { echo "docker injoignable"; exit 1; }
[ "$(uname -m)" = x86_64 ] || { echo "à builder sur amd64 (les équipes tirent une image amd64)"; exit 1; }

rm -rf exegol-images
git clone -q https://github.com/ThePorgs/Exegol-images.git exegol-images
git -C exegol-images checkout -q "$EXEGOL_IMAGES_REF"
echo "Exegol-images @ $(git -C exegol-images rev-parse HEAD)"
# The base must hold no flag: upstream never has any, but check anyway.
if grep -rqE "F_LAG2|PLACEHOLDER_FLAGS|alias fl5" exegol-images/sources/; then
    echo "les sources contiennent un flag, abandon"; exit 1
fi

# Upstream bug (2026-11): package_c2.sh runs `msfdb init` as postgres, and Rails 8.1 then
# fails to create /opt/tools/metasploit-framework/tmp (EACCES), killing package_most_used.
# Patch it inside the image, in a RUN right before package_most_used, rather than in
# sources/: editing sources/ would invalidate the cache of every step from the COPY on.
python3 - exegol-images/light.dockerfile <<'PYEOF'
import sys
path = sys.argv[1]
s = open(path).read()
anchor = "RUN ./entrypoint.sh package_most_used"
assert s.count(anchor) == 1, "light.dockerfile: package_most_used introuvable"
fix = (
    "# PYR-CTF: msfdb init (as postgres) needs metasploit-framework/tmp and log writable\n"
    "RUN sed -i 's|^\\(\\s*\\)sudo -u postgres sh -c \"git config --global --add safe.directory /opt/tools/metasploit-framework|"
    "\\1mkdir -p /opt/tools/metasploit-framework/tmp /opt/tools/metasploit-framework/log \\&\\& "
    "chown -R postgres:postgres /opt/tools/metasploit-framework/tmp /opt/tools/metasploit-framework/log\\n&|' "
    "/root/sources/install/package_c2.sh && grep -q 'metasploit-framework/tmp /opt' /root/sources/install/package_c2.sh\n"
)
open(path, "w").write(s.replace(anchor, fix + anchor))
PYEOF

rm -f build.log
exegol build "$LOCAL_NAME" light --accept-eula --build-log build.log --build-path exegol-images -v

docker tag "nwodtuhs/exegol:$LOCAL_NAME" "kyrd0x/exegol:$BASE_TAG"
docker push "kyrd0x/exegol:$BASE_TAG"
docker image ls "kyrd0x/exegol:$BASE_TAG"
