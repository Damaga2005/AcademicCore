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


def _heun(der, estado, ruidos, T, M, K, pasos, ix, seed, limite=None, pico=None):
    """Integra M trayectorias K periodos; devuelve los instantes de cruce ascendente de ``ix`` y, con
    ``pico``, el máximo de esa componente en cada vuelta. ``limite = (índice, V)``: integrador con
    tope (la componente se recorta a ±V tras cada etapa: op-amp que satura)."""
    dt = T / pasos
    rng = np.random.default_rng(seed)
    y = [np.full(M, float(v)) for v in estado]
    aux = np.zeros(M)
    s = [math.sqrt(x * x / 2 / dt) for x in ruidos]
    cr, cnt, t = np.full((M, K), np.nan), np.zeros(M, int), 0.0
    pk, mx = np.full((M, K), np.nan), np.full(M, -np.inf)

    def recorta(z):
        if limite is not None:
            z[limite[0]] = np.clip(z[limite[0]], -limite[1], limite[1])
        return z
    for _k in range(int(pasos * (K + 0.5))):
        eta = [sj * rng.standard_normal(M) if sj else 0.0 for sj in s]
        k1, aux = der(y, eta, aux)
        k2, _ = der(recorta([a + dt * b for a, b in zip(y, k1)]), eta, aux)
        yn = recorta([a + dt / 2 * (b + c) for a, b, c in zip(y, k1, k2)])
        if pico is not None:
            mx = np.maximum(mx, yn[pico])
        x = (y[ix] < 0) & (yn[ix] >= 0)
        if x.any():
            i = np.where(x)[0]
            i = i[cnt[i] < K]
            cr[i, cnt[i]] = t + dt * (-y[ix][i]) / (yn[ix][i] - y[ix][i])
            pk[i, cnt[i]] = mx[i]
            mx[i] = -np.inf
            cnt[i] += 1
        y, t = yn, t + dt
    assert not np.isnan(cr).any()
    return (cr, pk) if pico is not None else cr


def _c_ventanas(cr, T, L, k0):
    M, K = cr.shape
    d = np.diff(cr, axis=1)
    nv = (K - 1 - k0) // L
    w = d[:, k0:k0 + nv * L].reshape(M, nv, L).sum(2)
    return float(np.var(w, ddof=1) / (L * T)), M * nv


def mc_wien(args, gbw, ruido, y0, T, M, K, pasos=3000, seed=1, vsat=None, pico=False):
    """``ruido``: densidades unilaterales de en (V/√Hz), in+, in− y de las corrientes en paralelo con
    R1 (serie), R2 (paralelo), Rg, Rf1 y Rf2 (A/√Hz)."""
    R, C, Rg, Rf1, Rf2 = map(float, args)
    wt = 2 * math.pi * float(gbw)
    claves = ("en", "in+", "in-", "R1", "R2", "Rg", "Rf1", "Rf2")
    idio_ = lambda d: d / Rf2 + 2 * IS * np.sinh(d / NVT)

    def der(y, eta, vd):
        u1, vp, w = y
        e, ip, im, n1, n2, ng, nf1, nf2 = eta
        # v_o = w; rama: v_o − v₋ = (i_fb − n_Rf1)·Rf1 + v_d con i_fb = i_d(v_d) + n_Rf2;
        # KCL en v₋: i_fb = v₋/Rg + n_Rg + i_n−
        G = lambda d: d + (idio_(d) + nf2) * (Rg + Rf1) - Rg * (ng + im) - nf1 * Rf1 - w
        dG = lambda d: 1 + (1 / Rf2 + 2 * IS * np.cosh(d / NVT) / NVT) * (Rg + Rf1)
        vd = _newton(G, dG, vd)
        vm = Rg * (idio_(vd) + nf2 - ng - im)
        ir1 = (w - u1 - vp) / R + n1
        return [ir1 / C, (ir1 - vp / R - n2 - ip) / C, wt * (vp - vm + e)], vd
    return _heun(der, y0[:3], tuple(float(ruido.get(k, 0)) for k in claves), T, M, K, pasos, 1, seed,
                 limite=None if vsat is None else (2, vsat), pico=1 if pico else None)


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
    cr, pk = mc_wien(W2, "3e4", {"en": 1e-6, "in+": 1e-10, "in-": 1e-10}, r["estado_seccion"], r["T"],
                     M=4000, K=36, pico=True)
    c, n = _c_ventanas(cr, r["T"], L=10, k0=5)
    err = math.sqrt(2 / n)                             # error relativo de una varianza muestral
    assert abs(c / r["c"] - 1) < 4 * err + 0.01, (c, r["c"], err)
    _amplitud(pk, r["sigma_pico"]["vmas"])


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


