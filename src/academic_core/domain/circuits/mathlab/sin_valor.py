# SPDX-License-Identifier: MIT
"""Las cuentas que no existen: tan(π/2), ln(0), 1/sen(π). Con decimales no se ven, porque π/2 redondeado no es π/2: tan(π/2) daba 1,6·10¹⁶."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk, trig_base, valores_exactos
from academic_core.errors import ValidationError


def _es_cero(e: A.Expr) -> bool:
    if isinstance(e, A.Num) or mvexpr_walk.variables(e):
        return isinstance(e, A.Num) and e.value == 0
    v = mvexpr_evaluacion_especiales.valor_real(e, {})
    if v is not None and abs(v) > 1e-9:
        return False
    return mvexpr_valor_exacto.exact_value(valores_exactos.en_corto(e)) == 0


def comprueba(e: A.Expr) -> A.Expr:
    """``e`` tal cual, o el error que dice qué parte no existe."""
    for n in mvexpr_walk._walk(e):
        por_que = ""
        if isinstance(n, A.Div) and _es_cero(n.right):
            por_que = f"{mvexpr_presentacion.pretty(n.right)} vale 0, y no se puede dividir por 0"
        elif isinstance(n, A.Call) and len(n.args) == 1 and not mvexpr_walk.variables(n.args[0]):
            u = n.args[0]
            if n.name in ("ln", "log10", "log") and _es_cero(u):
                por_que = "no hay ningún exponente que dé 0"
            elif n.name == "tan" and (k := trig_base._coef_de_pi(u)) is not None and Fraction(k).denominator == 2:
                por_que = "ahí el coseno vale 0"
        if por_que:
            raise ValidationError(f"BAD_INPUT: {mvexpr_presentacion.pretty(n)} no existe: {por_que}")
    return e


__all__ = ["comprueba"]
