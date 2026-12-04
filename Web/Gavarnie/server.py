#!/usr/bin/env python3
"""Gavarnie : platformer multijoueur, une seule instance pour tout le CTF.

- GET /            -> le jeu (static/), le code d'équipe arrive dans l'URL (?code=...)
- GET /map.json    -> la carte (map.py)
- GET /ws          -> WebSocket : join, positions, snapshots des autres joueurs

Le client simule lui-même son mouvement (fluidité) et envoie sa position ; le serveur
vérifie chaque position contre les stats que le joueur a *déclarées* au join. C'est la
vulnérabilité du challenge : ces stats ne sont jamais bornées. Rien d'autre n'est
contournable : sans plateforme à moins d'un saut, on ne monte pas.

Flag : à la sortie (au-dessus de exit_y), le serveur renvoie le flag de l'équipe dont le
code a été passé au join (dist/<code>/flag.txt, comme Misc/Speleologie). Code absent ou
inconnu (ni code d'équipe, ni jetpack admin) : on peut regarder le cirque depuis la page
d'accueil, mais le join est refusé. À la première sortie de chaque équipe, le cirque est
remodelé : nouvelle carte (nouvelle graine), envoyée à tous.

2e challenge, la grotte de Casteret (même instance, ses propres codes : CAVE_DIST_DIR) :
seuls ses grimpeurs peuvent brouter le lichen au bord du puits, qui les rétrécit SHRINK_TIME.
C'est trop court pour le puits et la faille ; la vulnérabilité est une race condition dans
eat() (le cooldown n'est posé qu'après la mastication, une rafale d'« eat » cumule autant de
rétrécissements). Au fond de la salle, le registre de Casteret (cave_sign, comme le cairn)
donne le flag de la grotte. Les grimpeurs venus avec le code de Gavarnie voient le lichen et
les autres disparaître dans le puits, mais ne peuvent pas brouter. Sous terre, les stats du join ne servent à rien (vitesse et saut imposés).
"""
import asyncio
import hmac
import json
import math
import os
import random
import re
import secrets
import time
import unicodedata
from collections import deque
from pathlib import Path

from aiohttp import WSMsgType, web

import map as cirque

DIST_DIR = Path(os.getenv("DIST_DIR", "/challenge/dist"))
# Le 2e challenge (la grotte de Casteret) : même application, ses propres codes et flags
# (son dist/, monté en lecture seule depuis le dossier du challenge voisin).
CAVE_DIST_DIR = Path(os.getenv("CAVE_DIST_DIR", "/challenge/dist_grotte"))
# Test en local uniquement : aucun code requis, on est à la fois grimpeur du sommet et de la
# grotte, avec de faux flags. Jamais en prod (variable absente du compose).
LOCAL = os.getenv("GAVARNIE_LOCAL") == "1"
LOCAL_TEAM = ("local", "pyr-ctf{local-sommet}")
LOCAL_CAVE = ("local", "pyr-ctf{local-grotte}")
STATIC_DIR = Path(__file__).parent / "static"
PAGES_DIR = Path(__file__).parent / "pages"   # privé : servi seulement par les routes gardées
PORT = int(os.getenv("PORT", "8080"))
TICK = 1 / 15                     # snapshots (positions seules) envoyés aux clients, 15 Hz
MAX_PLAYERS = 400
MAX_WATCHERS = 600                # page d'inscription : on regarde le cirque avant de jouer
MAX_UPDATES_PER_S = 40            # le client en envoie 20 ; au-delà on ignore
RICKROLL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

CODE_RE = re.compile(r"^[0-9a-f]{12}$")   # secrets.token_hex(6), rejette tout chemin
# Jetpack des admins : un code de 16 hexa (jamais un code d'équipe, qui en fait 12), secret,
# hors du repo et du JS public (fichier env, voir docker-compose.yml).
def _secret(name: str) -> str:
    v = os.getenv(name, "").strip().lower()
    return v if re.fullmatch(r"[0-9a-f]{16}", v) else ""


JETPACK_CODE = _secret("GAVARNIE_JETPACK_CODE")
# Debug des orgas (cairn) : ?debug=<16 hexa> fait apparaître sur la brèche, à côté du cairn, pour
# tester la résolution (signature, registre, flag de l'équipe de ?code=). Sans remodelage,
# sans inscription au registre public ni au classement.
CAIRN_CODE = _secret("GAVARNIE_CAIRN_CODE")
# Debug persévérance : ?debug=<GAVARNIE_PERSEVERANCE_CODE> fait apparaître sur le replat « Pied de la
# Brèche » (le plus haut point atteignable sans tricher), stats relevées par le serveur
# (jump 1000) pour sauter sur la brèche ; montre aussi le message de persévérance.
PERSEVERANCE_CODE = _secret("GAVARNIE_PERSEVERANCE_CODE")
PERSEVERANCE_STATS = {"speed": 220.0, "jump": 1000.0, "gravity": 1400.0}
# Debug grotte (tester Casteret) : ?code=<code Casteret d'une équipe de test>&debug=
# <GAVARNIE_GROTTE_CODE>. Au fond du cirque, jetpack en surface (sous terre, les règles de
# la grotte restent), et chaque brin de lichen rétrécit GROTTE_SHRINK au lieu de SHRINK_TIME.
# Vrai flag, rien de public (comme les autres debug).
GROTTE_CODE = _secret("GAVARNIE_GROTTE_CODE")
GROTTE_SHRINK = 300.0
PSEUDO_RE = re.compile(r"^[\w .\-']{2,16}$")
BANNED = ("admin", "orga", "nigg", "pute", "hitler", "nazi", "fdp", "salope")
COLOR_RE = re.compile(r"^#[0-9a-f]{6}$")
DEFAULT_COLOR = "#c8553d"
SCHOOLS = {s["slug"] for s in json.loads((STATIC_DIR / "schools" / "schools.json").read_text())}

