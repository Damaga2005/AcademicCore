# SPDX-License-Identifier: MIT
"""Proceso armonico y fsm binario, en el bloque escindido de ``procesos.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procesos_armonico_fsm.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: proceso_armonico_cuadratura, proceso_fsm_binario.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import probabilidad as P
from academic_core.domain.circuits.mathlab.procesos_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


def proceso_armonico_cuadratura(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Proceso armónico en cuadratura:

    X(t) = Y1 · cos(ω0 t) + Y2 · sin(ω0 t)
    con Y1, Y2 centradas incorreladas de igual varianza σ²:
    - m_X(t) = 0
    - R_X(t1, t2) = σ² · cos(ω0(t1 - t2))
    - Estacionario en sentido amplio (WSS) con potencia R_X(0) = σ²
    """
    from academic_core.domain.circuits.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    sig2 = float(P._positivo(e.get("sigma2", e.get("var", e.get("sigma", 1) ** 2 if "sigma" in e else 1)), "σ²"))
    w0 = float(P.fraccion(e.get("omega0", e.get("w0", 1)), "ω0"))
    t1 = float(P.fraccion(e.get("t1", 0.8), "t1"))
    t2 = float(P.fraccion(e.get("t2", 0.3), "t2"))
    tau = t1 - t2
    r_val = sig2 * math.cos(w0 * tau)
    trace.hipotesis("armonico.hipotesis", f"Y1, Y2 centradas incorreladas con Var(Y1)=Var(Y2)=σ²={sig2:.4g}, Cov(Y1, Y2)=0", "se asume")
    trace.metodo("armonico.media", "m_X(t) = E[Y1]·cos(ω0 t) + E[Y2]·sin(ω0 t) = 0",
                 why="por linealidad de la esperanza y ser Y1, Y2 de media cero")
    trace.metodo("armonico.autocorrelacion",
                 f"R_X(t1, t2) = σ² [cos(ω0 t1)cos(ω0 t2) + sin(ω0 t1)sin(ω0 t2)] = σ²·cos(ω0(t1 − t2)) = {r_val:.6g}",
                 why="identidad trigonométrica cos(a)cos(b) + sin(a)sin(b) = cos(a − b)")
    trace.regla("armonico.wss", f"WSS: media constante 0 y R(t1, t2) depende solo de τ = t1 − t2; potencia media R(0) = σ² = {sig2:.6g}")
    dR_dt1 = -w0 * sig2 * math.sin(w0 * tau)
    dR_dt2 = w0 * sig2 * math.sin(w0 * tau)
    dif_simetria = abs(dR_dt1 + dR_dt2)
    if dif_simetria > 1e-12:
        raise _error("DISCREPANT", "falla la invariancia temporal de R(t1, t2)")
    trace.verificacion("armonico.invarianza_diferencial", f"∂R/∂t1 + ∂R/∂t2 = {dR_dt1:.6g} + ({dR_dt2:.6g}) = 0 (exacto)")
    g = Generador(semilla)
    n_sim = 15000
    prod_acc = 0.0
    sig = math.sqrt(sig2)
    for _ in range(n_sim):
        y1 = sig * P.normal_std(g)
        y2 = sig * P.normal_std(g)
        x1 = y1 * math.cos(w0 * t1) + y2 * math.sin(w0 * t1)
        x2 = y1 * math.cos(w0 * t2) + y2 * math.sin(w0 * t2)
        prod_acc += x1 * x2
    r_sim = prod_acc / n_sim
    if abs(r_sim - r_val) > 0.15 * max(1.0, sig2):
        raise _error("DISCREPANT", f"simulación R_X ≈ {r_sim:.4g} frente a analítico {r_val:.4g}")
    trace.verificacion("armonico.simulacion", f"simulación sembrada ({n_sim} trayectorias): R_X({t1}, {t2}) ≈ {r_sim:.5g}")
    return {
        "media": 0.0,
        "R_tau": f"{sig2:.6g}·cos({w0:.6g}·τ)",
        "R": r_val,
        "potencia": sig2,
        "estacionario": True,
        "R_sim": r_sim,
        "tau": tau,
    }


# ---------------------------------------------------------------------------
# proceso binario con memoria finita (FSM estocástica)
# ---------------------------------------------------------------------------


