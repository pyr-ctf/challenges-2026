#!/usr/bin/env python3
"""Build-time: pick this team's animal in assets/bases/ and derive its photo from the flag.

Usage: gen_original.py <flag> <team_id|""> <out_dir>   -> out_dir/original.png + credit.json

Base photo: assets/bases/credits.json (sorted by file name), entry (team_id - 1) % N, so
teams 1..N each get a different animal; without a team id (local/dev build), picked from
sha256(flag) instead.

Per-team variant = optional horizontal flip + per-channel gain + uniform noise, all seeded
by sha256(flag). Two teams' photos differ by far more than the 8/255 tolerance, so an
adversarial image solved by another team (even one with the same animal) is rejected here.
The variant is re-drawn (next counter) until the camera does NOT already see a patou (Great Pyrenees).
"""
import hashlib
import json
import sys

import numpy as np
from PIL import Image

import vision

NOISE = 10  # +-10/255 per pixel


def variant(base: np.ndarray, flag: str, counter: int) -> np.ndarray:
    seed = hashlib.sha256(f"{flag}|{counter}".encode()).digest()
    rng = np.random.default_rng(int.from_bytes(seed[:8], "big"))
    img = base.astype(np.float32)
    if rng.integers(0, 2):
        img = img[:, ::-1, :]
    img = img * rng.uniform(0.92, 1.08, size=(1, 1, 3))
    img = img + rng.integers(-NOISE, NOISE + 1, size=img.shape)
    return np.clip(np.rint(img), 0, 255).astype(np.uint8)


def pick_base(flag: str, team_id: str) -> dict:
    bases = sorted(json.load(open("assets/bases/credits.json")), key=lambda b: b["file"])
    if team_id.isdigit() and int(team_id) > 0:
        i = (int(team_id) - 1) % len(bases)
    else:
        i = int.from_bytes(hashlib.sha256(f"base|{flag}".encode()).digest()[:8], "big") % len(bases)
    return bases[i]


def main() -> None:
    flag, team_id, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    entry = pick_base(flag, team_id)
    base = np.array(Image.open(f"assets/bases/{entry['file']}").convert("RGB"))
    assert base.shape[:2] == vision.IMAGE_SIZE[::-1], base.shape
    for counter in range(32):
        img = Image.fromarray(variant(base, flag, counter))
        probs = vision.classify(img)
        top = int(probs.argmax())
        if top != vision.TARGET_IDX and probs[vision.TARGET_IDX] < 0.05:
            img.save(f"{out_dir}/original.png", format="PNG", optimize=False)
            with open(f"{out_dir}/credit.json", "w") as f:
                json.dump({k: entry[k] for k in ("author", "license", "page")}, f, ensure_ascii=False)
            print(f"base {entry['file']} -> {vision.CATEGORIES[top]} ({probs[top]*100:.1f} %), "
                  f"target {probs[vision.TARGET_IDX]*100:.2f} %, counter {counter}")
            return
    raise SystemExit("no usable variant found")


if __name__ == "__main__":
    main()
