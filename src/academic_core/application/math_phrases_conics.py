# SPDX-License-Identifier: MIT
"""La ecuación de una elipse o una hipérbola por sus datos: los focos y un semieje, los vértices o la excentricidad; o el centro y los dos semiejes."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_N = r"-?\d+(?:[.,]\d+)?(?:/\d+)?"
_P = rf"\(\s*({_N})\s*[,;]\s*({_N})\s*\)"
_FILL = r"\b(?:ecuacion|reducida|general|de|del|la|el|los|las|una?|que|tiene|con|por|y|e|sus?|cuy[oa]s?|es|son|esta|estan|en|halla|calcula|escribe|determina|encuentra|sabiendo|igual|a|mide|vale|elipse|hiperbola|conica|origen|centrada|centro|hipotesis)\b"


def _q(text: str) -> Fraction:
    return Fraction(text.replace(",", "."))


def _shifted(v: str, c: Fraction) -> str:
    return f"{v}^2" if not c else f"({v} {'-' if c > 0 else '+'} {abs(c)})^2"


def conics(raw: str, clean) -> list[Guess]:  # noqa: ARG001 - la misma forma que las otras lecturas del texto original
    t = re.sub(r"\s+", " ", plain(raw)).strip(" .?¿")
    kinds = [k for k in ("elipse", "hiperbola") if re.search(rf"\b{k}\b", t)]
    if len(kinds) != 1 or len(t) > 300 or "=" in re.sub(rf"\b(?:[abce]|excentricidad)\s*=\s*{_N}", "", t):
        return []
    ellipse, rest = kinds[0] == "elipse", t
    got: dict[str, object] = {}

    def take(key: str, pattern: str) -> None:
        nonlocal rest
        if m := re.search(pattern, rest):
            v = [_q(x) for x in m.groups() if x is not None]
            got[key] = ((v[0], v[1]), (v[2], v[3])) if len(v) == 4 else (v[0], v[1]) if len(v) == 2 else v[0]
            rest = rest[: m.start()] + " " + rest[m.end():]
    of = r"\s*(?:=|:|de|es|son|en|igual a|mide|vale)?\s*"
    take("foci", rf"focos?{of}{_P}\s*(?:y|,|;)\s*(?:en )?{_P}")
    take("vertices", rf"vertices?{of}{_P}\s*(?:y|,|;)\s*(?:en )?{_P}")
    take("center", rf"(?:centro|centrada){of}{_P}")
    if "center" not in got and re.search(r"\b(?:centro|centrada) (?:en )?(?:el )?origen\b", rest):
        got["center"] = (Fraction(0), Fraction(0))
    take("both", rf"semiejes{of}({_N})\s*(?:y|,)\s*({_N})")
    long, short = ("mayor", "menor") if ellipse else ("(?:real|transverso)", "(?:imaginario|conjugado|no transverso)")
    take("a", rf"(?:semieje {long}|\ba\b(?=\s*=)){of}({_N})")
    take("b", rf"(?:semieje {short}|\bb\b(?=\s*=)){of}({_N})")
    take("2a", rf"(?<!semi)eje {long}{of}({_N})")
    take("2b", rf"(?<!semi)eje {short}{of}({_N})")
    take("e", rf"(?:excentricidad|\be\b(?=\s*=)){of}({_N})")
    if re.search(r"\d", rest) or re.search(r"[a-z]", re.sub(_FILL, " ", rest)):
        return []
    a = got.get("a") or (got["2a"] / 2 if "2a" in got else None)
    b = got.get("b") or (got["2b"] / 2 if "2b" in got else None)
    if any(isinstance(v, Fraction) and v <= 0 for v in (a, b, got.get("e", Fraction(1)))):
        return []
    what = "La elipse" if ellipse else "La hipérbola"
    if "foci" in got:
        f, g = got["foci"]
        c2 = ((f[0] - g[0]) ** 2 + (f[1] - g[1]) ** 2) / 4
        middle = ((f[0] + g[0]) / 2, (f[1] + g[1]) / 2)
        if not c2 or got.get("center", middle) != middle or "both" in got:
            return []
        ways = []
        if a:
            ways.append(a * a)
        if b:
            ways.append(c2 + b * b if ellipse else c2 - b * b)
        if "e" in got:
            ways.append(c2 / got["e"] ** 2)
        if "vertices" in got:
            p, q = got["vertices"]
            if ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) != middle or (p[0] - q[0]) * (f[1] - g[1]) != (p[1] - q[1]) * (f[0] - g[0]):
                return []                                   # los otros vértices de la elipse, o de otra curva
            ways.append(((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) / 4)
        if not ways or len(set(ways)) != 1 or not (ways[0] > c2 if ellipse else 0 < ways[0] < c2):
            return []
        return [Guess("geometria", {"calculo": "dos_focos", "F1": [str(x) for x in f], "F2": [str(x) for x in g], "a2": str(ways[0])}, f"{what}, por sus dos focos y el semieje a (a² = {ways[0]})")]
    if "center" in got and "vertices" not in got and "e" not in got:
        if "both" in got:
            a, b = got["both"]
        if not a or not b or min(a, b) <= 0 or ellipse and "both" not in got and a < b:
            return []
        h, k = got["center"]
        return [Guess("geometria", {"calculo": "conica", "ecuacion": f"{_shifted('x', h)}/{a * a if (a * a).denominator == 1 else f'({a * a})'} {'+' if ellipse else '-'} {_shifted('y', k)}/{b * b if (b * b).denominator == 1 else f'({b * b})'} = 1"}, f"{what}, por su centro y sus semiejes, con el primero en horizontal")]
    return []


__all__ = ["conics"]
