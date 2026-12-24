# SPDX-License-Identifier: MIT
"""«Transformar» (application): los pasos con los nombres del dibujo y los resultados, contra cuentas hechas aquí."""

import cmath
import math

import pytest

from academic_core.application import circuit_examples as X
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_sketch as K
from academic_core.application import circuit_transform as T
from academic_core.application.circuit_autolayout import draw
from academic_core.application.circuit_desk import answer
from academic_core.application.circuit_scene import scene, svg_sheet
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.circuits.resolutor import _circuito

SWITCH = "V1 a 0 10\nS1 a b abierto cerrado\nR1 b c 1k\nC1 c 0 1u IC=2\nR2 c 0 1k"
COIL = "V1 a 0 12\nR1 a b 4\nL1 b 0 10m\nS1 b c abierto cerrado\nR2 c 0 6"


def text(key):
    return X.example(key)[0]


def kpi(story):
    return {k["name"]: k["value"] for k in story.result.get("kpi", [])}


@pytest.mark.parametrize("key", list(X.TITLES))
def test_every_mode_offered_for_an_example_works_and_can_be_drawn(key):
    source = text(key)
    r = G.rig(source)
    offered = [m["id"] for m in T.modes(r)]
    assert offered and T.first_mode(r) in offered
    for mode in offered:
        s = T.transform(source, mode, {})
        assert not s.error, (mode, s.error)
        assert len(s.steps) > 1 and s.checked or mode == "dos_puertos"
        for step in s.steps:                                 # ni un nombre interno del motor
            assert not __import__("re").search(r"\b[A-Z]\d{4}\b|Decimal|TR-", f"{step.title} {step.why} {step.becomes}")
            if step.ask:
                assert 0 <= step.ask["right"] < len(step.ask["options"]) == len(set(step.ask["options"]))
            assert scene(X.example(key)[1], step.ref, values=step.volts, subs=step.subs)["items"]
        if s.lines:
            assert not K.read(s.text)[2]
            G.rig(s.text)                                    # se puede abrir en Resolver
            draw(s.lines, s.extra)


def test_dc_with_energy():
    s = T.transform(text("rc"), "continua", {})
    assert s.steps[1].title == "C1: abierto" and s.steps[-1].volts == {"in": "10 V", "out": "10 V"}
    assert s.result["tables"][0]["rows"] == [["C1", "10 V", "0 A", "50 µJ"]]           # ½·1 µF·10²


def test_zero_plus_starts_from_the_circuit_before_the_switch():
    s = T.transform(SWITCH, "transitorio", {})
    rows = {r[0]: r[1:] for r in s.result["tables"][0]["rows"]}
    assert rows["C1"] == ["2 V", "6 mA", "5 V", "0 A"]      # (10 − 2)/1k − 2/1k
    assert kpi(s)["dv(C1)/dt en 0⁺"] == "6 kV/s"
    coil = T.transform(COIL, "transitorio", {})
    assert "I_L1 b 0 3" in coil.text                          # 12 V / 4 Ω, la de antes de cerrar


def test_zero_plus_with_a_written_value_and_a_bad_one():
    s = T.transform(text("rc"), "transitorio", {"initial": {"C1": "4"}})
    assert s.steps[-1].volts["out"] == "4 V" and s.asked["initial"] == {"C1": "4"}
    assert "no es un número" in T.transform(text("rc"), "transitorio", {"initial": {"C1": "hola"}}).error


def test_midband_of_the_common_emitter():
    s = T.transform(text("bjt"), "media_banda", {})
    assert [x.ref for x in s.steps if x.ref] == ["VCC", "Q1", "C1", "CE", "RE"]
    gm = next(float(x.tail.split()[2][:-1]) * 1e-3 for x in s.lines if x.kind == "G")
    assert kpi(s)["Ganancia de tensión"].startswith("103,2 ∠ 180°") and gm * 2200 == pytest.approx(103.24, abs=0.01)
    v = solve_fasorial(_circuito(text("bjt"))[0], "100 kHz").tensiones["c"]          # el circuito sin transformar, ya en media banda
    assert abs(cmath.rect(*map(float, v))) == pytest.approx(gm * 2200, rel=1e-3)


def test_midband_options():
    s = T.transform(text("bjt"), "media_banda", {"model": "T", "early": "80", "join": "1", "open": ["CE"]})
    assert "Re_Q1" in s.text and "Ro_Q1" in s.text and "RB1 ∥ RB2" in s.labels.values() and "RE " in s.text
    assert next(x for x in s.steps if x.ref == "CE").becomes == "abierto"
    assert "mayor que cero" in T.transform(text("bjt"), "media_banda", {"early": "-3"}).error


