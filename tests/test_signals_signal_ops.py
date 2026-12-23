"""Signal-level helpers added for rule 11 (2026-12-19).

Independent evidence: closed forms (rect transform, exponential energy and
Laplace transforms), symmetry/linearity identities and edge/fail-closed cases.
"""
import math

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.library import exponential_t, pulse_pL, rect_pulse_t
from academic_core.domain.signals.model import Axis, Signal, SignalKind


def _an(vals, origin=0.0, step=1.0):
    return Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(origin, step, len(vals)), values=tuple(vals))


def test_fourier_transform_of_rect_matches_sinc():
    h = rect_pulse_t(A=1.0, t0=0.0, T=0.5, dt=1e-4)
    for f in (0.3, 1.1, 2.7, 5.0):
        ref = 0.5 * math.sin(math.pi * 0.5 * f) / (math.pi * 0.5 * f)
        assert h.fourier_transform_at_hz(f).real == pytest.approx(ref, abs=1e-7)
        assert abs(h.fourier_transform_at_hz(f).imag) < 1e-12
    with pytest.raises(SignalsError):
        Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1, 2), values=(1.0, 1.0)).fourier_transform_at_hz(0.1)


def test_energy_fraction_and_laplace_of_exponential():
    h = exponential_t(A=1.0, tau=2.0, dt=1e-3, t_start=0.0, t_end=80.0)
    for fr in (0.5, 0.9, 0.99):
        assert h.time_to_energy_fraction(fr) == pytest.approx(-(2.0 / 2.0) * math.log(1.0 - fr), abs=2e-3)
    for s in (0.5, 1.0, 3.0):
        assert h.laplace_transform_at(s).real == pytest.approx(1.0 / (s + 0.5), rel=1e-3)
    with pytest.raises(SignalsError):
        h.time_to_energy_fraction(1.0)


def test_affine_time_preserves_scaled_energy_and_ratio():
    x = _an([1.0 if 0.0 <= i * 1e-3 < 2.0 else 0.0 for i in range(3000)], step=1e-3)
    y = x.affine_time(2.0, -1.0, gain=1.0)  # x(2t - 1): support [0.5, 1.5)
    assert y.energy() == pytest.approx(x.energy() / 2.0, abs=3e-3)
    lo, hi = y.support(1e-9)
    assert (lo, hi) == pytest.approx((0.5, 1.5), abs=2e-3)
    assert x.energy_ratio(y) == pytest.approx(2.0, abs=6e-3)
    with pytest.raises(SignalsError):
        x.affine_time(0.0)
    with pytest.raises(SignalsError):
        x.energy_ratio(_an([0.0, 0.0]))


def test_peak_power_jump_absolute_sum():
    s = _an([0.0, -3.0, 2.0], step=0.5)
    assert s.peak_power() == 9.0
    assert s.periodic_extension_jump() == 2.0
    assert s.absolute_sum() == pytest.approx(2.5)
    d = pulse_pL(4)
    assert d.absolute_sum() == 4.0


def test_fundamental_period_and_periodize():
    s = _an([math.cos(2 * math.pi * i / 8) for i in range(64)], step=0.25)
    assert s.fundamental_period(20) == pytest.approx(2.0)
    with pytest.raises(SignalsError):
        _an([float(i) for i in range(40)]).fundamental_period(10)
    p = Signal(kind=SignalKind.DIGITAL, axis=Axis(-2, 1, 4), values=(1.0, 2.0, 3.0, 4.0)).periodize(3)
    # n=-2 -> 1, n=-1 -> 2, n=0 -> 0, n=1 -> 1: values at 0,1,2 = 3, 1+4, 2
    assert list(p.values) == [3.0, 5.0, 2.0]
    with pytest.raises(SignalsError):
        _an([1.0, 2.0], step=0.5).periodize(2)


def test_transforms_use_trapezoid_end_weights_and_energy_interpolates():
    # mutation survivors (2026-12-19): non-zero record ends and a coarse grid
    box = _an([1.0] * 11, step=0.1)  # x = 1 on [0, 1], ends sampled
    assert box.fourier_transform_at_hz(0.0) == pytest.approx(1.0, abs=1e-12)
    assert box.laplace_transform_at(0.0) == pytest.approx(1.0, abs=1e-12)
    flat = _an([1.0] * 11, step=1.0)  # energy grows linearly on [0, 10]
    assert flat.time_to_energy_fraction(0.25) == pytest.approx(2.5, abs=1e-12)


def test_periodic_extension_jump_sign():
    assert _an([1.0, 0.0, 4.0]).periodic_extension_jump() == 3.0
