# SPDX-License-Identifier: MIT
"""Las frases de geometría: «recta que pasa por (1, 2) y (3, 6)», «distancia de (1, 2) a la recta 3x + 4y = 1», «focos de x²/9 + y²/4 = 1»."""

from __future__ import annotations

import re

from academic_core.application.math_entry import split
from academic_core.application.math_phrases_base import Guess, letters

_P = r"\(\s*[^()]+?,[^()]+?\)"
_CONIC = r"(?:conica|elipse|hiperbola|parabola|circunferencia|circulo)"


def _point(text: str) -> list[object]:
    return [int(c) if re.fullmatch(r"-?\d+", c) else c for c in split(text.strip()[1:-1], ",")]


def _points(which: str, why: str):
    def build(g: dict) -> list[Guess]:
        found = [_point(p) for p in re.findall(_P, g["ps"])]
        return [Guess("geometria", {"calculo": which} | dict(zip("ABC", found, strict=False)), why)] if len(found) == (2 if which == "dos_puntos" else 3) else []
    return build


def _of_three(g: dict) -> list[Guess]:
    return _points("tres_puntos", "Tres puntos: " + ("el plano que pasa por ellos" if len(_point(re.findall(_P, g["ps"])[0])) == 3 else "su triángulo y la circunferencia que pasa por ellos"))(g)


def _is_plane(text: str) -> bool:
    return bool(re.search(r"(?<![^\W\d_])z(?![^\W\d_])", text))


_ASKED = (("distancia", "Distancia"), ("proyeccion", "Proyección"), ("simetrico", "Simétrico"), ("perpendicular", "erpendicular por el punto"), ("paralel", "aralel"))
_OF_CONIC = (("foco", "Foco"), ("vertice", "Vértice"), ("excentricidad", "Excentricidad"), ("asintota", "Asíntota"), ("directriz", "Directriz"), ("semieje", "Semiejes"), ("centro", "Centro"), ("radio", "Radio"))


def _wanted(text: str, rows) -> list[str]:
    from academic_core.application.math_catalog import plain

    t = plain(text)
    return [row for at, row in sorted((t.find(w), row) for w, row in rows) if at >= 0]


def _point_and(g: dict) -> list[Guess]:
    """Con lo que se pide delante."""
    return [Guess(x.op, x.entry | {"pide": w}, x.why) if (w := _wanted(g["all"].replace(g["p"], "").replace(g["e"], ""), _ASKED)[:1]) else x for x in _point_object(g)]


def _point_object(g: dict) -> list[Guess]:
    p, e = _point(g["p"]), g["e"].strip()
    if len(p) == 2 and not _is_plane(e):
        return [Guess("geometria", {"calculo": "punto_recta", "P": p, "recta": e}, "Un punto y una recta: distancia, proyección, paralela y perpendicular")]
    return [Guess("geometria", {"calculo": "punto_plano", "P": p, "plano": e}, "Un punto y un plano: distancia, proyección y plano paralelo")] if len(p) == 3 else []


def _two(g: dict) -> list[Guess]:
    r, s = g["r"].strip(), g["s"].strip()
    if _is_plane(r) or _is_plane(s) or "plano" in g["what"]:
        return [Guess("geometria", {"calculo": "dos_planos", "plano": r, "plano2": s}, "Dos planos: posición, recta común y ángulo")]
    return [Guess("geometria", {"calculo": "dos_rectas", "recta": r, "recta2": s}, "Dos rectas: posición, punto de corte y ángulo")]


def conic(equation: str) -> list[Guess]:
    if re.search(r"(?<![a-zA-Z])z(?![a-zA-Z])", equation):
        return [Guess("geometria", {"calculo": "cuadrica", "ecuacion": equation.strip()}, "Una cuádrica: qué superficie es")]
    return [Guess("geometria", {"calculo": "conica", "ecuacion": equation.strip()}, "Una cónica: qué es y sus elementos")]


