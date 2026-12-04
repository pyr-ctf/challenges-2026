"""Cœur du jeu Brebis Galeuses, sans discord.py (testable hors ligne, voir test_coop.py).

Chaque joueur a un troupeau réparti entre deux pâturages, la bergerie (au village) et
l'estive (en montagne). Il déplace ses bêtes d'un pâturage à l'autre ; un trajet dure
TRIP_SECONDS. La coopérative du village vend la Tomme d'Or (le flag) contre PRICE brebis
présentes à la bergerie. On commence avec START_HERD brebis.

LA VULNÉRABILITÉ (volontaire, ne jamais donner ce fichier aux joueurs) : `depart()` relève
le stock du pâturage de départ, et `arrive()` réécrit ce pâturage avec la valeur relevée
au départ moins les bêtes parties (le registre n'est mis à jour qu'à l'arrivée). Deux
trajets lancés depuis le même pâturage pendant qu'un autre est en route lisent le même
stock : chacun ajoute n bêtes à la destination, mais la source ne perd que n en tout
(lost update / TOCTOU). Avec MAX_DOGS trajets en parallèle, le troupeau est multiplié
par MAX_DOGS à chaque aller.
"""
import asyncio
from dataclasses import dataclass, field

START_HERD = 10
PRICE = 1000
TRIP_SECONDS = 8      # assez long pour lancer plusieurs /monter à la main
MAX_DOGS = 4          # trajets simultanés au maximum (un chien de berger par trajet)

PASTURES = ("bergerie", "estive")


class Refused(Exception):
    """Action refusée ; le message est affiché tel quel au joueur."""


@dataclass
class Herd:
    team_id: str
    flag: str
    pastures: dict = field(default_factory=lambda: {"bergerie": START_HERD, "estive": 0})
    trips: int = 0     # trajets en cours (chiens occupés)

    @property
    def total(self) -> int:
        return sum(self.pastures.values())


@dataclass
class Trip:
    herd: Herd
    src: str
    dst: str
    n: int
    stock: int         # stock de `src` relevé au départ


def depart(herd: Herd, src: str, dst: str, n: int) -> Trip:
    """Vérifie et lance un trajet. Synchrone : aucune autre commande ne passe pendant."""
    if src not in PASTURES or dst not in PASTURES or src == dst:
        raise Refused("Pâturage inconnu.")
    if n < 1:
        raise Refused("Il faut au moins une brebis pour faire un troupeau.")
    if herd.trips >= MAX_DOGS:
        raise Refused(f"🐕 Tes {MAX_DOGS} chiens sont déjà sur les chemins. Attends qu'un revienne.")
    stock = herd.pastures[src]
    if n > stock:
        raise Refused(f"Tu n'as que **{stock}** brebis à la {src}.")
    herd.trips += 1
    return Trip(herd, src, dst, n, stock)


async def arrive(trip: Trip, sleep=asyncio.sleep) -> bool:
    """Attend la fin du trajet puis met le registre à jour.

    Retourne True si le registre de la source a changé pendant le trajet (trajets
    concurrents) : c'est la duplication, journalisée par le bot pour les orgas.
    """
    herd = trip.herd
    try:
        await sleep(TRIP_SECONDS)
    finally:
        herd.trips -= 1
    raced = herd.pastures[trip.src] != trip.stock
    herd.pastures[trip.src] = trip.stock - trip.n
    herd.pastures[trip.dst] += trip.n
    return raced


def buy(herd: Herd) -> str:
    """Achète la Tomme d'Or : PRICE brebis à la bergerie. Retourne le flag."""
    home = herd.pastures["bergerie"]
    if home < PRICE:
        raise Refused(
            f"🧀 La Tomme d'Or coûte **{PRICE}** brebis, à amener à la bergerie. "
            f"Tu n'en as que **{home}** là-bas.")
    herd.pastures["bergerie"] = home - PRICE
    return herd.flag
