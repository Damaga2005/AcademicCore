"""Unit and acceptance tests for LTI systems, convolution regimes and inverse spectral reading.

Verifies exact theoretical results from UPC 230913 slides and exam papers:
- Topic 7: Inverse reading of two windowed sinusoids (Triangular, L=101, A1=10.22, A2=15.32)
- Control 2 (2020 & 2021): Inverse reading of periodic tones (A1=5, A2=3, Px=17 W)
- Echo FIR, Reverberator IIR, and Inverse Canceler cascade (impulse recovery delta[n])
- Property verification refuting non-linear, time-variant, non-causal and unstable systems
- Circular vs linear convolution with exact support and aliasing detection
"""

import math
import pytest

from academic_core.domain.signals.conv_view import (
    circular_convolve_discrete,
    exponential_step_regimes,
    linear_convolve_discrete,
)
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.library import (
    delta_n,
    exponential_n,
    pulse_pL,
)
from academic_core.domain.signals.lti import (
    EchoFIR,
    ReverberatorIIR,
    make_inverse_canceler,
    verify_discrete_system_properties,
)
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.spectral_model import dirichlet_kernel
from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.signals.windows import WindowKind, analyze_window


# ---------------------------------------------------------------------------
# Test 1: System Property Verification
# ---------------------------------------------------------------------------

def test_lti_property_verification_valid_lti():
    """Moving average filter is linear, time-invariant, causal, stable."""
    def moving_avg(x):
        out = []
        for i in range(len(x)):
            acc = sum(x[max(0, i - 4) : i + 1])
            out.append(acc / 5.0)
        return out

    report = verify_discrete_system_properties(moving_avg)
    assert report.is_linear is True
    assert report.is_time_invariant is True
    assert report.is_causal is True
    assert report.is_stable is True


def test_lti_property_verification_non_linear():
    """Non-linear system y[n] = x[n]^2 must fail linearity."""
    def square_sys(x):
        return [v ** 2 for v in x]

    report = verify_discrete_system_properties(square_sys)
    assert report.is_linear is False
    assert report.is_time_invariant is True


def test_lti_property_verification_time_variant():
    """Modulation system y[n] = x[n] * cos(0.25*pi*n) must fail time-invariance."""
    def mod_sys(x):
        return [v * math.cos(0.25 * math.pi * n) for n, v in enumerate(x)]

    report = verify_discrete_system_properties(mod_sys)
    assert report.is_linear is True
    assert report.is_time_invariant is False


def test_lti_property_verification_non_causal():
    """System y[n] = x[n + 1] depends on future, must fail causality."""
    def forward_sys(x):
        out = []
        for i in range(len(x)):
            out.append(x[i + 1] if i + 1 < len(x) else 0.0)
        return out

    report = verify_discrete_system_properties(forward_sys)
    assert report.is_causal is False


# ---------------------------------------------------------------------------
# Test 2: Echo FIR, Reverberator IIR and Inverse Canceler
# ---------------------------------------------------------------------------

def test_echo_fir_properties():
    """Echo FIR: y[n] = x[n] + 0.5 * x[n - 100]."""
    echo = EchoFIR(a=0.5, L=100)
    assert echo.is_stable is True
    # Magnitude of all 100 zeros is 0.5^(1/100)
    assert echo.zero_magnitude == pytest.approx(0.5 ** (1.0 / 100.0))
    # Frequency response magnitude squared at F=0: (1 + 0.5)^2 = 2.25 = 5/4 + 1
    assert echo.mag_squared(0.0) == pytest.approx(2.25)
    # At F = 0.5 / 100: 1 + 0.25 + cos(pi) = 1.25 - 1 = 0.25
    assert echo.mag_squared(0.5 / 100.0) == pytest.approx(0.25)


