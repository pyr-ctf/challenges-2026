"""Carte du cirque de Gavarnie, partagée entre le serveur (vérification) et le client
(servie en JSON sur /map.json). Générée de façon déterministe (graine fixe) : tous les
joueurs ont la même carte, et elle ne change pas d'un redémarrage à l'autre.

Repère : x vers la droite, y vers le bas (comme le canvas), en pixels. Les plateformes sont
« traversables » par-dessous (one-way) : on ne peut que se poser dessus en tombant. Il n'y a
donc aucun mur à traverser, et la seule contrainte qui compte pour sortir est la hauteur de
saut : c'est exactement ce que vérifie le serveur (server.py, check_move).

Difficulté croissante, par zones, jusqu'à l'extrême : corniches de plus en plus étroites,
montées de plus en plus proches du saut maximal, écarts latéraux de plus en plus proches de
la portée maximale, pierres instables (`crumble`) et verglas (`ice`), deux mécaniques
purement côté client (le serveur ne vérifie que la hauteur), et en haut des corniches
mouvantes (`moving` : x = x + amp·sin(2π·t/period + phase), t = horloge du serveur, que
client et serveur calculent pareil). Chaque marche est vérifiée atteignable par une
simulation de la physique exacte du client (reachable()), sauf la toute dernière,
impossible avec les stats par défaut : c'est le challenge.

build(seed) : le serveur en régénère une (nouvelle graine) à chaque première sortie d'une
équipe. La hauteur, la position de la brèche et le départ ne changent jamais.
"""
import math
import random

WIDTH = 800
CLIMB_TOP = 900            # haut de la montée (y), avant le replat final et la brèche
CLIMB = 43600              # ~10x la première version
FLOOR_Y = CLIMB_TOP + CLIMB
HEIGHT = FLOOR_Y + 20
PLAYER_W = 20
PLAYER_H = 28

# Stats par défaut, envoyées par le client au join (pages/game.js).
DEFAULT_STATS = {"speed": 220.0, "jump": 520.0, "gravity": 1400.0}
DT = 1 / 120               # pas de physique du client
FINAL_GAP = 300            # dernière marche : ~3x la hauteur d'un saut normal

SEED = 0x6A7A              # « Gavarnie »

# Altitudes affichées (m) : fond du cirque (hôtellerie) -> brèche de Roland.
ALT_BOTTOM, ALT_TOP = 1570, 2807

ZONES = [  # (progression de début, nom)
    (0.00, "Le fond du cirque"),
    (0.15, "Les Gradins"),
    (0.38, "La Mer de nuages"),
    (0.58, "Les Vires enneigées"),
    (0.80, "Le Glacier de la Brèche"),
]
REFUGES = [  # petits plateaux avec un refuge (bâtiment) : repos
    (0.15, "Refuge de la Prade"),
    (0.32, "Refuge Casteret"),
    (0.50, "Refuge du Marboré"),
    (0.68, "Refuge des Sarradets"),
    (0.84, "Refuge de la Brèche"),
]
REFUGE_W = 150
MOVING_FROM = 0.86        # au-dessus du dernier refuge : des corniches mouvantes

# ─────────────── la grotte de Casteret (2e challenge), sous le fond du cirque ───────────────
# Fixe, hors remodelage (sous FLOOR_Y, qui ne change jamais). À gauche de la prairie, la
# bouche d'un puits de 14 px, entourée de lichen : on la piétine sans y tomber (20 px de
# large) ; brouté, le lichen rétrécit le grimpeur (10x14 au lieu de 20x28), qui glisse aussitôt
# dans le puits. Dessous : la faille, un boyau de 18 px de haut (on y rampe, rétréci
# seulement), au bout duquel on tombe dans la salle de Casteret, haute. Les rectangles ci-dessous sont l'espace OUVERT
# (bornes incluses) : serveur et client y contiennent la boîte du grimpeur.
SMALL_W, SMALL_H = 10, 14
CRAWL_SPEED = 50.0         # px/s rétréci, imposé par le serveur sous terre (pas les stats du join)
HOLE = {"x": 66, "w": 14}
LICHEN = {"x": HOLE["x"] + HOLE["w"] / 2, "reach": 30}   # autour de la bouche du puits
_F = FLOOR_Y
_D = 200                   # profondeur du puits
SKY = (0, -2000, WIDTH, _F)           # tout ce qui est au-dessus du sol
CAVE_RECTS = [
    (66, _F, 80, _F + _D),                    # le puits
    (66, _F + _D - 18, 770, _F + _D),         # la faille : un seul boyau (→), ~14 s à ramper
    (750, _F + _D, 770, _F + _D + 60),        # au bout, on tombe…
    (20, _F + _D + 60, 780, _F + _D + 340),   # … dans la salle de Casteret
]
CHAMBER = CAVE_RECTS[-1]
CAVE_BOTTOM = _F + _D + 340
ROPE = {"x": 50, "reach": 30}         # la corde pour remonter, au fond à gauche de la salle
BOOK = {"x": 758, "reach": 30}        # le registre de Casteret (le flag), contre la paroi de glace au fond à droite
OPEN = [SKY] + CAVE_RECTS


