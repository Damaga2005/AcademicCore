# SPDX-License-Identifier: MIT
"""Dielectricos y capacitancias, en el bloque escindido de ``campos.py``.

Spec: MATH_LAB ML-16 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``campos_capacitancia.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: diel_plano, c_plano, c_esferico, c_cilindrico, c_serie.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.campos_base import (
    EPS0,
    _coinciden,
    _error,
    _f,
    _simpson,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def diel_plano(Q, A, capas: list, trace: Trace | None = None) -> dict:
    """Plano con dieléctricos en serie: D uniforme, Eᵢ, Pᵢ, σ_ligadas, V(x), C.

    ``capas``: [{"d", "eps_r"}] desde x = 0. D = −Q/A·x̂ (placa +Q en x = 0).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.diel_plano",
                 "∮D·dS = q_libre da D; Eᵢ = D/εᵢ; Pᵢ por definición; "
                 "σ_b = P·n̂ en cada interfaz; V por −∫E·dx",
                 why="D solo ve la carga libre y cada interfaz aporta su "
                     "ligada: el procedimiento de §4.18 con dieléctricos")
    Q, A = _f(Q), _f(A)
    if not (A > 0 and capas):
        raise _error("BAD_INPUT", "A > 0 y al menos una capa")
    D = Q / A  # de +Q (x = 0) a −Q: apunta +x̂
    E, P, xs, sig = [], [], [0.0], []
    for c in capas:
        d, e = _f(c.get("d", 1)), _f(c.get("eps_r", 1))
        if not (d > 0 and e > 0):
            raise _error("BAD_INPUT", "d, εᵣ > 0 en cada capa")
        Ei = D / (EPS0 * e)
        Pi = EPS0 * (e - 1) * Ei
        E.append(Ei)
        P.append(Pi)
        xs.append(xs[-1] + d)
    # ligadas σ_b = P·n̂ (n̂ sale del dieléctrico): −P₁ | P₁−P₂ | … | +P_n
    sig.append(-P[0])
    for i in range(1, len(P)):
        sig.append(P[i - 1] - P[i])
    sig.append(P[-1])
    V = -sum(Ei * _f(c.get("d", 1)) for Ei, c in zip(E, capas))
    C = Q / abs(V) if V != 0 else float("inf")
    # segundo camino: serie de planos Cᵢ = εᵢA/dᵢ
    Cs = [EPS0 * _f(c.get("eps_r", 1)) * A / _f(c.get("d", 1)) for c in capas]
    C2 = 1 / sum(1 / c for c in Cs)
    if abs(C2 - C) > 1e-9 * C:
        raise _error("DISCREPANT", "C por V y por serie difieren")
    trace.verificacion("sen.diel_serie", f"C = {C:.6g} F por los dos caminos")
    return {"D": D, "E": E, "P": P, "sigma_b": sig, "V": V, "C": C}


def c_plano(eps_r, A, d, trace: Trace | None = None) -> dict:
    """C = εA/d con energía por Q²/2C y por ½CV²."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.cond_plano", "Gauss con D por la simetría plana → V → C",
                 why="D solo depende de la carga libre y V sale integrando E")
    e, A, d = _f(eps_r), _f(A), _f(d)
    if not (e > 0 and A > 0 and d > 0):
        raise _error("BAD_INPUT", "ε, A, d > 0")
    C = e * EPS0 * A / d
    Q = 1e-9
    W1, W2 = Q * Q / (2 * C), C * (Q / C) ** 2 / 2
    if abs(W1 - W2) > 1e-15 * W1:
        raise _error("DISCREPANT", "Q²/2C y ½CV² difieren")
    trace.verificacion("sen.cond_energia", f"C = {C:.6g} F por los dos caminos")
    return {"C": C}


def c_esferico(eps_r, R1, R2, trace: Trace | None = None) -> dict:
    """C = 4πε/(1/R₁ − 1/R₂); con R₂ infinita, esfera aislada 4πεR₁."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.cond_esferico", "Gauss esférico con D → V entre esferas",
                 why="igual que el plano pero con 1/r²")
    e = _f(eps_r)
    R1 = _f(R1)
    if isinstance(R2, str) and R2.strip().lower() in ("oo", "inf", "infinito"):
        if not (e > 0 and R1 > 0):
            raise _error("BAD_INPUT", "ε > 0 y R₁ > 0")
        C = 4 * math.pi * e * EPS0 * R1
        trace.verificacion("sen.cond_aislada", f"C = 4πεR₁ = {C:.6g} F")
        return {"C": C}
    R2 = _f(R2)
    if not (e > 0 and 0 < R1 < R2):
        raise _error("BAD_INPUT", "0 < R₁ < R₂ y ε > 0")
    C = 4 * math.pi * e * EPS0 / (1 / R1 - 1 / R2)
    # segundo camino: con Q = 1, V = ∫E·dr y C = 1/V
    V = _simpson(lambda r: 1 / (4 * math.pi * e * EPS0 * r * r), R1, R2)
    _coinciden("condensador esférico", C, 1 / V)
    trace.verificacion("sen.cond_limite",
                       f"C = {C:.6g} F; R₂ → ∞ da 4πεR₁ = {4 * math.pi * e * EPS0 * R1:.6g}")
    return {"C": C}


def c_cilindrico(eps_r, L, R1, R2, trace: Trace | None = None) -> dict:
    """C = 2πεL/ln(R₂/R₁)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.cond_cilindrico", "Gauss coaxial con D → V logarítmica",
                 why="el cilindro infinito da el logaritmo; bordes despreciados")
    e, L, R1, R2 = _f(eps_r), _f(L), _f(R1), _f(R2)
    if not (e > 0 and L > 0 and 0 < R1 < R2):
        raise _error("BAD_INPUT", "L > 0 y 0 < R₁ < R₂")
    C = 2 * math.pi * e * EPS0 * L / math.log(R2 / R1)
    # segundo camino: con Q = 1, V = ∫E·dr y C = 1/V
    V = _simpson(lambda r: 1 / (2 * math.pi * e * EPS0 * L * r), R1, R2)
    _coinciden("condensador cilíndrico", C, 1 / V)
    trace.verificacion("sen.cond_unidades", f"C = {C:.6g} F ([ε]·m = F)")
    return {"C": C}


def c_serie(caps: list, trace: Trace | None = None) -> dict:
    """Capas en serie (dieléctrico por capas): 1/C = Σdᵢ/εᵢA."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.cond_serie", "continuidad de D normal: las inversas suman",
                 why="en serie manda la capa peor: la fórmula lo muestra")
    cs = [_f(c) for c in caps]
    if not all(c > 0 for c in cs) or not cs:
        raise _error("BAD_INPUT", "capacidades positivas")
    C = 1 / sum(1 / c for c in cs)
    if C > min(cs):
        raise _error("DISCREPANT", "la serie supera a la menor")
    trace.verificacion("sen.cond_serie_cota", f"C = {C:.6g} F ≤ mín")
    return {"C": C}
