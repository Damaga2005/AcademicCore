# SPDX-License-Identifier: MIT
"""waveform_to_signal against numpy.interp and on a waveform produced by the circuit lab type."""

from decimal import Decimal as D

import numpy as np
import pytest

from academic_core.application.signals_waveform import waveform_to_signal
from academic_core.domain.circuits.lab.model import Waveform
from academic_core.domain.signals.errors import SignalsError


def _wave(times, values):
    return Waveform(tuple(D(str(t)) for t in times), tuple(D(str(v)) for v in values), (), unit_label="V", source="v(out)")


def test_samples_are_the_piecewise_linear_values():
    rng = np.random.default_rng(3)
    t = np.round(np.concatenate([[0.5], 0.5 + np.cumsum(rng.uniform(1e-4, 3e-3, 200))]), 6)
    v = np.round(rng.normal(size=t.size), 6)
    sig = waveform_to_signal(_wave(t, v), 10000.0)
    ts = t[0] + np.arange(len(sig)) / 10000.0
    assert ts[-1] <= t[-1] + 1e-12 and t[-1] - ts[-1] < 1e-4
    assert sig.values == pytest.approx(list(np.interp(ts, t, v)), abs=1e-9)
    assert sig.fm == 10000.0 and sig.unit == "V" and sig.name == "v(out)"


def test_last_instant_is_included_exactly_and_one_point_gives_one_sample():
    sig = waveform_to_signal(_wave([0, "0.001"], [0, 2]), 10000.0)
    assert len(sig) == 11 and sig.values[-1] == 2.0 and sig.values[5] == 1.0
    assert waveform_to_signal(_wave([1], [4]), 100.0).values == (4.0,)


@pytest.mark.parametrize("fm", [0.0, -1.0, float("inf"), float("nan"), 1e12])
def test_bad_rate_fails(fm):
    with pytest.raises(SignalsError):
        waveform_to_signal(_wave([0, 1], [0, 1]), fm)