def test_phasors_add_up():
    s = T.transform(text("rc"), "fasores", {"f": "159.155"})
    v = {p["name"]: complex(p["re"], p["im"]) for p in s.result["phasors"]}
    assert v["V(R1)"] + v["V(C1)"] == pytest.approx(v["V1"])
    assert abs(v["V(C1)"]) == pytest.approx(10 / math.sqrt(2), rel=1e-5)
    assert s.steps[-1].volts["out"] == "7,071 V ∠ −45°"


def test_a_current_source_keeps_the_sign_it_was_written_with():
    s = T.transform("I1 0 a AC 2m\nR1 a 0 1k", "fasores", {})
    assert next(x for x in s.steps if x.ref == "I1").becomes == "su fasor, 2 mA ∠ 0°" and s.steps[-1].volts["a"].startswith("2 V ∠ 0")


def test_thevenin_with_a_load():
    s = T.transform(text("divisor"), "thevenin", {"load": "5k"})
    assert (kpi(s)["Vth"], kpi(s)["Rth"], kpi(s)["In (Norton)"], kpi(s)["Potencia máxima"]) == ("4 V", "3,333 kΩ", "1,2 mA", "1,2 mW")
    a, b = s.result["tables"][0]["rows"]
    assert a[1:] == b[1:] and a[1] == "2,4 V"                # 4·5/(5 + 3,333)


def test_thevenin_with_a_capacitor_in_dc_and_at_a_frequency():
    dc = T.transform(text("rc"), "thevenin", {})
    assert (kpi(dc)["Vth"], kpi(dc)["Rth"]) == ("10 V", "1 kΩ") and dc.steps[1].ref == "C1"
    ac = T.transform(text("rc"), "thevenin", {"f": "1k"})
    zc = 1 / (2j * math.pi * 1000 * 1e-6)
    z = 1000 * zc / (1000 + zc)
    assert kpi(ac)["Zth"] == T._complex((z.real, z.imag), "Ω")
    same = answer(ac.text, "Thevenin(out,0)@1kHz").text      # el equivalente abierto en Resolver da lo mismo
    assert same.startswith("Vth = 1,572 V ∠ −80,96°, Zth = 157,2 Ω ∠ −80,96°")


def test_thevenin_says_why_not():
    assert "mismo nodo" in T.transform(text("divisor"), "thevenin", {"a": "0", "b": "0"}).error


def test_two_port_without_the_source_that_feeds_it():
    s = T.transform(text("rcpa"), "dos_puertos", {"f": "1k"})
    assert list(kpi(s).values()) == ["10 kΩ − j1,592 kΩ", "10 kΩ", "10 kΩ", "10 kΩ"] and any("recíproca" in n for n in s.notes)
    amp = T.transform(text("noinv"), "dos_puertos", {})
    assert amp.asked["family"] == "g" and kpi(amp)["g₂₁"] == "10"
    assert any("Prueba con otra" in n for n in T.transform(text("noinv"), "dos_puertos", {"family": "z"}).notes)


def test_diodes_are_checked_and_searched():
    two = "V1 a 0 10\nR1 a b 1k\nD1 b c DM\nR2 c 0 1k\nD2 0 b DM\n.model DM D(Is=1e-14)"
    s = T.transform(two, "diodo_tramos", {})
    assert s.asked["states"] == {"D1": "ON", "D2": "OFF"} and s.result["ok"]
    wrong = T.transform(two, "diodo_tramos", {"states": {"D1": "OFF"}})
    assert not wrong.result["ok"] and not wrong.checked and "✗ no se cumple" in str(wrong.result["tables"][0]["rows"])
    drop = T.transform(two, "diodo_tramos", {"ideal": "0"})
    assert drop.result["tables"][0]["rows"][0][2] == "I = 4,65 mA"                     # (10 − 0,7)/2k


def test_laplace_with_an_initial_value():
    s = T.transform(text("rc"), "laplace_simbolico", {"initial": {"C1": "3"}})
    assert "v_C1(0⁻)" in next(x for x in s.steps if x.ref == "C1").becomes
    assert s.result["kpi"][1]["value"] == "H(s) = 1000 / (s + 1000)"


def test_a_broken_circuit_is_reported():
    assert T.transform("R1 a", "continua", {}).error and T.transform(text("rc"), "otro", {}).error


def test_all_steps_in_one_svg():
    from xml.etree import ElementTree
    sketch, s = X.example("bjt")[1], T.transform(text("bjt"), "media_banda", {})
    colors = dict.fromkeys(("ink", "secondary", "accent", "accent_soft", "card", "info_bg", "info_ink", "border_control", "success_bg", "success_ink"), "#111111")
    page = svg_sheet([(x.title, x.why, scene(sketch, x.ref, subs=x.subs)) for x in s.steps], colors)
    assert len(ElementTree.fromstring(page).findall("{http://www.w3.org/2000/svg}svg")) == len(s.steps)
