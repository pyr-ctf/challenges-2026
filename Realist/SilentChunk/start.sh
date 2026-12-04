#!/bin/bash
# SilentChunk entrypoint: java runs as the container's main process (a crashed server stops
# the container, so `restart:` and the healthcheck see it), its console is a FIFO an
# organizer can write to:
#   docker exec <container> sh -c 'echo "list" > /tmp/console'
# Output goes to the container log (docker logs) and /minecraft/logs/latest.log.
set -eu
cd /minecraft

CONSOLE=/tmp/console
HEAP="${MC_HEAP:-768M}"
OPT=/opt/silentchunk

# Fresh world at every start: players have a shell as this user and can write anything
# under /minecraft (world, ops.json, server.properties, ...). A restart (crash, `docker
# restart`, the plugin's own restart) is therefore always a full reset. The jar and the policy
# stay in root-owned $OPT and are never copied here.
find /minecraft -mindepth 1 -delete
cp -r "$OPT/pristine/." /minecraft/
printf 'eula=true\n' > eula.txt

rm -f "$CONSOLE"
mkfifo "$CONSOLE"
# Read-write open: java never sees EOF on its stdin, whoever writes to the FIFO.
exec 3<>"$CONSOLE"

# World settings that are not stored in the shipped level.dat (it still has vanilla
# gamerules): sent once the server is up. /minecraft was emptied above, so "Done (" in
# latest.log can only be this run's.
configure() {
    for _ in $(seq 600); do
        grep -q 'Done (' logs/latest.log 2>/dev/null && break
        sleep 1
    done
    for cmd in \
        "setworldspawn -5 8 -9" \
        "gamerule spawnRadius 0" \
        "gamerule doDaylightCycle false" \
        "gamerule doWeatherCycle false" \
        "gamerule doMobSpawning false" \
        "gamerule mobGriefing false" \
        "gamerule doFireTick false" \
        "gamerule announceAdvancements false" \
        "weather clear" \
        "time set day" \
        "difficulty peaceful" \
        "gamemode adventure @a"; do
        printf '%s\n' "$cmd" >&3
    done
}
configure &

# -Djava.security.manager + java.policy: part of the challenge (restricted file access and
# exec list), not a sandbox to rely on.
# trustURLCodebase=true: JDK 8u191+ refuses remote codebases in JNDI/LDAP references by
# default, which would make the intended Log4Shell solve (remote class loading) impossible
# on this JRE. Deliberately re-enabled, the challenge *is* this misconfiguration.
exec java \
    -Xms"$HEAP" -Xmx"$HEAP" \
    -XX:+UseSerialGC \
    -Djava.security.manager \
    -Djava.security.policy="$OPT/java.policy" \
    -Dcom.sun.jndi.ldap.object.trustURLCodebase=true \
    -jar "$OPT/server.jar" nogui <&3
