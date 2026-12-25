# SPDX-License-Identifier: MIT
"""Simular › «Tabla de verdad». UMA-16 es un examen con solución oficial; las demás puertas son las de cualquier libro."""

from __future__ import annotations

import pytest

from academic_core.application import circuit_examples as X
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S

#: Examen ordinario ITIG 05/06, problema 2 (R. Navas-González, UMA, p. 79 y 85): OR de diodos y un inversor NMOS
UMA_16 = """V1 vdd 0 5
V2 va 0 0
V3 vb 0 0
D1 va n1 DG
D2 vb n1 DG
R1 n1 0 10k
M1 vdd vdd vo 0 NMOST W=100u L=100u
M2 vo n1 0 0 NMOSB W=100u L=100u
.model DG D
.model NMOST NMOS (LEVEL=1 KP=25u VTO=1 LAMBDA=0 PHI=0 GAMMA=0)
.model NMOSB NMOS (LEVEL=1 KP=200u VTO=0.3 LAMBDA=0 PHI=0 GAMMA=0)"""
OR_AND = "VCC vcc 0 5\nV2 a 0 0\nV3 b 0 0\nV4 c 0 0\nD1 n a D\nD2 n b D\nR1 vcc n 10k\nD3 n y D\nD4 c y D\nR2 y 0 100k\n.model D D"
CMOS = "\n.model MN NMOS(KP=100u VTO=1)\n.model MP PMOS(KP=100u VTO=-1)"
NOR = "VDD vdd 0 5\nVA a 0 0\nVB b 0 0\nM1 m a vdd vdd MP\nM2 y b m vdd MP\nM3 y a 0 0 MN\nM4 y b 0 0 MN" + CMOS


def run(text, **asked):
    r = S.simulate(text, "gate", [], asked)
    assert not r.error, r.error
    return r


def bits(r):
    return "".join(row[-1] for row in r.data["rows"])


def test_the_official_exam():
    r = run(UMA_16)
    assert "NOR" in r.data["verdict"] and bits(r) == "1000"
    volts = [float(row[2].split()[0].replace(",", ".")) for row in r.data["rows"]]
    assert volts == pytest.approx([4, 0.23, 0.23, 0.23], abs=0.005)      # la tabla impresa: 4 V y 0,23 V, con dos cifras


@pytest.mark.parametrize("text, name, table", [(X.example("and")[0], "AND", "0001"), (X.example("rtl")[0], "NOT", "10"), (X.example("nand")[0], "NAND", "1110"), (NOR, "NOR", "1000")])
def test_known_gates(text, name, table):
    r = run(text)
    assert name in r.data["verdict"] and bits(r) == table and r.used["out"] == "y" and r.checked


def test_a_function_without_a_name_gets_its_expression():
    r = run(OR_AND)
    assert r.data["formula"] == "y = c + a·b" and "nombre" in r.data["verdict"] and bits(r) == "01010111"
    assert "la mitad" in r.notes[0]                                      # salen tres tensiones: se dice cómo se ha leído
    assert not any("la mitad" in n for n in run(OR_AND, limit="2").notes)
    assert bits(run(OR_AND, limit="4")) == "01010101"                    # 3,9 V ya no llega


def test_diodes_alone_with_no_supply():
    r = run("VA a 0 5\nVB b 0 0\nD1 a y D\nD2 b y D\nR1 y 0 10k\n.model D D")
    assert "OR" in r.data["verdict"] and bits(r) == "0111" and r.data["heads"][:2] == ["a", "b"]


def test_the_source_can_be_upside_down_and_the_inputs_chosen():
    text = X.example("nand")[0]
    assert bits(run(text.replace("VA a 0 5", "VA 0 a -5"))) == "1110"
    r = run(text, inputs="b")                                            # la otra se queda como está: a 5 V
    assert r.data["heads"][0] == "b" and "NOT" in r.data["verdict"]
    assert "inversor" not in run(text, out="m").data["verdict"].lower()


@pytest.mark.parametrize("asked, said", [({"inputs": "zz"}, "zz"), ({"low": "5", "high": "1"}, "menor"), ({"high": "x"}, "número"), ({"beta": "0"}, "β")])
def test_what_is_wrong_is_said(asked, said):
    assert said in S.simulate(X.example("rtl")[0], "gate", [], asked).error


def test_it_is_offered_where_it_makes_sense():
    offered = {k: "gate" in [i for i, _t in S.kinds(X.example(k)[0])] for k in X.TITLES}
    assert {k for k, on in offered.items() if on} == {"and", "rtl", "nand"}
    assert S.simulate(X.example("divisor")[0], "gate", [], {}).error
    assert "gate" not in [k for k, _t in S.kinds("esto no es un circuito")]


def test_the_class_model_and_the_real_one_agree():
    """El mismo circuito con las ecuaciones exponenciales, combinación a combinación: la misma lectura."""
    for key in ("and", "rtl"):
        text, said = X.example(key)[0], run(X.example(key)[0])
        ins = [x for x in G.rig(text).sources if x.ref in said.used["inputs"].split(", ")]
        for row in said.data["rows"]:
            now = text
            for x, bit in zip(ins, row):
                now = now.replace(f"{x.ref} {x.nodes[0]} 0 {x.tail}", f"{x.ref} {x.nodes[0]} 0 {5 * int(bit)}")
            v = float(S.simulate(now, "op", [], {}).data["nodes"]["y"])
            assert (v > 2.5) == (row[-1] == "1"), (key, row, v)
