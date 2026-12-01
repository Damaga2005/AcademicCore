# SPDX-License-Identifier: MIT
"""CI-AN-36: error del balance armónico de ``amplitud_wien_diodos`` (src) frente al ciclo límite
exacto con op-amp de GBW finito.

El ciclo exacto (``ciclo_limite_wien``) vive en ``tests/oraculos/ciclo_limite_opamp.py``: desde
CI-16 D10 no forma parte del producto (usa numpy). Aquí solo se usa como **referencia** para
comprobar que el balance armónico de op-amp ideal del producto es el límite GBW → ∞ del modelo.

La referencia se valida antes contra un **transitorio** largo con ``scipy.solve_ivp`` (Radau,
rtol 1e-9) desde 1 mV, con **otras variables de estado** (``v_o`` en lugar de ``v_d``; la tensión
de los diodos se obtiene de ``v_o`` invirtiendo una tabla PCHIP de la forma explícita). La amplitud
del fundamental de ``v_o``, el pico y el periodo se miden en los 20 últimos periodos. Tolerancia
fijada antes de comparar: 1e-3 relativa.

2026-12-01: se borraron las pruebas que solo validaban el oráculo (slew, A0, Vsat, desfase,
entradas inválidas…), porque no comprueban código del producto.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import PchipInterpolator

from oraculos.ciclo_limite_opamp import ciclo_limite_wien

IS, NVT = 1e-14, 0.025852


def tabla(Rg, Rf1, Rf2):
    vd = np.linspace(0, 1.0, 100001)
    i = vd / Rf2 + 2 * IS * np.sinh(vd / NVT)
    q = i * (Rg + Rf1) + vd
    sim = lambda a: np.concatenate([-a[:0:-1], a])
    return PchipInterpolator(sim(q), sim(vd)), (lambda d: d / Rf2 + 2 * IS * math.sinh(d / NVT))


def opamp(wt):
    """Polo dominante ideal: dv_o/dt = ω_t·(v₊ − v₋)."""
    return lambda vdif, _vo: wt * vdif


def medir(sol, T, n_fin=20, total=None, k=None):
    t = np.linspace(total - n_fin * T, total, 20000, endpoint=False)
    v = sol.sol(t)[k]
    c = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    tc = t[c] - v[c] * (t[c + 1] - t[c]) / (v[c + 1] - v[c])
    Tm = (tc[-1] - tc[0]) / (len(tc) - 1)
    # proyección sobre un número ENTERO de periodos medidos (entre el primer y el último cruce):
    # una ventana de periodos nominales sesga el fundamental cuando el periodo real difiere
    tt = np.linspace(tc[0], tc[-1], 40001)
    vv = sol.sol(tt)[k]
    ph = 2 * np.pi * (tt - tc[0]) / Tm
    a = np.trapezoid(vv * np.sin(ph), tt) * 2 / (tc[-1] - tc[0])
    b = np.trapezoid(vv * np.cos(ph), tt) * 2 / (tc[-1] - tc[0])
    return np.hypot(a, b), np.max(np.abs(v)), Tm


def wien_transitorio(R, C, Rg, Rf1, Rf2, gbw, periodos=300):
    inv, i_de = tabla(Rg, Rf1, Rf2)
    ritmo = opamp(2 * np.pi * gbw)

    def f(_t, x):
        u1, vp, vo = x
        vm = i_de(float(inv(vo))) * Rg
        ic = (vo - u1 - vp) / R
        return [ic / C, (ic - vp / R) / C, ritmo(vp - vm, vo)]
    T = 2 * np.pi * R * C
    tot = periodos * T
    sol = solve_ivp(f, (0, tot), [0, 1e-3, 0], method="Radau", rtol=1e-9, atol=1e-12,
                    max_step=T / 200, dense_output=True)
    assert sol.success, sol.message                     # el oráculo no puede fallar en silencio
    return medir(sol, T, total=tot, k=2)


W = ("10000", "16e-9", "10000", "15000", "10000")


def test_wien_contra_transitorio_scipy():
    """Valida la referencia (el ciclo exacto del oráculo) en el caso GBW = 1 MHz."""
    r = ciclo_limite_wien(*W, gbw="1e6")
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    A, pico, T = wien_transitorio(*map(float, W), 1e6)
    assert abs(A / r["A_fund"] - 1) < 1e-3, (A, r["A_fund"])
    assert abs(pico / r["Vout_pico"] - 1) < 1e-3, (pico, r["Vout_pico"])
    assert abs(T / r["T"] - 1) < 1e-3, (T, r["T"])


def test_el_gbw_mayor_se_acerca_al_ideal():
    from academic_core.domain.circuits.circuits.wien_amplitud import amplitud_wien_diodos
    ideal = float(amplitud_wien_diodos(*W)["Vout_fundamental"])
    d = [abs(ciclo_limite_wien(*W, gbw=g)["A_fund"] - ideal) for g in ("2e5", "1e6", "3e6")]
    assert d[0] > d[1] > d[2], d