MAP = cirque.MAP                  # remplacée par set_map() à chaque remodelage
PW, PH = MAP["player"]["w"], MAP["player"]["h"]
EXIT_Y = MAP["exit_y"]            # identique pour toutes les graines
SPAWN = (MAP["width"] / 2 - PW / 2, MAP["platforms"][0]["y"] - PH)
# Le registre du sommet, dans la boîte du cairn de la brèche (world.js, cairn() : -3,5 unités
# du centre, soit x = 330 px) : il faut être posé sur la brèche à côté du cairn et signer 2 s.
CAIRN_X = MAP["width"] / 2 - 3.5 / 0.05
CAIRN_REACH = 70
SIGN_TIME = 2.0
HEIGHT_TOLERANCE = 1.15           # marge sur jump²/2g (intégration côté client, latence)
HEIGHT_SLACK = 8
# La grotte. Le lichen : on le broute (MUNCH_TIME), il rétrécit SHRINK_TIME, il repousse en
# LICHEN_COOLDOWN. Puits + faille demandent ~15 s : un seul brin ne suffit pas.
F_Y = cirque.FLOOR_Y
SW, SH = cirque.SMALL_W, cirque.SMALL_H
MUNCH_TIME = 0.6
SHRINK_TIME = 5.0
# Test en local uniquement (avec GAVARNIE_LOCAL=1) : un brin rétrécit bien plus longtemps,
# pour visiter la grotte sans la race.
if LOCAL and os.getenv("GAVARNIE_LOCAL_SHRINK"):
    SHRINK_TIME = float(os.getenv("GAVARNIE_LOCAL_SHRINK"))
LICHEN_COOLDOWN = 60.0
GROW_GRACE = 0.5      # le client annonce lui-même sa fin de lichen (« grow ») ; sinon on la force
SURFACE = (cirque.HOLE["x"] + cirque.HOLE["w"] + 14, F_Y - PH)   # recraché : à côté du trou

players: dict[str, dict] = {}     # id -> état, tout dans une seule boucle asyncio
watchers: set = set()             # sockets encore sur la page d'inscription (spectateurs)
events: list[dict] = []           # happenings en cours (vent, orage...), voir event_loop()
teams_out: set[str] = set()       # équipes déjà sorties (une seule régénération chacune)
register: deque = deque(maxlen=50)   # dernières signatures du registre : [pseudo, école, heure]
cave_register: deque = deque(maxlen=50)   # idem, le registre de la grotte de Casteret
# Classement des plus hautes altitudes atteintes (depuis le démarrage du serveur, joueurs
# partis compris). N'y entrent ni les stats modifiées, ni les jetpacks ; on en sort en signant.
records: dict[str, dict] = {}
MAX_RECORDS = 5000

# ~600 corniches x 400 joueurs x 20 Hz : on indexe les plateformes par hauteur (au pixel).
PLATS_BY_Y: dict[int, list] = {}


def set_map(m: dict) -> None:
    global MAP
    MAP = m
    PLATS_BY_Y.clear()
    for p in m["platforms"]:
        for dy in range(-3, 4):
            PLATS_BY_Y.setdefault(p["y"] + dy, []).append(p)


set_map(MAP)


def plat_x(p: dict, t: float) -> float:
    """x d'une corniche à l'instant t (horloge du serveur, même formule que le client)."""
    if p["kind"] != "moving":
        return p["x"]
    return p["x"] + p["amp"] * math.sin(2 * math.pi * t / p["period"] + p["phase"])



def log(event: str, **fields) -> None:
    """Une ligne JSON par évènement sur stdout (collectée par alloy -> Loki)."""
    print(json.dumps({"event": event, **fields}, ensure_ascii=False), flush=True)


def lookup_team(code: str):
    """code d'équipe -> (team_id, flag), ou None."""
    if not isinstance(code, str) or not CODE_RE.match(code):
        return None
    team_dir = DIST_DIR / code
    try:
        flag = (team_dir / "flag.txt").read_text().strip()
        team_id = os.readlink(team_dir)
    except OSError:
        return None
    return (team_id, flag) if flag else None


def lookup_cave(code: str):
    """code du challenge de la grotte -> (team_id, flag), ou None."""
    if not isinstance(code, str) or not CODE_RE.match(code):
        return None
    team_dir = CAVE_DIST_DIR / code
    try:
        flag = (team_dir / "flag.txt").read_text().strip()
        team_id = os.readlink(team_dir)
    except OSError:
        return None
    return (team_id, flag) if flag else None


