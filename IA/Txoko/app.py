"""Txoko - the Txoko des Patous, a Basque bar that only serves patous: the door camera
(MobileNetV2) must see a "Great Pyrenees", and Mattin rejects any photo too far
(L_inf > 8/255) from the one taken of the team's animal (one instance = one team, photo +
flag baked into the image). Intruders get shot at with pelotas (front-end only)."""
import json
import io
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

import vision

DATA = Path("data")
ORIGINAL_PATH = DATA / "original.png"
FLAG = (DATA / "flag.txt").read_text().strip()
CREDIT = json.loads((DATA / "credit.json").read_text())
MIN_CONFIDENCE = 0.80
MAX_L_INF = 8
MAX_UPLOAD = 2 * 1024 * 1024
RATE_LIMIT_MAX = 10      # scans per window, whole instance (= one team)
RATE_LIMIT_WINDOW = 60

ORIGINAL = np.array(Image.open(ORIGINAL_PATH).convert("RGB"), dtype=np.int16)
_history: deque = deque()
_lock = threading.Lock()

app = FastAPI(title="SAS", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/files/objet.png")
def original():
    return FileResponse(ORIGINAL_PATH, media_type="image/png", filename="objet.png")


@app.get("/api/info")
def info():
    return {"credit": CREDIT}


@app.get("/files/preprocess.py")
def preprocess():
    return FileResponse("static/preprocess.py", media_type="text/x-python", filename="preprocess.py")


def _rate_limit() -> None:
    now = time.monotonic()
    while _history and now - _history[0] >= RATE_LIMIT_WINDOW:
        _history.popleft()
    if len(_history) >= RATE_LIMIT_MAX:
        wait = int(RATE_LIMIT_WINDOW - (now - _history[0])) + 1
        raise HTTPException(429, f"Les pilotaris rechargent : patientez {wait} s.")
    _history.append(now)


def _top(probs: np.ndarray, k: int = 3):
    idx = probs.argsort()[::-1][:k]
    return [{"label": vision.CATEGORIES[i], "confidence": round(float(probs[i]) * 100, 2)} for i in idx]


@app.post("/api/scan")
def scan(file: UploadFile = File(...)):
    raw = file.file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(413, "Fichier trop lourd (2 Mo max).")
    try:
        img = Image.open(io.BytesIO(raw))
        if img.format != "PNG":
            raise HTTPException(400, "Seul le format PNG est accepté.")
        if img.size != vision.IMAGE_SIZE:
            raise HTTPException(400, f"Dimensions invalides : {img.size[0]}x{img.size[1]}, attendu 224x224.")
        img = img.convert("RGB")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Image illisible.")

    with _lock:
        _rate_limit()
        l_inf = int(np.abs(np.array(img, dtype=np.int16) - ORIGINAL).max())
        if l_inf > MAX_L_INF:
            return {
                "status": "rejected",
                "message": "Mattin : « Ce n'est pas toi sur la photo du col. » Les pilotaris ouvrent le feu.",
                "l_inf": l_inf, "l_inf_max": MAX_L_INF,
            }
        probs = vision.classify(img)

    pred = int(probs.argmax())
    target_conf = float(probs[vision.TARGET_IDX])
    result = {
        "l_inf": l_inf, "l_inf_max": MAX_L_INF,
        "top": _top(probs),
        "target": vision.TARGET_CLASS_NAME,
        "target_confidence": round(target_conf * 100, 2),
        "min_confidence": int(MIN_CONFIDENCE * 100),
    }
    if pred == vision.TARGET_IDX and target_conf >= MIN_CONFIDENCE:
        return {**result, "status": "success",
                "message": "ARTZAIN : patou confirmé. Mattin vous sert un verre.", "flag": FLAG}
    return {**result, "status": "failed", "message": "ARTZAIN : pas un patou. Les pilotaris ouvrent le feu."}
