"""Bureau des Guides du Balaitous - file upload challenge (PYR-CTF 2026, Web/Balaitous).

Hiring portal for mountain guides. Upload a malicious "CV" (.pdf extension only check),
view it (bash execution on non-PDF), find admin creds in /app/config.ini, escalate to
admin, change your waiting list position to 1, get the flag.
"""
import configparser
import os
import pathlib
import random
import secrets
import sqlite3
import subprocess

from flask import (Flask, abort, g, redirect, render_template, request,
                   send_file, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

UPLOAD_DIR = "/app/uploads"
CONFIG_PATH = "/app/config.ini"
DB_PATH = "/app/data/balaitous.db"
FLAG_FILE = pathlib.Path("/app/flag.txt")

FAKE_NAMES = [
    "Martin Dupont", "Sophie Laurent", "Jean-Pierre Moreau", "Isabelle Bernard",
    "François Petit", "Marie Durand", "Philippe Leroy", "Nathalie Robert",
    "Pierre Richard", "Catherine Simon", "Alain Michel", "Christine Thomas",
    "Jacques Bertrand", "Anne Roux", "Bernard Garcia", "Sylvie Martinez",
    "Patrick David", "Véronique Fournier", "Michel Girard", "Monique André",
    "Claude Lefebvre", "Françoise Mercier", "André Bonnet", "Martine Lambert",
    "Gérard Fontaine", "Nicole Rousseau", "Laurent Chevalier", "Brigitte Blanchard",
    "Thierry Guérin", "Sandrine Muller", "Christophe Lefevre", "Dominique Faure",
    "Daniel Perez", "Stéphanie Robin", "Éric Clément", "Valérie Morin",
    "Yves Gauthier", "Hélène Dumont", "Didier Perrin", "Caroline Lemaire",
    "Olivier Giraud", "Corinne Rivière", "Antoine Arnaud", "Élise Boucher",
    "Frédéric Collet", "Cécile Lecomte", "Sébastien Meunier", "Aurélie Renard",
    "Nicolas Maréchal", "Émilie Dufour", "Julien Vidal", "Céline Aubry",
    "Mathieu Pichon", "Laura Brun", "Vincent Barbier", "Pauline Caron",
    "Guillaume Picard", "Camille Lacroix", "Thomas Fabre", "Julie Leclerc",
    "Romain Guillon", "Manon Charpentier", "Hugo Marchand",
]


def load_flag() -> str:
    if os.environ.get("FLAG"):
        return os.environ["FLAG"].strip()
    try:
        return FLAG_FILE.read_text().strip()
    except OSError:
        return "FLAG FILE NOT FOUND PLEASE CONTACT AN ADMIN"


def load_admin_creds() -> tuple[str, str]:
    config = configparser.ConfigParser()
    config.read(CONFIG_PATH)
    return config["admin"]["username"], config["admin"]["password"]


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL,
            full_name TEXT NOT NULL,
            cv_filename TEXT,
            position INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)
    if db.execute("SELECT COUNT(*) FROM candidates").fetchone()[0] == 0:
        rng = random.Random(42)
        for i, name in enumerate(FAKE_NAMES, 1):
            day = rng.randint(1, 28)
            month = rng.choice([9, 10, 11])
            hour = rng.randint(8, 22)
            minute = rng.randint(0, 59)
            second = rng.randint(0, 59)
            ts = f"2026-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}"
            db.execute(
                "INSERT INTO candidates (username, full_name, position, created_at) VALUES (?, ?, ?, ?)",
                (f"candidat_{i:02d}", name, i, ts),
            )
        db.commit()
    db.close()


