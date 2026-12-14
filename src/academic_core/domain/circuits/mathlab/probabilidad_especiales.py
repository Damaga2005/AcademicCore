# SPDX-License-Identifier: MIT
"""Funciones especiales de probabilidad, en el bloque escindido de ``probabilidad.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``probabilidad_especiales.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: gamma_inc_p, beta_inc, bessel_i0, marcum_q1, tanh_sinh, integral_a_infinito.
"""

from __future__ import annotations

import math
from typing import Callable

from academic_core.domain.circuits.mathlab.probabilidad_base import _error


def gamma_inc_p(a: float, x: float) -> float:
    """Gamma incompleta regularizada inferior ``P(a, x)``: serie si ``x < a + 1``,
    fracción continua de Lentz si no."""
    if a <= 0:
        raise _error("BAD_INPUT", "P(a, x) necesita a > 0")
    if x <= 0:
        return 0.0
    lg = math.lgamma(a)
    if x < a + 1:
        termino = suma = 1.0 / a
        ap = a
        for _ in range(10000):
            ap += 1
            termino *= x / ap
            suma += termino
            if abs(termino) < abs(suma) * 1e-17:
                break
        return min(1.0, suma * math.exp(-x + a * math.log(x) - lg))
    return max(0.0, 1.0 - _gamma_cf(a, x, lg))


def _gamma_cf(a: float, x: float, lg: float) -> float:
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 10000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-16:
            break
    return math.exp(-x + a * math.log(x) - lg) * h


def beta_inc(a: float, b: float, x: float) -> float:
    """Beta incompleta regularizada ``I_x(a, b)`` (fracción continua de Lentz con la
    simetría ``I_x(a, b) = 1 − I_{1−x}(b, a)``)."""
    if a <= 0 or b <= 0:
        raise _error("BAD_INPUT", "I_x(a, b) necesita a, b > 0")
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    ln_bt = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
             + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return math.exp(ln_bt) * _beta_cf(a, b, x) / a
    return 1.0 - math.exp(ln_bt) * _beta_cf(b, a, 1 - x) / b


def _beta_cf(a: float, b: float, x: float) -> float:
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c = 1.0
    d = 1 - qab * x / qap
    d = tiny if abs(d) < tiny else d
    d = 1 / d
    h = d
    for m in range(1, 10000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = tiny if abs(d) < tiny else d
        c = 1 + aa / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = tiny if abs(d) < tiny else d
        c = 1 + aa / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-16:
            break
    return h


def bessel_i0(x: float) -> float:
    """``I₀(x)`` por su serie (todas las sumas positivas: sin cancelación)."""
    termino = suma = 1.0
    y = x * x / 4
    for k in range(1, 2000):
        termino *= y / (k * k)
        suma += termino
        if termino < suma * 1e-17:
            break
    return suma


def _bessel_ie(x: float, orden: int) -> float:
    """``e^(−x)·Iₙ(x)`` (n = 0, 1) para x ≥ 0 sin desbordar: serie si x < 50, si no
    la asintótica 1/√(2πx)·(1 − (4n² − 1)/(8x) + …)."""
    if x < 50:
        termino = (x / 2) ** orden / math.factorial(orden)
        suma, y = termino, x * x / 4
        for k in range(1, 4000):
            termino *= y / (k * (k + orden))
            suma += termino
            if termino < suma * 1e-17:
                break
        return suma * math.exp(-x)
    mu = 4 * orden * orden
    return (1 - (mu - 1) / (8 * x) + (mu - 1) * (mu - 9) / (2 * (8 * x) ** 2)) / math.sqrt(2 * math.pi * x)


def marcum_q1(a: float, b: float) -> float:
    """Función Q de Marcum de orden 1, ``Q₁(a, b) = P(R > b)`` para la envolvente de Rice
    de parámetro ``a`` con σ = 1 (serie de Poisson ponderada por gammas incompletas)."""
    if b <= 0:
        return 1.0
    # Q1(a, b) = Σ_k e^{-a²/2}(a²/2)^k/k! · (1 − P(k+1, b²/2))
    mu = a * a / 2
    y = b * b / 2
    total = 0.0
    peso = math.exp(-mu)
    acumulado = 0.0
    for k in range(0, 5000):
        if k:
            peso *= mu / k
        total += peso * (1 - gamma_inc_p(k + 1, y))
        acumulado += peso
        if acumulado > 1 - 1e-16 and k > mu:
            break
    return min(1.0, max(0.0, total))


def tanh_sinh(f: Callable[[float], float], a: float, b: float, nivel: int = 7) -> float:
    """Cuadratura doble exponencial en ``[a, b]``; tolera singularidades integrables en
    los extremos (χ² con 1 grado de libertad). Es el segundo camino de las F."""
    if a == b:
        return 0.0
    c, m = (a + b) / 2, (b - a) / 2
    h = 2.0 ** -nivel
    total = 0.0
    k = 0
    while True:
        t = k * h
        u = math.pi / 2 * math.sinh(t)
        ch = math.cosh(u)
        x = math.tanh(u)
        w = math.pi / 2 * math.cosh(t) / (ch * ch)
        if w < 1e-300 or 1 - x < 1e-300:
            break
        for s in ((1,) if k == 0 else (1, -1)):
            xi = c + m * s * x
            if a < xi < b:
                try:
                    v = f(xi)
                except (ValueError, ZeroDivisionError, OverflowError):
                    v = 0.0
                if math.isfinite(v):
                    total += w * v
        k += 1
        if t > 6.5:
            break
    return total * h * m


def integral_a_infinito(f: Callable[[float], float], a: float) -> float:
    """``∫_a^∞ f`` con ``x = a + t/(1 − t)``."""
    return tanh_sinh(lambda t: f(a + t / (1 - t)) / (1 - t) ** 2, 0.0, 1.0)


def _biseccion(F: Callable[[float], float], p: float, lo: float, hi: float) -> float:
    """``F(x) = p`` por bisección (F creciente), ampliando el intervalo si hace falta."""
    for _ in range(200):
        if F(lo) <= p:
            break
        lo = lo - max(1.0, abs(lo))
    for _ in range(200):
        if F(hi) >= p:
            break
        hi = hi + max(1.0, abs(hi))
    for _ in range(300):
        mid = (lo + hi) / 2
        if mid in (lo, hi):
            break
        if F(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
