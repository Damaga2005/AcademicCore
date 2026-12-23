"""Independent checks of ``line_spectrum.LineSpectrum``.

Oracles: the signals are evaluated in time with numpy and compared with the
line synthesis; products are checked pointwise in time; the average power is
checked against a time average over a common period; fail-closed cases.
"""

import math

import numpy as np
import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.line_spectrum import LineSpectrum

TONES_A = [(2.0, 0.0, "cos"), (3.0, 50.0, "cos"), (-1.5, 120.0, "sin")]
TONES_B = [(1.0, 70.0, "cos"), (0.5, 20.0, "sin"), (0.7, 0.0, "cos")]


def _time(tones, t):
    return sum(A * (np.cos if k == "cos" else np.sin)(2 * np.pi * f * t) for A, f, k in tones)


def test_synthesis_and_product_match_time_domain():
    t = np.linspace(0.0, 0.2, 801)
    a, b = LineSpectrum.from_tones(TONES_A), LineSpectrum.from_tones(TONES_B)
    for spec, ref in ((a, _time(TONES_A, t)), (a.times(b), _time(TONES_A, t) * _time(TONES_B, t))):
        got = np.array([spec.value_at(x) for x in t])
        assert np.allclose(got.imag, 0.0, atol=1e-9)
        assert np.allclose(got.real, ref, atol=1e-9)


def test_average_power_vs_time_average():
    spec = LineSpectrum.from_tones(TONES_A).times(LineSpectrum.from_tones(TONES_B))
    t = np.arange(0, 1.0, 1e-5)  # 1 s is a common period of all lines (multiples of 10 Hz)
    x = _time(TONES_A, t) * _time(TONES_B, t)
    assert spec.average_power == pytest.approx(float(np.mean(x ** 2)), rel=1e-6)


def test_lowpass_dc_and_bound():
    spec = LineSpectrum.from_tones([(1.0, 300, "cos"), (1.0, 500, "cos")]).times(
        LineSpectrum.from_tones([(1.0, 500, "cos")]))
    assert spec.max_dc_only_lowpass_bandwidth() == 200
    assert spec.lowpass(199.9).lines == spec.dc_only().lines
    assert len(spec.lowpass(200.1).lines) == 3
    with pytest.raises(SignalsError):
        spec.lowpass(200)  # line on the edge
    with pytest.raises(SignalsError):
        spec.lowpass(0)
    with pytest.raises(SignalsError):  # no DC line: B = 0 must still be rejected
        LineSpectrum.from_tones([(1.0, 10, "cos")]).lowpass(0)
    assert spec.dc == pytest.approx(0.5)
    assert spec.coefficient_at(12345) == 0


def test_cancellation_and_fail_closed():
    assert LineSpectrum.from_tones([(1.0, 10, "cos"), (-1.0, 10, "cos")]).lines == ()
    assert LineSpectrum.from_tones([(4.0, 0, "sin")]).lines == ()  # sin(0) = 0
    with pytest.raises(SignalsError):
        LineSpectrum.from_tones([(1.0, 10, "tan")])
    with pytest.raises(SignalsError):
        LineSpectrum.from_tones([(1.0, math.inf, "cos")])
    with pytest.raises(SignalsError):  # no DC line
        LineSpectrum.from_tones([(1.0, 10, "cos")]).max_dc_only_lowpass_bandwidth()
    with pytest.raises(SignalsError):  # DC only
        LineSpectrum.from_tones([(1.0, 0, "cos")]).dc_only()
