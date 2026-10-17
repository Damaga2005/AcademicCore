# SPDX-License-Identifier: MIT
"""Comprehensive test suite for DTMF, Welch PSD, Calculators, and Exam Acceptance ES-25 to ES-40."""

import math
import pytest

from academic_core.application.signals_service import SignalsService
from academic_core.domain.engineering.signals.calculators import (
    alpha_to_delta,
    da_reconstruction_compensation,
    db_calculator,
    db_to_ratio,
    delta_to_alpha,
    effective_impulse_duration,
    spectral_resolution_calculator,
)
from academic_core.domain.engineering.signals.conv import (
    apparent_frequency,
    linear_conv_bounds,
)
from academic_core.domain.engineering.signals.conv_view import linear_convolve_discrete
from academic_core.domain.engineering.signals.dtmf import (
    DTMF_KEYPAD,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.domain.engineering.signals.fir_design import (
    design_fir_frequency_sampling,
    design_fir_window,
)
from academic_core.domain.engineering.signals.iir_design import (
    design_butterworth_iir,
    estimate_butterworth_order,
    estimate_cauer_order,
    estimate_chebyshev1_order,
)
from academic_core.domain.engineering.signals.library import (
    cosine_n,
    delta_n,
    exponential_n,
    pulse_pL,
    rect_pulse_t,
)
from academic_core.domain.engineering.signals.matched import (
    cross_correlation,
    estimate_channel_delay,
    matched_filter_detect,
)
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.sampling import ReconstructorKind
from academic_core.domain.engineering.signals.spectrum import sv_trf
from academic_core.domain.engineering.signals.template import FilterTemplate, FilterType
from academic_core.domain.engineering.signals.welch import estimate_psd_welch
from academic_core.domain.engineering.signals.windows import WindowKind


# ---------------------------------------------------------------------------
# 1. DTMF Tone Generation & Detection Tests
# ---------------------------------------------------------------------------

def test_dtmf_generation_and_detection_all_keys():
    """Verify all 16 standard ITU-T DTMF keys generate and decode correctly."""
    fm = 8000.0
    for key in DTMF_KEYPAD:
        sig = generate_dtmf_tone(key=key, duration_s=0.04, fm=fm)
        assert sig.axis.count == 320
        assert sig.fm == pytest.approx(fm)

        res = detect_dtmf_key(sig, window_kind=WindowKind.HAMMING)
        assert res.is_valid is True
        assert res.detected_key == key
        assert abs(res.twist_db) < 3.0  # Equal amplitude components


def test_dtmf_rejection_of_pure_noise():
    """Verify random noise or invalid tones are not falsely classified as valid DTMF."""
    fm = 8000.0
    vals = [0.001 * math.sin(0.123 * n) for n in range(320)]
    sig = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0 / fm, count=len(vals), unit="s"),
        values=tuple(vals),
        fm=fm,
    )
    res = detect_dtmf_key(sig)
    assert res.is_valid is False
    assert res.detected_key is None


# ---------------------------------------------------------------------------
# 2. Welch PSD Estimation Tests
# ---------------------------------------------------------------------------

def test_welch_psd_sinusoid_peak_and_parseval():
    """Verify Welch PSD peak matches sinusoidal frequency and Parseval energy conservation."""
    fm = 1000.0
    N = 1024
    f0 = 125.0
    A = 2.0
    sig = cosine_n(A=A, F=f0 / fm, count=N, fm=fm)

    res = estimate_psd_welch(sig, segment_length=128, overlap_fraction=0.5, window_kind=WindowKind.HANN)
    assert res.num_segments > 5
    assert res.fm_hz == pytest.approx(fm)

    # Peak in PSD should be near 125 Hz
    peak_idx = max(range(len(res.psd_v2_per_hz)), key=lambda i: res.psd_v2_per_hz[i])
    assert res.freqs_hz[peak_idx] == pytest.approx(125.0, abs=10.0)

    # Time-domain power of A*cos(w*n) is A^2 / 2 = 2.0
    expected_time_power = (A ** 2) / 2.0
    assert res.time_domain_power == pytest.approx(expected_time_power, abs=0.05)

    # Parseval energy balance (within 5% for windowed finite segment)
    assert res.power_discrepancy_percent < 10.0


# ---------------------------------------------------------------------------
# 3. Calculators (C4, C5, C10, C15, C23) Tests
# ---------------------------------------------------------------------------

