# SPDX-License-Identifier: MIT
"""El montaje del Laboratorio virtual: piezas, generador, averías. Los valores esperados salen de la fórmula, a mano."""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.application import circuit_breadboard as B
from academic_core.application import circuit_examples as X
from academic_core.application.circuit_rig import RigError

DIV = "V1 a 0 12\nR1 a b 10k\nR2 b 0 5k"
EXACT = B.Setup(parts=0, rout=False, load=False)


def volts(text, setup, probe):
    return float(B.live(text, setup, [probe]).volts[probe][0])


def test_the_same_box_gives_the_same_parts_and_each_depends_only_on_its_name():
    a = B.factor("R1", Decimal(5), 3)
    assert a == B.factor("r1", Decimal(5), 3) != B.factor("R2", Decimal(5), 3) and B.factor("R1", Decimal(5), 0) == 1
    many = [B.factor(f"R{k}", Decimal(5), 1) for k in range(500)]
    assert all(Decimal("0.95") <= f <= Decimal("1.05") for f in many) and min(many) < Decimal("0.955") and max(many) > Decimal("1.045")
    more = B.real_text(DIV + "\nR3 b 0 1k", B.Setup())
    assert B.real_text(DIV, B.Setup()).splitlines()[1] in more     # añadir R3 no cambia R1


def test_the_paper_circuit_and_the_one_on_the_board():
    assert volts(DIV, EXACT, "V(b)") == pytest.approx(4)
    r1, r2 = (float(v) * float(B.factor(r, Decimal(5), 1)) for r, v in (("R1", 10e3), ("R2", 5e3)))
    assert volts(DIV, B.Setup(), "V(b)") == pytest.approx(12 * r2 / (r1 + r2), rel=1e-6)


@pytest.mark.parametrize(("ref", "kind", "want"), [
    ("R1", "open", 0), ("R1", "short", 12), ("R2", "open", 12), ("R2", "short", 0),
    ("R2", "high", 12 * 50 / 60), ("R2", "low", 12 * 0.5 / 10.5), ("R1", "high", 12 * 5 / 105)])
def test_each_fault_of_a_resistor(ref, kind, want):
    setup = B.Setup(parts=0, rout=False, load=False, fault={"ref": ref, "kind": kind})
    assert volts(DIV, setup, "V(b)") == pytest.approx(want, abs=2e-5)


def test_a_reversed_diode_blocks():
    text = X.example("diodo")[0]
    assert volts(text, EXACT, "V(b)") == pytest.approx(0.693, abs=0.002)
    assert volts(text, B.Setup(parts=0, fault={"ref": "D1", "kind": "reversed"}), "V(b)") == pytest.approx(5, abs=1e-3)


def test_what_cannot_break_says_so():
    with pytest.raises(RigError, match="no se puede averiar"):
        B.break_part(B.K.read(DIV)[0], "V1", "open")
    with pytest.raises(RigError, match="no se puede averiar"):
        B.break_part(B.K.read(DIV)[0], "R1", "reversed")


def test_the_generator_has_fifty_ohms():
    text = "V1 in 0 SIN(0 1 1k)\nR1 in 0 50"
    for rout, want in ((True, 0.5), (False, 1.0)):
        got = B.live(text, B.Setup(parts=0, rout=rout), ["V(in)"])
        mean, rms = B.mean_rms(got.ts, got.volts["V(in)"])
        assert float(rms) == pytest.approx(want / math.sqrt(2), rel=1e-4) and abs(mean) < 1e-9


def test_a_dc_supply_has_no_fifty_ohms():
    assert volts(DIV, B.Setup(parts=0), "V(a)") == 12


@pytest.mark.parametrize("key", X.TITLES)
def test_every_example_can_be_powered(key):
    text = X.example(key)[0]
    got = B.state(text, B.Setup())
    assert bool(got["supplies"]) == any(line.startswith("V") for line in text.splitlines())      # los osciladores no llevan fuente dibujada


def test_a_schmitt_switches_on_the_board():
    got = B.live(X.example("schmitt")[0], B.Setup(), ["V(out)"])
    assert max(got.volts["V(out)"]) == pytest.approx(13, rel=0.01) and min(got.volts["V(out)"]) == pytest.approx(-13, rel=0.01)


def test_a_resistor_that_burns():
    got = B.state("V1 a 0 12\nR1 a 0 100", B.Setup(parts=0))
    assert [h["ref"] for h in got["hot"]] == ["R1"] and "1,44 W" in got["hot"][0]["text"] and "120 mA" in got["supplies"][0]["text"]
    assert B.state("V1 a 0 12\nR1 a 0 100", B.Setup(parts=0, watts="2"))["hot"] == []


def test_a_hidden_fault_shows_when_measuring_and_is_the_same_with_the_same_seed():
    kinds = set()
    for seed in range(1, 6):
        f = B.hide_fault(DIV, B.Setup(), seed)
        assert f == B.hide_fault(DIV, B.Setup(), seed)
        kinds.add((f["ref"], f["kind"]))
        assert abs(volts(DIV, B.Setup(fault=f), "V(b)") - volts(DIV, B.Setup(), "V(b)")) > 0.4
    assert len(kinds) > 1


def test_the_judge_tells_right_wrong_and_indistinguishable():
    setup = B.Setup(parts=0, fault={"ref": "R1", "kind": "high"})
    assert B.judge(DIV, setup, "R1", "high")["right"]
    assert "Sigue midiendo" in B.judge(DIV, setup, "R2", "open")["text"]
    twin = B.judge(DIV, setup, "R2", "low")                       # 5/105 y 0,5/10,5 dan lo mismo
    assert not twin["right"] and "mide las piezas sueltas" in twin["text"]


@pytest.mark.parametrize("tolerance", ["-1", "100", "abc"])
def test_a_tolerance_that_makes_no_sense(tolerance):
    with pytest.raises(ValueError, match="tolerancia"):
        B.real_text(DIV, B.Setup(tolerance={"R": tolerance}))


def test_two_signals_without_a_common_period():
    text = "V1 a 0 SIN(0 1 1k)\nV2 b 0 SIN(0 1 1300)\nR1 a b 1k"
    with pytest.raises(RigError, match="periodo común"):
        B.live(text, B.Setup(), ["V(a)"])


def test_a_setup_read_from_a_file_ignores_nonsense():
    assert B.Setup.of({"parts": True, "signals": 3, "tolerance": {"R": 1, "Z": 2}, "fault": {"ref": "R1", "kind": "zz"}}) == B.Setup(tolerance={"R": "1"})
