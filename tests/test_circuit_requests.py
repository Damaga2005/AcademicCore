# SPDX-License-Identifier: MIT
"""Lo que se le pide a un circuito: a medias, con otro nombre o imposible. Contesta o dice qué falta, sin jerga."""

from __future__ import annotations

import re

import pytest

from academic_core.application import circuit_desk as desk

RC = "V1 1 0 DC 10 AC 1\nR1 1 2 1k\nC1 2 0 1u"
AMP = ("VCC vcc 0 12\nVS in 0 DC 0 AC 1\nC1 in b 10u\nRB1 vcc b 82k\nRB2 b 0 18k\nRC vcc c 2.2k\nRE e 0 1k\nQ1 c b e NPN1\n"
       ".model NPN1 NPN(BF=150 VAF=100)")
JARGON = re.compile(r"index out|INCONSISTENT|INVALID|SINGULAR|engine=|Jacobian|CI-\d|MNA simbólico|Fraction\(|KeyError|Traceback")


@pytest.mark.parametrize("ask, says", [
    ("V(2", "falta un paréntesis"), ("V()", "por ejemplo, V(2)"), ("V", "por ejemplo, V(2)"), ("P", "P(R1)"), ("H(2)", "entrada y el de salida"),
    ("H(2,2)", "el mismo nodo"), ("thevenin(2)", "los dos terminales"), ("I(R1,C1)", "una pieza"), ("V(9)", "0, 1, 2"), ("Zin(9,0)@1kHz", "0, 1, 2"),
    ("V(2)@-5 Hz", "mayor que cero"), ("V(2)@0Hz", "sin @"), ("superposicion(V(9))", "0, 1, 2"), ("I(R9)", "C1, R1, V1"), ("Av(1,2)", "frecuencia")])
def test_a_request_that_cannot_be_answered_says_what_is_missing(ask, says):
    said = desk.answer(RC, ask)
    assert not said.text and says in said.error, said
    assert not JARGON.search(said.error)


@pytest.mark.parametrize("ask, same", [("Zin(V1)@1kHz", "Zin(1,0)@1kHz"), ("V(gnd)", "V(0)"), ("V(2)@50", "V(2)@50 Hz"), ("V(2)@1k", "V(2)@1kHz"), ("V(1,GND)", "V(1,0)")])
def test_two_ways_of_asking_the_same(ask, same):
    a, b = desk.answer(RC, ask), desk.answer(RC, same)
    assert a.text and not a.error and a.text == b.text


def test_node_names_do_not_mind_capitals_unless_there_are_two():
    text = "V1 A 0 5\nR1 A Out 1k\nR2 Out 0 1k"
    assert desk.answer(text, "V(OUT)").value == desk.answer(text, "V(Out)").value == 2.5
    twins = "V1 a 0 5\nR1 a A 1k\nR2 A 0 1k"
    assert desk.answer(twins, "V(A)").value == 2.5 and desk.answer(twins, "V(a)").value == 5


def test_the_impedance_a_named_source_sees_in_an_amplifier():
    by_name, by_node = desk.answer(AMP, "Zin(VS)@1kHz"), desk.answer(AMP, "Zin(in)@1kHz")
    assert by_name.text and by_name.text == by_node.text


@pytest.mark.parametrize("ask", ["H(b,c)", "EDO(b,c)", "Thevenin(c,0)", "Superposicion(V(c))", "Zin(x)@1kHz"])
def test_what_a_transistor_does_not_allow_is_said_plainly(ask):
    said = desk.answer(AMP, ask)
    assert said.error and not JARGON.search(said.error), said.error


def test_superposition_with_a_capacitor_is_the_steady_state():
    said = desk.answer("V1 1 0 10\nR1 1 2 1k\nR2 2 0 1k\nC1 2 0 1u\nI1 0 2 2m", "superposicion(V(2))")
    assert not said.error and "5 V" in said.text and "1 V" in said.text and said.text.endswith("6 V")


# -- bobinas en continua: son cables ----------------------------------------------------------

