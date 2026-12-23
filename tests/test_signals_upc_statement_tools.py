"""Property tests for the engine pieces added to solve UPC statements from their text.

Oracles: closed-form Fourier coefficients of the triangle wave (8/(pi^2 k^2) for
odd k), an independent sinc evaluation of H(f) for Pi(t/Tr)cos(2 pi fh t),
numpy.correlate for the DFT-flip correlation, and direct band-edge reasoning.
"""

import math

import numpy as np
import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.harmonic_selection import modulated_rect_harmonic_selector
from academic_core.domain.signals.library import modulated_rect_t, triangle_wave_t
from academic_core.domain.signals.matched import correlate_via_dft_flip, delay_estimation_plan
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.modulation import (
    FDMChannel,
    fdm_total_bandwidth_hz,
    sampled_spectrum_period_hz,
)
from academic_core.domain.signals.sampling import max_input_bandwidth_after_product_hz
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.transfer_function import FourierSeriesAnalyzer


@pytest.mark.parametrize("A,T0", [(1.0, 0.1), (2.5, 1.0), (0.3, 4.0)])
def test_triangle_wave_coefficients_match_closed_form(A, T0):
    x = triangle_wave_t(A=A, T0=T0, dt=T0 / 20000.0)
    assert x.values[0] == pytest.approx(A)
    assert min(x.values) == pytest.approx(-A, abs=1e-3 * A)
    c = dict(FourierSeriesAnalyzer(T0=T0).analyze_signal(x, max_harmonic_K=7).c_k)
    for k in range(0, 8):
        expected = 0.0 if k % 2 == 0 else A * 8.0 / (math.pi ** 2 * k ** 2) / 2.0
        assert c[k].real == pytest.approx(expected, abs=1e-6 * max(1.0, A))
        assert abs(c[k].imag) < 1e-6 * max(1.0, A)


def test_triangle_wave_invalid():
    with pytest.raises(SignalsError):
        triangle_wave_t(T0=0.0)
    with pytest.raises(SignalsError):
        triangle_wave_t(duration=-1.0)


def _H(Tr, fh, f):
    def sinc(u):
        return 1.0 if u == 0 else math.sin(math.pi * u) / (math.pi * u)
    return Tr / 2.0 * (sinc(Tr * (f - fh)) + sinc(Tr * (f + fh)))


@pytest.mark.parametrize("present,keep", [
    ([10.0, 30.0, 50.0, 70.0, 90.0], 10.0),     # odd harmonics, keep fundamental
    ([5.0, 10.0, 15.0, 20.0], 10.0),            # all harmonics, keep the 2nd
    ([3.0, 9.0, 15.0], 9.0),
    ([10.0, 25.0], 10.0),                       # needs the f + keep distances (gcd 5, not 15)
])
def test_harmonic_selector_nulls_other_lines_and_keeps_target(present, keep):
    d = modulated_rect_harmonic_selector(present, keep)
    assert d.fh_hz == pytest.approx(keep)
    for f in present:
        val = _H(d.Tr_s, d.fh_hz, f)
        if abs(f - keep) < 1e-9:
            assert val == pytest.approx(d.gain_at_kept) and abs(val) > 1e-6
        else:
            assert abs(val) < 1e-12
    h = modulated_rect_t(T=d.Tr_s, f=d.fh_hz, dt=d.Tr_s / 4000.0)
    for f in present:
        assert abs(h.fourier_transform_at_hz(f)) == pytest.approx(abs(_H(d.Tr_s, d.fh_hz, f)), abs=1e-7)


def test_harmonic_selector_invalid():
    with pytest.raises(SignalsError):
        modulated_rect_harmonic_selector([10.0, 30.0], 20.0)  # keep not present
    with pytest.raises(SignalsError):
        modulated_rect_harmonic_selector([10.0, -30.0], 10.0)
    with pytest.raises(SignalsError):
        modulated_rect_harmonic_selector([10.0], 0.0)


def test_max_input_bandwidth_after_product():
    assert max_input_bandwidth_after_product_hz(8000.0, 10.0) == pytest.approx(3990.0)
    assert max_input_bandwidth_after_product_hz(100.0, 0.0) == pytest.approx(50.0)
    with pytest.raises(SignalsError):
        max_input_bandwidth_after_product_hz(100.0, 60.0)
    with pytest.raises(SignalsError):
        max_input_bandwidth_after_product_hz(-1.0, 1.0)


