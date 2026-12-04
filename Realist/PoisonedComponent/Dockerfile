# PoisonedComponent — one self-contained GitLab CE + CI runner per team.
#
# The scenario (Isard Labs' isard-ui project publishing via a shared CI/CD *catalog
# component* isard/ci-components, the protected NPM_TOKEN = this team's flag, the isard-bot
# that runs fork MRs in the parent project AND auto-merges green component MRs) is seeded at
# RUNTIME on first boot by start-aux.sh — GitLab's /etc/gitlab and /var/opt/gitlab are
# declared VOLUME in this base image, so nothing written to them during `docker build`
# survives into the image. The team's flag comes from the FLAG env the ctfd_docker_plugin
# passes at launch, so a single shared image serves every team.
FROM gitlab/gitlab-ce:19.5.6-ce.0

ARG GITLAB_RUNNER_VERSION=v19.5.3

# --- unprivileged users for the runner and the bot -------------------------------------
RUN groupadd -f cicache \
 && useradd -m -s /bin/bash -G cicache ci \
 && useradd -r -s /usr/sbin/nologin -G cicache isardbot \
 && install -d -o ci -g cicache -m 2770 /srv/ci-cache \
 && install -d -o root -g isardbot -m 0750 /opt/litp/state

# --- gitlab-runner (static binary, arch of the build host) ------------------------------
RUN arch="$(dpkg --print-architecture)" \
 && curl -fsSL -o /usr/local/bin/gitlab-runner \
      "https://gitlab-runner-downloads.s3.amazonaws.com/${GITLAB_RUNNER_VERSION}/binaries/gitlab-runner-linux-${arch}" \
 && chmod +x /usr/local/bin/gitlab-runner

# --- scenario files ---------------------------------------------------------------------
COPY rootfs/etc/gitlab/gitlab.rb /etc/gitlab/gitlab.rb
COPY rootfs/opt/litp/ /opt/litp/
COPY repo/ /opt/litp/repo/
COPY repo-components/ /opt/litp/repo-components/
RUN chmod +x /opt/litp/*.sh

# Dev fallback flag, used by start-aux.sh only when the FLAG env is not set (bare local
# `docker run` without -e FLAG). In production the ctfd_docker_plugin passes the team's real
# flag as FLAG at launch, which takes precedence.
ARG FLAG=pyr-ctf{pin_y0ur_c0mp0n3nts_n0t_l4t3st-0000000000ab}
RUN echo "$FLAG" > /opt/litp/flag.txt && chmod 644 /opt/litp/flag.txt

# Seed (first boot only) + start the runner and bot, after every reconfigure (the official
# entrypoint evals this).
ENV GITLAB_POST_RECONFIGURE_SCRIPT=/opt/litp/start-aux.sh

# GitLab's own entrypoint (CMD /assets/init-container) is inherited from the base image.
