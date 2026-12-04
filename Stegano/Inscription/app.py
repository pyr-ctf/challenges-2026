import hashlib
import pathlib

from flask import Flask, render_template

APP_DIR = pathlib.Path(__file__).parent

# Baked into this team's own image at build time (Dockerfile ARG FLAG).
FLAG = (APP_DIR / "flag.txt").read_text().strip()

# The path players decode from the X-PYR-Ticket header of their credentials mail. Derived from
# the team's flag, so each team has its own and nothing links to it.
SECRET_PATH = "/" + hashlib.sha256(FLAG.encode()).hexdigest()[:8]

app = Flask(__name__)
app.url_map.strict_slashes = False


@app.route("/")
def index():
    return render_template("index.html")


@app.route(SECRET_PATH)
def secret():
    return render_template("flag.html", flag=FLAG)


@app.errorhandler(404)
def not_found(_):
    return render_template("index.html", not_found=True), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
