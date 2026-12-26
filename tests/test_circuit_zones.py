# SPDX-License-Identifier: MIT
"""Barrido en continua › en qué zona está cada pieza. Las fronteras que se esperan están despejadas a mano, y las de UMA-03 son las oficiales."""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from academic_core.application import circuit_examples as X
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.estados_barrido import estados_en_barrido

#: Examen extraordinario ITIG 02/03, problema 5 (R. Navas-González, UMA, p. 19 y 23-24): inversor CMOS
UMA_03 = """V1 vdd 0 5
V2 vi 0 2.5
M1 vo vi vdd vdd PMOS W=100u L=100u
M2 vo vi 0 0 NMOS W=100u L=100u
.model PMOS PMOS (LEVEL=1 KP=25u VTO=-1 LAMBDA=0 PHI=0 GAMMA=0)
.model NMOS NMOS (LEVEL=1 KP=25u VTO=1 LAMBDA=0 PHI=0 GAMMA=0)"""


def zones(text, **asked):
    r = S.simulate(text, "dc", [], {"zones": "1", **asked})
    assert not r.error and not r.notes, (r.error, r.notes)
    return r.data["zones"]


def test_the_official_exam():
    rows = {tuple(r[1:]): r[0] for r in zones(UMA_03, what="V2", **{"from": "0", "to": "5"})["rows"]}
    assert rows["saturación", "óhmica"] == "2,5 V a 4 V"                  # (a): MP en saturación y MN en óhmica
    assert len(rows) == 4


def test_a_transistor_switch_by_hand():
    z = zones(X.example("rtl")[0], what="VA", **{"from": "0", "to": "5"})
    assert z["rows"] == [["0 V a 0,7 V", "cortado"], ["0,7 V a 1,18 V", "en activa"], ["1,18 V a 5 V", "saturado"]]      # 0,7 + 10k·(5 − 0,2)/(100·1k)
    half = zones(X.example("rtl")[0], what="VA", beta="50", **{"from": "0", "to": "5"})
    assert half["rows"][1][0] == "0,7 V a 1,66 V" and half["beta"] == ""


def test_upside_down_and_a_diode():
    text = X.example("rtl")[0].replace("VA a 0 5", "VA 0 a -5")
    z = zones(text, what="VA", **{"from": "-5", "to": "0"})
    assert [r[0] for r in z["rows"]] == ["−5 V a −1,18 V", "−1,18 V a −0,7 V", "−0,7 V a 0 V"] and z["rows"][-1][1] == "cortado"
    assert [r[1] for r in zones(X.example("diodo")[0])["rows"]] == ["cortado", "conduce"]


def test_one_mos_with_its_resistor():
    """NMOS con 10 kΩ a 5 V, k = 100 µA/V²: pasa a óhmica cuando 5 − (k/2)·R·v² = v, con v = V_GS − 1."""
    v = -1 + math.sqrt(1 + 4 * 0.5 * 5)
    z = zones("VDD vdd 0 5\nVG g 0 2\nRD vdd d 10k\nM1 d g 0 0 MN\n.model MN NMOS(KP=100u VTO=1)", what="VG", **{"from": "0", "to": "5"})
    edge = f"{1 + v / (2 * 0.5):.3f}".replace(".", ",")
    assert [r[1] for r in z["rows"]] == ["cortado", "saturación", "óhmica"] and z["rows"][1][0] == f"1 V a {edge} V"
    assert z["fields"] == []


def test_where_it_is_offered_and_what_is_refused():
    assert not S.simulate(X.example("divisor")[0], "dc", [], {}).data["zoned"]
    assert S.simulate(X.example("rtl")[0], "dc", [], {"what": "VA"}).data["zoned"]
    assert not S.simulate(X.example("rtl")[0], "dc", [], {"what": "RC"}).data["zoned"]
    assert "zones" not in S.simulate(X.example("rtl")[0], "dc", [], {"what": "VA"}).data                # sin pedirlo no se calcula
    c = G.load(G.rig(UMA_03), [])
    for args, kw in ((("V9", 0, 5), {}), ((c.ref("V2"), 5, 0), {}), ((c.ref("V2"), 0, 5), {"muestras": 1}), ((c.ref("V2"), 0, 5), {"tolerancia": 0})):
        with pytest.raises(EntradaInvalida):
            estados_en_barrido(c.circuit, {}, *args, **kw)


def test_the_pieces_cover_the_sweep():
    c = G.load(G.rig(UMA_03), [])
    got = estados_en_barrido(c.circuit, {}, c.ref("V2"), 0, 5, muestras=23)
    assert got.tramos[0][0] == 0 and got.tramos[-1][1] == 5 and all(a[1] == b[0] for a, b in zip(got.tramos, got.tramos[1:]))
    assert [round(float(t[1]), 4) for t in got.tramos] == [1, 2.5, 4, 5] and got.tolerancia == Fraction(5, 10 ** 6)


@pytest.mark.parametrize(("lo", "hi"), [("0", "5"), ("2.4", "2.8")])
def test_a_cmos_gate_can_be_swept_through_its_threshold(lo, hi):
    """Un punto en que los dos transistores saturan a la vez tiraba el barrido entero con un aviso interno."""
    r = S.simulate(X.example("nand")[0], "dc", ["V(y)"], {"what": "VA", "from": lo, "to": hi})
    y = [float(v) for v in r.curves[0].y]
    assert not r.error and all(a >= b - 1e-9 for a, b in zip(y, y[1:]))
    lost = 81 - len(y)
    assert (f"En {lost} de los 81" in r.checked) == (lost > 0)
    if hi == "5":                                                          # V_Y = 5 con la entrada a 0 y, con ella a 5, 0
        assert y[0] == pytest.approx(5) and y[-1] == pytest.approx(0, abs=1e-6)
        assert (r.data["kpi"][0]["value"], r.data["kpi"][0]["note"]) == ("0 V", "pendiente 0")        # y no 100 pV de redondeo


def test_a_gate_starts_looking_at_its_input_and_its_output():
    assert {k: G.default_probes(G.rig(X.example(k)[0])) for k in ("nand", "and", "rtl", "bjt", "rlc")} == {
        "nand": ["V(a)", "V(y)"], "and": ["V(a)", "V(y)"], "rtl": ["V(a)", "V(y)"], "bjt": ["V(in)", "V(c)"], "rlc": ["V(in)", "V(out)"]}
