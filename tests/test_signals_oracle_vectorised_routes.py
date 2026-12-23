"""The array routes of the engine and their element by element fallbacks must give the same bits.

The fallbacks run without NumPy (or, in the DFT correlation, when a value overflows), so no other test
reaches them on this machine. Each test forces the fallback and compares both, plus one independent check.
"""

from __future__ import annotations

import random

import numpy as np
import pytest

from academic_core.domain.signals import discrete_transforms as dt
from academic_core.domain.signals import matched, monte_carlo_ber, ofdm_modulation as ofdm
from academic_core.domain.signals import sensor_array_processing as sensors
from academic_core.domain.signals.backend import backend


def _both(monkeypatch, call):
    arrays = call()
    with monkeypatch.context() as patch:
        patch.setattr(backend, "has_numpy", False)
        return arrays, call()


@pytest.mark.parametrize("complex_records", [False, True])
def test_dft_correlation_fallback_gives_the_same_bits(monkeypatch, complex_records):
    rng = random.Random(5)

    def value():
        v = 1e8 * rng.gauss(0, 1)
        return complex(v, 1e8 * rng.gauss(0, 1)) if complex_records else v

    x, y = [value() for _ in range(37)], [value() for _ in range(29)]
    arrays = matched.correlate_via_dft_flip(x, y, 80)
    monkeypatch.setattr(matched, "_flip_correlation_arrays", lambda *_: None)  # same NumPy FFT, other route
    assert repr(matched.correlate_via_dft_flip(x, y, 80)) == repr(arrays)
    linear = np.correlate(y, np.conj(x), mode="full")[len(x) - 1:]  # the statement flips x, without conjugating
    assert np.allclose(arrays.z[:len(linear)], linear, rtol=0, atol=1e-6 * np.abs(linear).max())


def test_beamformer_fallback_gives_the_same_bits(monkeypatch):
    rng = random.Random(6)
    signals = [[rng.gauss(0, 1) for _ in range(50)] for _ in range(4)]
    positions = [(0.0, 0.0), (0.3, 0.1), (-0.2, 0.4), (40.0, 0.0)]
    arrays, loop = _both(monkeypatch, lambda: sensors.delay_and_sum_beamform(signals, positions, 0.5, 340.0, 1e-4))
    assert repr(arrays) == repr(loop)
    alone = sensors.delay_and_sum_beamform([signals[0]], [(0.0, 0.0)], 0.5, 340.0, 1e-4)
    assert alone == signals[0]  # one sensor at the origin: the average is the series itself


def test_monte_carlo_detector_fallback_gives_the_same_decisions(monkeypatch):
    rng = random.Random(7)
    points = [(-1.0, -1.0), (-1.0, 1.0), (1.0, -1.0), (1.0, 1.0)]
    received = [(rng.gauss(0, 2), rng.gauss(0, 2)) for _ in range(5000)]
    received += [(0.0, 0.0), (1e7, 1e7), (float("inf"), 0.0), (float("nan"), 1.0)]  # tie, too far, overflowed
    arrays, loop = _both(monkeypatch, lambda: monte_carlo_ber._nearest_indices(received, points))
    assert arrays == loop
    assert arrays[-4:] == [0, 0, 0, 0]
    assert arrays[0] == (received[0][0] > 0) * 2 + (received[0][1] > 0)  # nearest corner is the quadrant


def test_ofdm_detector_fallback_gives_the_same_points(monkeypatch):
    rng = random.Random(8)
    constellation = ofdm.constellation_points("16qam")
    values = [complex(rng.gauss(0, 1), rng.gauss(0, 1)) for _ in range(200)] + [0j]
    arrays, loop = _both(monkeypatch, lambda: ofdm._nearest_points(values, constellation))
    assert arrays == loop
    assert ofdm._nearest_points([point for point, _ in constellation], constellation) == constellation


def test_batched_inverse_dct_fallback_gives_the_same_bits(monkeypatch):
    rng = random.Random(9)
    blocks = [[[rng.randint(-200, 200) for _ in range(8)] for _ in range(8)] for _ in range(5)]
    arrays, loop = _both(monkeypatch, lambda: dt._idct_blocks(blocks))
    assert repr(arrays) == repr(loop)
    again = [dt.dct_ii_2d(block) for block in arrays]
    assert np.allclose(again, blocks, rtol=0, atol=1e-9)