def test_fdm_total_bandwidth_and_spectrum_period():
    ch = [FDMChannel("a", 1000.0, 0.0), FDMChannel("b", 2000.0, 3000.0), FDMChannel("c", 500.0, 1200.0)]
    assert fdm_total_bandwidth_hz(ch) == pytest.approx(5000.0)
    assert fdm_total_bandwidth_hz([FDMChannel("a", 700.0, 0.0)]) == pytest.approx(700.0)
    with pytest.raises(SignalsError):
        fdm_total_bandwidth_hz([])
    with pytest.raises(SignalsError):
        fdm_total_bandwidth_hz([FDMChannel("a", -1.0, 0.0)])
    assert sampled_spectrum_period_hz(10000.0) == 10000.0
    with pytest.raises(SignalsError):
        sampled_spectrum_period_hz(0.0)


@pytest.mark.parametrize("lx,ly,delay,alpha", [(20, 45, 12, 0.7), (7, 7, 0, 1.0), (16, 60, 31, -0.4)])
def test_correlate_via_dft_flip_matches_numpy_linear_correlation(lx, ly, delay, alpha):
    rng = np.random.default_rng(lx * 100 + ly)
    x = rng.normal(size=lx)
    y = np.zeros(ly)
    seg = alpha * x[: max(0, min(lx, ly - delay))]
    y[delay:delay + len(seg)] = seg
    N = lx + ly - 1
    res = correlate_via_dft_flip(list(x), list(y), N)
    assert res.circular_equals_linear is True
    full = np.correlate(y, x, mode="full")  # lags -(lx-1)..(ly-1)
    for m in range(ly):
        assert res.z[m] == pytest.approx(full[m + lx - 1], abs=1e-9)
    if alpha != 0 and delay + lx <= ly:
        assert res.peak_index == delay
    short = correlate_via_dft_flip(list(x), list(y), max(lx, ly))
    assert short.circular_equals_linear is (max(lx, ly) >= N)


def test_correlate_via_dft_flip_invalid_and_plan_index():
    with pytest.raises(SignalsError):
        correlate_via_dft_flip([1.0, 2.0], [1.0], 1)
    with pytest.raises(SignalsError):
        correlate_via_dft_flip([], [1.0], 4)
    plan = delay_estimation_plan(1.0, 1.0, 1000.0)
    assert plan.delay_from_peak_index(500) == pytest.approx(0.25)
    with pytest.raises(SignalsError):
        plan.delay_from_peak_index(-1)


def test_positive_frequency_peak_ignores_mirror_and_prefers_low_k():
    n = np.arange(64)
    x = np.cos(2 * np.pi * 5 * n / 64) + 0.2 * np.cos(2 * np.pi * 20 * n / 64)
    s = Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, 64, "samples"), values=tuple(x), fm=64.0)
    k, mag = compute_spectrum(s, N=64).positive_frequency_peak()
    assert k == 5 and mag == pytest.approx(32.0)
    y = np.cos(2 * np.pi * 50 * n / 64)  # alias: line at k=14 and its mirror 50
    s2 = Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, 64, "samples"), values=tuple(y), fm=64.0)
    assert compute_spectrum(s2, N=64).positive_frequency_peak()[0] == 14
    tie = np.cos(2 * np.pi * 5 * n / 64) + np.cos(2 * np.pi * 20 * n / 64)
    s3 = Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, 64, "samples"), values=tuple(tie), fm=64.0)
    assert compute_spectrum(s3, N=64).positive_frequency_peak()[0] == 5


# --- correlation onset, window length from a line, time unit ----------------------

def test_delay_from_correlation_onset_matches_numpy_support():
    from academic_core.domain.signals.library import exponential_t, rect_pulse_t
    from academic_core.domain.signals.matched import delay_from_correlation_onset
    dt = 0.5
    x = rect_pulse_t(A=1.0, t0=25.0, T=100.0, dt=dt)
    h = exponential_t(A=1.0, tau=10.0, dt=dt, t_start=0.0, t_end=200.0)
    for T in (0.0, 37.5, 250.0):
        # independent oracle: build y = (x*h)(t-T) with numpy and read where r_yx starts
        xv = np.array(x.values)
        hv = np.array(h.values)
        z = np.convolve(xv, hv) * dt
        z0 = x.axis.origin + h.axis.origin + T
        ryx = np.correlate(z, xv, mode="full") * dt
        lag0 = z0 - (x.axis.origin + (len(xv) - 1) * dt)
        nz = np.nonzero(np.abs(ryx) > 1e-9 * np.abs(ryx).max())[0]
        onset = lag0 + nz[0] * dt
        r = delay_from_correlation_onset(onset, x, h)
        assert r.delay_s == pytest.approx(T, abs=1e-9)
        assert r.effective_end_s == pytest.approx(T + 100.0 + h.first_time_below(0.01), abs=1e-9)
    # channel response that starts late (support from t = 5 s): the onset moves by 5 s
    from academic_core.domain.signals.model import Axis as _Ax, Signal as _Sig, SignalKind as _K
    hl = _Sig(kind=_K.ANALOG_MODEL, axis=_Ax(0.0, dt, 401, "s"),
              values=tuple(0.0 if i * dt < 5.0 else math.exp(-(i * dt - 5.0) / 10.0) for i in range(401)), fm=1 / dt)
    r = delay_from_correlation_onset(150.0 + 5.0, x, hl)
    assert r.delay_s == pytest.approx(250.0, abs=1e-9)
    with pytest.raises(SignalsError):
        delay_from_correlation_onset(math.nan, x, h)


