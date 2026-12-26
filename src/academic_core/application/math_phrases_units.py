# SPDX-License-Identifier: MIT
"""Cambios de unidades («72 km/h a m/s», «2 horas y 15 minutos en segundos»), escalas de un mapa, las agujas del reloj y el día de la semana.

Cada unidad lleva su factor exacto y su dimensión; si las dos no miden lo mismo no se propone nada. El mes y el año no están: no duran siempre igual.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_words import num

_N = r"\d+(?:[.,]\d+)?"
_PREFIX = {"k": (1000, "kilo"), "h": (100, "hecto"), "da": (10, "deca"), "": (1, ""), "d": (Fraction(1, 10), "deci"), "c": (Fraction(1, 100), "centi"), "m": (Fraction(1, 1000), "mili"),
           "u": (Fraction(1, 10**6), "micro"), "n": (Fraction(1, 10**9), "nano")}


def _table() -> dict[str, tuple[Fraction, dict[str, int]]]:
    """nombre → (cuánto es en metros, gramos o segundos; dimensión)."""
    out: dict[str, tuple[Fraction, dict[str, int]]] = {}
    for p, (k, word) in _PREFIX.items():
        out[f"{p}m"] = out[f"{word}metro"] = (Fraction(k), {"L": 1})
        out[f"{p}g"] = out[f"{word}gramo"] = (Fraction(k), {"M": 1})
        out[f"{p}l"] = out[f"{word}litro"] = (Fraction(k, 1000), {"L": 3})
        out[f"{p}m2"] = out[f"{word}metro cuadrado"] = (Fraction(k) ** 2, {"L": 2})
        out[f"{p}m3"] = out[f"{word}metro cubico"] = (Fraction(k) ** 3, {"L": 3})
    out |= {"kilo": out["kg"], "tonelada": (Fraction(10**6), {"M": 1}), "t": (Fraction(10**6), {"M": 1}), "ha": (Fraction(10**4), {"L": 2}), "hectarea": (Fraction(10**4), {"L": 2})}
    for p, word in (("m", "mili"), ("u", "micro"), ("n", "nano")):
        out[f"{p}s"] = out[f"{word}segundo"] = (_PREFIX[p][0], {"T": 1})
    out["micra"] = out["um"]
    exact = Fraction
    out |= dict.fromkeys(("pulgada", "in"), (exact("0.0254"), {"L": 1})) | {"pie": (exact("0.3048"), {"L": 1}), "yarda": (exact("0.9144"), {"L": 1}), "milla": (exact("1609.344"), {"L": 1}),
                                                                             "milla nautica": (Fraction(1852), {"L": 1}), "nudo": (Fraction(1852, 3600), {"L": 1, "T": -1}), "libra": (exact("453.59237"), {"M": 1}), "onza": (exact("28.349523125"), {"M": 1})}
    # en gramos, metros y segundos: un newton son 1000 g·m/s². «MPa» y «mPa» aquí se escriben igual, y no se adivina cuál es
    force, press, energy, power = {"M": 1, "L": 1, "T": -2}, {"M": 1, "L": -1, "T": -2}, {"M": 1, "L": 2, "T": -2}, {"M": 1, "L": 2, "T": -3}
    for names, k, dim in ((("newton", "n"), 1, force), (("kilonewton", "kn"), 1000, force), (("dina",), exact("0.00001"), force), (("pa", "pascal", "pascale"), 1, press), (("hpa", "hectopascal", "mbar", "milibar"), 100, press),
                          (("kpa", "kilopascal", "kilopascale"), 1000, press), (("bar", "bare"), 100000, press), (("atm", "atmosfera"), 101325, press), (("mmhg", "torr"), Fraction(101325, 760), press),
                          (("j", "julio"), 1, energy), (("kj", "kilojulio"), 1000, energy), (("wh", "vatio hora"), 3600, energy), (("kwh", "kilovatio hora"), 3600000, energy),
                          (("w", "vatio"), 1, power), (("kw", "kilovatio"), 1000, power), (("cv", "caballo", "caballo de vapor"), exact("735.49875"), power)):
        out |= dict.fromkeys(names, (Fraction(k) * 1000, dim))
    for names, s in ((("s", "segundo"), 1), (("min", "minuto"), 60), (("h", "hora"), 3600), (("dia",), 86400), (("semana",), 604800)):
        out |= dict.fromkeys(names, (Fraction(s), {"T": 1}))
        out |= dict.fromkeys((f"{names[0]}2", f"{names[-1]} cuadrado"), (Fraction(s) ** 2, {"T": 2}))
    return out


_UNITS = _table()


def _unit(text: str) -> tuple[Fraction, dict[str, int]] | None:
    t = re.sub(r"\s+", " ", re.sub("[\u00b5\u03bc]", "u", plain(text)).replace("²", "2").replace("³", "3").replace("^", "")).strip(" .")
    parts = re.split(r"\s*/\s*| por ", t)
    if len(parts) > 2:
        return None
    k, dim = Fraction(1), {}
    for sign, p in zip((1, -1), parts, strict=False):
        u = _UNITS.get(p) or _UNITS.get(" ".join(re.sub(r"s$", "", w) for w in p.split()))
        if u is None:
            return None
        k = k * u[0] ** sign
        for d, e in u[1].items():
            dim[d] = dim.get(d, 0) + sign * e
    return k, {d: e for d, e in dim.items() if e}


def _one(name: str) -> str:
    return " ".join(re.sub(r"(?<=[a-zé]{3})s$", "", w) for w in name.strip().split())


def _by(k: Fraction) -> str:
    return "" if k == 1 else f"*{k}" if k.denominator == 1 else f"*({k})"


def _change(g: dict) -> list[Guess]:
    """Una o varias cantidades de lo mismo, sumadas en la unidad que se pide."""
    to = _unit(g["to"])
    pieces = [m for m in re.split(r"\s*(?:,|\sy)?\s+(?=\d)", re.sub(r"^una? ", "1 ", g["q"].strip())) if m]
    if to is None or not pieces:
        return []
    terms, rates = [], []
    for p in pieces:
        m = re.fullmatch(rf"({_N})\s*(.+)", p.strip())
        u = _unit(m[2]) if m else None
        if u is None or u[1] != to[1]:
            return []
        k = u[0] / to[0]
        terms.append(num(m[1]) + _by(k))
        rates.append(f"1 {_one(m[2])} = {k} {g['to'].strip(' ?.')}")
    if len(set(rates)) != len(rates) or len(pieces) > 1 and to[1] != {"T": 1} and len(to[1]) != 1:
        return []
    return [Guess("evaluar", " + ".join(terms), f"{'; '.join(rates)}")]


def _scale(g: dict) -> list[Guess]:
    small, big = _unit(g["u"]), _unit(g["to"])
    if small is None or big is None or small[1] != {"L": 1} or big[1] != {"L": 1}:
        return []
    k = small[0] / big[0]
    scale = g["s"].replace(".", "").replace(" ", "")
    return [Guess("evaluar", f"{num(g['n'])}*{scale}{_by(k)}", f"En la realidad es {scale} veces más grande; el resultado, en {g['to'].strip(' ?.')}")]


def _clock(g: dict) -> list[Guess]:
    h, m = int(g["h"]), int(g.get("m") or 0)
    if h > 23 or m > 59:
        return []
    a = Fraction(30 * (h % 12)) - Fraction(11 * m, 2)
    whole = f"(30*{h % 12} + {m}/2) - 6*{m}" if a >= 0 else f"6*{m} - (30*{h % 12} + {m}/2)"
    return [Guess("evaluar", whole if abs(a) <= 180 else f"360 - ({whole})", "En grados: la corta avanza 30 por hora y medio por minuto; la larga, 6 por minuto. El menor de los dos ángulos")]


_DAYS = "lunes|martes|miercoles|jueves|viernes|sabado|domingo"
_WEEK = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_WEEK_IDX = {k: i for i, k in enumerate(_DAYS.split("|"))}


def _weekday(g: dict) -> list[Guess]:
    n = int(g["n"])
    idx = _WEEK_IDX[g["d"]]
    rem = n % 7
    target = _WEEK[(idx + rem) % 7]
    return [Guess("modular", {"calculo": "division", "a": n, "b": 7}, f"Los días de la semana se repiten cada 7: resto {rem}, así que contando desde { _WEEK[idx] } será {target}")]


_U = r"[a-zµμ²³0-9^/ ]*?[a-z²³](?:\^?[23])?"
RULES = (
    (rf"(?:pasa(?:r)? |convierte |convertir |expresa |cuanto (?:es|son) |cuantos? (?:es|son) )?(?P<q>(?:{_N} ?|una? ){_U}(?:(?:,| y)? {_N} ?{_U})*) (?:a|en) (?P<to>{_U})\??", _change),
    (rf"cuant[oa]s (?P<to>{_U}) (?:son|hay en|es|tienen|equivalen a|dura[n]?) (?P<q>(?:{_N} ?|una? ){_U}(?:(?:,| y)? {_N} ?{_U})*)\??", _change),
    (rf"(?:en un (?:mapa|plano) (?:a|de) |a )?escala (?:de )?1 ?: ?(?P<s>\d[\d. ]*)[.,;]?,? (?:si (?:dos \w+ (?:estan|distan) )?a? ?)?(?P<n>{_N}) ?(?P<u>[a-z]+)(?: (?:en|del|sobre) el (?:mapa|plano))?[.,;]? ¿?(?:cuant[oa]s (?P<to>[a-z]+) son(?: en la realidad)?)\??", _scale),
    (r"(?:que |el )?angulo (?:que )?(?:forman |hay |entre |hay entre )(?:las )?(?:agujas|manecillas)(?: del? (?:un )?reloj)? a las? (?P<h>\d{1,2})(?::(?P<m>\d{2})| en punto)?\??", _clock),
    (rf"(?:si )?(?:hoy es (?P<d>{_DAYS}),? ¿?que dia (?:de la semana )?(?:sera|es) dentro de (?P<n>\d+) dias)\??", _weekday),
    (rf"que dia (?:de la semana )?(?:sera|es) dentro de (?P<n>\d+) dias,? si hoy es (?P<d>{_DAYS})\??", _weekday),
)

__all__ = ["RULES"]
