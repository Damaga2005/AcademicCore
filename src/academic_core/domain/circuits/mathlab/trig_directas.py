# SPDX-License-Identifier: MIT
"""Suma, diferencia y angulos multiples directos, en el bloque escindido de ``trig.py``.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``trig.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _r_suma_diferencia, _r_doble_directo, _r_triple_directo, _triple_argumento, _producto, _poly_suma, _poly_resta, _poly_producto, _poly_potencia, _chebyshev_polinomio, _seno_polinomio, _termino_escalar, _desde_polinomio, _en_potencias, _suma, _potencia, _binomial, _r_multiplo_directo, _r_medio_angulo_directo, _medio_argumento, _r_sustitucion_universal.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trig_base import (
    _TWO,
    _doble_argumento,
    _escalar,
    _factores,
    _fn,
    _is_call,
    _medio_angulo,
    _num,
    _por_dos,
)


def _r_suma_diferencia(e: mx.Expr) -> mx.Expr | None:
    """``sin(a±b)``, ``cos(a±b)``, ``tan(a±b)`` written out (T-04)."""
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    argumento = e.args[0]
    if not isinstance(argumento, (mx.Add, mx.Sub)):
        return None
    a, b = argumento.left, argumento.right
    diferencia = isinstance(argumento, mx.Sub)
    if e.name == "sin":
        # sin(a±b) = sin(a)·cos(b) ± cos(a)·sin(b)
        primero = mx.Mul(_fn("sin", a), _fn("cos", b))
        segundo = mx.Mul(_fn("cos", a), _fn("sin", b))
        return mx.Sub(primero, segundo) if diferencia else mx.Add(primero, segundo)
    if e.name == "cos":
        # cos(a±b) = cos(a)·cos(b) ∓ sin(a)·sin(b)
        primero = mx.Mul(_fn("cos", a), _fn("cos", b))
        segundo = mx.Mul(_fn("sin", a), _fn("sin", b))
        return mx.Add(primero, segundo) if diferencia else mx.Sub(primero, segundo)
    if e.name == "tan":
        # tan(a±b) = (tan(a) ± tan(b)) / (1 ∓ tan(a)·tan(b))
        numerador = mx.Sub(_fn("tan", a), _fn("tan", b)) if diferencia else \
            mx.Add(_fn("tan", a), _fn("tan", b))
        producto = mx.Mul(_fn("tan", a), _fn("tan", b))
        denominador = mx.Add(mx.ONE, producto) if diferencia else mx.Sub(mx.ONE, producto)
        return mx.Div(numerador, denominador)
    return None


def _r_doble_directo(e: mx.Expr) -> mx.Expr | None:
    """``sin(2x)``, ``cos(2x)``, ``tan(2x)`` written out (T-05)."""
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    x = _doble_argumento(e.args[0])
    if x is None:
        return None
    if e.name == "sin":
        return _por_dos(_fn("sin", x), _fn("cos", x))
    if e.name == "cos":
        return mx.Sub(mx.Pow(_fn("cos", x), _num(2)), mx.Pow(_fn("sin", x), _num(2)))
    if e.name == "tan":
        return mx.Div(_escalar(_fn("tan", x), 2),
                      mx.Sub(mx.ONE, mx.Pow(_fn("tan", x), _num(2))))
    return None


def _r_triple_directo(e: mx.Expr) -> mx.Expr | None:
    """``sin(3x)``, ``cos(3x)``, ``tan(3x)`` in powers (T-06, the other way)."""
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    x = _triple_argumento(e.args[0])
    if x is None:
        return None
    if e.name in {"sin", "cos"}:
        return _en_potencias(e.name, x, 3)
    if e.name == "tan":
        t = _fn("tan", x)
        numerador = mx.Sub(_escalar(t, 3), mx.Pow(t, _num(3)))
        denominador = mx.Sub(mx.ONE, _escalar(mx.Pow(t, _num(2)), 3))
        return mx.Div(numerador, denominador)
    return None


def _triple_argumento(argumento: mx.Expr) -> mx.Expr | None:
    coeficiente, factores = _factores(argumento)
    if coeficiente != 3 or len(factores) != 1:
        return None
    return factores[0]


def _producto(factores: list[mx.Expr]) -> mx.Expr:
    """``Mul`` is binary, so a list of factors is folded left-associatively."""
    if not factores:
        return mx.ONE
    out = factores[0]
    for f in factores[1:]:
        out = mx.Mul(out, f)
    return out


# --- exact integer polynomials, {exponente: coeficiente} ---------------------
#
# The multiple angles are built here rather than as nested calls, because the
# textbook form of ``cos(4x)`` is ``8·cos⁴(x) − 8·cos²(x) + 1`` and not a Chebyshev
# recurrence spelled out four levels deep. Every coefficient stays an exact
# rational, so nothing is rounded on the way (§5.1).


def _poly_suma(a: dict[int, Fraction], b: dict[int, Fraction]) -> dict[int, Fraction]:
    out = dict(a)
    for grado, coeficiente in b.items():
        out[grado] = out.get(grado, Fraction(0)) + coeficiente
        if out[grado] == 0:
            del out[grado]
    return out


def _poly_resta(a: dict[int, Fraction], b: dict[int, Fraction]) -> dict[int, Fraction]:
    return _poly_suma(a, {g: -c for g, c in b.items()})


def _poly_producto(a: dict[int, Fraction],
                   b: dict[int, Fraction]) -> dict[int, Fraction]:
    out: dict[int, Fraction] = {}
    for g1, c1 in a.items():
        for g2, c2 in b.items():
            out[g1 + g2] = out.get(g1 + g2, Fraction(0)) + c1 * c2
    return {g: c for g, c in out.items() if c != 0}


def _poly_potencia(a: dict[int, Fraction], n: int) -> dict[int, Fraction]:
    out = {0: Fraction(1)}
    for _ in range(n):
        out = _poly_producto(out, a)
    return out


def _chebyshev_polinomio(n: int) -> dict[int, Fraction]:
    """``T_n`` as a polynomial: ``T_{k+1} = 2·t·T_k − T_{k−1}``."""
    anterior, actual = {0: Fraction(1)}, {1: Fraction(1)}
    for _k in range(1, n):
        anterior, actual = actual, _poly_resta(
            _poly_producto({1: Fraction(2)}, actual), anterior)
    return actual


def _seno_polinomio(n: int) -> dict[int, Fraction] | None:
    """``sin(nx)`` in powers of ``sin(x)`` alone — only possible for odd ``n``.

    ``sin(nx) = Σ (−1)ʲ C(n,2j+1)·cos^(n−2j−1)(x)·sin^(2j+1)(x)``; for odd ``n``
    every cosine power is even, so ``cos²=1−sin²`` turns the whole thing into a
    polynomial in ``sin(x)``. For even ``n`` this returns ``None`` rather than
    inventing a form that does not exist.
    """
    if n % 2 == 0:
        return None
    total: dict[int, Fraction] = {}
    uno_menos_s2 = {0: Fraction(1), 2: Fraction(-1)}
    for j in range((n + 1) // 2):
        m = (n - 2 * j - 1) // 2
        coeficiente = Fraction(_binomial(n, 2 * j + 1) * (-1) ** j)
        termino = _poly_producto(_poly_potencia(uno_menos_s2, m),
                                 {2 * j + 1: coeficiente})
        total = _poly_suma(total, termino)
    return total


def _termino_escalar(base: mx.Expr, coeficiente: Fraction) -> mx.Expr:
    """``c·base``, with the sign outside so it prints ``-4·x³`` and not ``(-4)·x³``."""
    if coeficiente == 1:
        return base
    if coeficiente < 0:
        return mx.Neg(_termino_escalar(base, -coeficiente))
    return _producto([mx.Num(coeficiente), base])


def _desde_polinomio(polinomio: dict[int, Fraction], base: mx.Expr) -> mx.Expr:
    """Build ``3·base − 4·base³`` out of a coefficient dictionary."""
    partes = [_termino_escalar(_potencia(base, g), polinomio[g])
              for g in sorted(polinomio, reverse=True)]
    if not partes:
        return mx.ZERO
    total = partes[0]
    for parte in partes[1:]:
        total = (mx.Sub(total, parte.arg) if isinstance(parte, mx.Neg)
                 else mx.Add(total, parte))
    return total


def _en_potencias(nombre: str, x: mx.Expr, n: int) -> mx.Expr:
    """``sin(nx)`` / ``cos(nx)`` in powers of a *single* function where possible.

    ``cos(nx)`` is ``T_n(cos x)`` for every ``n``, and ``sin(nx)`` is a
    polynomial in ``sin(x)`` for odd ``n``. The cosine form is what makes the
    round trip with :func:`simplify` work: ``expand`` hands back
    ``4·cos³(x) − 3·cos(x)`` and ``simplify`` folds it into ``cos(3x)``.
    """
    if nombre == "cos":
        return _desde_polinomio(_chebyshev_polinomio(n), _fn("cos", x))
    if n % 2 == 1:
        polinomio = _seno_polinomio(n)
        if polinomio is not None:
            return _desde_polinomio(polinomio, _fn("sin", x))
    # even n: no single-function polynomial exists in sin, so the binomial form
    # stands: sin(nx) = Σ (−1)ʲ C(n,2j+1)·cos^(n−2j−1)(x)·sin^(2j+1)(x)
    seno, coseno = _fn("sin", x), _fn("cos", x)
    total: mx.Expr | None = None
    for j in range((n + 1) // 2):
        coeficiente = _binomial(n, 2 * j + 1) * (-1) ** j
        factores = [_potencia(coseno, n - 2 * j - 1), _potencia(seno, 2 * j + 1)]
        total = _suma(total, coeficiente, factores)
    return total if total is not None else mx.ZERO


def _suma(total: mx.Expr | None, coeficiente: int, factores: list[mx.Expr]) -> mx.Expr:
    """One term of a binomial sum, with a coefficient of ±1 and factors of 1 folded."""
    piezas = [f for f in factores if f != mx.ONE]
    if not piezas:
        piezas = [mx.ONE]
    termino = _termino_escalar(_producto(piezas), Fraction(coeficiente))
    if total is None:
        return termino
    return mx.Sub(total, termino.arg) if isinstance(termino, mx.Neg) \
        else mx.Add(total, termino)


def _potencia(base: mx.Expr, n: int) -> mx.Expr:
    """``base^n`` — a power, not ``n·base``: the two are easy to confuse here."""
    if n == 0:
        return mx.ONE
    if n == 1:
        return base
    return mx.Pow(base, _num(n))


def _binomial(n: int, k: int) -> int:
    if k < 0 or k > n:
        return 0
    return math.comb(n, k)


def _r_multiplo_directo(e: mx.Expr) -> mx.Expr | None:
    """``f(n·x)`` for ``n ≥ 4``, in the closed form T-06 asks for.

    ``n = 2`` and ``n = 3`` are left to the two dedicated rules above, which
    produce the textbook product and power forms (``cos²−sin²``,
    ``3·sin−4·sin³``); this one takes over from ``n = 4``, where no other rule
    applies and ``expand`` would otherwise do nothing at all.
    """
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    coeficiente, factores = _factores(e.args[0])
    if coeficiente < 4 or coeficiente.denominator != 1 or len(factores) != 1:
        return None
    if e.name not in {"sin", "cos"}:
        return None
    return _en_potencias(e.name, factores[0], int(coeficiente))


def _r_medio_angulo_directo(e: mx.Expr) -> mx.Expr | None:
    """``sin²(x/2)``, ``cos²(x/2)``, ``tan²(x/2)`` in full angles (T-07)."""
    if not (isinstance(e, mx.Pow) and e.exponent == _num(2)):
        return None
    nombre = None
    if _is_call(e.base, "sin"):
        nombre = "sin"
    elif _is_call(e.base, "cos"):
        nombre = "cos"
    elif _is_call(e.base, "tan"):
        nombre = "tan"
    if nombre is None:
        return None
    x = _medio_argumento(e.base.args[0])
    if x is None:
        return None
    coseno = _fn("cos", x)
    if nombre == "sin":
        return mx.Div(mx.Sub(mx.ONE, coseno), _TWO)
    if nombre == "cos":
        return mx.Div(mx.Add(mx.ONE, coseno), _TWO)
    return mx.Div(mx.Sub(mx.ONE, coseno), mx.Add(mx.ONE, coseno))


def _medio_argumento(argumento: mx.Expr) -> mx.Expr | None:
    """``x/2`` → ``x``."""
    if not (isinstance(argumento, mx.Div) and argumento.right == _TWO):
        return None
    return argumento.left


def _r_sustitucion_universal(e: mx.Expr) -> mx.Expr | None:
    """Write ``sin x``, ``cos x``, ``tan x`` through ``t = tan(x/2)`` (T-07).

    Rationalising with the universal substitution is what turns an integral of
    a rational-looking trigonometric expression into one of a rational function,
    and that is the whole point of it (§5.5b).

    ``tan(x/2)`` itself is left alone: it *is* the new variable ``t``, and
    substituting it again would make the expression grow without bound.
    """
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    if _medio_argumento(e.args[0]) is not None:
        return None
    t = _fn("tan", _medio_angulo(e.args[0]))
    if e.name == "sin":
        return mx.Div(_escalar(t, 2), mx.Add(mx.ONE, mx.Pow(t, _num(2))))
    if e.name == "cos":
        return mx.Div(mx.Sub(mx.ONE, mx.Pow(t, _num(2))),
                      mx.Add(mx.ONE, mx.Pow(t, _num(2))))
    if e.name == "tan":
        return mx.Div(_escalar(t, 2), mx.Sub(mx.ONE, mx.Pow(t, _num(2))))
    return None
