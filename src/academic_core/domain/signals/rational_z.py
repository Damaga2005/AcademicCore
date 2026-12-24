# SPDX-License-Identifier: MIT
"""Cocientes de polinomios exactos para la transformada Z.

Un polinomio es la tupla de sus coeficientes (``Fraction``) por potencias crecientes. Aquí están las cuentas que en coma
flotante se estropean: simplificar factores comunes y separar las raíces repetidas."""

from __future__ import annotations

from fractions import Fraction
from math import gcd

from academic_core.domain.signals.errors import SignalsError, SignalsStatus

Poly = tuple[Fraction, ...]
ONE: Poly = (Fraction(1),)
ZERO: Poly = (Fraction(0),)
#: Por encima de este grado (ya comprimido) los cocientes exactos son demasiado largos: no se simplifica ni se factoriza.
EXACT_DEGREE = 30
#: El retardo más largo que se admite.
LONGEST = 20000


def trim(p) -> Poly:
    p = list(p)
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return tuple(p) or ZERO


def degree(p: Poly) -> int:
    return len(p) - 1


def add(a: Poly, b: Poly, scale: Fraction = Fraction(1)) -> Poly:
    out = list(a) + [Fraction(0)] * max(0, len(b) - len(a))
    for i, v in enumerate(b):
        out[i] += scale * v
    return trim(out)


def mul(a: Poly, b: Poly) -> Poly:
    if len(a) + len(b) > LONGEST + 2:
        raise SignalsError(SignalsStatus.INVALID, f"El orden pasa de {LONGEST}")
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    few = [(j, v) for j, v in enumerate(b) if v]
    for i, u in enumerate(a):
        if u:
            for j, v in few:
                out[i + j] += u * v
    return trim(out)


def power(p: Poly, n: int) -> Poly:
    if n * degree(p) > LONGEST:
        raise SignalsError(SignalsStatus.INVALID, f"El orden pasa de {LONGEST}")
    out = ONE
    for _ in range(n):
        out = mul(out, p)
    return out


def divide(a: Poly, b: Poly) -> tuple[Poly, Poly]:
    """Cociente y resto."""
    a, b = list(trim(a)), trim(b)
    if b == ZERO:
        raise SignalsError(SignalsStatus.INVALID, "División entre cero")
    quotient = [Fraction(0)] * max(1, len(a) - len(b) + 1)
    while len(a) >= len(b) and any(a):
        k, c = len(a) - len(b), a[-1] / b[-1]
        quotient[k] = c
        for i, v in enumerate(b):
            a[i + k] -= c * v
        a.pop()
        while len(a) > 1 and a[-1] == 0:
            a.pop()
    return trim(quotient), trim(a)


def _monic(p: Poly) -> Poly:
    return tuple(v / p[-1] for v in p)


def common(a: Poly, b: Poly) -> Poly:
    """Máximo común divisor, mónico."""
    a, b = trim(a), trim(b)
    while b != ZERO:
        a, b = b, divide(a, b)[1]
        if b != ZERO:
            b = _monic(b)
    return _monic(a) if a != ZERO else ONE


def derivative(p: Poly) -> Poly:
    return trim(i * v for i, v in enumerate(p[1:], 1)) if len(p) > 1 else ZERO


def step(*polys: Poly) -> int:
    """El mayor g con todos los polinomios en x^g (1 si no hay ninguno mayor)."""
    return gcd(*(i for p in polys for i, v in enumerate(p) if v)) or 1


def compress(p: Poly, g: int) -> Poly:
    return p[::g]


def expand(p: Poly, g: int) -> Poly:
    out = [Fraction(0)] * (degree(p) * g + 1)
    out[::g] = p
    return tuple(out)


def reduce(num: Poly, den: Poly) -> tuple[Poly, Poly, Poly]:
    """``num/den`` sin factores comunes, y el factor quitado."""
    g = step(num, den)
    n, d = compress(num, g), compress(den, g)
    if min(degree(n), degree(d)) == 0 or max(degree(n), degree(d)) > EXACT_DEGREE:
        return num, den, ONE
    shared = common(n, d)
    if degree(shared) == 0:
        return num, den, ONE
    return expand(divide(n, shared)[0], g), expand(divide(d, shared)[0], g), expand(shared, g)


def square_free(p: Poly) -> list[tuple[Poly, int]]:
    """Algoritmo de Yun: factores sin raíces repetidas y cuántas veces entra cada uno."""
    p = _monic(trim(p))
    if degree(p) == 0:
        return []
    out, slope = [], derivative(p)
    shared = common(p, slope)
    b, c = divide(p, shared)[0], divide(slope, shared)[0]
    d, i = add(c, derivative(b), Fraction(-1)), 1
    while degree(b) > 0:
        a = common(b, d) if d != ZERO else _monic(b)
        if degree(a) > 0:
            out.append((a, i))
        b = divide(b, a)[0]
        c = divide(d, a)[0]
        d, i = add(c, derivative(b), Fraction(-1)), i + 1
    return out


__all__ = ["EXACT_DEGREE", "LONGEST", "ONE", "ZERO", "Poly", "add", "common", "compress", "degree", "derivative", "divide", "expand", "mul", "power", "reduce", "square_free", "step", "trim"]
