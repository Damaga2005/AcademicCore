"""Engine helpers added by SIG-GAP-03 so that the SignalsLab tabs delegate.

Each helper replaces arithmetic that used to live in a UI tab. The oracles
here are independent of the engine code path: NumPy/SciPy reference
computations, closed-form identities written out in the test, or physical
limits (Parseval with K -> large). They validate the named cases only.
"""
from __future__ import annotations

import math
import random

import numpy as np
import pytest
from scipy.special import erfc

from academic_core.application.signals_service import SignalsService as S
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer, WaveformPreset
from academic_core.domain.signals.library import Tone, evaluate_tones, sample_tones
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.quantize import uniform_quantize, uniform_quantizer_parameters
from academic_core.domain.signals.trs_digital import (
    ModulationKind,
    ber_square_qam,
    bits_per_symbol_by_name,
    compute_ber,
    es_n0_db_from_eb_n0,
    theoretical_ber_by_name,
)


def _q(x):
    return 0.5 * erfc(x / math.sqrt(2.0))


def _digital(vals, fm=1000.0):
    return Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0 / fm, count=len(vals), unit="s"),
                  values=tuple(float(v) for v in vals), fm=fm)


# ---- BER of square M-QAM -------------------------------------------------

@pytest.mark.parametrize("M", [4, 16, 64, 256, 1024])
@pytest.mark.parametrize("ebn0", [-2.0, 0.0, 6.0, 10.0, 14.0, 20.0])
def test_ber_square_qam_matches_scipy_closed_form(M, ebn0):
    k = int(math.log2(M))
    lin = 10 ** (ebn0 / 10)
    side, bits = math.isqrt(M), k // 2  # exact Gray BER, Cho and Yoon 2002 (2026-12-24: before, SER/k)
    expected = sum((-1) ** (i * 2 ** (n - 1) // side) * (2 ** (n - 1) - (2 * i * 2 ** (n - 1) + side) // (2 * side))
                   * 2 * _q((2 * i + 1) * math.sqrt(3 * k * lin / (M - 1)))
                   for n in range(1, bits + 1) for i in range(side - side // 2 ** n)) / side / bits
    # rel 1e-9: the engine's Q comes from the Decimal comms engine, the oracle from scipy erfc
    assert ber_square_qam(M, ebn0) == pytest.approx(expected, rel=1e-9, abs=1e-300)


@pytest.mark.parametrize("M,kind", [(16, ModulationKind.QAM16), (64, ModulationKind.QAM64)])
@pytest.mark.parametrize("ebn0", [0.0, 6.0, 10.0, 14.0])
def test_ber_square_qam_agrees_with_canonical_compute_ber(M, kind, ebn0):
    assert ber_square_qam(M, ebn0) == pytest.approx(compute_ber(kind, ebn0), rel=1e-12)


def test_ber_square_qam_is_monotone_and_bounded():
    vals = [ber_square_qam(256, e / 2) for e in range(-10, 50)]
    assert all(0.0 <= v <= 0.5 for v in vals)
    assert all(b < a for a, b in zip(vals, vals[1:]))


@pytest.mark.parametrize("M", [0, 1, 2, 3, 8, 32, 36, 16.5, -16, float("nan"), True, "16"])
def test_ber_square_qam_rejects_non_square_power_of_two(M):
    with pytest.raises(SignalsError):
        ber_square_qam(M, 10.0)


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_ber_square_qam_rejects_non_finite_snr(bad):
    with pytest.raises(SignalsError):
        ber_square_qam(16, bad)


def test_theoretical_ber_by_name_and_bits():
    assert theoretical_ber_by_name("256-QAM", 12.0) == pytest.approx(ber_square_qam(256, 12.0))
    assert theoretical_ber_by_name("BPSK", 8.0) == pytest.approx(_q(math.sqrt(2 * 10 ** 0.8)), rel=1e-9)
    assert theoretical_ber_by_name("16-APSK", 8.0) is None  # no closed form: no fudge factor
    assert [bits_per_symbol_by_name(n) for n in ("BPSK", "QPSK", "8-PSK", "16-QAM", "64-QAM", "256-QAM", "16-APSK", "BFSK")] == [1, 2, 3, 4, 6, 8, 4, 1]
    with pytest.raises(SignalsError):
        bits_per_symbol_by_name("1024-QAM")
    with pytest.raises(SignalsError):
        theoretical_ber_by_name("OOK", 3.0)


def test_es_n0_from_eb_n0():
    assert es_n0_db_from_eb_n0(10.0, 8) == pytest.approx(10.0 + 10 * np.log10(8), abs=1e-12)
    assert es_n0_db_from_eb_n0(-3.0, 1) == -3.0
    for k in (0, -1, 1.5):
        with pytest.raises(SignalsError):
            es_n0_db_from_eb_n0(10.0, k)
    with pytest.raises(SignalsError):
        es_n0_db_from_eb_n0(float("nan"), 2)


# ---- noise sigma ---------------------------------------------------------

@pytest.mark.parametrize("A,snr", [(1.0, 20.0), (2.5, -10.0), (-0.3, 3.0), (1.0, 0.0)])
def test_noise_sigma_reproduces_snr(A, snr):
    sigma = S.noise_sigma_for_snr_db(A, snr)
    assert 10 * np.log10(A * A / sigma ** 2) == pytest.approx(snr, abs=1e-10)


@pytest.mark.parametrize("A,snr", [(0.0, 10.0), (float("inf"), 1.0), (1.0, float("nan"))])
def test_noise_sigma_rejects_invalid(A, snr):
    with pytest.raises(SignalsError):
        S.noise_sigma_for_snr_db(A, snr)


# ---- tones ---------------------------------------------------------------

def test_evaluate_tones_matches_numpy_at_real_indices():
    tones = [Tone(1.0, 440.0), Tone(0.5, 3100.0, phase=0.3), Tone(0.7, 90.0, waveform="sin")]
    rng = random.Random(3)
    ns = [rng.uniform(-40, 40) for _ in range(200)]
    n = np.array(ns)
    ref = (np.cos(2 * np.pi * 440 * n / 8000) + 0.5 * np.cos(2 * np.pi * 3100 * n / 8000 + 0.3)
           + 0.7 * np.sin(2 * np.pi * 90 * n / 8000))
    assert np.allclose(evaluate_tones(tones, 8000.0, ns), ref, atol=1e-12)


def test_evaluate_tones_equals_sample_tones_on_integers_and_accepts_generators():
    tones = [Tone(1.0, 700.0), Tone(0.5, 1300.0, n_start=5, n_end=12)]
    x = sample_tones(tones, 4000.0, 20).values
    assert evaluate_tones((t for t in tones), 4000.0, range(20)) == pytest.approx(list(x), abs=1e-12)
    # gating: before n_start only the first tone is present
    assert evaluate_tones(tones, 4000.0, [2.5])[0] == pytest.approx(math.cos(2 * math.pi * 700 * 2.5 / 4000))


@pytest.mark.parametrize("ns", [[], [float("nan")], [float("inf")]])
def test_evaluate_tones_rejects_bad_indices(ns):
    with pytest.raises(SignalsError):
        evaluate_tones([Tone(1.0, 1.0)], 10.0, ns)


def test_evaluate_tones_rejects_bad_tones_and_rate():
    with pytest.raises(SignalsError):
        evaluate_tones([], 10.0, [0.0])
    with pytest.raises(SignalsError):
        evaluate_tones([Tone(1.0, 1.0)], 0.0, [0.0])


# ---- FIR magnitude, quantizer, correlation, MSE, reconstruction, Parseval --

def test_fir_magnitude_db_matches_numpy_fft_and_floors_zeros():
    b = [0.1, 0.25, 0.3, 0.25, 0.1]
    F = [k / 64 for k in range(33)]
    H = np.fft.rfft(b, 64)
    with np.errstate(divide="ignore"):
        ref = 20 * np.log10(np.abs(H))
    got = S.fir_magnitude_db(b, F, floor_db=-100.0)
    assert np.allclose(got, np.maximum(ref, -100.0), atol=1e-9)
    assert S.fir_magnitude_db([1.0, 1.0], [0.5])[0] == -100.0  # exact zero -> display floor


@pytest.mark.parametrize("B,vmax", [(1, 1.0), (8, 2.5), (16, 0.1)])
def test_quantizer_parameters_closed_form_and_consistency(B, vmax):
    p = uniform_quantizer_parameters(B, -vmax, vmax)
    assert p.num_levels == 2 ** B
    assert p.step_size_delta == pytest.approx(2 * vmax / 2 ** B)
    assert p.theoretical_noise_power == pytest.approx((2 * vmax / 2 ** B) ** 2 / 12)
    assert p.theoretical_sqnr_db == pytest.approx(6.02 * B + 1.76)
    q = uniform_quantize(_digital([0.0, 0.1, -0.2]), B, -vmax, vmax)
    assert (q.step_size_delta, q.theoretical_noise_power, q.theoretical_sqnr_db) == (
        p.step_size_delta, p.theoretical_noise_power, p.theoretical_sqnr_db)


@pytest.mark.parametrize("B,lo,hi", [(0, -1, 1), (33, -1, 1), (2.5, -1, 1), (4, 1, 1), (4, 1, -1), (4, -1, float("inf"))])
def test_quantizer_parameters_rejects_invalid(B, lo, hi):
    with pytest.raises(SignalsError):
        uniform_quantizer_parameters(B, lo, hi)


def test_cross_correlation_at_lags_matches_numpy():
    rng = random.Random(5)
    s = [rng.choice((-1.0, 1.0)) for _ in range(9)]
    rx = [0.0] * 7 + [0.65 * v for v in s] + [rng.gauss(0, 0.1) for _ in range(20)]
    lags = list(range(-12, len(rx) + 3))
    full = np.correlate(rx, s, mode="full")  # index j <-> lag j - (len(s) - 1)
    ref = [full[l + len(s) - 1] if 0 <= l + len(s) - 1 < len(full) else 0.0 for l in lags]
    got = S.cross_correlation_at_lags(_digital(rx), _digital(s), lags)
    assert np.allclose(got, ref, atol=1e-12)
    assert lags[int(np.argmax(got))] == 7
    with pytest.raises(SignalsError):
        S.cross_correlation_at_lags(_digital(rx), _digital(s), [0.5])


def test_steady_state_mse():
    e = [3.0] * 10 + [1.0, -2.0, 2.0]
    assert S.steady_state_mse(e, 3) == pytest.approx(3.0)
    assert S.steady_state_mse(e, 13) == pytest.approx(np.mean(np.square(e)))
    for tail in (0, 14, 2.5):
        with pytest.raises(SignalsError):
            S.steady_state_mse(e, tail)


def test_reconstruction_max_abs_error():
    assert S.reconstruction_max_abs_error([1.0, 2.0, 3.0], [1.0, 2.5, 2.0]) == pytest.approx(1.0)
    assert S.reconstruction_max_abs_error([1.0], [1.0]) == 0.0
    with pytest.raises(SignalsError):
        S.reconstruction_max_abs_error([1.0, 2.0], [1.0])
    with pytest.raises(SignalsError):
        S.reconstruction_max_abs_error([], [])


@pytest.mark.parametrize("preset,power,dc,coef", [
    # amplitude-1 waveforms: mean x^2 over a period, textbook a0 and |c_k|
    (WaveformPreset.SQUARE, 1.0, 0.0, lambda k: 4 / (math.pi * k) if k % 2 else 0.0),
    (WaveformPreset.TRIANGLE, 1.0 / 3.0, 0.0, lambda k: 8 / (math.pi * k) ** 2 if k % 2 else 0.0),
    (WaveformPreset.SAWTOOTH, 1.0 / 3.0, 0.0, lambda k: 2 / (math.pi * k)),
    (WaveformPreset.PULSE_TRAIN, 0.5, 0.5, lambda k: 2 / (math.pi * k) if k % 2 else 0.0),
    (WaveformPreset.HALF_WAVE_RECTIFIED, 0.25, 1 / math.pi,
     lambda k: 0.5 if k == 1 else (2 / (math.pi * (k * k - 1)) if k % 2 == 0 else 0.0)),
    (WaveformPreset.FULL_WAVE_RECTIFIED, 0.5, 2 / math.pi,
     lambda k: 4 / (math.pi * (k * k - 1)) if k % 2 == 0 else 0.0),
])
def test_partial_power_parseval(preset, power, dc, coef):
    a0, harm = FourierSeriesSynthesizer.get_preset_harmonics(preset, f0=50.0, max_harmonics_K=64, amplitude=1.0)
    got = S.fourier_partial_power(a0, harm)
    K = len(harm)
    assert got == pytest.approx(dc * dc + sum(0.5 * coef(k) ** 2 for k in range(1, K + 1)), rel=1e-12)
    # truncated Parseval stays below the time-domain power and approaches it
    assert got < power
    assert power - got < 1e-2


@pytest.mark.parametrize("preset", list(WaveformPreset))
def test_ideal_waveform_has_the_engine_fourier_coefficients(preset):
    """Regression (SIG-GAP-03): the Fourier tab drew its own 'ideal' sawtooth,
    triangle and rectified curves, inconsistent with the engine series. The
    oracle here is a NumPy Riemann projection of the ideal waveform onto
    cos/sin; tolerance 1e-3 covers the O(1/N) error at jump discontinuities
    with N = 20000 samples per period."""
    f0 = 50.0
    N = 20000
    t = np.arange(N) / (N * f0)
    x = np.array(S.fourier_ideal_waveform(preset, f0, t, 1.0))
    a0, harm = FourierSeriesSynthesizer.get_preset_harmonics(preset, f0=f0, max_harmonics_K=12, amplitude=1.0)
    assert x.mean() == pytest.approx(a0, abs=1e-3)
    for h in harm:
        ak = 2 * np.mean(x * np.cos(2 * np.pi * h.k * f0 * t))
        bk = 2 * np.mean(x * np.sin(2 * np.pi * h.k * f0 * t))
        assert ak == pytest.approx(h.a_k, abs=1e-3)
        assert bk == pytest.approx(h.b_k, abs=1e-3)


def test_ideal_waveform_spot_values_and_amplitude_scaling():
    f0 = 10.0
    T = 1 / f0
    pts = [0.1 * T, 0.25 * T, 0.6 * T, 0.9 * T, 1.25 * T]
    assert S.fourier_ideal_waveform(WaveformPreset.SAWTOOTH, f0, pts, 2.0) == pytest.approx([0.4, 1.0, -1.6, -0.4, 1.0])
    assert S.fourier_ideal_waveform(WaveformPreset.TRIANGLE, f0, pts) == pytest.approx([0.4, 1.0, -0.4, -0.4, 1.0])
    assert S.fourier_ideal_waveform(WaveformPreset.HALF_WAVE_RECTIFIED, f0, [0.75 * T])[0] == pytest.approx(0.0, abs=1e-15)
    assert S.fourier_ideal_waveform(WaveformPreset.FULL_WAVE_RECTIFIED, f0, [0.75 * T])[0] == pytest.approx(1.0)
    with pytest.raises(ValueError):
        S.fourier_ideal_waveform(WaveformPreset.SQUARE, 0.0, [0.0])


def test_tf_from_poles_zeros_matches_numpy_poly():
    poles = [0.9 * np.exp(1j * 0.4), 0.9 * np.exp(-1j * 0.4), -0.5]
    zeros = [1j, -1j]
    tf = S.tf_from_poles_zeros(poles, zeros, 2.0, 8000.0)
    assert np.allclose([complex(c) for c in tf.b], 2.0 * np.poly(zeros), atol=1e-12)
    assert np.allclose([complex(c) for c in tf.a], np.poly(poles), atol=1e-12)
    assert tf.roc_infimum == pytest.approx(0.9, abs=1e-9)
    assert tf.is_stable
    assert S.tf_from_poles_zeros([], []).roc_infimum == 0.0


def test_tf_from_poles_zeros_fails_closed_without_conjugate_pairs():
    with pytest.raises(SignalsError):
        S.tf_from_poles_zeros([0.5 + 0.5j], [])
    with pytest.raises(SignalsError):
        S.tf_from_poles_zeros([complex("nan")], [])


def test_raised_cosine_bandwidth():
    from academic_core.domain.signals.trs_digital import raised_cosine_bandwidth
    r = raised_cosine_bandwidth(10_000.0, 0.35)
    assert (r.bandwidth_hz, r.nyquist_min_bandwidth_hz, r.symbol_period_s) == pytest.approx((6750.0, 5000.0, 1e-4))
    assert raised_cosine_bandwidth(2.0, 0.0).bandwidth_hz == 1.0
    assert raised_cosine_bandwidth(2.0, 1.0).bandwidth_hz == 2.0
    for rs, a in ((0.0, 0.3), (-1.0, 0.3), (1.0, -0.1), (1.0, 1.1), (float("nan"), 0.2), (1.0, float("inf"))):
        with pytest.raises(SignalsError):
            raised_cosine_bandwidth(rs, a)


def test_rf_display_quantities():
    from academic_core.domain.signals.rf_lines import (
        fractional_bandwidth_pct,
        phase_velocity_from_velocity_factor,
        reflection_polar_deg,
    )
    assert phase_velocity_from_velocity_factor(0.66) == pytest.approx(0.66 * 299_792_458.0)
    mag, ang = reflection_polar_deg(complex(-0.3, 0.3))
    assert mag == pytest.approx(np.hypot(0.3, 0.3)) and ang == pytest.approx(135.0)
    assert reflection_polar_deg(-0.5)[1] == pytest.approx(180.0)
    assert fractional_bandwidth_pct(120e6, 2.4e9) == pytest.approx(5.0)
    for bad in (0.0, 1.2, float("nan")):
        with pytest.raises(ValueError):
            phase_velocity_from_velocity_factor(bad)
    with pytest.raises(ValueError):
        reflection_polar_deg(complex("inf"))
    for b, f in ((1.0, 0.0), (-1.0, 1.0), (float("nan"), 1.0)):
        with pytest.raises(ValueError):
            fractional_bandwidth_pct(b, f)


# --- normalized_impedance / WindowSpec.first_null_F (SIG-GAP-03, Smith chart and
# filter-tab window reference, which the tabs used to compute by hand) ---------


@pytest.mark.parametrize("z,z0", [(75 + 25j, 50.0), (0j, 50.0), (10 - 300j, 75.0), (1e6 + 0j, 1.0)])
def test_normalized_impedance_matches_division_and_reflection_identity(z, z0):
    zn = S.normalized_impedance(z, z0)
    assert zn == pytest.approx(complex(z) / z0, rel=1e-15, abs=1e-15)
    # independent identity: Gamma = (Z - Z0)/(Z + Z0) == (z - 1)/(z + 1)
    gamma_ref = (complex(z) - z0) / (complex(z) + z0)
    assert (zn - 1) / (zn + 1) == pytest.approx(gamma_ref, rel=1e-12, abs=1e-12)


@pytest.mark.parametrize("z,z0", [(complex(math.inf, 0), 50.0), (complex(0, math.nan), 50.0),
                                  (50 + 0j, 0.0), (50 + 0j, -50.0), (50 + 0j, math.nan), (50 + 0j, math.inf)])
def test_normalized_impedance_rejects_invalid_inputs(z, z0):
    with pytest.raises(ValueError):
        S.normalized_impedance(z, z0)


def _measured_window_lobes(w: np.ndarray, pad: int = 1 << 16):
    """First null (cycles/sample) and peak sidelobe (dB) of a window measured on
    a zero-padded FFT: an oracle independent of the engine's reference table."""
    mag = np.abs(np.fft.rfft(w, pad))
    mag = mag / mag[0]
    k = 1
    while mag[k + 1] < mag[k]:
        k += 1
    return k / pad, 20 * np.log10(mag[k:].max())


@pytest.mark.parametrize("kind,L", [("RECTANGULAR", 64), ("HANN", 64), ("HAMMING", 64), ("HAMMING", 31),
                                    ("BLACKMAN", 128)])
def test_window_reference_first_null_and_sidelobe_match_measured_spectrum(kind, L):
    from scipy.signal import get_window

    from academic_core.domain.signals.windows import WindowKind

    spec = S.window_reference(getattr(WindowKind, kind), L, symmetric=True)
    assert spec.first_null_F == pytest.approx(spec.null_F_factor / L, rel=1e-15)
    w = get_window(kind.lower() if kind != "RECTANGULAR" else "boxcar", L, fftbins=False)
    null_meas, sidelobe_meas = _measured_window_lobes(w)
    # symmetric windows of finite L put the first null slightly beyond factor/L
    # (it tends to factor/L as L grows); 12 % covers L >= 31 for these kinds
    assert null_meas == pytest.approx(spec.first_null_F, rel=0.12), (kind, L, null_meas)
    # the table is a textbook reference level; the measured one depends on L
    assert abs(sidelobe_meas - spec.sidelobe_db) < 1.5, (kind, L, sidelobe_meas)


def test_window_reference_rejects_short_window():
    from academic_core.domain.signals.windows import WindowKind

    with pytest.raises((SignalsError, ValueError)):
        S.window_reference(WindowKind.HAMMING, 0)


# --- definitions the tabs computed and now read from the engine (2026-12-19) --


@pytest.mark.parametrize("fm", [400.0, 44100.0, 1.0])
def test_sampling_verdict_reconstruction_quantities(fm):
    v = S.evaluate_sampling([100.0, 250.0], fm=fm)
    assert v.nyquist_frequency_hz == pytest.approx(fm / 2, rel=1e-15)
    assert v.zoh_delay_s == pytest.approx(1 / (2 * fm), rel=1e-15)
    # independent: the ZOH impulse response is a box of width Ts; its centroid is Ts/2
    ts = 1 / fm
    t = np.linspace(0, ts, 10001)
    assert np.trapezoid(t, t) / ts == pytest.approx(v.zoh_delay_s, rel=1e-9)


def test_fm_sweep_rate_ratio_includes_the_nyquist_frame():
    frames = S.fm_sweep_frames([100.0, 250.0], n_frames=11)
    for fr in frames:
        assert fr.rate_ratio == pytest.approx(fr.fm_hz / 500.0, rel=1e-12)
    assert any(fr.rate_ratio == pytest.approx(1.0, abs=1e-12) for fr in frames)


def test_eye_metrics_are_relative_to_the_symbol_period():
    from academic_core.domain.signals.eye_diagram_persistence import generate_eye_persistence

    rng = random.Random(3)
    t_sym = 2.5
    t = [k * t_sym / 32 for k in range(-32, 33)]
    traces = []
    for _ in range(60):
        a, b = rng.choice((-1.0, 1.0)), rng.choice((-1.0, 1.0))
        d = rng.gauss(0, 0.03 * t_sym)
        traces.append([a if x < -0.5 * t_sym + d else (b if x > 0.5 * t_sym + d else (a + b) / 2 + 0.05 * rng.gauss(0, 1))
                       for x in t])
    p1 = generate_eye_persistence(traces, t, t_sym=t_sym)
    # same eye with the time axis in symbol periods: every relative metric must match
    p2 = generate_eye_persistence(traces, [x / t_sym for x in t], t_sym=1.0)
    assert p1.t_sym == t_sym and p2.t_sym == 1.0
    assert p1.jitter_rms_ui == pytest.approx(p2.jitter_rms_ui, rel=1e-9, abs=1e-12)
    assert p1.jitter_pp_ui == pytest.approx(p2.jitter_pp_ui, rel=1e-9, abs=1e-12)
    assert p1.eye_width_fraction == pytest.approx(p2.eye_width_fraction, rel=1e-9)
    assert p1.eye_height_fraction_of_polar_ideal == pytest.approx(p1.eye_height / 2.0)
    tb = 1e-6
    assert p1.jitter_rms_seconds(tb) == pytest.approx(p1.jitter_rms_sec / t_sym * tb, rel=1e-12)
    assert p1.jitter_pp_seconds(tb) == pytest.approx(p1.jitter_pp_sec / t_sym * tb, rel=1e-12)


@pytest.mark.parametrize("n,fs,expected", [(44100, 44100, 1.0), (0, 8000, 0.0), (8001, 8000, 1.000125)])
def test_audio_duration(n, fs, expected):
    assert S.audio_duration_s(n, fs) == pytest.approx(expected, rel=1e-15)


@pytest.mark.parametrize("n,fs", [(-1, 8000), (10, 0), (10, -8000)])
def test_audio_duration_rejects_invalid(n, fs):
    with pytest.raises(SignalsError):
        S.audio_duration_s(n, fs)


def test_fourier_period_grid():
    t0, t = S.fourier_period_grid(440.0, n_periods=2.0, num_points=500)
    assert t0 == pytest.approx(1 / 440.0, rel=1e-15)
    assert len(t) == 501 and t[0] == 0.0 and t[-1] == pytest.approx(2 / 440.0, rel=1e-12)
    assert np.allclose(np.diff(t), 2 / 440.0 / 500, rtol=1e-9)
    for bad in [(0.0, 2.0, 10), (math.inf, 2.0, 10), (440.0, 0.0, 10), (440.0, 2.0, 0)]:
        with pytest.raises(ValueError):
            S.fourier_period_grid(*bad)


def test_eye_metrics_keep_t_sym_for_an_empty_capture():
    from academic_core.domain.signals.eye_diagram_persistence import generate_eye_persistence

    p = generate_eye_persistence([], [], t_sym=2.0)
    assert p.t_sym == 2.0 and p.jitter_rms_ui == 0.0 and p.eye_width_fraction == 0.0