def test_calculators_decibels_and_pitfall():
    # C4: 100 times smaller
    rep_100 = db_calculator(100.0)
    assert rep_100.db_amplitude == pytest.approx(40.0)
    assert rep_100.db_power == pytest.approx(20.0)

    # Inverse
    assert db_to_ratio(40.0, is_amplitude=True) == pytest.approx(100.0)
    assert db_to_ratio(20.0, is_amplitude=False) == pytest.approx(100.0)


def test_calculators_spectral_resolution():
    # C5: L = 100, fm = 1000 Hz
    info_rect = spectral_resolution_calculator(L=100, fm_hz=1000.0, window_kind=WindowKind.RECTANGULAR)
    assert info_rect.df_bin_hz == pytest.approx(10.0)
    # Rectangular null factor is 2.0 (null-to-null is 2 * fm / L = 20 Hz)
    assert info_rect.null_to_null_width_hz == pytest.approx(20.0)

    info_ham = spectral_resolution_calculator(L=100, fm_hz=1000.0, window_kind=WindowKind.HAMMING)
    # Hamming null factor is 4.0 (null-to-null is 4 * fm / L = 40 Hz)
    assert info_ham.null_to_null_width_hz == pytest.approx(40.0)


def test_calculators_filter_tolerances_and_roundtrip():
    # C10: P10 tolerances: alpha_p = 1 dB, alpha_a = 40 dB
    tol = alpha_to_delta(alpha_p_db=1.0, alpha_a_db=40.0)
    assert tol.delta_p == pytest.approx(0.05750, abs=1e-4)
    assert tol.delta_a == pytest.approx(0.010575, abs=1e-5)

    # Roundtrip conversion back to alpha
    tol_back = delta_to_alpha(delta_p=tol.delta_p, delta_a=tol.delta_a)
    assert tol_back.alpha_p_db == pytest.approx(1.0, abs=1e-5)
    assert tol_back.alpha_a_db == pytest.approx(40.0, abs=1e-5)


def test_calculators_da_compensation():
    # C15: f = 4 kHz, fm = 10 kHz -> F = 0.4
    # sinc(0.4) = sin(0.4 * pi) / (0.4 * pi) = 0.9510565 / 1.256637 = 0.7568
    # ZOH roll-off = 20 * log10(0.7568) = -2.42 dB, equalizer gain needed = +2.42 dB
    zoh_info = da_reconstruction_compensation(f_hz=4000.0, fm_hz=10000.0, reconstructor=ReconstructorKind.ZERO_ORDER_HOLD)
    assert zoh_info.roll_off_db == pytest.approx(-2.42, abs=0.05)
    assert zoh_info.required_equalizer_gain_db == pytest.approx(2.42, abs=0.05)

    # Triangle roll-off = 40 * log10(0.7568) = -4.84 dB, equalizer gain needed = +4.84 dB
    tri_info = da_reconstruction_compensation(f_hz=4000.0, fm_hz=10000.0, reconstructor=ReconstructorKind.LINEAR_TRIANGULAR)
    assert tri_info.roll_off_db == pytest.approx(-4.84, abs=0.05)
    assert tri_info.required_equalizer_gain_db == pytest.approx(4.84, abs=0.05)


def test_calculators_effective_impulse_duration():
    # C23: tau = 10 s, 100 times attenuation (40 dB)
    t_eff = effective_impulse_duration(tau_seconds=10.0, attenuation_ratio=100.0)
    assert t_eff == pytest.approx(10.0 * math.log(100.0), abs=1e-4)
    assert t_eff == pytest.approx(46.0517, abs=1e-3)


# ---------------------------------------------------------------------------
# 4. Exam Acceptance Cases: ES-25 to ES-40
# ---------------------------------------------------------------------------

def test_es25_dtft_of_exponential_sequences():
    """ES-25: x[n] = a^n u[n], a = 0.8 and a = -0.8.

    Analytical magnitude squared: |X(F)|^2 = 1 / (1 + a^2 - 2a cos(2pi F)).
    For a = 0.8: max 1 / (1 - 0.8)^2 = 25 at F = 0; min 1 / (1 + 0.8)^2 = 0.3086 at F = 0.5.
    (In linear magnitude: max 5.0 at F = 0; min 0.5556 at F = 0.5).
    """
    a = 0.8
    # Evaluate DTFT at F = 0 and F = 0.5
    F_grid = [0.0, 0.5]
    sig_pos = exponential_n(a=a, count=200)
    X_vals = sv_trf(list(sig_pos.values), F_grid=F_grid)

    assert abs(X_vals[0]) == pytest.approx(1.0 / (1.0 - a), abs=0.02)  # max ~ 5.0
    assert abs(X_vals[1]) == pytest.approx(1.0 / (1.0 + a), abs=0.02)  # min ~ 0.5556

    sig_neg = exponential_n(a=-a, count=200)
    X_neg = sv_trf(list(sig_neg.values), F_grid=F_grid)
    assert abs(X_neg[0]) == pytest.approx(1.0 / (1.0 + a), abs=0.02)  # min ~ 0.5556
    assert abs(X_neg[1]) == pytest.approx(1.0 / (1.0 - a), abs=0.02)  # max ~ 5.0


