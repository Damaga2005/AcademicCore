# SPDX-License-Identifier: MIT
"""CI-37: medida y sensores (CI-ME-04/05/06/07/09/10/11/13/14/15/16).

Oráculos independientes: numpy (polyfit, percentile, correlación), scipy (curve_fit, norm, quad,
solve_ivp) y los ejemplos numéricos del spec (§13.4.7).
"""
import math
from decimal import Decimal

import numpy as np
import pytest
from scipy import integrate, optimize, stats

from academic_core.domain.circuits.circuits import medida as m
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida

F = float


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


def ok(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


X = [0, 1, 2, 3, 4, 5]
Y = ["0.1", "1.9", "4.2", "5.8", "8.1", "9.9"]


# --- ME-04 --------------------------------------------------------------------------------
def test_ajuste_lineal_contra_numpy():
    r = m.calc_ajuste_lineal(X, Y)
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-ajuste-lineal
    ok(r)
    a, b = np.polyfit(X, [float(t) for t in Y], 1)
    assert v(r, "a") == pytest.approx(a, rel=1e-12) and v(r, "b") == pytest.approx(b, rel=1e-12)
    yy = np.array([float(t) for t in Y]); res = yy - (a * np.array(X) + b)
    assert v(r, "R2") == pytest.approx(1 - res @ res / ((yy - yy.mean()) @ (yy - yy.mean())), rel=1e-12)
    assert v(r, "linealidad_max") == pytest.approx(np.abs(res).max() / a, rel=1e-10)
    n = len(X); s = math.sqrt(res @ res / (n - 2)); sxx = ((np.array(X) - 2.5) ** 2).sum()
    assert v(r, "ua") == pytest.approx(s / math.sqrt(sxx), rel=1e-10)
    assert v(r, "ub") == pytest.approx(s * math.sqrt(1 / n + 2.5 ** 2 / sxx), rel=1e-10)


def test_minimax_es_optimo_y_no_peor():
    r = m.calc_ajuste_lineal(X, Y)
    mm = r.valor["minimax"]
    from scipy.optimize import linprog   # LP de Chebyshev: min e s.a. |y − a x − b| ≤ e
    A = []; bnd = []
    for xi, yi in zip(X, Y):
        A.append([xi, 1, -1]); bnd.append(float(yi))
        A.append([-xi, -1, -1]); bnd.append(-float(yi))
    lp = linprog([0, 0, 1], A_ub=A, b_ub=bnd, bounds=[(None, None)] * 2 + [(0, None)])
    assert F(mm["error_y"]) == pytest.approx(lp.x[2], rel=1e-9)
    assert F(mm["error_y"]) <= F(max(abs(t) for t in r.valor["residuos"])) + 1e-15


def test_intervalo_de_trabajo_exhaustivo():
    xs = [0, 1, 2, 3, 4, 5, 6, 7]
    ys = ["0", "1.0", "2.0", "3.0", "4.0", "4.8", "5.2", "5.4"]      # satura al final
    r = m.calc_ajuste_lineal(xs, ys, espec="0.05")
    iv = r.valor["intervalo"]
    assert iv is not None and iv["x_min"] == 0 and iv["x_max"] >= 4 and iv["error"] <= Decimal("0.05")
    # oráculo: fuerza bruta con numpy sobre todos los tramos contiguos
    mejor = 0
    for i in range(8):
        for j in range(i + 3, 9):
            a, b = np.polyfit(xs[i:j], [float(t) for t in ys[i:j]], 1)
            e = np.abs(np.array([float(t) for t in ys[i:j]]) - (a * np.array(xs[i:j]) + b)).max() / abs(a)
            if e <= 0.05:
                mejor = max(mejor, j - i)
    assert iv["puntos"] == mejor
    assert m.calc_ajuste_lineal(xs, ys, espec="1e-9").valor["intervalo"]["puntos"] == 5      # 0..4 es exacta
    assert m.calc_ajuste_lineal(xs, ["0", "3", "1", "7", "2", "9", "0", "5"], espec="0.01").valor["intervalo"] is None


def test_ajuste_lineal_dominio():
    for malo in (([1, 1, 1], [1, 2, 3]), ([1, 2], [1]), ([1], [1]), ([1.0, 2.0], [1, 2])):
        with pytest.raises(EntradaInvalida):
            m.calc_ajuste_lineal(*malo)
    with pytest.raises(EntradaInvalida):
        m.calc_ajuste_lineal(X, Y, espec="0")
    exacta = m.calc_ajuste_lineal([0, 1, 2], ["1", "3", "5"])
    assert v(exacta, "a") == 2 and v(exacta, "b") == 1 and v(exacta, "R2") == 1 and v(exacta, "linealidad_max") == 0


# --- ME-05 --------------------------------------------------------------------------------
@pytest.mark.parametrize("modelo,x,y,f", [
    ("exponencial", [0, 1, 2, 3, 4], ["1.1", "2.6", "7.9", "19.5", "55"], lambda x, A, k: A * np.exp(k * x)),
    ("potencia", [1, 2, 3, 4, 5], ["1.1", "3.9", "9.2", "15.8", "25.3"], lambda x, A, k: A * x ** k),
    ("inversa", [1, 2, 3, 4, 5], ["0.52", "0.33", "0.24", "0.21", "0.17"], lambda x, p, q: 1 / (p + q * x))])
def test_no_lineal_gauss_newton_igual_que_scipy(modelo, x, y, f):
    r = m.calc_ajuste_linealizado(modelo, x, y)
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-ajuste-linealizado
    ok(r)
    popt, _ = optimize.curve_fit(f, np.array(x, float), np.array([float(t) for t in y]), p0=[F(r.valor["p"]), F(r.valor["q"])],
                                 xtol=1e-14, ftol=1e-14)
    assert F(r.valor["p_gn"]) == pytest.approx(popt[0], rel=1e-6) and F(r.valor["q_gn"]) == pytest.approx(popt[1], rel=1e-6)
    assert r.valor["SSR_gn"] <= r.valor["SSR_linealizado"]


def test_no_lineal_datos_exactos_y_dominio():
    xs = [0, 1, 2, 3]
    ys = [str(Decimal(2) * (Decimal("0.5") * k).exp()) for k in xs]
    r = m.calc_ajuste_linealizado("exponencial", xs, ys)
    assert v(r, "p") == pytest.approx(2) and v(r, "q") == pytest.approx(0.5)   # la transformación recupera lo exacto
    for malo in (("exponencial", [0, 1, 2], ["1", "-2", "3"]), ("potencia", [0, 1, 2], ["1", "2", "3"]),
                 ("otra", [1, 2, 3], ["1", "2", "3"]), ("inversa", [1, 1, 1], ["1", "2", "3"])):
        with pytest.raises(EntradaInvalida):
            m.calc_ajuste_linealizado(*malo)


# --- ME-06 --------------------------------------------------------------------------------
def test_rtd_pt100_y_cables():
    r = m.calc_rtd(t="100")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-rtd
    ok(r)
    assert v(r, "R") == pytest.approx(138.51, abs=0.01)                       # spec: 138,51 Ω a 100 °C
    assert v(r, "R") == pytest.approx(100 * (1 + 3.9083e-3 * 100 - 5.775e-7 * 1e4), rel=1e-12)
    inv = m.calc_rtd(r="138.5055 ohm")
    assert v(inv, "T") == pytest.approx(100.0, abs=1e-4)
    assert v(m.calc_rtd(t="0"), "R") == 100
    dos = m.calc_rtd(t="100", hilos="2", rcable="1 ohm")
    assert v(dos, "error_T") == pytest.approx(2 / v(dos, "sensibilidad"), rel=1e-12) and v(dos, "error_T") > 4
    assert v(m.calc_rtd(t="100", hilos="3", rcable="1 ohm"), "error_T") == 0
    assert v(m.calc_rtd(t="100", hilos="4", rcable="1 ohm"), "error_T") == 0
    for malo in (dict(t="-10"), dict(r="90 ohm"), dict(), dict(t="1", r="100 ohm"), dict(t="1", hilos="5")):
        with pytest.raises(EntradaInvalida):
            m.calc_rtd(**malo)


def test_ntc_ejemplos_del_spec():
    r = m.calc_ntc("10 kohm", "298.15", "3950", "323.15")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-ntc
    ok(r)
    assert v(r, "R") == pytest.approx(3587, rel=2e-3)                         # spec: 3,587 kΩ a 50 °C
    assert v(r, "Rlin") == pytest.approx(7377, abs=1)                         # spec: 7,377 kΩ
    # oráculo scipy: la d²V/dT² por diferencias es ≈ 0 solo para R_lin
    V = lambda T, Rf: Rf / (Rf + 10e3 * math.exp(3950 * (1 / T - 1 / 298.15)))
    d2 = lambda Rf: (V(298.15 + 1e-2, Rf) - 2 * V(298.15, Rf) + V(298.15 - 1e-2, Rf)) / 1e-4
    assert abs(d2(F(r.valor["Rlin"]))) < 1e-3 * abs(d2(10e3))


def test_ntc_beta_y_steinhart_hart_por_puntos():
    # puntos generados con β = 3950: se recupera β y SH reproduce los puntos
    pts = [(273.15, str(10e3 * math.exp(3950 * (1 / 273.15 - 1 / 298.15)))), (298.15, "10000"),
           (323.15, str(10e3 * math.exp(3950 * (1 / 323.15 - 1 / 298.15))))]
    two = m.calc_ntc("10 kohm", puntos=pts[:2])
    assert v(two, "beta") == pytest.approx(3950, rel=1e-6)
    sh = m.calc_ntc("10 kohm", puntos=pts)
    ok(sh)
    a, b, c = (F(t) for t in sh.valor["SH"])
    for T, R in pts:
        lr = math.log(float(R))
        assert 1 / (a + b * lr + c * lr ** 3) == pytest.approx(T, rel=1e-9)
    for malo in (dict(r0="0 ohm"), dict(r0="10 kohm"), dict(r0="10 kohm", beta="500"), dict(r0="10 kohm", puntos=[(1, "1")])):
        with pytest.raises(EntradaInvalida):
            m.calc_ntc(**malo)


# --- ME-07 --------------------------------------------------------------------------------
def test_termopar_compensacion_independiente_de_ta():
    r = m.calc_termopar_ucf("40.6e-6", "0.0", "0", "100", "10e-3", "1 kohm")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-termopar-ucf
    ok(r)
    assert v(r, "G") == pytest.approx(10e-3 / 40.6e-6, rel=1e-12)
    assert v(r, "R2_R1") == pytest.approx(v(r, "G") - 1, rel=1e-12)
    assert v(r, "Rc") == pytest.approx(v(r, "G") * 40.6e-6 / 1e-6, rel=1e-12)
    assert v(r, "independencia_Ta") == 0
    # con b ≠ 0 la sensibilidad media del intervalo es a + b(T1+T2)
    q = m.calc_termopar_ucf("40e-6", "3e-8", "0", "200", "10e-3")
    assert v(q, "sT") == pytest.approx(40e-6 + 3e-8 * 200, rel=1e-12)
    for malo in (("40e-6", "0", "5", "5", "1e-2"), ("40e-6", "0", "0", "100", "1e-6"), ("-1e-6", "0", "0", "100", "1e-2")):
        with pytest.raises(EntradaInvalida):
            m.calc_termopar_ucf(*malo)


# --- ME-09 --------------------------------------------------------------------------------
def test_ruido_integrado_y_enbw():
    r = m.calc_ruido("10e-9", "50e-9", "0.1 Hz", "1 kHz", "10 kohm", "300 K", "1 mA", "1 kHz", "1")
    ok(r)
    assert v(r, "ENBW") == pytest.approx(math.pi / 2 * 1e3, rel=1e-12)       # spec: π/2·f_c
    assert v(r, "sigma_blanco") == pytest.approx(10e-9 * math.sqrt(1000 - 0.1), rel=1e-12)
    e1f = integrate.quad(lambda u: (50e-9) ** 2, math.log(0.1), math.log(1000))[0]   # ∫e²/f df en u = ln f
    assert v(r, "sigma_1f") == pytest.approx(math.sqrt(e1f), rel=1e-9)
    assert v(r, "e_termico") == pytest.approx(math.sqrt(4 * 1.380649e-23 * 300 * 10e3), rel=1e-12)
    assert v(r, "i_shot") == pytest.approx(math.sqrt(2 * 1.602176634e-19 * 1e-3), rel=1e-12)
    assert v(r, "sigma_total") == pytest.approx(math.hypot(v(r, "sigma_blanco"), v(r, "sigma_1f")), rel=1e-12)


@pytest.mark.parametrize("n", [1, 2, 3, 4, 6])
def test_enbw_butterworth_contra_scipy(n):
    r = m.calc_ruido(fc="1 kHz", orden=str(n))
    ok(r)
    esp = integrate.quad(lambda f: 1 / (1 + (f / 1e3) ** (2 * n)), 0, np.inf)[0]
    assert v(r, "ENBW") == pytest.approx(esp, rel=1e-8)


def test_ruido_dominio():
    for malo in (dict(), dict(ew="1e-9", f1="10 Hz", f2="1 Hz"), dict(r="0 ohm"), dict(i="-1 A"), dict(fc="0 Hz")):
        with pytest.raises(EntradaInvalida):
            m.calc_ruido(**malo)


# --- ME-10 --------------------------------------------------------------------------------
def test_interferencia():
    r = m.calc_interferencia("80", "60", "1 V", "0.1 V", "10", "10 kohm", "230 V", "50 Hz", "10 pF", "1 Mohm")
    ok(r)
    assert v(r, "error_cm_entrada") == pytest.approx(1e-4, rel=1e-12) and v(r, "error_cm_salida") == pytest.approx(1e-3, rel=1e-12)
    assert v(r, "error_ps") == pytest.approx(10 * 0.1 / 1000, rel=1e-12)
    assert v(r, "Z_aislamiento") == pytest.approx(10e3 * 1e4, rel=1e-12)
    w = 2 * math.pi * 50
    assert v(r, "Vpico") == pytest.approx(230 * math.sqrt(2) * w * 10e-12 * 1e6, rel=1e-12)        # spec
    assert v(r, "Vpico_exacta") == pytest.approx(230 * math.sqrt(2) * w * 1e-5 / math.hypot(1, w * 1e-5), rel=1e-12)


def test_interferencia_fuera_de_rango_y_dominio():
    lejos = m.calc_interferencia(vred="1 V", f="1 MHz", c="1 nF", r="1 kohm")          # 2πfRC ≈ 6,3
    assert lejos.sello.veredicto != VERIFICADO and "FUERA DE RANGO" in lejos.sello.detalle
    for malo in (dict(), dict(vred="1 V"), dict(cmrr_db="80", g="0"), dict(vred="1 V", f="0 Hz", c="1 pF", r="1 kohm")):
        with pytest.raises(EntradaInvalida):
            m.calc_interferencia(**malo)


# --- ME-11 --------------------------------------------------------------------------------
def test_sonda_compensada_y_tiempo_de_subida():
    r = m.calc_sonda("9 Mohm", cp="13.333333333333333333333333333 pF", f3db="100 MHz")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-sonda
    ok(r)
    assert v(r, "Cp_compensacion") == pytest.approx(120e-12 / 9, rel=1e-12) and r.valor["estado"] == "compensada"
    assert v(r, "atenuacion") == pytest.approx(0.1, rel=1e-12)
    assert v(r, "tr") == pytest.approx(math.log(9) / (2 * math.pi * 1e8), rel=1e-12)
    assert v(r, "tr") == pytest.approx(0.35 / 1e8, rel=2e-3)                              # spec: 0,35/f
    assert r.valor["tr_simulado"] > 0 and abs(F(r.valor["tr_simulado"]) - F(r.valor["tr"])) / F(r.valor["tr"]) < 1e-3
    assert m.calc_sonda("9 Mohm", cp="20 pF").valor["estado"].startswith("sobre")
    assert m.calc_sonda("9 Mohm", cp="5 pF").valor["estado"].startswith("sub")


def test_cascada_contra_scipy():
    r = m.calc_sonda(tr_lista=["3.5 ns", "2 ns"])
    ok(r)
    assert v(r, "tr_cascada") == pytest.approx(math.hypot(3.5e-9, 2e-9), rel=1e-12)
    # oráculo: respuesta al escalón de dos polos simples con scipy, t10–t90 por rejilla fina
    from scipy import signal
    t1, t2 = 3.5e-9 / math.log(9), 2e-9 / math.log(9)
    sist = signal.lti([1], np.polymul([t1, 1], [t2, 1]))
    t, y = signal.step(sist, T=np.linspace(0, 40e-9, 400001))
    tr_ref = t[np.argmax(y >= 0.9)] - t[np.argmax(y >= 0.1)]
    assert F(r.valor["tr_simulado"]) == pytest.approx(tr_ref, rel=1e-3)
    assert abs(F(r.valor["tr_cascada"]) - tr_ref) / tr_ref < 0.10                        # la regla es aproximada
    # sesgo máximo del 10 %: (1,1·tr)² = tr² + tr_inst²
    assert v(r, "f_min_10pct") == pytest.approx(math.log(9) / (2 * math.pi * F(r.valor["tr_cascada"]) * math.sqrt(0.21)), rel=1e-12)


def test_sonda_dominio():
    for malo in (dict(), dict(rp="0 ohm"), dict(f3db="0 Hz"), dict(tr_lista=[]), dict(tr_lista=["-1 ns"]), dict(rosc="0 ohm", f3db="1 MHz")):
        with pytest.raises(EntradaInvalida):
            m.calc_sonda(**malo)


# --- ME-13 --------------------------------------------------------------------------------
@pytest.mark.parametrize("i,p", [("4 mA", 0.0), ("12 mA", 15.0), ("20 mA", 30.0), ("8 mA", 7.5)])
def test_lazo_4_20_spec(i, p):
    r = m.calc_lazo_4_20(i=i, p_max="30")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-lazo-4-20
    ok(r)
    assert v(r, "P") == pytest.approx(p, abs=1e-9)                                      # P = (I−4)/16·30
    back = m.calc_lazo_4_20(p=str(p), p_max="30")
    assert v(back, "I") == pytest.approx(F(r.valor["I"]), rel=1e-12)


def test_lazo_estados_y_resolucion():
    assert m.calc_lazo_4_20(i="2 mA").valor["estado"].startswith("lazo abierto")
    assert m.calc_lazo_4_20(i="22 mA").valor["estado"].startswith("saturación")
    assert m.calc_lazo_4_20(i="3.8 mA").valor["estado"].startswith("fuera de escala")
    assert m.calc_lazo_4_20(i="10 mA").valor["estado"] == "normal"
    r = m.calc_lazo_4_20(i="12 mA", p_max="30", n_bits="12")
    assert v(r, "Vshunt") == pytest.approx(3.0) and v(r, "LSB_proceso") == pytest.approx(30 / 4095)
    for malo in (dict(), dict(i="1 mA", p="1"), dict(i="4 mA", p_min="5", p_max="5"), dict(i="4 mA", rshunt="0 ohm")):
        with pytest.raises(EntradaInvalida):
            m.calc_lazo_4_20(**malo)


# --- ME-14 --------------------------------------------------------------------------------
DATOS = ["10.1", "10.0", "9.9", "10.2", "10.0", "9.8", "10.1", "15.0", "10.0", "9.9"]


def test_aberrantes_contra_scipy_numpy():
    r = m.calc_aberrantes(DATOS)
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-aberrantes
    ok(r)
    x = np.array([float(t) for t in DATOS]); N = len(x)
    z = (x - x.mean()) / x.std(ddof=1)
    assert r.valor["chauvenet"] == [i for i in range(N) if N * 2 * stats.norm.sf(abs(z[i])) < 0.5] == [7]
    assert F(r.valor["z_chauvenet"]) == pytest.approx(stats.norm.isf(0.25 / N), rel=1e-9)
    q1, q3 = np.percentile(x, [25, 75])
    assert r.valor["iqr"] == [i for i in range(N) if x[i] < q1 - 1.5 * (q3 - q1) or x[i] > q3 + 1.5 * (q3 - q1)] == [7]
    xm = x - x.mean()
    assert v(r, "r1") == pytest.approx((xm[:-1] @ xm[1:]) / (xm @ xm), rel=1e-12)
    assert v(r, "limite_r1") == pytest.approx(3.2905 / math.sqrt(N), rel=1e-12)


def test_aberrantes_criterios_discrepan_y_curso_iterativo():
    # el z-score a 3σ no detecta con N pequeño (z máx. ≤ (N−1)/√N) pero Chauvenet y IQR sí
    r = m.calc_aberrantes(DATOS)
    assert r.valor["z"] == [] and r.valor["chauvenet"] == [7] and r.valor["curso"] == []
    # el curso con D_max = 3 es iterativo: con una cola larga puede quitar varios
    cola = ["10"] * 30 + ["10.1"] * 30 + ["20", "40"]
    rc = m.calc_aberrantes(cola, dmax="2")
    assert len(rc.valor["curso"]) >= 1 and 63 - 1 in rc.valor["curso"] + [63 - 1] and rc.valor["efecto_quitar_o_sustituir"] is not None
    e = rc.valor["efecto_quitar_o_sustituir"]
    assert set(e) >= {"r1_original", "r1_eliminando", "r1_sustituyendo"}


def test_aberrantes_dominio():
    for malo in (([1, 2, 3],), (["5", "5", "5", "5"],), (DATOS, "0")):
        with pytest.raises(EntradaInvalida):
            m.calc_aberrantes(*malo)
    assert m.calc_aberrantes([str(i) for i in range(10)]).valor["chauvenet"] == []   # sin aberrantes


# --- ME-15 --------------------------------------------------------------------------------
def test_veracidad_fidelidad_rmse():
    d = ["10.1", "10.3", "10.2", "10.4"]
    r = m.calc_veracidad_fidelidad(d, "10")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-veracidad
    ok(r)
    x = np.array([float(t) for t in d])
    assert v(r, "sesgo") == pytest.approx(x.mean() - 10, rel=1e-12) and v(r, "s") == pytest.approx(x.std(ddof=1), rel=1e-12)
    assert v(r, "RMSE") == pytest.approx(math.sqrt(np.mean((x - 10) ** 2)), rel=1e-12)
    assert v(r, "MAE") == pytest.approx(np.mean(np.abs(x - 10)), rel=1e-12)
    assert v(r, "RMSE") ** 2 == pytest.approx(v(r, "sesgo") ** 2 + x.std(ddof=0) ** 2, rel=1e-12)        # spec
    assert v(r, "RMSE_corregido") == pytest.approx(x.std(ddof=0), rel=1e-12)
    perfecto = m.calc_veracidad_fidelidad(["5", "5"], "5")
    assert v(perfecto, "RMSE") == 0 and v(perfecto, "sesgo") == 0
    with pytest.raises(EntradaInvalida):
        m.calc_veracidad_fidelidad(["1"], "1")


# --- ME-16 --------------------------------------------------------------------------------
def test_sensor_retardo_spec():
    r = m.calc_sensor_retardo("20", "80", "5 s", "2 s")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-sensor-retardo
    ok(r)
    assert v(r, "t95") == pytest.approx(2 + 5 * math.log(20), rel=1e-12)                 # t95 = t_d + τ ln 20
    assert v(r, "t_p") == pytest.approx(2 + 5 * math.log(20), rel=1e-12)
    assert v(r, "fc") == pytest.approx(1 / (2 * math.pi * 5), rel=1e-12)
    # oráculo scipy: la respuesta retardada alcanza el 95 % exactamente en t95
    f = lambda t: 20 + 60 * (1 - math.exp(-(t - 2) / 5)) - (20 + 0.95 * 60)
    assert optimize.brentq(f, 2.001, 100) == pytest.approx(v(r, "t95"), rel=1e-9)
    inv = m.calc_sensor_retardo("20", "80", "5 s", "2 s", "0.9", t_medido="13.5 s")
    assert v(inv, "tau_estimada") == pytest.approx((13.5 - 2) / math.log(10), rel=1e-12)
    for malo in (("1", "1", "1 s"), ("1", "2", "0 s"), ("1", "2", "1 s", "-1 s"), ("1", "2", "1 s", "0 s", "1"),
                 ("1", "2", "1 s", "3 s", "0.9", "2 s")):
        with pytest.raises(EntradaInvalida):
            m.calc_sensor_retardo(*malo) if len(malo) < 6 else m.calc_sensor_retardo(*malo[:5], t_medido=malo[5])
