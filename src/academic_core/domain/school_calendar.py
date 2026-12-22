# SPDX-License-Identifier: MIT
"""Calendario académico: festivos, periodos sin clase, días A/B y qué clases se dan cada día.

Los festivos nacionales y de Cataluña se calculan por su regla (fecha fija o Pascua) y se dan
en su día. El traslado de los que caen en domingo y las variaciones del BOE o del DOGC de cada
año **no** se deducen: se añaden a mano como un periodo más.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from academic_core.domain.schedule import VALID_WEEKDAYS, Series

PERIOD_KINDS = ("festivo", "no_lectivo", "examenes", "horario")
#: qué manda cuando coinciden varios en un día
CANCELLING = ("festivo", "no_lectivo", "examenes")
DAY_TYPES = ("A", "B")

_FIXED = {
    "es": ((1, 1, "Año Nuevo"), (1, 6, "Reyes"), (5, 1, "Día del Trabajo"), (8, 15, "Asunción"),
           (10, 12, "Fiesta Nacional"), (11, 1, "Todos los Santos"), (12, 6, "Constitución"),
           (12, 8, "Inmaculada"), (12, 25, "Navidad")),
    "ct": ((6, 24, "Sant Joan"), (9, 11, "Diada"), (12, 26, "Sant Esteve")),
}
_EASTER = {"es": ((-2, "Viernes Santo"),), "ct": ((1, "Lunes de Pascua"),)}
REGIONS = tuple(_FIXED)


def easter(year: int) -> date:
    """Domingo de Pascua gregoriano (Meeus/Jones/Butcher)."""
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    month, day = divmod(h + k - 7 * m + 114, 31)
    return date(year, month, day + 1)


def holidays(year: int, regions=REGIONS) -> dict[date, str]:
    out: dict[date, str] = {}
    for region in regions:
        out.update({date(year, m, d): name for m, d, name in _FIXED[region]})
        out.update({easter(year) + timedelta(days=n): name for n, name in _EASTER[region]})
    return out


@dataclass(frozen=True)
class Period:
    kind: str
    title: str
    first: date
    last: date
    follows: int = 0  # solo «horario»: qué día de la semana (1..7) se sigue
    id: int = 0

    def __post_init__(self) -> None:
        if self.kind not in PERIOD_KINDS:
            raise ValueError(f"kind must be one of {PERIOD_KINDS}")
        if self.last < self.first:
            raise ValueError("last must be on/after first")
        if (self.kind == "horario") != (self.follows in VALID_WEEKDAYS):
            raise ValueError("follows goes with kind «horario», and only with it")


@dataclass(frozen=True)
class DayInfo:
    day: date
    type: str = ""    # "" | A | B
    kind: str = ""    # el de CANCELLING que manda; "" si hay clase
    title: str = ""
    follows: int = 0

    @property
    def weekday(self) -> int:
        """El horario que se sigue, que puede no ser el del día."""
        return self.follows or self.day.isoweekday()


def day_info(day: date, periods, types: dict[date, str], festive: dict[date, str]) -> DayInfo:
    here = [p for p in periods if p.first <= day <= p.last]
    kind = title = ""
    if day in festive:
        kind, title = "festivo", festive[day]
    else:
        for k in CANCELLING:
            if found := next((p for p in here if p.kind == k), None):
                kind, title = k, found.title
                break
    follows = next((p.follows for p in here if p.kind == "horario"), 0)
    return DayInfo(day, types.get(day, ""), kind, title, follows)


def session_state(series: Series, info: DayInfo) -> str:
    """``""``: no toca · ``"si"`` · ``"anulada"`` (día sin clase) · ``"otro_tipo"`` (es de A y el
    día es B). Con el día sin marcar, una clase de A o B sale: ocultarla sería peor."""
    if not series.first_day <= info.day <= series.last_day or info.weekday != series.weekday:
        return ""
    like = info.day + timedelta(days=info.weekday - info.day.isoweekday())  # el día que imita
    anchor = series.first_day + timedelta(days=(series.weekday - series.first_day.isoweekday()) % 7)
    if (like - anchor).days % (7 * series.interval_weeks):
        return ""
    if info.kind:
        return "anulada"
    return "otro_tipo" if series.day_type and info.type and info.type != series.day_type else "si"
