# SPDX-License-Identifier: MIT
"""CI-41: amplificadores analógicos (CI-AN-03/06/07/09/11/18/19/24).

Oráculos independientes de la producción: nodal complejo y real escrito en numpy, scipy.integrate.quad,
scipy.optimize (fsolve/brentq/minimize_scalar), scipy.signal y los ejemplos del spec (§10.2–§10.6, §10.17).
"""
import math
from decimal import Decimal

import numpy as np
import pytest
from scipy import integrate, optimize

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits import _mnaut as M
from academic_core.domain.circuits.circuits import amplificadores_an as an
from academic_core.domain.circuits.circuits.calc_dispositivos import VT_300
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida

F = float


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


def ok(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


# --- AN-03 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("tipo,valor", [("tension", "100"), ("transconductancia", "0.1"), ("transresistencia", "1e6"),
                                        ("corriente", "1000")])
def test_conversion_entre_cuatro_tipos(tipo, valor):
    r = an.calc_conversion_amplificador(tipo, valor, "10 kohm", "1 kohm")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-conversion-amplificador
    ok(r)
    Ri, Ro = 1e4, 1e3
    # las relaciones de Sedra: A_v0 = G_m R_o = R_m/R_i = A_is R_o/R_i con A_v0 = 100
    assert v(r, "Av0") == pytest.approx(100) and v(r, "Gm") == pytest.approx(100 / Ro)
    assert v(r, "Rm") == pytest.approx(100 * Ri) and v(r, "Ais") == pytest.approx(100 * Ri / Ro)
    assert v(r, "Gm") * Ro == pytest.approx(v(r, "Av0")) and v(r, "Rm") / Ri == pytest.approx(v(r, "Av0"))


def test_conversion_dominio():
    for malo in (("otro", "1", "1 kohm", "1 kohm"), ("tension", "1", "0 ohm", "1 kohm"), ("tension", "1", "1 kohm", "-1 ohm"),
                 ("tension", "0", "1 kohm", "1 kohm")):
        with pytest.raises(EntradaInvalida):
            an.calc_conversion_amplificador(*malo)
    # ganancia negativa (inversor): se conserva el signo en las cuatro
    neg = an.calc_conversion_amplificador("tension", "-50", "1 kohm", "100 ohm")
    ok(neg)
    assert v(neg, "Gm") == pytest.approx(-0.5) and v(neg, "Rm") == pytest.approx(-50e3)


# --- AN-06 ---------------------------------------------------------------------------------
def nodal(casc, gm, rpi, ro, cpi, cmu, Rs, RL, w):
    """Respuesta v_out/v_s con nodal numpy (independiente del MNA de producción)."""
    nodos = ["b", "out"] + (["m"] if casc else [])
    idx = {n: i for i, n in enumerate(nodos)}
    n = len(nodos)
    Y = np.zeros((n, n), complex)
    I = np.zeros(n, complex)

    def stamp(a, b, y):
        if a != "0":
            Y[idx[a], idx[a]] += y
        if b != "0":
            Y[idx[b], idx[b]] += y
        if a != "0" and b != "0":
            Y[idx[a], idx[b]] -= y; Y[idx[b], idx[a]] -= y

    def vccs(col, e, cp, cn, g):                    # corriente g·(v_cp − v_cn) sale de col y entra en e
        for node, sign in ((col, 1), (e, -1)):
            if node == "0":
                continue
            for c_, s_ in ((cp, 1), (cn, -1)):
                if c_ != "0":
                    Y[idx[node], idx[c_]] += sign * s_ * g
    s = 1j * w
    stamp("b", "0", 1 / Rs); I[idx["b"]] += 1 / Rs                  # Norton de v_s = 1 con R_s
    first_col = "m" if casc else "out"
    stamp("b", "0", 1 / rpi + s * cpi); stamp("b", first_col, s * cmu); stamp(first_col, "0", 1 / ro)
    vccs(first_col, "0", "b", "0", gm)
    if casc:
        stamp("m", "0", 1 / rpi + s * cpi)                          # r_π y C_π del superior (base a masa)
        stamp("0", "out", s * cmu); stamp("out", "m", 1 / ro)
        vccs("out", "m", "0", "m", gm)
    stamp("out", "0", 1 / RL)
    return np.linalg.solve(Y, I)[idx["out"]]


