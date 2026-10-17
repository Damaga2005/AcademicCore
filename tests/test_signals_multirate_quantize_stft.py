# SPDX-License-Identifier: MIT
"""Comprehensive test suite for Multirate, Quantization, STFT, residuez, and FIR linear phase types."""

import math
import pytest

from academic_core.application.signals_service import SignalsService
from academic_core.domain.engineering.signals.fir_design import (
    FIRLinearPhaseType,
    classify_fir_linear_phase,
)
from academic_core.domain.engineering.signals.library import cosine_n, sine_t
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.multirate import (
    downsample,
    resample_rational,
    upsample,
)
from academic_core.domain.engineering.signals.quantize import uniform_quantize
from academic_core.domain.engineering.signals.stft import compute_spectrogram, compute_stft
from academic_core.domain.engineering.signals.transfer_function import residuez
from academic_core.domain.engineering.signals.windows import WindowKind
from academic_core.ui import routes
from academic_core.ui.modules import module_index


# ---------------------------------------------------------------------------
# 1. Multirate Processing Tests
# ---------------------------------------------------------------------------

def test_downsample_with_antialiasing():
    # 1. Low frequency tone F = 0.1 (well inside F_c = 0.25 for M = 2)
    fm = 1000.0
    sig = cosine_n(A=2.0, F=100.0 / fm, count=100, fm=fm)
    down_2 = downsample(sig, factor_M=2, anti_alias=True)

    assert down_2.axis.count == 50
    assert down_2.axis.step == pytest.approx(sig.axis.step * 2.0)
    assert down_2.fm == pytest.approx(500.0)

    # 2. High frequency tone F = 0.45 (above Nyquist F_c = 0.25 after downsampling by 2)
    sig_high = cosine_n(A=2.0, F=450.0 / fm, count=100, fm=fm)
    down_high = downsample(sig_high, factor_M=2, anti_alias=True)
    # Anti-aliasing filter must strongly attenuate the high frequency tone
    rms_high = math.sqrt(sum(v * v for v in down_high.values) / len(down_high.values))
    assert rms_high < 0.35  # heavily attenuated from original RMS ~ 1.414


def test_upsample_with_anti_imaging():
    fm = 1000.0
    sig = cosine_n(A=1.0, F=100.0 / fm, count=30, fm=fm)
    up_3 = upsample(sig, factor_L=3, anti_image=True)

    assert up_3.axis.count == 90
    assert up_3.axis.step == pytest.approx(sig.axis.step / 3.0)
    assert up_3.fm == pytest.approx(3000.0)


def test_resample_rational():
    fm = 1000.0
    sig = cosine_n(A=1.0, F=100.0 / fm, count=40, fm=fm)
    # L = 3, M = 2 -> output count 40 * 1.5 = 60
    resampled = resample_rational(sig, up_factor_L=3, down_factor_M=2)
    assert resampled.axis.count == 60
    assert resampled.fm == pytest.approx(1500.0)


# ---------------------------------------------------------------------------
# 2. Uniform Quantization & SQNR Analysis Tests
# ---------------------------------------------------------------------------

def test_uniform_quantization_sqnr_theo_vs_measured():
    """Verify full-scale sinusoidal SQNR adheres to 6.02 * B + 1.76 dB rule."""
    fm = 10000.0
    N = 2000
    # Full scale sinusoid in [-1.0, 1.0]
    sig = cosine_n(A=0.999, F=250.0 / fm, count=N, fm=fm)

    for num_bits in (4, 8, 12):
        res = uniform_quantize(sig, num_bits=num_bits, v_min=-1.0, v_max=1.0)

        # Step size Delta = 2 / 2^B
        expected_delta = 2.0 / (2 ** num_bits)
        assert res.step_size_delta == pytest.approx(expected_delta)

        # Theoretical noise power Delta^2 / 12
        assert res.theoretical_noise_power == pytest.approx(expected_delta ** 2 / 12.0)

        # Theoretical SQNR: 6.02 * B + 1.76
        theo_sqnr = 6.02 * num_bits + 1.76
        assert res.theoretical_sqnr_db == pytest.approx(theo_sqnr, abs=0.1)

        # Measured SQNR tolerance: Bennett's formula assumes uncorrelated white noise and continuous integral
        # Empirical finite discrete tone has discrete sampling and boundary variations.
        assert abs(res.measured_sqnr_db - theo_sqnr) < 4.0

        # Effective number of bits (ENOB)
        assert res.enob == pytest.approx(float(num_bits), abs=0.7)


# ---------------------------------------------------------------------------
# 3. STFT & Spectrogram Tests
# ---------------------------------------------------------------------------

def test_stft_and_spectrogram_computation():
    fm = 1000.0
    # Two-stage signal: 100 Hz tone followed by 300 Hz tone
    t1 = cosine_n(A=2.0, F=100.0 / fm, count=128, fm=fm)
    t2 = cosine_n(A=2.0, F=300.0 / fm, count=128, fm=fm)
    vals = list(t1.values) + list(t2.values)
    sig = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0 / fm, count=len(vals), unit="s"),
        values=tuple(vals),
        fm=fm,
    )

    stft_res = compute_stft(sig, window_length=64, hop_size=16, window_kind=WindowKind.HANN)
    assert len(stft_res.stft_matrix) > 5
    assert len(stft_res.time_points_sec) == len(stft_res.stft_matrix)

    spec_res = compute_spectrogram(sig, window_length=64, hop_size=16, window_kind=WindowKind.HANN)
    assert len(spec_res.power_db_matrix) == len(stft_res.stft_matrix)
    assert spec_res.max_power_db > spec_res.min_power_db


