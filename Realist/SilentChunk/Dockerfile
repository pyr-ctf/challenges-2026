# SilentChunk -- vanilla Minecraft 1.12.2 server (log4j 2.8.1, vulnerable to Log4Shell on
# purpose).
#
# JRE pinned to an exact Temurin build (1.8.0_492-b09). Tag + multi-arch index digest:
# amd64 and arm64.
FROM eclipse-temurin:8u492-b09-jre-noble@sha256:c8de1fce02a172b20cfd08cabdd5ccaf45ee5e5ba519d9d5b715ca0e1155e930

# Unprivileged server user: the shell players get (Log4Shell + a trivial security-manager
# escape) lands here, not as root.
RUN useradd --system --create-home --home-dir /home/minecraft --uid 999 --user-group minecraft \
 && install -d -o minecraft -g minecraft /minecraft

# Root-owned, read-only for the server user: the jar and the policy can't be swapped by a
# player (they could otherwise backdoor the next start). The world and server.properties are
# a pristine copy that start.sh restores into /minecraft at *every* start, so a restart
# always resets whatever a team broke.
# Official Mojang 1.12.2 server jar (not redistributed in this repo, Minecraft EULA), pinned by checksum.
ADD --chmod=0644 --checksum=sha256:fe1f9274e6dad9191bf6e6e8e36ee6ebc737f373603df0946aafcded0d53167e \
    https://launcher.mojang.com/v1/objects/886945bfb2b978778c3a0288fd7fab09d315b25f/server.jar /opt/silentchunk/server.jar
COPY minecraft/java.policy /opt/silentchunk/
COPY minecraft/server.properties /opt/silentchunk/pristine/
COPY minecraft/world/ /opt/silentchunk/pristine/world/
COPY --chmod=0755 start.sh /start.sh

# The flag sits "at the root of the tree": /flag.txt, root-owned, read-only for the server.
# Shared deployment (type = dynamic, today): docker-compose.yml bind-mounts flag.txt over it,
# nothing flag-related is baked in. Per-team image (type = on_demand, if chosen): the
# platform passes --build-arg FLAG=<team flag> and it is written here. Default = placeholder.
ARG FLAG="pyr-ctf{placeholder_silentchunk}"
RUN printf '%s\n' "$FLAG" > /flag.txt && chmod 0444 /flag.txt \
 && chmod -R a+rX,go-w /opt/silentchunk

USER minecraft
WORKDIR /minecraft
EXPOSE 25565

# Port check only (no Minecraft-aware probe in the image); start.sh execs java, so a crashed
# server also stops the container and `restart:` brings it back (reset, see above).
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
  CMD bash -c 'exec 3<>/dev/tcp/127.0.0.1/25565' || exit 1

CMD ["/start.sh"]