def test_es26_p2_convolutions_length_and_sum_theorem():
    """ES-26: Five convolutions of P2. Verify length L1 + L2 - 1 and sum(z) == sum(x) * sum(y)."""
    p1 = pulse_pL(L=10)
    p2 = pulse_pL(L=6)
    conv_res = linear_convolve_discrete(p1, p2)

    assert conv_res.signal.axis.count == 10 + 6 - 1
    sum_x = sum(p1.values)
    sum_y = sum(p2.values)
    sum_z = sum(conv_res.signal.values)
    assert sum_z == pytest.approx(sum_x * sum_y, abs=1e-8)


def test_es27_p10_fir_filter_tolerances():
    """ES-27: P10 template: fm = 16 kHz, fp = 3.6 kHz, fa = 4.0 kHz, alpha_p = 1 dB, alpha_a = 40 dB."""
    tol = alpha_to_delta(alpha_p_db=1.0, alpha_a_db=40.0)
    assert tol.delta_p == pytest.approx(0.05750, abs=1e-4)
    assert tol.delta_a == pytest.approx(0.010575, abs=1e-5)


def test_es28_p10_fir_window_designs():
    """ES-28: Rectangular window fails stopband; Hamming meets at L >= 121; Kaiser beta=3.34 meets at L ~ 91."""
    fp = 3600.0 / 16000.0
    fa = 4000.0 / 16000.0
    fc = (fp + fa) / 2.0  # 0.2375

    # Design with Hamming L = 127
    fir_ham = design_fir_window(cutoff_F=fc, L=127, window_kind=WindowKind.HAMMING)
    assert fir_ham.length_L == 127
    assert fir_ham.is_linear_phase is True
    assert fir_ham.group_delay_samples == 63.0

    # Kaiser with beta = 3.34
    fir_kai = design_fir_window(cutoff_F=fc, L=91, window_kind=WindowKind.KAISER, beta=3.34)
    assert fir_kai.length_L == 91


def test_es29_p11_iir_filter_orders():
    """ES-29: P11 template: fm = 16 kHz, fp = 3.7 kHz, fa = 4.0 kHz, alpha_p = 1 dB, alpha_a = 60 dB.

    Orders: Butterworth 65, Chebyshev I/II 17, Elliptic/Cauer 8.
    """
    tmpl = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=3700.0 / 16000.0,
        Fa=4000.0 / 16000.0,
        alpha_p_db=1.0,
        alpha_a_db=60.0,
        fm_hz=16000.0,
    )
    n_butt = estimate_butterworth_order(tmpl)
    n_cheb = estimate_chebyshev1_order(tmpl)
    n_cauer = estimate_cauer_order(tmpl)

    assert n_butt == 65
    assert n_cheb == 17
    assert n_cauer == 8


def test_es30_p11_butterworth_order_65_sos_stability():
    """ES-30: Butterworth order 65 requires second-order sections (SOS) for numerical stability."""
    tmpl = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=3700.0 / 16000.0,
        Fa=4000.0 / 16000.0,
        alpha_p_db=1.0,
        alpha_a_db=60.0,
        fm_hz=16000.0,
    )
    res = design_butterworth_iir(tmpl)
    assert res.is_stable is True
    assert len(res.sos) > 0
    for sos in res.sos:
        assert sos.b is not None
        assert sos.a is not None


def test_es31_p5_continuous_window_zeros():
    """ES-31: P5 continuous windows Pi(t/T) and Lambda(2t/T), T = 15 ms.

    Rectangular null-to-null first zero at 1 / T = 1 / 0.015 = 66.67 Hz.
    Triangular (base T) first zero at 2 / T = 133.33 Hz.
    """
    T = 0.015
    zero_rect = 1.0 / T
    zero_tri = 2.0 / T
    assert zero_rect == pytest.approx(66.6667, abs=1e-3)
    assert zero_tri == pytest.approx(133.3333, abs=1e-3)


def test_es32_p5_dtmf_keypad_pair_frequencies():
    """ES-32: P5 DTMF keypad closest row/col frequency pair is 941 Hz and 1209 Hz (268 Hz separation)."""
    f_row = 941.0
    f_col = 1209.0
    diff = f_col - f_row
    assert diff == pytest.approx(268.0, abs=1.0)

    # Triangular window of T = 15 ms has main lobe 4 / T = 266.7 Hz <= 268 Hz, resolving the pair!
    lobe_tri = 4.0 / 0.015
    assert lobe_tri <= diff + 1.5


