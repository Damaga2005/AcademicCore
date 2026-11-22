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
    ciclo_limite_desfase_real, ciclo_limite_wien_real, deriva_termica_desfase_real, deriva_termica_wien_real,
    parametros_a_temperatura, ruido_fase_desfase_real, ruido_fase_wien_real)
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


def mc_desfase(args, gbw, ruido, y0, T, M, K, pasos=3000, seed=1):
    """``ruido``: densidades unilaterales de en, in− y de las corrientes en paralelo con las tres R
    de la escalera (Rs1..Rs3), Rg, Rf1 y Rf2."""
    R, C, Rg, Rf1, Rf2 = map(float, args)
    wt = 2 * math.pi * float(gbw)
    idio_ = lambda d: d / Rf2 + 2 * IS * np.sinh(d / NVT)
    claves = ("en", "in-", "Rs1", "Rs2", "Rs3", "Rg", "Rf1", "Rf2")

    def der(y, eta, vd):
        u1, u2, u3, w = y
        e, im, n1, n2, n3, ng, nf1, nf2 = eta
        v1 = w - u1
        v2 = v1 - u2
        v3 = v2 - u3
        # KCL en v₋: (v3 − v₋)/Rg + n_Rg = i_fb + i_n−, i_fb = i_d(v_d) + n_Rf2;
        # rama: v₋ − v_o = (i_fb − n_Rf1)·Rf1 + v_d
        G = lambda d: d + (idio_(d) + nf2) * (Rf1 + Rg) - nf1 * Rf1 - Rg * (ng - im) - v3 + w
        dG = lambda d: 1 + (1 / Rf2 + 2 * IS * np.cosh(d / NVT) / NVT) * (Rf1 + Rg)
        vd = _newton(G, dG, vd)
        vm = v3 + Rg * (ng - idio_(vd) - nf2 - im)
        i3 = v3 / R + n3
        i2 = i3 + v2 / R + n2
        i1 = i2 + v1 / R + n1
        return [i1 / C, i2 / C, i3 / C, wt * (-vm + e)], vd
    return _heun(der, y0[:4], tuple(float(ruido.get(k, 0)) for k in claves), T, M, K, pasos, 3, seed)


