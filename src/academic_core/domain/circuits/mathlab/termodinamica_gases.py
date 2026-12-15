# SPDX-License-Identifier: MIT
"""Gases ideales, ciclos y mezclas, en el bloque escindido de ``fisica.py`` (§17).

Spec: MATH_LAB ML-22, §4.19 física auxiliar (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``fisica.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: gas_proceso, gas_ciclo, gas_mezcla, muelle_gas, conduccion.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.fisica_base import (
    R_GAS,
    _coinciden,
    _error,
    _f,
)
from academic_core.domain.circuits.mathlab.trace import Trace

# ---------------------------------------------------------------------------
# gas ideal (opcional D10)
# ---------------------------------------------------------------------------

def gas_proceso(d: dict, trace: Trace | None = None) -> dict:
    """p(V) lineal/parabólica o pV = cte: W = −∫p dV, ΔU, Q, T_max, ΔS.

    W = trabajo sobre el gas; Q = ΔU − W. ΔS por la fórmula y por ∫dQ/T.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gas",
                 "integral 1D de p(V) para W; T por pV = nRT en los extremos; "
                 "T_max derivando pV; ΔS cerrada frente a ∫dQ_rev/T",
                 why="el gas ideal es una aplicación de la integral 1D con la "
                     "ecuación de estado como puente (§4.19, opcional D10)")
    tipo = d.get("tipo", "lineal")
    n = _f(d.get("n", 1))
    Cv = _f(d.get("Cv", 20.785))
    V1, V2 = _f(d.get("V1", 1)), _f(d.get("V2", 2))
    if not (n > 0 and V1 > 0 and V2 > 0):
        raise _error("BAD_INPUT", "n, V > 0")
    if tipo != "isocoro" and V1 == V2:
        raise _error("BAD_INPUT", "V₁ ≠ V₂ (salvo isocoro)")
    if tipo == "lineal":
        p0, p1 = _f(d.get("p0", 1e5)), _f(d.get("p1", 2e5))
        p = lambda V: p0 + (p1 - p0) * (V - V1) / (V2 - V1)
        W = -((p0 + p1) / 2 * (V2 - V1))
        T = lambda V: p(V) * V / (n * R_GAS)
        # T_max: d(pV)/dV = 0 (lineal en V salvo el producto: cuadrática)
        A2 = (p1 - p0) / (V2 - V1)
        B1 = p0 - A2 * V1
        Vc = -B1 / (2 * A2) if A2 != 0 else None
        cand = [V for V in (V1, V2, Vc) if V is not None and min(V1, V2) <= V <= max(V1, V2)]
        Vm = max(cand, key=T)
        Tmax = T(Vm)
    elif tipo == "parabolico":
        a2, b1, c0 = _f(d.get("a2", 0)), _f(d.get("b1", 0)), _f(d.get("c0", 1e5))
        p = lambda V: a2 * V * V + b1 * V + c0
        W = -sum(co * (V2 ** (k + 1) - V1 ** (k + 1)) / (k + 1)
                 for k, co in enumerate((c0, b1, a2)))
        T = lambda V: p(V) * V / (n * R_GAS)
        import math as _m
        disc = (2 * b1) ** 2 - 12 * a2 * c0
        cand = [V1, V2] + ([(-2 * b1 + _m.sqrt(disc)) / (6 * a2),
                            (-2 * b1 - _m.sqrt(disc)) / (6 * a2)]
                           if a2 != 0 and disc >= 0 else [])
        cand = [V for V in cand if min(V1, V2) <= V <= max(V1, V2)]
        Vm = max(cand, key=T)
        Tmax = T(Vm)
    elif tipo == "isotermo":
        T0 = _f(d.get("T", 300))
        p = lambda V: n * R_GAS * T0 / V
        W = -n * R_GAS * T0 * math.log(V2 / V1)
        T = lambda V: T0
        Vm, Tmax = (V1 + V2) / 2, T0
    elif tipo == "adiabatico":
        gamma = _f(d.get("gamma", 1.4))
        if not gamma > 1:
            raise _error("BAD_INPUT", "γ > 1")
        T1 = _f(d.get("T1", 300))
        # pV^γ = cte: T₂ = T₁(V₁/V₂)^{γ−1}; W = −(p₂V₂−p₁V₁)/(γ−1)
        T2 = T1 * (V1 / V2) ** (gamma - 1)
        p1 = n * R_GAS * T1 / V1
        p2 = n * R_GAS * T2 / V2
        p = lambda V: p1 * (V1 / V) ** gamma
        W = -((p2 * V2 - p1 * V1) / (gamma - 1))
        T = lambda V: T1 * (V1 / V) ** (gamma - 1)
        Vm = V1 if V2 > V1 else V2  # expansión: T_max al inicio y viceversa
        Tmax = T(Vm)
    elif tipo == "isocoro":
        # V constante (V2 se ignora): W = 0, ΔU = nCv(T₂−T₁), ΔS en dos mitades
        T1, T2 = _f(d.get("T1", 300)), _f(d.get("T2", 400))
        if not (T1 > 0 and T2 > 0):
            raise _error("BAD_INPUT", "T en kelvin > 0")
        p = lambda V_: n * R_GAS * T1 / V1
        W = 0.0
        T = lambda V_: T1
        Vm, Tmax = V1, max(T1, T2)
        Tm = (T1 + T2) / 2
        dU = n * Cv * (T2 - T1)
        Q = dU
        dS = n * Cv * math.log(Tm / T1) + n * Cv * math.log(T2 / Tm)
        trace.verificacion("sen.gas_entropia",
                           f"ΔS = {dS:.6g} J/K en dos mitades (V cte.)")
        return {"W": W, "dU": dU, "Q": Q, "Tmax": Tmax, "V_Tmax": Vm,
                "dS": dS, "T1": T1, "T2": T2}
    T1, T2 = T(V1), T(V2)
    dU = n * Cv * (T2 - T1)
    Q = dU - W
    dS = n * Cv * math.log(T2 / T1) + n * R_GAS * math.log(V2 / V1)
    # segundo camino: ∫dQ_rev/T por tramos (dQ = nCv·dT + p·dV)
    N, s = 2000, 0.0
    for k in range(N):
        Va = V1 + (V2 - V1) * k / N
        Vb = V1 + (V2 - V1) * (k + 1) / N
        Tm = (T(Va) + T(Vb)) / 2
        s += (n * Cv * (T(Vb) - T(Va)) + p((Va + Vb) / 2) * (Vb - Va)) / Tm
    if abs(s - dS) > 1e-6 * max(1.0, abs(dS)):
        raise _error("DISCREPANT", "ΔS cerrada frente a ∫dQ/T difieren")
    trace.verificacion("sen.gas_entropia", f"ΔS = {dS:.6g} J/K por los dos caminos")
    return {"W": W, "dU": dU, "Q": Q, "Tmax": Tmax, "V_Tmax": Vm,
            "dS": dS, "T1": T1, "T2": T2}