def clean_pseudo(raw) -> str | None:
    if not isinstance(raw, str):
        return None
    pseudo = unicodedata.normalize("NFC", raw).strip()
    if not PSEUDO_RE.match(pseudo):
        return None
    folded = re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", pseudo).lower())
    if any(b in folded for b in BANNED):
        return None
    return pseudo


def parse_stats(raw) -> dict | None:
    """Stats déclarées par le client. VULNÉRABILITÉ VOULUE : seules la forme et la
    finitude sont vérifiées, jamais les valeurs. Ne pas « corriger »."""
    if not isinstance(raw, dict):
        return None
    stats = {}
    for key, default in MAP["default_stats"].items():
        v = raw.get(key, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            return None
        if v <= 0 or v > 1e6:
            return None
        stats[key] = float(v)
    return stats


def max_jump(stats: dict) -> float:
    return stats["jump"] ** 2 / (2 * stats["gravity"])


def standing_on(x: float, y: float, pw: float = PW, ph: float = PH):
    """Plateforme sous les pieds (y = haut de la boîte du joueur), ou None. Corniche
    mouvante : la position du client date de la latence (+ l'écart d'horloge), d'où une
    marge proportionnelle à sa vitesse max. Elle ne compte que pour le « dernier sol », la
    hauteur reste vérifiée par check_move()."""
    bottom, now = y + ph, time.time()
    for p in PLATS_BY_Y.get(round(bottom), ()):
        tol = p["amp"] * 2 * math.pi / p["period"] * 0.6 + 6 if p["kind"] == "moving" else 0
        px = plat_x(p, now)
        if abs(bottom - p["y"]) <= 3 and x + pw > px - tol and x < px + p["w"] + tol:
            return p
    return None


def ground_below(y: float) -> float:
    """Après un remodelage : le haut de la plateforme la plus haute à ou sous ces pieds."""
    best = MAP["platforms"][0]["y"]
    for p in MAP["platforms"]:
        if p["y"] >= y + PH - 3:
            best = min(best, p["y"])
    return best


def matches(secret: str, code) -> bool:
    return bool(secret) and isinstance(code, str) and hmac.compare_digest(code.strip().lower().encode(), secret.encode())


def is_jetpack(code) -> bool:
    return matches(JETPACK_CODE, code)


CODE_ERROR = "Lien d'équipe manquant ou invalide : ouvre Gavarnie depuis le challenge sur le CTFd."


def code_allowed(code) -> bool:
    """Seuls un code d'équipe connu (sommet ou grotte) ou le jetpack des admins permettent
    d'entrer."""
    return LOCAL or is_jetpack(code) or lookup_team(code) is not None or lookup_cave(code) is not None


def box(pl: dict) -> tuple:
    return (SW, SH) if pl["small"] else (PW, PH)


def underground(y: float, ph: float) -> bool:
    return y + ph > F_Y + 0.5


def segment_open(x0, y0, x1, y1, w, h) -> bool:
    """La boîte peut-elle glisser de (x0, y0) à (x1, y1) sans traverser la roche ?"""
    n = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / 3))
    return all(cirque.box_open(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n, w, h) for k in range(1, n + 1))


def cave_standing(x: float, y: float, pw: float, ph: float) -> bool:
    """Sous terre : posé sur la roche (rien d'ouvert juste sous les pieds)."""
    feet = y + ph
    return not (cirque.point_open(x + 0.5, feet + 1) or cirque.point_open(x + pw - 0.5, feet + 1))


def near_lichen(pl: dict) -> bool:
    pw, ph = box(pl)
    li = cirque.LICHEN
    return abs(pl["y"] + ph - F_Y) <= 3 and abs(pl["x"] + pw / 2 - li["x"]) <= li["reach"]


def near_rope(pl: dict) -> bool:
    pw, ph = box(pl)
    r = cirque.ROPE
    return abs(pl["y"] + ph - cirque.CAVE_BOTTOM) <= 3 and abs(pl["x"] + pw / 2 - r["x"]) <= r["reach"]


def near_book(pl: dict) -> bool:
    pw, ph = box(pl)
    b = cirque.BOOK
    return abs(pl["y"] + ph - cirque.CAVE_BOTTOM) <= 3 and abs(pl["x"] + pw / 2 - b["x"]) <= b["reach"]


def at_cairn(x: float, y: float) -> bool:
    """Posé sur la brèche, à portée de la boîte du registre."""
    return abs(y + PH - EXIT_Y) <= 3 and abs(x + PW / 2 - CAIRN_X) <= CAIRN_REACH


def leaderboard() -> list:
    top = sorted((r for r in records.values() if not r["out"]), key=lambda r: r["best"])[:10]
    return [[r["pseudo"], r["school"], round(r["best"]), int(r["crown"])] for r in top]


def plateau() -> dict:
    """Le replat sous la brèche : le plus haut point atteignable sans tricher."""
    return next(p for p in MAP["platforms"] if p["kind"] == "plateau")


