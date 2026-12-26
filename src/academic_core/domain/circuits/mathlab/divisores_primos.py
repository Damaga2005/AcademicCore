# SPDX-License-Identifier: MIT
"""Los divisores de un entero, que salen de su factorización, y los primos hasta uno dado, con la criba de Eratóstenes."""

from __future__ import annotations

from math import isqrt, prod

from academic_core.domain.circuits.mathlab import enteros
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def divisores(n: object, trace: Trace) -> list[int]:
    m = abs(int(str(n)))
    if not m or m > 10**12:
        raise ValidationError("BAD_INPUT: hace falta un entero distinto de 0 y de hasta 12 cifras")
    factores = enteros.factorizacion(m)
    out = [1]
    for p, k in factores.items():
        out = [d * p**i for d in out for i in range(k + 1)]
    out.sort()
    cuantos = prod(k + 1 for k in factores.values())
    if len(out) != cuantos or any(m % d for d in out) or m <= 10**6 and out != [d for d in range(1, m + 1) if m % d == 0]:
        raise ValidationError("DISCREPANT: el recuento de divisores no coincide")
    if len(out) > 400:
        raise ValidationError(f"BAD_INPUT: tiene {len(out)} divisores: son demasiados para enseñarlos")
    trace.regla("divisores.factores", f"{m} = " + (" · ".join(f"{p}^{k}" if k > 1 else str(p) for p, k in factores.items()) or "1"), why="cada divisor toma de cada primo un exponente entre 0 y el suyo")
    trace.regla("divisores.cuantos", "Hay " + (" · ".join(f"({k} + 1)" for k in factores.values()) + " = " if factores else "") + str(cuantos))
    return out


def primos(n: object, trace: Trace, desde: object = None) -> list[int]:
    m = int(str(n))
    if not 2 <= m <= 2000:
        raise ValidationError("BAD_INPUT: entre 2 y 2000")
    vivo = [True] * (m + 1)
    for p in range(2, isqrt(m) + 1):
        if vivo[p]:
            for k in range(p * p, m + 1, p):
                vivo[k] = False
    a = 2 if desde in (None, "") else int(str(desde))
    if a > m:
        raise ValidationError("BAD_INPUT: el primer número tiene que ser el menor")
    out = [k for k in range(max(a, 2), m + 1) if vivo[k]]
    if any(len(enteros.factorizacion(k)) != 1 or enteros.factorizacion(k)[k] != 1 for k in out):
        raise ValidationError("DISCREPANT: la criba deja un número compuesto")
    trace.regla("primos.criba", f"Se tachan los múltiplos de cada primo hasta √{m} ≈ {isqrt(m)}", why="un número compuesto tiene un divisor primo que no pasa de su raíz cuadrada")
    return out


__all__ = ["divisores", "primos"]
