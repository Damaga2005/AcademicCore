# SPDX-License-Identifier: MIT
"""Rectas del espacio en palabras: «posición relativa de la recta que pasa por (1, 2, −5) y (2, 4, −11) y la recta x − 2y + 3z = 3, x − y = 0»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.domain.circuits.mathlab import geometria_analitica, rectas_del_espacio
from academic_core.errors import AcademicCoreError

_BEFORE = re.compile(r"(?:(?:de|del|entre|que|forman?|las|los|el|la|sus?|rectas?|planos?|puntos?|a|al|y|e|esta|dada|dado|definida|determinada|por|cortes?|interseccion|ecuacion(?:es)?|parametricas?|pasa|une|con)\b\s*|[:,]\s*)+")
_NAME = re.compile(r"(?:[rstπ]\d?|pi)\s*(?:≡|:|=(?=\s*\())\s*")


def _clean(text: str) -> tuple[str, str]:
    """(las palabras de delante, lo que queda)."""
    text = text.strip(" ,;.")
    m = _BEFORE.match(plain(text))
    words = plain(text)[:m.end()] if m else ""
    rest = text[len(words):]
    return words, _NAME.sub("", rest, count=1) if _NAME.match(rest) else rest


def _what(text: str) -> tuple[str, object] | None:
    """("recta" | "plano" | "punto", lo escrito); None si no es nada de eso."""
    words, rest = _clean(text)
    if re.fullmatch(r"(?:[A-Z]\s*)?\([^()=]+,[^()=]+,[^()=]+\)", rest) and not re.search(r"(?<![a-z])[a-zλμ](?![a-z])", rest):
        return ("punto", [int(c) if re.fullmatch(r"-?\d+", c.strip()) else c.strip() for c in rest[rest.index("(") + 1:-1].split(",")])
    try:
        rectas_del_espacio.lee(rest)
        return "recta", rest
    except (AcademicCoreError, ValueError, IndexError):
        pass
    if "recta" in words or rest.count("=") != 1:
        return None
    try:
        geometria_analitica.ecuacion(rest, 3)
        return ("plano", rest) if re.search(r"z", rest) or "plano" in words else None
    except (AcademicCoreError, ValueError):
        return None


def _two(g: dict) -> list[Guess]:
    text = g["t"]
    low = plain(text)
    if len(low) != len(text):
        text = low
    for m in re.finditer(r"\s+(?:y|e|a|al|con|sobre|respecto (?:a|de|del?))\s+|\s*[;,]\s*", text):
        one, two = _what(text[:m.start()]), _what(text[m.end():])
        kinds = {k[0]: k[1] for k in (one, two) if k}
        if not one or not two or "recta" not in kinds:
            continue
        if one[0] == two[0]:
            return [Guess("geometria", {"calculo": "rectas_espacio", "recta": one[1], "recta2": two[1]}, "Dos rectas del espacio: posición, distancia y ángulo")]
        if "plano" in kinds:
            return [Guess("geometria", {"calculo": "recta_plano", "recta": kinds["recta"], "plano": kinds["plano"]}, "Una recta y un plano: posición, corte y ángulo")]
        return [Guess("geometria", {"calculo": "punto_recta_espacio", "P": kinds["punto"], "recta": kinds["recta"]}, "Un punto y una recta del espacio: distancia, proyección y planos")]
    return []


RULES = ((r"(?:(?:estudia|calcula|halla|determina|di|cual es|la|el|un|una)\s+)*(?:posicion(?: relativa)?|distancia|(?:coseno del? )?angulo|punto de corte|corte|interseccion|punto comun|perpendicular comun|proyeccion|simetrico|punto simetrico|punto mas cercano)\s+(?P<t>.+)", _two),)

__all__ = ["RULES"]
