# SPDX-License-Identifier: MIT
"""a·x + b·y = c con x e y enteros: si hay solución, cuáles son todas, y cuáles no son negativas."""

from __future__ import annotations

from math import gcd

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _bezout(a: int, b: int, trace: Trace) -> tuple[int, int, int]:
    """(d, u, v) con a·u + b·v = d = mcd(|a|, |b|), por el algoritmo de Euclides extendido."""
    r0, r1, u0, u1, v0, v1 = abs(a), abs(b), 1, 0, 0, 1
    while r1:
        q = r0 // r1
        trace.regla("diofantica.division", f"{r0} = {q}·{r1} + {r0 - q * r1}")
        r0, r1, u0, u1, v0, v1 = r1, r0 - q * r1, u1, u0 - q * u1, v1, v0 - q * v1
    return r0, u0 if a >= 0 else -u0, v0 if b >= 0 else -v0


def _con(x0: int, k: int) -> str:
    if not k:
        return str(x0)
    t = f"{'' if abs(k) == 1 else f'{abs(k)}·'}t"
    return ("−" if k < 0 else "") + t if not x0 else f"{x0} {'−' if k < 0 else '+'} {t}"


def resuelve(a: int, b: int, c: int, trace: Trace) -> dict[str, str]:
    if not a or not b:
        raise ValidationError("BAD_INPUT: los dos coeficientes tienen que ser distintos de 0")
    if max(map(abs, (a, b, c))) > 10**15:
        raise ValidationError("BAD_INPUT: números demasiado grandes")
    trace.metodo("diofantica.bezout", "Algoritmo de Euclides y vuelta atrás", why="el máximo común divisor de a y b se escribe como a·u + b·v, y de ahí sale una solución; las demás se separan de ella en saltos fijos")
    d, u, v = _bezout(a, b, trace)
    assert a * u + b * v == d == gcd(a, b)
    trace.regla("diofantica.mcd", f"mcd({a}, {b}) = {d} = {a}·({u}) + {b}·({v})")
    if c % d:
        trace.regla("diofantica.sin", f"{c} no es múltiplo de {d}", why=f"a·x + b·y siempre es múltiplo de {d}")
        return {"Soluciones enteras": "ninguna", "Por qué": f"{d} divide a {a} y a {b}, pero no a {c}"}
    p, q = b // d, -a // d
    if p < 0:
        p, q = -p, -q
    x0 = u * (c // d)
    t = x0 // p                                             # la x más pequeña que no es negativa
    x0, y0 = x0 - t * p, v * (c // d) - t * q
    for k in range(-5, 6):
        if a * (x0 + k * p) + b * (y0 + k * q) != c:
            raise ValidationError("DISCREPANT: una solución no cumple la ecuación")
    trace.verificacion("diofantica.sustituye", f"{a}·({x0}) + {b}·({y0}) = {c}, y al sumar ({p}, {q}) no cambia")
    out = {"x": f"{_con(x0, p)}", "y": f"{_con(y0, q)}", "t": "cualquier entero", "Una solución": f"x = {x0}, y = {y0}"}
    if q > 0:                                               # x e y crecen a la vez: infinitas no negativas
        return out
    tope = y0 // -q if y0 >= 0 else -1
    lista = [(x0 + k * p, y0 + k * q) for k in range(0, min(tope, 40) + 1)]
    if tope < 0:
        return out | {"Sin negativos": "ninguna"}
    return out | {"Sin negativos": ", ".join(f"({x}, {y})" for x, y in lista) + ("…" if tope > 40 else "")}


__all__ = ["resuelve"]