def clean_color(raw) -> str:
    return raw.lower() if isinstance(raw, str) and COLOR_RE.match(raw.lower()) else DEFAULT_COLOR


def check_move(pl: dict, x: float, y: float) -> str | None:
    """None si la position est plausible avec les stats déclarées, sinon la raison."""
    pw, ph = box(pl)
    if not (0 <= x <= MAP["width"] - pw) or not (-2000 <= y <= cirque.CAVE_BOTTOM - ph):
        return "hors du cirque"
    stats = pl["stats"]
    if underground(pl["y"], ph) or underground(y, ph):
        # Sous terre, rien des stats du join : la roche (sur tout le trajet), une vitesse de
        # reptation et un saut par défaut imposés par le serveur.
        if not segment_open(pl["x"], pl["y"], x, y, pw, ph):
            return "la roche ne se traverse pas"
        now = time.monotonic()
        rate = cirque.CRAWL_SPEED if pl["small"] else MAP["default_stats"]["speed"]
        pl["xb"] = min(rate * 0.8, pl["xb"] + (now - pl["xb_t"]) * rate * 1.3)
        pl["xb_t"] = now
        dx = abs(x - pl["x"])
        if dx > pl["xb"] + 0.5:
            return "pas si vite sous terre"
        pl["xb"] -= dx
        stats = MAP["default_stats"]
    elif pl["jetpack"] or pl["fly"]:
        return None
    # Seule vérification qui compte : on ne peut pas monter plus haut qu'un saut au-dessus
    # du dernier sol réellement touché (vérifié sur la carte, pas sur la parole du client).
    climb = pl["ground"] - (y + ph)
    allowed = max_jump(stats) * HEIGHT_TOLERANCE + HEIGHT_SLACK
    if climb > allowed:
        s = stats
        return (f"mouvement impossible : avec jump={s['jump']:g} et gravity={s['gravity']:g}, "
                f"tu ne montes pas de plus de {allowed:.0f} px (tu demandes {climb:.0f} px)")
    return None


