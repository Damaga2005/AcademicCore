# SPDX-License-Identifier: MIT
"""Caso de fase y raices cuadraticas, en el bloque escindido de ``ecuaciones.py``.

Spec: MATH_LAB T-12, ecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``ecuaciones.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _caso_fase, _resolver_por_fase.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import trig
from academic_core.domain.circuits.mathlab.ecuaciones_base import (
    Familia,
    _dos_pi,
    _inversa,
    _pi,
    _raiz_exacta,
    _trasladar,
)
from academic_core.domain.circuits.mathlab.ecuaciones_verificacion import _comprobar

# --- case 2: a·sin(u) + b·cos(u) = c ---------------------------------------


def _caso_fase(f: mx.Expr, var: str):
    """``a·sin(u) + b·cos(u) = c``, brought to one sine with a phase shift."""
    from academic_core.domain.circuits.mathlab.trig import _factores

    if not isinstance(f, (mx.Add, mx.Sub)):
        return None
    terminos = trig._terminos(f)
    # At least two terms, not exactly three: the equation arrives as «f - c», so
    # the constant is usually a term of its own — but the rational case hands over
    # a bare numerator with no constant in it, and «a·sin + b·cos = 0» is the same
    # family with c = 0, not a different one.
    if len(terminos) < 2:
        return None
    a = b = None
    cte = Fraction(0)
    u = None
    for signo, termino in terminos:
        coeficiente, factores = _factores(termino)
        if not factores:
            cte = cte + signo * coeficiente
            continue
        if len(factores) != 1 or isinstance(factores[0], mx.Pow):
            return None
        funcion = factores[0]
        if not (isinstance(funcion, mx.Call) and len(funcion.args) == 1):
            return None
        # The argument is checked ONCE, for both functions and before either is
        # taken. It used to be checked in the cosine branch only, and the sine
        # branch assigned `u` outright — so `cos(x) - sen(2x)` was read as one
        # function of one angle with two names on it, and answered as though both
        # were `u`. That published `{pi/8, 5pi/8, ...}`, the solutions of
        # `tg(2x) = 1`, for an equation none of whose solutions that is.
        if funcion.name in ("sin", "cos"):
            if u is None:
                u = funcion.args[0]
            elif u != funcion.args[0]:
                return None
        if funcion.name == "sin" and a is None:
            a = signo * coeficiente
        elif funcion.name == "cos" and b is None:
            b = signo * coeficiente
        else:
            return None
    if a is None or b is None or u is None or (a == 0 and b == 0):
        return None
    # f = a·sin + b·cos + cte = 0, so a·sin + b·cos = −cte. Reading cte as the
    # right-hand side is what produced arcsin(−1/√13) for 2·sin+3·cos = 1.
    familias, hipotesis = _resolver_por_fase(a, b, -cte, u, var)
    espurias = _comprobar(familias, f, var)
    return familias, hipotesis, espurias


def _resolver_por_fase(a: Fraction, b: Fraction, cte: Fraction, u: mx.Expr, var: str):
    """``a·sin+b·cos = R·sin(u+phi)``, then solve the sine.

    ``R = sqrt(a²+b²)`` and ``phi = atan2(b, a)``. §5.5b: the phase shift is the
    reason this family is solvable at all, and the reason it is *only* worth
    doing when ``a² + b²`` is a square.
    """
    R2 = a * a + b * b
    if cte * cte > R2:
        return [], [f"|{cte}| > {float(math.sqrt(float(R2))):.6g}: la amplitud de "
                    "a·sin+b·cos no llega, así que no hay solución"]
    norma = _raiz_exacta(R2)
    # 0/raiz is 0: leaving the quotient there made exact_value give up and the
    # solution came out as asin(0/sqrt(2)) instead of asin(0)
    c = mx.ZERO if cte == 0 else mx.Div(mx.Num(cte), norma)
    alfa, _ = _inversa("sin", c)[:2]
    beta = mx.Sub(_pi(), alfa)
    # the phase goes through _inversa so that atan(1) comes out as pi/4 instead of
    # an unevaluated atan, which is the difference between an exact critical
    # point and one this engine cannot place
    if a != 0:
        phi, _multiplo, _nota = _inversa("tan", Fraction(b, a))
    else:
        phi = mx.Mul(mx.Num(Fraction(1, 2)), mx.PI)
    familias = [
        Familia(mx.Sub(alfa, phi), _dos_pi(),
                "a·sin(u)+b·cos(u) = R·sin(u+phi), luego u = arcsin(c) − phi"),
    ]
    if cte * cte != R2:                     # con seno = ±1 las dos ramas son la misma: 3·sin+4·cos = 5 salía repetida
        familias.append(Familia(mx.Sub(beta, phi), _dos_pi(),
                                "la segunda rama del seno, u = pi − arcsin(c) − phi"))
    hipotesis = [
        f"R = {mx.pretty(norma)} y phi = atan2(b,a): el desplazamiento de fase es "
        "lo que convierte la suma en un solo seno (§5.5b)",
    ]
    return _trasladar(familias, u, var), hipotesis
