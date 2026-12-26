# SPDX-License-Identifier: MIT
"""UI-12: el modelo del esquema, el dibujo automático y los trazos, sin interfaz."""

from __future__ import annotations

import pytest

from academic_core.application import circuit_examples as X
from academic_core.application.circuit_autolayout import draw
from academic_core.application.circuit_scene import scene, svg, value_text
from academic_core.application.circuit_sketch import Line, Part, Sketch, read, same_wiring, switched
from academic_core.application.circuit_values import fields, new_tail

HARD = {
    "dos etapas": "VCC vcc 0 12\nVin in 0 AC 1\nC1 in b1 10u\nR1 vcc b1 100k\nR2 b1 0 20k\nR3 vcc c1 4.7k\nR4 e1 0 1k\nQ1 c1 b1 e1 QN\n"
                  "C2 c1 b2 10u\nR5 vcc b2 47k\nR6 b2 0 10k\nQ2 vcc b2 out QN\nR7 out 0 1k\n.model QN NPN(Bf=100)",
    "par diferencial": "VCC vcc 0 10\nVEE vee 0 -10\nV1 a 0 AC 1\nR1 vcc c1 5k\nR2 vcc c2 5k\nQ1 c1 a e QN\nQ2 c2 0 e QN\nR3 e vee 10k\n.model QN NPN(Bf=100)",
    "inversor CMOS": "VDD vdd 0 5\nV1 in 0 2.5\nM1 out in vdd vdd MP\nM2 out in 0 0 MN\n.model MP PMOS(Kp=1m Vto=-1)\n.model MN NMOS(Kp=1m Vto=1)",
    "Sallen-Key": "V1 in 0 AC 1\nR1 in a 10k\nR2 a p 10k\nC1 a out 10n\nC2 p 0 10n\nO1 p out out",
    "controlada e interruptor": "V1 a 0 5\nR1 a b 1k\nS1 b 0 abierto cerrado\nG1 0 c a b 2m\nR2 c 0 1k",
    "subcircuito": "V1 a 0 5\nX1 a b 0 CELDA\nR1 b 0 1k\n.subckt CELDA x y z\nR1 x y 1k\nR2 y z 1k\n.ends",
    "anillo": "R1 a b 1\nR2 b c 1\nR3 c d 1\nR4 d a 1\nR5 a c 1\nR6 b d 1\nV1 a 0 1\nR7 d 0 1",
}


@pytest.mark.parametrize("text", [X.example(k)[0] for k in X.TITLES] + list(HARD.values()), ids=[*X.TITLES, *HARD])
def test_the_automatic_drawing_has_the_same_connections(text):
    lines, extra, problems = read(text)
    assert not problems
    sketch = draw(lines, extra)
    assert same_wiring(sketch.lines(), lines)
    again = read(sketch.text())
    assert same_wiring(again[0], lines) and sorted(again[1]) == sorted(extra)
    assert scene(sketch)["items"] and "<svg" in svg(scene(sketch), dict.fromkeys(
        ("ink", "secondary", "accent", "accent_soft", "card", "info_bg", "info_ink", "border_control", "success_bg", "success_ink"), "#000"))


@pytest.mark.parametrize("key", X.TITLES)
def test_typical_circuits_are_drawn_as_their_netlist(key):
    text, sketch, asks = X.example(key)
    assert same_wiring(sketch.lines(), read(text)[0]) and not sketch.warnings() and asks
    assert Sketch.from_dict(sketch.to_dict()) == sketch


def test_drawing_by_hand_gives_the_netlist():
    s = Sketch()
    assert s.add("V", (0, 0), (0, 6)) == "V1" and s.add("R", (0, 0), (8, 0)) == "R1" and s.add("C", (8, 0), (8, 6)) == "C1"
    assert s.add("R", (0, 0), (1, 0)) == ""                      # demasiado corta
    assert "falta la masa" in " ".join(s.warnings())
    s.wire((0, 6), (8, 6))
    s.grounds.append((4, 6))                                     # en mitad del cable
    s.label("Vout", (8, 0))
    lines = {x.ref: x for x in s.lines()}
    assert lines["C1"].nodes == ["Vout", "0"] and lines["V1"].nodes[1] == "0" and not s.warnings()
    assert s.add("Q", (20, 0)) == "Q1" and ".model QN NPN(Bf=100)" in s.extra
    assert any("Q1: pin" in w for w in s.warnings())


