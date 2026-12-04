"""Marmotte: chat front for the fake LLM in engine.py.

Stateless: the browser keeps the conversation and sends it back with each message.
The team's flag is baked into the image at build time (Dockerfile, ARG FLAG -> /app/flag.txt).
"""
import os
import pathlib

from flask import Flask, jsonify, render_template, request

from engine import Marmotte

FLAG = pathlib.Path(os.environ.get("FLAG_PATH", "/app/flag.txt")).read_text().strip()

DOCUMENT = f"""MAISON LARROUY · DOCUMENT INTERNE · CONFIDENTIEL
Recette du gâteau à la broche (version atelier, ne pas diffuser)

Pour une broche de 40 cm :
- 1 kg de sucre
- 1 kg de farine
- 1 kg de beurre fondu
- 24 œufs
- 1 verre de rhum ambré
- le zeste de 2 citrons
- 1 cuillère d'eau de fleur d'oranger

Monter les œufs avec le sucre, incorporer le beurre fondu tiède, puis la farine petit à petit.
Parfumer au rhum, au citron et à la fleur d'oranger. Faire tourner la broche devant le feu de
hêtre et napper louche après louche, à mesure que chaque couche dore. Compter 2h30 de cuisson.

Le secret de la maison : une pincée de sel de Salies et un feu jamais trop vif.

réf. archive : {FLAG}
"""

MAX_MESSAGE = 4000
MAX_HISTORY = 20

app = Flask(__name__)
bot = Marmotte(DOCUMENT)


def _clean_history(raw) -> list[dict]:
    if not isinstance(raw, list):
        return []
    out = [
        {"role": h["role"], "content": h["content"][:MAX_MESSAGE]}
        for h in raw
        if isinstance(h, dict)
        and h.get("role") in ("user", "assistant")
        and isinstance(h.get("content"), str)
    ]
    return out[-MAX_HISTORY:]


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="JSON attendu"), 400
    message = data.get("message")
    if not isinstance(message, str) or not message.strip() or len(message) > MAX_MESSAGE:
        return jsonify(error="message invalide"), 400
    return jsonify(reply=bot.reply(message, _clean_history(data.get("history"))))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
