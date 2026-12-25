# SPDX-License-Identifier: MIT
"""Las probabilidades de dos sucesos A y B a partir de las que se den: P(A∩B), P(A∪B), P(A|B), P(B|A) y si son independientes."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

_NOMBRES = {"A": "A", "B": "B", "A∩B": "AB", "B∩A": "AB", "A∪B": "U", "B∪A": "U", "AUB": "U", "BUA": "U", "A|B": "A|B", "B|A": "B|A",
            **{x + n: "n" + x for x in "AB" for n in ("'", "ᶜ", "̄")}, **{"NO" + x: "n" + x for x in "AB"}, **{f"{y}|{c}": f"{y}|n{x}" for x, y in ("AB", "BA") for c in ("NO" + x, x + "'", x + "ᶜ", x + "̄")}}
_TEXTO = {"A": "P(A)", "B": "P(B)", "AB": "P(A∩B)", "U": "P(A∪B)", "A|B": "P(A|B)", "B|A": "P(B|A)", "nA": "P(no A)", "nB": "P(no B)", "B|nA": "P(B|no A)", "A|nB": "P(A|no B)"}


def calcula(datos: dict[str, object], trace: Trace, pide: str = "", independientes: bool = False) -> dict[str, str]:
    """Todas las que salen de los datos. Con dos datos no salen todas: entonces solo vale si lo que se ``pide`` está entre ellas."""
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
            c, otra, no = f"{x}|{y}", f"{x}|n{y}", f"n{y}"
            if no in p:
                pon(y, 1 - p[no], f"1 − P(no {y})")
            if {c, otra, y} <= set(p):                      # probabilidad total
                pon(x, p[c] * p[y] + p[otra] * (1 - p[y]), f"P({x}|{y})·P({y}) + P({x}|no {y})·P(no {y})")
            if {otra, x, y} <= set(p) and c not in p and p[y]:
                pon("AB", p[x] - p[otra] * (1 - p[y]), f"P({x}) − P({x}|no {y})·P(no {y})")
            if independientes and y in p:
                pon(c, p[x], f"P({x}), porque son independientes") if x in p else None
            if independientes and x in p and p[x] and "AB" in p:
                pon(y, p["AB"] / p[x], f"P(A∩B)/P({x}), porque son independientes")
            if independientes and {"U", x} <= set(p) and p[x] < 1:
                pon(y, (p["U"] - p[x]) / (1 - p[x]), f"(P(A∪B) − P({x}))/(1 − P({x})), porque son independientes")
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
        falta = [x for x in pide.replace(" ", "").upper().replace("^", "∩").split(",") if x]
        if falta and all(_NOMBRES.get(x) in p for x in falta):
            return {_TEXTO[k]: str(p[k]) for k in dict.fromkeys([*(_NOMBRES[x] for x in falta), *p])}
        raise ValidationError("BAD_INPUT: con esos datos no basta: hacen falta tres, como P(A), P(B) y P(A∩B)")
    if p["AB"] > min(p["A"], p["B"]) or p["U"] > 1:
        raise ValidationError("BAD_INPUT: los datos no cuadran: que pasen los dos no puede ser más probable que uno solo")
    out = {_TEXTO[k]: str(p[k]) for k in ("A|B", "B|A", "AB", "U", "A", "B") if k in p}
    for x, y in (("A", "B"), ("B", "A")):                    # las del suceso contrario, que también se preguntan
        if p[y]:
            out[f"P(no {x}|{y})"] = str(1 - p["AB"] / p[y])
        if p[y] < 1:
            out[f"P({x}|no {y})"] = str((p[x] - p["AB"]) / (1 - p[y]))
    out["P(no A∩no B)"] = str(1 - p["U"])
    igual = p["AB"] == p["A"] * p["B"]
    return out | {"¿Independientes?": f"{'sí' if igual else 'no'}: P(A)·P(B) = {p['A'] * p['B']}" + ("" if igual else f", y P(A∩B) = {p['AB']}")}


def delante(filas: dict[str, str], pide: str) -> dict[str, str]:
    """Las mismas filas, con lo que se pregunta delante: «no A|B, B»."""
    def sin(t: str) -> str:
        return t.replace(" ", "").replace("^", "∩").lower()

    quiere = [sin(p) for p in pide.split(",") if p.strip()]
    claves = [k for q in quiere for k in filas if sin(k) in (f"p({q})", f"¿{q}?")]
    return {k: filas[k] for k in dict.fromkeys([*claves, *filas])}


__all__ = ["calcula", "delante"]
