# SPDX-License-Identifier: MIT
"""Sonification: pitch measured back from the samples by zero crossings (NumPy)."""

import math

import numpy as np
import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.sonification import sonify_curve


def _freq(x, fm):
    i = np.flatnonzero((x[:-1] < 0) & (x[1:] >= 0))
    t = i + x[i] / (x[i] - x[i + 1])
    return fm * (len(t) - 1) / (t[-1] - t[0])


def test_pitch_follows_the_curve_and_ends_are_faded():
    fm = 16000.0
    sig = sonify_curve([0.0, 0.0, 5.0, 5.0, 10.0, 10.0], duration_s=5.0, fm_hz=fm, f_low_hz=200.0, f_high_hz=800.0)
    x = np.array(sig.values)
    assert len(x) == 80000 and sig.fm == fm
    for t0, f in ((0.2, 200.0), (2.2, 400.0), (4.2, 800.0)):  # flat stretches; middle = geometric mean
        assert _freq(x[int(t0 * fm): int((t0 + 0.6) * fm)], fm) == pytest.approx(f, rel=1e-3)
    assert x[0] == 0.0 and x[-1] == 0.0 and np.abs(x).max() <= 0.2 + 1e-12
    assert np.abs(np.diff(x)).max() <= 0.2 * 2 * math.pi * 800.0 / fm + 1e-3  # no clicks


def test_constant_curve_plays_the_middle_pitch():
    sig = sonify_curve([7.0, 7.0], duration_s=1.0, fm_hz=16000.0, f_low_hz=100.0, f_high_hz=400.0)
    assert _freq(np.array(sig.values)[1000:15000], 16000.0) == pytest.approx(200.0, rel=1e-3)


@pytest.mark.parametrize("kw", [dict(values=[1.0]), dict(values=[1.0, float("nan")]), dict(values=[0, 1], duration_s=31.0),
                                dict(values=[0, 1], f_high_hz=9000.0), dict(values=[0, 1], amplitude=1.5),
                                dict(values=[0, 1], fm_hz=1000.0)])
def test_invalid_input_fails(kw):
    with pytest.raises(SignalsError):
        sonify_curve(**kw)