def test_cascode_bjt_contra_nodal_numpy():
    r = an.calc_cascode("bjt", "0.04", "50 kohm", "10 pF", "2 pF", "1 kohm", "5 kohm", "2.5 kohm")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-cascode
    ok(r)
    gm, rpi, ro, cpi, cmu, Rs, RL = 0.04, 2500.0, 50e3, 10e-12, 2e-12, 1e3, 5e3
    for casc, clave in ((False, "ce"), (True, "cascode")):
        H0 = abs(nodal(casc, gm, rpi, ro, cpi, cmu, Rs, RL, 2 * math.pi * 1e-3))
        assert F(r.valor["mna"]["Av_" + clave]) == pytest.approx(H0, rel=1e-9)
        fh = optimize.brentq(lambda f: abs(nodal(casc, gm, rpi, ro, cpi, cmu, Rs, RL, 2 * math.pi * f)) - H0 / math.sqrt(2),
                             1e4, 1e9, xtol=1e-6, rtol=1e-12)
        assert F(r.valor["mna"]["fH_" + clave]) == pytest.approx(fh, rel=1e-6)
    # fórmulas: R_o del cascodo y ganancia aproximada
    e2 = ro * rpi / (ro + rpi)
    assert v(r, "Ro_cascode") == pytest.approx(ro + e2 * (1 + gm * ro), rel=1e-12)
    assert v(r, "Ro_cascode") > 50 * v(r, "Ro_ce")
    assert abs(v(r, "Av_cascode")) == pytest.approx(F(r.valor["mna"]["Av_cascode"]), rel=0.02)
    assert v(r, "Cmiller_cascode") == pytest.approx(cpi + 2 * cmu) and v(r, "Cmiller_ce") > 20 * v(r, "Cmiller_cascode")


def test_cascode_mos_y_dominio():
    r = an.calc_cascode("mos", "0.002", "100 kohm", "1 pF", "0.2 pF", "10 kohm", "50 kohm")
    ok(r)
    assert v(r, "Ro_cascode") == pytest.approx(0.002 * 1e5 * 1e5 + 2e5, rel=1e-12)           # r_o + r_o(1 + g_m r_o) ≈ g_m r_o²  (MOS: r_π → ∞)
    assert r.valor["mejora_fH"] > 3
    for malo in (("otro", "0.04", "1 kohm", "1 pF", "1 pF", "1 kohm", "1 kohm", "1 kohm"),
                 ("bjt", "0.04", "50 kohm", "10 pF", "2 pF", "1 kohm", "5 kohm"),
                 ("mos", "0", "50 kohm", "1 pF", "1 pF", "1 kohm", "5 kohm"), ("mos", "0.01", "50 kohm", "0 F", "1 pF", "1 kohm", "5 kohm")):
        with pytest.raises(EntradaInvalida):
            an.calc_cascode(*malo)


# --- AN-07 ---------------------------------------------------------------------------------
def test_par_diferencial_contra_numpy_y_fsolve():
    r = an.calc_par_diferencial("1 mA", "100 kohm", "10 kohm", "100", "200 ohm")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-par-diferencial
    ok(r)
    Vt = F(VT_300)
    gm = 0.5e-3 / Vt
    rpi = 100 / gm
    assert v(r, "gm") == pytest.approx(gm, rel=1e-3) and v(r, "Ad_dif") == pytest.approx(gm * 1e4, rel=1e-3)
    assert v(r, "Ad_se") == pytest.approx(v(r, "Ad_dif") / 2, rel=1e-12)
    # modo común con numpy (nodal de media pierna)
    Ree, Rc, B = 1e5, 1e4, 100.0
    ac = B * Rc / (rpi + (B + 1) * 2 * Ree)
    assert abs(v(r, "Ac_se")) == pytest.approx(ac, rel=2e-3) and abs(v(r, "Ac_aprox")) == pytest.approx(Rc / (2 * Ree))
    assert v(r, "CMRR") == pytest.approx(v(r, "Ad_se") / ac, rel=2e-3)
    assert v(r, "CMRR_dB") == pytest.approx(20 * math.log10(v(r, "CMRR")), rel=1e-12)

    # offset: ecuaciones de Ebers–Moll completas con fsolve de scipy (independiente del Newton de producción)
    Is, vt = 1e-14, F(VT_300)      # mismo V_T que usa la calculadora en el modelo Ebers–Moll
    def eqs(x, vid):
        ve, vc1, vc2 = x
        i1 = Is * (math.exp((vid / 2 - ve) / vt) - 1)
        i2 = Is * (math.exp((-vid / 2 - ve) / vt) - 1)
        ic1, ic2 = i1 * B / (B + 1), i2 * B / (B + 1)
        return [i1 + i2 - (1e-3 + (ve + 15) / Ree), (15 - vc1) / Rc - ic1, (15 - vc2) / (Rc + 200) - ic2]
    f = lambda vid: (lambda sol: sol[1] - sol[2])(optimize.fsolve(eqs, [-0.65, 10, 10], args=(vid,), xtol=1e-13))
    vos = optimize.brentq(f, -0.05, 0.05, xtol=1e-12)
    assert F(r.valor["Vos_newton"]) == pytest.approx(abs(vos), rel=1e-4)
    assert v(r, "Vos") == pytest.approx(F(VT_300) * 200 / 1e4, rel=1e-12)                       # V_os ≈ V_T ΔR_C/R_C
    assert abs(F(r.valor["Vos_newton"]) - abs(v(r, "Vos"))) / abs(v(r, "Vos")) < 0.05


