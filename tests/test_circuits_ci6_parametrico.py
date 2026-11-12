# SPDX-License-Identifier: MIT
"""CI-6 §8.4/§8.7.1: paramétrico de hasta 3 parámetros, valores
lista/lin/década/octava/archivo, temperatura, búsqueda de objetivo,
optimizador, barrido anidado y curvas derivadas (`sim_parametrico`).

Oráculos: divisores con su fórmula exacta en fracciones, la W de Lambert
para el diodo a otra temperatura, señales sintéticas (ley cuadrática, tanh,
recta) con forma cerrada.
"""

from __future__ import annotations

import math
from decimal import Decimal as D
from fractions import Fraction

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_parametrico as P
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


def divisor(v="12 V", r1="2 kohm", r2="4 kohm"):
    c = Circuit("div")
    c.add(Component("V1", "V", q(v), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q(r1), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q(r2), {"1": "n2", "2": "0"}))
    return c


def fr(x):
    return D(x.numerator) / D(x.denominator)


# ------------------------------------------------------------- valores ----

def test_valores_en_todos_los_modos():
    assert P.valores([1, 2, 5]) == [D(1), D(2), D(5)]
    assert P.valores({"modo": "lin", "desde": 0, "hasta": 1, "paso": "0.25"}) == \
        [D(0), D("0.25"), D("0.5"), D("0.75"), D(1)]
    dec = P.valores({"modo": "dec", "desde": 1, "hasta": 100, "n": 2})
    assert len(dec) == 5 and abs(dec[1] - D(10).sqrt()) < D("1e-20") and abs(dec[-1] - 100) < D("1e-20")
    octv = P.valores({"modo": "oct", "desde": 1, "hasta": 8, "n": 1})
    assert [round(float(v), 12) for v in octv] == [1, 2, 4, 8]
    assert P.valores({"modo": "archivo", "texto": "1000, 2000\n3000;4e3"}) == \
        [D(1000), D(2000), D(3000), D("4E+3")]
    for malo in ({"modo": "lin", "desde": 1, "hasta": 0, "paso": 1},
                 {"modo": "dec", "desde": 0, "hasta": 1, "n": 1},
                 {"modo": "archivo", "texto": "1, dos"}, {"modo": "raro"}):
        with pytest.raises(EntradaInvalida):
            P.valores(malo)


# ------------------------------------------------------------ familias ----

def test_familia_de_dos_parametros_en_producto():
    r = corre(divisor(), Analisis("PARAM", {
        "analisis": {"tipo": "OP"},
        "pasos": [{"parametro": "R1", "valores": [1000, 3000]},
                  {"parametro": "R2", "modo": "lista", "valores": [1000, 2000, 4000]}]}))
    curvas = r.medidas["curvas"]
    assert len(curvas) == 6
    for cv in curvas:
        r1, r2 = Fraction(cv["asignacion"]["R1"]), Fraction(cv["asignacion"]["R2"])
        assert abs(Fraction(dict(cv["puntos"])["n2"]) - 12 * r2 / (r1 + r2)) < Fraction(1, 10 ** 40)
    assert curvas[0]["leyenda"] == "R1 = 1000, R2 = 1000"


def test_familia_acoplada_y_tres_parametros():
    acop = P.familia(divisor(), Analisis("OP"), [
        {"parametro": "R1", "valores": [1000, 2000]},
        {"parametro": "R2", "valores": [3000, 4000]}], "acoplados")
    assert [a for _l, a, _r in acop] == [{"R1": D(1000), "R2": D(3000)},
                                         {"R1": D(2000), "R2": D(4000)}]
    tres = P.familia(divisor(), Analisis("OP"), [
        {"parametro": "R1", "valores": [1000, 2000]},
        {"parametro": "R2", "valores": [3000, 4000]},
        {"parametro": "V1", "valores": [5, 10, 12]}])
    assert len(tres) == 12
    with pytest.raises(EntradaInvalida, match="1 a 3"):
        P.familia(divisor(), Analisis("OP"), [{"parametro": f"R{i}", "valores": [1]}
                                              for i in range(4)])
    with pytest.raises(EntradaInvalida, match="mismo número"):
        P.familia(divisor(), Analisis("OP"), [{"parametro": "R1", "valores": [1, 2]},
                                              {"parametro": "R2", "valores": [1]}], "acoplados")


def test_barrido_dc_anidado():
    # familia de curvas V(n2)(V1) para varios R2: el «Ic-Vce para varios Ib» de §8.4
    fam = P.familia(divisor(), Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 10,
                                               "paso": 5, "mira": ["n2"]}),
                    [{"parametro": "R2", "valores": [2000, 6000]}])
    for _l, asig, r in fam:
        r2 = Fraction(asig["R2"])
        for x, y in r.puntos:
            assert abs(Fraction(y) - Fraction(x) * r2 / (2000 + r2)) < Fraction(1, 10 ** 30)