def gas_ciclo(vertices: list, n=1.0, Cv=20.785, trace: Trace | None = None) -> dict:
    """Ciclo A→B→C→…: W_neto = −∮p dV, η = W/Q_in, ΣQ = ΣW (Clausius)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gas_ciclo", "cada tramo lineal exacto (trapecio); el "
                 "calor por tramo sale de ΔU − W; el rendimiento del cociente",
                 why="el ciclo es una poligonal en p–V: cada lado integra "
                     "exacto y la clausura la comprueba Clausius (§4.19)")
    n, Cv = _f(n), _f(Cv)
    pts = [(_f(p), _f(V)) for p, V in vertices]
    if len(pts) < 3 or pts[0] != pts[-1]:
        raise _error("BAD_INPUT", "el ciclo se cierra con ≥ 3 vértices")
    W = Q = Qin = 0.0
    for (p1, V1), (p2, V2) in zip(pts, pts[1:]):
        w = -((p1 + p2) / 2 * (V2 - V1))
        T1, T2 = p1 * V1 / (n * R_GAS), p2 * V2 / (n * R_GAS)
        du = n * Cv * (T2 - T1)
        q = du - w
        W += w
        Q += q
        Qin += max(q, 0.0)
    if abs(Q + W) > 1e-9 * max(1.0, abs(W)):
        raise _error("DISCREPANT", "ΣQ + ΣW ≠ 0 en el ciclo (W sobre el gas)")
    eta = -W / Qin if Qin > 0 else 0.0
    trace.verificacion("sen.gas_clausius", f"W = {W:.6g} J; η = {eta:.6g}")
    return {"W": W, "eta": eta, "Qin": Qin}


def gas_mezcla(gases: list, trace: Trace | None = None) -> dict:
    """Equilibrio térmico de gases ideales: T_eq = ΣnᵢCvᵢTᵢ/ΣnᵢCvᵢ.

    Cada gas: {"n", "Cv", "T"}. Sin trabajo ni calor con el exterior.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gas_mezcla", "energía interna aditiva: ΣnᵢCvᵢ(T_eq − Tᵢ) = 0",
                 why="a volumen total fijo y aislado, la energía se conserva y "
                     "la T común la fija el promedio ponderado")
    num, den = 0.0, 0.0
    for g in gases:
        n, Cv, T = _f(g.get("n", 1)), _f(g.get("Cv", 20.785)), _f(g.get("T", 300))
        if not (n > 0 and Cv > 0 and T > 0):
            raise _error("BAD_INPUT", "n, Cv, T > 0 en cada gas")
        num += n * Cv * T
        den += n * Cv
    if den == 0:
        raise _error("BAD_INPUT", "faltan los gases de la mezcla")
    Teq = num / den
    balance = sum(_f(g.get("n", 1)) * _f(g.get("Cv", 20.785)) * (Teq - _f(g.get("T", 300)))
                  for g in gases)
    if abs(balance) > 1e-9 * num:
        raise _error("DISCREPANT", f"ΣnCv(T_eq − T) = {balance:.3g} ≠ 0")
    trace.verificacion("sen.gas_mezcla_energia",
                       f"ΣnCv(T_eq−T) = {sum(_f(g.get('n',1))*_f(g.get('Cv',20.785))*(Teq-_f(g.get('T',300))) for g in gases):.3g} ≈ 0")
    return {"Teq": Teq}


