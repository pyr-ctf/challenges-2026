# Txoko: on-demand (one instance per team). Heavy layers first (torch CPU + MobileNetV2 weights,
# shared by every team's image through the build cache), per-team layers last (ARG FLAG).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TORCH_HOME=/opt/torch
WORKDIR /app

# CPU-only PyTorch (amd64 and arm64 wheels on this index), pinned so the camera stays
# bit-identical to what players reproduce with static/preprocess.py.
RUN pip install --no-cache-dir torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# MobileNetV2 weights baked into the image (no download at runtime, instances have no egress need).
RUN python -c "from torchvision import models; models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)" \
 && chmod -R a+rX /opt/torch

COPY vision.py app.py gen_original.py ./
COPY assets/ assets/
COPY static/ static/

# Per team: its animal (assets/bases/, by TEAM_ID), its photo (perturbed from the flag) and the flag.
ARG FLAG="pyr-ctf{dev-000000000000}"
ARG TEAM_ID=""
RUN mkdir data \
 && python gen_original.py "$FLAG" "$TEAM_ID" data \
 && rm -rf assets \
 && printf '%s\n' "$FLAG" > data/flag.txt \
 && rm gen_original.py \
 && useradd --system --no-create-home --uid 10001 sas \
 && chown -R root:root /app && chmod -R a+rX,go-w /app \
 # Fail the build now rather than at container start if the app can't load.
 && python -c "import app"

USER sas
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-server-header"]