def test_reverberator_and_inverse_canceler_cascade():
    """Reverberator followed by inverse canceler cancels echo perfectly (h_total = delta[n])."""
    a = 0.5
    L = 10
    reverb = ReverberatorIIR(a=a, L=L)
    canceler, is_stable = make_inverse_canceler(a=a, L=L)
    assert is_stable is True

    # Impulse input
    x = [1.0] + [0.0] * 50
    # Reverberate
    y = reverb.process(x)
    # Cancel
    z = canceler.process(y)

    # Output z must match input x exactly (z[0] = 1, all others 0)
    assert z[0] == pytest.approx(1.0, abs=1e-12)
    for v in z[1:]:
        assert abs(v) < 1e-12


# ---------------------------------------------------------------------------
# Test 3: Convolution Regimes (Slide 14 & 15)
# ---------------------------------------------------------------------------

def test_exponential_step_regimes_slide14():
    """Exact formulas for y[n] = (0.7^n * u[n]) * (1/6 * p_6[n]).

    Transient: 0 <= n <= 5: y[n] = (1 - 0.7^{n+1}) / (6 * (1 - 0.7)) = 0.56 * (1 - 0.7^{n+1})
    Permanent: n >= 6: y[n] = 2.92 * 0.7^n
    """
    a = 0.7
    L = 6
    vals, regimes = exponential_step_regimes(a=a, L=L, count=15)
    # Check transient at n = 0: (1 - 0.7) / (1 - 0.7) = 1.0 (before 1/6 factor)
    assert vals[0] == pytest.approx(1.0)
    # Check at n = 1: 1 + 0.7 = 1.7
    assert vals[1] == pytest.approx(1.7)
    # Check at n = 5 (last transient point): 1 + 0.7 + ... + 0.7^5
    expected_5 = sum(0.7 ** k for k in range(6))
    assert vals[5] == pytest.approx(expected_5)
    # Check at n = 6 (first permanent point): 0.7 * expected_5
    assert vals[6] == pytest.approx(expected_5 * 0.7)


def test_circular_convolution_overlap_detection():
    """Circular convolution with N >= Lx + Lh - 1 matches linear; N < Lx + Lh - 1 aliases."""
    x = [1.0, 2.0, 3.0]
    h = [4.0, 5.0]
    # Linear conv: [4, 13, 22, 15], length = 3 + 2 - 1 = 4

    # With N = 4: no aliasing
    res_clean = circular_convolve_discrete(x, h, N=4)
    assert res_clean.has_aliasing is False
    assert res_clean.circular_values == pytest.approx([4.0, 13.0, 22.0, 15.0])

    # With N = 3: aliasing! The 4th sample (15) wraps into the 1st (4 + 15 = 19)
    res_aliased = circular_convolve_discrete(x, h, N=3)
    assert res_aliased.has_aliasing is True
    assert res_aliased.aliased_samples_count == 1
    assert res_aliased.circular_values == pytest.approx([19.0, 13.0, 22.0])


# ---------------------------------------------------------------------------
# Test 4: Inverse Spectral Reading (Topic 7 and Exams)
# ---------------------------------------------------------------------------

def test_inverse_spectral_reading_topic7_solved_example():
    """Topic 7 (pp. 7-8): Two sinusoids with fm = 10 kHz.

    Given:
    - Main peaks at F1 = 0.20 (|X| = 255.7) and F2 = 0.35 (|X| = 383)
    - Sidelobe at F = 0.3781 (|X| = 18.27)
    - Null at F = 0.22 (Delta_F = 0.02)
    With N = 10000:
    - k1 = 2000, k2 = 3500
    - k_sec = 3781 (|X| = 18.27)
    - k_null = 2200
    Deductions:
    - Window = TRIANGULAR (ratio = 20*log10(383/18.27) = 26.4 dB)
    - M = 1 / 0.02 = 50 -> L = 101
    - f1 = 2000 Hz, f2 = 3500 Hz
    - A1 = 2 * 255.7 / 50 = 10.228, A2 = 2 * 383 / 50 = 15.32
    """
    N = 10000
    peaks = [(2000, 255.7), (3500, 383.0)]
    sidelobes = [(3781, 18.27)]
    nulls = [2200]
    fm = 10000.0

    result = solve_inverse_spectrum(
        N=N,
        peaks=peaks,
        nulls=nulls,
        sidelobes=sidelobes,
        fm=fm,
    )

    assert result.window_kind == WindowKind.TRIANGULAR
    assert result.L == 101

    # Tone 1
    assert result.tones[0].f_hz == pytest.approx(2000.0)
    assert result.tones[0].amplitude == pytest.approx(10.228, abs=0.01)

    # Tone 2
    assert result.tones[1].f_hz == pytest.approx(3500.0)
    assert result.tones[1].amplitude == pytest.approx(15.32, abs=0.01)


