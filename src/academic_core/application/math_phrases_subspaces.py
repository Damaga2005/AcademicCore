# SPDX-License-Identifier: MIT
"""Álgebra lineal con palabras: «resuelve por Cramer 2x + y = 5, x − 3y = −1», «dimensión del subespacio generado por…», «núcleo de f(x, y) = (x + y, 2x + 2y)», «matriz de cambio de base»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import VEC, Guess, body, vector
from academic_core.errors import AcademicCoreError

_ASK = r"(?:¿\s*)?(?:(?:cual es|calcula|halla|di|dame|determina|encuentra|obten|estudia)\s+)?(?:si\s+)?"
_WAY = r"(?:por|con|usando|mediante|aplicando)\s+(?:el\s+)?(?:la\s+)?(?:metodo\s+(?:de\s+)?)?(?:regla\s+de\s+)?(?P<w>cramer|gauss(?:-jordan)?|(?:la )?matriz inversa)"
_BASIS = rf"[{{(⟨]?\s*(?:{VEC}\s*(?:,|;|\by\b)?\s*)+[}})⟩]?"
_USUAL = r"(?:la )?(?:base )?(?:canonica|usual|estandar)"
_WHAT = r"(?:(?:nucleo|imagen|dimension(?: del nucleo| de la imagen)?|matriz(?: asociada)?|rango|es (?:inyectiva|suprayectiva|sobreyectiva|biyectiva)|(?:inyectiva|suprayectiva|sobreyectiva|biyectiva))\s*(?:,|\by\b|\be\b|\bo\b|\bdel?\b|\bla\b|\bel\b)*\s*)+"


def _system(raw: str, clean) -> list[Guess]:
    from academic_core.application.math_phrases import system

    t = plain(raw)
    if len(t) != len(raw):
        raw = t
    if not (m := re.search(rf",?\s*\b{_WAY}\b\s*:?\s*,?", t)):
        return []
    rest = raw[:m.start()] + " " + raw[m.end():]
    rest = re.sub(r"^\s*(?i:resuelve|resolver|soluciona|discute y resuelve)?\s*(?i:el\s+)?(?i:siguiente\s+)?(?i:sistema)?\s*(?i:de ecuaciones)?\s*:?\s*", "", rest).strip(" .:")
    by_matrix = next((g for g in system(clean(rest)) if g.op == "lineal"), None)
    if by_matrix is None:
        return []
    entry = {k: v for k, v in by_matrix.entry.items() if k in ("matriz", "b")}
    way = "cramer" if m["w"] == "cramer" else "sistema"
    if way == "cramer" and len(entry["matriz"]) != len(entry["matriz"][0]):
        return []
    names = re.search(r"orden: (.+)$", by_matrix.why)
    if way == "cramer" and names:
        return [Guess("lineal", {"calculo": way, **entry, "incognitas": names[1].split(", ")}, "El sistema, por la regla de Cramer")]
    return [Guess("lineal", {"calculo": way, **entry}, by_matrix.why if "incógnitas" in by_matrix.why else "El sistema, con su matriz")]


def _is_linear(parts: list[str], names: str) -> bool:
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        return all(len(mono) == 1 and mono[0][1] == 1 and mono[0][0] in names for p in parts for mono in P.as_poly(mvexpr_parser.parse(p)))
    except AcademicCoreError:
        return False


def _basis(text: str, n: int = 0) -> list[list[object]]:
    vs = [vector(v) for v in re.findall(VEC, text)]
    return vs or [[int(i == j) for j in range(n)] for i in range(n)]


def subspaces(raw: str, clean) -> list[Guess]:
    if out := _system(raw, clean):
        return out
    t = re.sub(r"\s+", " ", plain(raw)).strip(" .?¿")
    if m := re.fullmatch(rf"{_ASK}(?:(?:la |una )?(?:dimension|base|ecuaciones(?: implicitas| cartesianas)?)\s*(?:y |e |, )*(?:(?:de|del) (?=\w+ y ))?)+\s*(?:del?|para el)\s*(?:subespacio|espacio)?\s*(?:vectorial )?(?:generado|engendrado) por (?:los vectores )?(?P<vs>{_BASIS})", t):
        vs = _basis(m["vs"])
        return [Guess("espacios", {"calculo": "subespacio", "generadores": vs}, "El subespacio que generan unos vectores: dimensión, base y ecuaciones")] if len({len(v) for v in vs}) == 1 else []
    if m := re.fullmatch(rf"{_ASK}(?:la )?matriz (?:de|del) (?:cambio|paso) (?:de base )?(?:de |desde )?(?:la base )?(?P<a>{_USUAL}|(?:b ?= ?)?{_BASIS})\s*(?:a|hasta|en) (?:la base )?(?P<b>{_USUAL}|(?:b'? ?= ?)?{_BASIS})", t):
        a, b = _basis(m["a"]), _basis(m["b"])
        n = len((a or b or [[]])[0])
        a, b = a or _basis("", n), b or _basis("", n)
        good = n and a != b and len(a) == len(b) == n and all(len(v) == n for v in a + b)
        return [Guess("espacios", {"calculo": "matriz_de_paso", "B1": a, "B2": b}, "La matriz que pasa las coordenadas de la primera base a la segunda")] if good else []
    if m := re.fullmatch(rf"{_ASK}(?:el |la )?(?:(?P<w>{_WHAT})\s*(?:de |del )?)?(?:la )?(?:aplicacion lineal |aplicacion |endomorfismo )?(?:[a-z] ?: ?r\^?\d ?(?:→|->) ?r\^?\d,? ?)?[a-z] ?\((?P<v>[a-z](?: ?, ?[a-z])*)\) ?= ?\((?P<f>.+)\)", t):
        parts = [body(clean(p)) for p in re.split(";" if ";" in m["f"] else ",", m["f"])]
        if not m["w"] and not (len(parts) > 1 and _is_linear(parts, m["v"])):      # sin decir qué se pide, solo si es lineal: si no, puede ser un campo
            return []
        asked = [row for w, row in (("nucleo", "Núcleo"), ("imagen", "Imagen"), ("matriz", "Matriz"), ("inyectiva", "Inyectiva"), ("suprayectiva", "Suprayectiva"), ("sobreyectiva", "Suprayectiva")) if w in (m["w"] or "")]
        return [Guess("espacios", {"calculo": "aplicacion_formula", "formula": parts, "vars": [v.strip() for v in m["v"].split(",")], **({"pide": asked} if asked else {})}, "Una aplicación lineal por su fórmula: matriz, núcleo e imagen")]
    return []


__all__ = ["subspaces"]