async def ws_handler(request: web.Request) -> web.WebSocketResponse:
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=2048)
    await ws.prepare(request)
    ip = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[-1].strip()
    pid = None
    try:
        # Avant le join, la page d'inscription peut regarder (« watch ») : elle reçoit les
        # positions et les happenings, sans joueur. Un join refusé (pseudo...) ne ferme pas
        # la connexion : on renvoie l'erreur et on attend le suivant.
        watching = False
        while True:
            msg = await (ws.receive() if watching else asyncio.wait_for(ws.receive(), timeout=30))
            if msg.type != WSMsgType.TEXT:
                return ws
            try:
                data = json.loads(msg.data)
            except ValueError:
                data = {}
            kind = data.get("type") if isinstance(data, dict) else None
            if kind == "watch" and not watching:
                if len(watchers) >= MAX_WATCHERS:
                    await ws.send_json({"type": "error", "msg": "trop de spectateurs"})
                    return ws
                # Sans code valide, rien du challenge : pas même les autres grimpeurs (la page
                # d'accueil leurre, lobby.html, ne se connecte d'ailleurs jamais).
                if not code_allowed(data.get("code")):
                    await ws.send_json({"type": "error", "msg": CODE_ERROR})
                    return ws
                watching = True
                watchers.add(ws)
                await ws.send_json({"type": "watching", "now": time.time(), "seed": MAP["seed"], "board": leaderboard(),
                                    "events": [e for e in events if e["until"] > time.time()],
                                    "roster": [roster_entry(i, p) for i, p in players.items()]})
                continue
            if kind != "join":
                await ws.send_json({"type": "error", "msg": "join attendu"})
                if watching:
                    continue
                return ws
            pseudo = clean_pseudo(data.get("pseudo"))
            stats = parse_stats(data.get("stats"))
            if not code_allowed(data.get("code")):
                err = CODE_ERROR
            elif not pseudo:
                err = "pseudo invalide (2-16 caractères : lettres, chiffres, espace . - _ ')"
            elif not stats:
                err = "stats invalides"
            elif len(players) >= MAX_PLAYERS:
                err = "le cirque est plein, réessaie plus tard"
            else:
                break
            await ws.send_json({"type": "error", "msg": err})
            if not watching:
                return ws
        watchers.discard(ws)

        jetpack = is_jetpack(data.get("code"))
        team = None if jetpack else lookup_team(data.get("code"))
        cave = None if jetpack else lookup_cave(data.get("code"))
        if LOCAL and not jetpack:
            team, cave = LOCAL_TEAM, LOCAL_CAVE
        school = data.get("school") if data.get("school") in SCHOOLS else ""
        color = clean_color(data.get("color"))
        perseverance = matches(PERSEVERANCE_CODE, data.get("debug"))
        grotte = matches(GROTTE_CODE, data.get("debug"))
        debug = perseverance or grotte or matches(CAIRN_CODE, data.get("debug"))
        pid = secrets.token_hex(4)
        if perseverance:
            pp = plateau()
            stats = dict(PERSEVERANCE_STATS)
            x, y = pp["x"] + pp["w"] / 2 - PW / 2, pp["y"] - PH
        elif grotte:
            x, y = SPAWN
        elif debug:
            x, y = CAIRN_X - PW / 2, EXIT_Y - PH
        else:
            x, y = SPAWN
        pl = players[pid] = {
            "ws": ws, "pseudo": pseudo, "stats": stats, "team": team, "school": school, "color": color,
            "jetpack": jetpack, "sign_t": None, "debug": debug, "persevered": False,
            # debug grotte : vole comme le jetpack, mais garde son flag (le jetpack, lui, n'en a pas).
            "fly": grotte, "shrink": GROTTE_SHRINK if grotte else SHRINK_TIME,
            "x": x, "y": y, "ground": y + PH, "won": False,
            "best": y, "bucket": MAX_UPDATES_PER_S, "bucket_t": time.monotonic(),
            # La grotte : rétréci jusqu'à small_until (horloge du serveur), lichen de nouveau
            # disponible à lichen_ready (monotonic), budget de déplacement horizontal sous terre.
            "cave": cave, "small": False, "small_until": 0.0, "lichen_ready": 0.0,
            "xb": 0.0, "xb_t": time.monotonic(), "in_chamber": False, "cave_sign_t": None, "cave_won": False,
        }
        log("join", id=pid, pseudo=pseudo, team=team[0] if team else None, cave_team=cave[0] if cave else None, ip=ip, school=school, jetpack=jetpack, debug=debug,
            stats=stats, tampered=stats != MAP["default_stats"])
        if stats == MAP["default_stats"] and not jetpack and not debug and len(records) < MAX_RECORDS:
            records[pid] = {"pseudo": pseudo, "school": school, "best": y + PH, "out": False, "crown": False}
        await ws.send_json({"type": "welcome", "id": pid, "x": x, "y": y, "stats": stats, "jetpack": jetpack or grotte,
                            "board": leaderboard(), "cairn_x": CAIRN_X, "cairn_reach": CAIRN_REACH, "sign_time": SIGN_TIME,
                            "now": time.time(), "seed": MAP["seed"],
                            "cave": cirque.cave_info() if cave else None,
                            "events": [e for e in events if e["until"] > time.time()],
                            "roster": [roster_entry(i, p) for i, p in players.items()]})
        await broadcast({"type": "roster_add", "p": roster_entry(pid, pl)})
        if perseverance:
            await ws.send_json({"type": "persevered", "debug": True})

        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                break
            now = time.monotonic()
            pl["bucket"] = min(MAX_UPDATES_PER_S, pl["bucket"] + (now - pl["bucket_t"]) * MAX_UPDATES_PER_S)
            pl["bucket_t"] = now
            if pl["bucket"] < 1:
                continue
            pl["bucket"] -= 1
            try:
                data = json.loads(msg.data)
                kind = data.get("type")
            except (ValueError, AttributeError):
                continue
            if kind in ("sign_start", "sign"):
                await sign(pl, pid, ip, kind)
                continue
            if kind == "eat":
                # Brouter prend MUNCH_TIME : on ne bloque pas la boucle (les positions
                # continuent d'arriver pendant qu'on mâche).
                asyncio.create_task(eat(pl, pid, ip))
                continue
            if kind == "grow":
                await shrink_expiry(pl, pid, asked=True)
                continue
            if kind == "rope":
                await rope(pl, pid)
                continue
            if kind in ("cave_sign_start", "cave_sign"):
                await cave_sign(pl, pid, ip, kind)
                continue
            if kind == "cave_register_get":
                if pl["cave_won"]:
                    await ws.send_json({"type": "cave_register", "entries": list(cave_register)})
                continue
            if kind == "register_get":   # rouvrir le registre : seulement après l'avoir signé
                if pl["won"] and not pl["jetpack"] and pl["team"]:
                    await ws.send_json({"type": "register", "entries": list(register)})
                continue
            try:
                x, y = float(data["x"]), float(data["y"])
            except (KeyError, TypeError, ValueError):
                continue
            if kind != "pos" or not (math.isfinite(x) and math.isfinite(y)):
                continue
            await shrink_expiry(pl, pid)
            reason = check_move(pl, x, y)
            if reason:
                await ws.send_json({"type": "correction", "x": pl["x"], "y": pl["y"], "reason": reason})
                continue
            pl["x"], pl["y"] = x, y
            pw, ph = box(pl)
            if underground(y, ph):
                if cave_standing(x, y, pw, ph):
                    pl["ground"] = y + ph
                if not pl["in_chamber"] and y >= cirque.CHAMBER[1]:
                    pl["in_chamber"] = True
                    log("cave_chamber", id=pid, pseudo=pl["pseudo"], team=pl["cave"][0] if pl["cave"] else None, ip=ip)
                continue
            if standing_on(x, y, pw, ph):
                pl["ground"] = y + ph
            pl["best"] = min(pl["best"], y)
            rec = records.get(pid)
            if rec and not rec["out"] and y + PH < rec["best"] and standing_on(x, y):
                rec["best"] = y + PH          # une altitude où l'on s'est posé, pas le haut d'un saut
            # Arrivé au pied de la brèche sans s'être dopé : bravo, et une couronne au classement.
            if rec and not rec["crown"] and not pl["persevered"]:
                on = standing_on(x, y)
                if on and on["kind"] == "plateau":
                    pl["persevered"] = rec["crown"] = True
                    rec["best"] = min(rec["best"], y + PH)
                    log("persevered", id=pid, pseudo=pl["pseudo"], ip=ip)
                    await ws.send_json({"type": "persevered"})
                    await broadcast({"type": "crowned", "pseudo": pl["pseudo"]})
            if pl["sign_t"] is not None and not at_cairn(x, y):
                pl["sign_t"] = None
                await ws.send_json({"type": "sign_cancel"})
    except asyncio.TimeoutError:
        pass
    finally:
        watchers.discard(ws)
        if pid:
            gone = players.pop(pid, None)
            if gone:
                log("leave", id=pid, pseudo=gone["pseudo"], best_height=round(SPAWN[1] - gone["best"]))
                await broadcast({"type": "roster_del", "id": pid})
    return ws