def muelle_gas(h, gamma=1.0, trace: Trace | None = None) -> dict:
    """Pistón sobre gas (P₀ = mg/A): muelle con ω = √(γg/h).

    γ = 1 isotermo, 1.4 adiabático: k = γP₀A²/V con V = Ah.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.muelle_gas", "pV^γ = cte linealizado: k = γP₀A/h con "
                 "P₀ = mg/A y la m se cancela",
                 why="el gas cerca del equilibrio es un muelle lineal y su ω "
                     "no depende de m ni de A (§4.19, ejercicios)")
    h, gamma = _f(h), _f(gamma)
    if not (h > 0 and gamma >= 1):
        raise _error("BAD_INPUT", "h > 0 y γ ≥ 1")
    w = math.sqrt(gamma * 9.81 / h)
    # segundo camino: rigidez −dF/dh de F/m = g·(h₀/h)^γ − g, derivada numérica en h₀
    def F(x):
        return 9.81 * (h / x) ** gamma - 9.81

    dh = 1e-6 * h
    _coinciden("ω² = k/m", w * w, -(F(h + dh) - F(h - dh)) / (2 * dh), 1e-6)
    trace.verificacion("sen.muelle_unidades",
                       f"ω = {w:.6g} rad/s ([g/h] = 1/s²)")
    return {"omega": w}


# ---------------------------------------------------------------------------
# órbitas y Kepler (D12, G)
# ---------------------------------------------------------------------------


def conduccion(kappa, S, dT, L, trace: Trace | None = None) -> dict:
    """Fourier: I = κ·S·ΔT/L (una losa; en serie se suman L/κS)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.conduccion", "Fourier estacionario 1D: I = κS·ΔT/L",
                 why="régimen estacionario sin fuentes: el flujo es uniforme")
    k, S, dT, L = _f(kappa), _f(S), _f(dT), _f(L)
    if not all(v > 0 for v in (k, S, L)):
        raise _error("BAD_INPUT", "κ, S, L > 0")
    I = k * S * dT / L
    # segundo camino: resistencias térmicas en serie (la barra en 10 tramos)
    _coinciden("ley de Fourier", I, dT / sum((L / 10) / (k * S) for _ in range(10)))
    trace.verificacion("sen.conduccion_unidades",
                       f"[κS/L] = W/K; I = {I:.6g} W")
    return {"I": I, "R_termica": L / (k * S)}
