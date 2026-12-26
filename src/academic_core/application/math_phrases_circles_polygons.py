# SPDX-License-Identifier: MIT
"""Arcos y sectores, ángulos y diagonales de un polígono y rectángulos «de 3 por 4»."""

from __future__ import annotations


from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_told_problems import _POLYGONS
from academic_core.application.math_phrases_words import num

_N = r"\d+(?:[.,]\d+)?"
_U = r"(?: ?(?:cm|m|km|mm|metros|centimetros))?"
_ASK = r"(?:¿\s*)?(?:(?:cuanto (?:mide|vale)|cual es|calcula|halla|di|cuant[oa]s?)\s+)?(?:(?:el|la|los|las)\s+)?"
_ANGLE = rf"(?:un )?(?:angulo )?(?:central )?(?:de )?(?P<a>{_N}) ?(?:º|°|grados)"
_RADIUS = rf"(?:de )?radio (?:de )?(?P<r>{_N}){_U}"
_SIDES = "|".join(_POLYGONS)


def _slice(g: dict) -> list[Guess]:
    a, r = num(g["a"]), num(g["r"])
    if not 0 < float(a) <= 360:
        return []
    if plain(g["w"]).startswith(("area", "superficie")):
        return [Guess("simplificar", f"pi*({r})^2*{a}/360", "El área de un sector: la del círculo, por la parte de los 360° que ocupa")]
    return [Guess("simplificar", f"2*pi*{r}*{a}/360", "La longitud de un arco: la de la circunferencia, por la parte de los 360° que ocupa")]


def _polygon(g: dict) -> list[Guess]:
    n = _POLYGONS.get(plain(g.get("p") or "")) or int(g.get("n") or 0)
    if n < 3:
        return []
    if "diagonal" in (ask := plain(g["w"])):
        return [Guess("evaluar", f"{n}*({n} - 3)/2", f"De cada uno de los {n} vértices salen {n} − 3 diagonales, y cada una se cuenta dos veces")]
    if ask.startswith("suma"):
        return [Guess("evaluar", f"({n} - 2)*180", f"En grados: el polígono se parte en {n} − 2 triángulos, a 180° cada uno")]
    if "exterior" in ask or "central" in ask:
        return [Guess("evaluar", f"360/{n}", f"En grados: 360° entre {n}")]
    return [Guess("evaluar", f"({n} - 2)*180/{n}", f"En grados, si es regular: los {n} ángulos suman ({n} − 2)·180°")]


def _rectangle(g: dict) -> list[Guess]:
    a, b = num(g["a"]), num(g["b"])
    ask = plain(g["w"])
    if ask.startswith("perimetro"):
        return [Guess("evaluar", f"2*({a} + {b})", "El perímetro de un rectángulo, dos veces la suma de sus lados")]
    if ask.startswith("diagonal"):
        return [Guess("simplificar", f"sqrt({a}^2 + {b}^2)", "La diagonal de un rectángulo, por Pitágoras")]
    return [Guess("evaluar", f"{a}*{b}", "El área de un rectángulo, base por altura")]


_OF_ARC = r"(?:de |del )?(?:un |el )?(?:arco|sector)(?: de circunferencia| circular)?"
RULES = (
    (rf"{_ASK}(?P<w>longitud|area|superficie) {_OF_ARC}(?: de| con| y|,)* {_ANGLE}(?:,| y| con| de| en una circunferencia)* {_RADIUS}\??", _slice),
    (rf"{_ASK}(?P<w>longitud|area|superficie) {_OF_ARC}(?: de| con| y|,)* {_RADIUS}(?:,| y| con| de)* {_ANGLE}\??", _slice),
    (rf"{_ASK}(?P<w>(?:suma de (?:los )?)?angulos? (?:interior(?:es)?|exterior(?:es)?|central(?:es)?)|(?:numero de )?diagonales) ?(?:(?:hay |tiene )?(?:de|en|del) |tiene )(?:cada )?(?:un |el )?(?:(?P<p>{_SIDES})|poligono (?:regular )?de (?P<n>\d+) lados)(?: regular)?\??", _polygon),
    (rf"{_ASK}(?P<w>perimetro|area|superficie|diagonal) (?:de |del )(?:un |el )?rectangulo (?:de |con )?(?:lados )?(?P<a>{_N}){_U} (?:por|x|y) (?P<b>{_N}){_U}\??", _rectangle),
)

__all__ = ["RULES"]
