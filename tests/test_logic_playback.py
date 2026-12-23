# SPDX-License-Identifier: MIT
"""Las ondas sobre el logigrama (UI-11): contra el cronograma con retardos, que se calcula por otro lado."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.application import logic_drawing as D
from academic_core.application import logic_playback as L
from academic_core.application import logic_waves as W
from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_galeria import ejemplo
from academic_core.errors import ValidationError

TIMES = {k: v[1] for k, v in W.TIMES.items()}


@pytest.mark.parametrize("name, text, given", W.EXAMPLES, ids=[e[0] for e in W.EXAMPLES])
def test_against_the_waves(name, text, given):
    """Al final de cada tramo, con tramos mucho más largos que los retardos, vale lo mismo."""
    net = W.read(text)
    bits = W.usual(net, 16, given)
    found = W.simulate(text, bits, TIMES | {"step": "100"})
    p = L.drawn(D.from_text(text), bits)
    assert len(p.steps) == 16 and p.when[0] == "Tramo 1"
    for label, eid, _kind in p.rows:
        assert p.line(eid) == "".join(found.tracks[label].before(Decimal(100) * (k + 1)) for k in range(16)), label


def test_each_step_is_the_live_circuit():
    """Lo mismo que daría tocar las entradas una a una."""
    design = D.from_text("Q0 = T(1, CLK)\nQ1 = T(Q0, CLK)\nZ = Q0·Q1")
    p = L.drawn(design, {"CLK": "0101010101"})
    for k in range(10):
        assert p.values[k] == design.evaluar_secuencial(p.steps[:k + 1])
    assert [p.line(e) for n, e, _k in p.rows if n == "Z"] == ["0000011000"]


def test_buses():
    """Una entrada de varios bits se escribe bit a bit y se da como un número."""
    design = next(d for e in ("sumador4", "mux4", "alu") if (d := _try(e)) is not None)
    _text, names = D.written(design)
    inputs = [names[k] for k, e in design.datos_planos()[0].items() if e["type"] == "INPUT"]
    assert L.drawn(design, {x: "01" for x in inputs}).steps[1] == {k: (1 << e.get("width", 1)) - 1 for k, e in design.elements.items() if e["type"] == "INPUT"}


def _try(eid):
    try:
        return ejemplo(eid)
    except Exception:  # noqa: BLE001 - ese ejemplo no está
        d = DigitalDesign("bus")
        d.add("INPUT", 0, 0, eid="A", width=4)
        d.add("OUTPUT", 20, 0, eid="S", width=4)
        d.add("INPUT", 0, 10, eid="E")
        d.add("OUTPUT", 20, 10, eid="F")
        d.add("NOT", 10, 10, eid="n1")
        d.connect("A", "S", 0)
        d.connect("E", "n1", 0)
        d.connect("n1", "F", 0)
        return d


CSV = "t_ns,A,B,Y,ruido\n0,0,0,0,1\n10,1,0,0,1\n12,1,0,1,0\n20,1,1,1,0\n22,1,1,0,1\n30,0,1,0,1\n32,0,1,1,1\n40,0,1,1,1\n"


def test_a_capture():
    p = L.captured(D.from_text("Y = A ⊕ B"), W.capture(CSV, "ns"))
    assert p.when == ("0 ns", "10 ns", "20 ns", "30 ns") and [s for s in p.steps] == [{"A": 0, "B": 0}, {"A": 1, "B": 0}, {"A": 1, "B": 1}, {"A": 0, "B": 1}]
    assert p.measured == {"Y": "0101"} and p.wrong("Y") == [] and p.left == ("ruido",)
    assert L.captured(D.from_text("Y = A + B"), W.capture(CSV, "ns")).wrong("Y") == [2]


def test_its_own_file_comes_back():
    """El cronograma guardado como CSV y comparado con su circuito da lo mismo; con otro circuito, no."""
    for name, text, given in W.EXAMPLES:
        found = W.simulate(text, W.usual(W.read(text), 16, given), TIMES | {"step": "100"})
        p = L.captured(D.from_text(text), W.capture(W.as_csv(found), "ns"))
        assert p.measured and all(p.wrong(n) == [] for n in p.measured), name
    text = "Q = D(D, CLK)"
    found = W.simulate(text, W.usual(W.read(text), 16, {"D": "0011110000110011"}), TIMES | {"step": "100"})
    assert L.captured(D.from_text("Q = T(D, CLK)"), W.capture(W.as_csv(found), "ns")).wrong("Q")


def test_data_that_moves_with_the_clock():
    """El motor no sabe qué guarda el biestable: esos pasos no se dan por buenos."""
    text = "Q = D(D, ↓CLK)"
    found = W.simulate("Q = D(D, CLK)", {"CLK": "01" * 8, "D": "0011110000110011"}, TIMES)
    p = L.captured(D.from_text(text), W.capture(W.as_csv(found), "ns"))
    assert p.line("Q") == "00XX11XX00XXXXXX" and p.unsure("Q") == [k for k, v in enumerate(p.line("Q")) if v == "X"]


def test_wrong():
    xor = D.from_text("Y = A ⊕ B")
    for call, says in ((lambda: L.drawn(xor, {"A": "01"}), "no son las del dibujo"), (lambda: L.drawn(xor, {"A": "01", "B": "0"}), "tramos"), (lambda: L.drawn(xor, {"A": "0X", "B": "01"}), "tramos"),
                       (lambda: L.captured(D.from_text("Y = A ⊕ C"), W.capture(CSV, "ns")), "le falta C"),
                       (lambda: L.captured(xor, W.capture("t_ns,A,B\n" + "".join(f"{k},{k % 2},0\n" for k in range(400)), "ns")), "caben 256")):
        with pytest.raises(ValidationError, match=says):
            call()


def test_same_circuit():
    d = D.from_text("Y = A·B + C'")
    assert L.same_circuit(d, "Y = A·B + C'") and L.same_circuit(d, "Y=A*B+C'") and not L.same_circuit(d, "Y = A·B + C") and not L.same_circuit(d, "Y = (")
