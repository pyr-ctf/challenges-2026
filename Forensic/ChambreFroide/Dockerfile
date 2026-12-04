# Stages: gen (toolbox) -> artifacts (pcap + disk image) -> runtime. No test stage here: prod builds use
# the classic builder, which builds every stage. Tests live in gen/Dockerfile.test.
FROM python:3.12-slim AS gen
ENV DEBIAN_FRONTEND=noninteractive
RUN echo "wireshark-common wireshark-common/install-setuid boolean false" | debconf-set-selections \
 && apt-get update \
 && apt-get install -y --no-install-recommends tshark e2fsprogs \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "scapy==2.6.*"
WORKDIR /src
COPY . /src

FROM gen AS artifacts
ARG FLAG="pyr-ctf{ch41n3_du_fr01d_r0mpu3-000000000000}"
RUN mkdir /out \
 && python3 gen/pcap_gen.py "$FLAG" /out/chambre-froide.pcapng \
 && python3 gen/disk_gen.py /out

# ---------------------------------------------------------------------------
# Runtime: a plain nginx serving the landing page and the two artifacts (download only).
# Nothing from the artifacts stage reaches here except the two artifacts below.
# ---------------------------------------------------------------------------
FROM nginx:1.27-alpine AS runtime
COPY --from=artifacts /out/chambre-froide.pcapng /srv/files/chambre-froide.pcapng
COPY --from=artifacts /out/superviseur.img.gz /srv/files/superviseur.img.gz
COPY proxy/nginx.conf /etc/nginx/nginx.conf
COPY proxy/index.html /srv/index.html
# File sizes go into the landing page.
RUN psz=$(stat -c %s /srv/files/chambre-froide.pcapng) \
 && isz=$(stat -c %s /srv/files/superviseur.img.gz) \
 && sed -i -e "s/__PCAP_SIZE__/$((psz / 1024))/" -e "s/__IMG_SIZE__/$((isz / 1024))/" /srv/index.html \
 && chmod 0444 /srv/index.html /srv/files/* \
 && chmod 0555 /srv /srv/files \
 && chown -R root:root /srv \
 && nginx -t -e /dev/stderr -c /etc/nginx/nginx.conf \
 && rm -f /tmp/nginx.pid
USER nginx
EXPOSE 8000
ENTRYPOINT ["nginx", "-e", "/dev/stderr", "-g", "daemon off;"]
