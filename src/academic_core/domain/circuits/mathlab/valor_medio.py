# SPDX-License-Identifier: MIT
"""Valor medio y valor eficaz de una función en un intervalo, también con letras: A·sen(ωt) en un periodo → A/√2."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import impropia_con_letras, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import limite_con_letras as L
from academic_core.domain.circuits.mathlab.fracciones_con_letras import reducida
from academic_core.domain.circuits.mathlab.laplace_inversa_con_letras import _raiz
from academic_core.domain.circuits.mathlab.trace import Trace

_CERO = A.Num(Fraction(0))


def calcula(f: A.Expr, var: str, a: A.Expr, b: A.Expr, eficaz: bool, trace: Trace, peticion: C.Peticion) -> tuple[A.Expr, tuple[str, ...]] | None:
    """(valor, avisos); None si la integral no sale exacta."""
    dentro = A.Pow(f, A.Num(Fraction(2))) if eficaz else f
    a, b = (x if x == _CERO else reducida(x) for x in (a, b))
    texto, bonito = mvexpr_presentacion.text, mvexpr_presentacion.pretty
    r = C.calcular(C.Peticion("integrar", {"expr": texto(dentro), "var": var, "a": texto(a), "b": texto(b)}, peticion.convenciones))
    if r.exacto_expr is None or r.sello.verdict != "verificado":
        return None
    largo = reducida(b if a == _CERO else A.Sub(b, a))
    trace.regla("valor_medio.integral", f"∫ de {bonito(a)} a {bonito(b)} de {bonito(dentro)} d{var} = {bonito(r.exacto_expr)}")
    trace.regla("valor_medio.division", f"se divide por lo que mide el intervalo, {bonito(largo)}")
    medio = _CERO if r.exacto_expr == _CERO else reducida(A.Div(r.exacto_expr, largo))
    if not eficaz:
        return medio, tuple(r.avisos)
    trace.regla("valor_medio.raiz", f"valor eficaz = √({bonito(medio)})")
    letras = mvexpr_walk.variables(medio)
    raiz = _CERO if medio == _CERO else _raiz(medio)[0]
    return raiz, tuple(r.avisos) + ((f"Se toman positivas {', '.join(sorted(letras))}" if len(letras) > 1 else f"Si {next(iter(letras))} > 0",) if letras else ())


def comprueba(f: A.Expr, var: str, a: A.Expr, b: A.Expr, eficaz: bool, sale: A.Expr) -> bool:
    """Midiendo el área con otra cuadratura, con números en las letras."""
    letras = sorted((mvexpr_walk.variables(f) | mvexpr_walk.variables(a) | mvexpr_walk.variables(b)) - {var})
    dentro = A.Pow(f, A.Num(Fraction(2))) if eficaz else f
    vistos = 0
    for env in L._entornos(letras) if letras else [{}]:
        lo, hi, v = (L._valor(x, env) for x in (a, b, sale))
        if None in (lo, hi, v) or hi <= lo:
            continue
        area = impropia_con_letras.area_entre(dentro, var, lo, hi, env)
        if area is None:
            continue
        debe = area / (hi - lo)
        if abs((v * v if eficaz else v) - debe) > 1e-6 * (1 + abs(debe)) or eficaz and v < 0:
            return False
        vistos += 1
    return vistos >= (3 if letras else 1)


__all__ = ["calcula", "comprueba"]
