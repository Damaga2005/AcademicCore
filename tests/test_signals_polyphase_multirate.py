# SPDX-License-Identifier: MIT
"""Tests de multirrate polifasico (polyphase_multirate.py).

Oraculo independiente: el camino directo (convolucion completa +
submuestreo / insercion de ceros) calculado en el propio test con
backend.convolve, sin usar las funciones polifasicas bajo prueba.
"""

import math

import pytest

from academic_core.domain.circuits.signals.backend import backend
from academic_core.domain.circuits.signals.fir_design import design_fir_window
from academic_core.domain.circuits.signals.library import cosine_n
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind
from academic_core.domain.circuits.signals.polyphase_multirate import (
    characterize_multirate,
    downsample_polyphase,
    downsample_polyphase_signal,
    polyphase_decomposition,
    polyphase_reconstruction,
    resample_polyphase,
    upsample_polyphase,
    upsample_polyphase_signal,
)
from academic_core.domain.circuits.signals.template import FilterType
from academic_core.domain.circuits.signals.windows import WindowKind


def _signal(n=60):
    return [math.cos(0.3 * i) + 0.5 * math.sin(1.7 * i) for i in range(n)]


def _lp(cutoff, taps=21):
    return design_fir_window(cutoff, taps, WindowKind.HAMMING, FilterType.LOWPASS).b_coefficients


def test_polyphase_decomposition_reconstruction_roundtrip():
    h = [float(i + 1) for i in range(17)]
    for factor in (2, 3, 4, 5, 16, 17, 20):
        branches = polyphase_decomposition(h, factor)
        assert len(branches) == factor
        assert polyphase_reconstruction(branches) == h
    with pytest.raises(Exception):
        polyphase_decomposition(h, 0)


def test_downsample_polyphase_matches_direct_all_phases():
    x = _signal()
    h = _lp(0.16)
    full = backend.convolve(x, h)
    for M in (2, 3, 4, 5):
        for phase in range(M):
            y = downsample_polyphase(x, h, M, phase=phase)
            ref = [full[n] for n in range(phase, len(full), M)]
            assert len(y) == len(ref)
            assert max(abs(a - b) for a, b in zip(y, ref)) < 1e-12


def test_upsample_polyphase_matches_direct():
    x = _signal(40)
    h = _lp(0.16)
    for L in (2, 3, 4):
        z = []
        for v in x:
            z.append(v)
            z.extend([0.0] * (L - 1))
        ref = backend.convolve(z, h)
        y = upsample_polyphase(x, h, L)
        assert len(y) == len(ref) == len(z) + len(h) - 1
        assert max(abs(a - b) for a, b in zip(y, ref)) < 1e-12


def test_resample_polyphase_matches_direct():
    x = _signal()
    h = _lp(0.16)
    for (L, M) in ((3, 2), (2, 3), (5, 4)):
        z = []
        for v in x:
            z.append(v)
            z.extend([0.0] * (L - 1))
        full = backend.convolve(z, h)
        ref = [full[n] for n in range(0, len(full), M)]
        y = resample_polyphase(x, h, L, M, phase=0)
        assert len(y) == len(ref)
        assert max(abs(a - b) for a, b in zip(y, ref)) < 1e-12


def test_downsample_polyphase_antialias_attenuation_measured():
    # Tono por encima del nuevo Nyquist (F=0.4, M=2 -> nuevo Nyquist 0.25):
    # con filtro anti-aliasing la RMS de salida cae mucho mas que sin el.
    fm = 1000.0
    sig = cosine_n(A=1.0, F=0.4, count=200, fm=fm)
    x = [float(v) for v in sig.values]
    h = _lp(0.25, taps=41)
    y_filt = downsample_polyphase(x, h, 2)
    y_raw = downsample_polyphase(x, [1.0], 2)
    rms = lambda v: math.sqrt(sum(t * t for t in v[20:]) / len(v[20:]))
    rep = characterize_multirate("downsample", 2, h, 0.4, y_filt, y_filt, rms(x))
    assert rep.direct_vs_polyphase_max_abs_diff == 0.0
    assert rms(y_filt) < 0.2 * rms(y_raw)
    assert rep.alias_or_image_attenuation_db < -12.0
    assert rep.group_delay_samples == 20.0


def test_upsample_polyphase_image_attenuation_measured():
    fm = 1000.0
    sig = cosine_n(A=1.0, F=0.1, count=100, fm=fm)
    x = [float(v) for v in sig.values]
    h = design_fir_window(0.16, 31, WindowKind.HAMMING, FilterType.LOWPASS).b_coefficients
    # Ganancia L en el filtro de interpolacion (como el diezmado directo).
    h = [v * 3 for v in h]
    y = upsample_polyphase(x, h, 3)
    z = []
    for v in x:
        z.extend([v, 0.0, 0.0])
    ref = backend.convolve(z, h)
    rep = characterize_multirate("upsample", 3, h, 0.1, ref, y, 1.0)
    assert rep.direct_vs_polyphase_max_abs_diff < 1e-12
    # La imagen en F=1/3 del tono interpolado esta muy atenuada.
    assert rep.alias_or_image_attenuation_db < -20.0


def test_polyphase_signal_wrappers_preserve_rate():
    sig = cosine_n(A=1.0, F=0.05, count=90, fm=900.0)
    h_down = _lp(0.25, taps=21)
    down = downsample_polyphase_signal(sig, h_down, 3)
    assert down.fm == pytest.approx(300.0)
    assert down.axis.step == pytest.approx(sig.axis.step * 3)
    assert down.axis.origin == sig.axis.origin
    assert down.axis.count == 30
    h_up = _lp(0.16, taps=21)
    up = upsample_polyphase_signal(sig, h_up, 2)
    assert up.fm == pytest.approx(1800.0)
    assert up.axis.count == 180


def test_polyphase_validation():
    with pytest.raises(Exception):
        downsample_polyphase([1.0, 2.0], [1.0], 0)
    with pytest.raises(Exception):
        downsample_polyphase([1.0, 2.0], [1.0], 2, phase=2)
    with pytest.raises(Exception):
        upsample_polyphase([1.0], [], 2)
    with pytest.raises(Exception):
        resample_polyphase([1.0], [1.0], 0, 2)
    # Senal construida a mano para comprobar el tipo devuelto.
    s = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=3, unit="samples"), values=(1.0, 2.0, 3.0), fm=100.0)
    assert downsample_polyphase_signal(s, [1.0], 2).values == (1.0, 3.0)