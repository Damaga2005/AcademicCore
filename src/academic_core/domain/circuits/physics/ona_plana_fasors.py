# SPDX-License-Identifier: MIT
"""Fasores de onda plana: lectura y álgebra común de vectores complejos de tres componentes."""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.physics.contrato import error, num, req


def fasor3(entrada: dict[str, Any], clave: str) -> list[complex]:
    """Vector complejo dado como tres parejas [re, im]."""
    crudo = req(entrada, clave)
    if (not isinstance(crudo, (list, tuple)) or len(crudo) != 3
            or any(not isinstance(p, (list, tuple)) or len(p) != 2 for p in crudo)):
        raise error("BAD_INPUT", f"«{clave}» debe ser una lista de 3 parejas [re, im]")
    return [complex(num({"c": p[0]}, "c"), num({"c": p[1]}, "c")) for p in crudo]


def real3(entrada: dict[str, Any], clave: str) -> list[float]:
    crudo = req(entrada, clave)
    if not isinstance(crudo, (list, tuple)) or len(crudo) != 3:
        raise error("BAD_INPUT", f"«{clave}» debe ser una lista de 3 números")
    return [num({"c": x}, "c") for x in crudo]


def punto(a, b):
    """Producto escalar sin conjugar (k·E)."""
    return sum(x * y for x, y in zip(a, b))


def cruz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def modulo(a) -> float:
    return sum(abs(x) ** 2 for x in a) ** 0.5


def poynting_medio(u, E, eta: float) -> float:
    """<S>·u por la vía H = u×E/eta y S = Re(E×H*)/2."""
    H = [x / eta for x in cruz(u, E)]
    S = cruz(E, [x.conjugate() for x in H])
    return 0.5 * punto(S, u).real