def mc_wien_ext(args, gbw, y0, T, M, K, pasos=3000, seed=1, vos=0.0, vsat=None, t_rec=None, ou=(),
                en=0.0, disparo=0.0, tono=None, multiseno=None, liberacion_ruidosa=False, traza=False,
                subpaso=False):
    """Monte Carlo del Wien con: ruido lento ``ou`` = ((σ, f_c), …) en la entrada (procesos de
    Ornstein-Uhlenbeck estacionarios, actualización exacta), e_n blanco, ruido de disparo de los
    diodos escalado por ``disparo`` (amplitud √(q·I_s·(2cosh u + 2)/dt), u = v_d/V_T, con la v_d del
    paso anterior) y saturación con recuperación temporizada ``t_rec`` (la etapa sigue congelada
    t_rec tras liberarse; la liberación la decide el ritmo sin ruido). ``multiseno = (a, freqs)``:
    ruido lento de banda limitada Σ a·sin(2πf_j·t + φ_j) con fases aleatorias por trayectoria (con
    líneas espaciadas logarítmicamente y la misma amplitud, espectro ∝ 1/f).
    ``liberacion_ruidosa``: la etapa congelada se libera cuando cambia el signo de
    ``v₊ − v₋ + V_os + η_lento`` (el ruido lento instantáneo decide; ``"todo"``: también e_n
    blanco, comparador instantáneo). ``traza`` (M = 1): devuelve
    también ``(t, v_o)`` de cada paso. ``subpaso``: el reloj de t_rec arranca en el instante de
    liberación interpolado dentro del paso y la etapa integra la fracción de paso que sobra al
    terminar (sin esto ambos instantes quedan cuantizados al paso)."""
    R, C, Rg, Rf1, Rf2 = map(float, args)
    wt = 2 * math.pi * float(gbw)
    qe = 1.602176634e-19
    dt = T / pasos
    rng = np.random.default_rng(seed)
    idio_ = lambda d: d / Rf2 + 2 * IS * np.sinh(d / NVT)

    def der(u1, vp, w, e, nf2, vd):
        G = lambda d: d + (idio_(d) + nf2) * (Rg + Rf1) - w
        dG = lambda d: 1 + (1 / Rf2 + 2 * IS * np.cosh(d / NVT) / NVT) * (Rg + Rf1)
        vd = _newton(G, dG, vd)
        vm = Rg * (idio_(vd) + nf2)
        ir1 = (w - u1 - vp) / R
        return ir1 / C, (ir1 - vp / R) / C, vp - vm + vos, e, vd
    u1, vp, w = (np.full(M, float(v)) for v in y0[:3])
    vd = np.zeros(M)
    eta_ou = [sg * rng.standard_normal(M) for sg, _fc in ou]
    if multiseno is not None:
        fases = rng.uniform(0, 2 * math.pi, (len(multiseno[1]), M))
        ms = lambda tt: sum(multiseno[0] * np.sin(2 * math.pi * fj * tt + fases[j])
                            for j, fj in enumerate(multiseno[1]))
    lento = bool(ou) or multiseno is not None
    sat, timer, qprev = np.zeros(M, int), np.full(M, -1.0), np.zeros(M)
    cr, cnt, t = np.full((M, K), np.nan), np.zeros(M, int), 0.0
    integ, eta_k, int_k = np.zeros(M), np.full((M, K), np.nan), np.full((M, K), np.nan)
    sw = math.sqrt(en * en / 2 / dt)
    tr_t, tr_v = [], []
    for _k in range(int(pasos * (K + 0.5))):
        if traza:
            tr_t.append(t)
            tr_v.append(float(w[0]))
        e = sum(eta_ou) if ou else np.zeros(M)
        if multiseno is not None:
            e = e + ms(t)
        if tono is not None:                       # modulación determinista a·sin(2π·f·t)
            e = e + tono[0] * math.sin(2 * math.pi * tono[1] * t)
        e_lento = e
        if sw:
            e = e + sw * rng.standard_normal(M)
        nf2 = 0.0
        if disparo:
            u = np.clip(vd / NVT, -700, 700)
            nf2 = disparo * np.sqrt(qe * IS * (2 * np.cosh(u) + 2) / dt) * rng.standard_normal(M)
        a1, b1, vdif, e1, vd = der(u1, vp, w, e, nf2, vd)
        if vsat is not None:                       # liberación con el ritmo sin ruido
            eli = e if liberacion_ruidosa == "todo" else (e_lento if liberacion_ruidosa else 0.0)
            q = vdif + eli
            lib = (sat != 0) & (sat * q < 0)
            if t_rec:
                if subpaso:                        # cruce interpolado: ocurrió frac·dt antes
                    qa, qb = sat * qprev, sat * q
                    frac = np.where(lib, qb / np.where(lib, qb - qa, -1.0), 0.0)
                    timer = np.where(lib, np.clip(frac, 0.0, 1.0) * dt, timer)
                else:
                    timer = np.where(lib, 0.0, timer)
            qprev = q
            sat = np.where(lib, 0, sat)
        quieto = (sat != 0) | (timer >= 0)
        c1 = np.where(quieto, 0.0, wt * (vdif + e1))
        a2, b2, vdif2, _e2, _ = der(u1 + dt * a1, vp + dt * b1, w + dt * c1, e, nf2, vd)
        c2 = np.where(quieto, 0.0, wt * (vdif2 + e))
        nu1, nvp, nw = u1 + dt / 2 * (a1 + a2), vp + dt / 2 * (b1 + b2), w + dt / 2 * (c1 + c2)
        if vsat is not None:
            arriba, abajo = (~quieto) & (nw > vsat), (~quieto) & (nw < -vsat)
            nw = np.where(arriba, vsat, np.where(abajo, -vsat, nw))
            sat = np.where(arriba, 1, np.where(abajo, -1, sat))
            if t_rec:
                timer = np.where(timer >= 0, timer + dt, timer)
                if subpaso:                        # la etapa integra lo que sobra del paso
                    fin = timer >= t_rec
                    nw = np.where(fin, nw + (timer - t_rec) * wt * (vdif2 + e), nw)
                timer = np.where(timer >= t_rec, -1.0, timer)
        if lento:
            integ = integ + dt * e_lento
        for j, (sg, fc) in enumerate(ou):          # OU exacto: η ← η·e^{−γdt} + σ√(1 − e^{−2γdt})·ξ
            g = math.exp(-2 * math.pi * fc * dt)
            eta_ou[j] = eta_ou[j] * g + sg * math.sqrt(1 - g * g) * rng.standard_normal(M)
        x = (vp < 0) & (nvp >= 0)
        if x.any():
            i = np.where(x)[0]
            i = i[cnt[i] < K]
            cr[i, cnt[i]] = t + dt * (-vp[i]) / (nvp[i] - vp[i])
            if lento:
                eta_k[i, cnt[i]] = e_lento[i]
                int_k[i, cnt[i]] = integ[i]
            cnt[i] += 1
        u1, vp, w, t = nu1, nvp, nw, t + dt
    assert not np.isnan(cr).any()
    if traza:
        return cr, np.array(tr_t), np.array(tr_v)
    return (cr, eta_k, int_k) if lento else cr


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
    cr = mc_desfase(D3, "1e5", {"en": 1e-7, "in-": 1e-11}, r["estado_seccion"], r["T"], M=1000, K=40, seed=7)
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


