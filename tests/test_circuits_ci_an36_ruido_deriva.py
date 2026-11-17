# SPDX-License-Identifier: MIT
"""CI-AN-36/37: ruido de fase (PPV) y deriva térmica del ciclo límite con macromodelo de op-amp.

Ruido de fase (``ruido_fase_*_real``):

* **Oráculo independiente Monte Carlo**: el mismo circuito escrito desde las KCL en numpy,
  vectorizado sobre miles de trayectorias, integrado con Heun (RK2) y ruido blanco de banda limitada
  (constante en cada paso, intensidad bilateral x²/2 ⇒ desviación √(x²/(2·dt))). Se mide la
  varianza de los instantes de cruce y se estima ``c`` con ventanas de L periodos:
  ``var(t_{k+L} − t_k)/(L·T)``. No usa el PPV, ni el adjunto, ni el disparo del motor.
  Límites: es estadístico (error relativo ≈ √(2/n_ventanas)) y la ventana debe ser larga frente al
  tiempo de relajación de la amplitud, porque la conversión amplitud→fase tarda ese tiempo en
  aparecer (en el desfase con μ = 0,63 una ventana de 1 periodo da 0,23·c, de 10 da 0,79·c).
  Con 1500 pasos por periodo el Wien daba un sesgo de algunos %, con 3000 queda en ≈1 %.
* Invariantes del propio cálculo (en ``verificacion``): autovalor trivial 1, los demás
  multiplicadores iguales a los de Floquet del disparo, ``v₁·f = 1`` en toda la vuelta, h y h/2.
* ``c`` ∝ densidad² (exacto por linealidad del PPV) y falla cerrado con cambios de modo.

Deriva térmica (``deriva_termica_*_real``):

* La conversión de parámetros se compara con las fórmulas SPICE evaluadas aparte con mpmath.
* ``dA/dT`` del ciclo exacto frente a la del **balance armónico decimal** (``amplitud_wien_diodos``,
  otro algoritmo, op-amp ideal) con los parámetros a T ± 1 K; tolerancia 5 % (el balance armónico
  y el GBW finito cambian la amplitud en ~1e-3, la derivada en algo más).
"""

from __future__ import annotations

import math

import mpmath as mp
import numpy as np
import pytest

from academic_core.domain.circuits.circuits.ciclo_limite_real import (
    ciclo_limite_wien_real, deriva_termica_wien_real, parametros_a_temperatura, ruido_fase_desfase_real,
    ruido_fase_wien_real)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.wien_amplitud import amplitud_wien_diodos

IS, NVT = 1e-14, 0.025852
W2 = ("10000", "16e-9", "10000", "15000", "30000")       # margen de ganancia para GBW bajo
D3 = ("10000", "10e-9", "10000", "100000", "500000")
W = ("10000", "16e-9", "10000", "15000", "10000")


def _newton(G, dG, x):
    for _ in range(40):
        st = np.clip(G(x) / dG(x), -0.1, 0.1)
        x = x - st
        if np.max(np.abs(st)) < 1e-15:
            return x
    raise AssertionError("Newton del Monte Carlo")


def _heun(der, estado, ruidos, T, M, K, pasos, ix, seed):
    """Integra M trayectorias K periodos; devuelve los instantes de cruce ascendente de ``ix``."""
    dt = T / pasos
    rng = np.random.default_rng(seed)
    y = [np.full(M, float(v)) for v in estado]
    aux = np.zeros(M)
    s = [math.sqrt(x * x / 2 / dt) for x in ruidos]
    cr, cnt, t = np.full((M, K), np.nan), np.zeros(M, int), 0.0
    for _k in range(int(pasos * (K + 0.5))):
        eta = [sj * rng.standard_normal(M) if sj else 0.0 for sj in s]
        k1, aux = der(y, eta, aux)
        k2, _ = der([a + dt * b for a, b in zip(y, k1)], eta, aux)
        yn = [a + dt / 2 * (b + c) for a, b, c in zip(y, k1, k2)]
        x = (y[ix] < 0) & (yn[ix] >= 0)
        if x.any():
            i = np.where(x)[0]
            i = i[cnt[i] < K]
            cr[i, cnt[i]] = t + dt * (-y[ix][i]) / (yn[ix][i] - y[ix][i])
            cnt[i] += 1
        y, t = yn, t + dt
    assert not np.isnan(cr).any()
    return cr


def _c_ventanas(cr, T, L, k0):
    M, K = cr.shape
    d = np.diff(cr, axis=1)
    nv = (K - 1 - k0) // L
    w = d[:, k0:k0 + nv * L].reshape(M, nv, L).sum(2)
    return float(np.var(w, ddof=1) / (L * T)), M * nv