def test_two_inductors_in_parallel_share_the_current_the_other_way_round_from_their_l():
    text = "V1 1 0 10\nR1 1 2 1k\nL1 2 0 1m\nL2 2 0 3m"
    assert desk.answer(text, "V(2)").text == "0 V"
    assert desk.answer(text, "I(L1)").value == pytest.approx(7.5e-3)       # 10 mA en proporción 3 a 1
    assert desk.answer(text, "I(L2)").value == pytest.approx(2.5e-3)
    table = {e.ref: float(e.i) for e in desk.study(text).table.elementos}
    assert (table["L1"], table["L2"]) == (pytest.approx(7.5e-3), pytest.approx(2.5e-3))


@pytest.mark.parametrize("starts", [("", "", "", ""), (" IC=1m", "", "", " IC=-2m")])
def test_the_steady_state_of_a_mesh_of_inductors_is_where_its_transient_ends(starts):
    """Dos caminos distintos del motor: el reparto por flujo y el límite de la solución de Laplace."""
    parts = ("L1 2 0 1m", "L2 0 2 3m", "L3 2 3 1m", "L4 3 0 1m")
    text = "V1 1 0 10\nR1 1 2 1k\nR2 3 0 1k\n" + "\n".join(p + s for p, s in zip(parts, starts, strict=True))
    for ref in ("L1", "L2", "L3", "L4"):
        end = desk.answer(text, f"x({ref}, 1)")                             # 1 s: miles de constantes de tiempo
        assert not end.error
        assert float(desk.answer(text, f"I({ref})").value) == pytest.approx(float(end.value), rel=1e-6, abs=1e-12)


def test_an_inductor_across_a_source_has_no_steady_state_and_the_screen_does_not_offer_it():
    text = "V1 1 0 10\nL1 1 2 1m\nL2 2 0 3m\nR1 2 0 1k"
    facts = desk.study(text)
    assert "cortocircuito a V1" in facts.table_error
    assert {g for g, _t, _a in facts.options}.isdisjoint({"Tensiones", "Corrientes", "Potencias", "Equivalentes"})
    assert "cortocircuito a V1" in desk.answer(text, "I(R1)").error
    assert all(desk.answer(text, a).text for _g, _t, a in facts.options if not a.startswith("fc"))


@pytest.mark.parametrize("written, amps", [("1m", 1e-3), ("1mA", 1e-3), ("500u", 5e-4), ("-3m", -3e-3), ("2", 2), ("5e-3", 5e-3)])
def test_an_initial_value_is_a_spice_number(written, amps):
    """«IC=5m» se leía como 5 metros y la bobina arrancaba con 5 A."""
    said = desk.answer(f"I1 0 1 0\nR1 1 0 1k\nL1 1 0 1m IC={written}", "x(L1)")
    assert float(said.curves[0]["y"][0]) == pytest.approx(amps)


def test_an_initial_value_can_be_typed_with_comma_and_spaces():
    from academic_core.application import circuit_sketch, circuit_values
    part = circuit_sketch.Part("C1", "C", {}, "1u")
    assert circuit_values.new_tail(part, "ic", "−2,5 V") == "1u IC=-2.5V"


def test_an_input_that_leads_nowhere_has_infinite_impedance():
    assert "infinita" in desk.answer("V1 1 0 DC 9 AC 1\nR2 2 1 1900\nR3 3 2 200", "Zin(1,0)@1kHz").error


def test_nothing_is_offered_between_a_node_and_itself():
    offered = [a for _g, _t, a in desk.study("V1 1 0 DC 5 AC 1\nC1 1 0 1u\nR1 1 0 1k").options]
    assert not [a for a in offered if "(1,1)" in a]


def test_a_transient_with_diodes_is_written_out():
    said = desk.answer("V1 1 0 5\nR1 1 2 100\nL1 2 3 1m\nC1 3 0 1u\nD1 0 2 DD\n.model DD D(Is=1e-14)", "x(C1)")
    assert not said.error and said.text.startswith("v_C1(t) = 5 V") and said.curves
    assert float(said.curves[0]["y"][0]) == pytest.approx(0, abs=1e-9)
