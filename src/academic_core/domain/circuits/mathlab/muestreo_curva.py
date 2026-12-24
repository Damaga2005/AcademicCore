# SPDX-License-Identifier: MIT
"""La curva de una expresión en un intervalo, como datos: puntos repartidos por igual y partida donde salta.

Sustituye, para dibujar, a ``verify.sampled_points``: aquellos puntos son para comprobar identidades, están
repartidos al azar en (−4, 4) y no cubren un intervalo (la gráfica de ∫₀¹ x² tenía 4 puntos).

Un salto se decide por bisección: si al acercar los dos puntos la diferencia no baja, la curva no es continua ahí.
Es una comprobación numérica en doble precisión, no una prueba.

Incluye: Definiciones públicas: serie, ALCANCE, PUNTOS.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx

#: puntos por curva
PUNTOS = 241
#: el tramo que se dibuja cuando la operación no da uno
ALCANCE = (-4.0, 4.0)


def _valor(expr: mx.Expr, var: str, x: float) -> float:
    try:
        v = mx.evaluate(expr, {var: x})
    except (ArithmeticError, ValueError):
        return math.nan
    if v is None or v != v or abs(v.imag) > 1e-9 * max(1.0, abs(v.real)) or not math.isfinite(v.real):
        return math.nan
    return v.real


def _salta(expr: mx.Expr, var: str, a: float, b: float, ya: float, yb: float) -> bool:
    primero = abs(yb - ya)
    for _ in range(40):
        m = (a + b) / 2
        if not a < m < b:
            break
        ym = _valor(expr, var, m)
        if ym != ym:
            return True
        if abs(ym - ya) >= abs(yb - ym):
            b, yb = m, ym
        else:
            a, ya = m, ym
        if abs(yb - ya) < 0.05 * primero:
            return False
    return True


def _se_dispara(expr: mx.Expr, var: str, a: float, b: float, y: float) -> bool:
    """Un polo que no cambia de signo (1/cos²): entre dos puntos hay un valor mil veces mayor."""
    for _ in range(60):
        p, q = a + (b - a) / 3, b - (b - a) / 3
        yp, yq = abs(_valor(expr, var, p)), abs(_valor(expr, var, q))
        if yp != yp or yq != yq or max(yp, yq) > 1000 * abs(y):
            return True
        a, b = (a, q) if yp >= yq else (p, b)
    return False


def serie(nombre: str, expr: mx.Expr, var: str, desde: float, hasta: float, puntos: int = PUNTOS) -> C.Serie:
    """``expr`` entre ``desde`` y ``hasta``. Donde no es real queda NaN, y ``discontinuities`` da el primer índice de cada trozo nuevo."""
    xs = [desde + (hasta - desde) * k / (puntos - 1) for k in range(puntos)]
    ys = [_valor(expr, var, x) for x in xs]
    pasos = sorted(abs(b - a) for a, b in zip(ys, ys[1:]) if a == a and b == b)
    sospecha = 8 * pasos[len(pasos) // 2] if pasos else 0.0
    rotos = []
    for i in range(1, puntos):
        a, b = ys[i - 1], ys[i]
        if (a != a) != (b != b):
            rotos.append(i)
        elif a == a and abs(b - a) > sospecha and _salta(expr, var, xs[i - 1], xs[i], a, b):
            rotos.append(i)
    for i in range(1, puntos - 1):
        a, m, b = (abs(ys[j]) for j in (i - 1, i, i + 1))
        if m >= a and m >= b and sospecha and m > sospecha and m > 1.5 * min(a, b) and not {i, i + 1} & set(rotos) and _se_dispara(expr, var, xs[i - 1], xs[i + 1], m):
            rotos.append(i if _se_dispara(expr, var, xs[i - 1], xs[i], m) else i + 1)
    return C.Serie(nombre, tuple(xs), tuple(ys), tuple(sorted(rotos)))


__all__ = ["ALCANCE", "PUNTOS", "serie"]
