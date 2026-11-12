# SPDX-License-Identifier: MIT
"""CI-6 §8.4: temperatura de MOSFET/JFET, `Br(T)` y `EG(T)` (Varshni).

Oráculos: las fórmulas del docstring de `sim_parametrico` evaluadas aparte
con `mpmath` (40 cifras) o `Decimal` a 60 cifras, y la ley cuadrática del
MOSFET / JFET saturados (Id cerrado) para el OP por `corre` a otra
temperatura. Con `eg_t = "varshni"`: el diodo contra Lambert W con Is(T)
de la fórmula general. A `tnom` el modelo no cambia nada.

Límites: son modelos de libro (nivel 1, β de ngspice); los coeficientes de
Varshni son los del Si de SPICE3/ngspice, no medidas. No se contrasta con
ngspice aquí.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_parametrico as P
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
from academic_core.domain.circuits.units import Quantity, Unit
from academic_core.domain.circuits.units import parse_quantity as q

UNO = Unit("1", "1", "", (0,) * 7, D(1))
K_Q = mp.mpf("1.380649e-23") / mp.mpf("1.602176634e-19")

@pytest.fixture(autouse=True)
def _precision_mpmath():
    """Precisión de los oráculos sin tocar la global de mpmath para otras pruebas."""
    previa = mp.mp.dps
    mp.mp.dps = 40
    yield
    mp.mp.dps = previa



def _mos_cs(pol="NMOS"):
    s = 1 if pol == "NMOS" else -1
    c = Circuit("cs")
    c.add(Component("V1", "V", q(f"{s * 10} V"), {"+": "dd", "-": "0"}))
    c.add(Component("V2", "V", q(f"{s * 3} V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "dd", "2": "d"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                    {"polarity": pol, "Kp": Quantity(D("1e-3"), _unit1(KP_DIM)),
                     "Vto": q("1 V"), "Lambda": Quantity(D(0), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": Quantity(D(0), UNO)}))
    return c


def _jfet_cs(pol="NCHAN"):
    s = 1 if pol == "NCHAN" else -1
    c = Circuit("j")
    c.add(Component("V1", "V", q(f"{s * 10} V"), {"+": "dd", "-": "0"}))
    c.add(Component("V2", "V", q(f"{-s * 1} V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "dd", "2": "d"}))
    c.add(Component("J1", "J", None, {"D": "d", "G": "g", "S": "0"},
                    {"polarity": pol, "Idss": q("4 mA"), "Vp": q("2 V"),
                     "Lambda": Quantity(D(0), _unit1(LAMBDA_DIM))}))
    return c


@pytest.mark.parametrize("pol", ["NMOS", "PMOS"])
@pytest.mark.parametrize("temp,mt", [(127, {}), (-40, {"tcv": "-0.002"}),
                                     (85, {"bex": "-2", "tcv": "-0.0015"})])
def test_mosfet_saturado_a_otra_temperatura(pol, temp, mt):
    caliente = P.aplica(_mos_cs(pol), "TEMP", D(temp), mt)
    razon = (mp.mpf(temp) + mp.mpf("273.15")) / (27 + mp.mpf("273.15"))
    kp = mp.mpf("1e-3") * razon ** mp.mpf(mt.get("bex", "-1.5"))
    vto = 1 + mp.mpf(mt.get("tcv", "0")) * (temp - 27)
    i_d = kp / 2 * (3 - vto) ** 2
    vd = 10 - 1000 * i_d                     # magnitudes (PMOS: con signo opuesto)
    assert vd > 3 - vto                      # sigue saturado
    r = corre(caliente, Analisis("OP"))
    s = 1 if pol == "NMOS" else -1
    assert abs(float(dict(r.puntos)["d"]) - s * float(vd)) < 1e-12
    m = next(x for x in caliente.components if x.ref == "M1").parameters
    assert abs(float(m["Kp"].to_base()) - float(kp)) < 1e-18


@pytest.mark.parametrize("pol", ["NCHAN", "PCHAN"])
@pytest.mark.parametrize("temp,mt", [(127, {"vptc": "-0.002", "betatce": "-0.5"}),
                                     (0, {"betatce": "0.3"}), (27, {"vptc": "0.01"})])
def test_jfet_saturado_a_otra_temperatura(pol, temp, mt):
    caliente = P.aplica(_jfet_cs(pol), "TEMP", D(temp), mt)
    dt = temp - 27
    vp = 2 + mp.mpf(mt.get("vptc", "0")) * dt
    idss = mp.mpf("4e-3") * mp.mpf("1.01") ** (mp.mpf(mt.get("betatce", "0")) * dt) * (vp / 2) ** 2
    i_d = idss * (1 - 1 / vp) ** 2           # Vgs = −1 (magnitud con la polaridad)
    r = corre(caliente, Analisis("OP"))
    s = 1 if pol == "NCHAN" else -1
    assert abs(float(dict(r.puntos)["d"]) - s * float(10 - 1000 * i_d)) < 1e-12


def test_a_tnom_los_fet_no_cambian():
    for c, ref, campos in ((_mos_cs(), "M1", ("Kp", "Vto")), (_jfet_cs(), "J1", ("Vp", "Idss"))):
        a = next(x for x in c.components if x.ref == ref).parameters
        b = next(x for x in P.aplica(c, "TEMP", D(27), {"tcv": "-0.002", "vptc": "0.01",
                                                         "betatce": "1"}).components
                 if x.ref == ref).parameters
        for k in campos:
            assert b[k].to_base() == a[k].to_base(), k


def test_br_sigue_a_xtb_como_bf():
    b = Circuit("q")
    b.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-15 A"), "Bf": q("100"), "Br": q("2"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV")}))
    out = P.aplica(b, "TEMP", D(127), {"xtb": "1.5"}).components[0].parameters
    with decimal.localcontext(decimal.Context(prec=60)):
        razon = (D(127) + D("273.15")) / (D(27) + D("273.15"))
        assert abs(out["Br"].to_base() / (2 * razon ** D("1.5")) - 1) < D("1e-45")
        assert abs(out["Bf"].to_base() / (100 * razon ** D("1.5")) - 1) < D("1e-45")
    sin = P.aplica(b, "TEMP", D(127), {}).components[0].parameters
    assert "Br" not in sin or sin["Br"].to_base() == 2


def test_eg_varshni_y_diodo_contra_lambert():

    def eg(t):
        return mp.mpf("1.16") - mp.mpf("7.02e-4") * t * t / (t + 1108)
    assert abs(float(P.eg_varshni(D("300"))) - float(eg(mp.mpf(300)))) < 1e-30
    assert 1.11 < float(P.eg_varshni(D("300"))) < 1.13   # el gap del Si, ~1,12 eV a 300 K
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1.2"), "Vt": q("25.85 mV")}))
    for temp in (27, 125, -40):
        r = corre(P.aplica(c, "TEMP", D(temp), {"eg_t": "varshni"}), Analisis("OP"))
        tk, tn = mp.mpf(temp) + mp.mpf("273.15"), 27 + mp.mpf("273.15")
        vt, vtn, n = K_Q * tk, K_Q * tn, mp.mpf("1.2")
        is_t = mp.mpf("1e-14") * (tk / tn) ** (3 / n) * mp.exp((eg(tn) / vtn - eg(tk) / vt) / n)
        nvt = n * vt
        i = nvt / 1000 * mp.lambertw(is_t * 1000 / nvt * mp.exp((5 + is_t * 1000) / nvt)).real - is_t
        assert abs(float(dict(r.puntos)["b"]) - float(5 - i * 1000)) < 1e-10, temp


def test_varshni_difiere_de_eg_constante_y_coincide_a_tnom():
    c = Circuit("d")
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    a = P.aplica(c, "TEMP", D(27), {"eg_t": "varshni"}).components[0].parameters["Is"]
    b = P.aplica(c, "TEMP", D(27), {}).components[0].parameters["Is"]
    assert abs(a.to_base() / b.to_base() - 1) < D("1e-40")
    a = P.aplica(c, "TEMP", D(125), {"eg_t": "varshni"}).components[0].parameters["Is"]
    b = P.aplica(c, "TEMP", D(125), {}).components[0].parameters["Is"]
    assert abs(a.to_base() / b.to_base() - 1) > D("0.01")


def test_rehusa_lo_que_no_tiene_sentido():
    with pytest.raises(EntradaInvalida, match="eg_t"):
        P.aplica(_mos_cs(), "TEMP", D(50), {"eg_t": "otra"})
    with pytest.raises(EntradaInvalida, match="Vto\\(T\\)"):
        P.aplica(_mos_cs(), "TEMP", D(600), {"tcv": "-0.002"})
    with pytest.raises(EntradaInvalida, match="Vp\\(T\\)"):
        P.aplica(_jfet_cs(), "TEMP", D(-300 + 274), {"vptc": "0.1"})
