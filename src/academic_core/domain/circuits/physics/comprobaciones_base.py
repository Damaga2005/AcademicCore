# SPDX-License-Identifier: MIT
"""Utilidades para las comprobaciones independientes de resultados."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.constantes import valor as _cte

MU0, EPS0, C, PI = _cte("mu0"), _cte("eps0"), _cte("c"), math.pi


def cerca(a: float, b: float, rel: float = 1e-9, ab: float = 0.0) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=ab)


def nulo(residuo: float, escala: float, rel: float = 1e-9) -> bool:
    return abs(residuo) <= rel * max(abs(escala), 1e-300)


def simpson(f, a: float, b: float, n: int = 64) -> float:
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += f(a + i * h) * (4 if i % 2 else 2)
    return s * h / 3.0


def cruz(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def punto(a, b):
    return sum(x * y for x, y in zip(a, b))


def area_de(e) -> float:
    """Área de una espira a partir de los alias de entrada (A, radio, lado)."""
    for k in ("A", "area"):
        if k in e:
            return float(e[k])
    for k in ("r", "radi", "R_espira"):
        if k in e:
            return PI * float(e[k]) ** 2
    for k in ("c", "costat", "a"):
        if k in e:
            return float(e[k]) ** 2
    raise KeyError("área")
