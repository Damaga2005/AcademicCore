# SPDX-License-Identifier: MIT
"""Multímetro y osciloscopio del Laboratorio virtual, contra la cuenta hecha a mano."""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.application import circuit_breadboard as B
from academic_core.application import circuit_examples as X
from academic_core.application import circuit_instruments as I

HARD = "V1 a 0 10\nR1 a b 1Meg\nR2 b 0 1Meg"
SINE = "V1 in 0 SIN(2 1 1k)\nR1 in out 1k\nC1 out 0 159.1549431n"          # fc = 1 kHz
LOADED = B.Setup(parts=0)


def test_ten_megaohm_load_a_high_impedance_divider():
    r = I.measure(HARD, LOADED, "vdc", "b")
    assert r.value == pytest.approx(10 * (10 / 11) / (1 + 10 / 11), abs=0.0005) and r.shown == "4,762 V" and r.want == pytest.approx(5)
    assert r.off == "−4,76 %" and r.bound == "±26 mV" and r.ask == "V(b)"       # 0,5 % de 4,762 + 2 dígitos de 1 mV
    assert I.measure(HARD, B.Setup(parts=0, load=False), "vdc", "b").off == "0 %"


def test_the_shunt_of_the_ammeter():
    r = I.measure("V1 a 0 1\nR1 a 0 1", LOADED, "adc", "a", part="R1")
    assert r.value == pytest.approx(1 / 1.1, abs=0.0001) and r.want == pytest.approx(1) and r.ask == "I(R1)"


def test_between_two_nodes_and_swapped():
    a, b = I.measure(HARD, LOADED, "vdc", "a", "b"), I.measure(HARD, LOADED, "vdc", "b", "a")
    assert a.value == pytest.approx(4.762, abs=1e-3) and b.value == -a.value and a.ask == "V(a,b)"


def test_ac_reads_the_rms_without_the_mean():
    setup = B.Setup(parts=0, rout=False, load=False)
    assert I.measure(SINE, setup, "vac", "in").value == pytest.approx(1 / math.sqrt(2), rel=1e-4)
    assert I.measure(SINE, setup, "vdc", "in").value == pytest.approx(2, rel=1e-6)
    assert I.measure(SINE, setup, "vac", "out").value == pytest.approx(0.5, rel=1e-3)
    square = B.Setup(parts=0, rout=False, load=False, signals={"V1": {"shape": "square", "amplitude": "3", "offset": "1", "freq": "1k"}})
    assert I.measure("V1 a 0 1\nR1 a 0 1k", square, "vac", "a").value == pytest.approx(3, rel=1e-3)
    assert I.measure(HARD, setup, "vac", "b").value == 0


def test_resistance_in_circuit_and_loose():
    text = "V1 a 0 12\nR1 a b 10k\nR2 b 0 5k"
    assert I.measure(text, LOADED, "ohm", "b").value == pytest.approx(1e4 / 3, abs=1)      # con V1 apagada, en paralelo
    assert I.measure(text, LOADED, "ohm", "", part="R2").value == pytest.approx(5000)
    assert I.measure(text, B.Setup(parts=0, fault={"ref": "R2", "kind": "open"}), "ohm", "", part="R2").shown == "OL"
    assert "Pita" in I.measure(text, B.Setup(parts=0, fault={"ref": "R2", "kind": "short"}), "cont", "", part="R2").note


def test_capacity_and_diode():
    rc = X.example("rc")[0]
    assert I.measure(rc, LOADED, "cap", "", part="C1").value == pytest.approx(1e-6)
    assert I.measure(rc, B.Setup(parts=0, fault={"ref": "C1", "kind": "open"}), "cap", "", part="C1").value == pytest.approx(0, abs=1e-12)
    r = I.measure(X.example("diodo")[0], LOADED, "diode", "", part="D1")
    assert r.value == pytest.approx(0.025852 * math.log(1e-3 / 1e-14), abs=0.003)          # 1 mA de prueba


def test_what_cannot_be_measured_is_said():
    assert I.measure(HARD, LOADED, "vdc", "b", "b").error and I.measure(HARD, LOADED, "adc", "b").error
    assert "no está en el circuito" in I.measure(HARD, LOADED, "vdc", "zz").error
    r = I.measure(X.example("bjt")[0], LOADED, "cap", "c")
    assert r.shown == "OL" and "suelto" in r.note and "unsupported" not in r.note


@pytest.mark.parametrize(("v", "unit", "want"), [
    ("4.5454", "V", "4,545 V"), ("0.04546", "V", "45,5 mV"), ("0", "V", "0,0 mV"), ("-12.3456", "V", "−12,35 V"), ("9999.6", "Ω", "10,00 kΩ"),
    ("0.0004567", "A", "456,7 µA"), ("1234567", "Ω", "1,235 MΩ")])
def test_the_display_has_four_digits(v, unit, want):
    v = Decimal(v)
    assert I.panel(v, unit, I._resolution(v, unit)) == want


