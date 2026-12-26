# SPDX-License-Identifier: MIT
"""Funciones de Bessel J_m de orden entero y sus ceros, por dos caminos: la integral y la serie de potencias."""

from __future__ import annotations

import math
from decimal import Decimal, localcontext


def bessel_j(m: int, x: float) -> float:
    """J_m(x) = (1/2π)∮cos(mτ − x·sen τ)dτ. Con una función periódica, sumar puntos iguales converge exponencialmente.

    El error de n puntos es J_{n−m}(x), que solo es despreciable cuando n − m pasa de x en varias veces x^(1/3).
    """
    n = int(abs(x) + 12 * abs(x) ** (1 / 3)) + abs(m) + 40
    return math.fsum(math.cos(m * t - x * math.sin(t)) for t in (2.0 * math.pi * k / n for k in range(n))) / n


def signo_por_serie(m: int, x: float) -> int:
    """El signo de J_m(x) (m ≥ 0, x > 0) por su serie, con cifras de sobra para la cancelación."""
    with localcontext() as c:
        c.prec = 60 + 2 * int(x)
        cuarto, termino, k = (Decimal(x) / 2) ** 2, Decimal(1), 0      # sin el factor (x/2)^m/m!, que es positivo
        suma = termino
        while k < x or abs(termino) > Decimal(10) ** -(30 + int(x)):
            k += 1
            termino *= -cuarto / (k * (k + m))
            suma += termino
        return (suma > 0) - (suma < 0)


def cero_bessel(m: int, n: int) -> float:
    """El n-ésimo cero positivo de J_m. Entre dos ceros seguidos hay más de 2,9, así que de 0,5 en 0,5 no se salta ninguno."""
    a, falta = max(float(m), 0.1), n
    fa = bessel_j(m, a)
    while True:
        b = a + 0.5
        fb = bessel_j(m, b)
        if fa * fb < 0:
            falta -= 1
            if not falta:
                break
        a, fa = b, fb
    while b - a > 4e-16 * b:
        c = (a + b) / 2
        if c in (a, b):
            break
        fc = bessel_j(m, c)
        if fa * fc <= 0:
            b = c
        else:
            a, fa = c, fc
    return (a + b) / 2


__all__ = ["bessel_j", "cero_bessel", "signo_por_serie"]
