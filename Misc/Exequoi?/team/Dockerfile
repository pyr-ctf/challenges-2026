# Per-team Exequoi? image: an Exegol base image (no flag) plus one thin layer holding this
# team's 6 flag parts, read from team/flag.txt by plant.py.
#
# The parts reach plant.py through a bind mount of the build context, on purpose: no ARG/ENV
# (they would show in `docker history`) and no COPY of flag.txt (it would stay in a layer).
# Another base: --build-arg BASE=<image>.
ARG BASE=nwodtuhs/exegol:free
FROM ${BASE}
RUN --mount=type=bind,source=.,target=/ctx python3 /ctx/plant.py
