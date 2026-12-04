"""Per-team quiz layout for Caviar Tour.

Every team gets the same photos/questions (9), but in a different order and with the 4
choices of each question shuffled differently. Both shuffles are derived from the team's
flag, which is unique per team (the deploy pipeline only passes FLAG to `docker build`,
no team id), so:
  - the layout is stable across restarts of the same team's instance,
  - the winning combination of one team is useless to another team.

Used by app.py (in the container).
"""
import hashlib
import pathlib
import random
from dataclasses import dataclass

import yaml

LETTERS = "ABCD"


@dataclass(frozen=True)
class Slot:
    """One question as a given team sees it, at a given position (1-based)."""
    position: int
    image: str           # file name in images/, never sent to the player
    question: str
    choices: list[str]   # already shuffled for this team
    answer: int          # index of the right answer in `choices`


def load_questions(path: pathlib.Path) -> list[dict]:
    questions = yaml.safe_load(path.read_text())["questions"]
    for i, q in enumerate(questions, 1):
        if len(q["choices"]) != 4 or not 0 <= q["answer"] < 4:
            raise ValueError(f"question #{i} ({q['image']}): need 4 choices and answer in 0..3")
    return questions


def layout(flag: str, questions: list[dict]) -> list[Slot]:
    seed = hashlib.sha256(f"CaviarTour/layout|{flag}".encode()).digest()
    rng = random.Random(seed)

    order = list(range(len(questions)))
    rng.shuffle(order)
    # Questions marked `late: true` (the hardest photos) must land in the last third of the
    # quiz, so a team never opens on them: each one outside it swaps places with a random
    # non-late question of the last third.
    late_zone = range(len(order) - len(order) // 3, len(order))
    late = [qi for qi, q in enumerate(questions) if q.get("late")]
    if len(late) > len(late_zone):
        raise ValueError(f"{len(late)} late questions but only {len(late_zone)} slots in the last third")
    for qi in late:
        pos = order.index(qi)
        if pos not in late_zone:
            target = rng.choice([p for p in late_zone if not questions[order[p]].get("late")])
            order[pos], order[target] = order[target], order[pos]

    slots = []
    for position, qi in enumerate(order, 1):
        q = questions[qi]
        perm = list(range(4))
        rng.shuffle(perm)
        slots.append(Slot(
            position=position,
            image=q["image"],
            question=q["question"],
            choices=[q["choices"][i] for i in perm],
            answer=perm.index(q["answer"]),
        ))
    return slots
