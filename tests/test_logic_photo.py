# SPDX-License-Identifier: MIT
"""Lógica digital desde una foto: lo que queda tras corregirlo y a dónde va. Lo escrito se comprueba evaluando con Python."""

from __future__ import annotations

from itertools import product

import pytest

from academic_core.application import logic_photo as P
from academic_core.application import logic_table as T
from academic_core.application.digital_design import DigitalDesign
from academic_core.application.logic_drawing import from_text
from academic_core.application.logic_waves import capture
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import texto as FT
from academic_core.errors import ValidationError

GATES = "G1 = NAND(A, B)\nG2 = XOR(B, C)\nG3 = OR(C, G1)\nY = G3\nZ = G2"
TABLE = (("A", "B", "F", "G"), ("1", "1", "1", "0"), ("0", "0", "0", "1"), ("0", "1", "X", "1"), ("1", "0", "1", "0"))
MAP = (("AB C", "00", "01", "11", "10"), ("0", "0", "1", "1", "0"), ("1", "0", "0", "X", "1"))
FSM = "tipo: moore\nentradas: X\nsalidas: Z\ninicial: S0\nS0 | S0 S1 | 0\nS1 | S0 S2 | 0\nS2 | S0 S2 | 1"


def _outputs(m, word) -> list[str]:
    return [step.salida for step in F.simular(m, word)[0]]


def _run(d: DigitalDesign, **v) -> dict:
    return d.evaluar(v)


def test_a_circuit_from_its_list():
    m = P.understand("esquema", GATES)
    assert m.outs == (("Y", "C + (AB)'"), ("Z", "B ⊕ C")) and m.heads == ("A", "B", "C", "Y", "Z")
    design = m.draw()
    for (a, b, c), row in zip(product((0, 1), repeat=3), m.rows, strict=True):
        want = [int(not (a and b) or c), b ^ c]
        assert [int(x) for x in row] == [a, b, c, *want]
        got = _run(design, A=a, B=b, C=c)
        assert [got["Y"], got["Z"]] == want
    table = T.read(m.table)
    assert dict(table.outs) == {"Y": "11111101", "Z": "01100110"}


def test_names_that_do_not_fit_in_a_formula():
    m = P.understand("esquema", "G1 = AND(in1, in2)\nY = G1")
    assert m.outs == (("Y", "AB"),) and m.heads == ("in1", "in2", "Y") and [r[-1] for r in m.rows] == ["0", "0", "0", "1"]


def test_a_circuit_with_memory_gives_its_equations_and_not_a_function():
    m = P.understand("esquema", "Q = DFF(D, CLK)\nY = Q")
    assert m.states == "Y⁺ = D (↑ A)" and dict(m.facts)["En las fórmulas"] == "A es CLK" and not m.outs and not m.table and not m.sides and m.draw().elements


@pytest.mark.parametrize(("text", "name", "want"), [("F = AB + C'", "F", lambda a, b, c: a & b | 1 - c), ("G = (A+B)C", "G", lambda a, b, c: (a | b) & c), ("A ⊕ B ⊕ C", "F", lambda a, b, c: a ^ b ^ c)])
def test_an_expression(text, name, want):
    m = P.understand("expresion", text)
    assert m.outs[0][0] == name
    assert [int(r[-1]) for r in m.rows] == [want(*v) for v in product((0, 1), repeat=3)]
    d = m.draw()
    assert all(_run(d, A=a, B=b, C=c)[name] == want(a, b, c) for a, b, c in product((0, 1), repeat=3))
    assert dict(T.read(m.table).outs)[name] == "".join(str(want(*v)) for v in product((0, 1), repeat=3))


def test_a_table_and_a_map():
    m = P.understand("tabla", "", TABLE)
    assert m.table == "F(A,B) = Σm(2,3) + d(1)\nG(A,B) = Σm(0,1)" and [n for n, _t in m.outs] == ["F", "G"]
    assert dict(T.read(m.table).outs) == {"F": "0X11", "G": "1100"}
    d = m.draw()
    assert [(r["F"], r["G"]) for r in (_run(d, A=a, B=b) for a, b in ((0, 0), (1, 0), (1, 1)))] == [(0, 1), (1, 0), (1, 0)]
    m = P.understand("karnaugh", "", MAP)
    values = T.read(m.table).outs[0][1]
    for a, b, c in product((0, 1), repeat=3):               # leído del mapa con el dedo
        assert values[4 * a + 2 * b + c] == MAP[1 + c][1 + ["00", "01", "11", "10"].index(f"{a}{b}")]