def test_rect_window_length_from_line_on_bin_aligned_tone():
    from academic_core.domain.signals.spectral_read import rect_window_length_from_line, window_duration_s
    N, L = 256, 64
    n = np.arange(L)
    for amp in (1.0, 3.0):
        x = amp * np.cos(2 * np.pi * 16 * n / N)  # c = amp/2 at k = 16 (bin aligned, 4 periods)
        X = np.abs(np.fft.fft(x, N))
        assert rect_window_length_from_line(X[16], amp / 2.0) == L
        assert rect_window_length_from_line(np.abs(np.sum(x + 2.0)), 2.0) == L  # DC line
    assert window_duration_s(201, 1200.0) == pytest.approx(200.0 / 1200.0)
    assert window_duration_s(1, 10.0) == 0.0
    for bad in ((0.0, 1.0), (1.0, 0.0), (math.inf, 1.0)):
        with pytest.raises(SignalsError):
            rect_window_length_from_line(*bad)
    with pytest.raises(SignalsError):
        window_duration_s(0, 10.0)
    with pytest.raises(SignalsError):
        window_duration_s(5, -1.0)


def test_time_unit_from_fundamental():
    from academic_core.domain.signals.periodicity import time_unit_from_fundamental
    assert time_unit_from_fundamental(60.8, 3.0) == pytest.approx(1.0 / 182.4)
    assert time_unit_from_fundamental(10.0, 1.0) == pytest.approx(0.1)
    with pytest.raises(SignalsError):
        time_unit_from_fundamental(0.0, 3.0)
    with pytest.raises(SignalsError):
        time_unit_from_fundamental(10.0, -1.0)


# --- fourier_series_identities (oráculos independientes) -------------------

def test_shift_symmetry_matches_numeric_coefficients_of_random_signals():
    import cmath, random
    from fractions import Fraction
    from academic_core.domain.signals.fourier_series_identities import harmonics_from_shift_symmetry
    rng = random.Random(7)
    for s, sign in [(Fraction(1, 2), -1), (Fraction(1, 2), 1), (Fraction(1, 3), 1), (Fraction(1, 4), -1), (Fraction(2, 5), 1)]:
        rule = harmonics_from_shift_symmetry(s, sign)
        M = 120  # muestras por periodo; multiplo de los denominadores
        shift = int(s * M)
        # construir x con la simetria: x[n - shift] = sign x[n] (proyeccion de una senal aleatoria)
        base = [rng.uniform(-1, 1) for _ in range(M)]
        q = s.denominator
        reps = q if sign == 1 else 2 * q
        x = [sum((sign ** j) * base[(n - j * shift) % M] for j in range(reps)) / reps for n in range(M)]
        for n in range(M):
            assert x[(n - shift) % M] == pytest.approx(sign * x[n], abs=1e-12)
        for k in range(12):
            ak = sum(x[n] * cmath.exp(-2j * cmath.pi * k * n / M) for n in range(M)) / M
            if rule.forced_zero(k):
                assert abs(ak) < 1e-12
            else:
                assert abs(ak) > 1e-6  # genérica: los no forzados no se anulan


def test_shift_symmetry_rejects_bad_sign():
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.fourier_series_identities import harmonics_from_shift_symmetry
    with pytest.raises(SignalsError):
        harmonics_from_shift_symmetry(0.5, 0)


