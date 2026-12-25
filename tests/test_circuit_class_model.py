# SPDX-License-Identifier: MIT
"""«Transformar» › «Modelo de clase». Las cuentas de referencia se rehacen aquí a mano; UMA-01 es un examen con solución oficial."""

from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.application import circuit_examples as X
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S
from academic_core.application import circuit_transform as T
from academic_core.application.circuit_autolayout import draw
from academic_core.application.circuit_scene import scene
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, prueba_estado, solve_piecewise_bjt

FIXED = "VCC vcc 0 10\nRB vcc b 470k\nRC vcc c 1k\nQ1 c b 0 QN\n.model QN NPN(Bf=100)"
PNP = "V1 e 0 5\nR1 b 0 100k\nR3 c 0 1k\nQ1 c b e QP\n.model QP PNP(Bf=80)"
#: UMA-01: Dispositivos Electrónicos, examen ordinario ITIG 02/03, problema 1 (R. Navas-González, UMA, págs. 11 y 13)
UMA_01 = "V1 vcc 0 10\nR1 vcc na 1meg\nR2 na 0 1meg\nD1 na b DM\nD2 e 0 DM\nQ1 c b e QMOD\nR3 vcc c 10k\n.model DM D\n.model QMOD NPN(Bf=100)"


def run(text, **asked):
    s = T.transform(text, "bjt_clase", asked)
    assert not s.error, s.error
    return s


def point(s, ref="Q1"):
    return next(r[1:] for r in s.result["tables"][1]["rows"] if r[0] == ref)


def test_active_by_hand():
    s = run(FIXED)
    ib = (10 - 0.7) / 470                                           # mA
    assert point(s) == ["19,79 µA", "1,979 mA", "0,7 V", "8,021 V"] and ib * 1000 == pytest.approx(19.79, abs=0.005) and 10 - 100 * ib == pytest.approx(8.021, abs=0.0005)
    assert s.steps[1].title == "Q1: en activa" and s.result["ok"] and "3 combinaciones" in s.checked


def test_saturation_and_cut_by_hand():
    s = run(FIXED.replace("470k", "47k"))                           # I_B = 197,9 µA; β·I_B = 19,8 mA > (10 − 0,2)/1k = 9,8 mA
    assert point(s) == ["197,9 µA", "9,8 mA", "0,7 V", "0,2 V"] and "saturado" in s.steps[1].title
    s = run(FIXED.replace("RB vcc b 470k", "RB g b 470k\nVG g 0 0.5"))
    assert point(s)[:2] == ["0 A", "0 A"] and "cortado" in s.steps[1].title


def test_a_wrong_guess_is_refuted_with_its_numbers():
    s = run(FIXED, states={"Q1": "SATURACION"})
    rows = s.result["tables"][0]["rows"]
    assert not s.result["ok"] and not s.checked and [r[-1][0] for r in rows] == ["✓", "✓", "✗"] and rows[2][2] == "β·I_B − I_C = −7,821 mA"
    assert "no se cumple" in s.steps[-1].why
    s = run(FIXED, states={"Q1": "CORTE"})
    assert not s.result["ok"] and s.result["tables"][0]["rows"][0][2:4] == ["V_BE = 10 V", "V_BE ≤ 0,7 V"]


def test_the_data_can_be_changed():
    assert point(run(FIXED, beta="200"))[1] == "3,957 mA"
    assert point(run(FIXED, vbe="0", vce="0"))[0] == "21,28 µA"
    for bad in ({"beta": "0"}, {"beta": "x"}, {"vbe": "-1"}, {"vce": "3"}):
        assert T.transform(FIXED, "bjt_clase", bad).error


def test_pnp_and_zener():
    s = run(PNP)
    assert point(s) == ["43 µA", "3,44 mA", "0,7 V", "1,56 V"] and s.result["tables"][0]["rows"][1][3] == "V_EC ≥ 0,2 V" and "V_EB" in s.notes[0]
    s = run(PNP.replace(".model QP", "D1 0 c DZ\n.model DZ D(Is=1e-14 BV=3)\n.model QP"))
    assert s.steps[-1].volts["c"] == "3 V" and any("en ruptura" in x.title for x in s.steps)


OFFICIAL = {"I_B": "5,8 µA", "I_C": "580 µA", "V_BE": "0,7 V", "V_CE": "3,5 V"}


def test_the_official_exam():
    s = run(UMA_01)
    assert dict(zip(OFFICIAL, point(s), strict=True)) == OFFICIAL
    assert s.steps[-1].volts["c"] == "4,2 V"                         # vo
    assert [r[2] for r in s.result["tables"][0]["rows"][:2]] == ["I = 5,8 µA", "I = 585,8 µA"]      # I_DB, I_DE


@pytest.mark.parametrize("text", [FIXED, FIXED.replace("470k", "47k"), PNP, UMA_01, X.example("bjt")[0]])
def test_what_is_left_is_a_circuit_that_gives_the_same(text):
    """El circuito con fuentes, abierto en Resolver, tiene que dar las mismas tensiones (otro camino: el resolutor lineal de siempre)."""
    s = run(text)
    G.rig(s.text)
    draw(s.lines, s.extra)
    volts = S.simulate(s.text, "op", [], {}).data["nodes"]
    for node, said in s.steps[-1].volts.items():
        number = float(said.split()[0].replace(",", ".").replace("−", "-")) * (1e-3 if said.endswith("mV") else 1)
        assert float(volts[node]) == pytest.approx(number, rel=1e-3, abs=1e-3), node


@pytest.mark.parametrize("state", ["CORTE", "ACTIVA", "SATURACION"])
@pytest.mark.parametrize("text", [FIXED, PNP])
def test_every_state_is_drawn(text, state):
    s = run(text, states={"Q1": state})
    r = G.rig(text)
    sketch = draw(r.lines, r.extra)
    pictures = [scene(sketch, p.ref, values=p.volts, subs=p.subs)["items"] for p in s.steps]
    assert pictures[0] != pictures[1]


def test_when_it_is_offered():
    def offered(text):
        return "bjt_clase" in [m["id"] for m in T.modes(G.rig(text))]
    assert offered(FIXED) and not offered("V1 a 0 5\nR1 a 0 1k") and not offered(X.example("diodo")[0])


def test_too_many_are_not_tried():
    many = "VCC v 0 10\n" + "\n".join(f"RB{i} v b{i} 470k\nRC{i} v c{i} 1k\nQ{i} c{i} b{i} 0 QN" for i in range(1, 8)) + "\n.model QN NPN(Bf=100)"
    assert "2187 combinaciones" in T.transform(many, "bjt_clase", {}).error
    s = run(many, states={f"Q{i}": "ACTIVA" for i in range(1, 8)})
    assert s.result["ok"]


def test_the_engine_test_of_a_state_agrees_with_the_search():
    circuit = G.load(G.rig(FIXED), []).circuit
    models = {"Q1": ModeloBJTTramos("Q1", beta=F(100))}
    best = solve_piecewise_bjt(circuit, models)
    for state in ("CORTE", "ACTIVA", "SATURACION"):
        tried = prueba_estado(circuit, models, {"Q1": state})
        assert tried.vale == (best.estados == {"Q1": state})
    assert prueba_estado(circuit, models, best.estados).bjt == best.bjt
    for wrong in ({}, {"Q1": "ON"}, {"Q1": "ACTIVA", "Q2": "CORTE"}):
        with pytest.raises(EntradaInvalida):
            prueba_estado(circuit, models, wrong)
