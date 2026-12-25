# SPDX-License-Identifier: MIT
"""CI-6 §8.3: el punto de operación de `corre("OP")` (`sim_op`).

Oráculos independientes del Newton del motor:
* diodo en serie con R: forma cerrada con la W de Lambert (`mpmath.lambertw`);
* MOSFET en fuente común saturado: `Id = A(1+λ·VDD)/(1+A·λ·R)`, A = Kp/2·Vov²;
* BJT: KCL de Ebers-Moll escrita a mano y resuelta con `mpmath.findroot`;
* biestable NMOS: sus tres estados por cuadráticas resueltas a mano;
* lineal: potencias a mano y balance exacto.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_op
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
from academic_core.domain.circuits.units import Quantity
from academic_core.domain.circuits.units import parse_quantity as q

VT = "25.85 mV"


def diodo(c, ref, a, k, Is="1e-14 A", n="1"):
    c.add(Component(ref, "D", None, {"A": a, "K": k},
                    {"Is": q(Is), "n": q(n), "Vt": q(VT)}))


def nmos(c, ref, d, g, s, kp="1e-3", vto="1 V", lam="0"):
    c.add(Component(ref, "M", None, {"D": d, "G": g, "S": s, "B": s},
                    {"polarity": "NMOS", "Kp": Quantity(D(kp), _unit1(KP_DIM)),
                     "Vto": q(vto), "Lambda": Quantity(D(lam), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0")}))


def serie_diodo(v="5 V", r="1 kohm", Is="1e-14 A", n="1"):
    c = Circuit("d")
    c.add(Component("V1", "V", q(v), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q(r), {"1": "a", "2": "b"}))
    diodo(c, "D1", "b", "0", Is, n)
    return c


def lambert(V, R, Is, n):
    mp.mp.dps = 40
    nvt = mp.mpf(n) * mp.mpf("0.02585")
    V, R, Is = mp.mpf(V), mp.mpf(R), mp.mpf(Is)
    i = nvt / R * mp.lambertw(Is * R / nvt * mp.exp((V + Is * R) / nvt)).real - Is
    return i, V - i * R


# ------------------------------------------------------------- lineal ----

def test_lineal_potencias_a_mano_y_balance_exacto():
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("4 kohm"), {"1": "b", "2": "0"}))
    r = corre(c, Analisis("OP"))
    p = r.medidas["potencias"]
    i = Fraction(12, 6000)
    assert p["R1"] == i * i * 2000 and p["R2"] == i * i * 4000
    assert p["V1"] == -12 * i                      # entrega: absorbe negativo
    assert r.medidas["balance"] == 0


# ------------------------------------------------------------ diodo ----

def test_diodo_contra_lambert():
    r = corre(serie_diodo(), Analisis("OP"))
    i, vd = lambert(5, 1000, "1e-14", 1)
    v = dict(r.puntos)
    assert abs(float(v["b"]) - float(vd)) < 1e-12
    d = r.medidas["dispositivos"]["D1"]
    assert abs(float(d["Id"]) - float(i)) < 1e-15
    assert d["region"] == "directa"
    # gd = (Id + Is)/(n·Vt) en Shockley
    assert abs(float(d["gd"]) - float((i + mp.mpf("1e-14")) / mp.mpf("0.02585"))) < 1e-12
    assert r.medidas["rescate"] == "Newton desde cero"
    assert abs(r.medidas["balance"]) < D("1e-12")


def test_source_stepping_rescata_un_diodo_de_kiloamperios():
    # 50 V sobre 10 mΩ: con 50 iteraciones Newton desde cero no llega; GMIN no ayuda (la R
    # domina). CI-16 E5 subió el tope por defecto a 200, con el que ya converge solo (prueba de
    # abajo); aquí se fija 50 para seguir ejercitando el rescate, que es lo que se prueba.
    c = serie_diodo("50 V", "10 mohm")
    r = corre(c, Analisis("OP", {"max_iter": 50}))
    assert r.medidas["rescate"] == "source stepping"
    _i, vd = lambert(50, "0.01", "1e-14", 1)
    assert abs(float(dict(r.puntos)["b"]) - float(vd)) < 1e-9
    pasos = " ".join(p.regla for p in r.traza.pasos)
    assert "no converge" in pasos and "GMIN stepping se para" in pasos


def test_gmin_stepping_cada_paso_en_caliente_llega_a_la_misma_solucion():
    # con 7 iteraciones Newton desde cero no llega; la cadena de GMIN, sí
    r = corre(serie_diodo(), Analisis("OP", {"max_iter": 7}))
    assert r.medidas["rescate"] == "GMIN stepping"
    _i, vd = lambert(5, 1000, "1e-14", 1)
    assert abs(float(dict(r.puntos)["b"]) - float(vd)) < 1e-12


def test_nodeset_rescata_antes_que_los_escalonados():
    c = serie_diodo("50 V", "10 mohm")
    _i, vd = lambert(50, "0.01", "1e-14", 1)
    r = corre(c, Analisis("OP", {"max_iter": 50,       # ver la prueba de arriba (CI-16 E5)
                                 "nodeset": {"a": "50", "b": str(float(vd) + 0.001)}}))
    assert r.medidas["rescate"] == ".nodeset 1"


def test_con_200_iteraciones_el_diodo_de_kiloamperios_converge_sin_rescate():
    """CI-16 E5 (§19.2, 2026-11-23): el tope por defecto de Newton pasa de 50 a 200."""
    from academic_core.domain.circuits.mna.nonlinear import MAX_ITER
    assert MAX_ITER == 200
    r = corre(serie_diodo("50 V", "10 mohm"), Analisis("OP"))
    assert r.medidas["rescate"] == "Newton con pnjlim"
    _i, vd = lambert(50, "0.01", "1e-14", 1)              # oráculo independiente (Lambert W)
    assert abs(float(dict(r.puntos)["b"]) - float(vd)) < 1e-9


def test_limite_declarado_kiloamperios_en_miliohmios_da_ac_sim_002():
    # 50 V sobre 1 mΩ (5·10⁴ A): ni Newton, ni GMIN, ni source stepping
    with pytest.raises(sim_op.SimulacionSinConvergencia):
        corre(serie_diodo("50 V", "1 mohm"), Analisis("OP"))


def test_sin_convergencia_da_ac_sim_002():
    with pytest.raises(sim_op.SimulacionSinConvergencia) as e:
        corre(serie_diodo(), Analisis("OP", {"max_iter": 0}))
    assert e.value.code == "AC-SIM-002"
    assert "GMIN" in str(e.value) and "Qué hacer" in str(e.value)


# ------------------------------------------------------------- MOSFET ----

def test_mosfet_saturado_contra_la_forma_cerrada():
    c = Circuit("cs")
    c.add(Component("V1", "V", q("10 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("5 kohm"), {"1": "vdd", "2": "d"}))
    nmos(c, "M1", "d", "g", "0", kp="1e-3", vto="1 V", lam="0.02")
    r = corre(c, Analisis("OP"))
    A = Fraction(1, 2000) * 1                      # Kp/2·Vov², Vov = 1
    lam, vdd, R = Fraction(1, 50), 10, 5000
    i_d = A * (1 + lam * vdd) / (1 + A * lam * R)
    vds = vdd - R * i_d
    m = r.medidas["dispositivos"]["M1"]
    assert abs(m["Id"] - D(i_d.numerator) / i_d.denominator) < D("1e-18")
    assert m["region"].lower().startswith("sat")
    gm = Fraction(1, 1000) * 1 * (1 + lam * vds)
    assert abs(m["gm"] - D(gm.numerator) / gm.denominator) < D("1e-15")
    assert abs(m["ro"] - 1 / (D(A.numerator) / A.denominator * D("0.02"))) < D("1e-6")


def test_op_de_corriente_nula_sella_sin_invariante():
    # Inversor CMOS con VI = 0 V: vo = VDD, corriente y potencia nulas. Antes
    # abortaba con InvarianteRota: la potencia bruta era ~1e-70 W y el residuo
    # 5e-67 W no superaba el balance relativo.
    c = Circuit("cmos")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("0 V"), {"+": "vi", "-": "0"}))
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "gp", "2": "0"}))
    c.add(Component("M1", "M", None, {"D": "vo", "G": "gp", "S": "vdd", "B": "vdd"},
                    {"polarity": "PMOS", "Kp": Quantity(D("15e-6"), _unit1(KP_DIM)),
                     "Vto": q("1 V"), "Lambda": Quantity(D("0"), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0")}))
    nmos(c, "M2", "vo", "vi", "0", kp="64e-6", vto="1 V")
    r = corre(c, Analisis("OP"))
    assert abs(dict(r.puntos)["vo"] - D("5")) < D("1e-6")
    assert abs(r.medidas["balance"]) < D("1e-12")


# ---------------------------------------------------------------- BJT ----

def test_bjt_activa_contra_ebers_moll_a_mano():
    c = Circuit("bjt")
    c.add(Component("V1", "V", q("10 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R2", "R", q("200 kohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "e", "2": "0"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"},
                    {"Is": q("1e-16 A"), "Bf": q("100"), "Br": q("1"), "Nf": q("1"),
                     "Nr": q("1"), "Vt": q(VT), "polarity": "NPN"}))
    r = corre(c, Analisis("OP"))
    mp.mp.dps = 40
    Is, bf, br, vt = mp.mpf("1e-16"), 100, 1, mp.mpf("0.02585")
    af, ar = mp.mpf(bf) / (bf + 1), mp.mpf(br) / (br + 1)

    def em(vc, vb, ve):
        i_f = Is * (mp.exp((vb - ve) / vt) - 1)
        i_r = Is * (mp.exp((vb - vc) / vt) - 1)
        return i_f - i_r / ar, i_f / bf + i_r / br, -i_f / af + i_r

    def f(vc, vb, ve):
        ic, ib, ie = em(vc, vb, ve)
        return [(10 - vc) / 2000 - ic, (10 - vb) / 200000 - ib, -ie - ve / 1000]
    vc, vb, ve = mp.findroot(f, (5, 1.5, 0.8))
    v = dict(r.puntos)
    for nudo, ref in (("c", vc), ("b", vb), ("e", ve)):
        assert abs(float(v[nudo]) - float(ref)) < 1e-10
    q1 = r.medidas["dispositivos"]["Q1"]
    assert q1["region"] == "activa"
    ic = em(vc, vb, ve)[0]
    assert abs(float(q1["Ic"]) - float(ic)) < 1e-14
    # gm = gF = Is/Vt·e^(Vbe/Vt) ≈ (Ic + Is)/Vt en activa
    assert abs(float(q1["gm"]) - float(Is / vt * mp.exp((vb - ve) / vt))) < 1e-12
    # rπ = dVbe/dIb con Vbc fija: Ib = IF/Bf + IR/Br → rπ = Bf/gF
    assert abs(float(q1["rpi"]) - float(bf / (Is / vt * mp.exp((vb - ve) / vt)))) < 1e-6
    assert q1["ro"] is None and "Early" in q1["ro_nota"]


# ---------------------------------------------------------- biestable ----

def latch():
    c = Circuit("latch")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "vdd", "2": "x"}))
    c.add(Component("R2", "R", q("10 kohm"), {"1": "vdd", "2": "y"}))
    nmos(c, "M1", "x", "y", "0")
    nmos(c, "M2", "y", "x", "0")
    return c


def test_biestable_da_sus_tres_soluciones():
    r = corre(latch(), Analisis("OP", {"buscar_soluciones": True}))
    sols = r.medidas["soluciones"]
    assert r.medidas["n_soluciones"] == 3 and "biestable" in r.medidas["aviso"]
    # metaestable: 5u² + u − 4 = 0 → u = 0,8 → x = y = 1,8 V
    # estables: el nudo bajo cumple 5x² − 41x + 5 = 0 → x = (41 − √1581)/10; el alto = 5 V
    bajo = (41 - mp.sqrt(1581)) / 10
    esperadas = {(1.8, 1.8), (float(bajo), 5.0), (5.0, float(bajo))}
    halladas = {(round(float(s["x"]), 9), round(float(s["y"]), 9)) for s in sols}
    assert halladas == {(round(a, 9), round(b, 9)) for a, b in esperadas}


def test_sin_buscar_solo_da_la_primera():
    r = corre(latch(), Analisis("OP"))
    assert r.medidas["n_soluciones"] == 1 and "soluciones" not in r.medidas


# ---------------------------------------------------- verificación ----

def test_la_kcl_propia_falla_cerrado_si_un_dispositivo_miente(monkeypatch):
    real = sim_op.dispositivos

    def falso(c, v):
        out = real(c, v)
        out["D1"]["Id"] *= D("1.001")
        return out
    monkeypatch.setattr(sim_op, "dispositivos", falso)
    with pytest.raises(InvarianteRota, match="KCL"):
        corre(serie_diodo(), Analisis("OP"))


def test_op_con_condensador_y_bobina_usa_el_equivalente_en_continua():
    # antes: «hay reactivos (C1)» y se rehusaba
    c = Circuit("rlc")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "b", "2": "c"}))
    c.add(Component("R2", "R", q("4 kohm"), {"1": "c", "2": "0"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "c", "2": "0"}))
    r = corre(c, Analisis("OP"))
    v = dict(r.puntos)
    assert v["b"] == v["c"] == 8                    # L en corto, C abierto: 10·4k/5k
    assert r.medidas["balance"] == 0
    assert any("equivalente en continua" in p.regla for p in r.traza.pasos)


def test_op_con_resistencias_colgantes():
    # RC sin el C en continua: «out» cuelga de R1 (V = V(in), sin corriente)
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    r = corre(c, Analisis("OP"))
    assert dict(r.puntos)["out"] == 1 and r.medidas["balance"] == 0
    assert not r.informe.avisos                     # desde 2026-12-22 el serie-paralelo lo resuelve a la primera
    # con dos R colgantes, a la primera por nudos (desde 2026-12-25 el serie-paralelo sabe que ahí no hay camino que reducir)
    c = Circuit("rrc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "m"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "m", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    r = corre(c, Analisis("OP"))
    assert dict(r.puntos)["out"] == 1 and r.medidas["balance"] == 0
    assert dict(r.puntos)["m"] == 1 and not r.informe.avisos
    assert any(p.regla.startswith("elegido NODAL") for p in r.traza.pasos) and any(p.regla.startswith("segundo camino") for p in r.traza.pasos)
