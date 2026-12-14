# SPDX-License-Identifier: MIT
"""Rango, independencia, bases y coordenadas, en el bloque escindido de ``espacios.py``.

Spec: MATH_LAB ML-3 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``espacios_bases.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: rango_de, independientes, base_de, contiene, coordenadas.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.espacios_base import (
    _K,
    _a_matriz,
    _error,
    _fracs,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def rango_de(gens) -> int:
    """Dimensión del generado."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    M = _fracs(gens)
    return L.rango(_a_matriz(M), _K())


def independientes(gens) -> bool:
    """Rango igual al número de vectores."""
    M = _fracs(gens)
    return rango_de(M) == len(M)


def base_de(gens, trace: Trace | None = None) -> tuple[list[list[Fraction]], int]:
    """Base del generado (generadores independientes) y dimensión."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    M = _fracs(gens)
    base = []
    for v in M:
        if L.rango(_a_matriz(base + [v]), _K()) > len(base):
            base.append(v)
    trace.regla("espacios.base", f"dim = {len(base)}",
                why="se queda cada vector que sube el rango (Gauss exacto)")
    for v in M:
        if _coordenadas_crudas(v, base) is None:
            raise _error("INTERNAL", "un generador no está en la base hallada")
    trace.verificacion("espacios.base_sub", "todo generador es combinación de la base")
    return base, len(base)


def _coordenadas_crudas(v: list[Fraction], base: list[list[Fraction]]):
    """Coordenadas de v en la base (lista de vectores) o None si no pertenece."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    if not base:
        return [] if all(x == 0 for x in v) else None
    n = len(base[0])
    A = [[base[j][i] for j in range(len(base))] for i in range(n)]
    sistema = L.resolver_sistema(_a_matriz(A), [L.cuerpo("Q").de(x) for x in v], _K())
    if sistema.particular is None:
        return None
    return [Fraction(x) for x in sistema.particular]


def contiene(v, base) -> bool:
    """v pertenece al generado de la base."""
    vv = [Fraction(str(x)) for x in v]
    B, _ = base_de(base)
    return _coordenadas_crudas(vv, B) is not None


def coordenadas(v, base, trace: Trace | None = None) -> list[Fraction]:
    """Coordenadas de v en una base; fuera del subespacio, con su motivo."""
    trace = trace if trace is not None else Trace()
    vv = [Fraction(str(x)) for x in v]
    B, _ = base_de(base, trace)
    c = _coordenadas_crudas(vv, B)
    if c is None:
        raise _error("NOT_IN", f"{vv} no pertenece al subespacio generado")
    trace.regla("espacios.coordenadas", f"coords = ({', '.join(str(x) for x in c)})",
                why="sistema lineal exacto con la base por columnas")
    for i in range(len(vv)):
        if sum(B[j][i] * c[j] for j in range(len(B))) != vv[i]:
            raise _error("INTERNAL", "las coordenadas no reconstruyen el vector")
    trace.verificacion("espacios.coords_sub", "combinación sustituida da el vector")
    return c
