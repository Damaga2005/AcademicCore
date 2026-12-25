# SPDX-License-Identifier: MIT
"""Los sistemas de ecuaciones diferenciales lineales escritos con sus letras: «x' = x + y; y' = 4x + y, x(0) = 1, y(0) = 0» pasa a su matriz."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import Guess
from academic_core.domain.circuits.mathlab import mvexpr_parser, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.errors import AcademicCoreError

_EQUATION = re.compile(r"([a-z])\s*(?:'|′)\s*(?:\(\s*t\s*\)\s*)?=\s*(.+)")
_START = re.compile(r"([a-z])\s*\(\s*0\s*\)\s*=\s*([-+]?[\d./]+)")


def ode_system(text: str) -> list[Guess]:
    """Nada si alguna parte no se entiende, si no es lineal, si lleva un término sin incógnita o si faltan datos iniciales."""
    text = re.sub(r"^\s*(?:(?:resuelve|resolver|solucion\w* de|solución de)\s+)?(?:(?:el )?sistema\s*(?:de (?:ecuaciones diferenciales|edos?))?\s*:?\s*)?", "", text, flags=re.IGNORECASE)
    parts = [p.strip() for p in re.split(r"[;\n]|,(?![^()]*\))|\s(?:con|y)\s+(?=[a-z]\s*(?:'|′|\(\s*0))", text) if p.strip()]
    rows, start = {}, {}
    for part in parts:
        if m := _START.fullmatch(part):
            start[m[1]] = m[2]
        elif (m := _EQUATION.fullmatch(part)) and m[1] not in rows:
            rows[m[1]] = re.sub(r"\(\s*t\s*\)", "", m[2])
        else:
            return []
    names = list(rows)
    if len(names) < 2 or start and set(start) != set(names):
        return []
    matrix = []
    for body in rows.values():
        try:
            e = mvexpr_parser.parse(body, nombres=set(names))
            if not mvexpr_walk.variables(e) <= set(names):
                return []
            poly = P.as_poly(e)
        except (AcademicCoreError, ValueError, TypeError):
            return []
        if any(len(mono) != 1 or mono[0][1] != 1 for mono, c in poly.items() if c):
            return []
        matrix.append([str(poly.get(((v, 1),), 0)) for v in names])
    entry = {"calculo": "sistema", "A": matrix, "letras": names} | ({"x0": [start[v] for v in names]} if start else {})
    return [Guess("edo", entry, f"Un sistema lineal de ecuaciones diferenciales, con las incógnitas en el orden {', '.join(names)}")]


__all__ = ["ode_system"]