def test_a_timing_diagram_becomes_a_capture():
    m = P.understand("cronograma", "CLK,D\n0,0\n1,0\n0,1\n1,1")
    found = capture(m.waves)
    assert list(found.tracks) == ["CLK", "D"] and float(found.end) == 40
    assert [found.tracks["CLK"].at(t) for t in (5, 15, 25, 35)] == ["0", "1", "0", "1"] and [found.tracks["D"].at(t) for t in (5, 15, 25, 35)] == ["0", "0", "1", "1"]


def test_a_state_diagram_becomes_a_circuit():
    m = P.understand("diagrama_estados", FSM)
    assert dict(m.facts) == {"Tipo": "Moore", "Estados": "3", "Biestables D": "2"} and "D1 = " in m.states
    from academic_core.application.digital_seq import fsm_de_esquema
    built = fsm_de_esquema(m.draw())
    asked = FT.desde_texto(FSM)
    for word in product("01", repeat=6):                    # el circuito, contra el diagrama seguido con el dedo
        s, want = "S0", []
        for x in word:
            want.append({"S0": "0", "S1": "0", "S2": "1"}[s])
            s = {"S0": ("S0", "S1"), "S1": ("S0", "S2"), "S2": ("S0", "S2")}[s][int(x)]
        assert _outputs(built, word) == _outputs(asked, word) == want
    twice = FSM.replace("S2 | S0 S2 | 1", "S2 | S0 S3 | 1\nS3 | S0 S2 | 1")
    assert dict(P.understand("diagrama_estados", twice).facts)["Estados"] == "4; bastan 3"


def test_the_letter_o_in_a_state_is_a_zero():
    assert P._digits("inicial: SO\nSO | SO Sl | 0\nSl | SO Sl | 1") == "inicial: S0\nS0 | S0 S1 | 0\nS1 | S0 S1 | 1"
    for kept in ("SO | SO S0 | 0\nS0 | S0 SO | 1", "ON | ON OFF | 0\nOFF | ON OFF | 1"):
        assert P._digits(kept) == kept


def test_against_the_statement():
    m = P.understand("esquema", GATES)
    assert P.compare(m, "Y", "(A·B)' + C") == (True, "Es la misma función que la del enunciado.")
    good, said = P.compare(m, "Z", "B + C")
    assert not good and "B = 1" in said and "C = 1" in said
    t = P.understand("tabla", "", TABLE)
    assert P.compare(t, "F", "A")[0] and P.compare(t, "F", "A + B")[0] and not P.compare(t, "F", "B")[0]        # la fila 01 da igual
    for bad in ("", "A·("):
        with pytest.raises(ValidationError):
            P.compare(m, "Y", bad)


@pytest.mark.parametrize(("kind", "text", "grid"), [("esquema", "", ()), ("esquema", "G1 = NAND(A, B", ()), ("esquema", "Y = G7", ()), ("expresion", "", ()), ("expresion", "F = A + ¥", ()), ("expresion", "F = A + B = A·B", ()),
                                                    ("tabla", "", ()), ("tabla", "", (("A", "F"), ("7", "1"))), ("karnaugh", "", (("", ""), ("", ""))), ("cronograma", "", ()), ("cronograma", "A,B\n0", ()), ("diagrama_estados", "", ()), ("diagrama_estados", "S0 | S1", ())])
def test_what_is_not_understood_is_said(kind, text, grid):
    try:
        P.understand(kind, text, grid)
    except ValidationError as exc:
        said = P.failure(exc)
        assert said[0].isupper() and said[-1] in ".»!?" and "_" not in said.split(":")[0]
    else:
        assert kind == "esquema" and text == "Y = G7"       # G7 se toma por una entrada: queda a la vista en «Entradas»


def test_an_image_of_this_program_comes_back_exact():
    from academic_core.application.digital_marca_imagen import incrustar_svg

    d = from_text("F = A·B + C'")
    svg = incrustar_svg('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>', d).encode()
    r = P.look(b"", svg, "tabla")
    assert r.design.to_json() == d.to_json() and r.kind == "esquema"
    m = P.understand(r.kind, "", (), r.design)
    assert m.draw() is r.design and dict(T.read(m.table).outs)["F"] == "10101011"