def test_par_diferencial_dominio_y_sin_offset():
    r = an.calc_par_diferencial("1 mA", "100 kohm", "10 kohm", con_offset=False)
    ok(r)
    assert v(r, "Vos") == 0 and r.valor["Vos_newton"] is None
    for malo in (("0 A", "1 kohm", "1 kohm"), ("1 mA", "0 ohm", "1 kohm"), ("1 mA", "1 kohm", "1 kohm", "100", "2 kohm")):
        with pytest.raises(EntradaInvalida):
            an.calc_par_diferencial(*malo)


# --- AN-09 ---------------------------------------------------------------------------------
def test_etapa_potencia_rendimientos_maximos():
    a = an.calc_etapa_potencia("A_directa", "12 V", "8 ohm")
    t = an.calc_etapa_potencia("A_transformador", "12 V", "8 ohm")
    b = an.calc_etapa_potencia("B", "12 V", "8 ohm")
    for r in (a, t, b):
        ok(r)
    assert v(a, "eta") == pytest.approx(0.25, rel=1e-12) and v(t, "eta") == pytest.approx(0.5, rel=1e-12)    # spec
    assert v(b, "eta") == pytest.approx(math.pi / 4, rel=1e-12) and v(b, "eta") == pytest.approx(0.785, abs=1e-3)
    assert v(b, "Pdis_max_por_transistor") == pytest.approx(144 / (math.pi ** 2 * 8), rel=1e-12)            # Vcc²/(π²R_L)


def test_etapa_potencia_contra_quad_y_minimize():
    r = an.calc_etapa_potencia("B", "12 V", "8 ohm", "10 V")
    Vp, Vcc, RL = 10.0, 12.0, 8.0
    pdc = integrate.quad(lambda th: Vcc * abs(Vp * math.sin(th) / RL), 0, 2 * math.pi)[0] / (2 * math.pi) * 1.0
    # cada alimentación entrega la mitad de ciclo: la media total es 2Vcc·Vp/(πR_L)
    assert v(r, "Pdc") == pytest.approx(2 * Vcc * Vp / (math.pi * RL), rel=1e-12) == pytest.approx(pdc * 1.0, rel=1e-8)
    assert v(r, "Pout") == pytest.approx(Vp ** 2 / (2 * RL), rel=1e-12)
    res = optimize.minimize_scalar(lambda x: -(2 * Vcc * x / (math.pi * RL) - x ** 2 / (2 * RL)) / 2, bounds=(0.1, 12), method="bounded",
                                   options={"xatol": 1e-10})
    assert res.x == pytest.approx(2 * Vcc / math.pi, rel=1e-6) and -res.fun == pytest.approx(v(r, "Pdis_max_por_transistor"), rel=1e-9)
    assert v(r, "Pdis_por_transistor") == pytest.approx((v(r, "Pdc") - v(r, "Pout")) / 2, rel=1e-12)


