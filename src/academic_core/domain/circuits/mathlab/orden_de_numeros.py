# SPDX-License-Identifier: MIT
"""Poner números en orden: fracciones, raíces, potencias, π… Con fracciones se compara en exacto; con lo demás, midiendo, y si dos salen tan
juntos que la medida no los separa solo se dan por iguales cuando su resta es cero en exacto."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk, valores_exactos
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab.mvexpr_parser import parse
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

MAX = 20


def _compara(a: A.Expr, b: A.Expr) -> int:
    x, y = mvexpr_valor_exacto.exact_value(a), mvexpr_valor_exacto.exact_value(b)
    if isinstance(x, Fraction) and isinstance(y, Fraction):
        return (x > y) - (x < y)
    u, v = (mvexpr_evaluacion_especiales.valor_real(e, {}) for e in (a, b))
    if u is None or v is None:
        raise UnsupportedError("alguno no es un número real")
    if abs(u - v) > 1e-9 * max(1.0, abs(u), abs(v)):
        return 1 if u > v else -1
    resta = valores_exactos.en_corto(A.Sub(a, b))
    if isinstance(resta, A.Num) and resta.value == 0:
        return 0
    raise UnsupportedError(f"{mvexpr_presentacion.pretty(a)} y {mvexpr_presentacion.pretty(b)} están demasiado juntos para decir cuál es mayor")


def ordena(numeros: object, al_reves: bool, trace: Trace) -> dict[str, str]:
    from functools import cmp_to_key

    if not isinstance(numeros, (list, tuple)) or not 2 <= len(numeros) <= MAX:
        raise C.error("BAD_INPUT", f"se esperan entre 2 y {MAX} números")
    todos = [parse(str(n)) for n in numeros]
    if any(mvexpr_walk.variables(e) for e in todos):
        raise C.error("BAD_INPUT", "solo números: con letras depende de lo que valgan")
    en_orden = sorted(todos, key=cmp_to_key(_compara), reverse=al_reves)
    exactos = [mvexpr_valor_exacto.exact_value(e) for e in en_orden]
    if all(isinstance(x, Fraction) for x in exactos) and any(x.denominator > 1 for x in exactos):      # type: ignore[union-attr]
        import math

        comun = math.lcm(*(x.denominator for x in exactos))                                            # type: ignore[union-attr]
        if comun < 10**6:
            trace.regla("orden.denominador", f"Con el mismo denominador, {comun}: " + ", ".join(f"{x.numerator * comun // x.denominator}/{comun}" for x in exactos), why="con el mismo denominador, es mayor la de mayor numerador")      # type: ignore[union-attr]
    signo = " > " if al_reves else " < "

    def junta(textos: list[str]) -> str:
        return textos[0] + "".join((" = " if _compara(a, b) == 0 else signo) + t for a, b, t in zip(en_orden, en_orden[1:], textos[1:], strict=False))

    valores = [f"{mvexpr_evaluacion_especiales.valor_real(e, {}):.6g}".replace(".", ",") for e in en_orden]
    trace.regla("orden.decimales", "En decimales: " + "; ".join(valores))
    return {"De mayor a menor" if al_reves else "De menor a mayor": junta([mvexpr_presentacion.pretty(e) for e in en_orden]), "En decimales": "; ".join(valores)}


__all__ = ["ordena"]