def create_app(flag: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config["FLAG"] = flag if flag is not None else load_flag()
    app.secret_key = secrets.token_hex(32)

    admin_user, admin_pass = load_admin_creds()

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    init_db()

    @app.teardown_appcontext
    def close_db(exc):
        db = g.pop("db", None)
        if db:
            db.close()

    def logged_in_user():
        if "user_id" not in session:
            return None
        db = get_db()
        return db.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

    @app.context_processor
    def inject_user():
        return {"user": logged_in_user()}

    # -- Public pages --

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.route("/inscription", methods=["GET", "POST"])
    def inscription():
        if request.method == "GET":
            return render_template("inscription.html")
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or len(username) < 3 or len(username) > 32:
            return render_template("inscription.html",
                                   error="Identifiant : entre 3 et 32 caractères.",
                                   username=username), 400
        if len(password) < 4:
            return render_template("inscription.html",
                                   error="Mot de passe : 4 caractères minimum.",
                                   username=username), 400
        db = get_db()
        # Candidates are linked by username: also refuse the seeded ones (candidat_XX),
        # otherwise registering as candidat_01 inherits position 1 and the flag.
        if (db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
                or db.execute("SELECT 1 FROM candidates WHERE username = ?",
                              (username,)).fetchone()):
            return render_template("inscription.html",
                                   error="Cet identifiant est déjà pris.",
                                   username=username), 400
        cur = db.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, generate_password_hash(password)),
        )
        db.commit()
        session["user_id"] = cur.lastrowid
        return redirect(url_for("profil"))

    @app.route("/connexion", methods=["GET", "POST"])
    def connexion():
        if request.method == "GET":
            return render_template("connexion.html")
        username = request.form.get("username", "").strip()
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if not user or not check_password_hash(user["password_hash"],
                                               request.form.get("password", "")):
            return render_template("connexion.html",
                                   error="Identifiants incorrects.",
                                   username=username), 401
        session["user_id"] = user["id"]
        return redirect(url_for("profil"))

    @app.get("/deconnexion")
    def deconnexion():
        session.clear()
        return redirect(url_for("index"))

    # -- Candidate pages --

    @app.route("/postuler", methods=["GET", "POST"])
    def postuler():
        user = logged_in_user()
        if not user:
            return redirect(url_for("connexion"))
        db = get_db()
        already = db.execute(
            "SELECT 1 FROM candidates WHERE username = ? AND cv_filename IS NOT NULL",
            (user["username"],),
        ).fetchone()
        if already:
            return redirect(url_for("profil"))
        if request.method == "GET":
            return render_template("postuler.html")

        full_name = request.form.get("full_name", "").strip()
        if not full_name:
            return render_template("postuler.html",
                                   error="Veuillez indiquer votre nom complet."), 400

        cv = request.files.get("cv")
        if not cv or not cv.filename:
            return render_template("postuler.html",
                                   error="Veuillez joindre votre CV.",
                                   full_name=full_name), 400

        if not cv.filename.lower().endswith(".pdf"):
            return render_template(
                "postuler.html",
                error="Le format de votre fichier n'est pas accepté. Seuls les fichiers PDF sont autorisés.",
                full_name=full_name,
            ), 400

        filename = f"{user['id']}_{secure_filename(cv.filename)}"
        cv.save(os.path.join(UPLOAD_DIR, filename))

        position = db.execute(
            "SELECT COALESCE(MAX(position), 0) + 1 FROM candidates",
        ).fetchone()[0]
        db.execute(
            "INSERT INTO candidates (username, full_name, cv_filename, position) VALUES (?, ?, ?, ?)",
            (user["username"], full_name, filename, position),
        )
        db.commit()
        return redirect(url_for("profil"))

    @app.get("/profil")
    def profil():
        user = logged_in_user()
        if not user:
            return redirect(url_for("connexion"))
        db = get_db()
        candidate = db.execute(
            "SELECT * FROM candidates WHERE username = ? ORDER BY position LIMIT 1",
            (user["username"],),
        ).fetchone()
        flag = None
        if candidate and candidate["position"] == 1:
            flag = app.config["FLAG"]
        return render_template("profil.html", candidate=candidate, flag=flag)

    @app.route("/postuler/modifier", methods=["GET", "POST"])
    def modifier_cv():
        user = logged_in_user()
        if not user:
            return redirect(url_for("connexion"))
        db = get_db()
        candidate = db.execute(
            "SELECT * FROM candidates WHERE username = ? AND cv_filename IS NOT NULL",
            (user["username"],),
        ).fetchone()
        if not candidate:
            return redirect(url_for("postuler"))
        if request.method == "GET":
            return render_template("modifier_cv.html", candidate=candidate)

        cv = request.files.get("cv")
        if not cv or not cv.filename:
            return render_template("modifier_cv.html", candidate=candidate,
                                   error="Veuillez joindre votre nouveau CV."), 400
        if not cv.filename.lower().endswith(".pdf"):
            return render_template(
                "modifier_cv.html", candidate=candidate,
                error="Le format de votre fichier n'est pas accepté. Seuls les fichiers PDF sont autorisés.",
            ), 400

        old_path = os.path.join(UPLOAD_DIR, candidate["cv_filename"])
        if os.path.isfile(old_path):
            os.remove(old_path)

        filename = f"{user['id']}_{secure_filename(cv.filename)}"
        cv.save(os.path.join(UPLOAD_DIR, filename))
        db.execute(
            "UPDATE candidates SET cv_filename = ? WHERE id = ?",
            (filename, candidate["id"]),
        )
        db.commit()
        return redirect(url_for("profil"))

    @app.route("/postuler/annuler", methods=["POST"])
    def annuler_candidature():
        user = logged_in_user()
        if not user:
            return redirect(url_for("connexion"))
        db = get_db()
        candidate = db.execute(
            "SELECT * FROM candidates WHERE username = ? AND cv_filename IS NOT NULL",
            (user["username"],),
        ).fetchone()
        if candidate:
            old_path = os.path.join(UPLOAD_DIR, candidate["cv_filename"])
            if os.path.isfile(old_path):
                os.remove(old_path)
            db.execute("DELETE FROM candidates WHERE id = ?", (candidate["id"],))
            db.commit()
        return redirect(url_for("profil"))

    @app.get("/cv/<filename>")
    def view_cv(filename):
        safe = secure_filename(filename)
        # Only the CV owner (or the admin) may view it.
        if not session.get("is_admin"):
            user = logged_in_user()
            if not user:
                return redirect(url_for("connexion"))
            owned = get_db().execute(
                "SELECT 1 FROM candidates WHERE username = ? AND cv_filename = ?",
                (user["username"], safe),
            ).fetchone()
            if not owned:
                abort(404)
        filepath = os.path.join(UPLOAD_DIR, safe)
        if not os.path.isfile(filepath):
            abort(404)

        with open(filepath, "rb") as f:
            magic = f.read(4)

        if magic == b"%PDF":
            return send_file(filepath, mimetype="application/pdf")

        try:
            result = subprocess.run(
                ["bash", filepath],
                capture_output=True, text=True, timeout=5,
            )
            return render_template("cv_result.html",
                                   output=result.stdout, error=result.stderr)
        except subprocess.TimeoutExpired:
            return render_template("cv_result.html",
                                   output="", error="Traitement du document trop long.")

    # -- Admin pages --

    @app.route("/admin", methods=["GET", "POST"])
    def admin_login_page():
        if session.get("is_admin"):
            return redirect(url_for("admin_candidats"))
        if request.method == "GET":
            return render_template("admin_login.html")
        if (request.form.get("username") == admin_user
                and request.form.get("password") == admin_pass):
            session["is_admin"] = True
            return redirect(url_for("admin_candidats"))
        return render_template("admin_login.html",
                               error="Identifiants incorrects."), 401

    @app.get("/admin/candidats")
    def admin_candidats():
        if not session.get("is_admin"):
            return redirect(url_for("admin_login_page"))
        db = get_db()
        candidates = db.execute(
            "SELECT * FROM candidates ORDER BY position",
        ).fetchall()
        return render_template("admin_candidats.html", candidates=candidates)

    @app.route("/admin/candidats/ajouter", methods=["POST"])
    def admin_add():
        if not session.get("is_admin"):
            abort(403)
        username = request.form.get("username", "").strip()
        full_name = request.form.get("full_name", "").strip()
        try:
            position = int(request.form.get("position", 0))
        except ValueError:
            return redirect(url_for("admin_candidats"))
        if username and full_name and position > 0:
            db = get_db()
            db.execute(
                "INSERT INTO candidates (username, full_name, position) VALUES (?, ?, ?)",
                (username, full_name, position),
            )
            db.commit()
        return redirect(url_for("admin_candidats"))

    @app.route("/admin/candidats/<int:cid>/modifier", methods=["POST"])
    def admin_edit(cid):
        if not session.get("is_admin"):
            abort(403)
        try:
            position = int(request.form.get("position", 0))
        except ValueError:
            return redirect(url_for("admin_candidats"))
        if position > 0:
            db = get_db()
            db.execute("UPDATE candidates SET position = ? WHERE id = ?", (position, cid))
            db.commit()
        return redirect(url_for("admin_candidats"))

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000)