def test_clase_ab_y_dominio():
    ab = an.calc_etapa_potencia("AB", "12 V", "8 ohm", "10 V", "5 mA")
    ok(ab)
    pdc_num = integrate.quad(lambda th: 12 * math.sqrt((10 * math.sin(th) / 8) ** 2 + 4 * 0.005 ** 2), 0, 2 * math.pi)[0] / (2 * math.pi)
    assert abs(v(ab, "Pdc") - pdc_num) / pdc_num < 0.05 and v(ab, "eta") < v(an.calc_etapa_potencia("B", "12 V", "8 ohm", "10 V"), "eta")
    fuerte = an.calc_etapa_potencia("AB", "12 V", "8 ohm", "1 V", "200 mA")
    assert fuerte.sello.veredicto != VERIFICADO and "FUERA DE RANGO" in fuerte.sello.detalle
    for malo in (("C", "12 V", "8 ohm"), ("B", "12 V", "8 ohm", "13 V"), ("A_directa", "12 V", "8 ohm", "7 V"), ("B", "0 V", "8 ohm"),
                 ("B", "12 V", "8 ohm", "5 V", "-1 mA")):
        with pytest.raises(EntradaInvalida):
            an.calc_etapa_potencia(*malo)


# --- AN-11 ---------------------------------------------------------------------------------
def ce_polos():
    c = Circuit("ce")
    M.add(c, "V", "V1", 1, {"+": "s", "-": "0"})
    M.add(c, "C", "C1", "10e-6", {"1": "s", "2": "b"})
    M.add(c, "R", "RB", 10000, {"1": "b", "2": "0"})
    M.add(c, "R", "rpi", 2500, {"1": "b", "2": "e"})
    M.add(c, "G", "g1", "0.04", {"+": "e", "-": "o"}, cp="b", cn="e")
    M.add(c, "R", "RC", 3000, {"1": "o", "2": "0"})
    M.add(c, "R", "RE", 1000, {"1": "e", "2": "0"})
    M.add(c, "C", "CE", "100e-6", {"1": "e", "2": "0"})
    M.add(c, "C", "C2", "10e-6", {"1": "o", "2": "out"})
    M.add(c, "R", "RL", 5000, {"1": "out", "2": "0"})
    return c


def nodal_polos(w):
    # nodos b, e, o, out, s: fuente ideal en s (v_s = 1)
    Y = np.zeros((4, 4), complex); I = np.zeros(4, complex)
    b, e, o, out = range(4)
    s = 1j * w

    def st(i, j, y):
        Y[i, i] += y
        if j is not None:
            Y[j, j] += y; Y[i, j] -= y; Y[j, i] -= y
    st(b, None, 1e-4); st(b, e, 1 / 2500); st(o, None, 1 / 3000); st(e, None, 1 / 1000 + s * 100e-6)
    st(o, out, s * 10e-6); st(out, None, 1 / 5000)
    # C1 de la fuente (1 V) a b: Norton con admitancia sC1
    Y[b, b] += s * 10e-6; I[b] += s * 10e-6
    Y[o, b] += 0.04; Y[o, e] -= 0.04; Y[e, b] -= 0.04; Y[e, e] += 0.04          # corriente de colector de o a e
    return np.linalg.solve(Y, I)[out]


def test_polos_inferiores_contra_numpy_y_formula():
    c = ce_polos()
    entrada = [x.ref for x in c.components if x.type == "V"][0]
    r = an.calc_polos_inferiores(c, entrada, "out")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-polos-inferiores
    ok(r)
    # resistencias vistas por cada C (fuente = cortocircuito, otros C en corto), calculadas a mano
    esperado = {"C1": 10e3 * 2500 / (10e3 + 2500), "C2": 3000 + 5000, "CE": 1000 * (2500 / 101) / (1000 + 2500 / 101)}
    nombres = {x.ref: n for x, n in zip([x for x in c.components if x.type == "C"], ("C1", "CE", "C2"))}
    filas = {nombres[f["ref"]]: f for f in r.valor["polos"]}
    for k, R in esperado.items():
        assert F(filas[k]["R"]) == pytest.approx(R, rel=1e-9)
    wl = sum(1 / (R * C) for R, C in ((esperado["C1"], 10e-6), (esperado["C2"], 10e-6), (esperado["CE"], 100e-6)))
    assert v(r, "fL_estimada") == pytest.approx(wl / (2 * math.pi), rel=1e-9)
    assert nombres[[x for x in r.valor["polos"]][0]["ref"]] and r.valor["dominante"]
    # f_L exacta con numpy + brentq
    h_ref = abs(nodal_polos(2 * math.pi * 1e6))
    fl = optimize.brentq(lambda f: abs(nodal_polos(2 * math.pi * f)) - h_ref / math.sqrt(2), 1, 1e4, xtol=1e-9)
    assert v(r, "fL_exacta") == pytest.approx(fl, rel=1e-6)
    assert nombres[r.valor["dominante"]] == "CE"                                   # el desacoplo del emisor domina


