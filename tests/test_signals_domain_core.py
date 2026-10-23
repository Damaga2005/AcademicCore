"""Unit and validation tests for core Signals domain (Level A & Level B).

Validates signals, measures (Ex, Px, mx), axis transformations and convolution
against exact UPC 230913 slides and exam problems.
"""

import math
import pytest

from academic_core.domain.engineering.signals.conv import (
    f_to_F,
    F_to_f,
    F_to_k,
    k_to_F,
    k_to_f,
    mag_to_db,
    db_to_mag,
    power_to_db,
    db_to_power,
    linear_conv_bounds,
    analog_conv_bounds,
    fold_frequency,
    apparent_frequency,
)
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.engineering.signals.library import (
    cosine_n,
    cosine_t,
    delta_n,
    delta_t,
    exponential_n,
    exponential_t,
    pulse_pL,
    rect_pulse_t,
    sample_signal,
    sine_n,
    sine_t,
    sinc_t,
    tooth_n,
    tri_pulse_t,
    unit_step_n,
    unit_step_t,
)
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind


# ---------------------------------------------------------------------------
# Test 1: Conversions & Conventions (conv.py)
# ---------------------------------------------------------------------------

def test_frequency_conversions():
    # f = 1000 Hz, fm = 8000 Hz -> F = 1/8 = 0.125
    F = f_to_F(1000.0, 8000.0)
    assert F == pytest.approx(0.125)
    assert F_to_f(F, 8000.0) == pytest.approx(1000.0)

    # N = 1000, F = 0.125 -> k = 125
    k = F_to_k(F, 1000)
    assert k == pytest.approx(125.0)
    assert k_to_F(125, 1000) == pytest.approx(0.125)
    assert k_to_f(125, 1000, 8000.0) == pytest.approx(1000.0)

    # Aliasing fold: f = 9000 Hz, fm = 8000 Hz -> F = 9/8 = 1.125 -> fold = 0.125
    assert fold_frequency(9.0 / 8.0) == pytest.approx(0.125)
    assert apparent_frequency(9000.0, 8000.0) == pytest.approx(1000.0)


def test_decibel_conversions():
    # Amplitude: 0 dB -> mag = 1; -3 dB -> mag ~ 0.707; -20 dB -> mag = 0.1; -40 dB -> 0.01
    assert mag_to_db(1.0) == pytest.approx(0.0)
    assert db_to_mag(0.0) == pytest.approx(1.0)
    assert mag_to_db(1.0 / math.sqrt(2.0)) == pytest.approx(-3.0103, abs=1e-3)
    assert mag_to_db(0.1) == pytest.approx(-20.0)
    assert mag_to_db(0.01) == pytest.approx(-40.0)

    # Power: 0 dB -> power = 1; -3 dB -> power = 0.5; -20 dB -> power = 0.01
    assert power_to_db(1.0) == pytest.approx(0.0)
    assert power_to_db(0.5) == pytest.approx(-3.0103, abs=1e-3)
    assert power_to_db(0.01) == pytest.approx(-20.0)


def test_convolution_bounds():
    # Linear discrete: Lx = 4 (n: 3..6), Lh = 8 (n: 1..8) -> Ly = 11 (n: 4..14)
    n_ini, n_fin, Ly = linear_conv_bounds(3, 4, 1, 8)
    assert n_ini == 4
    assert n_fin == 14
    assert Ly == 11

    # Analog continuous: Tx = 1 (t: 0..1), Th = 2 (t: 0..2) -> Ty = 3 (t: 0..3)
    t_ini, t_fin, Ty = analog_conv_bounds(0.0, 1.0, 0.0, 2.0)
    assert t_ini == 0.0
    assert t_fin == 3.0
    assert Ty == 3.0


# ---------------------------------------------------------------------------
# Test 2: Core Signals & Slide Verifications
# ---------------------------------------------------------------------------

def test_rect_pulse_t_slide2():
    """Slide 2: x(t) = 3*Pi((t - 5)/10). Energy = 90 J, Px = 0."""
    sig = rect_pulse_t(A=3.0, t0=5.0, T=10.0, dt=0.01, t_start=0.0, t_end=10.0)
    # Energy = integral 3^2 dt over 10 s = 90
    assert sig.energy() == pytest.approx(90.0, rel=1e-2)
    assert sig.mean() == pytest.approx(3.0, rel=1e-2)


