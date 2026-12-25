# SPDX-License-Identifier: MIT
"""Los ángulos de un polígono, el tercer ángulo de un triángulo y a qué hora alcanza el que sale después."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"\d+(?:[.,]\d+)?"
_SIDES = {"triangulo": 3, "cuadrado": 4, "cuadrilatero": 4, "pentagono": 5, "hexagono": 6, "heptagono": 7, "octogono": 8, "octagono": 8, "eneagono": 9, "nonagono": 9, "decagono": 10, "undecagono": 11, "dodecagono": 12}
_POLYGON = rf"(?:un |una |el )?(?:(?P<w>{'|'.join(_SIDES)})(?: regular)?|poligono (?P<reg>regular )?de (?P<n>\d+) lados)"


def _sides(m: re.Match) -> int:
    n = int(m["n"]) if m["n"] else _SIDES[m["w"]]
    return n if 3 <= n <= 10000 else 0


def _polygon(t: str) -> list[Guess]:
    m = re.fullmatch(rf"(?:cuanto (?:suman|vale la suma de) (?:todos )?|(?:calcula |halla )?(?:la )?suma de )(?:los )?angulos (?:interiores )?(?:de |del ){_POLYGON}", t)
    if m and (n := _sides(m)):
        return [Guess("simplificar", f"({n} - 2)*180", f"En grados: se parte en {n - 2} triángulos, y cada uno suma 180°")]
    m = re.fullmatch(rf"(?:cuanto (?:mide|vale)|(?:calcula |halla )(?:cuanto mide )?|cual es) ?(?:cada |el |la medida de cada |la medida del )?angulo (?P<k>interior |central |exterior )?(?:de |del ){_POLYGON}", t)
    if not m or not (n := _sides(m)) or not ("regular" in t or m["w"] == "cuadrado"):        # solo en uno regular miden todos lo mismo
        return []
    if (m["k"] or "").strip() in ("central", "exterior"):
        return [Guess("simplificar", f"360/{n}", f"En grados: los {n} iguales dan una vuelta entera")]
    return [Guess("simplificar", f"({n} - 2)*180/{n}", f"En grados: los {n} ángulos suman {(n - 2) * 180}° y son iguales")]


def _third(t: str) -> list[Guess]:
    m = re.fullmatch(rf"(?:un triangulo (?:tiene|con)|(?:dos|2) (?:de los )?angulos de un triangulo (?:miden|son)|en un triangulo,? (?:dos|2) (?:de los )?angulos (?:miden|son)) (?:(?:dos |2 )?angulos (?:de |que miden )?)?(?P<a>{_N}) ?(?:°|º|grados)? y (?:de )?(?P<b>{_N}) ?(?:°|º|grados)\s*[.,;]? ?¿?(?:cuanto (?:mide|vale)|calcula|halla|cual es) (?:el )?(?:(?:angulo )?(?:tercero|que falta|restante)|(?:tercer|otro) angulo|otro)", t)
    if not m:
        return []
    a, b = (Fraction(m[k].replace(",", ".")) for k in "ab")
    if a <= 0 or b <= 0 or a + b >= 180:
        return []
    return [Guess("simplificar", f"180 - {m['a'].replace(',', '.')} - {m['b'].replace(',', '.')}", "En grados: los tres ángulos de un triángulo suman 180°")]


_CLOCK = r"(?:a )?las (?P<{0}>\d{{1,2}})(?:[:.](?P<{1}>\d\d))?(?: ?h(?:oras)?)?(?: de la (?:manana|tarde))?"


def _chase(t: str) -> list[Guess]:
    """«Un tren sale a las 9:00 a 80 km/h y otro a las 10:00 a 120 km/h en el mismo sentido. ¿Cuándo lo alcanza?»"""
    m = re.search(rf"\bsale(?: de [a-zñ ]+?)? {_CLOCK.format('h1', 'm1')},? (?:a|con una velocidad de) (?P<v>{_N}) ?km/h.*?\b(?:y|sale)\b.*?{_CLOCK.format('h2', 'm2')},? (?:.*? )??(?:a|con una velocidad de) (?P<w>{_N}) ?km/h", t)
    if not m or not re.search(r"\balcanz\w+", t) or re.search(r"\b(?:sentido contrario|opuesto|encuentro|se cruzan)\b", t) or len(re.findall(r"km\b", t)) != 2 or "tarde" in t or \
            not re.search(r"\bcuando\b|\ba que hora\b|\bcuanto (?:tiempo )?(?:tarda|tardara)\b", t):
        return []
    v, w = (Fraction(m[k].replace(",", ".")) for k in "vw")
    late = Fraction(int(m["h2"]) * 60 + int(m["m2"] or 0) - int(m["h1"]) * 60 - int(m["m1"] or 0), 60)
    if late <= 0 or w <= v or v <= 0 or max(int(m["h1"]), int(m["h2"])) > 24:
        return []
    hours = v * late / (w - v)
    minutes = (int(m["h2"]) * 60 + int(m["m2"] or 0)) + hours * 60
    at = f"a las {int(minutes) // 60}:{int(minutes) % 60:02d}" if minutes < 1440 else "al día siguiente"
    return [Guess("simplificar", f"{v}*({late})/({w} - {v})", f"Horas desde que sale el segundo; lo alcanza {at}{'' if minutes.denominator == 1 else ' y pico'}. El primero lleva {v * late} km de ventaja y cada hora se acercan {w - v} km")]


def angles_and_chases(raw: str) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(raw)).strip(" ?¿¡!.")
    if len(t) > 300 or not re.search(r"\bangulos?\b|\balcanz", t):
        return []
    return _polygon(t) or _third(t) or _chase(t)


__all__ = ["angles_and_chases"]
