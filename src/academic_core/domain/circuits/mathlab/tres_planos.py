# SPDX-License-Identifier: MIT
"""Posición de tres planos: un punto, una recta común, un prisma, paralelos… Los rangos dicen cuántos se cortan y las parejas, cómo."""

from __future__ import annotations

from fractions import Fraction
from itertools import combinations

from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab.trace import Trace


def _rango(filas: list[tuple[Fraction, ...]]) -> int:
    m, r = [list(f) for f in filas], 0
    for j in range(len(m[0])):
        p = next((i for i in range(r, len(m)) if m[i][j]), None)
        if p is None:
            continue
        m[r], m[p] = m[p], m[r]
        m[r] = [c / m[r][j] for c in m[r]]
        for i in range(len(m)):
            if i != r and m[i][j]:
                m[i] = [a - m[i][j] * b for a, b in zip(m[i], m[r], strict=True)]
        r += 1
    return r


def _pareja(a: G.Lineal, b: G.Lineal) -> str:
    return "se cortan en una recta" if _rango([a.n, b.n]) == 2 else "coincidentes" if _rango([(*a.n, a.c), (*b.n, b.c)]) == 1 else "paralelos"


def posicion(planos: list[G.Lineal], trace: Trace) -> dict[str, str]:
    if len(planos) != 3 or any(len(p.n) != 3 for p in planos):
        raise G._mal("hacen falta tres planos")
    a, ab = _rango([p.n for p in planos]), _rango([(*p.n, p.c) for p in planos])
    parejas = {(i, j): _pareja(planos[i], planos[j]) for i, j in combinations(range(3), 2)}
    trace.metodo("planos.rangos", "Se comparan el rango de los coeficientes y el de la matriz ampliada", why="si son iguales hay puntos comunes; si no, no hay ninguno")
    trace.regla("planos.rangos", f"Rango de los coeficientes: {a}; de la ampliada: {ab}")
    for (i, j), c in parejas.items():
        trace.regla("planos.pareja", f"Planos {i + 1} y {j + 1}: {c}")
    cuentan = list(parejas.values())
    iguales, paralelos = cuentan.count("coincidentes"), cuentan.count("paralelos")
    out: dict[str, str] = {}
    if a == 3:
        out["Posición"] = "se cortan en un punto"
        d = G.escalar(planos[0].n, G.vectorial(planos[1].n, planos[2].n))
        lados = [G.vectorial(planos[(i + 1) % 3].n, planos[(i + 2) % 3].n) for i in range(3)]
        p = tuple(sum((-planos[i].c * lados[i][k] for i in range(3)), Fraction(0)) / d for k in range(3))
        if any(q.en(p) for q in planos):
            raise G.discrepa("el punto no está en los tres planos")
        trace.verificacion("planos.punto", f"El punto {G.escrito(p)} cumple las tres ecuaciones")
        out["Punto común"] = G.escrito(p)
    elif a == 2:
        i, j = next(k for k, v in parejas.items() if v == "se cortan en una recta")
        recta = G.dos_objetos(planos[i], planos[j], Trace())["Recta común"]
        if ab == 2:
            out["Posición"] = "dos coinciden y el otro los corta en una recta" if iguales else "se cortan los tres en la misma recta"
            out["Recta común"] = recta
        else:
            out["Posición"] = "dos son paralelos y el otro los corta" if paralelos else "se cortan de dos en dos, en rectas paralelas (forman un prisma)"
    elif ab == 1:
        out["Posición"] = "los tres coinciden"
    else:
        out["Posición"] = "dos coinciden y el otro es paralelo" if iguales else "los tres son paralelos"
    out["Rangos"] = f"{a} y {ab}"
    return out | {f"Planos {i + 1} y {j + 1}": c for (i, j), c in parejas.items()}


__all__ = ["posicion"]
