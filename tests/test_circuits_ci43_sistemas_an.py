# SPDX-License-Identifier: MIT
"""CI-43: PLL, DAC, INL/DNL, antialiasing y S&H (CI-AN-50/52/54/55/56); AN-04/05/10 con los ejemplos del spec.

Oráculos independientes: scipy.signal (step, buttord), numpy (roots, polyfit, solve), itertools y los ejemplos
numéricos del spec (§10.14, §10.15, §10.17, §9.8).
"""
import math
from decimal import Decimal

import numpy as np
import pytest
from scipy import signal

from academic_core.domain.circuits.circuits import etapas as et
from academic_core.domain.circuits.circuits import polarizacion_bjt as pb
from academic_core.domain.circuits.circuits import calc_dispositivos as cd
from academic_core.domain.circuits.circuits import sistemas_an as sa
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida

F = float


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


def ok(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


KO = str(2 * math.pi * 1e5)


# --- AN-50 ---------------------------------------------------------------------------------
def test_pll_ejemplo_del_spec():
    r = sa.calc_pll("0.4 V/rad", KO, "2 us")
    ok(r)
    assert v(r, "Kv") == pytest.approx(2.51e5, rel=2e-3)                                             # K_v = K_dK_o
    assert v(r, "wn") == pytest.approx(3.545e5, rel=1e-3) and v(r, "fn") == pytest.approx(56.4e3, rel=2e-3)     # ω_n y f_n
    assert v(r, "zeta") == pytest.approx(0.705, abs=1e-3)
    assert v(r, "hold") == pytest.approx(v(r, "Kv") * math.pi / 2, rel=1e-12)                        # K_vθ_max
    assert r.valor["engancha_0.9"] is True and r.valor["engancha_1.2"] is True


def test_pll_contra_scipy_y_polinomio():
    r = sa.calc_pll("0.4 V/rad", KO, "2 us", simula=False)
    Kv, tau = 0.4 * 2 * math.pi * 1e5, 2e-6
    polos = np.roots([tau, 1, Kv])                                       # τs² + s + K_v = 0
    wn = abs(polos[0])
    assert v(r, "wn") == pytest.approx(wn, rel=1e-9) and v(r, "zeta") == pytest.approx(-polos[0].real / wn, rel=1e-9)
    t, y = signal.step(signal.TransferFunction([Kv], [tau, 1, Kv]), T=np.linspace(0, 4e-5, 200001))
    assert v(r, "sobreimpulso") == pytest.approx(y.max() - 1, abs=2e-4)                              # M_p = exp(−πζ/√(1−ζ²))
    assert "sin simulación" in r.sello.detalle


def test_pll_sintetizador_detector_senoidal_y_dominio():
    s = sa.calc_pll("0.4 V/rad", KO, "2 us", n="8", simula=False)
    assert v(s, "wn") == pytest.approx(math.sqrt(0.4 * 2 * math.pi * 1e5 / (8 * 2e-6)), rel=1e-12)  # ω_n = √(K_v/(Nτ))
    sen = sa.calc_pll("0.4 V/rad", KO, "2 us", detector="senoidal")
    ok(sen)
    assert v(sen, "hold") == pytest.approx(v(sen, "Kv"), rel=1e-12)                                  # sen θ ≤ 1
    for malo in (("0 V/rad", KO, "2 us"), ("0.4 V/rad", KO, "0 s"), ("0.4 V/rad", KO, "2 us", "0")):
        with pytest.raises(EntradaInvalida):
            sa.calc_pll(*malo)
    with pytest.raises(EntradaInvalida):
        sa.calc_pll("0.4 V/rad", KO, "2 us", detector="x")


# --- AN-52 ---------------------------------------------------------------------------------
def test_dac_r2r_ejemplo_del_spec():
    r = sa.calc_dac("r2r", "8", "5 V", "163")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-dac
    ok(r)
    assert v(r, "Vo") == pytest.approx(-163 / 256 * 5, rel=1e-12) and v(r, "Vo_magnitud") == pytest.approx(3.184, abs=1e-3)
    assert v(r, "LSB") == pytest.approx(5 / 256, rel=1e-12) and bin(163) == "0b10100011"
    assert v(r, "Vfs") == pytest.approx(5 * 255 / 256, rel=1e-12)
    assert [F(x) for x in r.valor["pesos"]] == [pytest.approx(2.0 ** (k - 8)) for k in range(8)]
    assert v(r, "INL_max") == 0 and v(r, "DNL_max") == 0 and r.valor["monotono"] is True


def ladder_numpy(N, R, desv):
    pesos = []
    for bit in range(N):
        A = np.zeros((N, N)); b = np.zeros(N)
        for k in range(N):
            g = 1 / (2 * R * (1 + desv.get(("leg", k), 0)))
            A[k, k] += g
            if k == bit:
                b[k] += g
            if k + 1 < N:
                gs = 1 / (R * (1 + desv.get(("ser", k), 0)))
                A[k, k] += gs; A[k + 1, k + 1] += gs; A[k, k + 1] -= gs; A[k + 1, k] -= gs
        A[0, 0] += 1 / (2 * R * (1 + desv.get(("term", 0), 0)))
        pesos.append(np.linalg.solve(A, b)[N - 1])
    return pesos


def test_dac_tolerancias_contra_numpy():
    desv = {("ser", 3): 0.01, ("leg", 5): -0.02}
    r = sa.calc_dac("r2r", "8", "5 V", "163", desviaciones=desv, tol="0.01")
    ok(r)
    w = ladder_numpy(8, 1e4, desv)
    assert [F(x) for x in r.valor["pesos"]] == [pytest.approx(x, rel=1e-10) for x in w]
    cod = sum(w[b] for b in range(8) if (163 >> b) & 1)
    assert v(r, "Vo_real") == pytest.approx(-5 * cod, rel=1e-10)
    vals = np.array([sum(w[b] for b in range(8) if (c >> b) & 1) for c in range(256)])
    lsb = (vals[-1] - vals[0]) / 255
    inl = np.abs((vals - vals[0]) / lsb - np.arange(256)).max()
    dnl = np.abs(np.diff(vals) / lsb - 1).max()
    assert v(r, "INL_max") == pytest.approx(inl, rel=1e-8) and v(r, "DNL_max") == pytest.approx(dnl, rel=1e-8)
    assert v(r, "INL_peor_esquina_hallada") > 0 and "INFERIOR" in r.valor["nota_peor_caso"]
    # el error de un solo bit MSB desviado 1 % rompe la monotonía a mitad de escala solo si DNL < −1
    grande = sa.calc_dac("r2r", "8", "5 V", desviaciones={("ser", 6): 0.5})
    assert grande.valor["monotono"] is False or v(grande, "DNL_max") > 0.5


def test_dac_ponderado_y_dominio():
    r = sa.calc_dac("ponderado", "8", "5 V", "163", desviaciones={("w", 7): "0.005"})
    ok(r)
    assert v(r, "Vo") == pytest.approx(-5 * 163 / 256, rel=1e-12)
    w7 = 1 / (1 + 0.005) * 0.5
    assert F(r.valor["pesos"][7]) == pytest.approx(w7, rel=1e-12)
    assert v(r, "error_codigo_LSB") != 0
    for malo in (("otro", "8", "5 V"), ("r2r", "0", "5 V"), ("r2r", "13", "5 V"), ("r2r", "8", "0 V"), ("r2r", "8", "5 V", "256"),
                 ("r2r", "8", "5 V", "-1")):
        with pytest.raises(EntradaInvalida):
            sa.calc_dac(*malo)


# --- AN-54 ---------------------------------------------------------------------------------
TAB = ["0", "1.02", "1.95", "3.1", "3.9", "5.2", "5.9", "7.1"]


def test_inl_dnl_extremos_contra_numpy():
    r = sa.calc_inl_dnl("dac", TAB)
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-inl-dnl
    ok(r)
    y = np.array([float(t) for t in TAB]); c = np.arange(8)
    lsb = (y[-1] - y[0]) / 7
    assert v(r, "LSB") == pytest.approx(lsb, rel=1e-12)
    assert [F(x) for x in r.valor["INL"]] == [pytest.approx(x, abs=1e-12) for x in (y - (y[0] + lsb * c)) / lsb]
    assert [F(x) for x in r.valor["DNL"]] == [pytest.approx(x, abs=1e-12) for x in np.diff(y) / lsb - 1]
    assert v(r, "INL_max") == pytest.approx(np.abs((y - (y[0] + lsb * c)) / lsb).max(), rel=1e-12)
    assert r.valor["monotono"] is True


def test_inl_dnl_minimos_cuadrados_y_codigos_perdidos():
    tab = ["0", "1.02", "1.95", "3.1", "3.9", "3.9", "5.9", "7.1"]               # dos códigos con la misma transición
    r = sa.calc_inl_dnl("adc", tab, "minimos_cuadrados")
    ok(r)
    y = np.array([float(t) for t in tab]); c = np.arange(8)
    pend, ord_ = np.polyfit(c, y, 1)
    assert v(r, "LSB") == pytest.approx(pend, rel=1e-10)
    assert F(r.valor["INL_pos"]) == pytest.approx(((y - (ord_ + pend * c)) / pend).max(), abs=1e-10)
    assert r.valor["codigos_perdidos"] == [4]                                    # ancho de transición nulo entre 4 y 5
    dac = sa.calc_inl_dnl("dac", ["0", "1", "0.5", "3", "4"])                    # un escalón hacia atrás: no monótono
    assert dac.valor["monotono"] is False and 1 in dac.valor["no_monotonos"]
    for malo in (("otro", TAB), ("dac", TAB, "x"), ("dac", ["0", "1"]), ("dac", ["5", "4", "3", "2"])):
        with pytest.raises(EntradaInvalida):
            sa.calc_inl_dnl(*malo)


# --- AN-55 ---------------------------------------------------------------------------------
def test_antialias_contra_buttord():
    r = sa.calc_antialias("48 kHz", "20 kHz", "60", "3.0103", "30 kHz")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-antialias
    ok(r)
    n, _ = signal.buttord(2 * math.pi * 20e3, 2 * math.pi * 28e3, 3.0103, 60, analog=True)
    assert v(r, "n") == n == 21
    assert v(r, "f_plegado") == 24000 and v(r, "f_alias") == pytest.approx(18000) and r.valor["aliasa"] is True
    assert v(r, "atenuacion_fs_fB") >= 60 and v(r, "atenuacion_fB") == pytest.approx(3.0103, abs=1e-6)
    # oráculo scipy de la atenuación real del Butterworth de orden n con la f_c hallada
    b, a = signal.butter(int(v(r, "n")), 2 * math.pi * v(r, "fc"), analog=True)
    w, h = signal.freqs(b, a, worN=[2 * math.pi * 28e3])
    assert -20 * math.log10(abs(h[0])) == pytest.approx(v(r, "atenuacion_fs_fB"), rel=1e-5)


def test_antialias_sobremuestreo_baja_el_orden_y_dominio():
    bajo = sa.calc_antialias("48 kHz", "20 kHz", "60")
    alto = sa.calc_antialias("200 kHz", "20 kHz", "60")
    assert v(alto, "n") < v(bajo, "n") and v(alto, "n") == signal.buttord(2 * math.pi * 20e3, 2 * math.pi * 180e3, 3.0103, 60, analog=True)[0]
    for malo in (("48 kHz", "30 kHz", "60"), ("48 kHz", "20 kHz", "2", "3"), ("0 Hz", "20 kHz", "60"), ("48 kHz", "20 kHz", "-1")):
        with pytest.raises(EntradaInvalida):
            sa.calc_antialias(*malo)


# --- AN-56 ---------------------------------------------------------------------------------
def test_interruptor_y_sample_hold():
    r = sa.calc_interruptor_sh("100 ohm", "10 kohm", "1 nF", "1 kohm", "10 pA", "12", "5 V", "1 ms", "5 pC", "0.1 pF", "1 MHz")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-interruptor-sh
    ok(r)
    assert v(r, "ganancia_Ron") == pytest.approx(1e4 / (1e4 + 100), rel=1e-12)
    assert v(r, "droop") == pytest.approx(10e-12 / 1e-9, rel=1e-12) and v(r, "error_hold") == pytest.approx(10e-12 * 1e-3 / 1e-9, rel=1e-12)
    tau = 1100 * 1e-9
    assert v(r, "t_adquisicion") == pytest.approx(tau * math.log(5 / (5 / 4096 / 2)), rel=1e-12)       # τ·ln(2^(N+1))
    assert v(r, "dV_inyeccion") == pytest.approx(5e-12 / 1e-9, rel=1e-12)
    assert v(r, "feedthrough") == pytest.approx(0.1 / 1000.1, rel=1e-12) and v(r, "feedthrough_dB") == pytest.approx(20 * math.log10(0.1 / 1000.1), rel=1e-9)
    assert v(r, "Ron_max_para_LSB") == pytest.approx(1e4 * (5 / 4096 / 2) / (5 - 5 / 4096 / 2), rel=1e-12)
    for malo in (("0 ohm", "10 kohm"), ("100 ohm", "0 ohm"), ("100 ohm", "10 kohm", "0 F"), ("100 ohm", "10 kohm", "1 nF", "1 kohm", "-1 A"),
                 ("100 ohm", "10 kohm", "1 nF", "1 kohm", "0 A", "0")):
        with pytest.raises(EntradaInvalida):
            sa.calc_interruptor_sh(*malo)


# --- AN-04 / AN-05 / AN-10 con los ejemplos del spec (§9.8, §10.2) --------------------------------
def test_an04_ec_con_y_sin_re_ejemplo_del_spec():
    q = cd.calc_bjt_q("12 V", "47 kohm", "10 kohm", "2.2 kohm", "1 kohm", "150")
    assert F(q.valor["IC"]) == pytest.approx(1.324e-3, abs=2e-6) and F(q.valor["VCE"]) == pytest.approx(7.755, abs=1e-3)
    desacoplada = et.calc_ec_re_parcial("150", "1.324 mA", "2.2 kohm", "inf", "0 ohm")
    ok(desacoplada)
    assert v(desacoplada, "Gv") == pytest.approx(-112.7, abs=0.1)                                     # spec: A_v = −112,7
    sin = et.calc_ec_re_parcial("150", "1.324 mA", "2.2 kohm", "inf", "1 kohm")
    ok(sin)
    assert v(sin, "Gv") == pytest.approx(-2.2 / (0.0195 + 1), rel=0.04)                              # spec: ≈ −RC/(r_e + R_E) = −2,16
    assert abs(v(sin, "Gv")) < abs(v(desacoplada, "Gv")) / 40


def test_an05_seguidor_de_emisor_y_de_fuente():
    cc = pb.calc_bjt_configuraciones("cc", "0.0512", "150", "inf", "1 kohm", "0 ohm", "inf")
    ok(cc)
    rpi = 150 / 0.0512
    assert v(cc, "Av") == pytest.approx(151 * 1000 / (rpi + 151 * 1000), rel=1e-12)                    # (β+1)R_E/(r_π+(β+1)R_E) ≈ 1
    assert 0.97 < v(cc, "Av") < 1 and v(cc, "Rin") == pytest.approx(rpi + 151 * 1000, rel=1e-12)
    carga = pb.calc_bjt_configuraciones("cc", "0.0512", "150", "inf", "1 kohm", "0 ohm", "100 ohm")
    assert v(carga, "Av") < v(cc, "Av") and v(carga, "Rin") < v(cc, "Rin")                             # la carga baja ganancia y R_in
    mos = et.calc_etapa_mos("puerta", "fuente", "0.002", "10 kohm", "2 kohm")
    assert mos.valor["Av0"] == pytest.approx(Decimal("0.002") * 2000 / (1 + Decimal("0.002") * 2000))   # g_mR_S/(1+g_mR_S)
    assert F(mos.valor["Rout"]) == pytest.approx(1 / (0.002 + 1 / 2000.0), rel=1e-12)           # (1/g_m) ∥ R_S = 400 Ω


def test_an10_excursion_maxima():
    r = et.calc_margen_dinamico_bjt("1.324 mA", "7.755 V", "2.2 kohm", "5 kohm")
    Rac = 2200 * 5000 / 7200
    assert F(r.valor["R_ac"]) == pytest.approx(Rac, rel=1e-12)
    corte = 1.324e-3 * Rac
    sat = 7.755 - 0.1
    assert F(r.valor["Vo_pico"]) == pytest.approx(min(corte, sat), rel=1e-9) and r.valor["limita"] == "corte"       # V_omáx = mín(I_CQR'_L, V_CEQ − V_CEsat)
    assert F(r.valor["Vo_pp"]) == pytest.approx(2 * min(corte, sat), rel=1e-9)