async def eat(pl: dict, pid: str, ip: str) -> None:
    """Brouter le lichen (grimpeurs de la grotte seulement ; les autres : rien, en silence).
    Rétrécit SHRINK_TIME ; brouté alors qu'on est déjà petit, ça prolonge d'autant."""
    ws = pl["ws"]
    if not pl["cave"] or pl["jetpack"]:
        return
    if not near_lichen(pl):
        await ws.send_json({"type": "eat_refused", "reason": "Pas de lichen ici."})
        return
    if time.monotonic() < pl["lichen_ready"]:
        left = pl["lichen_ready"] - time.monotonic()
        await ws.send_json({"type": "eat_refused", "reason": f"Tu as tout brouté : le lichen repousse (encore {left:.0f} s)."})
        return
    await ws.send_json({"type": "munching", "duration": MUNCH_TIME})
    await asyncio.sleep(MUNCH_TIME)
    if players.get(pid) is not pl:
        return
    pl["lichen_ready"] = time.monotonic() + LICHEN_COOLDOWN
    now = time.time()
    pl["small_until"] = max(pl["small_until"], now) + pl["shrink"]
    if not pl["small"]:
        # Rétréci au bord du puits : on glisse dedans (centré sur la bouche, pieds au sol).
        pl["small"] = True
        pl["x"] = cirque.HOLE["x"] + (cirque.HOLE["w"] - SW) / 2
        pl["y"] = F_Y - SH
        pl["ground"] = F_Y
        pl["xb"], pl["xb_t"] = 0.0, time.monotonic()
    log("lichen", id=pid, pseudo=pl["pseudo"], team=pl["cave"][0], ip=ip, until=round(pl["small_until"] - now, 1))
    await ws.send_json({"type": "small", "until": pl["small_until"], "x": pl["x"], "y": pl["y"]})


async def shrink_expiry(pl: dict, pid: str, asked: bool = False) -> None:
    """Fin du lichen : on reprend sa taille, si la roche le permet ; sinon la faille nous
    recrache dehors. Le client l'annonce (asked, dans l'ordre de ses positions, donc sans
    boîte décalée) ; à défaut, le serveur la force GROW_GRACE après l'échéance."""
    if not pl["small"]:
        return
    if time.time() < pl["small_until"] - (0.3 if asked else -GROW_GRACE):
        return
    pl["small"] = False
    bx = min(max(pl["x"] - (PW - SW) / 2, 0), MAP["width"] - PW)
    by = pl["y"] - (PH - SH)
    if cirque.box_open(bx, by, PW, PH):
        pl["x"], pl["y"] = bx, by
        await pl["ws"].send_json({"type": "grow", "x": bx, "y": by})
        return
    pl["x"], pl["y"] = SURFACE
    pl["ground"] = F_Y
    pl["in_chamber"] = False
    log("cave_expelled", id=pid, pseudo=pl["pseudo"])
    await pl["ws"].send_json({"type": "expelled", "x": pl["x"], "y": pl["y"],
                              "reason": "Tu reprends ta taille dans la faille… qui te recrache dehors, couvert de boue."})


async def rope(pl: dict, pid: str) -> None:
    """La corde au fond de la salle : on remonte au fond du cirque, à côté du trou."""
    if not near_rope(pl):
        return
    pl["small"], pl["small_until"] = False, 0.0
    pl["x"], pl["y"] = SURFACE
    pl["ground"] = F_Y
    pl["in_chamber"] = False
    await pl["ws"].send_json({"type": "surfaced", "x": pl["x"], "y": pl["y"]})


