# SPDX-License-Identifier: MIT
"""CI-42: rectificadores de precisión, log/antilog, figura de ruido, bandgap y reguladores (CI-AN-34/35/47/48/49).

Oráculos independientes: curvas escritas a mano con numpy, scipy.optimize (inversión de Shockley, mínimos),
itertools (esquinas de tolerancias) y los ejemplos del spec (§10.9, §10.12, §10.13).
"""
import math
from decimal import Decimal
from itertools import product

import numpy as np
import pytest
from scipy import optimize

from academic_core.domain.circuits.circuits import no_lineales_an as nl
from academic_core.domain.circuits.circuits.calc_dispositivos import VT_300
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida

F = float
VT = F(VT_300)
K_B, Q_C = 1.380649e-23, 1.602176634e-19


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


def ok(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


# --- AN-34 ---------------------------------------------------------------------------------
VI = [-5, -2, -0.5, -0.01, 0, 0.01, 0.5, 2, 5]


def test_media_onda_y_completa():
    m = nl.calc_rectificador_precision("media", "10 kohm", "20 kohm", VI)
    assert m.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-rectificador-precision
    ok(m)
    for x, y in m.valor["curva"]:
        assert F(y) == pytest.approx(-2 * min(F(x), 0.0) if F(x) < 0 else 0.0, abs=1e-12)
    c = nl.calc_rectificador_precision("completa", "10 kohm", "10 kohm", VI)
    ok(c)
    for x, y in c.valor["curva"]:
        assert F(y) == pytest.approx(abs(F(x)), abs=1e-12)
    assert len(m.valor["regiones"]) == 2 and "D2" in m.valor["regiones"][1][0]


def test_limitador_con_zener():
    r = nl.calc_rectificador_precision("limitador", "10 kohm", "100 kohm", VI, vgamma="0.7 V", vz="5.1 V")
    ok(r)
    VL, k = 5.8, 10.0
    for x, y in r.valor["curva"]:
        assert F(y) == pytest.approx(float(np.clip(-k * F(x), -VL, VL)), abs=1e-12)
    # umbral de entrada del recorte = (V_z + V_γ)/(R_f/R_1)
    assert any("0.58" in str(t[0]) for t in r.valor["regiones"])
    # sin Vγ el recorte es en V_z
    r0 = nl.calc_rectificador_precision("limitador", "10 kohm", "100 kohm", [1], vgamma="0 V", vz="5.1 V")
    assert F(r0.valor["curva"][0][1]) == pytest.approx(-5.1)


def test_rectificador_dominio():
    for malo in (("otro", "1 kohm", "1 kohm", [1]), ("media", "0 ohm", "1 kohm", [1]), ("media", "1 kohm", "1 kohm", []),
                 ("limitador", "1 kohm", "1 kohm", [1], "0.7 V", "0 V")):
        with pytest.raises(EntradaInvalida):
            nl.calc_rectificador_precision(*malo)


# --- AN-35 ---------------------------------------------------------------------------------
def test_log_contra_inversion_scipy():
    r = nl.calc_log_antilog("log", "10 kohm", "1e-14 A", vi="1 V", dt="10")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-log-antilog
    ok(r)
    I = 1.0 / 1e4
    vd = optimize.brentq(lambda x: 1e-14 * (math.exp(x / VT) - 1) - I, 0, 1.5, xtol=1e-15)
    assert v(r, "Vo") == pytest.approx(-vd, rel=1e-9)
    assert v(r, "Vo_aprox") == pytest.approx(-VT * math.log(I / 1e-14), rel=1e-12)       # spec: −V_T ln(V_i/(R I_s))
    assert abs(v(r, "error_aprox")) < 1e-9                                                  # el «+1» importa ~I_s/I
    # deriva con la temperatura: V_o ≈ −(kT/q)·ln(V_i/(R·I_s(T))) con I_s ∝ T³e^{−E_g/kT}
    T1 = 310.0
    Is1 = 1e-14 * (T1 / 300) ** 3 * math.exp(-(1.12 * Q_C / K_B) * (1 / T1 - 1 / 300))
    vo1 = -(K_B * T1 / Q_C) * math.log(I / Is1 + 1)
    assert v(r, "Vo_T2") == pytest.approx(vo1, rel=1e-9) and v(r, "deriva_T") == pytest.approx(vo1 - v(r, "Vo"), rel=1e-9)


def test_antilog_y_multiplicador():
    a = nl.calc_log_antilog("antilog", "10 kohm", "1e-14 A", vi="0.5 V")
    ok(a)
    assert v(a, "Vo") == pytest.approx(-1e4 * 1e-14 * (math.exp(0.5 / VT) - 1), rel=1e-9)
    m = nl.calc_log_antilog("multiplicador", "100 kohm", "1e-14 A", vx="2 V", vy="3 V", vref="1 V", dt="10")
    ok(m)
    assert v(m, "Vo") == pytest.approx(6.0, rel=1e-8) and v(m, "Vo_aprox") == pytest.approx(6.0)        # V_xV_y/V_ref
    # el multiplicador es casi insensible a la temperatura (I_s y V_T se cancelan); un log solo, no
    lg = nl.calc_log_antilog("log", "100 kohm", "1e-14 A", vi="2 V", dt="10")
    assert abs(v(m, "deriva_T")) < 1e-5 * 6 and abs(v(lg, "deriva_T")) > 1e-3


def test_log_antilog_dominio():
    for malo in (dict(modo="otro", r="1 kohm", is_="1e-14 A"), dict(modo="log", r="1 kohm", is_="1e-14 A"),
                 dict(modo="log", r="1 kohm", is_="1e-14 A", vi="-1 V"), dict(modo="multiplicador", r="1 kohm", is_="1e-14 A", vx="1 V"),
                 dict(modo="log", r="0 ohm", is_="1e-14 A", vi="1 V"), dict(modo="log", r="1 kohm", is_="1e-14 A", vi="1 V", t="0")):
        with pytest.raises(EntradaInvalida):
            nl.calc_log_antilog(**malo)


# --- AN-47 ---------------------------------------------------------------------------------
def test_ruido_de_amplificador_y_rs_optima():
    r = nl.calc_figura_ruido("5e-9", "1e-12", "1 kohm", "290")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-figura-ruido
    ok(r)
    en, inn, Rs, kT = 5e-9, 1e-12, 1e3, K_B * 290
    F_ = 1 + (en ** 2 + inn ** 2 * Rs ** 2) / (4 * kT * Rs)
    assert v(r, "F") == pytest.approx(F_, rel=1e-12) and v(r, "NF") == pytest.approx(10 * math.log10(F_), rel=1e-12)
    assert v(r, "Te") == pytest.approx(290 * (F_ - 1), rel=1e-12)
    res = optimize.minimize_scalar(lambda x: 1 + (en ** 2 + inn ** 2 * x ** 2) / (4 * kT * x), bounds=(10, 1e6), method="bounded",
                                   options={"xatol": 1e-8})
    assert v(r, "Rs_opt") == pytest.approx(en / inn, rel=1e-12) and res.x == pytest.approx(en / inn, rel=1e-4)
    assert v(r, "F_min") == pytest.approx(1 + en * inn / (2 * kT), rel=1e-12)


def test_friis_contra_recursion_numpy():
    etapas = [("2", "100"), ("10", "10"), ("5", "1")]
    r = nl.calc_figura_ruido(etapas=etapas)
    ok(r)
    F1, F2, F3, G1, G2 = 2.0, 10.0, 5.0, 100.0, 10.0
    assert v(r, "F_cascada") == pytest.approx(F1 + (F2 - 1) / G1 + (F3 - 1) / (G1 * G2), rel=1e-12)      # spec: Friis
    assert v(r, "Te_cascada") == pytest.approx(290 * (v(r, "F_cascada") - 1), rel=1e-12)
    assert r.valor["domina_primera_etapa"] is True
    # orden inverso: la etapa ruidosa delante empeora la cascada
    inv = nl.calc_figura_ruido(etapas=list(reversed(etapas)))
    assert v(inv, "F_cascada") > v(r, "F_cascada")
    for malo in (dict(etapas=[("0.5", "10")]), dict(etapas=[("2", "0")]), dict(etapas=[]), dict(), dict(en="1e-9", rs="1 kohm"),
                 dict(en="1e-9", in_="1e-12", rs="1 kohm", t="0")):
        with pytest.raises(EntradaInvalida):
            nl.calc_figura_ruido(**malo)


# --- AN-48 ---------------------------------------------------------------------------------
def test_bandgap_ejemplo_del_spec():
    r = nl.calc_bandgap("0.65 V", "-2 mV", "300", "8")
    ok(r)
    kq = K_B / Q_C
    assert v(r, "K_opt") == pytest.approx(0.002 / kq, rel=1e-12) and v(r, "K_opt") == pytest.approx(23.2, abs=0.05)     # spec: K ≈ 23,2
    assert v(r, "Vref_opt") == pytest.approx(0.65 + 23.2 * 0.02585, abs=2e-3) and v(r, "Vref_opt") == pytest.approx(1.25, abs=0.01)
    assert v(r, "R2_R1_opt") == pytest.approx(v(r, "K_opt") / math.log(8), rel=1e-12)


def test_bandgap_fisica_contra_diferencias_finitas():
    r = nl.calc_bandgap("0.65 V", "-2 mV", "300", "8")
    Is0, Ic, Eg, XTI, T0 = 1e-15, 1e-5, 1.12, 3.0, 300.0

    def vbe(T):
        Is = Is0 * (T / T0) ** XTI * math.exp(-(Eg * Q_C / K_B) * (1 / T - 1 / T0))
        return K_B * T / Q_C * math.log(Ic / Is + 1)
    d = (vbe(T0 + 0.01) - vbe(T0 - 0.01)) / 0.02
    assert v(r, "dVBEdT_fisico") == pytest.approx(d, rel=1e-5) and -2.1e-3 < d < -1.9e-3                       # ≈ −2 mV/K
    Kf = v(r, "K_opt_fisico")
    vref = lambda T: vbe(T) + Kf * K_B * T / Q_C
    assert abs((vref(T0 + 0.01) - vref(T0 - 0.01)) / 0.02) < 1e-9                                              # deriva nula en T₀
    Ts = np.linspace(233.15, 398.15, 41)
    exc = max(vref(T) for T in Ts) - min(vref(T) for T in Ts)
    assert v(r, "excursion_fisica_mV") == pytest.approx(exc * 1e3, rel=1e-6) and exc < 0.01                    # curvatura residual de unos mV
    assert v(r, "Vref_fisico") == pytest.approx(vref(T0), rel=1e-9) and 1.15 < vref(T0) < 1.3


def test_bandgap_con_resistencias_y_dominio():
    r = nl.calc_bandgap("0.65 V", "-2 mV", "300", "8", "10.9")
    assert v(r, "K") == pytest.approx(10.9 * math.log(8), rel=1e-12)
    assert v(r, "TC") == pytest.approx(-2e-3 + v(r, "K") * K_B / Q_C, rel=1e-9) and abs(v(r, "TC")) < 1e-3     # sin compensar del todo
    for malo in (dict(vbe="0 V"), dict(dvbe_dt="2 mV"), dict(n="1"), dict(n="8", r2_r1="-1")):
        with pytest.raises(EntradaInvalida):
            nl.calc_bandgap(**malo)
    # una pendiente de V_BE incompatible con la física de Shockley no se certifica
    raro = nl.calc_bandgap(dvbe_dt="-20 mV")
    assert raro.sello.veredicto != VERIFICADO and "FUERA DE RANGO" in raro.sello.detalle


# --- AN-49 ---------------------------------------------------------------------------------
def test_regulador_zener():
    r = nl.calc_regulador("zener", "12 V", "10 mA", "14 V", "20 mA", "5.1 V", "10 ohm", "220 ohm")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-regulador
    ok(r)
    Vz, rz, R = 5.1, 10.0, 220.0
    vo = lambda vin, io: Vz + rz * (((vin - Vz) / R - io) / (1 + rz / R))
    assert v(r, "Vo") == pytest.approx(vo(12, 0.01), rel=1e-12)
    assert v(r, "reg_linea") == pytest.approx(rz / (R + rz), rel=1e-12) and v(r, "Rout") == pytest.approx(R * rz / (R + rz), rel=1e-12)
    assert (vo(14, 0.01) - vo(12, 0.01)) / 2 == pytest.approx(v(r, "reg_linea"), rel=1e-9)
    assert (vo(12, 0.02) - vo(12, 0.01)) / 0.01 == pytest.approx(v(r, "reg_carga"), rel=1e-9)
    assert v(r, "Vo") > 5.1
    with pytest.raises(EntradaInvalida):
        nl.calc_regulador("zener", "5.5 V", "100 mA", vz="5.1 V", rz="10 ohm", r="220 ohm")          # sale de ruptura


def test_regulador_serie_contra_numpy_y_esquinas():
    r = nl.calc_regulador("serie", "12 V", "100 mA", "14 V", "200 mA", vref="2.5 V", r1="10 kohm", r2="10 kohm")
    ok(r)
    Vref, R1, R2, A, Ro, kf = 2.5, 1e4, 1e4, 1e5, 0.5, 0.01
    beta = R2 / (R1 + R2)
    # nodal en numpy: incógnitas (V_o) con la fuente controlada; ecuación lineal en V_o
    den = 1 + A * beta + Ro / (R1 + R2)
    vo = lambda vin, io: (A * Vref + kf * vin - io * Ro) / den
    assert v(r, "Vo") == pytest.approx(vo(12, 0.1), rel=1e-12) and v(r, "Vo_ideal") == pytest.approx(5.0, rel=1e-12)
    assert v(r, "reg_linea") == pytest.approx(kf / den, rel=1e-12) and v(r, "Rout") == pytest.approx(Ro / den, rel=1e-12)
    assert v(r, "Rout") < Ro / 1e4                                                                       # el lazo mejora ~1+Aβ veces
    # esquinas exhaustivas de tolerancia ±1 % en Vref, R1 y R2
    esq = [vo_ := (A * Vref * (1 + a) + kf * 12 - 0.1 * Ro) / (1 + A * (R2 * (1 + c) / (R1 * (1 + b) + R2 * (1 + c))) + Ro / (R1 * (1 + b) + R2 * (1 + c)))
           for a, b, c in product((-0.01, 0.01), repeat=3)]
    pc = r.valor["peor_caso"]
    assert F(pc["Vo_max"]) == pytest.approx(max(esq), rel=1e-12) and F(pc["Vo_min"]) == pytest.approx(min(esq), rel=1e-12)
    assert F(pc["cota_sensibilidades"]) == pytest.approx((max(esq) - min(esq)) / 2, rel=0.01)


def test_regulador_dominio():
    for malo in (("otro", "12 V", "1 A"), ("zener", "12 V", "1 A"), ("serie", "12 V", "1 A", None, None, None, "0 ohm", None, "2.5 V"),
                 ("serie", "0 V", "1 A"), ("zener", "12 V", "-1 A")):
        with pytest.raises(EntradaInvalida):
            nl.calc_regulador(*[x for x in malo])
