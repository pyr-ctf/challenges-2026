import hashlib
import hmac
import pathlib
import re

from flask import Flask, abort, render_template, request, send_file

from quiz import LETTERS, layout, load_questions

APP_DIR = pathlib.Path(__file__).parent
IMAGES_DIR = APP_DIR / "images"

# Baked into this team's own image at build time (Dockerfile ARG FLAG), same convention as
# challenges/Template/ExampleDynamic. Unique per team, so it also seeds the quiz layout.
FLAG = (APP_DIR / "flag.txt").read_text().strip()

SLOTS = layout(FLAG, load_questions(APP_DIR / "questions.yml"))


def built_image(slot) -> pathlib.Path:
    # Photos are stored as <name>.jpg, whatever the extension in questions.yml.
    return IMAGES_DIR / pathlib.Path(slot.image).with_suffix(".jpg").name


_missing = [s.image for s in SLOTS if not built_image(s).is_file()]
if _missing:
    raise SystemExit(f"images listed in questions.yml but missing from images/: {_missing}")

app = Flask(__name__)

# The quiz never says whether the answers are right: every complete submission gets a flag,
# the team's real one if all answers are right, else a fake one of the same shape derived
# from the answers (HMAC keyed by the real flag, so stable for the same answers and useless
# to anyone else). CTFd is what validates it, and the ctfd_docker_plugin's progressive
# cooldown (cooldown.py, category Osint) is what throttles guessing: it lives in CTFd's
# database, so restarting the instance changes nothing.
_FLAG_SHAPE = re.compile(r"^(?P<head>.*-)(?P<tail>[0-9a-f]{12})\}$")


def flag_for(selected: dict[int, int]) -> str:
    if all(selected[s.position] == s.answer for s in SLOTS):
        return FLAG
    answers = "".join(LETTERS[selected[s.position]] for s in SLOTS)
    digest = hmac.new(FLAG.encode(), f"CaviarTour/fake|{answers}".encode(), hashlib.sha256).hexdigest()
    m = _FLAG_SHAPE.match(FLAG)
    fake = f"{m['head']}{digest[:12]}}}" if m else f"pyr-ctf{{{digest[:24]}}}"
    if fake == FLAG:  # 2^-48, but never hand out the real flag for wrong answers
        fake = f"{m['head'] if m else 'pyr-ctf{'}{digest[12:24]}}}"
    return fake


def render(status=None, selected=None, code=200, flag=None):
    return render_template(
        "index.html",
        slots=SLOTS,
        letters=LETTERS,
        status=status,
        selected=selected or {},
        flag=flag,
    ), code


@app.route("/")
def index():
    return render()


@app.route("/image/<int:position>")
def image(position: int):
    if not 1 <= position <= len(SLOTS):
        abort(404)
    # Served under its position only, so the original file name never leaks.
    return send_file(built_image(SLOTS[position - 1]), mimetype="image/jpeg",
                     download_name=f"photo_{position:02d}.jpg", max_age=3600)


@app.route("/submit", methods=["POST"])
def submit():
    selected = {}
    for slot in SLOTS:
        value = request.form.get(f"q{slot.position}", "")
        if value in ("0", "1", "2", "3"):
            selected[slot.position] = int(value)

    # Incomplete form: no flag, just ask again.
    if len(selected) != len(SLOTS):
        return render("incomplete", selected, 400)

    return render("done", selected, flag=flag_for(selected))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
