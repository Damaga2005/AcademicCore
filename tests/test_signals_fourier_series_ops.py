"""Fourier-series helpers added for rule 11 (2026-12-19): analysis of sampled
signals, harmonic readings, LTI filtering of a series, synthesis.

Independent evidence: closed-form series (square wave, rectified cosine),
numpy FFT as an oracle for DFS synthesis, and round trips synthesis -> analysis.
"""
import cmath
import math

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.library import cosine_t, square_wave_t
from academic_core.domain.signals.spectrum import dfs_synthesis
from academic_core.domain.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionS,
    delta_train_response,
    fourier_series_t,
)


def test_square_wave_series_matches_closed_form():
    z = square_wave_t(A=2.0, T0=1.0, dt=1e-3)
    fs = FourierSeriesAnalyzer(1.0).analyze_signal(z, 9)
    for k in (1, 3, 5, 7, 9):
        assert fs.amplitude(k) == pytest.approx(8.0 / (math.pi * k), rel=2e-3)
    for k in (0, 2, 4, 6, 8):
        assert fs.amplitude(k) == pytest.approx(0.0, abs=1e-12)
    assert fs.nonzero_harmonics() == [1, 3, 5, 7, 9]


def test_unipolar_square_wave_has_dc_and_duty():
    z = square_wave_t(A=1.0, T0=1.0, dt=1e-3, duty=0.25, bipolar=False)
    fs = FourierSeriesAnalyzer(1.0).analyze_signal(z, 2)
    assert fs.dc_component == pytest.approx(0.25, abs=1e-9)
    assert fs.amplitude(2) == pytest.approx(2.0 * 0.25 * abs(math.sin(math.pi * 2 * 0.25) / (math.pi * 2 * 0.25)), rel=1e-3)


def test_analyze_signal_rejects_non_integer_period_and_short_record():
    x = cosine_t(A=1.0, f=1.0, dt=0.003, duration=1.0)
    with pytest.raises(SignalsError):
        FourierSeriesAnalyzer(1.0).analyze_signal(x, 2)
    y = cosine_t(A=1.0, f=1.0, dt=0.01, duration=0.5)
    with pytest.raises(SignalsError):
        FourierSeriesAnalyzer(1.0).analyze_signal(y, 2)


def test_synthesis_then_analysis_round_trip():
    coeffs = {0: 1.5, 1: 0.5 - 0.25j, -1: 0.5 + 0.25j, 3: 0.1j, -3: -0.1j}
    x = fourier_series_t(coeffs, T0=0.2, dt=0.2 / 400, periods=2)
    c = dict(FourierSeriesAnalyzer(0.2).analyze_signal(x, 4).c_k)
    for k, v in coeffs.items():
        assert c[k] == pytest.approx(v, abs=1e-12)
    assert abs(c[2]) < 1e-12


def test_through_transfer_function_and_impulse_response_agree():
    tf = TransferFunctionS.from_exponential_impulse(1.0, 0.01)
    x = FourierSeriesAnalyzer(0.05).analyze_function(lambda t: math.cos(2 * math.pi * 20 * t) + 0.3, 3)
    a = x.through_transfer_function(tf)
    from academic_core.domain.signals.library import exponential_t
    h = exponential_t(A=1.0, tau=0.01, dt=1e-6, t_start=0.0, t_end=0.3)
    b = x.through_impulse_response(h)
    for (k1, c1), (k2, c2) in zip(a.c_k, b.c_k):
        assert c1 == pytest.approx(c2, abs=2e-6)


def test_impulse_train_delays_rotate_phase_and_weights_scale_by_2pi():
    x = FourierSeriesAnalyzer(2.0).analyze_function(lambda t: math.cos(math.pi * t), 2)
    y = x.through_impulse_train([(1.0, 0.5)])  # pure delay T0/4
    c1 = dict(y.c_k)[1]
    assert c1 == pytest.approx(0.5 * cmath.exp(-1j * math.pi * 0.5), abs=1e-9)
    assert y.ft_impulse_weight(1) == pytest.approx(math.pi, abs=1e-9)
    assert delta_train_response([(1.0, 0.0), (-1.0, 1.0)], 0.0) == 0
    with pytest.raises(SignalsError):
        delta_train_response([], 1.0)


def test_dfs_synthesis_matches_numpy_ifft():
    np = pytest.importorskip("numpy")
    c = [1.0, 0.5, -1.0, 0.0, -1.0, 0.5]
    x = dfs_synthesis(c, periods=3)
    ref = np.fft.ifft(np.asarray(c)) * len(c)
    assert list(x.values) == pytest.approx(list(np.real(np.tile(ref, 3))), abs=1e-12)
    with pytest.raises(SignalsError):
        dfs_synthesis([], 1)


def test_dfs_synthesis_sign_convention_with_asymmetric_coefficients():
    np = pytest.importorskip("numpy")
    c = [0.0, 1.0, 0.0, 0.0]  # x[n] = exp(+j 2 pi n / 4)
    x = dfs_synthesis(c)
    ref = np.fft.ifft(np.asarray(c)) * len(c)
    assert [complex(v) for v in x.values] == pytest.approx([complex(v) for v in ref], abs=1e-12)
    assert complex(x.values[1]) == pytest.approx(1j, abs=1e-12)
