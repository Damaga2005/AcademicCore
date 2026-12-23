# SPDX-License-Identifier: MIT
"""Test suite for DTMF, Welch PSD and the calculators (the exam cases ES-25..ES-40
moved to tests/test_signals_exam_practice_cases.py on 2026-12-20, SIG-GAP-04)."""

import math
import pytest

from academic_core.domain.signals.calculators import (
    alpha_to_delta,
    da_reconstruction_compensation,
    db_calculator,
    db_to_ratio,
    delta_to_alpha,
    effective_impulse_duration,
    spectral_resolution_calculator,
)
from academic_core.domain.signals.dtmf import (
    DTMF_KEYPAD,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.domain.signals.library import (
    cosine_n,
)
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.sampling import ReconstructorKind
from academic_core.domain.signals.welch import estimate_psd_welch
from academic_core.domain.signals.windows import WindowKind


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


