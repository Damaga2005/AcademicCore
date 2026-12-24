# SPDX-License-Identifier: MIT
"""UI-6 · Practicar: estado de un ejercicio, evidencia de un tema, reparto de un simulacro y plan del día.

Reglas de esta app, no de un modelo publicado:

- cuenta el último intento de cada ejercicio; acertarlo el mismo día en que se miró la solución no cuenta;
- la evidencia de un tema es Beta(1 + aciertos, 1 + fallos). Un ejercicio cuenta 1 y cada tema de un
  simulacro cuenta 2, repartidos según los puntos. El intervalo es media ± 1,645 desviaciones, recortado a 0–1:
  una aproximación normal del 90 %, no los cuantiles exactos.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from math import sqrt

NEW, OK, FAILED, REVIEW = "new", "ok", "fail", "rev"
HARD, GOOD, EASY = "hard", "good", "easy"
#: días hasta que un ejercicio vuelve a salir, según lo que diga el alumno (se cambian en Ajustes)
GAPS = {HARD: 1, GOOD: 4, EASY: 14}

MOCK_WEIGHT = 2
ENOUGH = 4        # evidencia mínima para decir algo de un tema
READY, WEAK, DOUBT = 0.7, 0.5, 0.65
Z90 = 1.645


@dataclass(frozen=True)
class Entry:
    """Una línea de la historia de un ejercicio. ``kind``: try | seen | rate | review."""

    at: datetime
    kind: str
    ok: bool = False
    value: str = ""

    @property
    def day(self) -> date:
        return self.at.astimezone().date()


@dataclass(frozen=True)
class Standing:
    result: str = NEW            # NEW | OK | FAILED: el último intento que cuenta
    due: date | None = None      # cuándo vuelve a salir
    marked: bool = False         # «Para repasar», a mano
    tries: int = 0

    def state(self, today: date) -> str:
        if self.marked or (self.due is not None and self.due <= today and self.result != FAILED):
            return REVIEW
        return self.result


def standing(history: Iterable[Entry], gaps: Mapping[str, int] = GAPS) -> Standing:
    result, due, marked, tries = NEW, None, False, 0
    seen: date | None = None
    for e in sorted(history, key=lambda e: e.at):
        if e.kind == "seen":
            seen = e.day
        elif e.kind == "review":
            marked = e.value == "1"
        elif e.kind == "rate":
            due = e.day + timedelta(days=gaps[e.value])
        else:
            tries += 1
            if e.ok and seen == e.day:
                continue
            result, due, marked = OK if e.ok else FAILED, None, False
    return Standing(result, due, marked, tries)


# -- evidencia de un tema ----------------------------------------------------------------------
@dataclass(frozen=True)
class Evidence:
    exercises: int = 0
    mocks: int = 0
    good: float = 0.0
    bad: float = 0.0

    @property
    def count(self) -> int:
        return self.exercises + self.mocks

    @property
    def mean(self) -> float:
        return (1 + self.good) / (2 + self.good + self.bad)

    @property
    def spread(self) -> tuple[float, float]:
        m, n = self.mean, 2 + self.good + self.bad
        half = Z90 * sqrt(m * (1 - m) / (n + 1))
        return max(0.0, m - half), min(1.0, m + half)

    @property
    def ready(self) -> bool:
        return self.count >= ENOUGH and self.mean >= READY


def evidence(results: Iterable[str], shares: Iterable[float]) -> Evidence:
    """``results``: OK/FAILED/NEW de los ejercicios; ``shares``: fracción de puntos del tema en cada simulacro."""
    results, shares = list(results), list(shares)
    good, bad = results.count(OK), results.count(FAILED)
    return Evidence(good + bad, len(shares), good + MOCK_WEIGHT * sum(shares), bad + MOCK_WEIGHT * sum(1 - s for s in shares))


def flag(e: Evidence, rating: int) -> tuple[str, str]:
    """``(aviso, tono)``. ``rating``: 0 no lo llevo, 1 regular, 2 lo llevo, -1 sin decir."""
    if not e.count:
        return "", ""
    if e.count < ENOUGH:
        return "poca evidencia", "mute"
    if rating == 2 and e.mean < DOUBT:
        return "dices que lo llevas, pero fallas", "bad"
    if rating == 0 and e.mean > READY:
        return "vas mejor de lo que crees", "ok"
    if e.mean >= READY:
        return "bien", "ok"
    return ("flojo", "warn") if e.mean < WEAK else ("", "")


# -- simulacro generado ---------------------------------------------------------------------------
def choose(groups: Sequence[Sequence], count: int) -> list:
    """Uno de cada tema por vuelta, en el orden en que viene cada grupo."""
    out, turn = [], 0
    while len(out) < count and any(turn < len(g) for g in groups):
        out += [g[turn] for g in groups if turn < len(g)][:count - len(out)]
        turn += 1
    return out


def split_points(count: int) -> list[Decimal]:
    """10 puntos entre ``count``, con dos decimales; el resto, a los primeros."""
    whole, extra = divmod(1000, count)
    return [Decimal(whole + (n < extra)) / 100 for n in range(count)]


# -- plan del día -----------------------------------------------------------------------------------
@dataclass(frozen=True)
class Task:
    key: str
    subject_id: str
    title: str
    reason: str
    tone: str
    minutes: int
    order: tuple
    action: str = ""
    route: str = ""


def fit(tasks: Iterable[Task], minutes: int) -> tuple[list[Task], list[Task]]:
    """``(lo que cabe, lo que sobra)``: por orden; si una no cabe, se mira la siguiente."""
    inside, rest, used = [], [], 0
    for t in sorted(tasks, key=lambda t: t.order):
        if used + t.minutes <= minutes:
            inside.append(t)
            used += t.minutes
        else:
            rest.append(t)
    return inside, rest