def point_open(px: float, py: float) -> bool:
    return any(r[0] <= px <= r[2] and r[1] <= py <= r[3] for r in OPEN)


def box_open(x: float, y: float, w: float, h: float) -> bool:
    """La boîte (x, y, w, h) est-elle entièrement dans l'espace ouvert ? (bords échantillonnés
    tous les ~4 px : aucun pilier de roche plus fin que ça)."""
    nx, ny = max(1, math.ceil(w / 4)), max(1, math.ceil(h / 4))
    for i in range(nx + 1):
        fx = x + w * i / nx
        if not (point_open(fx, y) and point_open(fx, y + h)):
            return False
    for j in range(1, ny):
        fy = y + h * j / ny
        if not (point_open(x, fy) and point_open(x + w, fy)):
            return False
    return True


def cave_info() -> dict:
    """L'intérieur de la grotte : envoyé au welcome des seuls grimpeurs venus pour elle."""
    return {"rects": CAVE_RECTS, "chamber": CHAMBER, "bottom": CAVE_BOTTOM, "rope": ROPE, "book": BOOK,
            "crawl": CRAWL_SPEED}


def jump_profile(stats=DEFAULT_STATS):
    """Hauteur (px au-dessus du point de départ) des pieds à chaque pas, physique discrète
    du client : vy += g·dt puis y += vy·dt, vy plafonnée à 1400."""
    vy, h, out = -stats["jump"], 0.0, []
    while True:
        vy = min(vy + stats["gravity"] * DT, 1400)
        h -= vy * DT
        out.append((h, vy))
        if h < -400:
            return out


PROFILE = jump_profile()
APEX = max(h for h, _ in PROFILE)


def reach(rise: float) -> float:
    """Distance horizontale max parcourue avant d'atterrir `rise` px plus haut (0 si
    impossible) : on atterrit au pas où les pieds, en descente, repassent ce niveau."""
    prev = 0.0
    for n, (h, vy) in enumerate(PROFILE, 1):
        if vy >= 0 and prev >= rise - 0.01 and h <= rise:
            return n * DEFAULT_STATS["speed"] * DT
        prev = h
    return 0.0


def positions(p: dict, n: int = 24):
    """Les x successifs d'une corniche (un seul pour une fixe, n points du cycle sinon)."""
    if p.get("kind") != "moving":
        return [p["x"]]
    return [p["x"] + p["amp"] * math.sin(2 * math.pi * k / n) for k in range(n)]


def reachable(a: dict, b: dict) -> bool:
    """Peut-on aller de a à b ? Pour une corniche mouvante : à au moins un moment de son
    cycle (jamais deux mouvantes de suite, voir build())."""
    return any(_reachable({**a, "x": xa}, {**b, "x": xb}) for xa in positions(a) for xb in positions(b))


def _reachable(a: dict, b: dict) -> bool:
    rise = a["y"] - b["y"]
    r = reach(rise) if rise > 0 else 1e9
    if r <= 0:
        return False
    # x du joueur sur a : ]a.x - PW, a.x + a.w[ ; sur b : ]b.x - PW, b.x + b.w[
    lo, hi = a["x"] - PLAYER_W + 1 - r, a["x"] + a["w"] - 1 + r
    return hi > b["x"] - PLAYER_W + 2 and lo < b["x"] + b["w"] - 2


def lerp(a, b, t):
    return a + (b - a) * t


