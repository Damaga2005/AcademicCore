# SPDX-License-Identifier: MIT
"""CI-AN-36/37: saturación del op-amp como recorte dentro del balance armónico (``saturacion="recorta"``).

Oráculos independientes:

* **Función descriptiva clásica de la saturación** de un amplificador lineal de ganancia K
  recortado a ±V_sat (``N = (2K/π)·[asin a + a·√(1 − a²)]``, ``a = V_sat/(K·A)``), resuelta con
  ``mp.findroot``. Para usarla, Rf2 = 1 mΩ deja los diodos en cortocircuito (su efecto relativo
  es < 1e-7).
* **mp.quad** de ``min(g(A sin θ), V_sat)`` con g en forma explícita, partido en el ángulo de corte
  que encuentra ``findroot`` (no el de la bisección del módulo).
* **Simulación** de la EDO del puente de Wien con la salida recortada (``np.clip`` sobre la g
  explícita interpolada) integrada con ``solve_ivp`` (Radau) hasta el régimen: error relativo de
  la amplitud del fundamental de v+ menor que la THD de la salida (criterio de CI-AN-36).

Modelo: el op-amp satura instantáneamente y sin retardo de recuperación; el recorte es simétrico.
"""

from __future__ import annotations

from decimal import Decimal

import mpmath as mp
import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.interpolate import PchipInterpolator

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.wien_amplitud import amplitud_desfase_diodos, amplitud_wien_diodos

mp.mp.dps = 40
IS, NVT = mp.mpf("1e-14"), mp.mpf("0.025852")


def df_saturacion(K, vs, objetivo):
    """Amplitud de entrada con N(A) = objetivo para la ganancia lineal K recortada a vs."""
    f = lambda a: 2 * K / mp.pi * (mp.asin(a) + a * mp.sqrt(1 - a * a)) - objetivo
    a = mp.findroot(f, (mp.mpf("1e-6"), 1 - mp.mpf("1e-30")), solver="anderson")
    return vs / (K * a)


@pytest.mark.parametrize("rf1,vs", [("25000", "5"), ("40000", "12"), ("20500", "2")])
def test_wien_solo_saturacion_contra_df_clasica(rf1, vs):
    r = amplitud_wien_diodos("10000", "16e-9", "10000", rf1, "1e-3", vsat=vs, saturacion="recorta")
    assert r["satura"] and all(v[1] for v in r["verificacion"]), r["verificacion"]
    K = 1 + mp.mpf(rf1) / 10000
    A = df_saturacion(K, mp.mpf(vs), 3)
    assert abs(mp.mpf(str(r["A_vmas"])) / A - 1) < mp.mpf("1e-6"), (r["A_vmas"], A)
    assert r["Vout_pico"] == Decimal(vs)


def test_desfase_solo_saturacion_contra_df_clasica():
    r = amplitud_desfase_diodos("10000", "10e-9", "10000", "350000", "1e-3", vsat="10", saturacion="recorta")
    assert r["satura"] and all(v[1] for v in r["verificacion"])
    A = df_saturacion(mp.mpf(35), mp.mpf(10), 29)
    assert abs(mp.mpf(str(r["A_entrada"])) / A - 1) < mp.mpf("1e-6")


def g_mp(v, rg, rf1, rf2):
    i = v / rg
    if i == 0:
        return mp.mpf(0)
    d = mp.findroot(lambda d: d / rf2 + 2 * IS * mp.sinh(d / NVT) - i,
                    mp.sign(i) * min(abs(i) * rf2, NVT * mp.log(abs(i) / (2 * IS) + 1)))
    return v + i * rf1 + d


def test_diodos_y_recorte_contra_mp_quad_partido():
    rg, rf1, rf2, vs = mp.mpf(10000), mp.mpf(15000), mp.mpf(10000), mp.mpf(1)
    r = amplitud_wien_diodos("10000", "16e-9", "10000", "15000", "10000", vsat="1", saturacion="recorta")
    assert r["satura"]
    A = mp.mpf(str(r["A_vmas"]))
    vc = mp.findroot(lambda v: g_mp(v, rg, rf1, rf2) - vs, mp.mpf("0.3"))
    tc = mp.asin(vc / A)
    integ = mp.quad(lambda t: g_mp(A * mp.sin(t), rg, rf1, rf2) * mp.sin(t), [0, tc]) + vs * mp.cos(tc)
    n_a = 4 / (mp.pi * A) * integ
    assert abs(n_a - 3) < mp.mpf("1e-12"), n_a


def test_sin_recorte_efectivo_coincide_con_el_modelo_sin_saturacion():
    a = ("10000", "16e-9", "10000", "15000", "10000")
    r0, r1 = amplitud_wien_diodos(*a), amplitud_wien_diodos(*a, vsat="13", saturacion="recorta")
    assert not r1["satura"] and r1["A_vmas"] == r0["A_vmas"]


def amplitud_simulada_recortada(R, C, Rg, Rf1, Rf2, vs):
    vd = np.linspace(0, 1.2, 200001)
    i = vd / Rf2 + 2e-14 * np.sinh(vd / 0.025852)
    vp, vo = i * Rg, i * (Rg + Rf1) + vd
    g = PchipInterpolator(np.concatenate([-vp[:0:-1], vp]), np.concatenate([-vo[:0:-1], vo]),
                          extrapolate=True)
    gl = lambda v: float(np.clip(g(v), -vs, vs)) if abs(v) <= vp[-1] else float(np.sign(v) * vs)

    def f(_t, x):
        vc1, vpp = x
        ii = (gl(vpp) - vpp - vc1) / R
        return [ii / C, (ii - vpp / R) / C]
    T = 2 * np.pi * R * C
    sol = solve_ivp(f, (0, 300 * T), [0, 1e-3], method="Radau", rtol=1e-10, atol=1e-13,
                    max_step=T / 200, dense_output=True)
    t = np.linspace(280 * T, 300 * T, 8000, endpoint=False)
    v = sol.sol(t)[1]
    c = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    tc = t[c] - v[c] * (t[c + 1] - t[c]) / (v[c + 1] - v[c])
    ph = 2 * np.pi * t / np.mean(np.diff(tc))
    m = (t >= tc[0]) & (t < tc[-1])                       # número entero de periodos medidos
    return 2 * np.hypot(np.mean((v * np.sin(ph))[m]), np.mean((v * np.cos(ph))[m]))


@pytest.mark.parametrize("rf1,rf2,vs", [("15000", "10000", "1"), ("25000", "10000", "3")])
def test_recorte_contra_simulacion(rf1, rf2, vs):
    r = amplitud_wien_diodos("10000", "16e-9", "10000", rf1, rf2, vsat=vs, saturacion="recorta")
    assert r["satura"]
    A_sim = amplitud_simulada_recortada(10000, 16e-9, 10000, float(rf1), float(rf2), float(vs))
    assert abs(A_sim / float(r["A_vmas"]) - 1) <= float(r["THD_salida"]), (A_sim, r["A_vmas"], r["THD_salida"])


@pytest.mark.parametrize("kw,msg", [(dict(saturacion="recorta"), "necesita vsat"),
                                    (dict(saturacion="mucho", vsat="5"), "saturacion"),
                                    (dict(saturacion="recorta", vsat="-1"), "Vsat positiva")])
def test_entradas_invalidas(kw, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        amplitud_wien_diodos("10000", "16e-9", "10000", "15000", "10000", **kw)