def test_un_campo_del_registro_como_parametro():
    from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
    from academic_core.domain.circuits.units import Quantity
    c = Circuit("cs")
    c.add(Component("V1", "V", q("10 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                    {"polarity": "NMOS", "Kp": Quantity(D("1e-3"), _unit1(KP_DIM)),
                     "Vto": q("1 V"), "Lambda": Quantity(D(0), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0")}))
    fam = P.familia(c, Analisis("OP"), [{"parametro": "M1.Kp", "valores": ["1e-3", "4e-3"]}])
    for _l, asig, r in fam:
        i_d = asig["M1.Kp"] / 2                    # Vov = 1 V, λ = 0, saturación
        assert abs(dict(r.puntos)["d"] - (10 - 1000 * i_d)) < D("1e-12")


def test_temperatura_cambia_vt_y_el_diodo_contra_lambert():
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    fam = P.familia(c, Analisis("OP"), [{"parametro": "TEMP", "valores": [27, 100]}])
    mp.mp.dps = 40
    for _l, asig, r in fam:
        vt = mp.mpf("1.380649e-23") / mp.mpf("1.602176634e-19") * (mp.mpf(str(asig["TEMP"])) + mp.mpf("273.15"))
        i = vt / 1000 * mp.lambertw(mp.mpf("1e-14") * 1000 / vt * mp.exp((5 + mp.mpf("1e-14") * 1000) / vt)).real - mp.mpf("1e-14")
        assert abs(float(dict(r.puntos)["b"]) - float(5 - i * 1000)) < 1e-11
    with pytest.raises(EntradaInvalida, match="cero absoluto"):
        P.aplica(c, "TEMP", D(-300))


# ------------------------------------------------- búsqueda de objetivo ----

def test_busca_objetivo_del_divisor():
    r = corre(divisor(), Analisis("OBJETIVO", {
        "analisis": {"tipo": "OP"}, "medida": "V(n2)", "parametro": "R1",
        "desde": 100, "hasta": 100000, "objetivo": 8}))
    # 12·4k/(R1 + 4k) = 8 → R1 = 2 kΩ
    assert abs(r.medidas["valor"] - 2000) < D("1e-5")
    assert abs(r.medidas["medida_en_el_valor"] - 8) < D("1e-8")
    assert "Illinois" in r.medidas["metodo"]


def test_busca_objetivo_sin_cambio_de_signo_se_rehusa():
    with pytest.raises(EntradaInvalida, match="sin cambio de signo"):
        corre(divisor(), Analisis("OBJETIVO", {
            "analisis": {"tipo": "OP"}, "medida": "V(n2)", "parametro": "R1",
            "desde": 100, "hasta": 1000, "objetivo": 8}))


def test_busca_objetivo_en_alterna():
    # RC: |H| a 1 kHz = 1/√2 ⇔ ωRC = 1 → R = 1/(2π·1000·1µF)
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    from academic_core.domain.circuits.circuits import sim_ac

    def m(circ):
        return sim_ac.transferencia(circ, "V1", "in", "out", "0", [D(1000)])[0][1].modulus()
    r = P.busca_objetivo(c, "R1", 10, 10000, m, D(1) / D(2).sqrt())
    assert abs(float(r["valor"]) - 1 / (2 * math.pi * 1000 * 1e-6)) < 1e-6


# ----------------------------------------------------------- optimizador ----

def test_optimizador_del_divisor():
    r = corre(divisor(), Analisis("OPTIM", {
        "analisis": {"tipo": "OP"}, "medida": "V(n2)", "objetivo": 8,
        "limites": {"R1": (100, 100000)}}))
    assert abs(r.medidas["valores"]["R1"] - 2000) / 2000 < D("1e-5")
    assert "no es un óptimo certificado" in r.medidas["aviso"]


def test_optimizador_respeta_los_limites():
    # el objetivo (8 V) exige R1 = 2 kΩ, fuera de [3 k, 10 k]: queda en el límite
    r = P.optimiza(divisor(), {"R1": (3000, 10000)}, P.medidor(Analisis("OP"), "V(n2)"), 8)
    assert abs(r["valores"]["R1"] - 3000) / 3000 < D("1e-5")


# ------------------------------------------------------ curvas derivadas ----

def test_vth_y_kp_por_extrapolacion():
    vgs = [D(k) / 10 for k in range(0, 51)]
    ids = [D("0.5e-3") * max(D(0), v - D("1.2")) ** 2 for v in vgs]   # Kp = 1 mA/V²
    r = P.vth_extrapolada(vgs, ids)
    assert abs(r["vth"] - D("1.2")) < D("1e-12") and abs(r["kp"] - D("1e-3")) < D("1e-15")


def test_rango_lineal_de_tanh():
    xs = [D(k) / 1000 for k in range(-3000, 3001)]
    ys = [D(repr(math.tanh(float(x)))) for x in xs]
    r = P.rango_lineal(xs, ys)
    # sech²(x) = 10^(−1/20) → x = acosh(10^(1/40))
    x1 = math.acosh(10 ** (1 / 40))
    assert abs(float(r["hasta"]) - x1) < 2e-3 and abs(float(r["desde"]) + x1) < 2e-3
    assert abs(float(r["ganancia_max"]) - 1) < 1e-6


def test_interseccion_con_la_recta_de_carga_y_derivada():
    xs = [D(k) for k in range(11)]
    ys = [D("0.001") for _ in xs]                     # fuente de corriente ideal de 1 mA
    (qx, qy), = P.interseccion_recta(xs, ys, 10, 2000)
    assert qx == 8 and qy == D("0.001")
    d = P.derivada(xs, [x * x for x in xs])
    assert d[5] == (5, 10)
