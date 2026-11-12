# SPDX-License-Identifier: MIT
"""CI-6 §8.3 (3): la comprobación de la hipótesis de región como paso.

`sim_op.hipotesis_region` recalcula la región con las desigualdades de libro
(código aparte del clasificador de cada motor de dispositivo) y la compara
con la de `sim_op.dispositivos` (el motor). Pruebas:

- una **rejilla** de tensiones de terminal (no hace falta resolver nada) para
  diodo, BJT NPN/PNP, MOSFET N/P con y sin efecto cuerpo y JFET N/P: las dos
  clasificaciones coinciden en todos los puntos y se recorren todas las
  regiones;
- si el motor diera otra región (se estropea a propósito), `InvarianteRota`;
- en `corre("OP")` cada dispositivo deja su paso VERIFY con los números.

Límites: rejillas finitas; en las fronteras exactas manda la desigualdad
escrita (la misma convención ≤/< que documenta cada motor).
"""

from __future__ import annotations

from decimal import Decimal as D
from itertools import product

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_op
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
from academic_core.domain.circuits.units import Quantity, Unit
from academic_core.domain.circuits.units import parse_quantity as q

UNO = Unit("1", "1", "", (0,) * 7, D(1))
REJILLA = [D(x) for x in ("-6", "-2.5", "-1", "-0.3", "0", "0.2", "0.49", "0.5", "0.7",
                          "1", "1.5", "2", "3", "5", "9")]


def _diodo():
    c = Circuit("d")
    c.add(Component("D1", "D", None, {"A": "a", "K": "k"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.025852 V")}))
    return c


def _bjt(pol):
    c = Circuit("q")
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"},
                    {"polarity": pol, "Is": q("1e-15 A"), "Bf": q("100"), "Br": q("1"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q("0.025852 V")}))
    return c


def _mos(pol, gamma="0"):
    c = Circuit("m")
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "s", "B": "b"},
                    {"polarity": pol, "Kp": Quantity(D("1e-3"), _unit1(KP_DIM)),
                     "Vto": q("1 V"), "Lambda": Quantity(D("0.01"), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": Quantity(D(gamma), UNO)}))
    return c


def _jfet(pol):
    c = Circuit("j")
    c.add(Component("J1", "J", None, {"D": "d", "G": "g", "S": "s"},
                    {"polarity": pol, "Idss": q("4 mA"), "Vp": q("2 V"),
                     "Lambda": Quantity(D("0.01"), _unit1(LAMBDA_DIM))}))
    return c


def _recorre(c, nudos):
    vistas = set()
    for vals in product(REJILLA, repeat=len(nudos)):
        v = dict(zip(nudos, vals))
        disp = sim_op.dispositivos(c, v)
        (ref, region, texto), = sim_op.hipotesis_region(c, v, disp)
        vistas.add(region)
        assert disp[ref]["hipotesis"] == texto
    return vistas


def test_diodo():
    assert _recorre(_diodo(), ["a", "k"]) == {"directa", "inversa"}


@pytest.mark.parametrize("pol", ["NPN", "PNP"])
def test_bjt_las_cuatro_regiones(pol):
    assert _recorre(_bjt(pol), ["c", "b", "e"]) == {"activa", "saturación", "corte",
                                                     "activa inversa"}


@pytest.mark.parametrize("pol,gamma", [("NMOS", "0"), ("PMOS", "0"), ("NMOS", "0.4"),
                                       ("PMOS", "0.4")])
def test_mosfet_las_tres_regiones_con_y_sin_efecto_cuerpo(pol, gamma):
    vistas = _recorre(_mos(pol, gamma), ["d", "g", "b"])     # fuente en 0
    assert vistas == {"corte", "óhmica (triodo)", "saturación"}


@pytest.mark.parametrize("pol", ["NCHAN", "PCHAN"])
def test_jfet_las_tres_regiones(pol):
    assert _recorre(_jfet(pol), ["d", "g"]) == {"corte", "óhmica (triodo)", "saturación"}


def test_una_region_del_motor_distinta_se_detecta():
    c = _bjt("NPN")
    v = {"c": D(5), "b": D("0.7"), "e": D(0)}
    disp = sim_op.dispositivos(c, v)
    assert disp["Q1"]["region"] == "activa"
    disp["Q1"]["region"] = "saturación"
    with pytest.raises(InvarianteRota, match="Q1"):
        sim_op.hipotesis_region(c, v, disp)
    m = _mos("NMOS")
    v = {"d": D(5), "g": D(3), "b": D(0)}
    disp = sim_op.dispositivos(m, v)
    disp["M1"]["region"] = "triode"
    with pytest.raises(InvarianteRota, match="M1"):
        sim_op.hipotesis_region(m, v, disp)


def test_corre_deja_un_paso_por_dispositivo():
    c = Circuit("ec")
    c.add(Component("V1", "V", q("12 V"), {"+": "cc", "-": "0"}))
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "cc", "2": "b"}))   # Ic ≈ 1,1 mA
    c.add(Component("R2", "R", q("2 kohm"), {"1": "cc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-15 A"), "Bf": q("100"), "Br": q("1"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q("0.025852 V")}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "cc", "2": "k"}))
    c.add(Component("D1", "D", None, {"A": "k", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.025852 V")}))
    r = corre(c, Analisis("OP"))
    pasos = [p for p in r.traza.pasos if p.regla.startswith("hipótesis de región")]
    assert [p.regla for p in pasos] == ["hipótesis de región de D1: directa",
                                        "hipótesis de región de Q1: activa"]
    assert all(p.fase == "VERIFY" for p in pasos)
    assert "Vbe = " in pasos[1].despues and "Vbc = " in pasos[1].despues
