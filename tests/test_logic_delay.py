# SPDX-License-Identifier: MIT
"""Cuánto tarda el circuito dibujado (UI-11, DG-5): caminos por salida, el camino falso y el contraste con el simulador de eventos."""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.application import logic_delay as L
from academic_core.application.digital_design import DigitalDesign
from academic_core.application.logic_drawing import from_text
from academic_core.domain.digital.digital2.motor import Estimulo
from academic_core.domain.digital.digital2.pasos import historia
from academic_core.domain.digital.digital2.puente import desde_plano
from academic_core.errors import ValidationError

FALSE_PATH = "N1 = A·B\nN2 = N1+C\nN3 = N2·D\nM = S·N3 + S'·A\nN4 = M·B\nN5 = N4+C\nY = S'·N5 + S·A"


def _mit(kind: str) -> DigitalDesign:
    """MIT 6.004, tutorial 4: los circuitos de los problemas 1 y 6, como se dibujan en el enunciado."""
    d = DigitalDesign()
    if kind == "p1":
        a, b = d.add_input(), d.add_input()
        inv, n1, an, n2, o, nd = (d.add_gate(t) for t in ("NOT", "NOR", "AND", "NOR", "OR", "NAND"))
        wires = ((b, inv, 0), (a, n1, 0), (inv, n1, 1), (a, an, 0), (b, an, 1), (n1, n2, 0), (an, n2, 1), (a, o, 0), (b, o, 1), (n2, nd, 0), (o, nd, 1), (nd, d.add_output(), 0))
    else:
        a1, b1, a2, b2 = (d.add_input() for _ in range(4))
        g1, g2, g3, g4, g5 = (d.add_gate("AND") for _ in range(5))
        x1, x2 = d.add_gate("XOR"), d.add_gate("XOR")
        p1, p2, p4, p8 = (d.add_output() for _ in range(4))
        wires = ((a1, g1, 0), (b1, g1, 1), (a2, g2, 0), (b1, g2, 1), (a1, g3, 0), (b2, g3, 1), (a2, g4, 0), (b2, g4, 1), (g2, x1, 0), (g3, x1, 1), (g2, g5, 0), (g3, g5, 1), (g4, x2, 0), (g5, x2, 1), (x1, p2, 0), (x2, p4, 0), (g1, p1, 0), (g5, p8, 0))
    for w in wires:
        d.connect(*w)
    return d


# Las respuestas oficiales están en el catálogo de ``test_dl0_validacion_oficial_mit6004`` (T04-P1C y T04-P6B), con su fuente.
@pytest.mark.parametrize("kind, most, least, official", [
    ("p1", {"NOT": "15", "NAND": "30", "AND": "50", "NOR": "30", "OR": "50"}, {"NOT": "3", "NAND": "5", "AND": "12", "NOR": "5", "OR": "12"}, (110, 15)),
    ("p6", {"AND": "2", "XOR": "3"}, {"AND": "1", "XOR": "2"}, (7, 1))])
def test_mit_6004_tutorial_4(kind, most, least, official):
    r = L.study(_mit(kind), most, least)
    assert (max(o.slow for o in r.outs), min(o.fast for o in r.outs)) == official


def _simulated(d: DigitalDesign, times: dict[str, str], a: str, b: str) -> dict[str, F]:
    """Lo mismo, con el motor de eventos de ``digital2`` en modelo de transporte."""
    els, wires = d.datos_planos()
    ins = sorted(k for k, e in els.items() if e["type"] == "INPUT")
    c, alias = desde_plano(els, wires, {k: times.get(e["type"], "1") for k, e in els.items() if e["type"] in L.NAMES}, modelo="transporte")
    for k, x, y in zip(ins, a, b, strict=True):
        c.redes[k] = x
        for name in [s for s, e in c.estimulos.items() if e.red == k]:
            c.estimulos.pop(name)
        c.estimulos[f"s_{k}"] = Estimulo(f"s_{k}", k, ((Decimal(0), x), *(((Decimal(1000), y),) if x != y else ())))
    last: dict[str, Decimal] = {}
    for p in historia(c, hasta="2000").pasos:
        if p.t >= 1000 and p.antes != p.despues:
            last[p.red] = p.t - 1000
    return {o: F(last.get(net, Decimal(0))) for o, net in alias.items()}


@pytest.mark.parametrize("text", ["S = A⊕B⊕C\nT = A·B + C·(A⊕B)", "Y = A·S + B·S'", FALSE_PATH, "Y = ((A·B)' + C)'⊕A"])
def test_against_the_event_simulator(text):
    d = from_text(text)
    times = {"AND": "2", "OR": "3", "XOR": "5", "NOT": "1", "NAND": "2", "NOR": "3"}
    r = L.study(d, times, {})
    n = len(r.inputs)
    top = dict.fromkeys((o.name for o in r.outs), F(0))
    pairs = [(a, b) for a in range(1 << n) for b in range(1 << n) if a != b]
    if n > 3:
        pairs = random.Random(1).sample(pairs, 120) + [tuple(int(x, 2) for x in r.outs[0].change)]
    for a, b in pairs:
        for o, t in _simulated(d, times, f"{a:0{n}b}", f"{b:0{n}b}").items():
            top[o] = max(top[o], t)
    assert top == {o.name: o.real for o in r.outs}
    assert all(o.real <= o.slow for o in r.outs)


def test_a_path_never_used():
    r = L.study(from_text(FALSE_PATH), {}, {}).outs[0]
    assert (r.slow, r.real) == (9, 7) and len(r.change[0]) == 5


def test_each_output_and_what_it_says():
    r = L.study(from_text("S = A⊕B\nC = A·B·D"), {"XOR": "3,5"}, {"XOR": "1", "AND": "0,5"})
    assert [(o.name, o.slow, o.fast) for o in r.outs] == [("S", F(7, 2), 1), ("C", 1, F(1, 2))] and r.steps[1] == "3,5 = 3,5 ns"
    big = L.study(from_text("Y = A⊕B⊕C⊕D⊕E⊕F⊕G⊕H⊕I"), {}, {})
    assert big.outs[0].real is None and big.outs[0].slow >= 1       # demasiadas: no se dice que sí


def test_what_is_refused():
    d = from_text("Y = A·B + C")
    for most, least in (({"AND": "x"}, {}), ({"AND": "-1"}, {}), ({}, {"AND": "1"}), ({"AND": "1", "OR": "1"}, {"AND": "2", "OR": "1"}), ({"AND": "nan"}, {})):
        with pytest.raises(ValidationError):
            L.study(d, most, least)
    with pytest.raises(ValidationError):
        L.study(DigitalDesign(), {}, {})