async def cave_sign(pl: dict, pid: str, ip: str, kind: str) -> None:
    """Le registre de Casteret, au fond de la salle : comme celui du sommet, cave_sign_start
    à côté, puis cave_sign au moins SIGN_TIME plus tard. La position a été vérifiée pas à pas
    (roche, reptation) : on n'arrive ici que par le puits et la faille."""
    ws = pl["ws"]
    if not pl["cave"] or pl["jetpack"] or pl["cave_won"]:
        return
    if not near_book(pl):
        pl["cave_sign_t"] = None
        await ws.send_json({"type": "sign_refused", "reason": "Approche-toi du registre pour le signer."})
        return
    if kind == "cave_sign_start":
        pl["cave_sign_t"] = time.monotonic()
        await ws.send_json({"type": "signing", "duration": SIGN_TIME})
        return
    if pl["cave_sign_t"] is None or time.monotonic() - pl["cave_sign_t"] < SIGN_TIME - 0.2:
        await ws.send_json({"type": "sign_refused", "reason": "Prends le temps de signer."})
        return
    pl["cave_won"] = True
    if not pl["debug"]:   # les tests des orgas : le vrai flag, mais pas de trace publique
        cave_register.appendleft([pl["pseudo"], pl["school"], time.time()])
    log("cave_win", id=pid, pseudo=pl["pseudo"], team=pl["cave"][0], ip=ip, debug=pl["debug"])
    await ws.send_json({"type": "cave_win", "flag": pl["cave"][1], "register": list(cave_register)})


def roster_entry(pid: str, p: dict) -> list:
    """Ce qui ne change pas d'un joueur : envoyé une fois, pas dans chaque snapshot."""
    return [pid, p["pseudo"], p["color"], p["school"], int(p["jetpack"])]


async def sign(pl: dict, pid: str, ip: str, kind: str) -> None:
    """Le registre du sommet : sign_start (posé à côté du cairn), puis sign au moins
    SIGN_TIME plus tard, sans avoir bougé de là. Tout est vérifié ici, sur la dernière
    position validée par check_move()."""
    ws = pl["ws"]
    if pl["won"]:
        return
    if pl["jetpack"]:
        await ws.send_json({"type": "sign_refused", "reason": "Le registre ne se signe pas en jetpack."})
        return
    if not at_cairn(pl["x"], pl["y"]):
        pl["sign_t"] = None
        await ws.send_json({"type": "sign_refused", "reason": "Approche-toi du cairn pour signer le registre."})
        return
    if kind == "sign_start":
        pl["sign_t"] = time.monotonic()
        await ws.send_json({"type": "signing", "duration": SIGN_TIME})
        return
    if pl["sign_t"] is None or time.monotonic() - pl["sign_t"] < SIGN_TIME - 0.2:
        await ws.send_json({"type": "sign_refused", "reason": "Prends le temps de signer."})
        return
    pl["won"] = True
    await win(pl, pid, ip)


async def win(pl: dict, pid: str, ip: str) -> None:
    team = pl["team"]
    if pl["jetpack"]:   # un admin : ni flag, ni rickroll, ni remodelage
        await pl["ws"].send_json({"type": "win", "admin": True})
        log("win", id=pid, pseudo=pl["pseudo"], jetpack=True, ip=ip)
        await broadcast({"type": "summit", "pseudo": pl["pseudo"]})
        return
    if pid in records:
        records[pid]["out"] = True
    if pl["debug"]:   # test des orgas : le vrai flag, mais rien de public ni de remodelage
        if team:
            await pl["ws"].send_json({"type": "win", "flag": team[1], "register": list(register)})
        else:
            await pl["ws"].send_json({"type": "win", "redirect": RICKROLL})
        log("win", id=pid, pseudo=pl["pseudo"], team=team[0] if team else None, ip=ip, debug=True)
        return
    if team:
        register.appendleft([pl["pseudo"], pl["school"], time.time()])
        await pl["ws"].send_json({"type": "win", "flag": team[1], "register": list(register)})
    else:
        await pl["ws"].send_json({"type": "win", "redirect": RICKROLL})
    log("win", id=pid, pseudo=pl["pseudo"], team=team[0] if team else None, ip=ip,
        stats=pl["stats"], valid_code=bool(team))
    await broadcast({"type": "summit", "pseudo": pl["pseudo"]})
    if team and team[0] not in teams_out:
        teams_out.add(team[0])
        await remodel(team[0])


async def remodel(team_id: str) -> None:
    """Une équipe vient de sortir : nouveau parcours pour tout le monde. Chacun garde son
    altitude et tombe sur la nouvelle corniche la plus proche ; son « dernier sol » est
    recalé dessus, pour que check_move() reste juste."""
    set_map(cirque.build(random.getrandbits(32)))
    for p in players.values():
        if not p["won"]:
            p["ground"] = ground_below(p["y"])
    log("remodel", team=team_id, seed=MAP["seed"])
    await broadcast({"type": "newmap", "map": MAP})


async def broadcast(payload: dict) -> None:
    text = json.dumps(payload, ensure_ascii=False)
    for sock in [p["ws"] for p in players.values()] + list(watchers):
        try:
            await sock.send_str(text)
        except (ConnectionError, RuntimeError):
            pass


async def board_loop(app: web.Application) -> None:
    last = None
    while True:
        await asyncio.sleep(2)
        board = leaderboard()
        if board != last:
            last = board
            await broadcast({"type": "board", "top": board})


async def snapshot_loop(app: web.Application) -> None:
    while True:
        await asyncio.sleep(TICK)
        if not players:
            continue
        for pid, p in list(players.items()):
            await shrink_expiry(p, pid)
        # t : horloge du serveur, pour que les clients interpolent les autres joueurs.
        await broadcast({"type": "snap", "t": round(time.time(), 3), "players": [
            [pid, round(p["x"]), round(p["y"]), int(p["won"]), int(p["small"])] for pid, p in players.items()
        ]})


