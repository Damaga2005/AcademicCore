# SPDX-License-Identifier: MIT
"""Las probabilidades de dos sucesos A y B a partir de las que se den: P(A∩B), P(A∪B), P(A|B), P(B|A) y si son independientes."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

_NOMBRES = {"A": "A", "B": "B", "A∩B": "AB", "B∩A": "AB", "A∪B": "U", "B∪A": "U", "AUB": "U", "BUA": "U", "A|B": "A|B", "B|A": "B|A"}
_TEXTO = {"A": "P(A)", "B": "P(B)", "AB": "P(A∩B)", "U": "P(A∪B)", "A|B": "P(A|B)", "B|A": "P(B|A)"}


def calcula(datos: dict[str, object], trace: Trace) -> dict[str, str]:
    p: dict[str, Fraction] = {}
    for nombre, v in datos.items():
        clave = _NOMBRES.get(str(nombre).replace(" ", ""))
        if clave is None:
            raise ValidationError(f"BAD_INPUT: no se entiende P({nombre}): se admite A, B, A∩B, A∪B, A|B y B|A")
        try:
            p[clave] = Fraction(str(v).replace(",", "."))
        except (ValueError, ZeroDivisionError):
            raise ValidationError(f"BAD_INPUT: P({nombre}) tiene que ser un número") from None
        if not 0 <= p[clave] <= 1:
            raise ValidationError(f"BAD_INPUT: P({nombre}) = {v} no está entre 0 y 1")
    trace.metodo("prob.dos_sucesos", "Se parte de lo dado y se usa una fórmula cada vez", why="con P(A), P(B) y la de que pasen los dos a la vez salen todas las demás")

    def pon(clave: str, valor: Fraction, formula: str) -> None:
        if clave in p:
            if p[clave] != valor:
                raise ValidationError(f"BAD_INPUT: los datos no cuadran: {_TEXTO[clave]} es {p[clave]} y con los otros sale {valor}")
            return
        if not 0 <= valor <= 1:
            raise ValidationError(f"BAD_INPUT: los datos no cuadran: {_TEXTO[clave]} saldría {valor}")
        p[clave] = valor
        trace.regla("prob.formula", f"{_TEXTO[clave]} = {formula} = {valor}")
    for _ in range(6):
        for x, y in (("A", "B"), ("B", "A")):
            c = f"{x}|{y}"
            if c in p and y in p:
                pon("AB", p[c] * p[y], f"P({c})·P({y})")
            if "AB" in p and p.get(y):
                pon(c, p["AB"] / p[y], f"P(A∩B)/P({y})")
            if "AB" in p and p.get(c):
                pon(y, p["AB"] / p[c], f"P(A∩B)/P({c})")
            if {"U", y, "AB"} <= set(p):
                pon(x, p["U"] - p[y] + p["AB"], f"P(A∪B) − P({y}) + P(A∩B)")
        if {"A", "B", "AB"} <= set(p):
            pon("U", p["A"] + p["B"] - p["AB"], "P(A) + P(B) − P(A∩B)")
        if {"A", "B", "U"} <= set(p):
            pon("AB", p["A"] + p["B"] - p["U"], "P(A) + P(B) − P(A∪B)")
    if not {"A", "B", "AB"} <= set(p):
        raise ValidationError("BAD_INPUT: con esos datos no basta: hacen falta tres, como P(A), P(B) y P(A∩B)")
    if p["AB"] > min(p["A"], p["B"]) or p["U"] > 1:
        raise ValidationError("BAD_INPUT: los datos no cuadran: que pasen los dos no puede ser más probable que uno solo")
    out = {_TEXTO[k]: str(p[k]) for k in ("A|B", "B|A", "AB", "U", "A", "B") if k in p}
    igual = p["AB"] == p["A"] * p["B"]
    return out | {"¿Independientes?": f"{'sí' if igual else 'no'}: P(A)·P(B) = {p['A'] * p['B']}" + ("" if igual else f", y P(A∩B) = {p['AB']}")}


__all__ = ["calcula"]
