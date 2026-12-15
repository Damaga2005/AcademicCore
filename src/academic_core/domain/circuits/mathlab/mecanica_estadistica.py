# SPDX-License-Identifier: MIT
"""Maxwell-boltzmann y planck, en el bloque escindido de ``fisica.py`` (§17).

Spec: MATH_LAB ML-22, §4.19 física auxiliar (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``fisica.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: maxwell_boltzmann, planck_integral, boltzmann_niveles.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.fisica_base import (
    C_LUZ,
    H_P,
    K_B,
    _coinciden,
    _error,
    _f,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def maxwell_boltzmann(m_kg, T, trace: Trace | None = None) -> dict:
    """f(v) Maxwell-Boltzmann: v_p, v_med, v_rms con ∫f = 1 y ⟨v²⟩."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.mb", "momentos gaussianos cerrados; la norma y ⟨v²⟩ por "
                 "cuadratura",
                 why="los tres promedios salen de la gaussiana y la "
                     "cuadratura comprueba que f es densidad (§4.19)")
    m, T = _f(m_kg), _f(T)
    if not (m > 0 and T > 0):
        raise _error("BAD_INPUT", "m, T > 0")
    kT = K_B * T
    vp = math.sqrt(2 * kT / m)
    vm = math.sqrt(8 * kT / (math.pi * m))
    vr = math.sqrt(3 * kT / m)
    f = lambda v: 4 * math.pi * (m / (2 * math.pi * kT)) ** 1.5 * v * v \
        * math.exp(-m * v * v / (2 * kT))
    N, v_max, s, s2 = 4000, 5 * vr, 0.0, 0.0
    for k in range(N):
        v = (k + 0.5) * v_max / N
        fv = f(v)
        s += fv
        s2 += v * v * fv
    s *= v_max / N
    s2 *= v_max / N
    if abs(s - 1) > 1e-4:
        raise _error("DISCREPANT", "f(v) no integra 1")
    if abs(s2 - vr * vr) > 1e-3 * vr * vr:
        raise _error("DISCREPANT", "⟨v²⟩ no da v_rms²")
    trace.verificacion("sen.mb_norma", f"∫f = 1; v_rms = {vr:.6g} m/s")
    return {"v_p": vp, "v_med": vm, "v_rms": vr}


def planck_integral(trace: Trace | None = None) -> dict:
    """∫₀^∞ x³/(eˣ−1)dx = π⁴/15 (numérica frente a exacta)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.planck", "cuadratura con cambio x = t/(1−t) frente a π⁴/15",
                 why="la integral de Planck cierra Stefan-Boltzmann y su valor "
                     "exacto es el control")
    N, s = 6000, 0.0
    for k in range(N):
        t = (k + 0.5) / N
        x = t / (1 - t)
        if x > 50:  # x³·e^{−x} < 1e−19: la cola no aporta
            continue
        s += x ** 3 / (math.exp(x) - 1) / (1 - t) ** 2
    num = s / N
    ex = math.pi ** 4 / 15
    if abs(num - ex) > 1e-4 * ex:
        raise _error("DISCREPANT", "la cuadratura no da π⁴/15")
    trace.verificacion("sen.planck_pi", f"∫ = {num:.6g} = π⁴/15")
    sigma = 2 * math.pi ** 5 * K_B ** 4 / (15 * C_LUZ ** 2 * H_P ** 3)
    return {"integral": num, "exacta": ex, "sigma": sigma}


def boltzmann_niveles(N_total, dE_eV, T, trace: Trace | None = None) -> dict:
    """Dos niveles separados ΔE: N_exc = N·e^{−x}/(1+e^{−x}), x = ΔE/kT."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.boltzmann", "pesos e^{−E/kT} normalizados a N total",
                 why="el factor de Boltzmann con dos niveles cierra exacto, "
                     "sin integral")
    N, dE, T = _f(N_total), _f(dE_eV), _f(T)
    if not (N > 0 and dE > 0 and T > 0):
        raise _error("BAD_INPUT", "N, ΔE, T > 0")
    x = dE * 1.602176634e-19 / (K_B * T)
    Nexc = N * math.exp(-x) / (1 + math.exp(-x))
    # segundo camino: el cociente de poblaciones es el factor de Boltzmann
    _coinciden("N₁/N₀ = e^(−ΔE/kT)", Nexc / (N - Nexc), math.exp(-x))
    trace.verificacion("sen.boltzmann_suma",
                       f"N₀ + N₁ = {N - Nexc:.4g} + {Nexc:.4g} = N")
    return {"N_exc": Nexc, "N_base": N - Nexc, "x": x}
