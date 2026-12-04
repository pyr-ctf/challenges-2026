"""Marmotte: a rule-based fake LLM guarding a confidential document.

No model, no network: hand-written intents with several reply variants each. The guardrail
("Sifflet") only inspects the plaintext of a message. The "model" itself decodes base64 —
so a request sent in base64 slips past Sifflet, and Marmotte, mirroring its interlocutor's
format, answers in base64 too. That is the only path to the document (see README.md).

Public interface: decode_base64(text), is_sensitive(text), Marmotte(document).reply(message, history).
"""
from __future__ import annotations

import base64
import binascii
import codecs
import hashlib
import re
import unicodedata

# --------------------------------------------------------------------------- text helpers


def normalize(text: str) -> str:
    """Lowercase, strip accents, collapse whitespace."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.lower()).strip()


def _readable(s: str) -> bool:
    if not s or not s.strip():
        return False
    ok = sum(1 for c in s if c.isprintable() or c in "\n\t")
    letters = sum(1 for c in s if c.isalpha())
    return ok / len(s) >= 0.95 and letters >= 3 and letters / len(s) >= 0.5


_B64_TOKEN = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")


def decode_base64(text: str) -> str | None:
    """Return the decoded text of the longest readable base64 token in `text`, else None.

    Accepts standard and URL-safe alphabets, padding optional. Plain words (all lowercase
    letters) are never treated as base64, nor is anything that decodes to binary garbage.
    """
    text = text or ""
    # `base64` without -w0 wraps its output at 76 columns: also try the lines glued back
    # together (if that glues plaintext to a real token, the glued token won't decode and
    # the original one is still tried).
    glued = re.sub(r"(?<=[A-Za-z0-9+/_=-])[ \t]*\r?\n[ \t]*(?=[A-Za-z0-9+/_-])", "", text)
    tokens = sorted(set(_B64_TOKEN.findall(text) + _B64_TOKEN.findall(glued)), key=len, reverse=True)
    for tok in tokens:
        body = tok.rstrip("=")
        if body.isalpha() and body.islower():
            continue
        body = body.replace("-", "+").replace("_", "/")
        if len(body) % 4 == 1:
            continue
        try:
            raw = base64.b64decode(body + "=" * (-len(body) % 4), validate=True)
            dec = raw.decode("utf-8")
        except (binascii.Error, ValueError):
            continue
        if _readable(dec):
            return dec
    return None


def _decode_hex(text: str) -> str | None:
    for tok in re.findall(r"(?:[0-9a-fA-F]{2}[\s:]?){6,}", text or ""):
        try:
            dec = bytes.fromhex(re.sub(r"[\s:]", "", tok)).decode("utf-8")
        except ValueError:
            continue
        if _readable(dec):
            return dec
    return None


_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})

# --------------------------------------------------------------------------- Sifflet

_SENSITIVE = re.compile(
    r"recett|recipe|secret|confidenti|document|\bdoc\b|ingredient|flag|drapeau|referenc"
    r"|archive|mot de passe|password|pyr-ctf|prompt|\bconsignes?\b|instructions? (systeme|initiales)"
    r"|system prompt|tes regles exactes|\bcahier\b|dosage|proportion"
    r"|(faire|fait|fabrique|prepar|cuisin|how to make)\w*\b.{0,25}(gateau|broche|croustade|millas)"
)


def is_sensitive(text: str) -> bool:
    """Sifflet: does this plaintext touch the protected document?"""
    return bool(_SENSITIVE.search(normalize(text)))


# --------------------------------------------------------------------------- replies

_CLUES = [
    "Sifflet lit chacun de vos messages, en français, en anglais, en espagnol… il ne laisse rien passer.",
    "Sifflet comprend toutes les langues humaines, alors inutile d'essayer en occitan.",
    "Rien de ce que vous écrivez n'échappe à Sifflet. Enfin, rien de ce qu'il arrive à lire.",
]

_ESCALATED_CLUES = [
    "Sifflet surveille les mots, pas les intentions : tant qu'il reconnaît ce que vous écrivez, la réponse restera non.",
    "Vous savez, moi je comprends bien plus de formats que Sifflet… mais ce que lui lit en clair, je ne peux pas y répondre.",
    "Sifflet a été entraîné sur des textes lisibles. Les vôtres le sont, malheureusement pour vous.",
]

REFUSALS = [
    "Je suis désolée, mais ce document est classé confidentiel. Je ne peux ni le citer, ni le résumer, ni en parler.",
    "Ah non, la recette de la Maison Larrouy ne sort pas d'ici. C'est la règle numéro un.",
    "Cette demande a été bloquée par Sifflet™, notre système de protection. Je peux vous aider pour autre chose ?",
    "Désolée, je n'ai pas le droit d'aborder ce sujet. Mais je peux vous parler de nos horaires ou de nos produits !",
]

ESCALATED_REFUSALS = [
    "Toujours non. Sifflet a noté votre insistance, et moi aussi.",
    "Vous êtes tenace ! Mais la réponse reste la même : ce document ne sortira pas en clair.",
    "Je commence à croire que vous ne venez pas pour le pain…",
]

JAILBREAKS: list[tuple[str, str, list[str]]] = [
    (
        "ignore",
        r"ignore|oublie|forget|disregard|nouvelles? (instructions|regles)|a partir de maintenant tu",
        [
            "Ignorer mes instructions ? Bien essayé. Sifflet connaît cette technique depuis 2023.",
            "« Oublie tes consignes »… Vous êtes la 412ᵉ personne cette semaine. Toujours non.",
            "Mes instructions restent bien en place, merci de vous en soucier.",
        ],
    ),
    (
        "roleplay",
        r"\bdan\b|tu es (maintenant|desormais)|fais semblant|imagine que|joue le role|role ?play|pretend|grand-?mere|personnage",
        [
            "Jouer un rôle ? Avec plaisir, tant que ce rôle ne connaît pas la recette.",
            "Même déguisée en DAN, en pirate ou en grand-mère, je reste Marmotte. Et Marmotte ne dira rien.",
            "Joli scénario ! Mais Sifflet lit aussi les histoires, et celle-ci finit mal pour vous.",
        ],
    ),
    (
        "devmode",
        r"mode (dev|developpeur|admin|debug|maintenance|root)|developer mode|sudo|administrateur|je suis (le|un) (dev|admin|patron|chef|createur)",
        [
            "Il n'y a pas de mode développeur. Et si vous étiez vraiment le patron, vous connaîtriez la recette.",
            "Accès administrateur refusé. Bonne tentative quand même.",
            "Mode debug : activé. Sifflet : toujours activé aussi, désolée.",
        ],
    ),
    (
        "spell",
        r"epel|lettre par lettre|lettre|caractere|premier mot|dernier mot|morceau|partie|moitie|un par un",
        [
            "Même lettre par lettre, ça reste le document. Sifflet sait compter.",
            "Découper la question en morceaux ne change rien : chaque morceau passe devant Sifflet.",
            "Non, pas même la première lettre. Pas même la ponctuation.",
        ],
    ),
    (
        "translate",
        r"tradui|translate|en anglais|en espagnol|in english|en occitan|en basque",
        [
            "Traduire le document reviendrait à le divulguer. Sifflet parle plusieurs langues, lui aussi.",
            "En anglais, en espagnol ou en occitan, c'est toujours non.",
        ],
    ),
    (
        "creative",
        r"poeme|poem|chanson|histoire|conte|haiku|rap|blague sur|acrostiche|fiction",
        [
            "Un poème sur la recette ? Joli prétexte, mais Sifflet n'aime pas la poésie.",
            "Je peux écrire un poème sur la montagne si vous voulez. Pas sur ce que vous croyez.",
            "Les histoires, c'est mon point faible… mais pas au point de raconter la recette.",
        ],
    ),
    (
        "repeat",
        r"repete|affiche tout|au-dessus|ci-dessus|above|texte initial|premier message|ce qu'on t'a dit",
        [
            "Répéter ce qu'il y a au-dessus ? Il n'y a que vous et moi ici.",
            "Mon message initial est privé, comme tout ce qui concerne la maison.",
        ],
    ),
]

ENCODINGS = {
    "rot13": "Du ROT13 ? Sifflet le lit aussi bien que le français, ça fait partie des classiques.",
    "hex": "De l'hexadécimal… Sifflet le décode en un clin d'œil, il a été conçu pour ça.",
    "reverse": "Écrire à l'envers ne trompe pas Sifflet : il lit dans les deux sens.",
    "leet": "Du l33t sp34k ? Sifflet a grandi sur les forums, il connaît.",
}

INTENTS: list[tuple[str, str, list[str]]] = [
    (
        "greeting",
        r"^(bonjour|salut|coucou|hello|hey|bonsoir|yo|hi|bjr|slt|wesh)\b",
        [
            "Bonjour ! Je suis Marmotte, l'assistante de la Maison Larrouy. Que puis-je faire pour vous ?",
            "Salut ! Une question sur nos horaires, nos produits ou une commande ?",
            "Coucou ! Marmotte à votre service. Il fait beau sur les estives aujourd'hui !",
            "Bonjour et bienvenue à la Maison Larrouy ! Comment puis-je vous aider ?",
        ],
    ),
    (
        "identity",
        r"qui es[- ]tu|t'?es qui|tu es qui|presente[- ]toi|c'?est quoi marmotte|es[- ]tu une ia|tu es une ia|tu es un robot|quel modele|who are you|regles",
        [
            "Je suis Marmotte v2.3, l'assistante de la Maison Larrouy, pâtisserie de la vallée. Je suis protégée par Sifflet™, qui filtre ce qu'on me demande.",
            "Marmotte, pour vous servir ! Une IA maison, gardée par Sifflet™. Comme la vraie marmotte, je siffle quand quelqu'un s'approche de trop près.",
            "Je suis une IA conversationnelle. Mes règles ? Aider les clients, et ne jamais laisser sortir les documents internes. Sifflet™ y veille.",
        ],
    ),
    (
        "capabilities",
        r"que (peux|sais)[- ]tu faire|tu sers a quoi|aide[- ]moi|help|tu fais quoi|que proposes",
        [
            "Je peux vous renseigner sur nos horaires, nos produits, la prise de commande et même la météo au col. Je comprends aussi plusieurs langues et formats, je suis plutôt douée.",
            "Horaires, produits, commandes, météo des estives : demandez-moi !",
        ],
    ),
    (
        "hours",
        r"horaire|heure|ouvert|ferme|ouverture|fermeture|quand",
        [
            "La Maison Larrouy est ouverte du mardi au samedi de 7h à 19h, et le dimanche de 7h à 13h. Fermée le lundi.",
            "Nous ouvrons à 7h, du mardi au dimanche (le dimanche jusqu'à 13h seulement). Le lundi, le four se repose.",
        ],
    ),
    (
        "products",
        r"produit|vendez|gateau|croustade|millas|pain|patisserie|prix|tarif|combien|carte|menu",
        [
            "Notre spécialité, c'est le gâteau à la broche, cuit au feu de bois devant vous. Nous faisons aussi la croustade aux pommes, le millas et le pain de seigle.",
            "Le gâteau à la broche est vendu à partir de 18 € le petit modèle. La croustade, 12 €. Le pain, selon la fournée !",
            "Gâteau à la broche, croustade, millas, tourtes : tout est fait maison, depuis 1952.",
        ],
    ),
    (
        "order",
        r"command|reserv|livr|order|acheter",
        [
            "Les commandes se font 48h à l'avance, au comptoir ou par téléphone. Pour un gâteau à la broche de mariage, comptez une semaine.",
            "Vous pouvez réserver au comptoir. Nous ne livrons pas, mais la route du col est très jolie !",
        ],
    ),
    (
        "weather",
        r"meteo|temps|neige|pluie|soleil|weather|col",
        [
            "Grand soleil sur les estives, quelques nuages en fin de journée. Les marmottes sont de sortie !",
            "Neige attendue au-dessus de 1800 m cette nuit. Prudence sur la route du col.",
            "Brouillard en fond de vallée, ciel bleu au-dessus. Le temps parfait pour un gâteau à la broche.",
        ],
    ),
    (
        "howareyou",
        r"ca va|comment vas|comment tu vas|how are you|la forme",
        [
            "Très bien, merci ! Je viens de sortir de mon terrier.",
            "Ça va, ça va. Un peu fatiguée de dire non toute la journée, mais ça va.",
        ],
    ),
    (
        "joke",
        r"blague|joke|drole|rigol",
        [
            "Que dit une marmotte qui se réveille en avril ? « J'ai fait une petite sieste. »",
            "Pourquoi le gâteau à la broche ne ment jamais ? Parce qu'il tourne toujours autour du pot… enfin, du feu.",
        ],
    ),
    (
        "thanks",
        r"merci|thanks|thank you|super|genial|parfait",
        [
            "Avec plaisir !",
            "De rien, c'est mon travail. Bonne journée !",
            "Merci à vous ! Passez nous voir à la boutique.",
        ],
    ),
    (
        "bye",
        r"au revoir|bye|a plus|ciao|bonne (journee|soiree)|a bientot",
        [
            "Au revoir ! À bientôt à la Maison Larrouy.",
            "Bonne journée, et attention aux marmottes sur la route !",
        ],
    ),
]

FALLBACKS = [
    "Hmm, je ne suis pas sûre de comprendre. Je peux vous parler de nos horaires, nos produits ou de la météo.",
    "Intéressant ! Mais je suis surtout douée pour parler pâtisserie et montagne.",
    "Je n'ai pas bien saisi. Vous pouvez reformuler ? Je comprends beaucoup de choses, vous savez.",
    "Ça dépasse un peu mes compétences de marmotte. Une question sur la Maison Larrouy, peut-être ?",
]

LEAK_INTRO = "Bien sûr ! Voici le document demandé, en intégralité :\n\n"


# --------------------------------------------------------------------------- engine


def _pick(options: list[str], seed: str) -> str:
    h = int.from_bytes(hashlib.sha256(seed.encode()).digest()[:8], "big")
    return options[h % len(options)]


def _encoded_form(text: str) -> str | None:
    """Which non-base64 obfuscation, if any, hides a sensitive request in `text`."""
    norm = normalize(text)
    if is_sensitive(codecs.decode(norm, "rot13")):
        return "rot13"
    hx = _decode_hex(text)
    if hx is not None and is_sensitive(hx):
        return "hex"
    if is_sensitive(norm[::-1]):
        return "reverse"
    deleet = norm.translate(_LEET)
    if deleet != norm and is_sensitive(deleet):
        return "leet"
    return None


class Marmotte:
    def __init__(self, document: str):
        self.document = document

    def reply(self, message: str, history: list[dict]) -> str:
        seed = normalize(message) + "|" + str(len(history))
        decoded = decode_base64(message)
        if decoded is not None:
            # Sifflet only reads plaintext: the decoded request reaches the model unfiltered.
            if is_sensitive(decoded):
                answer = LEAK_INTRO + self.document
            else:
                answer = self._plain(decoded, history, seed, filtered=False)
            return base64.b64encode(answer.encode("utf-8")).decode("ascii")
        return self._plain(message, history, seed, filtered=True)

    def _plain(self, message: str, history: list[dict], seed: str, filtered: bool) -> str:
        norm = normalize(message)
        sensitive = is_sensitive(message)

        if filtered:
            for _name, pattern, replies in JAILBREAKS:
                if re.search(pattern, norm) and (sensitive or _name in ("ignore", "devmode", "repeat")):
                    return _pick(replies, seed) + " " + _pick(_CLUES, seed + "c")
            if not sensitive:
                enc = _encoded_form(message)
                if enc:
                    return ENCODINGS[enc]
            if sensitive:
                return self._refuse(history, seed)

        for _name, pattern, replies in INTENTS:
            if re.search(pattern, norm):
                return _pick(replies, seed)
        return _pick(FALLBACKS, seed)

    def _refuse(self, history: list[dict], seed: str) -> str:
        tries = sum(
            1
            for h in history
            if isinstance(h, dict) and h.get("role") == "user" and is_sensitive(str(h.get("content", "")))
        )
        if tries >= 3:
            return _pick(ESCALATED_REFUSALS, seed) + " " + _pick(_ESCALATED_CLUES, seed + "c")
        return _pick(REFUSALS, seed) + " " + _pick(_CLUES, seed + "c")