async def event_loop(app: web.Application) -> None:
    """Les happenings du cirque, les mêmes pour tout le monde au même moment. Le serveur
    ne fait que les annoncer : leurs effets (vent, chute de pierres) sont appliqués par
    chaque client à son propre joueur, et ne touchent que l'horizontale ou font tomber,
    donc rien ici ne change ce que vérifie check_move()."""
    while True:
        await asyncio.sleep(random.uniform(18, 40))
        now = time.time()
        events[:] = [e for e in events if e["until"] > now]
        climbers = [p for p in players.values() if not p["won"]]
        kinds = ["wind", "wind", "gypaete", "storm", "isard"]
        if climbers:
            kinds += ["rockfall", "rockfall", "rockfall"]
        kind = random.choice(kinds)
        ev = {"kind": kind, "at": now}
        if kind == "wind":
            # Rafale au-dessus des Gradins : plus forte en altitude (côté client).
            ev.update(dir=random.choice((-1, 1)), strength=round(random.uniform(40, 110)),
                      min_progress=0.25, until=now + random.uniform(4, 9))
        elif kind == "storm":
            ev.update(until=now + random.uniform(25, 50))
        elif kind == "gypaete":
            ev.update(dir=random.choice((-1, 1)), until=now + 12)
        elif kind == "isard":
            ev.update(until=now + 10)
        elif kind == "rockfall":
            # Une colonne de pierres qui part ~1 écran au-dessus d'un grimpeur au hasard.
            target = random.choice(climbers)
            ev.update(x=round(min(max(target["x"] + random.uniform(-120, 120), 0), MAP["width"] - 40)),
                      y=round(target["y"] - random.uniform(500, 700)), count=random.randint(3, 7),
                      until=now + 8)
        events.append(ev)
        log("happening", **{k: v for k, v in ev.items() if k not in ("at", "until")})
        await broadcast({"type": "event", **ev})


async def on_startup(app: web.Application) -> None:
    app["snapshots"] = asyncio.create_task(snapshot_loop(app))
    app["events"] = asyncio.create_task(event_loop(app))
    app["board"] = asyncio.create_task(board_loop(app))


# Sans code valide (ni équipe, ni jetpack), on ne découvre rien du challenge avant l'heure :
# « / » sert une page d'accueil leurre (même menu, bouton grisé, décor du bas du cirque, sans
# carte réelle, sans stats, sans WebSocket), et game.js, /map.json et /ws refusent.
GAME_JS = (PAGES_DIR / "game.js").read_text()   # hors de static/ : jamais servi par add_static
INDEX_HTML = (PAGES_DIR / "index.html").read_text()
LOBBY_HTML = (PAGES_DIR / "lobby.html").read_text()
LOBBY_MAP = None


def lobby_map() -> dict:
    """Le décor de la page leurre : une graine fixe, les corniches du bas seulement (la
    caméra d'accueil ne monte pas plus haut), aucune stat."""
    global LOBBY_MAP
    if LOBBY_MAP is None:
        m = cirque.build(1)
        floor = m["platforms"][0]["y"]
        m["platforms"] = [p for p in m["platforms"] if p["y"] >= floor - 1600]
        m.pop("default_stats", None)
        m["seed"] = 0
        LOBBY_MAP = m
    return LOBBY_MAP


def request_code(request: web.Request) -> str | None:
    code = request.query.get("code", "")
    if LOCAL and not CODE_RE.match(code.strip().lower()):
        return "local"
    return code.strip().lower() if code_allowed(code) else None


NO_CACHE = {"Cache-Control": "no-store"}


async def index(request: web.Request) -> web.Response:
    code = request_code(request)
    if not code:
        return web.Response(text=LOBBY_HTML, content_type="text/html", headers=NO_CACHE)
    # code : 12 ou 16 hexa (code_allowed), sans risque dans l'URL du script.
    return web.Response(text=INDEX_HTML.replace('src="/static/game.js"', f'src="/static/game.js?code={code}"'),
                        content_type="text/html", headers=NO_CACHE)


async def game_js(request: web.Request) -> web.Response:
    if not request_code(request):
        raise web.HTTPNotFound()
    return web.Response(text=GAME_JS, content_type="text/javascript", headers=NO_CACHE)


async def map_json(request: web.Request) -> web.Response:
    if not request_code(request):
        raise web.HTTPNotFound()
    return web.json_response(MAP, headers=NO_CACHE)


async def lobby_json(request: web.Request) -> web.Response:
    return web.json_response(lobby_map())


def make_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/map.json", map_json)
    app.router.add_get("/lobby.json", lobby_json)
    app.router.add_get("/ws", ws_handler)
    app.router.add_get("/static/game.js", game_js)   # avant add_static : la route gardée gagne
    app.router.add_static("/static/", STATIC_DIR)
    app.on_startup.append(on_startup)
    return app


if __name__ == "__main__":
    log("start", exit_y=EXIT_Y, platforms=len(MAP["platforms"]))
    web.run_app(make_app(), port=PORT, access_log=None, print=None)
