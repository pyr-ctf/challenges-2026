"""Refuge du Vignemale — fictional refuge site (PYR-CTF 2026, Web/Vignemale).

Only "Habitué" accounts may book; sign-ups are "Randonneur". The session is a JWT cookie
(tokens.py). Booking reads the tier from the token only, never from the user store.
"""
import datetime
import os
import pathlib
import re
import threading

from flask import Flask, make_response, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import tokens

COOKIE = "vignemale_session"
SEASON = (datetime.date(2027, 5, 30), datetime.date(2027, 10, 10))
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
FLAG_FILE = pathlib.Path("/app/flag.txt")


def load_flag() -> str:
    if os.environ.get("FLAG"):
        return os.environ["FLAG"].strip()
    try:
        return FLAG_FILE.read_text().strip()
    except OSError:
        return "FLAG FILE NOT FOUND PLEASE CONTACT AN ADMIN"


def current_user() -> dict | None:
    return tokens.decode_session(request.cookies.get(COOKIE, ""))


def is_habitue(user: dict) -> bool:
    return tokens.normalize_tier(user.get("tier")) == "habitue"


def tier_label(user: dict) -> str:
    return "Habitué" if is_habitue(user) else "Randonneur"


def login_response(username: str, tier: str):
    resp = make_response(redirect(url_for("compte")))
    resp.set_cookie(COOKIE, tokens.encode_session(username, tier), samesite="Lax", path="/")
    return resp


def parse_booking(form) -> tuple[dict | None, str | None]:
    try:
        arrivee = datetime.date.fromisoformat(form.get("arrivee", ""))
    except ValueError:
        return None, "Date d'arrivée invalide."
    if not SEASON[0] <= arrivee <= SEASON[1]:
        return None, "Le refuge est gardé du 30 mai au 10 octobre 2027 : choisissez une date dans la saison."
    try:
        nuits, personnes = int(form.get("nuits", "")), int(form.get("personnes", ""))
    except ValueError:
        return None, "Nombre de nuits ou de personnes invalide."
    if not 1 <= nuits <= 3:
        return None, "Trois nuits maximum par réservation."
    if not 1 <= personnes <= 10:
        return None, "De 1 à 10 personnes par réservation (au-delà, contactez le gardien)."
    if (arrivee + datetime.timedelta(days=nuits)) > SEASON[1] + datetime.timedelta(days=1):
        return None, "Votre séjour dépasse la fin de la saison."
    return {"arrivee": arrivee, "nuits": nuits, "personnes": personnes}, None


def create_app(flag: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config["FLAG"] = flag if flag is not None else load_flag()
    users: dict[str, str] = {}
    lock = threading.Lock()

    @app.context_processor
    def inject_user():
        user = current_user()
        return {"user": user, "tier_label": tier_label(user) if user else None}

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/refuge")
    def refuge():
        return render_template("refuge.html")

    @app.get("/tarifs")
    def tarifs():
        return render_template("tarifs.html")

    @app.get("/acces")
    def acces():
        return render_template("acces.html")

    @app.get("/abonnement")
    def abonnement():
        return render_template("abonnement.html")

    @app.route("/inscription", methods=["GET", "POST"])
    def inscription():
        if request.method == "GET":
            return render_template("inscription.html")
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        error = None
        if not USERNAME_RE.match(username):
            error = "Identifiant : 3 à 32 caractères parmi lettres, chiffres, « . », « _ » et « - »."
        elif len(password) < 4:
            error = "Mot de passe : 4 caractères minimum."
        else:
            with lock:
                if username in users:
                    error = "Cet identifiant est déjà pris."
                else:
                    users[username] = generate_password_hash(password)
        if error:
            return render_template("inscription.html", error=error, username=username), 400
        return login_response(username, "randonneur")

    @app.route("/connexion", methods=["GET", "POST"])
    def connexion():
        if request.method == "GET":
            return render_template("connexion.html")
        username = request.form.get("username", "").strip()
        stored = users.get(username)
        if not stored or not check_password_hash(stored, request.form.get("password", "")):
            return render_template("connexion.html", error="Identifiants incorrects.", username=username), 401
        return login_response(username, "randonneur")

    @app.get("/deconnexion")
    def deconnexion():
        resp = make_response(redirect(url_for("index")))
        resp.delete_cookie(COOKIE, path="/")
        return resp

    @app.get("/compte")
    def compte():
        if not current_user():
            return redirect(url_for("connexion"))
        return render_template("compte.html")

    @app.route("/reservation", methods=["GET", "POST"])
    def reservation():
        user = current_user()
        if not user:
            return redirect(url_for("connexion"))
        if request.method == "GET":
            return render_template("reservation.html")
        if not is_habitue(user):
            return render_template("refus.html"), 403
        booking, error = parse_booking(request.form)
        if error:
            return render_template("reservation.html", error=error, form=request.form), 400
        return render_template("confirmation.html", booking=booking, flag=app.config["FLAG"])

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000)
