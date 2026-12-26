# SPDX-License-Identifier: MIT
"""Qué es una matriz cuadrada de números: simétrica, antisimétrica, ortogonal, idempotente, invertible y, si es simétrica, si es definida positiva o negativa. Todo con fracciones; los signos salen del polinomio característico (regla de Descartes, exacta cuando todas las raíces son reales)."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import autovalores_exactos

Matriz = list[list[Fraction]]


def _por(a: Matriz, b: Matriz) -> Matriz:
    return [[sum((x * y for x, y in zip(f, c, strict=True)), Fraction(0)) for c in zip(*b, strict=True)] for f in a]


def signo(a: Matriz) -> str:
    """La clase de xᵀ·A·x, con A simétrica."""
    p = autovalores_exactos.polinomio_caracteristico(a)
    # raíces positivas = cambios de signo de p(x); negativas, los de p(−x)
    def cambios(c: list[Fraction]) -> int:
        v = [x for x in c if x]
        return sum((x > 0) != (y > 0) for x, y in zip(v, v[1:], strict=False))
    mas, menos = cambios(p), cambios([c * (-1) ** i for i, c in enumerate(p)])
    n = len(a)
    if mas == n:
        return "definida positiva"
    if menos == n:
        return "definida negativa"
    if mas and menos:
        return "indefinida"
    return "semidefinida positiva" if mas else "semidefinida negativa" if menos else "nula"


PIDE = {"simetrica": "Simétrica", "antisimetrica": "Antisimétrica", "ortogonal": "Ortogonal", "idempotente": "Idempotente (A² = A)", "invertible": "Invertible", "definida": "Forma cuadrática"}


def propiedades(a: Matriz, pide: str = "") -> dict[str, str]:
    """``pide``: la que se ha preguntado, que sale la primera."""
    n = len(a)
    t = [list(f) for f in zip(*a, strict=True)]
    identidad = [[Fraction(i == j) for j in range(n)] for i in range(n)]
    det = autovalores_exactos._det_frac(a)
    simetrica = a == t

    def si(b: bool) -> str:
        return "sí" if b else "no"
    out = {"Simétrica": si(simetrica), "Antisimétrica": si(a == [[-x for x in f] for f in t]), "Ortogonal": si(_por(t, a) == identidad), "Idempotente (A² = A)": si(_por(a, a) == a), "Invertible": si(det != 0) + f" (determinante {det})"}
    if simetrica:
        out["Forma cuadrática"] = signo(a)
    elif pide == "definida":
        out["Forma cuadrática"] = signo([[(x + y) / 2 for x, y in zip(f, g, strict=True)] for f, g in zip(a, t, strict=True)]) + ", mirando (A + Aᵀ)/2 porque A no es simétrica"
    primera = PIDE.get(pide)
    return {primera: out[primera], **out} if primera else out


__all__ = ["PIDE", "propiedades", "signo"]
