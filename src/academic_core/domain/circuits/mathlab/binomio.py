# SPDX-License-Identifier: MIT
"""Termino binomial y vandermonde, en el bloque escindido de ``discreta.py`` (§17).

Spec: MATH_LAB ML-17, bloque 8 (§8.2 G) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``discreta.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: binomio_termino, vandermonde.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.discreta_base import _Q, _error
from academic_core.domain.circuits.mathlab.trace import Trace


def _comb(n: int, k: int) -> int:
    n, k = int(n), int(k)
    if not (0 <= k <= n):
        return 0
    return math.comb(n, k)


def binomio_termino(n, k, trace: Trace | None = None) -> dict:
    """Término C(n,k) con simetría y comprobación por filas que suman 2ⁿ."""
    trace = trace if trace is not None else Trace()
    trace.metodo("senbinomio", "C(n,k) exacto con simetría C(n,k) = C(n,n−k)",
                 why="el coeficiente es entero exacto: la simetría lo comprueba")
    n, k = int(_Q(n)), int(_Q(k))
    if not (n >= 0 and 0 <= k <= n):
        raise _error("BAD_INPUT", "0 ≤ k ≤ n con n entero")
    c = _comb(n, k)
    if c != _comb(n, n - k):
        raise _error("DISCREPANT", "simetría rota")
    if sum(_comb(n, j) for j in range(n + 1)) != 2 ** n:
        raise _error("DISCREPANT", "la fila no suma 2ⁿ")
    trace.verificacion("sen.binomio_fila", f"fila {n} suma 2^{n}")
    return {"C": c}


def vandermonde(r, s, n, trace: Trace | None = None) -> dict:
    """Σ_k C(r,k)·C(s,n−k) = C(r+s,n) (identidad comprobada sumando)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.vandermonde", "sumar el producto de coeficientes",
                 why="Vandermonde es una identidad contable: la suma directa "
                     "la comprueba")
    r, s, n = int(_Q(r)), int(_Q(s)), int(_Q(n))
    tot = sum(_comb(r, k) * _comb(s, n - k) for k in range(n + 1))
    if tot != _comb(r + s, n):
        raise _error("DISCREPANT", "Vandermonde no cierra")
    trace.verificacion("sen.vandermonde_suma", f"Σ = C({r + s},{n}) = {tot}")
    return {"suma": tot}
