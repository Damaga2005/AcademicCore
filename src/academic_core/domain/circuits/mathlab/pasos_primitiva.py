# SPDX-License-Identifier: MIT
"""Cómo se llega a una primitiva que ya se ha hallado: término a término, cambio de variable o partes, con sus cuentas.

No decide el resultado: si ninguno de estos caminos sale pronto, no añade nada.
"""

from __future__ import annotations

import time

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace

SEGUNDOS = 2.0
_MAX_TERMINOS = 6


def _terminos(e: mx.Expr) -> list[mx.Expr]:
    if isinstance(e, mx.Add):
        return _terminos(e.left) + _terminos(e.right)
    if isinstance(e, mx.Sub):
        return _terminos(e.left) + [mx.Neg(t) for t in _terminos(e.right)]
    return [e]


def _de_partes(f: mx.Expr, var: str, llamadas: list) -> bool:
    """Un polinomio por una función de argumento lineal, o un logaritmo o arco sin dividir: lo que en clase se hace por partes."""
    from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto as VE

    lineales = all((c := VE._coeficientes(a, var)) is not None and len(c) == 2 for n in llamadas for a in n.args)
    if any(n.name in ("ln", "log", "atan", "asin", "acos") for n in llamadas):
        return lineales and not isinstance(f, mx.Div) and len(llamadas) == 1
    fuera = isinstance(f, mx.Mul) and any(var in mx.variables(g) and not any(isinstance(n, mx.Call) for n in mvexpr_walk._walk(g)) for g in _factores(f))
    return lineales and (fuera or (len(llamadas) == 2 and any(n.name == "exp" for n in llamadas)))


def _factores(e: mx.Expr) -> list[mx.Expr]:
    return _factores(e.left) + _factores(e.right) if isinstance(e, mx.Mul) else [e]


def _un_metodo(f: mx.Expr, var: str) -> Trace | None:
    """Los pasos del cambio de variable o de partes, si alguno sirve y su resultado deriva en ``f``."""
    from academic_core.domain.circuits.mathlab import integracion_base, integracion_metodos, primitivas_sustitucion

    metodos = (
            ("primitiva.cambio", "cambio de variable u = g(x)", "si f = H(g(x))·g′(x), en u queda ∫H(u) du, de tabla", integracion_metodos._cambio),
            ("primitiva.partes", "integración por partes ∫u dv = uv − ∫v du", "producto de un factor que se simplifica al derivar por otro con primitiva de tabla", integracion_metodos._partes))
    llamadas = [n for n in mvexpr_walk._walk(f) if isinstance(n, mx.Call)]
    raiz = any(hasattr(n, "radicand") for n in mvexpr_walk._walk(f)) and isinstance(f, (mx.Mul, mx.Div))
    if not llamadas and not raiz:
        return None
    if llamadas and _de_partes(f, var, llamadas):
        metodos = metodos[1:]
    elif not raiz and not any(var in mx.variables(a) and mx.text(a) != var for n in llamadas for a in n.args) and not isinstance(f, (mx.Mul, mx.Div)):
        return None                                         # una función de tabla: no hay nada que contar
    else:
        metodos = metodos[:1]
    for regla, titulo, porque, halla in metodos:
        t = Trace()
        t.metodo(regla, titulo, why=porque)
        integracion_base._fijar_plazo(time.monotonic() + SEGUNDOS)
        try:
            F = halla(f, var, t, 0)
            if F is not None and primitivas_sustitucion.comprueba(F, f, var)[0]:
                return t
        except Exception:  # noqa: BLE001 - es solo la explicación: el resultado ya está
            continue
    return None


def pasos(f: mx.Expr, var: str, trace: Trace) -> bool:
    """Añade el camino a ``trace``. False si no se ha encontrado uno que contar."""
    from academic_core.domain.circuits.mathlab import integracion_metodos

    partes = _terminos(f)
    if 1 < len(partes) <= _MAX_TERMINOS:
        t = Trace()
        t.metodo("primitiva.terminos", "la integral de una suma se hace término a término", why="la integral es lineal: las constantes salen fuera y cada sumando va por separado")
        try:
            for p in partes:
                F = integracion_metodos.primitiva(p, var, Trace())
                t.regla("primitiva.termino", f"∫ {mx.text(p)} d{var} = {mx.text(F)}", latex=LX.integral_igual(p, var, F))
        except Exception:  # noqa: BLE001 - algún término no sale solo
            t = _un_metodo(f, var)
    else:
        t = _un_metodo(f, var)
    if t is None:
        return False
    trace.extend(t)
    return True


__all__ = ["pasos"]