def test_each_cause_of_the_difference_is_added_in_turn():
    rows = I.explain(HARD, B.Setup(), "vdc", "b")
    assert [r["value"] for r in rows][:2] == ["5 V", "4,762 V"] and rows[1]["change"] == "−4,76 %" and "tolerancia" in rows[2]["name"]
    assert len(I.explain(HARD, B.Setup(parts=0, load=False), "vdc", "b")) == 1
    text = "V1 a 0 12\nR1 a b 10k\nR2 b 0 5k"
    last = I.explain(text, B.Setup(parts=0, fault={"ref": "R2", "kind": "high"}), "vdc", "b")[-1]
    assert "avería" in last["change"] and last["value"] == "9,992 V"                        # 12·49,75k/59,75k: 50k con los 10 MΩ en paralelo


# -- osciloscopio ------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def shot():
    return I.capture(SINE, B.Setup(parts=0, rout=False, load=False), "in", "out")


def test_phase_and_measures_of_an_rc_at_its_cutoff(shot):
    assert shot.phase == "CH2 atrasa 45,0° (125 µs)" and shot.period == pytest.approx(1e-3)
    cells = {c["label"]: c["value"] for c in shot.measures[0]["cells"]}
    assert cells["Frecuencia"] == "1 kHz" and cells["Pico a pico"] == "2 V" and cells["Media"] == "2 V"
    a, b = (I.harmonic(shot.ts, shot.ys[k], 1000) for k in "12")
    assert abs(a) == pytest.approx(1, rel=1e-3) and abs(b) == pytest.approx(1 / math.sqrt(2), rel=2e-3)


def test_the_trigger_puts_the_edge_in_the_middle(shot):
    for slope, sign in (("up", 1), ("down", -1)):
        t = I.screen(shot, {"slope": slope, "level": "2"})["traces"][0]
        pts = list(zip(t["points"][::2], t["points"][1::2], strict=True))
        level = 2 / 1                                                                          # 1 V/div: 3 V en 3,6 divisiones
        before, after = (min(pts, key=lambda p, x=x: abs(p[0] - x))[1] for x in (4.8, 5.2))
        assert (after - before) * sign > 0 and min(pts, key=lambda p: abs(p[0] - 5))[1] == pytest.approx(level, abs=0.02)
    assert any("Sin disparo" in n for n in I.screen(shot, {"level": "50"})["notes"])


def test_ac_coupling_math_and_scales(shot):
    s = I.screen(shot, {"coupling1": "ac", "coupling2": "ac", "math": "-", "vdiv1": "500m", "tdiv": "100u"})
    top = {t["id"]: max(t["points"][1::2]) for t in s["traces"]}
    assert top["1"] == pytest.approx(2, abs=0.01) and s["time"] == "100 µs/div" and s["window"] == pytest.approx(1e-3)
    vdiv = float(I.number(s["used"]["vdivm"]))
    assert top["m"] * vdiv == pytest.approx(1 / math.sqrt(2), rel=5e-3)                       # |1 − H| en fc
    assert "se sale" in " ".join(I.screen(shot, {"vdiv1": "1m"})["notes"])
    with pytest.raises(ValueError, match="500 periodos"):
        I.screen(shot, {"tdiv": "1"})


def test_cursors(shot):
    s = I.screen(shot, {})
    c = I.cursors(s, "0", "1m")
    assert c["dt"] == "1 ms" and c["f"] == "1 kHz" and c["rows"][0]["delta"] == "0 V" and c["xa"] == 0
    with pytest.raises(ValueError, match="cursores"):
        I.cursors(s, "0", "5")


def test_a_dc_step_is_a_single_shot():
    c = I.capture(X.example("rc")[0], LOADED, "in", "out")
    assert c.single and not c.period and "Disparo único" in c.notes[0]
    k = min(range(len(c.ts)), key=lambda i: abs(c.ts[i] - 1e-3))
    assert c.ys["2"][k] == pytest.approx(10 * (1 - math.exp(-c.ts[k] / 1e-3)), rel=2e-3)
    assert I.screen(c, {})["level"] is None


def test_the_probe_only_matters_where_it_is_seen():
    text = "V1 in 0 SIN(0 1 1Meg)\nR1 in out 100k"
    gain = {p: float(max(I.capture(text, B.Setup(parts=0, rout=False), "out", "", p).ys["1"])) for p in ("x1", "x10")}
    from academic_core.domain.circuits.lab.realismo import SONDAS
    for p, got in gain.items():
        r, c = map(float, SONDAS[p])
        z = 1 / (1 / r + 2j * math.pi * 1e6 * c)
        assert got == pytest.approx(abs(z / (z + 1e5)), rel=5e-3)
    assert gain["x10"] > 2 * gain["x1"]


@pytest.mark.parametrize(("v", "up", "want"), [(1, True, 2), (2, True, 5), (5, True, 10), (1, False, 0.5), (3, True, 5), (3, False, 2), (1e-3, False, 5e-4)])
def test_the_knob_goes_one_two_five(v, up, want):
    assert I.turn(v, up) == pytest.approx(want)


@pytest.mark.parametrize("key", X.TITLES)
def test_every_example_can_be_measured_and_seen(key):
    text = X.example(key)[0]
    node = B.G.rig(text).nodes[-1]
    assert not I.measure(text, B.Setup(), "vdc", node).error
    c = I.capture(text, B.Setup(), node)
    assert not c.error and I.screen(c, {})["traces"]