def proceso_fsm_binario(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Proceso binario de memoria finita Y_n = X_n ⊕ X_{n-1} con X_n ~ Bernoulli(p) i.i.d.:

    - Marginal: P(Y_n = 1) = 2p(1 - p)
    - Autocorrelación adyacente: R_Y(1) = E[Y_n Y_{n-1}] = p(1 - p)
    - Autocovarianza: Cov(Y_n, Y_{n-1}) = p(1 - p)(1 - 2p)²
    - Independencia: Y_n e Y_{n-1} independientes si y solo si p = 1/2
    """
    from academic_core.domain.circuits.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    p = P.fraccion(e.get("p", "1/2"), "p")
    pf = float(p)
    if not (0 <= pf <= 1):
        raise _error("BAD_INPUT", "p debe estar en [0, 1]")
    p1 = 2 * p * (1 - p)
    p0 = 1 - p1
    var_y = p1 * (1 - p1)
    r1 = p * (1 - p)
    cov1 = r1 - p1 * p1
    indep = (p == Fraction(1, 2) or p == 0 or p == 1)
    trace.hipotesis("fsm.bernoulli_iid", f"secuencia X_n ~ Bernoulli(p = {p}) i.i.d.", "se asume")
    trace.metodo("fsm.marginal", f"P(Y_n = 1) = 2p(1 − p) = {p1} ≈ {float(p1):.6g}",
                 why="Y_n = X_n ⊕ X_{n-1} = 1 cuando los dos bits consecutivos difieren: p(1−p) + (1−p)p = 2p(1−p)")
    trace.metodo("fsm.conjunta", f"R_Y(1) = E[Y_n Y_{{n-1}}] = P(Y_n=1, Y_{{n-1}}=1) = p(1 − p) = {r1}",
                 why="condicionando en el símbolo compartido X_{n-1}: P(X_n ≠ x, X_{n-2} ≠ x | X_{n-1}=x) = (1−p)² si x=1, p² si x=0")
    trace.regla("fsm.covarianza", f"Cov(Y_n, Y_{{n-1}}) = p(1 − p)(1 − 2p)² = {cov1} ≈ {float(cov1):.6g}")
    trace.regla("fsm.independencia", f"Y_n e Y_{{n-1}} son independientes si y solo si p = 1/2 (para p = {p}: {'SÍ' if indep else 'NO'} son independientes)",
                why="la covarianza se anula cuando (1 − 2p)² = 0, es decir, p = 1/2")
    sE = sE2 = sR = Fraction(0)
    for xn in (0, 1):
        for xn1 in (0, 1):
            for xn2 in (0, 1):
                prob = (p if xn == 1 else 1 - p) * (p if xn1 == 1 else 1 - p) * (p if xn2 == 1 else 1 - p)
                y_n = xn ^ xn1
                y_n1 = xn1 ^ xn2
                sE += prob * y_n
                sE2 += prob * y_n * y_n
                sR += prob * y_n * y_n1
    if sE != p1 or sR != r1:
        raise _error("DISCREPANT", "la enumeración exacta de los 8 estados discrepa de la fórmula")
    trace.verificacion("fsm.enumeracion8", f"enumeración exacta de los 2³ = 8 estados en ℚ: E[Y] = {sE}, E[Y_n Y_{{n-1}}] = {sR} (exacto)")
    g = Generador(semilla)
    n_sim = 20000
    x_prev2 = 1 if g.uniforme() < pf else 0
    x_prev1 = 1 if g.uniforme() < pf else 0
    s_y = 0
    s_prod = 0
    for _ in range(n_sim):
        x_curr = 1 if g.uniforme() < pf else 0
        y_n = x_curr ^ x_prev1
        y_prev = x_prev1 ^ x_prev2
        s_y += y_n
        s_prod += y_n * y_prev
        x_prev2 = x_prev1
        x_prev1 = x_curr
    sim_mean = s_y / n_sim
    sim_r1 = s_prod / n_sim
    if abs(sim_mean - float(p1)) > 0.03 or abs(sim_r1 - float(r1)) > 0.03:
        raise _error("DISCREPANT", f"simulación FSM media {sim_mean:.4g} frente a {float(p1):.4g}")
    trace.verificacion("fsm.simulacion", f"simulación sembrada ({n_sim} pasos): media Y ≈ {sim_mean:.5g}, R(1) ≈ {sim_r1:.5g}")
    return {
        "p": float(p),
        "P_1": float(p1),
        "P_0": float(p0),
        "media": float(p1),
        "varianza": float(var_y),
        "R_1": float(r1),
        "cov_1": float(cov1),
        "independientes": indep,
        "media_sim": sim_mean,
        "R1_sim": sim_r1,
    }
