"""Cœur du jeu Estive (niveau 2 de Berger), sans discord.py (testable hors ligne, voir
test_estive.py).

Le berger tient au crayon un registre de SLOTS cases. Chaque case contient
[type, a, b, c], champs dont le sens dépend du type :
  brebis : a = boucle, b = poids (kg), c = âge
  chien  : a = case gardée (-1 : personne), b = repas servis, c = inutilisé
  bon    : a = numéro du bon, b = montant (écus), c = inutilisé
On part avec 5 brebis (cases 0-4), le chien Patou (case 5) et START_ECUS écus. La
coopérative échange la Tomme d'Or (le flag) contre un bon d'au moins PRIX_TOMME écus.

LA VULNÉRABILITÉ (volontaire, ne jamais donner ce fichier aux joueurs) : use-after-free
simulé. Une case libérée (brebis vendue, bon encaissé) passe au type VIDE en gardant ses
champs et revient en TÊTE des cases libres : la prochaine inscription la réutilise.
`garder()` vérifie que la cible est une brebis, puis le chien ne retient que le numéro de
case, et `vendre()` ne prévient pas le chien. Si un bon prend la case, `nourrir()` ajoute
la ration au champ b, c'est-à-dire au montant du bon ; le plafond POIDS_MAX n'est vérifié
que pour une brebis. Chemin : garder X, vendre X, cooperative 1 (case X), nourrir ~11
fois avec RATION_MAX, acheter. Honnêtement, on plafonne à ~115 écus de bons.
"""
import hashlib
from dataclasses import dataclass, field

SLOTS = 16
VIDE, BREBIS, CHIEN, BON = 0, 1, 2, 3

START_ECUS = 40
PRIX_VENTE = 15
COUT_REPAS = 1
RATION_MAX = 99
POIDS_MAX = 120
PRIX_TOMME = 1000

NOM_CHIEN = "Patou"
_POIDS = (38, 44, 51, 35, 47)
_AGES = (2, 4, 3, 5, 1)


class Refused(Exception):
    """Action refusée ; le message est affiché tel quel au joueur."""


@dataclass
class Registre:
    team_id: str
    flag: str
    cases: list = field(default_factory=list)
    libres: list = field(default_factory=list)
    ecus: int = START_ECUS
    prochain_bon: int = 1

    @classmethod
    def nouveau(cls, team_id: str, flag: str) -> "Registre":
        r = cls(team_id, flag)
        r.cases = [[VIDE, 0, 0, 0] for _ in range(SLOTS)]
        r.libres = list(range(SLOTS))
        graine = hashlib.sha256(f"estive:{team_id}".encode()).digest()
        for i in range(5):
            boucle = 1000 + int.from_bytes(graine[2 * i:2 * i + 2], "big") % 9000
            r._inscrire(BREBIS, boucle, _POIDS[i], _AGES[i])
        r._inscrire(CHIEN, -1, 0, 0)
        return r

    # ── mémoire du registre ──────────────────────────────────────────────────
    def _inscrire(self, kind: int, a: int, b: int, c: int) -> int:
        if not self.libres:
            raise Refused("📒 Le registre est plein : plus une case de libre.")
        idx = self.libres.pop(0)
        self.cases[idx] = [kind, a, b, c]
        return idx

    def _effacer(self, idx: int) -> None:
        self.cases[idx][0] = VIDE          # le berger gomme le type, pas le reste
        self.libres.insert(0, idx)

    def _case(self, idx: int, kind: int, quoi: str) -> list:
        if not 0 <= idx < SLOTS or self.cases[idx][0] != kind:
            raise Refused(f"La case n°{idx} n'est pas {quoi}.")
        return self.cases[idx]

    # ── actions ──────────────────────────────────────────────────────────────
    def garder(self, chien: int, brebis: int) -> None:
        c = self._case(chien, CHIEN, "un chien")
        self._case(brebis, BREBIS, "une brebis")
        c[1] = brebis

    def vendre(self, case: int) -> int:
        self._case(case, BREBIS, "une brebis")
        self.ecus += PRIX_VENTE
        self._effacer(case)
        return PRIX_VENTE

    def cooperative(self, montant: int) -> int:
        if not 1 <= montant <= self.ecus:
            raise Refused(f"Tu as **{self.ecus}** écus : le bon doit valoir entre 1 et {self.ecus}.")
        idx = self._inscrire(BON, self.prochain_bon, montant, 0)
        self.prochain_bon += 1
        self.ecus -= montant
        return idx

    def nourrir(self, chien: int, ration: int) -> tuple:
        """Le chien mène la bête qu'il garde au pré. Retourne (case touchée, son type)."""
        c = self._case(chien, CHIEN, "un chien")
        if not 1 <= ration <= RATION_MAX:
            raise Refused(f"Une ration fait entre 1 et {RATION_MAX} kg.")
        cible = c[1]
        if cible < 0:
            raise Refused(f"🐕 {NOM_CHIEN} ne garde personne. Utilise `/garder` d'abord.")
        t = self.cases[cible]
        if t[0] == VIDE:
            raise Refused(f"🐕 {NOM_CHIEN} attend devant la case n°{cible}... il n'y a rien à nourrir.")
        if self.ecus < COUT_REPAS:
            raise Refused("Tu n'as plus un écu pour le repas.")
        if t[0] == BREBIS and t[2] + ration > POIDS_MAX:
            raise Refused(f"Cette brebis pèse déjà **{t[2]}** kg : au-delà de {POIDS_MAX} kg, "
                          "le vétérinaire refuse.")
        self.ecus -= COUT_REPAS
        c[2] += 1
        t[2] += ration
        return cible, t[0]

    def acheter(self) -> str:
        bons = [i for i in range(SLOTS) if self.cases[i][0] == BON]
        for i in bons:
            if self.cases[i][2] >= PRIX_TOMME:
                self._effacer(i)
                return self.flag
        meilleur = max((self.cases[i][2] for i in bons), default=0)
        raise Refused(f"🧀 La Tomme d'Or s'échange contre un bon d'au moins **{PRIX_TOMME}** "
                      f"écus. Ton meilleur bon vaut **{meilleur}** écus.")

    # ── affichage ────────────────────────────────────────────────────────────
    def lignes(self) -> list:
        out = []
        for i, (kind, a, b, c) in enumerate(self.cases):
            if kind == BREBIS:
                out.append(f"`n°{i:>2}` · 🐑 Brebis #{a} · {b} kg · {c} ans")
            elif kind == CHIEN:
                garde = f"garde la case n°{a}" if a >= 0 else "ne garde personne"
                out.append(f"`n°{i:>2}` · 🐕 {NOM_CHIEN} · {garde} · {b} repas")
            elif kind == BON:
                out.append(f"`n°{i:>2}` · 🎟️ Bon n°{a} · {b} écus")
        out.append(f"💰 **{self.ecus}** écus · 📒 {len(self.libres)}/{SLOTS} cases libres")
        return out
