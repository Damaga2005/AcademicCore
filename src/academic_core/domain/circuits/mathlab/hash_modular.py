# SPDX-License-Identifier: MIT
"""Tablas en z_n y construccion de hash, en el bloque escindido de ``codigos.py`` (§17).

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``codigos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: tabla_zn, hash_cumple.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.codigos_base import _Q, _ent, _error, _no
from academic_core.domain.circuits.mathlab.trace import Trace


def tabla_zn(n: int, trace: Trace | None = None) -> dict:
    """Tablas de suma y producto de ℤₙ (n ≤ 12) + ¿es cuerpo?"""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.tabla_zn", "tabla completa solo si n es pequeño",
                 why="con n grande la tabla no se lee: Euclides (§4.9)")
    n = _ent(n)
    if not n >= 2:
        raise _error("BAD_INPUT", "n ≥ 2")
    if n > 40:
        raise _no("n > 40: la tabla no es legible (se dice); usa inverso o potencia modular")
    suma = [[(i + j) % n for j in range(n)] for i in range(n)]
    prod = [[(i * j) % n for j in range(n)] for i in range(n)]
    primo = all(n % d for d in range(2, n))
    # segundo camino: es cuerpo ⟺ todo no nulo tiene inverso en la tabla de producto
    if primo != all(1 in prod[i] for i in range(1, n)):
        raise _error("DISCREPANT", "primalidad e inversos de la tabla no coinciden")
    trace.verificacion("sen.tabla_cuerpo",
                       f"ℤ_{n} {'es' if primo else 'no es'} cuerpo")
    return {"suma": suma, "producto": prod, "cuerpo": primo}


def hash_cumple(m: int, claves: list, trace: Trace | None = None) -> dict:
    """h(k) = k mod m; colisiones y P(colisión) = 1 − Π(1 − i/m)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.hash", "repartir por módulo y contar colisiones",
                 why="el módulo es la función hash del tema; la fórmula del "
                     "cumpleaños se contrasta simulando")
    m = _ent(m)
    if not m > 0:
        raise _error("BAD_INPUT", "m > 0")
    ks = [int(_Q(k)) % m for k in claves]
    from academic_core.domain.circuits.mathlab import eventos as EV

    g = EV.Generador(20261007)
    n = len(ks)
    P = 1 - math.prod(1 - i / m for i in range(n)) if n <= m else 1.0
    trials, hits = 20000, 0
    for _ in range(trials):
        seen = set()
        col = False
        for _ in range(n):
            h = int(g.uniforme() * m)
            if h in seen:
                col = True
                break
            seen.add(h)
        hits += col
    sd = math.sqrt(max(P * (1 - P), 1e-12) / trials)
    if abs(hits / trials - P) > 5 * sd + 1e-9:
        raise _error("DISCREPANT", f"P = {P:.4g} fuera del Monte Carlo {hits / trials:.4g}")
    trace.verificacion("sen.hash_montecarlo",
                       f"P = {P:.4g}; Monte Carlo {hits / trials:.4g} (dentro de 5σ)")
    return {"hashes": ks, "colisiones": n - len(set(ks)), "P": P,
            "montecarlo": hits / trials}
