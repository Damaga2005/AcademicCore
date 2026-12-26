# SPDX-License-Identifier: MIT
"""«Halla a para que…» con una integral o una tangente: «a tal que la integral de (x − a)·sen(3x) entre 0 y π/3 sea 2π/9»."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import Guess, body, letters

_HEAD = r"(?:(?:halla|calcula|encuentra|determina|di|cual(?:es)? (?:es|son))\s+)?(?:para (?:que|cuales) )?(?:el |los )?(?:valor(?:es)? )?(?:real(?:es)? )?(?:del? )?(?:el )?(?:parametro )?(?P<k>[a-zλμ])\s*,?\s*(?:de forma que|(?:tal(?:es)? |de modo |para )?que|para los que|con los que|hacen que|de manera que)?\s+"
_HEAD_POS = _HEAD.replace(r"(?P<k>[a-zλμ])", r"(?:(?P<pos2>positivos?) )?(?:de )?(?P<k>[a-zλμ])(?P<pos>\s*>\s*0|\s+positiv[oa]|,?\s+con [a-z]\s*>\s*0,?)?")
_IS = r"(?:es|sea|valga|vale|igual a|sea igual a|es igual a|=)"


def _integral(g: dict) -> list[Guess]:
    f, k = body(g["f"]), g["k"]
    var = g.get("v") or ("x" if "x" in letters(f) else next((v for v in letters(f) if v != k), "x"))
    if k not in {*letters(f), *letters(g["a"]), *letters(g["b"])} or var == k:
        return []
    return [Guess("aplicacion_integral", {"tipo": "valor_de_la_letra", "f": f, "var": var, "a": g["a"].strip(), "b": g["b"].strip(), "valor": g["w"].strip(" .?"), "letra": k}, f"El valor de {k} con el que la integral vale lo que se dice")]


def _area(g: dict) -> list[Guess]:
    """El área encerrada por dos curvas (o una y el eje X) con una letra dentro."""
    f = body(g["f"])
    h = "0" if not g.get("h") or re.fullmatch(r"(?:el )?eje (?:de )?(?:las )?(?:x|abscisas|ox)|y\s*=\s*0", g["h"].strip().lower()) else body(g["h"])
    k = g["k"]
    if {*letters(f), *letters(h)} != {"x", k} or re.search(r"[a-z]{4,}", f"{f} {h}"):
        return []
    return [Guess("aplicacion_integral", {"tipo": "area_con_letra", "f": f, "g": h, "var": "x", "valor": re.sub(r"\s*(?:u\.?(?: ?a\.?|²|\^2)?|unidades(?: cuadradas| de area| de superficie)?)$", "", g["w"].strip(" .?")), "letra": k} | ({"positiva": True} if g.get("pos") or g.get("pos2") else {}), f"El valor de {k} con el que las dos curvas encierran esa área")]


def _tangent(g: dict) -> list[Guess]:
    f, line, k = body(g["f"]), re.sub(r"^\s*y\s*=", "", g["r"]).strip(" .?"), g["k"]
    if {*letters(f), *letters(line)} != {"x", k}:
        return []
    return [Guess("derivar", {"expr": f, "var": "x", "tangente": f"y = {line}", "letra": k}, f"Los valores de {k} con los que la recta es tangente a la curva")]


def _equation(g: dict) -> list[Guess]:
    """«halla a si a + 2 = 5»: una ecuación en esa letra, sin ninguna otra."""
    e, k = g["e"].strip(" .?"), g["k"]
    if letters(e) != [k] or re.search(r"[^\W\d_]{3,}", re.sub(r"sen|sin|cos|tan|ln|log|exp|sqrt|raiz", "", e)):
        return []
    return [Guess("resolver", {"ecuacion": e, "var": k} if k != "x" else e, f"Una ecuación en {k}")]


_LINE = r"(?:la )?(?:recta )?(?:de ecuacion )?(?P<r>y\s*=\s*[^=]+?)"
_CURVE = r"(?:la )?(?:grafica |curva |parabola |funcion )*(?:de )?(?:la )?(?:funcion )?(?P<f>(?:\w\(x\)\s*=|y\s*=)?\s*[^=]+?)"
RULES = (
    (rf"{_HEAD}(?:la )?(?:integral (?:definida )?(?:de )?|∫\s*)(?P<f>.+?)\s*(?:\bd(?P<v>[a-z])\b)?\s*(?:,\s*)?(?:entre|desde|de)\s+(?P<a>[^\s]+)\s+(?:y|hasta|a)\s+(?P<b>[^\s]+)\s*,?\s*{_IS}\s*(?P<w>[^=]+)", _integral),
    (rf"{_HEAD}(?:la )?(?:integral (?:definida )?(?:de )?|∫\s*)(?:entre|desde|de)\s+(?P<a>[^\s]+)\s+(?:y|hasta|a)\s+(?P<b>[^\s]+)\s+de\s+(?P<f>.+?)\s*(?:\bd(?P<v>[a-z])\b)?\s*,?\s*{_IS}\s*(?P<w>[^=]+)", _integral),
    (rf"{_HEAD_POS}(?:el )?area\s+(?:del recinto |de la region |de la figura )?(?:encerrad[ao] |limitad[ao] |comprendid[ao] |delimitad[ao] )?(?:entre|por|de)\s+(?:las )?(?:la )?(?:curvas? |graficas? (?:de )?|funciones |parabolas? )*(?P<f>[^=]*=?[^=]+?)\s+(?:y|e|con)\s+(?:por )?(?:la )?(?:curva |recta |parabola |grafica (?:de )?)*(?P<h>(?:el )?eje [^=]+?|(?:y|\w\(x\))\s*=\s*[^=]+?)\s*,?\s+{_IS}\s*(?P<w>[^=]+)", _area),
    (rf"{_HEAD}{_LINE}\s+(?:es|sea)\s+tangente\s+a\s+{_CURVE}", _tangent),
    (rf"{_HEAD}{_CURVE}\s+(?:es|sea)\s+tangente\s+a\s+{_LINE}", _tangent),
    (r"(?:(?:halla|calcula|encuentra|determina)\s+)?(?:el valor de )?(?P<k>[a-z])\s*,?\s+(?:si|sabiendo que|tal que|para que|en)\s+(?P<e>[^=]+=[^=]+)", _equation),
)

__all__ = ["RULES"]
