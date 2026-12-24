# SPDX-License-Identifier: MIT
"""NX-5 · Cuaderno de errores: cuándo toca repasar un fallo y qué clase de fallo es.

El estado no se guarda: sale siempre de la lista de intentos (``review``), así que un acierto
hecho donde se falló cuenta igual que uno hecho en el cuaderno.

El tipo de error solo se dice cuando se puede comprobar: se deshace la transformación (cambiar
el signo, el prefijo…) y se pregunta al mismo corrector si entonces la respuesta es correcta. Si
encajan varias, o ninguna, queda sin clasificar.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

OPEN, REVIEW, DONE = "open", "review", "done"

SIGN, UNITS, PREFIX, FACTOR_2, OFF_BY_ONE = "Signo", "Unidades", "Prefijo de la unidad", "Factor 2", "Contar ±1"
UNCLASSIFIED = "Sin clasificar"


@dataclass(frozen=True)
class Rule:
    """Aciertos seguidos, en días distintos, para dar un fallo por superado; ``gaps``: días de espera tras cada uno."""

    hits: int = 2
    gaps: tuple[int, ...] = (2,)

    def __post_init__(self) -> None:
        if self.hits < 1 or not self.gaps or min(self.gaps) < 1:
            raise ValueError("la regla de repaso necesita al menos un acierto y esperas de un día o más")

    def gap(self, hits: int) -> int:
        return self.gaps[min(hits, len(self.gaps)) - 1]


@dataclass(frozen=True)
class Try:
    """Un intento corregido. ``again``: hecho en el cuaderno; ``known``: «ya lo entiendo», sin corregir nada."""

    day: date
    ok: bool
    again: bool = False
    known: bool = False


@dataclass(frozen=True)
class Review:
    state: str
    hits: int = 0
    due: date | None = None
    by_hand: bool = False

    def is_due(self, today: date) -> bool:
        return self.due is not None and self.due <= today


def review(tries: Iterable[Try], rule: Rule = Rule()) -> Review | None:
    """Los intentos, del más antiguo al más nuevo. ``None`` si no hay ningún fallo."""
    now: Review | None = None
    counted: date | None = None  # día del último acierto que contó
    for t in tries:
        if t.known:
            if now is not None:
                now = Review(DONE, now.hits, None, True)
        elif not t.ok:
            now, counted = Review(OPEN, 0, t.day + timedelta(days=1 if t.again else 0)), None
        elif now is not None and now.state != DONE and t.day != counted:
            hits, counted = now.hits + 1, t.day
            now = Review(DONE, hits) if hits >= rule.hits else \
                Review(REVIEW, hits, t.day + timedelta(days=rule.gap(hits)))
    return now


# -- tipo de error -----------------------------------------------------------------------------
_NEAR = Decimal("0.02")  # una tolerancia absoluta grande aceptaría cualquier cosa cerca de cero


def relation(given: Decimal, expected: Decimal, accepts: Callable[[Decimal], bool],
             counts: bool = False) -> tuple[str, str]:
    """``(tipo, explicación)`` de un número equivocado. ``accepts`` es el corrector del ejercicio;
    ``counts``: la magnitud es un recuento (sin unidad), donde tiene sentido pasarse o quedarse corto en 1."""
    if expected == 0 or accepts(given):
        return UNCLASSIFIED, ""
    found = []

    def fits(fixed: Decimal) -> bool:
        return abs(fixed - expected) <= abs(expected) * _NEAR and accepts(fixed)

    if fits(-given):
        found.append((SIGN, "Tu resultado es el correcto con el signo cambiado."))
    for power in (3, 6, 9, 12):
        times = f"{10 ** power:,}".replace(",", " ")
        if fits(given.scaleb(-power)):
            found.append((PREFIX, f"Tu resultado es {times} veces mayor que el correcto: revisa el prefijo de la unidad (m, k…)."))
        if fits(given.scaleb(power)):
            found.append((PREFIX, f"Tu resultado es {times} veces menor que el correcto: revisa el prefijo de la unidad (m, k…)."))
    if fits(given / 2):
        found.append((FACTOR_2, "Tu resultado es el doble del correcto."))
    if fits(given * 2):
        found.append((FACTOR_2, "Tu resultado es la mitad del correcto."))
    if counts and given == given.to_integral_value() and expected == expected.to_integral_value() \
            and abs(given - expected) == 1:
        found.append((OFF_BY_ONE, "Te has pasado en 1." if given > expected else "Te falta 1."))
    return found[0] if len(found) == 1 else (UNCLASSIFIED, "")