def test_desfase_ruido_de_resistencias_contra_monte_carlo():
    """Desfase (alta impedancia): ruido térmico de las tres R de la escalera, Rg, Rf1 y Rf2; con el
    estimador de pendiente a tiempos largos y la tolerancia del 15 % del desfase."""
    r = ruido_fase_desfase_real(*D3, gbw="1e5", ruido_resistencias=True)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    assert set(r["c_por_fuente"]) == {"Rs1", "Rs2", "Rs3", "Rg", "Rf1", "Rf2"}
    kT4 = 4 * 1.380649e-23 * 300
    R, _C, Rg, Rf1, Rf2 = map(float, D3)
    dens = {k: math.sqrt(kT4 / v) for k, v in (("Rs1", R), ("Rs2", R), ("Rs3", R), ("Rg", Rg),
                                                 ("Rf1", Rf1), ("Rf2", Rf2))}
    cr = mc_desfase(D3, "1e5", dens, r["estado_seccion"], r["T"], M=1000, K=40, seed=11)
    c = _c_pendiente(cr, 10)
    assert abs(c / r["c"] - 1) < 0.15, (c, r["c"])


def test_ruido_con_recuperacion_temporizada_contra_monte_carlo():
    """Vsat = 3,6 V y t_rec = 20 µs: 6 eventos por vuelta (entrada, liberación, fin de la
    recuperación en cada raíl); el reloj entra en el estado con reinicio en los saltos."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", vsat="3.6", t_rec="20e-6", en="1e-6")
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    assert r["eventos_por_vuelta"] == 6
    cr = mc_wien_ext(W2, "3e4", r["estado_seccion"], r["T"], M=4000, K=36, vsat=3.6, t_rec=20e-6, en=1e-6)
    c, n = _c_ventanas(cr, r["T"], L=10, k0=5)
    assert abs(c / r["c"] - 1) < 4 * math.sqrt(2 / n) + 0.02, (c, r["c"])


def test_ruido_de_disparo_de_los_diodos_contra_monte_carlo():
    """Ruido de disparo 2q·I de cada componente de corriente de los diodos (dependiente del estado).
    Es muy pequeño (c ≈ 1e-18 s): el Monte Carlo lo escala ×1000 en amplitud y se compara c/1e6
    (a primer orden c es lineal en la intensidad)."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", disparo_diodos=True)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    cr = mc_wien_ext(W2, "3e4", r["estado_seccion"], r["T"], M=4000, K=36, disparo=1e3, seed=5)
    c, n = _c_ventanas(cr, r["T"], L=10, k0=5)
    assert abs(c / 1e6 / r["c"] - 1) < 4 * math.sqrt(2 / n) + 0.02, (c / 1e6, r["c"])