def test_polos_inferiores_dominio():
    sin_c = Circuit("rc")
    M.add(sin_c, "V", "V1", 1, {"+": "s", "-": "0"})
    M.add(sin_c, "R", "R1", 1000, {"1": "s", "2": "o"})
    with pytest.raises(EntradaInvalida):
        an.calc_polos_inferiores(sin_c, "V1", "o")
    c = ce_polos()
    with pytest.raises(EntradaInvalida):
        an.calc_polos_inferiores(c, "V99", "out")


# --- AN-18 ---------------------------------------------------------------------------------
def test_instrumentacion_spec_y_cmrr():
    r = an.calc_instrumentacion("25 kohm", "1 kohm", "10 kohm", "10 kohm", "0.001")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-instrumentacion
    ok(r)
    assert v(r, "G1") == pytest.approx(51) and v(r, "G") == pytest.approx(51)                  # spec: G = 1 + 2R/Rg = 51
    assert v(r, "CMRR") == pytest.approx(51 * 2 / 0.001, rel=1e-12)
    assert v(r, "CMRR_peor_caso_4R") == pytest.approx(51 * 2 / 0.004, rel=1e-12)
    # CMRR exacto con numpy: segunda etapa con R4b·(1+δ)
    K, d = 1.0, 1e-3
    coef2 = (1 + K) * (K * (1 + d)) / (1 + K * (1 + d))
    Ad = (coef2 + K) / 2 * 51
    Ac = abs(coef2 - K) * 1.0
    assert v(r, "CMRR_mna") == pytest.approx(Ad / Ac, rel=1e-3)
    ganancia = an.calc_instrumentacion("25 kohm", "1 kohm", "10 kohm", "20 kohm", "0.001")
    assert v(ganancia, "G") == pytest.approx(51 * 2)


def test_instrumentacion_offset_y_dominio():
    r = an.calc_instrumentacion("25 kohm", "1 kohm", "10 kohm", "10 kohm", "0", "1 mV", "-1 mV", "0.5 mV")
    ok(r)
    # superposición exacta con numpy: (Vos1 − Vos2)·G₁·K + (1+K)·Vos3 con signos del montaje
    G1, K = 51, 1.0
    cota = K * G1 * 2e-3 + (1 + K) * 0.5e-3
    assert v(r, "offset_salida_cota") == pytest.approx(cota, rel=1e-12) and v(r, "offset_salida_mna") <= cota * (1 + 1e-12)
    assert r.valor["CMRR"] is None
    for malo in (("0 ohm", "1 kohm", "1 kohm", "1 kohm"), ("25 kohm", "1 kohm", "10 kohm", "10 kohm", "1.5")):
        with pytest.raises(EntradaInvalida):
            an.calc_instrumentacion(*malo)


# --- AN-19 ---------------------------------------------------------------------------------
def howland_numpy(R1, R2, R3, R4, Vin, RL):
    # incógnitas V_x (= V_n) y V_o: KCL en n y en x
    A = np.array([[1 / R1 + 1 / R2, -1 / R2], [-1 / R3 - 0, 1 / R3]]) * 0
    # n: (Vin − Vx)/R1 = (Vx − Vo)/R2;  x: (Vo − Vx)/R3 = Vx/R4 + Vx/RL
    A = np.array([[-(1 / R1 + 1 / R2), 1 / R2], [-(1 / R3 + 1 / R4 + 1 / RL), 1 / R3]])
    b = np.array([-Vin / R1, 0.0])
    vx, vo = np.linalg.solve(A, b)
    return vx / RL, vx, vo