def _conic(g: dict) -> list[Guess]:
    m = re.fullmatch(r"\s*y\s*=\s*(?P<f>[^=y]+)", g["e"])
    if m and "x" in letters(m["f"]) and (set(letters(m["f"])) - {"x"} or re.search(r"[³-⁹√|]|\^\s*[^\s2]|\w{2,}\(|/[^/]*x", m["f"])):       # y = x² − a, y = x³ − 2: una curva, no una cónica
        return [Guess("estudio", {"expr": m["f"].strip(), "var": "x"}, "El estudio de una función")]
    wanted = _wanted(g["all"].replace(g["e"], ""), _OF_CONIC) if g.get("all") else []
    return [Guess(x.op, x.entry | ({"pide": wanted} if wanted else {}), x.why) for x in conic(g["e"])]


_E = r"(?P<e>[^=]+=(?:(?!\bque\b|\bpor\b)[^=])+)"
RULES = (
    (rf"(?:ecuacion de la |halla la )?(?:recta|pendiente|mediatriz|punto medio|segmento)\s*(?:que pasa |que une |de la recta que pasa |del segmento |de |entre )*(?:por |entre |de )?(?:los puntos )?(?P<ps>{_P}\s*(?:,|y|e|a)?\s*{_P})", _points("dos_puntos", "Dos puntos: su recta, la distancia, el punto medio y la mediatriz")),
    (rf"(?:ecuacion del? |halla (?:el |la )?|area del? )?(?:plano|triangulo|circunferencia|circuncentro|baricentro|puntos)\s*(?:que pasa |determinado |de vertices |formado |con vertices |de )*(?:por |en )?(?:los puntos )?(?P<ps>{_P}\s*(?:,|y|e)?\s*{_P}\s*(?:,|y|e)?\s*{_P})", _of_three),
    (rf"(?P<all>(?:(?:la )?ecuacion de (?:la )?)?recta que pas[ae] por\s+(?:el )?(?:punto )?(?:[a-z]\s*=?\s*)?(?P<p>{_P})\s*(?:,|y)?\s*(?:que )?(?:es |sea )?(?:paralela|perpendicular)\s+al?\s+(?:la )?(?:recta )?{_E})", _point_and),
    (rf"(?P<all>(?:distancia|proyeccion|(?:punto )?simetrico|perpendicular|paralela|plano paralelo|recta paralela|recta perpendicular)\s*(?:de |del |desde |ortogonal )*(?:el )?(?:punto )?(?P<p>{_P})\s*(?:al? |sobre |respecto (?:al?|del?) |y |hasta )?(?:la |el )?(?:recta |plano )?{_E})", _point_and),
    (rf"(?P<all>(?:distancia|paralela|perpendicular|recta paralela|recta perpendicular|plano paralelo)\s*(?:entre |al? )*(?:la |el )?(?:recta |plano )?{_E}\s+(?:y (?:el |del )?(?:punto )?|que (?:pasa|pase) por (?:el punto )?|por (?:el punto )?)(?P<p>{_P}))", _point_and),
    (r"(?P<what>(?:angulo|distancia|interseccion|corte|punto de corte|posicion(?: relativa)?|recta comun)\s*(?:de |entre )*(?:las |los )?(?:rectas|planos))\s*:?\s*(?P<r>[^=]+=[^=]+?)\s*(?:,|;|\by\b|\be\b)\s+(?P<s>[^=]+=[^=]+)", _two),
    (rf"(?P<all>(?:(?:focos?|vertices?|excentricidad|asintotas|semiejes|ejes|centro(?: y radio)?|radio|directriz|elementos|identifica|clasifica|estudia|estudio)\s*(?:,\s*|y |e )?(?:de |del |la |el |los |las )*)+(?:{_CONIC}\s*(?:de ecuacion )?)?:?\s*(?P<e>[^=]*\by\b[^=]*=[^=]+|[^=]*y\^?2[^=]*=[^=]+|[^=]+=[^=]*y[^=]*))", _conic),
    (rf"(?P<all>{_CONIC}\s*(?:de ecuacion )?:?\s*{_E})", _conic),
    (rf"(?:(?:que |cual )?(?:tipo de )?|clasifica |identifica |estudia |di que |el tipo de )?(?:la |es la |una )?(?:cuadrica|superficie)\s*(?:es |representa |de ecuacion |dada por |tiene por ecuacion )*(?:la )?:?\s*{_E}", lambda g: [Guess("geometria", {"calculo": "cuadrica", "ecuacion": g["e"].strip(" ¿?")}, "Una cuádrica: qué superficie es")]),
)

__all__ = ["RULES", "conic"]
