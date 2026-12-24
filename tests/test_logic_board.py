# SPDX-License-Identifier: MIT
"""El circuito en la placa DE2 (UI-11): pines del manual, reparto, choques, luces, cifras y el fichero para Quartus."""

from __future__ import annotations

import re

import pytest

from academic_core.application import logic_board as L
from academic_core.application.digital_design import DigitalDesign
from academic_core.application.logic_drawing import from_text
from academic_core.domain.digital import placa_de2 as DE2
from academic_core.errors import ValidationError


def test_the_pins_of_the_manual():
    """DE2 User Manual, tablas 4.1 a 4.4: 105 pines y dos relojes, sin repetir; y los que ya estaban, iguales."""
    pins = DE2.PINES_DE2_BASE
    assert len(pins) == 107 == len(set(pins.values()))
    assert {g: sum(k.startswith(g + "[") for k in pins) for g in L.SIZES} == L.SIZES
    for k, v in {"SW[0]": "N25", "SW[3]": "AE14", "SW[17]": "V2", "KEY[3]": "W26", "LEDR[0]": "AE23", "LEDR[17]": "AD12", "LEDG[8]": "Y12", "HEX0[0]": "AF10", "HEX7[6]": "N9", "CLOCK_50": "N2"}.items():
        assert pins[k] == f"PIN_{v}"


def test_what_is_written():
    assert L.pins_of("SW3") == ("SW[3]",) == L.pins_of(" sw[3] ")
    assert L.pins_of("SW7-4") == ("SW[7]", "SW[6]", "SW[5]", "SW[4]") == L.pins_of("SW[7..4]") == L.pins_of("SW7..SW4")
    assert L.pins_of("SW0-2, KEY1") == ("SW[0]", "SW[1]", "SW[2]", "KEY[1]")
    assert L.pins_of("HEX2")[0] == "HEX2[6]" and L.pins_of("HEX2[0]") == ("HEX2[0]",) and L.pins_of("CLOCK_50") == ("CLOCK_50",)
    for bad in ("SW", "SW18", "HEX8", "HEX0[7]", "KEY4", "LED3", "", "SW1-", "CLOCK_25"):
        with pytest.raises(ValidationError):
            L.pins_of(bad)


def test_a_first_share():
    clocked = L.ports(from_text("Q0 = T(1, CLK)\nQ1 = T(Q0, CLK)\nQ2 = T(Q0·Q1, CLK)"))
    assert {p.name for p in clocked if p.clock} == {"CLK"}
    assert L.suggest(clocked) == {"CLK": "KEY0", "Q0": "LEDR0", "Q1": "LEDR1", "Q2": "LEDR2"}
    gates = L.ports(from_text("S = A⊕B\nC = A·B"))
    assert L.suggest(gates) == {"A": "SW1", "B": "SW0", "S": "LEDR1", "C": "LEDR0"}
    for all_ in (clocked, gates, L.ports(L.seven())):
        assert not L.plug(all_, L.suggest(all_)).wrong
    many = tuple(L.Port(f"X{k}", 1, False) for k in range(20))
    x = L.plug(many, L.suggest(many))
    assert len(x.pins) == 18 and set(x.wrong.values()) == {"Sin sitio."}    # más de las que caben: se dice


def test_clashes():
    ps = (L.Port("A", 1, False), L.Port("B", 2, False), L.Port("Y", 1, True))
    good = {"A": "SW0", "B": "SW2-1", "Y": "LEDG0"}
    assert L.plug(ps, good).pins == {"SW[0]": ("A", 0), "SW[2]": ("B", 1), "SW[1]": ("B", 0), "LEDG[0]": ("Y", 0)}
    for name, text, says in (("B", "SW1", "2 bits"), ("B", "SW1-0", "ocupado por A"), ("B", "SW1, SW1", "ocupado"), ("A", "LEDR0", "Una entrada"), ("Y", "SW9", "Una salida"), ("Y", "", "Sin sitio"), ("A", "zz", "no está en la placa")):
        x = L.plug(ps, {**good, name: text})
        assert says in x.wrong[name]
        with pytest.raises(ValidationError):
            L.assignments(x)


def test_the_sixteen_digits():
    """De los interruptores a lo que se lee en la cifra, por el circuito dibujado."""
    d = L.seven()
    x = L.plug(ps := L.ports(d), L.suggest(L.ports(d)))
    for n in range(16):
        out = d.evaluar({"N": n})
        levels = L.lit(x, {"N": n, **{p.name: int(out[p.name]) for p in ps if p.out}})
        assert levels["SW"][:4] == tuple(n >> k & 1 for k in range(4)) and L.digit(levels["HEX0"]) == f"{n:X}"
    assert L.digit((None,) * 7) == L.digit((1,) * 7) == "" and L.digit((0, 1, 1, 1, 1, 1, 1)) == "?"


def test_for_quartus():
    text = L.assignments(L.plug(L.ports(L.seven()), {**L.suggest(L.ports(L.seven())), "N": "SW17-14"}))
    rows = re.findall(r'set_location_assignment (PIN_\w+) -to "(.+)"', text)
    assert dict((b, a) for a, b in rows) == {"N[3]": "PIN_V2", "N[2]": "PIN_V1", "N[1]": "PIN_U4", "N[0]": "PIN_U3", **{s: f"PIN_{p}" for s, p in zip("abcdefg", "AF10 AB12 AC12 AD11 AE11 V14 V13".split(), strict=True)}}
    assert "EP2C35F672C6" in text


def test_half_drawn():
    d = DigitalDesign()
    d.rename(d.add_input(0, 0), "A")
    d.add_gate("AND", 5, 0)
    assert L.ports(d) == (L.Port("A", 1, False),) and L.ports(DigitalDesign()) == ()
