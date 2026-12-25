# SPDX-License-Identifier: MIT
"""Operaciones de conjuntos y potencia, en el bloque escindido de ``discreta.py`` (§17).

Spec: MATH_LAB ML-17, bloque 8 (§8.2 G) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``discreta.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: operacion_conjuntos, potencia_n.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.discreta_base import _Q, _error
from academic_core.domain.circuits.mathlab.trace import Trace


def _conj(d: dict) -> frozenset:
    if isinstance(d, dict) and "elementos" in d:
        return frozenset(d["elementos"])
    if isinstance(d, (list, tuple, set)):
        return frozenset(d)
    raise _error("BAD_INPUT", "conjunto como lista de elementos")


def operacion_conjuntos(a, b, op: str, trace: Trace | None = None) -> dict:
    """Unión, intersección, diferencia y cardinal por fórmula y por lista."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.conjuntos", "operar por comprensión y contar por fórmula",
                 why="la cardinalidad por inclusión-exclusión frente a la "
                     "enumeración es el segundo camino (§4.8)")
    A, B = _conj(a), _conj(b)
    if op == "union":
        r, esperado, ley = A | B, len(A) + len(B) - len(A & B), "|A| + |B| − |A ∩ B|"
    elif op == "interseccion":
        r, esperado, ley = A & B, len(A) + len(B) - len(A | B), "|A| + |B| − |A ∪ B|"
    elif op == "diferencia":
        r, esperado, ley = A - B, len(A) - len(A & B), "|A| − |A ∩ B|"
    elif op == "simetrica":
        r, esperado, ley = A ^ B, len(A) + len(B) - 2 * len(A & B), "|A| + |B| − 2·|A ∩ B|"
    elif op == "cartesiano":
        r, esperado, ley = frozenset((x, y) for x in A for y in B), len(A) * len(B), "|A|·|B|"
    else:
        raise _error("BAD_INPUT", "operación union, interseccion, diferencia, simetrica o cartesiano")
    # segundo camino: el cardinal por la fórmula de inclusión-exclusión
    if len(r) != esperado:
        raise _error("DISCREPANT", f"|resultado| = {len(r)} ≠ {ley} = {esperado}")
    trace.verificacion("sen.conjuntos_cardinal", f"|resultado| = {ley} = {esperado}")
    return {"elementos": sorted(r, key=lambda x: (isinstance(x, str), x) if not isinstance(x, tuple) else (False, tuple((isinstance(y, str), y) for y in x))), "cardinal": len(r)}


def potencia_n(n: int, trace: Trace | None = None) -> dict:
    """Conjunto potencia: 2ⁿ subconjuntos; se enumeran hasta n = 12 (4096)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.potencia", "cada elemento está o no está: 2 opciones por elemento",
                 why="la biyección subconjunto ↔ número binario de n cifras da 2ⁿ")
    n = int(_Q(n))
    if n < 0:
        raise _error("BAD_INPUT", "n ≥ 0")
    if n > 12:
        trace.aviso("sen.potencia_grande", f"n = {n}: se da el cardinal sin enumerar "
                                           f"los {2 ** n} subconjuntos")
        trace.verificacion("sen.potencia_cardinal",
                           f"|P| = 2^{n} = Σ C({n},k) = {sum(math.comb(n, i) for i in range(n + 1))}")
        return {"subconjuntos": None, "cardinal": 2 ** n}
    els = list(range(n))
    subs = [[e for j, e in enumerate(els) if (k >> j) & 1] for k in range(2 ** n)]
    # segundo camino: contar por tamaños, Σ C(n,k), y que no haya repetidos
    if len({tuple(x) for x in subs}) != 2 ** n or \
            sum(math.comb(n, i) for i in range(n + 1)) != 2 ** n:
        raise _error("DISCREPANT", "la enumeración no da 2ⁿ subconjuntos distintos")
    trace.verificacion("sen.potencia_cardinal", f"|P| = 2^{n} = Σ C({n},k) = {2 ** n}")
    return {"subconjuntos": subs, "cardinal": 2 ** n}
