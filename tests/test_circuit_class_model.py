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


# -- la salida frente a la entrada (barrido en continua) --------------------------------------------------
UMA = "UMA, Dispositivos Electrónicos, colección con soluciones"
MODEL = "\n.model QMOD NPN(Bf=100)\n.model QP NPN(Bf=100)\n.model DG D"
UMA_04 = "V1 vcc 0 5\nV2 vi 0 1.5\nR1 vi b1 800k\nR2 vcc c1 10k\nQ1 c1 b1 e1 QMOD\nQ2 e1 e1 0 QMOD" + MODEL                       # ordinario II 03/04, p. 27/29
UMA_11 = "V1 vcc 0 5\nV2 va 0 5\nV3 vb 0 0\nD1 va n1 DG\nD2 vb n1 DG\nR1 n1 b 1.8k\nR2 b 0 1.2k\nR3 vcc c 2k\nQ1 c b 0 QP" + MODEL    # ordinario ITIG 04/05, p. 61/63-66
UMA_15 = "V1 vcc 0 5\nV2 vi 0 1\nR1 vi b 100k\nR2 b 0 100k\nR3 vcc c 200k\nR4 c 0 200k\nQ1 c b 0 QP" + MODEL                       # ordinario ITIG 05/06, p. 79/81-82


def curve(text, probe, **more):
    run_ = S.simulate(text, "dc", [probe], {"what": "V2", "from": "0", "to": "5", "model": "1", **more})
    assert not run_.error, run_.error
    return run_


@pytest.mark.parametrize("text, probe, official", [
    (UMA_04, "V(c1)", {"V_OH": "5 V", "V_OL": "0,9 V", "V_IL": "1,4 V", "V_IH": "4,68 V"}),
    (UMA_11, "V(c)", {"V_OH": "5 V", "V_OL": "0,2 V", "V_IL": "2,45 V", "V_IH": "2,49 V", "NM_L": "2,25 V", "NM_H": "2,51 V", "P de V1, entrada a 1": "12 mW"})])
def test_official_logic_levels(text, probe, official):
    """Los valores impresos llevan dos decimales: la tolerancia es media unidad de la última cifra."""
    got = {k["name"].replace(f" de {probe}", ""): k["value"] for k in curve(text, probe).data["model"]["kpi"]}
    for name, said in official.items():
        (a, unit), (b, same) = (v.replace(",", ".").split() for v in (got[name], said))
        assert unit == same and float(a) == pytest.approx(float(b), abs=0.0051), name


def test_official_fan_out():
    """UMA, examen ITIS 06/07 septiembre, problema 2 (p. 99 y 102): 36 puertas. β, V_BE y V_CE,sat son los que halla el propio examen
    en otro apartado y aquí se escriben: por la pantalla, el ejercicio está resuelto en parte."""
    text = "V1 vcc 0 3\nV2 va 0 0\nR1 vcc c 1k\nR2 va b 5k\nQ1 c b 0 QP" + MODEL
    r = S.simulate(text, "dc", ["V(c)"], {"what": "V2", "from": "0", "to": "3", "model": "1", "beta": "50", "vbe": "0.622", "vce": "0.1", "fan": "1"})
    assert next(k["value"] for k in r.data["model"]["kpi"] if k["name"].startswith("Puertas")) == "36"
    assert not any(k["name"].startswith("Puertas") for k in curve(UMA_15, "V(c)").data["model"]["kpi"])     # sin pedirlo no se calcula


def test_official_pieces():
    rows = curve(UMA_15, "V(c)").data["model"]["tables"][0]["rows"]
    assert [r[1] for r in rows] == ["Q1 cortado", "Q1 en activa", "Q1 saturado"]
    assert [r[2] for r in rows] == ["2,5", "−100·V2 + 142,5", "0,2"] and rows[0][0].endswith("1,4 V") and rows[1][0].endswith("1,423 V")


def test_the_class_curve_goes_with_the_real_one():
    r = curve(UMA_15, "V(c)")
    line = r.model[0]
    assert line.x[0] == 0 and line.x[-1] == 5 and all(a <= b for a, b in zip(line.x, line.x[1:]))
    for x in (0, 0.5, 4, 5):
        assert float(S.at(r.curves[0], x)) == pytest.approx(float(S.at(line, x)), abs=0.2)


def test_it_is_only_offered_with_a_bipolar_and_a_voltage_source():
    assert S.simulate(UMA_15, "dc", ["V(c)"], {"what": "V2"}).data["classy"]
    assert not S.simulate(UMA_15, "dc", ["V(c)"], {"what": "R3"}).data["classy"]
    assert not S.simulate(X.example("divisor")[0], "dc", [], {}).data["classy"]


def test_what_cannot_be_drawn_keeps_the_real_curve():
    r = S.simulate(UMA_15, "dc", ["I(R3)"], {"what": "V2", "model": "1"})
    assert not r.error and r.curves and not r.model and "nudo" in r.notes[-1]
    r = S.simulate(UMA_15, "dc", ["V(c)"], {"what": "V2", "model": "1", "beta": "0"})
    assert r.curves and not r.model and "β" in r.notes[-1]


def test_a_source_drawn_upside_down():
    up = curve(UMA_15, "V(c)").data["model"]["tables"][0]["rows"]
    r = S.simulate(UMA_15.replace("V2 vi 0 1", "V2 0 vi -1"), "dc", ["V(c)"], {"what": "V2", "from": "-5", "to": "0", "model": "1"})
    down = r.data["model"]["tables"][0]["rows"]
    assert [x[1] for x in down] == [x[1] for x in up][::-1] and down[1][2] == "100·V2 + 142,5"