def test_howland_ajustada_y_desajustada():
    r = an.calc_howland("10 kohm", "100 kohm", "100 kohm", "10 kohm", "1 V", "1 kohm", "12 V")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-howland
    ok(r)
    for RL in (1e2, 1e3, 5e3):
        assert howland_numpy(1e4, 1e5, 1e5, 1e4, 1.0, RL)[0] == pytest.approx(-1e-4, rel=1e-9)         # I = −V_in/R₄
    assert v(r, "Io") == pytest.approx(-1e-4, rel=1e-12) and r.valor["ajustada"] is True
    # compliance: |V_o| ≤ V_sat con V_x = I·R_L
    RLmax = v(r, "RL_max")
    il, vx, vo = howland_numpy(1e4, 1e5, 1e5, 1e4, 1.0, RLmax)
    assert abs(vo) == pytest.approx(12, rel=1e-9)
    d = an.calc_howland("10 kohm", "100 kohm", "100 kohm", "10.1 kohm", "1 V", "1 kohm")
    assert d.valor["ajustada"] is False and v(d, "Io") == pytest.approx(howland_numpy(1e4, 1e5, 1e5, 1.01e4, 1.0, 1e3)[0], rel=1e-9)
    # la corriente depende de R_L cuando está desajustada
    otro = an.calc_howland("10 kohm", "100 kohm", "100 kohm", "10.1 kohm", "1 V", "5 kohm")
    assert abs(v(otro, "Io") - v(d, "Io")) > 1e-8 and d.valor["Rout"] is not None


def test_howland_dominio():
    for malo in (("0 ohm", "1 kohm", "1 kohm", "1 kohm", "1 V", "1 kohm"), ("10 kohm", "100 kohm", "100 kohm", "10 kohm", "1 V", "0 ohm"),
                 ("10 kohm", "100 kohm", "100 kohm", "10 kohm", "1 V", "1 kohm", "0 V")):
        with pytest.raises(EntradaInvalida):
            an.calc_howland(*malo)


# --- AN-24 ---------------------------------------------------------------------------------
def test_ota_y_gmc():
    r = an.calc_ota_cfa("100 uA", "10 mV", "1 nF")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-ota-cfa
    ok(r)
    Vt = 0.02585
    assert v(r, "gm") == pytest.approx(100e-6 / (2 * Vt), rel=2e-3)                              # g_m = I_abc/(2V_T)
    assert v(r, "Io") == pytest.approx(100e-6 * math.tanh(0.01 / (2 * Vt)), rel=2e-3)
    assert v(r, "fc_gmC") == pytest.approx(v(r, "gm") / (2 * math.pi * 1e-9), rel=1e-12)
    grande = an.calc_ota_cfa("100 uA", "200 mV")
    assert grande.valor["linealidad"] < Decimal("0.5")                                           # satura: lejos de ser lineal
    assert v(an.calc_ota_cfa("200 uA", "1 mV"), "gm") == pytest.approx(2 * v(an.calc_ota_cfa("100 uA", "1 mV"), "gm"), rel=1e-12)


def test_cfa_ancho_de_banda_lo_fija_rf():
    r = an.calc_ota_cfa(rt="1 Mohm", ct="2 pF", rf="1 kohm", rg="1 kohm", ri="50 ohm")
    ok(r)
    G, Rtot = 2.0, 1000 + 50 * 2.0
    wp = (1 + Rtot / 1e6) / (Rtot * 2e-12)
    assert v(r, "BW_cfa") == pytest.approx(wp / (2 * math.pi), rel=1e-12) and v(r, "BW_cfa") == pytest.approx(
        1 / (2 * math.pi * 1e3 * 2e-12), rel=0.15)
    # oráculo: H(jω) = G/(1 + Rtot(1 + jωRtCt)/Rt) con scipy.brentq
    H = lambda f: abs(G / (1 + Rtot * (1 + 1j * 2 * math.pi * f * 1e6 * 2e-12) / 1e6))
    bw = optimize.brentq(lambda f: H(f) - H(1e-3) / math.sqrt(2), 1e3, 1e11, xtol=1e-3)
    assert v(r, "BW_cfa_mna") == pytest.approx(bw, rel=1e-6)
    # a 10× más ganancia el ancho de banda casi no cambia (en un op-amp con GBW constante caería 10×)
    assert F(r.valor["BW_cfa_otra_ganancia_mna"]) / F(r.valor["BW_cfa_mna"]) > 0.3 and F(r.valor["G_cfa_otra"]) == pytest.approx(11)


def test_ota_cfa_dominio():
    for malo in (dict(), dict(iabc="0 A"), dict(rt="0 ohm", ct="1 pF", rf="1 kohm", rg="1 kohm")):
        with pytest.raises(EntradaInvalida):
            an.calc_ota_cfa(**malo)