def test_moving_and_turning_keep_the_connections():
    text, s, _asks = X.example("puente")
    before = read(text)[0]
    s.move("R3", 0, -3)
    assert same_wiring(s.lines(), before) and s.part("R3").pins["1"] == (12, 0)
    s.flip("V1")
    assert s.part("V1").pins["1"] == (3, 10) and s.lines()[0].nodes == ["0", "a"]
    new = s.duplicate("R4")
    assert new == "R5" and s.part("R5").tail == "3k"
    s.remove("R5")
    s.rename("R4", "Rcarga")
    assert s.part("Rcarga") is not None
    for bad in ("C9", "R1", "R 2"):
        with pytest.raises(ValueError):
            s.rename("Rcarga", bad)


def test_erasing_and_hitting():
    _text, s, _asks = X.example("divisor")
    assert s.hit_part((8, 3)).ref == "R1" and s.hit_net((3.2, 3.1)) == "a" and s.hit_net((8, 10.2)) == "0" and s.hit_net((30, 30)) == ""
    assert s.erase((6, 10)) and not s.wires and s.erase((8, 3)) and s.part("R1") is None and not s.erase((30, 30))


def test_unreadable_lines_are_told():
    problems = read("R1 a\nZ1 a b 3\nR2 a b 1\nR2 a b 1")[2]
    assert len(problems) == 3 and "faltan nodos" in problems[0] and "no sé qué es" in problems[1] and "dos veces" in problems[2]
    for bad in ({"parts": [{"ref": "R1", "kind": "R", "pins": {"1": [0, 0]}}]}, {"grounds": [[float("nan"), 0]]}):
        with pytest.raises(ValueError):
            Sketch.from_dict(bad)


def test_switches_give_the_circuit_before_and_after():
    lines, extra, _ = read("V1 a 0 5\nS1 a b abierto cerrado\nS2 b 0 cerrado\nR1 b 0 1k")
    after, before, names = switched(lines, extra)
    assert "VS1 a b 0" in after and "VS1" not in before and "VS2 b 0 0" in before and names == {"VS1": "S1", "VS2": "S2"}
    assert switched(read("R1 a 0 1")[0], [])[1] is None
    with pytest.raises(ValueError, match="S1"):
        switched([Line("S1", "S", ["a", "0"], "quizá")], [])


def test_values_as_written_in_a_schematic():
    def value(kind: str, tail: str) -> str:
        return value_text(Part(kind + "1", kind, {}, tail))
    assert value("R", "4k7") == "4,7 kΩ" and value("C", "100n IC=2") == "100 nF · IC=2" and value("V", "DC 5 AC 1 90") == "5 V · AC 1 V ∠90°"
    assert value("G", "a b 2m") == "2 mS·V(a,b)" and value("S", "abierto cerrado") == "abierto → cerrado" and value("R", "{Rx}") == "{Rx}"


def test_fields_write_the_tail_back():
    v = Part("V1", "V", {}, "5 AC 1")
    assert [f["value"] for f in fields(v, Sketch())] == ["5", "1", ""]
    assert new_tail(v, "ac", "") == "5" and new_tail(v, "phase", "90") == "5 AC 1 90" and new_tail(v, "dc", "") == "AC 1"
    assert new_tail(Part("V1", "V", {}, "5"), "dc", "") == "0"
    c = Part("C1", "C", {}, "1u IC=2")
    assert new_tail(c, "value", "2 u") == "2u IC=2" and new_tail(c, "ic", "") == "1u"
    assert new_tail(Part("G1", "G", {}, ""), "2", "2m") == "0 0 2m" and new_tail(Part("S1", "S", {}, "abierto"), "1", "cerrado") == "abierto cerrado"
    with pytest.raises(ValueError):
        new_tail(c, "value", "")