def test_parseval_series_sum_known_series_and_fail_closed():
    import math
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.fourier_series_identities import parseval_series_sum
    # onda triangular par: a_k^2 ∝ 1/k^4 solo en impares -> no proporcional en k=0: debe cerrarse
    # diente de sierra x=t en (-pi,pi): |a_k|^2 = 1/k^2 (k!=0), a_0 = 0 -> term(0)=0 rechazado
    with pytest.raises(SignalsError):
        parseval_series_sum(lambda t: t, 2 * math.pi, lambda k: 0.0 if k == 0 else 1 / k**2, t_start=-math.pi)
    # x = e^{at} en (-pi,pi), a=2: sum 1/(a^2+k^2) = (pi/a) coth(pi a)  (identidad de Mittag-Leffler)
    a = 2.0
    r = parseval_series_sum(lambda t: math.exp(a * t), 2 * math.pi, lambda k: 1 / (a * a + k * k), t_start=-math.pi)
    assert r.value == pytest.approx(math.pi / (a * math.tanh(math.pi * a)), rel=1e-6)
    # proporcionalidad falsa -> NOT_FOUND
    with pytest.raises(SignalsError):
        parseval_series_sum(math.exp, 2 * math.pi, lambda k: 1 / (1 + k**4), t_start=-math.pi)


def test_fdm_guard_bands_independent_intervals():
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.modulation import FDMChannel, fdm_guard_bands_hz
    ch = [FDMChannel("c", 3.0, 20.0), FDMChannel("a", 2.0, 0.0), FDMChannel("b", 1.0, 8.0)]
    # bandas [0,2], [7,9], [17,23] -> huecos 5 y 8 (orden por portadora, no por lista)
    assert fdm_guard_bands_hz(ch) == pytest.approx([5.0, 8.0])
    assert fdm_guard_bands_hz([FDMChannel("x", 2.0, 10.0), FDMChannel("y", 2.0, 13.0)]) == pytest.approx([-1.0])
    with pytest.raises(SignalsError):
        fdm_guard_bands_hz([FDMChannel("x", 2.0, 10.0)])


# --- ecuaciones diferenciales en TransferFunctionS -----------------------------

def test_ode_transfer_function_and_response_vs_scipy():
    import math
    import numpy as np
    from scipy import signal as sps
    from academic_core.domain.signals.transfer_function import TransferFunctionS
    # y'' + 3y' + 2y = x' + 5x ; entrada e^{-3t}u(t)
    h = TransferFunctionS.from_differential_equation([1.0, 3.0, 2.0], [1.0, 5.0])
    for s in (0.3 + 1j, -0.2 + 2j, 4.0):
        assert h.evaluate_s(s) == pytest.approx((s + 5) / (s * s + 3 * s + 2))
    y = h.response_to(TransferFunctionS.from_exponential_impulse(1.0, 1.0 / 3.0))
    t = np.linspace(0.0, 6.0, 6001)
    _, yo, _ = sps.lsim(([1.0, 5.0], [1.0, 3.0, 2.0]), np.exp(-3 * t), t)
    for i in (500, 1500, 3000, 6000):
        assert y.inverse_laplace_at(float(t[i])) == pytest.approx(yo[i], abs=2e-3)
    with pytest.raises(Exception):
        TransferFunctionS.from_differential_equation([0.0], [1.0])
    assert math.isfinite(y.inverse_laplace_at(1.0))


def test_as_differential_equation_integer_scaling():
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.transfer_function import TransferFunctionS
    assert TransferFunctionS(num=[0.5, -0.25], den=[1.5, 0.75]).as_differential_equation() == ([6, 3], [2, -1])
    assert TransferFunctionS(num=[3.0], den=[-2.0, 4.0]).as_differential_equation() == ([2, -4], [-3])  # principal positivo
    with pytest.raises(SignalsError):
        TransferFunctionS(num=[2 ** 0.5], den=[1.0, 1.0]).as_differential_equation(max_denominator=1000)


def test_as_differential_equation_random_rationals_coprime_and_proportional():
    import random
    from fractions import Fraction
    from math import gcd
    from functools import reduce
    from academic_core.domain.signals.transfer_function import TransferFunctionS
    rng = random.Random(3)
    for _ in range(200):
        den = [Fraction(rng.choice([-1, 1]) * rng.randint(1, 30), rng.randint(1, 12)) for _ in range(rng.randint(1, 4))]
        num = [Fraction(rng.randint(-30, 30), rng.randint(1, 12)) for _ in range(rng.randint(1, len(den)))]
        y, x = TransferFunctionS(num=[float(c) for c in num], den=[float(c) for c in den]).as_differential_equation()
        assert y[0] > 0
        assert reduce(gcd, [abs(v) for v in y + x]) == 1
        r = Fraction(y[0]) / den[0]
        assert [Fraction(v) for v in y] == [c * r for c in den]
        assert [Fraction(v) for v in x] == [c * r for c in num]