def test_pulse_p6_slide7():
    """Slide 7: x[n] = 3*p_6[n]. Energy = 54."""
    sig = pulse_pL(L=6, n0=0)
    scaled = sig.scale_amplitude(3.0)
    assert scaled.energy() == pytest.approx(54.0)
    assert scaled.mean() == pytest.approx(3.0)
    assert len(scaled) == 6


def test_ramp_slide8():
    """Slide 8: x[n] = 6n * p_6[n] for n = 0..5 -> [0, 6, 12, 18, 24, 30]. Energy = 1980."""
    axis = Axis(origin=0.0, step=1.0, count=6)
    values = tuple(float(6 * n) for n in range(6))
    sig = Signal(kind=SignalKind.DIGITAL, axis=axis, values=values)
    assert sig.values == (0.0, 6.0, 12.0, 18.0, 24.0, 30.0)
    assert sig.energy() == pytest.approx(1980.0)


def test_discrete_convolution_slide16_17():
    """Slide 16-17: x[n] = [3, 4, 5, 6] (n: 3..6), h[n] = [3, 4, 5, 6, 3, 4, 4, -2] (n: 1..8).

    y[n] = [9, 24, 46, 76, 82, 84, 79, 48, 36, 14, -12] on n in [4, 14].
    """
    axis_x = Axis(origin=3.0, step=1.0, count=4)
    sig_x = Signal(kind=SignalKind.DIGITAL, axis=axis_x, values=(3.0, 4.0, 5.0, 6.0))

    axis_h = Axis(origin=1.0, step=1.0, count=8)
    sig_h = Signal(
        kind=SignalKind.DIGITAL,
        axis=axis_h,
        values=(3.0, 4.0, 5.0, 6.0, 3.0, 4.0, 4.0, -2.0),
    )

    sig_y = sig_x.convolve(sig_h)

    assert sig_y.axis.origin == 4.0
    assert sig_y.axis.count == 11
    assert sig_y.axis.end == 14.0

    expected = (9.0, 24.0, 46.0, 76.0, 82.0, 84.0, 79.0, 48.0, 36.0, 14.0, -12.0)
    for got, exp in zip(sig_y.values, expected):
        assert got == pytest.approx(exp, abs=1e-9)


def test_pulse_with_negative_origin():
    """p_11[n+5] starts at n = -5, length = 11."""
    sig = pulse_pL(L=11, n0=-5)
    assert sig.axis.origin == -5.0
    assert sig.axis.end == 5.0
    assert len(sig) == 11
    # Check that it is centered at 0 and symmetric
    assert sig.is_even() is True


def test_triangle_autocorrelation_identity():
    """Continuous autoconvolution of Pi(t/T) * Pi(t/T) = T * Lambda(t/T)."""
    T = 1.0
    dt = 0.005
    # Pi on [-0.5, 0.5]
    p = rect_pulse_t(A=1.0, t0=0.0, T=T, dt=dt, t_start=-0.5, t_end=0.5)
    tri = p.convolve(p)
    # Peak at origin should be T = 1.0
    assert tri.value_at(0.0) == pytest.approx(1.0, abs=0.02)
    # Energy of Pi = 1.0, so r_p(0) = 1.0
    assert p.energy() == pytest.approx(1.0, rel=1e-2)


def test_correlate_and_schwarz_inequality():
    """Verify r_x(0) = Ex >= |r_x(t)| (Schwarz inequality)."""
    axis = Axis(origin=0.0, step=1.0, count=4)
    x = Signal(kind=SignalKind.DIGITAL, axis=axis, values=(1.0, 2.0, 3.0, 4.0))
    rx = x.correlate(x)

    # Ex = 1^2 + 2^2 + 3^2 + 4^2 = 1 + 4 + 9 + 16 = 30
    Ex = x.energy()
    assert Ex == pytest.approx(30.0)

    # Peak of rx must be at n = 0 and equal Ex
    val_at_0 = rx.value_at(0.0)
    assert val_at_0 == pytest.approx(Ex)

    # Schwarz inequality: rx[0] >= |rx[n]| for all n
    for v in rx.values:
        assert val_at_0 >= abs(v) - 1e-9


def test_signal_shift_and_reflect():
    """Verify shift and reflection (gir temporal)."""
    p = pulse_pL(L=5, n0=2)  # support [2, 6]
    shifted = p.shift(-2.0)   # support [0, 4]
    assert shifted.axis.origin == 0.0
    assert shifted.axis.end == 4.0

    reflected = p.reflect()   # support [-6, -2]
    assert reflected.axis.origin == -6.0
    assert reflected.axis.end == -2.0