def test_ruido_lento_tipo_1f_contra_monte_carlo():
    """Monte Carlo de ruido 1/f de banda limitada en la entrada: 10 líneas entre 0,3 y 3 Hz
    espaciadas logarítmicamente, misma amplitud (espectro ∝ 1/f), fases aleatorias por trayectoria;
    V_os = 50 mV para que Γ̄ ≠ 0.

    Modelo de la medida: ``t_k − t_{k0} ≈ −Γ̄·∫_{t_k0}^{t_k} η dt + D·(η(t_k) − η(t_k0))``: la fase
    (lo que usa L_1f) y una deformación casi estática de la forma de onda (D, no la recoge L_1f).
    Se ajustan Γ̄ y D por mínimos cuadrados y se compara Γ̄. Lo que se aprendió por el camino:
    * sin DIFERENCIAS respecto de la vuelta k0, el salto de fase del transitorio inicial (∝ η(0))
      se atribuía a ∫η (Γ̄ un 19 % alta, varianza 15 veces la predicha);
    * con procesos de Ornstein-Uhlenbeck (espectro que cae solo como 1/f²) el término de retraso
      transversal (∝ f², ver la prueba del tono) integra la cola y sesgaba Γ̄ un 6,6 %; por eso un
      ruido 1/f de banda limitada y liso.
    Tolerancia 2 % (error estándar del ajuste < 1 %; el sesgo por cruces a 3 Hz es ≈ 0,5 %)."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", vos="0.05", en="1e-6", fc_en="1")
    g = r["isf_media"]["en"]
    freqs = np.geomspace(0.3, 3.0, 10)
    cr, eta, integ = mc_wien_ext(W2, "3e4", r["estado_seccion"], r["T"], M=1000, K=36, vos=0.05,
                                 multiseno=(3e-3, freqs), seed=9)
    k0 = 5
    rel = lambda a: (a[:, k0 + 1:] - a[:, k0:k0 + 1])
    d = rel(cr)
    d = (d - d.mean(0)).ravel()
    i_, e_ = rel(integ), rel(eta)
    X = np.column_stack([(i_ - i_.mean(0)).ravel(), (e_ - e_.mean(0)).ravel()])
    coef, res, *_ = np.linalg.lstsq(X, d, rcond=None)
    sig2 = float(res[0]) / (len(d) - 2)
    se = np.sqrt(np.diag(sig2 * np.linalg.inv(X.T @ X)))
    gamma_fit, D_fit = -coef[0], coef[1]
    assert se[0] < 0.01 * abs(gamma_fit), (se, gamma_fit)
    assert abs(gamma_fit / g - 1) < 0.02, (gamma_fit, g, D_fit)
    assert sig2 < 0.05 * float(np.var(d)), (sig2, np.var(d))     # el modelo explica la varianza


def _gamma_tono(r, fm, a=5e-3, K=36, k0=8, ext=None):
    """Γ efectiva medida con una modulación determinista a·sin(2πf·t) en la entrada (una
    trayectoria, sin azar): δt_k = −Γ·a(1 − cos ωt)/ω + D·a·sin ωt + cte. Media de ±a (cancela el
    segundo orden)."""
    ext = ext or {"vos": 0.05}
    base = mc_wien_ext(W2, "3e4", r["estado_seccion"], r["T"], M=1, K=K, **ext)[0]
    w = 2 * math.pi * fm
    out = []
    for sg in (1, -1):
        cr = mc_wien_ext(W2, "3e4", r["estado_seccion"], r["T"], M=1, K=K, tono=(sg * a, fm), **ext)[0]
        t, d = base[k0:], (cr - base)[k0:]
        X = np.column_stack([-(1 - np.cos(w * t)) / w * sg * a, np.sin(w * t) * sg * a, np.ones(len(t))])
        out.append(np.linalg.lstsq(X, d, rcond=None)[0][0])
    return sum(out) / 2


def test_respuesta_de_fase_a_un_tono_lento():
    """Tono determinista: a 0,3 Hz la Γ medida es la Γ̄ del PPV (< 1 %); al subir la frecuencia el
    instante de cruce incluye la respuesta transversal con retraso (∝ dη/dt) y la desviación crece
    como f²: medida 1,054 a 10 Hz y 1,48 a 30 Hz (cociente ≈ 9). Es un límite de la MEDIDA por
    cruces, no de la fase lineal α' = v₁·b·η, que es exacta a primer orden."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", vos="0.05", en="1e-6")
    g = r["isf_media"]["en"]
    assert abs(_gamma_tono(r, 0.3) / g - 1) < 0.01
    d10, d30 = _gamma_tono(r, 10.0) / g - 1, _gamma_tono(r, 30.0) / g - 1
    assert 7 < d30 / d10 < 11, (d10, d30)