def test_sample_rect_train_vs_direct_evaluation_and_edges():
    import random
    from fractions import Fraction as Fr
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.sampling import sample_rect_train
    rng = random.Random(11)
    for _ in range(300):
        N = rng.randint(2, 40)
        h = Fr(rng.randint(1, 7), rng.randint(1, 7))
        P = N * h
        w = Fr(rng.randint(1, 4 * N), 4) * h / 1
        if w > P:
            w = P / 2
        s = Fr(rng.randint(-50, 50), rng.randint(1, 9))
        for closed in (True, False):
            r = sample_rect_train(s, w, P, h, closed=closed)
            assert r.period_samples == N
            ref = []
            for n in range(N):
                t = n * h
                # distance to the pulse start, mapped into [0, P): independent formula
                k = (t - s) / P
                d = t - s - P * (k.numerator // k.denominator)
                if (closed and 0 <= d <= w) or (not closed and 0 < d < w):
                    ref.append(n)
            assert r.ones == tuple(ref)
    # edges: closed counts both ends, open none
    assert sample_rect_train(0, 1, 4, Fr(1, 4)).ones == (0, 1, 2, 3, 4)
    assert sample_rect_train(0, 1, 4, Fr(1, 4), closed=False).ones == (1, 2, 3)
    assert sample_rect_train(Fr(-1, 2), 1, 4, Fr(1, 4)).as_pulse is not None
    with pytest.raises(SignalsError):
        sample_rect_train(Fr(-1, 2), 1, 4, Fr(1, 4)).as_pulse()  # wraps: not one block in 0..N-1
    with pytest.raises(SignalsError):
        sample_rect_train(0, 1, 4, Fr(3, 10))  # 4 / 0.3 not an integer
    with pytest.raises(SignalsError):
        sample_rect_train(0, 5, 4, 1)  # width > period


def test_triangular_length_convention_vs_numpy_window():
    """Oracle: w = p_M * p_M / M built with numpy (2M-1 nonzero samples),
    tones windowed and FFT'd here; the engine reads M from the 2nd zero and
    reports L in both conventions with the same amplitudes."""
    import numpy as np

    from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
    from academic_core.domain.signals.windows import WindowKind

    N, M = 1000, 25
    w = np.convolve(np.ones(M), np.ones(M)) / M
    assert len(w) == 2 * M - 1 and w.sum() == pytest.approx(M)
    n = np.arange(len(w))
    x = (4.0 * np.cos(2 * np.pi * 100 / N * n) + 2.0 * np.cos(2 * np.pi * 300 / N * n)) * w
    X = np.abs(np.fft.fft(x, N))
    k0 = 300 + 2 * N // M  # 2nd zero to the right of k=300
    assert X[k0] < 1e-9 and X[300 + N // M] < 1e-9
    peaks = [(100, float(X[100])), (300, float(X[300]))]
    for off, L in ((-1, 2 * M - 1), (1, 2 * M + 1)):
        r = solve_inverse_spectrum(N=N, peaks=peaks, nulls=[k0], null_order=2,
                                   window_hint=WindowKind.TRIANGULAR, triangular_length_offset=off)
        assert r.L == L and r.L_interval == (L, L)
        assert [t.amplitude for t in r.tones] == pytest.approx([4.0, 2.0], rel=1e-9)
    with pytest.raises(SignalsError):
        solve_inverse_spectrum(N=N, peaks=peaks, nulls=[k0], null_order=2,
                               window_hint=WindowKind.TRIANGULAR, triangular_length_offset=0)


def test_frequency_code_capacity_vs_brute_force():
    """Oracle: enumerate i*step and keep those with 2*f <= fm (no aliasing)."""
    from fractions import Fraction

    from academic_core.domain.signals.sampling import frequency_code_capacity

    for fm, step, per, first in [(1e6, 0.1e6, 2, 0), (1e6, 0.3e6, 1, 1), (48000, 1000, 3, 2),
                                 (1e6, 0.15e6, 2, 0), ("999999", "100000", 2, 0), (8000, 4000, 1, 0)]:
        F, S = Fraction(str(fm)), Fraction(str(step))
        ok = [i for i in range(first, 10000) if 2 * i * S <= F]
        cap = frequency_code_capacity(fm, step, per, first)
        assert cap.max_index == max(ok) and cap.levels == len(ok) and cap.codes == per * len(ok)
    for bad in [dict(fm_hz=0, step_hz=1), dict(fm_hz=1, step_hz=-1), dict(fm_hz=10, step_hz=1, codes_per_index=0),
                dict(fm_hz=10, step_hz=1, first_index=-1), dict(fm_hz=10, step_hz=1, codes_per_index=1.5),
                dict(fm_hz=10, step_hz=4, first_index=2)]:
        with pytest.raises(SignalsError):
            frequency_code_capacity(**bad)
