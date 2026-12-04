# Solver Txoko : PGD ciblé « Great Pyrenees » sur MobileNetV2 (CPU).
# Mêmes versions de torch/torchvision que la caméra (../Dockerfile), poids intégrés à l'image.
# Usage :
#   docker build -t pyrctf/txoko-solve solve/
#   docker run --rm pyrctf/txoko-solve https://<instance>
#   docker run --rm --user "$(id -u):$(id -g)" -v "$PWD":/data pyrctf/txoko-solve --local /data/objet.png /data/adv.png
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TORCH_HOME=/opt/torch

RUN pip install --no-cache-dir torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir "pillow==11.*" "numpy==2.1.*"

RUN python -c "from torchvision import models; models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)" \
 && chmod -R a+rX /opt/torch

COPY solve.py /app/solve.py
WORKDIR /data
ENTRYPOINT ["python3", "/app/solve.py"]
