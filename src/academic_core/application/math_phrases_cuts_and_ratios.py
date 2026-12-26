# SPDX-License-Identifier: MIT
"""Dónde se cortan dos rectas o curvas, para qué valores se cumple una desigualdad, una razón trigonométrica a partir de otra, y el número que sigue en una lista."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_RATIO = r"(seno|coseno|tangente)"
_QUADRANT = {"agudo": 1, "del primer cuadrante": 1, "del segundo cuadrante": 2, "obtuso": 2, "del tercer cuadrante": 3, "del cuarto cuadrante": 4}
_SIGN = {"seno": (1, 1, -1, -1), "coseno": (1, -1, -1, 1), "tangente": (1, -1, 1, -1)}


def _ratio(t: str) -> list[Guess]:
    """«El seno de un ángulo agudo es 0,6. ¿Cuánto vale el coseno?»"""
    m = re.fullmatch(rf"(?:si )?el {_RATIO} de un angulo ({'|'.join(_QUADRANT)}) (?:es|vale) ([-−]?\d+(?:[.,]\d+)?(?:/\d+)?)[.,;] (?:cuanto (?:vale|es)|calcula|halla|cual es) (?:el |la |su )?{_RATIO}".replace("el (seno", "(?:el|la) (seno", 1), t)
    if not m or m[1] == m[4]:
        return []
    try:
        x = Fraction(m[3].replace(",", ".").replace("−", "-"))
    except (ValueError, ZeroDivisionError):
        return []
    q = _QUADRANT[m[2]] - 1
    if not x or (x > 0) != (_SIGN[m[1]][q] > 0) or m[1] != "tangente" and abs(x) >= 1:
        return []
    a, other = abs(x), f"sqrt(1 - ({abs(x)})^2)"
    if m[1] == "tangente":
        value = f"1/sqrt(1 + ({a})^2)" if m[4] == "coseno" else f"({a})/sqrt(1 + ({a})^2)"
    elif m[4] == "tangente":
        value = f"({a})/{other}" if m[1] == "seno" else f"{other}/({a})"
    else:
        value = other
    return [Guess("simplificar", value if _SIGN[m[4]][q] > 0 else f"-({value})", "Con sen² + cos² = 1, y el signo que toca en ese cuadrante")]


def _by_sides(t: str) -> list[Guess]:
    """«Un triángulo tiene lados 5, 6 y 7. ¿Qué área tiene?»"""
    n = r"(\d+(?:[.,]\d+)?)(?: ?(?:mm|cm|dm|m|km))?"
    m = re.fullmatch(rf"(?:un |el )?triangulo (?:tiene|con|de)? ?(?:de )?(?:los |unos )?lados (?:de |que miden |miden )?{n}, {n},? y {n}[.,;] (?:que|cual es (?:el|su)|calcula (?:el|su)|halla (?:el|su)) (area|superficie|perimetro)(?: tiene)?", t)
    if not m or len(set(re.findall(r"(?<=\d) ?(mm|cm|dm|m|km)\b", t))) > 1:
        return []
    a, b, c = (m[k].replace(",", ".") for k in (1, 2, 3))
    if m[4] == "perimetro":
        return [Guess("evaluar", f"{a} + {b} + {c}", "La suma de los tres lados")]
    return [Guess("triangulo", {"a": int(a) if a.isdigit() else a, "b": int(b) if b.isdigit() else b, "c": int(c) if c.isdigit() else c, "pide": "área"}, "Un triángulo por sus tres lados")]


def _next(t: str) -> list[Guess]:
    """«¿Cuál es el siguiente número: 2, 5, 10, 17, 26?»"""
    m = re.fullmatch(r"(?:cual es|que|halla|di|calcula) (?:el )?(?:siguiente |proximo )?(?:numero|termino)(?: (?:sigue|viene despues|siguiente))?(?: (?:en|de) (?:la|esta) (?:serie|sucesion|lista|secuencia))?(?: en)?:? ?((?:-?\d+(?:, | ?; ?)){3,}-?\d+)(?: ?,? ?(?:\.\.\.|…))?", t)
    if not m or not re.search(r"siguiente|proximo|sigue|viene", t):
        return []
    return [Guess("discreta", {"calculo": "termino_general", "terminos": [int(x) for x in re.findall(r"-?\d+", m[1])]}, "La ley más sencilla que cumplen los que se dan; con otra ley podría seguir otro")]


def _cut(text: str) -> list[Guess]:
    """«¿En qué punto se cortan y = 2x + 1 y y = -x + 4?»"""
    m = re.search(r"(?i)(?:d[oó]nde|en qu[eé] puntos?|(?:halla|calcula|encuentra|determina)\w* (?:el|los) puntos? (?:en (?:el )?que|donde)) se (?:cortan|cruzan|encuentran) (?:las (?:rectas|curvas|funciones|gr[aá]ficas) )?(?:de )?([yY]\s*=\s*[^=?¿;]+?),? (?:y|e|con) (?:la recta |la curva |la par[aá]bola )?([yY]\s*=\s*[^=?¿;]+?)\s*[?.]*$", text.strip())
    if not m or re.search(r"[a-záéíóúñ]{5,}", m[1] + m[2]):
        return []
    return [Guess("resolver", {"ecuaciones": f"{m[1].strip()}; {m[2].strip()}"}, "Los puntos que están en las dos a la vez")]


def _holds(text: str) -> list[Guess]:
    """«¿Para qué valores de x es x² - 5x + 6 < 0?»"""
    m = re.search(r"(?i)(?:para qu[eé]|qu[eé]|(?:halla|calcula|encuentra|determina)\w* los) valores (?:de|toma) ([a-z])(?: para los que| que hacen que)?(?: se cumple(?: que)?| es| son| verifican| cumplen| se tiene(?: que)?)? ([^?¿]*(?:<=|>=|<|>|≤|≥)[^?¿=<>]*)\s*[?.]*$", text.strip())
    if not m or re.search(r"[a-záéíóúñ]{5,}", m[2]) or not re.search(rf"(?<![a-z]){m[1]}", m[2]) or len(re.findall(r"[<>≤≥]", m[2])) != 1:
        return []
    return [Guess("resolver_inequidad", m[2].strip(" .").replace("≥", ">=").replace("≤", "<="), "Los valores que la cumplen")]


def cuts_and_ratios(text: str) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(text)).strip(" .?!¿")
    t = re.sub(r"\s*[?!] *", ". ", t).replace("¿", "").replace("  ", " ")
    if len(t) > 300:
        return []
    return _ratio(t) or _by_sides(t) or _next(t) or _cut(text) or _holds(text)


__all__ = ["cuts_and_ratios"]
