# SPDX-License-Identifier: MIT
"""El transitorio con op-amps de verdad: topes, velocidad máxima y ancho de banda (los números, a mano)."""

import math
import re

import pytest

from academic_core.application import circuit_desk as D
from academic_core.application import circuit_examples as X
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S


def tr(text: str, **asked):
    r = S.simulate(text, "tr", ["V(out)"], asked)
    assert not r.error, r.error
    return r, [float(x) for x in r.curves[0].x], [float(y) for y in r.curves[0].y]


def cell(r, label: str) -> str:
    return next(c["value"] for c in r.data["measures"][0]["cells"] if c["label"] == label)


def rises(xs, ys, level=0.0):
    return [a + (b - a) * (level - p) / (q - p) for a, b, p, q in zip(xs, xs[1:], ys, ys[1:], strict=False) if p < level <= q]


def test_a_step_climbs_at_the_slew_rate():
    """De 0 a 10 V a 0,5 V/µs: 20 µs."""
    _r, xs, ys = tr("V1 in 0 PULSE(0 10 10u 1u 1u 200u 400u)\nO1 in out out\nR1 out 0 10k", real="1", end="60u")
    t2, t8 = rises(xs, ys, 2)[0], rises(xs, ys, 8)[0]
    assert 6 / (t8 - t2) == pytest.approx(0.5e6, rel=0.01)
    assert ys[-1] == pytest.approx(10, abs=2e-3)


def test_a_big_gain_flattens_at_the_rails():
    r, _xs, ys = tr("V1 in 0 SIN(0 2 100)\nR1 in n 1k\nR2 n out 10k\nO1 0 n out", real="1", top="10", bottom="-5")
    assert max(ys) == pytest.approx(10, rel=0.01) and min(ys) == pytest.approx(-5, rel=0.01)
    assert r.used["amp"] == "741" and r.data["real"]["fields"][0]["id"] == "bottom"


def test_a_small_step_has_the_bandwidth_of_the_sheet():
    """Seguidor de 1 MHz con 10 mV (sin llegar a la velocidad máxima): τ = 1/(2π·1 MHz) = 0,159 µs."""
    _r, xs, ys = tr("V1 in 0 PULSE(0 10m 0 1n 1n 1 2)\nO1 in out out\nR1 out 0 10k", real="1", end="2u", vos="0", start="rest")
    assert rises(xs, ys, 10e-3 * (1 - math.exp(-1)))[0] == pytest.approx(1 / (2 * math.pi * 1e6), rel=0.05)


def test_schmitt_switches_at_its_two_thresholds():
    """R1 = R2: cambia cuando la entrada pasa por la mitad del tope. A 5 Hz la velocidad no cuenta."""
    text = X.example("schmitt")[0].replace("500)", "5)")
    r = S.simulate(text, "tr", ["V(in)", "V(out)"], {})
    vin, out = ([float(y) for y in c.y] for c in r.curves)
    assert r.notes[0].startswith("Con el op-amp ideal") and r.used["real"] == "1"
    jumps = [(a, q) for a, p, q in zip(vin, out, out[1:], strict=False) if p * q < 0]
    top = max(out)
    assert len(jumps) >= 8
    # entre dos puntos de la curva la entrada se mueve como mucho 10·2π/80 V
    assert all(a * -q > 0 and abs(a) == pytest.approx(top / 2, abs=0.8) for a, q in jumps[1:])


def test_astable_period():
    """2·R·C·ln(1 + 2·R2/R1) = 2,197 ms, más lo que tarda la salida en ir de un tope a otro."""
    r, xs, ys = tr(X.example("astable")[0], sr="50M")
    up = rises(xs, ys)
    assert up[-1] - up[-2] == pytest.approx(2e-3 * math.log(3), rel=0.01)
    assert cell(r, "Ciclo útil") == "50 %" and float(re.sub(r"[^\d,]", "", cell(r, "Frecuencia")).replace(",", ".")) == pytest.approx(455, rel=0.01)
    assert r.data["harmonics"]


def test_wien_grows_and_settles_at_the_rails():
    r, _xs, ys = tr(X.example("wien")[0])
    assert max(map(abs, ys[:len(ys) // 20])) < 0.1 and max(ys) == pytest.approx(13, rel=0.01)
    f = float(cell(r, "Frecuencia").split()[0].replace(",", "."))
    assert cell(r, "Frecuencia").endswith("kHz") and 1.45 < f < 1.5916                                   # recortada, algo por debajo de 1/(2πRC)


def test_an_open_loop_comparator_is_solved():
    """El ideal no tiene solución. Con 5·sen contra 2,5 V está arriba un tercio del periodo."""
    r, xs, ys = tr("V1 in 0 SIN(0 5 10)\nV2 r 0 2.5\nO1 in r out\nR1 out 0 10k")
    assert "no se encuentra solución" in r.notes[0]
    assert sum(y > 0 for y in ys) / len(xs) == pytest.approx(1 / 3, abs=0.01)


def test_the_ideal_one_stays_when_it_works():
    r, _xs, ys = tr("V1 in 0 SIN(0 2 1k)\nR1 in n 1k\nR2 n out 10k\nO1 0 n out")
    assert max(ys) == pytest.approx(20, rel=1e-3) and r.data["amps"] and "real" not in r.data


def test_a_big_jump_does_not_get_stuck():
    """20 V de golpe entre las entradas: el par del modelo no se puede saturar."""
    _r, _xs, ys = tr("V1 in 0 PULSE(-10 10 0 1u 1u 0.5m 1m)\nO1 in out out\nR1 out 0 15k", real="1", start="rest")
    assert max(ys) == pytest.approx(10, abs=0.01) and min(ys) == pytest.approx(-10, abs=0.01)


def test_a_much_faster_generator_gets_a_shorter_window():
    r, _xs, ys = tr("R1 out p 47k\nR2 t p 1k\nO1 p 0 out\nR3 out n 33k\nC1 n t 10n\nO2 0 n t", real="1", amp="TL081")
    assert r.used["end"] == "200u" and max(ys) > 12 and min(ys) < -12


@pytest.mark.parametrize("key", ["schmitt", "astable", "wien"])
def test_the_ideal_numbers_come_with_a_warning(key):
    text = X.example(key)[0]
    r = S.simulate(text, "op", [], {})
    assert not r.error and any("no se verían en el laboratorio" in n for n in r.notes)
    assert any("no se verían en el laboratorio" in n for n in D.study(text).notes)
    assert not D.study(X.example("opamp")[0]).notes


def test_a_written_wave_does_not_break_the_operating_point():
    r = S.simulate("V1 in 0 SIN(1 10 500)\nR1 in n 1k\nR2 n out 2k\nO1 0 n out", "op", [], {})
    assert not r.error and r.data["volts"]["out"] == "−2 V"


def test_wrong_data_is_said():
    assert S.simulate(X.example("astable")[0], "tr", ["V(out)"], {"sr": "0"}).error
    assert "por debajo" in S.simulate(X.example("astable")[0], "tr", ["V(out)"], {"top": "-20"}).error


def test_a_damped_ringing_has_no_frequency_of_its_own():
    r = S.simulate("L1 a 0 1m\nC1 a 0 1u IC=1\nR1 a 0 100", "tr", ["V(a)"], {})
    assert not r.error and "harmonics" not in r.data
    assert G.rig("L1 a 0 1m\nC1 a 0 1u IC=1\nR1 a 0 100").storage
