# SPDX-License-Identifier: MIT
"""Flat-top window (SIGNALS_LAB.md §9.1): samples against the published five-term formula and
measured properties (FFT with NumPy, independent of the engine)."""

import math

import numpy as np
import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.signals.windows import WindowKind, analyze_window, get_window_samples

# flattopwin (MATLAB documentation / scipy.signal.windows.flattop)
_A = (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368)


@pytest.mark.parametrize("L", [3, 16, 63, 64, 1024])
@pytest.mark.parametrize("symmetric", [True, False])
def test_samples_match_the_published_causal_formula(L, symmetric):
    x = 2 * np.pi * np.arange(L) / (L - 1)
    ref = sum((-1) ** i * a * np.cos(i * x) for i, a in enumerate(_A))
    assert get_window_samples(WindowKind.FLATTOP, L, symmetric=symmetric) == pytest.approx(list(ref), abs=1e-12)


@pytest.mark.parametrize("L", [64, 256, 1024])
def test_flat_main_lobe_low_sidelobes_and_first_null(L):
    w = np.array(get_window_samples(WindowKind.FLATTOP, L))
    N = 1 << 18
    H = np.abs(np.fft.rfft(w, N)) / abs(w.sum())
    half_bin = N // (2 * L)
    assert np.max(np.abs(20 * np.log10(H[: half_bin + 1]))) < 0.01  # scalloping, dB
    k = int(np.argmax(H < 0.5))
    while H[k + 1] < H[k]:
        k += 1
    info = analyze_window(WindowKind.FLATTOP, L)
    assert k / N * (L - 1) == pytest.approx(info.null_F_factor, rel=0.04)
    assert 20 * np.log10(H[k:].max()) < -87.0
    assert info.coherent_gain == pytest.approx(w.sum() / L)


@pytest.mark.parametrize("F", [0.2, 0.2 + 0.5 / 256, 0.2 + 0.27 / 256])
def test_amplitude_read_from_a_dft_line_is_right_even_between_bins(F):
    L, N = 256, 256
    w = np.array(get_window_samples(WindowKind.FLATTOP, L))
    X = np.abs(np.fft.fft(w * 3.0 * np.cos(2 * math.pi * F * np.arange(L)), N))
    k = int(np.argmax(X[: N // 2]))
    res = solve_inverse_spectrum(N=N, peaks=[(k, float(X[k]))], L_hint=L, window_hint=WindowKind.FLATTOP)
    assert res.tones[0].amplitude == pytest.approx(3.0, rel=2e-3)


def test_too_short_windows_are_refused():
    for L in (2,):
        with pytest.raises(SignalsError):
            get_window_samples(WindowKind.FLATTOP, L)


@pytest.mark.parametrize("kind", [WindowKind.BLACKMAN, WindowKind.KAISER, WindowKind.FLATTOP])
def test_reading_L_from_a_null_fails_instead_of_assuming_N(kind):
    with pytest.raises(SignalsError):
        solve_inverse_spectrum(N=1000, peaks=[(100, 10.0)], nulls=[130], window_hint=kind)
