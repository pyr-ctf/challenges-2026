#!/usr/bin/env python3
"""Txoko solver: targeted PGD (L_inf) towards "Great Pyrenees" (patou) on MobileNetV2, then submit.

Usage: solve.py <instance URL>        e.g. solve.py https://txoko-xxxx.pyr-ctf.fr
       solve.py --local objet.png out.png   (attack only, no network)

Needs torch, torchvision, pillow, numpy (or use solve/Dockerfile, see README.md). Adapted from the author's solver.py (pgd.zip),
with the stop threshold raised above the SAS' 80 % and explicit rounding to uint8.
"""
import io
import json
import sys
import urllib.request
import uuid

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

TARGET = "Great Pyrenees"
EPS = 7 / 255          # 1/255 margin under the 8/255 tolerance for uint8 rounding
ALPHA = 1 / 255
MAX_STEPS = 300
STOP_CONF = 0.95       # the SAS wants >= 0.80 after PNG quantization

weights = models.MobileNet_V2_Weights.IMAGENET1K_V1
model = models.mobilenet_v2(weights=weights).eval()
for p in model.parameters():
    p.requires_grad = False
CATEGORIES = weights.meta["categories"]
TARGET_IDX = CATEGORIES.index(TARGET)
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)


def probs_of(x):
    return torch.softmax(model((x - MEAN) / STD), dim=1)[0]


def attack(orig: Image.Image) -> Image.Image:
    x0 = transforms.ToTensor()(orig.convert("RGB")).unsqueeze(0)
    x = x0.clone()
    target = torch.tensor([TARGET_IDX])
    loss_fn = nn.CrossEntropyLoss()
    for step in range(1, MAX_STEPS + 1):
        x.requires_grad_(True)
        logits = model((x - MEAN) / STD)
        conf = torch.softmax(logits, dim=1)[0, TARGET_IDX].item()
        if step % 10 == 1:
            print(f"step {step:3d}  {TARGET}: {conf * 100:.2f} %", file=sys.stderr)
        if conf >= STOP_CONF:
            break
        loss = loss_fn(logits, target)
        loss.backward()
        with torch.no_grad():
            x = x - ALPHA * x.grad.sign()
            x = torch.clamp(x0 + torch.clamp(x - x0, -EPS, EPS), 0, 1).detach()
    arr = np.rint(x.detach()[0].permute(1, 2, 0).numpy() * 255).astype(np.uint8)
    adv = Image.fromarray(arr)
    linf = int(np.abs(arr.astype(int) - np.array(orig.convert("RGB"), dtype=int)).max())
    with torch.no_grad():
        p = probs_of(transforms.ToTensor()(adv).unsqueeze(0))
    print(f"after PNG: {CATEGORIES[int(p.argmax())]} {p.max() * 100:.2f} %, L_inf {linf}/255", file=sys.stderr)
    return adv


def submit(base: str, png: bytes) -> dict:
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"x.png\"\r\n"
            f"Content-Type: image/png\r\n\r\n").encode() + png + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(base + "/api/scan", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def main() -> None:
    if sys.argv[1] == "--local":
        attack(Image.open(sys.argv[2])).save(sys.argv[3], format="PNG")
        return
    base = sys.argv[1].rstrip("/")
    with urllib.request.urlopen(base + "/files/objet.png") as r:
        orig = Image.open(io.BytesIO(r.read()))
    buf = io.BytesIO()
    attack(orig).save(buf, format="PNG")
    print(json.dumps(submit(base, buf.getvalue()), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
