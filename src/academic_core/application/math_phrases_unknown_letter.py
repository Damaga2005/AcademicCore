# SPDX-License-Identifier: MIT
"""«Halla a para que…» con una integral o una tangente: «a tal que la integral de (x − a)·sen(3x) entre 0 y π/3 sea 2π/9»."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import Guess, body, letters

_HEAD = r"(?:(?:halla|calcula|encuentra|determina|di|cual(?:es)? (?:es|son))\s+)?(?:para (?:que|cuales) )?(?:el |los )?(?:valor(?:es)? )?(?:real(?:es)? )?(?:del? )?(?:el )?(?:parametro )?(?P<k>[a-zλμ])\s*,?\s*(?:de forma que|(?:tal(?:es)? |de modo |para )?que|para los que|con los que|hacen que|de manera que)?\s+"
_IS = r"(?:es|sea|valga|vale|igual a|sea igual a|es igual a|=)"


def _integral(g: dict) -> list[Guess]:
    f, k = body(g["f"]), g["k"]
    var = g.get("v") or ("x" if "x" in letters(f) else next((v for v in letters(f) if v != k), "x"))
    if k not in {*letters(f), *letters(g["a"]), *letters(g["b"])} or var == k:
        return []
    return [Guess("aplicacion_integral", {"tipo": "valor_de_la_letra", "f": f, "var": var, "a": g["a"].strip(), "b": g["b"].strip(), "valor": g["w"].strip(" .?"), "letra": k}, f"El valor de {k} con el que la integral vale lo que se dice")]


def _tangent(g: dict) -> list[Guess]:
    f, line, k = body(g["f"]), re.sub(r"^\s*y\s*=", "", g["r"]).strip(" .?"), g["k"]
    if {*letters(f), *letters(line)} != {"x", k}:
        return []
    return [Guess("derivar", {"expr": f, "var": "x", "tangente": f"y = {line}", "letra": k}, f"Los valores de {k} con los que la recta es tangente a la curva")]


_LINE = r"(?:la )?(?:recta )?(?:de ecuacion )?(?P<r>y\s*=\s*[^=]+?)"
_CURVE = r"(?:la )?(?:grafica |curva |parabola |funcion )*(?:de )?(?:la )?(?:funcion )?(?P<f>(?:\w\(x\)\s*=|y\s*=)?\s*[^=]+?)"
RULES = (
    (rf"{_HEAD}(?:la )?(?:integral (?:definida )?(?:de )?|∫\s*)(?P<f>.+?)\s*(?:\bd(?P<v>[a-z])\b)?\s*(?:,\s*)?(?:entre|desde|de)\s+(?P<a>[^\s]+)\s+(?:y|hasta|a)\s+(?P<b>[^\s]+)\s*,?\s*{_IS}\s*(?P<w>[^=]+)", _integral),
    (rf"{_HEAD}(?:la )?(?:integral (?:definida )?(?:de )?|∫\s*)(?:entre|desde|de)\s+(?P<a>[^\s]+)\s+(?:y|hasta|a)\s+(?P<b>[^\s]+)\s+de\s+(?P<f>.+?)\s*(?:\bd(?P<v>[a-z])\b)?\s*,?\s*{_IS}\s*(?P<w>[^=]+)", _integral),
    (rf"{_HEAD}{_LINE}\s+(?:es|sea)\s+tangente\s+a\s+{_CURVE}", _tangent),
    (rf"{_HEAD}{_CURVE}\s+(?:es|sea)\s+tangente\s+a\s+{_LINE}", _tangent),
)

__all__ = ["RULES"]
