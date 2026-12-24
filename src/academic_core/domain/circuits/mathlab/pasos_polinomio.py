# SPDX-License-Identifier: MIT
"""Los pasos de una ecuación de primer o segundo grado, como se escriben en clase: orden, fórmula, discriminante y soluciones.

Solo cuenta el camino: las soluciones las halla y las comprueba ``ecuacion_general``.
"""

from __future__ import annotations

from fractions import Fraction
from math import isqrt

from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab.trace import Trace


def _q(v: Fraction) -> str:
    if v.denominator == 1:
        return str(v.numerator)
    return f"{'-' if v < 0 else ''}\\frac{{{abs(v.numerator)}}}{{{v.denominator}}}"


def _par(v: Fraction) -> str:
    return rf"\left({_q(v)}\right)" if v < 0 or v.denominator != 1 else _q(v)


def _poli(c: list[Fraction], x: str) -> str:
    out = ""
    for k in range(len(c) - 1, -1, -1):
        v = c[k]
        if not v:
            continue
        letra = "" if k == 0 else x if k == 1 else f"{x}^{{{k}}}"
        cifra = "" if abs(v) == 1 and k else _q(abs(v))
        out += (" - " if v < 0 else " + ") if out else ("-" if v < 0 else "")
        out += f"{cifra} {letra}".strip()
    return out or "0"


def _raiz(d: Fraction) -> tuple[Fraction, int]:
    """√d = f·√r con r entero sin cuadrados."""
    n = d.numerator * d.denominator
    f, k = 1, 2
    while k * k <= n and k < 10_000:
        while n % (k * k) == 0:
            n //= k * k
            f *= k
        k += 1
    if isqrt(n) ** 2 == n:
        f, n = f * isqrt(n), 1
    return Fraction(f, d.denominator), n


def pasos(expresion, var: str, trace: Trace) -> bool:
    """Añade los pasos a ``trace``. False si no es un polinomio de grado 1 o 2 con coeficientes racionales."""
    c = mvexpr_valor_exacto._coeficientes(expresion, var)
    while c and not c[-1]:
        c = c[:-1]
    if c is None or len(c) not in (2, 3):
        return False
    x = var if len(var) == 1 else rf"\mathrm{{{var}}}"
    if len(c) == 2:
        b, a = c
        trace.metodo("ecuacion.lineal", "Ecuación de primer grado: se despeja la incógnita", latex=f"{_poli(c, x)} = 0",
                     why="lo que suma pasa restando y lo que multiplica pasa dividiendo")
        if b:
            trace.regla("ecuacion.lineal.termino", "El término independiente pasa al otro lado", latex=f"{_poli([Fraction(0), a], x)} = {_q(-b)}")
        trace.regla("ecuacion.lineal.despeja", f"Se divide entre el coeficiente de {var}", latex=rf"{x} = \frac{{{_q(-b)}}}{{{_q(a)}}} = {_q(-b / a)}")
        return True
    c0, b, a = c
    trace.metodo("ecuacion.cuadratica", "Ecuación de segundo grado, igualada a cero", latex=f"{_poli(c, x)} = 0",
                 why="con todo a un lado se leen los coeficientes y vale la fórmula general")
    trace.regla("ecuacion.cuadratica.coeficientes", "Los coeficientes", latex=rf"a = {_q(a)},\quad b = {_q(b)},\quad c = {_q(c0)}")
    d = b * b - 4 * a * c0
    trace.regla("ecuacion.cuadratica.discriminante", "El discriminante", latex=rf"\Delta = b^{{2}} - 4 a c = {_par(b)}^{{2}} - 4 \cdot {_par(a)} \cdot {_par(c0)} = {_q(d)}",
                why="es positivo: hay dos soluciones reales" if d > 0 else "es cero: hay una solución doble" if d == 0 else "es negativo: ningún número real tiene ese cuadrado, así que no hay soluciones reales")
    if d < 0:
        return True
    trace.regla("ecuacion.cuadratica.formula", "La fórmula general", latex=rf"{x} = \frac{{-b \pm \sqrt{{\Delta}}}}{{2 a}} = \frac{{{_q(-b)} \pm \sqrt{{{_q(d)}}}}}{{{_q(2 * a)}}}")
    f, r = _raiz(d)
    centro, lado = -b / (2 * a), abs(f / (2 * a))
    if d == 0:
        trace.regla("ecuacion.cuadratica.soluciones", "La solución", latex=f"{x} = {_q(centro)}")
    elif r == 1:
        trace.regla("ecuacion.cuadratica.soluciones", "Las dos soluciones", latex=rf"{x}_{{1}} = {_q(centro - lado)},\quad {x}_{{2}} = {_q(centro + lado)}")
    else:
        trace.regla("ecuacion.cuadratica.soluciones", "Las dos soluciones", latex=rf"{x} = {_q(centro) if centro else ''} \pm {'' if lado == 1 else _q(lado)} \sqrt{{{r}}}")
    return True


__all__ = ["pasos"]