def _amplitud(pk, sigma):
    """Ruido de amplitud: en el máximo de v₊ el desplazamiento de fase no cambia el valor a primer
    orden, así que la varianza de los picos es la de la desviación transversal en ese instante.
    Picos de las vueltas 6..K (las consecutivas están correladas, μ ≈ 0,6: se toma la mitad de
    muestras efectivas para el error estadístico)."""
    x = pk[:, 6:]
    v = float(np.mean(np.var(x, axis=0, ddof=1)))
    err = math.sqrt(2 / (x.size / 2))
    assert abs(math.sqrt(v) / sigma - 1) < 2 * err + 0.02, (math.sqrt(v), sigma, err)


def test_wien_ruido_con_saturacion_contra_monte_carlo():
    """Con Vsat = 3,6 V el ciclo entra y sale del raíl (4 eventos por vuelta): el PPV usa la matriz
    de salto; el Monte Carlo modela el op-amp que satura como integrador con tope."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", vsat="3.6", en="1e-6")
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    assert r["eventos_por_vuelta"] == 4
    cr, pk = mc_wien(W2, "3e4", {"en": 1e-6}, r["estado_seccion"], r["T"], M=4000, K=36, vsat=3.6,
                     pico=True)
    c, n = _c_ventanas(cr, r["T"], L=10, k0=5)
    assert abs(c / r["c"] - 1) < 4 * math.sqrt(2 / n) + 0.01, (c, r["c"])
    _amplitud(pk, r["sigma_pico"]["vmas"])


def test_wien_ruido_de_resistencias_contra_monte_carlo():
    """Solo ruido térmico de las cinco resistencias (4kT/R a 300 K); en el Monte Carlo cada una es
    una corriente en paralelo de √(4kT/R)."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", ruido_resistencias=True)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    kT4 = 4 * 1.380649e-23 * 300
    R, _C, Rg, Rf1, Rf2 = map(float, W2)
    dens = {"R1": math.sqrt(kT4 / R), "R2": math.sqrt(kT4 / R), "Rg": math.sqrt(kT4 / Rg),
            "Rf1": math.sqrt(kT4 / Rf1), "Rf2": math.sqrt(kT4 / Rf2)}
    cr = mc_wien(W2, "3e4", dens, r["estado_seccion"], r["T"], M=4000, K=36, seed=3)
    c, n = _c_ventanas(cr, r["T"], L=10, k0=5)
    assert abs(c / r["c"] - 1) < 4 * math.sqrt(2 / n) + 0.01, (c, r["c"])
    assert set(r["c_por_fuente"]) == {"R1", "R2", "Rg", "Rf1", "Rf2"}