# ---------------------------------------------------------------------------
# 4. Partial Fraction Expansion (residuez) Tests
# ---------------------------------------------------------------------------

def test_residuez_official_exam_problem():
    """H(z) = (1 - 0.2*z^-1) / (1 - 0.8*z^-1 + 0.15*z^-2).

    Denominator poles: roots of z^2 - 0.8z + 0.15 = 0 -> p1 = 0.5, p2 = 0.3.
    Residues: r1 = 1.5, r2 = -0.5.
    Closed-form analytical formula: h[n] = (1.5 * 0.5^n - 0.5 * 0.3^n) * u[n].
    """
    b = [1.0, -0.2]
    a = [1.0, -0.8, 0.15]
    res = residuez(b, a)

    assert len(res.poles) == 2
    assert len(res.residues) == 2
    assert res.is_stable is True

    poles_re = sorted([p.real for p in res.poles])
    assert poles_re[0] == pytest.approx(0.3, abs=1e-4)
    assert poles_re[1] == pytest.approx(0.5, abs=1e-4)

    # Check residue at p = 0.5 is 1.5 and at p = 0.3 is -0.5
    for p, r in zip(res.poles, res.residues):
        if abs(p.real - 0.5) < 0.05:
            assert r.real == pytest.approx(1.5, abs=1e-4)
        elif abs(p.real - 0.3) < 0.05:
            assert r.real == pytest.approx(-0.5, abs=1e-4)

    # Analytical formula string check
    assert "u[n]" in res.formula_text
    assert "h[n]" in res.formula_text


# ---------------------------------------------------------------------------
# 5. FIR Linear Phase Classification (Types I, II, III, IV) Tests
# ---------------------------------------------------------------------------

def test_classify_fir_linear_phase_all_four_types():
    # Type I: Symmetric, Odd L = 5
    h_type1 = [1.0, 2.0, 3.0, 2.0, 1.0]
    rep1 = classify_fir_linear_phase(h_type1)
    assert rep1.phase_type == FIRLinearPhaseType.TYPE_I
    assert rep1.is_symmetric is True
    assert rep1.group_delay_samples == 2.0
    assert rep1.can_be_lowpass is True
    assert rep1.can_be_highpass is True
    assert rep1.can_be_bandstop is True

    # Type II: Symmetric, Even L = 4
    h_type2 = [1.0, 2.0, 2.0, 1.0]
    rep2 = classify_fir_linear_phase(h_type2)
    assert rep2.phase_type == FIRLinearPhaseType.TYPE_II
    assert rep2.is_symmetric is True
    assert rep2.has_mandatory_zero_at_pi is True
    assert rep2.can_be_lowpass is True
    assert rep2.can_be_highpass is False  # Never Highpass!
    assert rep2.can_be_bandstop is False

    # Type III: Antisymmetric, Odd L = 5
    h_type3 = [-1.0, -2.0, 0.0, 2.0, 1.0]
    rep3 = classify_fir_linear_phase(h_type3)
    assert rep3.phase_type == FIRLinearPhaseType.TYPE_III
    assert rep3.is_antisymmetric is True
    assert rep3.has_mandatory_zero_at_zero is True
    assert rep3.has_mandatory_zero_at_pi is True
    assert rep3.can_be_differentiator_hilbert is True
    assert rep3.can_be_lowpass is False

    # Type IV: Antisymmetric, Even L = 4
    h_type4 = [-1.0, -2.0, 2.0, 1.0]
    rep4 = classify_fir_linear_phase(h_type4)
    assert rep4.phase_type == FIRLinearPhaseType.TYPE_IV
    assert rep4.is_antisymmetric is True
    assert rep4.has_mandatory_zero_at_zero is True
    assert rep4.has_mandatory_zero_at_pi is False
    assert rep4.can_be_highpass is True
    assert rep4.can_be_lowpass is False


# ---------------------------------------------------------------------------
# 6. Routes and Module Navigation Tests
# ---------------------------------------------------------------------------

def test_signals_routes_and_module_index():
    # Route resolution
    r_full = routes.resolve("engineering/signals")
    assert r_full is not None
    assert r_full.id == "engineering/signals"
    assert r_full.area == "engineering"
    assert r_full.target == "signals"

    # Legacy resolution
    r_leg = routes.resolve("signals")
    assert r_leg is not None
    assert r_leg.id == "engineering/signals"

    # Modules dialog index check
    class DummyCore:
        class DummyDigital:
            def demos(self): return []
        class DummyExercises:
            def library_keys(self): return []
        digital = DummyDigital()
        exercises = DummyExercises()

    idx = module_index(DummyCore())
    signals_entry = [m for m in idx if m["id"] == "signals"]
    assert len(signals_entry) == 1
    assert signals_entry[0]["title"] == "Señales y Sistemas"
    assert signals_entry[0]["tab"] == "signals"