def test_inverse_spectral_reading_control2_2020():
    """Control 2 (2020 & 2021): Periodic tones with triangular window.

    N = 2000, peaks at k=400 (|X|=125), k=600 (|X|=75), null at k=680.
    With fm = 500 Hz:
    - Window: Triangular
    - L = 99 (or 101) with M = 50
    - f1 = 100 Hz, f2 = 150 Hz
    - A1 = 2 * 125 / 50 = 5.0, A2 = 2 * 75 / 50 = 3.0
    - Px = 5^2 / 2 + 3^2 / 2 = 12.5 + 4.5 = 17 W
    """
    N = 2000
    peaks = [(400, 125.0), (600, 75.0)]
    nulls = [680]
    fm = 500.0

    result = solve_inverse_spectrum(
        N=N,
        peaks=peaks,
        nulls=nulls,
        fm=fm,
        window_hint=WindowKind.TRIANGULAR,
        L_hint=101,
    )

    assert result.tones[0].f_hz == pytest.approx(100.0)
    assert result.tones[1].f_hz == pytest.approx(150.0)
    assert result.tones[0].amplitude == pytest.approx(5.0)
    assert result.tones[1].amplitude == pytest.approx(3.0)
    assert result.average_power == pytest.approx(17.0)


# --- null_order (enunciados del tipo "el n-esimo cero cae en k=...") -------------
# Oraculo independiente: numpy.fft de un tono enventanado rectangular de L
# muestras; se localiza el n-esimo cero real del lobulo y se comprueba que el
# lector recupera L. El nulo k0 +- n*N/L es exacto para la ventana rectangular.

def test_null_order_recovers_L_from_nth_numpy_null():
    import numpy as np
    from academic_core.domain.signals.spectral_read import solve_inverse_spectrum

    N, L, k0 = 1000, 50, 300
    for order in (1, 2, 3, 5):
        x = np.zeros(N)
        n = np.arange(L)
        x[:L] = np.cos(2 * np.pi * k0 * n / N)
        X = np.abs(np.fft.fft(x))
        knull = k0 + order * N // L
        assert X[knull] < 1e-9 * X[k0]  # cero real (oraculo)
        inv = solve_inverse_spectrum(N=N, peaks=[(k0, float(X[k0]))], nulls=[knull], null_order=order)
        assert inv.L == L
        lo, hi = inv.L_interval
        assert lo <= L <= hi


def test_null_order_misread_changes_L_and_invalid_rejected():
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.spectral_read import solve_inverse_spectrum

    # sin null_order, el mismo cero se interpreta como primero: L 5 veces menor
    a = solve_inverse_spectrum(N=10000, peaks=[(500, 300.0)], nulls=[0])
    b = solve_inverse_spectrum(N=10000, peaks=[(500, 300.0)], nulls=[0], null_order=5)
    assert a.L == 20 and b.L == 100
    for bad in (0, -1, 2.5):
        with pytest.raises(SignalsError):
            solve_inverse_spectrum(N=10000, peaks=[(500, 300.0)], nulls=[0], null_order=bad)
