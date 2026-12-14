# SPDX-License-Identifier: MIT
"""Proyecciones y complemento ortogonal, en el bloque escindido de ``espacios.py``.

Spec: MATH_LAB ML-3 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``espacios_proyecciones.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: proyeccion, proyeccion_complementaria, complemento_ortogonal, distancia.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.espacios_base import (
    _K,
    _a_matriz,
    _error,
    _fracs,
)
from academic_core.domain.circuits.mathlab.espacios_bases import rango_de
from academic_core.domain.circuits.mathlab.trace import Trace


def proyeccion(v, H, trace: Trace | None = None, G=None):
    """Proyección ortogonal sobre ⟨H⟩ (Gram-Schmidt dentro con métrica G), resto y ‖resto‖²_G."""
    from academic_core.domain.circuits.mathlab import gram_schmidt_proyectores

    if isinstance(trace, (list, tuple)):
        G, trace = trace, G
    trace = trace if trace is not None else Trace()
    v = [Fraction(str(x)) for x in v]
    H = _fracs(H)
    dim = len(v)
    if len(H[0]) != dim:
        raise _error("BAD_INPUT", "el vector y el subespacio no conviven")

    if G is not None:
        G = _fracs(G)
        if len(G) != dim or any(len(f) != dim for f in G):
            raise _error("BAD_INPUT", f"la matriz de Gram debe ser {dim}×{dim}")
        gram_schmidt_proyectores.criterio_sylvester(G, trace)

    def dot(a, b):
        if G is None:
            return sum(x * y for x, y in zip(a, b))
        return sum(a[i] * G[i][j] * b[j] for i in range(dim) for j in range(dim))

    try:
        orto = gram_schmidt_proyectores.gram_schmidt([[Fraction(x) for x in u] for u in H], G=G, trace=trace)
    except Exception as exc:
        raise _error("DEPENDENT", f"la base no es libre ({exc})") from None

    proy = [Fraction(0)] * dim
    for u in orto:
        num = dot(v, u)
        den = dot(u, u)
        proy = [proy[i] + num * u[i] / den for i in range(dim)]
    comp = [v[i] - proy[i] for i in range(dim)]
    d2 = dot(comp, comp)
    trace.regla("espacios.proyeccion", "pr = Σ(⟨v,uᵢ⟩_G/⟨uᵢ,uᵢ⟩_G)·uᵢ con base ortogonal",
                why="Gram-Schmidt dentro: con base ortogonal respecto a G cada coeficiente va solo")
    for u in orto:
        if dot(comp, u) != 0:
            raise _error("INTERNAL", "el resto no es ortogonal al subespacio")
    if [proy[i] + comp[i] for i in range(dim)] != v:
        raise _error("INTERNAL", "pr + resto ≠ v")
    trace.verificacion("espacios.proy_orto", "resto ⊥ cada uᵢ y pr + resto = v")
    return proy, comp, d2


def proyeccion_complementaria(v, n, trace: Trace | None = None, G=None) -> list[Fraction]:
    """Proyección ortogonal sobre el hiperplano n^⊥ bajo métrica G:
    π_{n^⊥}(v) = v - (⟨v, n⟩_G / ⟨n, n⟩_G) * n.
    Vía complementaria dual cuando dim(S^⊥) = 1."""
    from academic_core.domain.circuits.mathlab import gram_schmidt_proyectores

    if isinstance(trace, (list, tuple)):
        G, trace = trace, G
    trace = trace if trace is not None else Trace()
    v = [Fraction(str(x)) for x in v]
    n = [Fraction(str(x)) for x in n]
    dim = len(v)
    if len(n) != dim:
        raise _error("BAD_INPUT", "el vector y la normal no conviven")

    if G is not None:
        G = _fracs(G)
        gram_schmidt_proyectores.criterio_sylvester(G, trace)

    def dot(a, b):
        if G is None:
            return sum(x * y for x, y in zip(a, b))
        return sum(a[i] * G[i][j] * b[j] for i in range(dim) for j in range(dim))

    num = dot(v, n)
    den = dot(n, n)
    if den == 0:
        raise _error("BAD_INPUT", "el vector normal tiene norma cero")

    proy = [v[i] - (num * n[i] / den) for i in range(dim)]
    trace.regla("espacios.proyeccion_complementaria", "π_{n^⊥}(v) = v − (⟨v,n⟩_G/⟨n,n⟩_G)·n",
                why="Vía dual: proyección directa sobre el vector normal de S^⊥")
    if dot(proy, n) != 0:
        raise _error("INTERNAL", "la proyección no está contenida en el hiperplano n^⊥")
    trace.verificacion("espacios.proy_comp_sub", "⟨π_{n^⊥}(v), n⟩_G = 0 comprobado")
    return proy


def complemento_ortogonal(H, trace: Trace | None = None) -> list[list[Fraction]]:
    """H⊥ como núcleo de la matriz por filas, con dims que suman el ambiente."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    H = _fracs(H)
    n = len(H[0])
    base = [[Fraction(x) for x in u] for u in L.nucleo(_a_matriz(H), _K(), trace)]
    if len(base) + rango_de(H) != n:
        raise _error("INTERNAL", "dim H + dim H⊥ ≠ ambiente")
    for u in base:
        for h in H:
            if sum(u[i] * h[i] for i in range(n)) != 0:
                raise _error("INTERNAL", "H⊥ no es ortogonal a H")
    trace.regla("espacios.ortogonal", f"dim H⊥ = {len(base)}",
                why="x ⊥ cada generador: sistema homogéneo exacto")
    trace.verificacion("espacios.orto_sub", "ortogonalidad y dimensiones comprobadas")
    return base


def distancia(v, H, trace: Trace | None = None, G=None):
    """Resto ortogonal y distancia al cuadrado a ⟨H⟩ con métrica G."""
    if isinstance(trace, (list, tuple)):
        G, trace = trace, G
    trace = trace if trace is not None else Trace()
    _, comp, d2 = proyeccion(v, H, trace=trace, G=G)
    trace.regla("espacios.distancia", f"d² = {d2}",
                why="la distancia al subespacio es la norma del resto ortogonal")
    return comp, d2