def mc_wien(args, gbw, en, inp, inm, y0, T, M, K, pasos=3000, seed=1):
    R, C, Rg, Rf1, Rf2 = map(float, args)
    wt = 2 * math.pi * float(gbw)
    ifb = lambda d: d / Rf2 + 2 * IS * np.sinh(d / NVT)

    def der(y, eta, vd):
        u1, vp, w = y
        e, ip, im = eta
        # v_o = w; KCL en v₋: ifb = v₋/Rg + i_n−; rama: v_o − v₋ = ifb·Rf1 + v_d
        vd = _newton(lambda d: d + ifb(d) * (Rg + Rf1) - Rg * im - w,
                     lambda d: 1 + (1 / Rf2 + 2 * IS * np.cosh(d / NVT) / NVT) * (Rg + Rf1), vd)
        vm = Rg * (ifb(vd) - im)
        ir1 = (w - u1 - vp) / R
        return [ir1 / C, (ir1 - vp / R - ip) / C, wt * (vp - vm + e)], vd
    return _heun(der, y0[:3], (en, inp, inm), T, M, K, pasos, 1, seed)


def mc_desfase(args, gbw, en, inm, y0, T, M, K, pasos=3000, seed=1):
    R, C, Rg, Rf1, Rf2 = map(float, args)
    wt = 2 * math.pi * float(gbw)
    ifb = lambda d: d / Rf2 + 2 * IS * np.sinh(d / NVT)

    def der(y, eta, vd):
        u1, u2, u3, w = y
        e, im = eta
        v1 = w - u1
        v2 = v1 - u2
        v3 = v2 - u3
        # KCL en v₋: (v3 − v₋)/Rg = ifb + i_n−; rama: v₋ − v_o = ifb·Rf1 + v_d
        vd = _newton(lambda d: d + ifb(d) * (Rf1 + Rg) + Rg * im - v3 + w,
                     lambda d: 1 + (1 / Rf2 + 2 * IS * np.cosh(d / NVT) / NVT) * (Rf1 + Rg), vd)
        vm = v3 - Rg * (ifb(vd) + im)
        i3 = v3 / R
        i2 = i3 + v2 / R
        i1 = i2 + v1 / R
        return [i1 / C, i2 / C, i3 / C, wt * (-vm + e)], vd
    return _heun(der, y0[:4], (en, inm), T, M, K, pasos, 3, seed)


def test_wien_ruido_de_fase_contra_monte_carlo():
    r = ruido_fase_wien_real(*W2, gbw="3e4", en="1e-6", in_mas="1e-10", in_menos="1e-10")
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    cr = mc_wien(W2, "3e4", 1e-6, 1e-10, 1e-10, r["estado_seccion"], r["T"], M=4000, K=36)
    c, n = _c_ventanas(cr, r["T"], L=10, k0=5)
    err = math.sqrt(2 / n)                             # error relativo de una varianza muestral
    assert abs(c / r["c"] - 1) < 4 * err + 0.01, (c, r["c"], err)


def _c_pendiente(cr, k0):
    """Pendiente de var(t_k) frente a t_k desde el cruce k0: no la sesga el retardo de la
    conversión amplitud→fase (queda en la ordenada), al contrario que las ventanas cortas."""
    v = np.var(cr[:, k0:], axis=0, ddof=1)
    return float(np.polyfit(cr[:, k0:].mean(0), v, 1)[0])


def test_desfase_ruido_de_fase_contra_monte_carlo():
    """Desfase con μ = 0,63: la conversión amplitud→fase domina (con ventanas de 1 periodo se mide
    0,23·c); se usa la pendiente a tiempos largos. Con 4000 trayectorias × 100 periodos (fuera de la
    suite) la pendiente dio 0,996–1,000·c; con 1000 × 40, cuatro lotes dieron 0,93–1,01 (σ ≈ 3 %):
    tolerancia 15 % (≈ 4σ), fijada antes de esta ejecución."""
    r = ruido_fase_desfase_real(*D3, gbw="1e5", en="1e-7", in_menos="1e-11")
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    cr = mc_desfase(D3, "1e5", 1e-7, 1e-11, r["estado_seccion"], r["T"], M=1000, K=40, seed=7)
    c = _c_pendiente(cr, 10)
    assert abs(c / r["c"] - 1) < 0.15, (c, r["c"])


