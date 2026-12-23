# SPDX-License-Identifier: MIT
"""CI-40: magnéticos, pérdidas, baterías, EMC, acoplamientos, filtros EMI y fiabilidad (CI-PW-15/17/18/21–25).

Oráculos independientes: scipy.special.jv con argumento complejo, numpy.linalg.lstsq, scipy.integrate,
fórmulas cerradas escritas aparte, enumeración con itertools y los ejemplos del spec (§12.8–12.11).
"""
import itertools
import math
import time
from decimal import Decimal

import numpy as np
import pytest
from scipy import integrate, optimize, special

from academic_core.domain.circuits.circuits import magneticos as mg
from academic_core.domain.circuits.circuits import tecnologia as tc
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida

F = float
MU0 = 4e-7 * math.pi


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


def ok(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


# --- PW-15 --------------------------------------------------------------------------------
def test_inductor_spec_y_energia():
    r = mg.calc_inductor("100 uH", "10 A", "100 mm2", "0.3", "60 mm", "2000", "0.8", "6 A")
    ok(r)
    Bmax = 0.8 * 0.3
    N_ideal = 100e-6 * 10 / (Bmax * 100e-6)                                           # spec: N = L·Ipk/(Bmax·Ae)
    assert v(r, "N_ideal") == pytest.approx(N_ideal, rel=1e-12) and v(r, "N") == math.ceil(N_ideal)
    N = v(r, "N")
    assert v(r, "B_con_N") <= Bmax and v(r, "B_con_N") == pytest.approx(100e-6 * 10 / (N * 100e-6), rel=1e-12)
    assert v(r, "lg_aprox") == pytest.approx(MU0 * N ** 2 * 100e-6 / 100e-6, rel=1e-9)  # spec: lg ≈ μ0 N² Ae / L
    # con el núcleo incluido el entrehierro es menor que la aproximación
    lg_exacto = MU0 * 100e-6 * (N ** 2 / 100e-6 - 60e-3 / (MU0 * 2000 * 100e-6))
    assert v(r, "lg") == pytest.approx(lg_exacto, rel=1e-9) and v(r, "lg") < v(r, "lg_aprox")
    assert v(r, "energia") == pytest.approx(0.5 * 100e-6 * 100) and v(r, "AL") == pytest.approx(100e-6 / N ** 2, rel=1e-12)
    assert v(r, "WaAe_min") == pytest.approx(100e-6 * 10 * 6 / (Bmax * 4e6 * 0.4), rel=1e-12)
    # el entrehierro almacena casi toda la energía
    assert v(r, "fraccion_reluctancia_gap") > 0.95


def test_inductor_dominio():
    for malo in (("0 H", "10 A", "100 mm2", "0.3", "60 mm", "2000"), ("100 uH", "10 A", "100 mm2", "0.3", "60 mm", "2000", "1.5"),
                 ("100 uH", "10 A", "100 mm2", "0.3", "60 mm", "0")):
        with pytest.raises(EntradaInvalida):
            mg.calc_inductor(*malo)
    # núcleo sin hueco necesario: L enorme con pocas espiras ⇒ el núcleo solo ya basta
    with pytest.raises(EntradaInvalida):
        mg.calc_inductor("1 uH", "0.01 A", "100 mm2", "0.3", "600 mm", "10")


# --- PW-17 --------------------------------------------------------------------------------
DATOS = [(50e3, 0.1, 2.0e2), (100e3, 0.1, 6.0e2), (100e3, 0.2, 2.8e3), (200e3, 0.2, 9.5e3), (50e3, 0.05, 4.2e1)]


def test_steinmetz_contra_lstsq():
    r = mg.calc_perdidas_magneticos([(str(a), str(b), str(c)) for a, b, c in DATOS], "100 kHz", "0.1", "2e-6", "0.25 mm", "2 A", "10 mohm")
    ok(r)
    A = np.array([[1, math.log(f), math.log(b)] for f, b, _ in DATOS])
    y = np.array([math.log(p) for _, _, p in DATOS])
    (lk, al, be), *_ = np.linalg.lstsq(A, y, rcond=None)
    assert v(r, "k") == pytest.approx(math.exp(lk), rel=1e-9) and v(r, "alfa") == pytest.approx(al, rel=1e-9)
    assert v(r, "beta") == pytest.approx(be, rel=1e-9)
    assert v(r, "Pv") == pytest.approx(math.exp(lk) * 1e5 ** al * 0.1 ** be, rel=1e-9)
    assert v(r, "Pnucleo") == pytest.approx(v(r, "Pv") * 2e-6, rel=1e-12)


def test_steinmetz_datos_colineales_y_pocos():
    for malo in ([(1, 1, 1), (2, 2, 2)], [(1, 1, 1), (2, 2, 4), (3, 3, 9)], [(1, 1, 0), (2, 2, 4), (3, 3, 9)]):
        with pytest.raises(EntradaInvalida):
            mg.calc_perdidas_magneticos([(str(a), str(b), str(c)) for a, b, c in malo])


@pytest.mark.parametrize("f,a", [("1 MHz", "0.5 mm"), ("100 kHz", "0.25 mm"), ("10 kHz", "0.1 mm"), ("1 kHz", "0.5 mm")])
def test_pelicular_contra_scipy_bessel(f, a):
    r = mg.calc_perdidas_magneticos(f=f, a=a)
    ok(r)
    ff = float(f.split()[0]) * {"kHz": 1e3, "MHz": 1e6}[f.split()[1]]
    aa = float(a.split()[0]) * 1e-3
    delta = math.sqrt(2 / (2 * math.pi * ff * MU0 * 5.8e7))
    x = (1 + 1j) / delta * aa
    fr = (x / 2 * special.jv(0, x) / special.jv(1, x)).real
    assert v(r, "FR") == pytest.approx(fr, rel=1e-8) and v(r, "delta") == pytest.approx(delta, rel=1e-6)
    assert v(r, "FR") >= 1.0
    if aa / delta > 3:
        assert v(r, "FR") == pytest.approx(aa / (2 * delta) + 0.25, rel=0.05)           # límite a/(2δ)


def test_profundidad_de_piel_del_spec_y_cobre():
    r = mg.calc_perdidas_magneticos(f="1 MHz", a="0.5 mm", idc="2 A", rdc="10 mohm")
    assert v(r, "delta_um_a_1MHz") == pytest.approx(66, abs=1)                          # spec: ≈ 66 µm a 1 MHz
    assert v(r, "Pcu") == pytest.approx(4 * 0.01 * v(r, "FR"), rel=1e-12)
    bajo = mg.calc_perdidas_magneticos(f="50 Hz", a="0.5 mm")
    assert v(bajo, "FR") == pytest.approx(1.0, abs=1e-4)                                # a 50 Hz casi continua
    with pytest.raises(EntradaInvalida):
        mg.calc_perdidas_magneticos(f="0 Hz", a="1 mm")


# --- PW-18 --------------------------------------------------------------------------------
def test_perdidas_mosfet_y_diodo():
    r = mg.calc_perdidas_semiconductor("10 A", "48 V", "100 kHz", "0.4", "2 A", "10 mohm", "0.006", "100",
                                       "20 ns", "30 ns", "30 nC", "10 V", "200 pF", "0.5 V", "10 mohm")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-perdidas-semiconductor
    ok(r)
    Rt = 0.01 * (1 + 0.006 * 75)
    irms2 = 0.4 * (100 + 4 / 12)
    assert v(r, "Pc") == pytest.approx(irms2 * Rt, rel=1e-12)
    assert v(r, "Psw") == pytest.approx(0.5 * 48 * (9 * 20e-9 + 11 * 30e-9) * 1e5, rel=1e-12)       # solape con I de cada flanco
    assert v(r, "Psw_con_I_medio") == pytest.approx(0.5 * 48 * 10 * 50e-9 * 1e5, rel=1e-12)           # spec: ½VI(tr+tf)f
    assert v(r, "Pg") == pytest.approx(30e-9 * 10 * 1e5, rel=1e-12) and v(r, "Poss") == pytest.approx(0.5 * 200e-12 * 48 ** 2 * 1e5, rel=1e-12)
    assert v(r, "Psw_transiciones_simultaneas") == pytest.approx(v(r, "Psw") / 3, rel=1e-12)
    Pd = 0.5 * 10 * 0.6 + 0.01 * 0.6 * (100 + 4 / 12)
    assert v(r, "Pdiodo") == pytest.approx(Pd, rel=1e-12)
    assert v(r, "Ptot") == pytest.approx(v(r, "Pc") + v(r, "Psw") + v(r, "Pg") + v(r, "Poss") + Pd, rel=1e-12)
    # oráculo scipy de la conducción: ∫ i²R dt sobre la rampa
    I = lambda t: 9 + 2 * t / 4e-6
    pc = integrate.quad(lambda t: I(t) ** 2 * Rt, 0, 4e-6)[0] / 1e-5
    assert v(r, "Pc") == pytest.approx(pc, rel=1e-9)


def test_perdidas_semiconductor_dominio():
    for malo in (("0 A", "48 V", "100 kHz"), ("10 A", "48 V", "100 kHz", "1.2"),
                 ("10 A", "48 V", "100 kHz", "0.4", "0 A", "10 mohm", "0.006", "25", "3 us", "3 us")):
        with pytest.raises(EntradaInvalida):
            mg.calc_perdidas_semiconductor(*malo)


# --- PW-21 --------------------------------------------------------------------------------
def test_bateria_peukert_y_soc():
    r = tc.calc_bateria([(1, 20), (5, 3.5)], i="2", perfil=[(2, 3), (5, 1)], q="40")
    ok(r)
    k = math.log(20 / 3.5) / math.log(5 / 1)
    assert v(r, "k") == pytest.approx(k, rel=1e-12) and v(r, "Cp") == pytest.approx(20, rel=1e-12)       # C = I^k·t
    assert v(r, "t") == pytest.approx(20 / 2 ** k, rel=1e-12) and v(r, "autonomia") == pytest.approx(0.8 * 20 / 2 ** k, rel=1e-12)
    assert v(r, "SOC_final") == pytest.approx(1 - (2 * 3 + 5 * 1) / 40, rel=1e-12)
    assert v(r, "carga_extraida_Ah") == pytest.approx(11)


def test_bateria_capacidad_nominal_y_limites():
    r = tc.calc_bateria(k="1.2", c_h="100", h="20", i="10", q="100")
    ok(r)
    Cp = (100 / 20) ** 1.2 * 20
    assert v(r, "t") == pytest.approx(Cp / 10 ** 1.2, rel=1e-12) and v(r, "capacidad_efectiva_Ah") < 100          # a 10 A rinde menos
    lleno = tc.calc_bateria(perfil=[(10, 5)], q="40")
    assert lleno.sello.veredicto != VERIFICADO and "SOC < 0" in lleno.sello.detalle
    t = tc.calc_bateria(perfil=[(2, 5)], q="40", rint="0.05 ohm", voc_lleno="12.8 V", voc_vacio="11.5 V")
    soc = 1 - 10 / 40
    assert v(t, "Vterminal") == pytest.approx(11.5 + 1.3 * soc - 2 * 0.05, rel=1e-12)
    for malo in (dict(puntos=[(1, 20)]), dict(puntos=[(1, 20), (5, 30)]), dict(puntos=[(1, 20), (1, 10)]),
                 dict(k="0.9", c_h="100"), dict(i="5"), dict(perfil=[(1, 1)]), dict(puntos=[(1, 20), (5, 3.5)], i="0")):
        with pytest.raises(EntradaInvalida):
            tc.calc_bateria(**malo)


# --- PW-22 --------------------------------------------------------------------------------
def test_emc_sumas_y_conversion():
    r = tc.calc_emc_db([60, 60], [0, 0], "64")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-emc-db
    ok(r)
    assert v(r, "suma_nocoherente") == pytest.approx(60 + 10 * math.log10(2), rel=1e-12)            # +3,01 dB
    assert v(r, "suma_coherente") == pytest.approx(60 + 20 * math.log10(2), rel=1e-12)              # en fase: +6,02 dB
    assert v(r, "margen") == pytest.approx(64 - 63.0103, abs=1e-4)
    assert v(r, "dBuV_menos_dBm") == pytest.approx(106.9897, abs=1e-4)                              # spec: ≈ 107


def test_emc_fasores_que_se_anulan_y_dominio():
    with pytest.raises(EntradaInvalida):
        tc.calc_emc_db([60, 60], [0, 180])
    for malo in (dict(), dict(niveles=[60], fases=[0, 1]), dict(f="0 Hz", t="1 mm"), dict(f="1 MHz", t="-1 mm")):
        with pytest.raises(EntradaInvalida):
            tc.calc_emc_db(**malo)


def test_blindaje_spec_y_lamina_exacta():
    r = tc.calc_emc_db(f="1 MHz", t="0.1 mm")
    ok(r)
    delta = 1 / math.sqrt(math.pi * 1e6 * MU0 * 5.8e7)
    assert v(r, "delta_um") == pytest.approx(66, abs=1) and v(r, "delta") == pytest.approx(delta, rel=1e-6)   # spec: 66 µm
    assert v(r, "A") == pytest.approx(8.686 * 0.1e-3 / delta, rel=1e-9)                                       # spec: A = 8,686·t/δ
    # oráculo numpy: transmisión exacta de la lámina con complejos
    w = 2 * math.pi * 1e6
    zm = (1 + 1j) * math.sqrt(w * MU0 / (2 * 5.8e7))
    g = (1 + 1j) / delta
    e0 = 376.730313668
    T = 4 * e0 * zm * np.exp(-g * 0.1e-3) / ((e0 + zm) ** 2 - (e0 - zm) ** 2 * np.exp(-2 * g * 0.1e-3))
    assert v(r, "SE_exacta") == pytest.approx(-20 * math.log10(abs(T)), rel=1e-8)
    assert v(r, "SE") == pytest.approx(v(r, "SE_exacta"), rel=0.02)
    assert v(r, "A") > 8 and v(r, "R") > 100
    fino = tc.calc_emc_db(f="1 MHz", t="1 um")           # t ≪ δ: la absorción es mínima y B no es despreciable
    assert v(fino, "A") < 0.2 and v(fino, "SE_exacta") > 0


# --- PW-23 --------------------------------------------------------------------------------
def test_acoplamiento_capacitivo_inductivo_y_trenzado():
    r = tc.calc_acoplamiento("230 V", "50 Hz", "10 pF", "2 pF", "1 Mohm", "1 uH", "1 A", [1, 1, 1, 1])
    ok(r)
    w = 2 * math.pi * 50
    Vn = 1j * w * 10e-12 * 1e6 * 230 / (1 + 1j * w * 1e6 * 12e-12)
    assert v(r, "Vn_cap") == pytest.approx(abs(Vn), rel=1e-12)
    assert v(r, "fase_cap_grados") == pytest.approx(math.degrees(np.angle(Vn)), rel=1e-9)
    assert v(r, "Vn_cap_baja_frecuencia") == pytest.approx(w * 10e-12 * 1e6 * 230, rel=1e-12)           # spec: ωC_mRV
    assert v(r, "corte_paso_alto_Hz") == pytest.approx(1 / (2 * math.pi * 1e6 * 12e-12), rel=1e-12)
    assert v(r, "Vn_ind") == pytest.approx(w * 1e-6 * 1, rel=1e-12)                                      # spec: ωM·I
    assert v(r, "residuo_trenzado") == 0
    desigual = tc.calc_acoplamiento(areas=[1.0, 0.9, 1.0, 1.0])
    assert 0 < v(desigual, "residuo_trenzado") < 0.1
    # a alta frecuencia el divisor satura: |V_n| → V·C_m/(C_m+C_g)
    alta = tc.calc_acoplamiento("1 V", "100 GHz", "10 pF", "2 pF", "1 Mohm")
    assert v(alta, "Vn_cap") == pytest.approx(10 / 12, rel=1e-3)


def test_acoplamiento_dominio():
    for malo in (dict(cm="1 pF", r="1 kohm"), dict(v="1 V", cm="0 F", r="1 kohm"), dict(m="1 uH"), dict(m="2 H", i="1 A"),
                 dict(areas=[1]), dict(), dict(f="0 Hz", v="1 V", cm="1 pF", r="1 kohm")):
        with pytest.raises(EntradaInvalida):
            tc.calc_acoplamiento(**malo)


# --- PW-24 --------------------------------------------------------------------------------
def test_filtro_emi_contra_numpy():
    r = tc.calc_filtro_emi("10 uH", "1 uF", "50 ohm", "50 ohm", "1 MHz")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-filtro-emi
    ok(r)
    assert v(r, "fc") == pytest.approx(1 / (2 * math.pi * math.sqrt(10e-6 * 1e-6)), rel=1e-12)
    w = 2 * math.pi * 1e6
    Zc, Zl = 1 / (1j * w * 1e-6), 1j * w * 10e-6
    Vo = 50 * (Zc / (Zc + 50)) / (50 * (Zc / (Zc + 50)) + Zl + 50) * 0      # (no usado)
    zpar = 1 / (1 / 50 + 1j * w * 1e-6)
    vo = zpar / (50 + Zl + zpar)
    IL = 20 * math.log10(0.5 / abs(vo))
    assert v(r, "IL") == pytest.approx(IL, rel=1e-9)
    # 40 dB por década muy por encima de f_c
    a, b = tc.calc_filtro_emi("10 uH", "1 uF", f="10 MHz"), tc.calc_filtro_emi("10 uH", "1 uF", f="100 MHz")
    assert v(b, "IL") - v(a, "IL") == pytest.approx(40, abs=0.1)


def test_anti_resonancia_de_condensadores_reales():
    ideal = tc.calc_filtro_emi(condensadores=[("10 uF", "0 ohm", "10 nH"), ("100 nF", "0 ohm", "2 nH")])
    ok(ideal)
    C1, L1, C2, L2 = 10e-6, 10e-9, 100e-9, 2e-9
    fa = math.sqrt((C1 + C2) / (C1 * C2 * (L1 + L2))) / (2 * math.pi)
    assert v(ideal, "f_antiresonancia") == pytest.approx(fa, rel=1e-9)
    assert F(ideal.valor["f_autoresonancia"][0]) == pytest.approx(1 / (2 * math.pi * math.sqrt(L1 * C1)), rel=1e-12)   # spec
    sf = sorted(F(x) for x in ideal.valor["f_autoresonancia"])
    assert sf[0] < v(ideal, "f_antiresonancia") < sf[1]
    # con ESR el pico baja pero sigue en la misma banda; oráculo numpy: máximo de |Z| en una rejilla
    real = tc.calc_filtro_emi(condensadores=[("10 uF", "10 mohm", "10 nH"), ("100 nF", "50 mohm", "2 nH")])
    fs = np.logspace(5.5, 8, 20001)
    zs = []
    for f in fs:
        w = 2 * math.pi * f
        y = 1 / (0.01 + 1j * w * 10e-9 + 1 / (1j * w * 10e-6)) + 1 / (0.05 + 1j * w * 2e-9 + 1 / (1j * w * 100e-9))
        zs.append(abs(1 / y))
    fmax = fs[int(np.argmax(zs))]
    assert v(real, "f_antiresonancia") == pytest.approx(fmax, rel=2e-2)
    assert v(real, "Zpico") > 0 and ideal.valor["Zpico"] is None
    for malo in (dict(), dict(condensadores=[("0 F", "1 ohm", "1 nH")]), dict(l="0 H", c="1 uF")):
        with pytest.raises(EntradaInvalida):
            tc.calc_filtro_emi(**malo)


# --- PW-25 --------------------------------------------------------------------------------
def test_fiabilidad_serie_paralelo_contra_enumeracion():
    est = ("serie", ["a", ("paralelo", ["b", "c"])])
    lam = {"a": 100, "b": 500, "c": 500}
    r = tc.calc_fiabilidad(est, lam, "10000")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-fiabilidad
    ok(r)
    l = {k: x * 1e-9 for k, x in lam.items()}
    ra, rb, rc = (math.exp(-l[k] * 1e4) for k in "abc")
    assert v(r, "R") == pytest.approx(ra * (1 - (1 - rb) * (1 - rc)), rel=1e-12)
    # MTBF por integral de scipy
    # R(t) = e^{−λa t}(e^{−λb t} + e^{−λc t} − e^{−(λb+λc) t}) ⇒ MTBF por integración término a término
    mtbf = 1 / (l["a"] + l["b"]) + 1 / (l["a"] + l["c"]) - 1 / (l["a"] + l["b"] + l["c"])
    assert v(r, "MTBF") == pytest.approx(mtbf, rel=1e-6)


def test_fiabilidad_mtbf_de_un_arbol_contra_integral_numerica():
    # Árbol de cuatro componentes: dos pares en paralelo, en serie. La integral
    # de scipy es independiente de la expansión en exponenciales del dominio.
    est = ("serie", [("paralelo", ["a", "b"]), ("paralelo", ["c", "d"])])
    lam = {"a": 100, "b": 200, "c": 300, "d": 400}
    r = tc.calc_fiabilidad(est, lam, "1000")
    ok(r)
    l = {k: x * 1e-9 for k, x in lam.items()}

    def R(t):
        pa = 1 - (1 - math.exp(-l["a"] * t)) * (1 - math.exp(-l["b"] * t))
        pc = 1 - (1 - math.exp(-l["c"] * t)) * (1 - math.exp(-l["d"] * t))
        return pa * pc

    # Se integra en unidades de 1/λ_min para que el integrando no sea un
    # exponencial de escala 10⁷ (quad no llega al decaimiento si no se escala).
    s = min(l.values())
    mtbf, err = integrate.quad(lambda u: R(u / s) / s, 0, np.inf,
                               epsabs=1e-18, epsrel=1e-12, limit=200)
    assert err < 1e-9 * mtbf
    assert v(r, "MTBF") == pytest.approx(mtbf, rel=1e-10)


def test_fiabilidad_serie_arrhenius_y_dominio():
    r = tc.calc_fiabilidad(("serie", ["a", "b"]), {"a": 100, "b": 50}, "8760", "0.7", "328", "398")
    ok(r)
    assert v(r, "lambda_equiv") == pytest.approx(150e-9, rel=1e-12) and v(r, "MTBF") == pytest.approx(1 / 150e-9, rel=1e-8)
    assert v(r, "R") == pytest.approx(math.exp(-150e-9 * 8760), rel=1e-12)
    AF = math.exp(0.7 / 8.617333262e-5 * (1 / 328 - 1 / 398))
    assert v(r, "AF") == pytest.approx(AF, rel=1e-6) and v(r, "AF") > 1
    # redundancia de n iguales: MTBF = (1/λ)·Σ 1/k
    par = tc.calc_fiabilidad(("paralelo", ["x", "y", "z"]), {"x": 1000, "y": 1000, "z": 1000}, "1000")
    ok(par)
    assert v(par, "MTBF") == pytest.approx(1 / 1e-6 * (1 + 1 / 2 + 1 / 3), rel=1e-5)
    for malo in (("serie", ["a"]), ):
        with pytest.raises(EntradaInvalida):
            tc.calc_fiabilidad(malo, {}, "100")
    for malo in (dict(lambdas={"a": 0}), dict(lambdas={"a": 1}, t="-1"), dict(lambdas={"a": 1}, t="1", unidad="X"),
                 dict(lambdas={"a": 1}, t="1", ea="0.7", tu="300", ts="0")):
        kw = {"estructura": "a", "lambdas": {"a": 1}, "t": "1"}
        kw.update(malo)
        with pytest.raises(EntradaInvalida):
            tc.calc_fiabilidad(**kw)


@pytest.mark.perf
def test_el_filtro_emi_con_esr_baja_de_50_ms():
    """F13 (§19.3): la rejilla logarítmica de 601 puntos elevaba a `Decimal(k)/600`
    en cada punto; ahora se construye multiplicando por la razón (una potencia).
    El 2026-12-03 la entrada con ESR tardaba 100 ms en el equipo de referencia;
    con el cambio queda por debajo de 50 ms. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        tc.calc_filtro_emi(condensadores=[("10 uF", "10 mohm", "10 nH"),
                                          ("100 nF", "50 mohm", "2 nH")])
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


@pytest.mark.perf
def test_la_fiabilidad_baja_de_50_ms():
    """F13 (§19.3): el MTBF se integraba con 2 000 evaluaciones de Gauss y cada una
    recalculaba `exp(−λt)` por componente. Ahora `R(t)` se expande en
    exponenciales y se integra término a término, exacto y sin cuadratura.
    El 2026-12-03 la entrada serie+Arrhenius tardaba 98 ms en el equipo de
    referencia; ahora es una fracción de milisegundo. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        tc.calc_fiabilidad(("serie", ["a", "b"]), {"a": 100, "b": 50}, "8760", "0.7", "328", "398")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


@pytest.mark.perf
def test_las_perdidas_magneticas_bajan_de_50_ms():
    """F13 (§19.3): los dos contrastes numéricos gastaban el 99 % del tiempo.

    * Las tres integrales radiales de J₀ reconstruían el mismo J₀(γr) en cada nodo
      (60 paneles × 5 puntos × 3 integrales × 2 Bessel por nodo) y la serie de J_n
      llamaba a ``abs()`` —una raíz— solo para comprobar la convergencia del término.
    * La integral de difusión de Dowell usaba 40 + 8Δ paneles por capa y dos
      ``exp`` complejas (cada una con su seno y coseno) por nodo.

    Ahora las tres integrales radiales comparten la evaluación y convergen con 16
    paneles (error ≤ 7e-12 frente a 400, hasta a/δ = 40; el contraste acepta 1e-8),
    la serie compara el módulo al cuadrado y la difusión usa ⌈1.5Δ⌉ paneles (error
    ≲ 1e-11 frente a 160 para 0,02 ≤ Δ ≤ 20; acepta 1e-9) y un solo exp/seno/coseno.
    Las 20 salidas comparadas son idénticas (valor, veredicto, detalle y traza).
    El 2026-12-02 la peor entrada tardaba 630 ms en el equipo de referencia; aquí
    ``HEAD`` tarda 441–1 239 ms y ahora 9–24 ms. Se toma el mejor de 3.
    """
    casos = (
        dict(f="1 MHz", a="0.5 mm"),                                     # peor pelicular
        dict(f="200 kHz", capas=5, diametro="0.4 mm", porosidad="0.7"),
        dict(f="100 kHz", capas=3, espesor="0.4427 mm"),
        dict(datos=[(str(a), str(b), str(c)) for a, b, c in
                    [(20e3, 0.05, 3e4), (50e3, 0.1, 2.5e5), (100e3, 0.2, 4e6),
                     (200e3, 0.1, 5e6), (400e3, 0.05, 1.2e7)]],
             f="100 kHz", b="0.1", vol="2e-6", a="0.25 mm", idc="2 A", rdc="10 mohm"),
    )
    for kw in casos:
        mejor = float("inf")
        for _ in range(3):
            t0 = time.perf_counter()
            r = mg.calc_perdidas_magneticos(**kw)
            mejor = min(mejor, time.perf_counter() - t0)
        assert r.sello.veredicto == VERIFICADO, (kw, r.sello.detalle)
        assert mejor < 0.050, (kw, mejor)