def test_liberacion_con_ruido_lento_y_t_rec_contra_monte_carlo():
    """Con t_rec la liberación (cambio de signo de v₊ − v₋ + V_os + η) arranca el reloj, así que un
    η lento la adelanta o la retrasa: el motor lo incluye como salto forzado en la liberación.
    Monte Carlo con tono de 0,3 Hz y el reloj interpolado dentro del paso:
    * liberación decidida por el ruido lento instantáneo → Γ medida = 0,998·Γ̄ del motor;
    * liberación decidida solo por el estado → 1,056·Γ̄, que es lo que da el motor sin ese salto
      (1,057, medido quitándolo): el salto es exactamente la diferencia entre ambos modelos.
    Sin ``subpaso`` (reloj cuantizado al paso) la primera daba 0,976."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", vos="0.05", vsat="3.6", t_rec="20e-6", en="1e-6")
    g = r["isf_media"]["en"]
    ext = dict(vos=0.05, vsat=3.6, t_rec=20e-6, subpaso=True)
    con = _gamma_tono(r, 0.3, ext={**ext, "liberacion_ruidosa": True})
    sin = _gamma_tono(r, 0.3, ext={**ext, "liberacion_ruidosa": False})
    assert abs(con / g - 1) < 0.01, con / g
    assert sin / g - 1 > 0.03, sin / g


def test_modulacion_de_amplitud_casi_estatica_contra_monte_carlo():
    """Tono de 5 Hz (B_am ≈ 192 Hz) en la entrada: amplitud de la fundamental de v_o en cada vuelta
    del Monte Carlo (ventana entre cruces), ajustada a ``D·η + E·dη/dt``. La componente en fase D
    es la deformación casi estática ∂A/∂η del motor (medido 0,3 %; el retraso real del lazo a 5 Hz
    es 0,07 %); la de cuadratura (adelanto ≈ 12° a 5 Hz, 42° a 20 Hz, ∝ fm) viene del estimador:
    la frecuencia cambia dentro de la ventana. Tolerancia 1 %."""
    r = ruido_fase_wien_real(*W2, gbw="3e4", vos="0.05", en="1e-6")
    dA = r["sensibilidad_amplitud"]["en"]
    fm, a = 5.0, 5e-3
    K = int(1.2 * r["f0"] / fm) + 10
    amp = []
    for sg in (1, -1):
        cr, t, v = mc_wien_ext(W2, "3e4", r["estado_seccion"], r["T"], M=1, K=K, vos=0.05,
                               tono=(sg * a, fm), traza=True)
        cr = cr[0]
        fila = []
        for k in range(len(cr) - 1):
            m = (t >= cr[k]) & (t < cr[k + 1])
            Tk, tt, vv = cr[k + 1] - cr[k], t[m], v[m]
            w0 = 2 * math.pi / Tk
            fila.append(math.hypot(np.trapezoid(vv * np.cos(w0 * (tt - cr[k])), tt),
                                   np.trapezoid(vv * np.sin(w0 * (tt - cr[k])), tt)) * 2 / Tk)
        amp.append(((cr[:-1] + cr[1:]) / 2, np.array(fila)))
    tc, d = amp[0][0][20:], (amp[0][1] - amp[1][1])[20:] / 2
    w = 2 * math.pi * fm
    c = np.linalg.lstsq(np.column_stack([np.sin(w * tc), np.cos(w * tc), np.ones(len(tc))]), d, rcond=None)[0]
    assert abs(c[0] / a / dA - 1) < 0.01, (c[0] / a, dA)
    assert r["ancho_banda_amplitud_Hz"] > 20 * fm


def test_1f_de_resistencias_entra_en_L():
    r = ruido_fase_wien_real(*W2, gbw="3e4", vos="0.05", ruido_resistencias=True, fc_resistencias="100")
    x, l1 = r["L_1f_dBc_Hz"][0]
    kT4 = 4 * 1.380649e-23 * 300
    R, _C, Rg, Rf1, Rf2 = map(float, W2)
    esp = sum(r["isf_media"][k] ** 2 * kT4 / v * 100 for k, v in (("R1", R), ("R2", R), ("Rg", Rg),
                                                                     ("Rf1", Rf1), ("Rf2", Rf2)))
    esp *= r["f0"] ** 2 / (2 * x ** 3)
    assert abs(l1 - 10 * math.log10(esp)) < 1e-9
    with pytest.raises(EntradaInvalida, match="fc_resistencias exige"):
        ruido_fase_wien_real(*W2, gbw="3e4", en="1e-6", fc_resistencias="100")


def _fd_ciclo(fun, args, kw, cambio, d):
    """(δf/f, δA_fund) por diferencias centrales del CICLO (disparo, sin PPV); ``cambio(args, kw, ±d)``
    devuelve los argumentos perturbados."""
    o = [fun(*a, tol="1e-7", **k) for a, k in (cambio(args, kw, d), cambio(args, kw, -d))]
    f0 = fun(*args, tol="1e-7", **kw)["f"]
    return (o[0]["f"] - o[1]["f"]) / (2 * d * f0), (o[0]["A_fund"] - o[1]["A_fund"]) / (2 * d)


def _escala_r(i):
    def cambio(args, kw, d):
        a = list(args)
        a[i] = repr(float(a[i]) * (1 + d))
        return a, kw
    return cambio


def _suma(kw_key):
    return lambda args, kw, d: (args, {**kw, kw_key: repr(float(kw.get(kw_key, "0")) + d)})


@pytest.mark.parametrize("caso", [
    {"gbw": "3e4", "vos": "0.05"},
    {"gbw": "3e4", "vos": "0.05", "vsat": "3.6"},
    {"gbw": "3e4", "vos": "0.05", "vsat": "3.6", "t_rec": "20e-6"},
    {"gbw": "3e4", "vos": "0.05", "ro": "100"},
], ids=["lineal", "saturacion", "t_rec", "salida_ro"])
def test_sensibilidades_lentas_contra_el_disparo(caso):
    """Deformación casi estática y Γ̄ de cada fuente lenta frente a diferencias finitas del ciclo
    exacto (otro algoritmo: disparo no lineal, sin PPV ni variacional): e_n ≡ V_os, i_n− ≡ Ib−, y la
    fluctuación de Hooge de cada resistencia ≡ R·(1 ± δ) (R1 y R2 son la misma R del puente: se
    compara la suma). Con t_rec la liberación depende de η y su salto cambia Γ̄ un 5,7 % y ∂A/∂η un
    2,7 % (medido quitándolo); sin t_rec ese salto es nulo (en la superficie libre = 0, f⁺ = f⁻).
    Con Ro > 0 v_o depende directamente de las inyecciones (con Ro = 0 es el estado de la etapa y
    el término directo ∂v_o/∂η es nulo: sin este caso quitarlo sobrevivía a las pruebas).
    Tolerancia 1e-3 (medido ≤ 3e-5 con la diferencia finita a δ = 1e-3)."""
    r = ruido_fase_wien_real(*W2, en="1e-6", in_menos="1e-10", kf_resistencias="1e-12", **caso)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    fun = ciclo_limite_wien_real
    casos = [(("en",), _suma("vos"), 1e-3), (("in-",), _suma("ib_menos"), 1e-7),
             (("hooge_R1", "hooge_R2"), _escala_r(0), 1e-3), (("hooge_Rg",), _escala_r(2), 1e-3),
             (("hooge_Rf1",), _escala_r(3), 1e-3), (("hooge_Rf2",), _escala_r(4), 1e-3)]
    for claves, cambio, d in casos:
        g, dA = _fd_ciclo(fun, W2, caso, cambio, d)
        gm = sum(r["isf_media"][k] for k in claves)
        am = sum(r["sensibilidad_amplitud"][k] for k in claves)
        assert abs(gm / g - 1) < 1e-3, (claves, gm, g)
        assert abs(am / dA - 1) < 1e-3, (claves, am, dA)
        assert abs(sum(r["sensibilidad_frecuencia"][k] for k in claves) / (g * r["f0"]) - 1) < 1e-3


def test_desfase_hooge_contra_el_disparo():
    """Desfase con solo 1/f de Hooge (c = 0: L blanca None): Γ̄ y ∂A/∂η de cada resistencia frente al
    ciclo con R·(1 ± δ); Rs1 + Rs2 + Rs3 son la R de la escalera."""
    r = ruido_fase_desfase_real(*D3, gbw="1e5", kf_resistencias="1e-12")
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    assert r["c"] == 0 and all(L is None for _x, L in r["L_dBc_Hz"])
    fun = ciclo_limite_desfase_real
    for claves, i in ((("hooge_Rs1", "hooge_Rs2", "hooge_Rs3"), 0), (("hooge_Rg",), 2), (("hooge_Rf1",), 3),
                      (("hooge_Rf2",), 4)):
        g, dA = _fd_ciclo(fun, D3, {"gbw": "1e5"}, _escala_r(i), 1e-3)
        assert abs(sum(r["isf_media"][k] for k in claves) / g - 1) < 1e-3, (claves, g)
        assert abs(sum(r["sensibilidad_amplitud"][k] for k in claves) / dA - 1) < 1e-3, (claves, dA)


def test_hooge_y_am_en_L():
    """L_1f de Hooge = f0²·ΣΓ̄²·KF/(2Δf³) (KF por resistencia) y L_AM = Σ(∂A/∂η/A)²·KF/(2Δf) hasta
    B_am/10 (None más allá)."""
    kf = {"Rg": "1e-12", "Rf1": "4e-12"}
    r = ruido_fase_wien_real(*W2, gbw="3e4", vos="0.05", kf_resistencias=kf,
                             desplazamientos=("1", "10", "50", "1e3"))
    lim = r["ancho_banda_amplitud_Hz"] / 10
    assert 10 < lim < 50 < 10 * lim < 1e3, lim          # 50 Hz cae entre B_am/10 y B_am
    for (x, l1), (_x, lam) in zip(r["L_1f_dBc_Hz"], r["L_AM_1f_dBc_Hz"]):
        esp = sum(r["isf_media"]["hooge_" + k] ** 2 * float(v) for k, v in kf.items()) * r["f0"] ** 2 / (2 * x ** 3)
        assert abs(l1 - 10 * math.log10(esp)) < 1e-9
        am = sum((r["sensibilidad_amplitud"]["hooge_" + k] / r["A_fund"]) ** 2 * float(v) for k, v in kf.items()) / (2 * x)
        assert (lam is None) == (x > lim)
        if lam is not None:
            assert abs(lam - 10 * math.log10(am)) < 1e-9
    assert set(k for k in r["isf_media"] if k.startswith("hooge_")) == {"hooge_Rg", "hooge_Rf1"}


def test_hooge_entradas_y_rf1_nula():
    with pytest.raises(EntradaInvalida, match="desconocidas"):
        ruido_fase_wien_real(*W2, gbw="3e4", kf_resistencias={"Rx": "1e-12"})
    with pytest.raises(EntradaInvalida, match="≥ 0"):
        ruido_fase_wien_real(*W2, gbw="3e4", kf_resistencias="-1e-12")
    # Rf1 = 0: no hay resistencia ni ruido suyo (antes: división por cero sin capturar)
    r = ruido_fase_wien_real("10000", "16e-9", "10000", "0", "45000", gbw="3e4", ruido_resistencias=True,
                             kf_resistencias="1e-12")
    assert "Rf1" not in r["c_por_fuente"] and "hooge_Rf1" not in r["isf_media"]


def test_c_escala_con_el_cuadrado_de_la_densidad():
    a = ruido_fase_wien_real(*W2, gbw="3e4", en="1e-6")
    b = ruido_fase_wien_real(*W2, gbw="3e4", en="3e-6")
    assert abs(b["c"] / (9 * a["c"]) - 1) < 1e-9
    # y la lorentziana: para Δf ≫ anchura, L = 10·log10(f0²c/Δf²)
    x, L = a["L_dBc_Hz"][-1]
    assert abs(L - 10 * math.log10(a["f0"] ** 2 * a["c"] / x ** 2)) < 1e-6


def test_ruido_sin_fuentes_falla():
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


def test_deriva_de_los_polos_es_el_ciclo_con_los_polos_escalados():
    d = deriva_termica_wien_real("1000", "1.6e-9", "10000", "15000", "10000", gbw="5e6",
                                 polos=("10e6", "20e6"), temperatura="350", tc_polos="-1e-3", tol="1e-5")
    esp = (repr(10e6 * (1 + -1e-3 * 50.0)), repr(20e6 * (1 + -1e-3 * 50.0)))
    assert d["parametros"]["opamp"]["polos"] == esp
    p = d["parametros"]
    b = ciclo_limite_wien_real("1000", "1.6e-9", "10000", "15000", "10000", gbw="5e6", polos=esp,
                               is_=repr(p["is_"]), vt=repr(p["vt"]), vos="0.0", ib_mas="0.0",
                               ib_menos="0.0", tol="1e-5")
    assert d["ciclo"]["A_fund"] == b["A_fund"] and d["ciclo"]["T"] == b["T"]


@pytest.mark.slow  # 3663 s medidos en serie (Linux, 2026-11-22)
def test_deriva_desfase_escalado_y_contra_el_oraculo_nodal(monkeypatch):
    """Prueba propia de ``deriva_termica_desfase_real``: (1) a 320 K con tc de R, C y GBW el ciclo
    es el del motor con los parámetros escalados aquí; (2) dA/dT contra la del oráculo nodal
    independiente (scipy con eventos, ``test_circuits_ci_an36_ciclo_limite_real``) evaluado a
    T ± 1 K con I_s y V_T convertidos; tolerancia 2 % (el oráculo es < 1e-5 en A).

    Una primera versión comparaba con el balance armónico de op-amp ideal y fallaba (−0,0168 frente
    a −0,0214 V/K): en este desfase (Rf1/Rg = 25, cerca de 29) el GBW de 1 MHz ya baja la amplitud
    un 25 % respecto del op-amp ideal, así que esa referencia no vale aquí."""
    import test_circuits_ci_an36_ciclo_limite_real as orac
    DF = ("10000", "10e-9", "10000", "250000", "100000")
    d = deriva_termica_desfase_real(*DF, gbw="1e6", temperatura="320", tc_r="1e-4", tc_c="-5e-5",
                                    tc_gbw="-2e-3", tol="1e-6")
    p = d["parametros"]
    Rs = [repr(float(x) * (1 + 1e-4 * 20.0)) for x in (DF[0], DF[2], DF[3], DF[4])]
    assert [repr(x) for x in p["R"]] == Rs
    b = ciclo_limite_desfase_real(Rs[0], repr(10e-9 * (1 + -5e-5 * 20.0)), Rs[1], Rs[2], Rs[3],
                                  gbw=repr(1e6 * (1 + -2e-3 * 20.0)), is_=repr(p["is_"]), vt=repr(p["vt"]),
                                  vos="0.0", ib_mas="0.0", ib_menos="0.0", tol="1e-6")
    assert d["ciclo"]["A_fund"] == b["A_fund"] and d["ciclo"]["T"] == b["T"]
    e = deriva_termica_desfase_real(*DF, gbw="1e6", temperatura="320", tol="1e-6")
    y0 = [1.02 * v for v in e["ciclo"]["estado_seccion"][:-1]]

    def a_oraculo(T):
        q = parametros_a_temperatura(repr(T), is_="1e-14")
        monkeypatch.setattr(orac, "IS", q["is_"])
        monkeypatch.setattr(orac, "NVT", q["vt"])
        return orac.desfase_oraculo(DF, dict(gbw="1e6"), y0)[0]
    ref = (a_oraculo(321.0) - a_oraculo(319.0)) / 2
    assert e["dA_dT"] is not None and abs(e["dA_dT"] / ref - 1) < 0.02, (e["dA_dT"], ref)


def test_deriva_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="no dé vt"):
        deriva_termica_wien_real(*W2, gbw="3e4", temperatura="310", vt="0.026")
    with pytest.raises(EntradaInvalida, match="paso_t"):
        deriva_termica_wien_real(*W2, gbw="3e4", temperatura="310", paso_t="0")
    with pytest.raises(EntradaInvalida, match="positivas"):
        parametros_a_temperatura("-1")