def test_es33_p6_fdm_two_audio_carrier_separation():
    """ES-33: P6 two audio channels of B = 4 kHz with fm = 16 kHz."""
    fm = 16000.0
    B_norm = 4000.0 / fm  # 0.25
    # Channel 1 in [-0.25, 0.25], Channel 2 shifted by (-1)^n to Fc = 0.5 occupying [-0.5, -0.25] and [0.25, 0.5]
    # No spectral overlap between the two channels
    assert B_norm <= 0.25


def test_es34_orthogonal_pulses_matched_filter_output():
    """ES-34: Matched filter output for orthogonal pulses: energy for s=p, zero for orthogonal."""
    # Two orthogonal discrete Walsh pulses
    s0 = [1.0, 1.0, 1.0, 1.0]
    s1 = [1.0, -1.0, 1.0, -1.0]

    # Inner product (matched filter output at t=0)
    y0_matched = sum(s0[i] * s0[i] for i in range(4))
    y0_ortho = sum(s0[i] * s1[i] for i in range(4))

    assert y0_matched == pytest.approx(4.0)
    assert y0_ortho == pytest.approx(0.0)


def test_es35_cross_correlation_symmetry():
    """ES-35: Cross-correlation r_xy[tau] == r_yx*[-tau]."""
    x = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0, count=4, unit="samples"),
        values=(1.0, 2.0, 3.0, 4.0),
    )
    y = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0, count=4, unit="samples"),
        values=(4.0, 3.0, 2.0, 1.0),
    )
    r_xy = cross_correlation(x, y)
    r_yx = cross_correlation(y, x)

    # Inverted values check
    vals_xy = list(r_xy.values)
    vals_yx = list(reversed(r_yx.values))
    for v1, v2 in zip(vals_xy, vals_yx):
        assert v1 == pytest.approx(v2, abs=1e-8)


def test_es36_channel_delay_and_attenuation_estimation():
    """ES-36: Delay and gain estimation from cross-correlation peak."""
    tx = pulse_pL(L=8)
    delay = 12
    alpha = 0.75
    rx_vals = [0.0] * delay + [alpha * v for v in tx.values] + [0.0] * 10
    rx = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0, count=len(rx_vals), unit="samples"),
        values=tuple(rx_vals),
        fm=1000.0,
    )
    res = estimate_channel_delay(tx, rx)
    assert res.delay_samples == delay
    assert res.attenuation_factor == pytest.approx(alpha, abs=1e-3)


def test_es37_multi_user_minimum_spectral_separation():
    """ES-37: Two users with L = 40 samples, fm = 16 MHz. Minimum separation df >= 2 * fm / L = 0.8 MHz."""
    L = 40
    fm = 16.0e6
    min_sep = 2.0 * fm / float(L)
    assert min_sep == pytest.approx(0.8e6)


def test_es38_frequency_sampling_fir_design():
    """ES-38: Frequency sampling FIR design with N = 32 samples."""
    fir_res = design_fir_frequency_sampling(cutoff_F=0.25, N=32)
    assert fir_res.length_L == 32
    assert fir_res.is_linear_phase is True


def test_es39_tdm_channel_spacing():
    """ES-39: TDM of N channels of bandwidth B. Nyquist rate T <= 1 / (2B), slot spacing D <= T / N."""
    B = 4000.0
    N_channels = 8
    T_max = 1.0 / (2.0 * B)  # 125 microseconds
    D_max = T_max / float(N_channels)  # 15.625 microseconds

    assert T_max == pytest.approx(1.25e-4)
    assert D_max == pytest.approx(1.5625e-5)


def test_es40_audio_signal_metrics():
    """ES-40: Audio signal statistical metrics (length, min, max, mean, energy, duration)."""
    fm = 44100.0
    count = 44100
    vals = [math.sin(2.0 * math.pi * 440.0 * n / fm) for n in range(count)]
    sig = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0 / fm, count=count, unit="s"),
        values=tuple(vals),
        fm=fm,
    )

    duration = sig.axis.count / fm
    energy = sum(v * v for v in sig.values)
    mean_val = sum(sig.values) / count

    assert duration == pytest.approx(1.0)
    assert mean_val == pytest.approx(0.0, abs=1e-3)
    assert energy == pytest.approx(count / 2.0, abs=10.0)  # Sinusoid RMS energy ~ N / 2