def test_c_escala_con_el_cuadrado_de_la_densidad():
    a = ruido_fase_wien_real(*W2, gbw="3e4", en="1e-6")
    b = ruido_fase_wien_real(*W2, gbw="3e4", en="3e-6")
    assert abs(b["c"] / (9 * a["c"]) - 1) < 1e-9
    # y la lorentziana: para Δf ≫ anchura, L = 10·log10(f0²c/Δf²)
    x, L = a["L_dBc_Hz"][-1]
    assert abs(L - 10 * math.log10(a["f0"] ** 2 * a["c"] / x ** 2)) < 1e-6


def test_ruido_falla_cerrado_si_el_ciclo_cambia_de_modo():
    with pytest.raises(EntradaInvalida, match="cambia de modo"):
        ruido_fase_wien_real("10000", "16e-9", "10000", "25000", "10000", gbw="1e6", vsat="3", en="1e-6")
    with pytest.raises(EntradaInvalida, match="slew"):
        ruido_fase_wien_real(*W2, gbw="3e4", sr="1e3", en="1e-6")
    with pytest.raises(EntradaInvalida, match="al menos una"):
        ruido_fase_wien_real(*W2, gbw="3e4")


# ------------------------------------------------------------------------------- deriva térmica

def test_parametros_a_temperatura_formulas_spice():
    mp.mp.dps = 30
    T, T0 = mp.mpf(350), mp.mpf(300)
    k_q = mp.mpf("1.380649e-23") / mp.mpf("1.602176634e-19")
    vt = k_q * T
    n, xti, eg = mp.mpf("1.9"), mp.mpf(3), mp.mpf("1.11")
    is_ = mp.mpf("2e-9") * (T / T0) ** (xti / n) * mp.e ** ((T / T0 - 1) * eg / (n * vt))
    p = parametros_a_temperatura("350", resistencias=("1000",), condensadores=("1e-8",), tc_r="1e-4",
                                 tc_c="-3e-5", is_="2e-9", n="1.9", vos="1e-3", dvos_dt="5e-6",
                                 ib=("1e-9",), ib_dobla_cada="10")
    assert abs(p["vt"] / float(vt) - 1) < 1e-9
    assert abs(p["is_"] / float(is_) - 1) < 1e-9
    assert abs(p["R"][0] - 1000 * (1 + 1e-4 * 50)) < 1e-9
    assert abs(p["C"][0] / (1e-8 * (1 - 3e-5 * 50)) - 1) < 1e-12
    assert abs(p["vos"] - (1e-3 + 5e-6 * 50)) < 1e-15
    assert abs(p["ib"][0] / (1e-9 * 32) - 1) < 1e-12


def test_deriva_a_temperatura_nominal_es_el_ciclo_base():
    d = deriva_termica_wien_real(*W2, gbw="3e4", temperatura="300", tol="1e-6")
    b = ciclo_limite_wien_real(*W2, gbw="3e4", vt=repr(8.617333262e-5 * 300), tol="1e-6")
    assert d["ciclo"]["A_fund"] == b["A_fund"] and d["ciclo"]["T"] == b["T"]
    assert d["dA_dT"] < 0                            # la tensión de los diodos baja con T
    # sin coeficientes de R y C la frecuencia apenas deriva (~2e-5/K): su derivada queda por debajo
    # de la cota de ruido y se informa SIN VERIFICAR (None), sin tumbar la de A (regresión: una
    # primera versión lanzaba error y perdía también dA/dT)
    assert d["df_dT"] is None and d["df_dT_sin_verificar"] is not None
    assert [v[1] for v in d["verificacion"]] == [True, False]


def test_deriva_de_la_amplitud_contra_el_balance_armonico():
    d = deriva_termica_wien_real(*W, gbw="1e6", temperatura="320", tol="1e-6")

    def hb(T):
        p = parametros_a_temperatura(repr(T), resistencias=W[0:1], is_="1e-14")
        return float(amplitud_wien_diodos(*W, is_=repr(p["is_"]), vt=repr(p["vt"]))["Vout_fundamental"])
    ref = (hb(321.0) - hb(319.0)) / 2
    assert abs(d["dA_dT"] / ref - 1) < 0.05, (d["dA_dT"], ref)


def test_deriva_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="no dé vt"):
        deriva_termica_wien_real(*W2, gbw="3e4", temperatura="310", vt="0.026")
    with pytest.raises(EntradaInvalida, match="paso_t"):
        deriva_termica_wien_real(*W2, gbw="3e4", temperatura="310", paso_t="0")
    with pytest.raises(EntradaInvalida, match="positivas"):
        parametros_a_temperatura("-1")