def test_sensibilidad_media_es_la_de_la_frecuencia_al_offset():
    """1/f lento: α' = Γ̄·η, así que una tensión CONSTANTE δ en la entrada cambia la frecuencia en
    δf/f = Γ̄·δ. Se compara Γ̄ (PPV) con (f(V_os + δ) − f(V_os − δ))/(2δ·f) del disparo, que no usa
    el PPV. Con V_os = 0 ambos son ≈ 0 por la simetría impar; se parte de V_os = 50 mV."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", vos="0.05", en="1e-6", in_menos="1e-10", fc_en="1000",
                             fc_in="100")
    d = 2e-3
    fa = ciclo_limite_wien_real(*W2, gbw="3e4", vos=repr(0.05 + d), tol="1e-7")["f"]
    fb = ciclo_limite_wien_real(*W2, gbw="3e4", vos=repr(0.05 - d), tol="1e-7")["f"]
    f0 = ciclo_limite_wien_real(*W2, gbw="3e4", vos="0.05", tol="1e-7")["f"]
    ref = (fa - fb) / (2 * d * f0)
    assert abs(r["isf_media"]["en"] / ref - 1) < 0.01, (r["isf_media"]["en"], ref)
    # Ib−: una corriente constante que sale de v₋
    ga = ciclo_limite_wien_real(*W2, gbw="3e4", vos="0.05", ib_menos=repr(2e-7), tol="1e-7")["f"]
    gb = ciclo_limite_wien_real(*W2, gbw="3e4", vos="0.05", ib_menos=repr(-2e-7), tol="1e-7")["f"]
    ref_i = (ga - gb) / (4e-7 * f0)
    assert abs(r["isf_media"]["in-"] / ref_i - 1) < 0.01, (r["isf_media"]["in-"], ref_i)
    # y el 1/f entra en L: L_1f(Δf) = f0²·Σ Γ̄²·x²·fc/(2Δf³)
    x, l1 = r["L_1f_dBc_Hz"][0]
    esp = r["f0"] ** 2 * (r["isf_media"]["en"] ** 2 * 1e-12 * 1000 + r["isf_media"]["in-"] ** 2 * 1e-20 * 100) \
        / (2 * x ** 3)
    assert abs(l1 - 10 * math.log10(esp)) < 1e-9


def test_c_escala_con_el_cuadrado_de_la_densidad():
    a = ruido_fase_wien_real(*W2, gbw="3e4", en="1e-6")
    b = ruido_fase_wien_real(*W2, gbw="3e4", en="3e-6")
    assert abs(b["c"] / (9 * a["c"]) - 1) < 1e-9
    # y la lorentziana: para Δf ≫ anchura, L = 10·log10(f0²c/Δf²)
    x, L = a["L_dBc_Hz"][-1]
    assert abs(L - 10 * math.log10(a["f0"] ** 2 * a["c"] / x ** 2)) < 1e-6


def test_ruido_falla_cerrado_con_recuperacion_temporizada():
    with pytest.raises(EntradaInvalida, match="t_rec > 0"):
        ruido_fase_wien_real(*W2, gbw="3e4", vsat="3.6", t_rec="10e-6", en="1e-6")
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


def test_deriva_del_opamp_es_el_ciclo_con_los_parametros_escalados():
    """GBW, Vsat y Ro con coeficientes lineales: el ciclo a 320 K es el del motor con esos valores
    (calculados aquí aparte) y los de R, C, V_T e I_s a 320 K."""
    d = deriva_termica_wien_real(*W2, gbw="3e4", vsat="3.6", ro="100", temperatura="320", tc_gbw="-2e-3",
                                 tc_vsat="-1e-3", tc_ro="3e-3", tol="1e-6")
    dT = 20.0
    esp = {"gbw": repr(30000.0 * (1 + -2e-3 * dT)), "vsat": repr(3.6 * (1 + -1e-3 * dT)),
           "ro": repr(100.0 * (1 + 3e-3 * dT))}
    assert d["parametros"]["opamp"] == esp
    p = d["parametros"]
    b = ciclo_limite_wien_real(*W2, is_=repr(p["is_"]), vt=repr(p["vt"]), vos="0.0", ib_mas="0.0",
                               ib_menos="0.0", tol="1e-6", **esp)
    assert d["ciclo"]["A_fund"] == b["A_fund"] and d["ciclo"]["T"] == b["T"]
    # el raíl baja con T y la amplitud (limitada en parte por la saturación) lo sigue
    s0 = deriva_termica_wien_real(*W2, gbw="3e4", vsat="3.6", ro="100", temperatura="320", tol="1e-6")
    assert d["dA_dT"] < s0["dA_dT"] < 0


def test_deriva_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="no dé vt"):
        deriva_termica_wien_real(*W2, gbw="3e4", temperatura="310", vt="0.026")
    with pytest.raises(EntradaInvalida, match="paso_t"):
        deriva_termica_wien_real(*W2, gbw="3e4", temperatura="310", paso_t="0")
    with pytest.raises(EntradaInvalida, match="positivas"):
        parametros_a_temperatura("-1")