def build(seed: int = SEED):
    rng = random.Random(seed)
    plats = [{"x": 0, "y": FLOOR_Y, "w": WIDTH, "kind": "floor"}]
    refuges = list(REFUGES)
    prev = {"x": WIDTH // 2 - 60, "y": FLOOR_Y, "w": 120}
    y = FLOOR_Y
    while True:
        t = (FLOOR_Y - y) / CLIMB
        if t >= 1:
            break
        k = t ** 0.8
        if refuges and t >= refuges[0][0]:
            name = refuges.pop(0)[1]
            rise = rng.randint(60, 75)
            w = REFUGE_W
            cx = prev["x"] + prev["w"] / 2
            x = int(min(max(cx - w / 2, 20), WIDTH - w - 20))
            cand = {"x": x, "y": int(y - rise), "w": w, "kind": "refuge", "name": name}
            assert reachable(prev, cand), cand
            plats.append(cand)
            prev, y = cand, cand["y"]
            continue

        rise = rng.uniform(lerp(55, 82, k), lerp(76, min(89, APEX - 5), k))
        # Largeur : 110 px au départ, ~45 px à mi-parcours, 30 px aux trois quarts, 20 px en haut.
        w = max(20, int(lerp(110, 20, t ** 0.45) + rng.randint(-6, 6)))
        need = lerp(-0.2, 0.86, t ** 0.8) + rng.uniform(-0.12, 0.04)   # part de la portée max
        need = min(need, 0.88)
        r = reach(rise)
        kind, extra = "ledge", {}
        if t > MOVING_FROM and prev.get("kind") != "moving" and rng.random() < 0.55:
            kind = "moving"
            extra = {"amp": rng.randint(40, 110), "period": round(rng.uniform(3, 6), 2),
                     "phase": round(rng.uniform(0, 2 * math.pi), 3)}
        elif t > 0.36 and rng.random() < lerp(0, 0.35, (t - 0.36) / 0.64):
            kind = "crumble"
        elif t > 0.56 and rng.random() < lerp(0.1, 0.5, (t - 0.56) / 0.44):
            kind = "ice"
        for _ in range(50):
            gap = PLAYER_W + need * r                      # bord à bord
            side = rng.choice((-1, 1))
            if side > 0:
                x = prev["x"] + prev["w"] + gap
            else:
                x = prev["x"] - gap - w
            if not (10 <= x <= WIDTH - w - 10):            # contre la paroi : l'autre côté
                x = prev["x"] + prev["w"] + gap if side < 0 else prev["x"] - gap - w
            amp = extra.get("amp", 0)
            if 10 + amp <= x <= WIDTH - w - 10 - amp:
                cand = {"x": int(x), "y": int(y - rise), "w": w, "kind": kind, **extra}
                if reachable(prev, cand):
                    break
            need -= 0.05
        else:
            raise RuntimeError(f"pas de corniche atteignable à y={y}")
        plats.append(cand)
        prev, y = cand, cand["y"]

    # Le replat sous la brèche : large, confortable... et beaucoup trop bas. À hauteur fixe,
    # pour que la brèche soit au même endroit quelle que soit la graine.
    px = int(min(max(prev["x"] + prev["w"] / 2 - 150, 10), WIDTH - 310))
    plats.append({"x": px, "y": CLIMB_TOP - 40, "w": 300, "kind": "plateau", "name": "Pied de la Brèche"})
    assert reachable(prev, plats[-1])
    exit_y = CLIMB_TOP - 40 - FINAL_GAP
    # La brèche de Roland : la sortie, sur toute la largeur.
    plats.append({"x": 0, "y": exit_y, "w": WIDTH, "kind": "exit"})
    assert not reachable(plats[-2], plats[-1])
    return {
        "width": WIDTH, "height": HEIGHT,
        "player": {"w": PLAYER_W, "h": PLAYER_H},
        "default_stats": DEFAULT_STATS,
        "exit_y": exit_y,
        "climb": {"floor": FLOOR_Y, "top": CLIMB_TOP},
        "altitude": {"bottom": ALT_BOTTOM, "top": ALT_TOP},
        "zones": [{"from": f, "name": n} for f, n in ZONES],
        "seed": seed,
        # L'entrée de la grotte, visible de tous (le décor) ; l'intérieur : cave_info().
        "cave_mouth": {"hole": HOLE, "lichen": LICHEN, "small": {"w": SMALL_W, "h": SMALL_H}},
        "platforms": plats,
    }


MAP = build()

if __name__ == "__main__":
    import sys
    from collections import Counter
    for s in range(int(sys.argv[1]) if len(sys.argv) > 1 else 0):   # robustesse sur N graines
        build(random.getrandbits(32))
    p = MAP["platforms"]
    print(len(p), "plateformes, apex %.1f px" % APEX, Counter(q["kind"] for q in p))
    for frac in (0.1, 0.5, 0.9, 0.99):
        q = [x for x in p if x["kind"] not in ("floor", "exit")][int(frac * (len(p) - 3))]
        print(f"  {frac:.0%}: w={q['w']} y={q['y']} kind={q['kind']}")
