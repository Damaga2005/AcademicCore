# SPDX-License-Identifier: MIT
"""Comprehensive Test Suite for Interactive Fourier Synthesizer & Gibbs Phenomenon (Module 3)."""

import math

import pytest
from PySide6.QtCore import Qt

from academic_core.domain.engineering.signals.audio_lab import AudioPlaybackService
from academic_core.domain.engineering.signals.fourier_synth import (
    GIBBS_CONSTANT,
    GIBBS_OVERSHOOT_PERCENT,
    FourierSeriesSynthesizer,
    GaborUncertaintyEngine,
    GibbsAnalysisReport,
    HarmonicComponent,
    SmoothingWindow,
    WaveformPreset,
)
from academic_core.ui.signals_lab import SignalsLabPanel
from academic_core.ui.signals_plots import (
    GibbsOscilloscopeWidget,
    HarmonicBarPlotWidget,
)


def test_fourier_preset_harmonics():
    """Verify analytical Fourier series coefficients for standard waveforms."""
    f0 = 440.0
    k_max = 10

    # 1. Square Wave: b_k = 4 / (pi * k) for odd k, 0 for even k
    a0, h_sq = FourierSeriesSynthesizer.get_preset_harmonics(
        WaveformPreset.SQUARE, f0=f0, max_harmonics_K=k_max, amplitude=1.0
    )
    assert a0 == 0.0
    assert len(h_sq) == 10
    # k=1: b1 = 4/pi ~ 1.2732
    assert math.isclose(h_sq[0].b_k, 4.0 / math.pi, rel_tol=1e-4)
    # k=2: b2 = 0
    assert h_sq[1].b_k == 0.0
    # k=3: b3 = 4/(3*pi) ~ 0.4244
    assert math.isclose(h_sq[2].b_k, 4.0 / (3.0 * math.pi), rel_tol=1e-4)

    # 2. Sawtooth Wave: b_k = (2 / (pi * k)) * (-1)^(k+1)
    a0_saw, h_saw = FourierSeriesSynthesizer.get_preset_harmonics(
        WaveformPreset.SAWTOOTH, f0=f0, max_harmonics_K=k_max, amplitude=1.0
    )
    assert a0_saw == 0.0
    assert math.isclose(h_saw[0].b_k, 2.0 / math.pi, rel_tol=1e-4)
    assert math.isclose(h_saw[1].b_k, -2.0 / (2.0 * math.pi), rel_tol=1e-4)

    # 3. Triangle Wave: b_k = (8 / (pi^2 * k^2)) * (-1)^((k-1)/2)
    a0_tri, h_tri = FourierSeriesSynthesizer.get_preset_harmonics(
        WaveformPreset.TRIANGLE, f0=f0, max_harmonics_K=k_max, amplitude=1.0
    )
    assert a0_tri == 0.0
    assert math.isclose(h_tri[0].b_k, 8.0 / (math.pi * math.pi), rel_tol=1e-4)
    assert h_tri[1].b_k == 0.0
    assert math.isclose(h_tri[2].b_k, -8.0 / (9.0 * math.pi * math.pi), rel_tol=1e-4)


def test_gibbs_phenomenon_analysis():
    """Verify Wilbraham-Gibbs constant and overshoot measurement for square wave."""
    # Wilbraham-Gibbs constant G ~ 0.58948987, theoretical overshoot ~ 8.948987%
    assert 0.589 < GIBBS_CONSTANT < 0.590
    assert math.isclose(GIBBS_OVERSHOOT_PERCENT, 8.948987, rel_tol=1e-4)

    f0 = 200.0
    K = 15
    report = FourierSeriesSynthesizer.analyze_gibbs(
        preset=WaveformPreset.SQUARE, f0=f0, num_harmonics_K=K, amplitude=1.0, smoothing=SmoothingWindow.NONE
    )
    assert report.has_gibbs_ripple is True
    # Measured overshoot should be close to 8.95% (typically 8.5% - 9.5% with K=15 discrete quad)
    assert 8.0 < report.measured_overshoot_pct < 10.0
    # Peak time should be close to T0 / (2 * K)
    assert math.isclose(report.measured_peak_time_sec, report.theoretical_peak_time_sec, rel_tol=0.25)


def test_lanczos_sigma_smoothing():
    """Verify that Lanczos sigma-approximation drastically reduces the Gibbs ripple."""
    f0 = 200.0
    K = 15

    # 1. Without smoothing
    rep_raw = FourierSeriesSynthesizer.analyze_gibbs(
        preset=WaveformPreset.SQUARE, f0=f0, num_harmonics_K=K, amplitude=1.0, smoothing=SmoothingWindow.NONE
    )
    # 2. With Lanczos smoothing
    rep_lanczos = FourierSeriesSynthesizer.analyze_gibbs(
        preset=WaveformPreset.SQUARE, f0=f0, num_harmonics_K=K, amplitude=1.0, smoothing=SmoothingWindow.LANCZOS_SIGMA
    )

    # Overshoot should drop dramatically (e.g. from ~8.95% down to < 2.0%)
    assert rep_lanczos.measured_overshoot_pct < 3.0
    assert rep_lanczos.attenuation_at_peak_pct > 65.0


def test_audio_timbre_synthesis():
    """Verify audio waveform generation for Fourier harmonic series."""
    f0 = 440.0
    a0, harmonics = FourierSeriesSynthesizer.get_preset_harmonics(
        WaveformPreset.SQUARE, f0=f0, max_harmonics_K=11, amplitude=1.0
    )
    audio = FourierSeriesSynthesizer.synthesize_audio_timbre(
        a0, harmonics, f0=f0, duration_s=0.05, sample_rate=44100, smoothing=SmoothingWindow.NONE
    )
    assert len(audio) == int(round(0.05 * 44100))
    # Normalized within [-0.85, 0.85]
    assert max(abs(s) for s in audio) <= 0.85001


def test_gabor_heisenberg_uncertainty():
    """Verify the Gabor-Heisenberg uncertainty relation Delta_t * Delta_f >= 1 / (4*pi)."""
    # 1. Gaussian window
    N = 65
    sigma = 10.0
    gauss = [math.exp(-0.5 * ((i - 32) / sigma) ** 2) for i in range(N)]
    rep_gauss = GaborUncertaintyEngine.calculate_uncertainty(gauss, sample_rate=44100.0)

    # Uncertainty product must be >= theoretical minimum 1 / (4*pi) ~ 0.079577
    theo_min = 1.0 / (4.0 * math.pi)
    assert rep_gauss.uncertainty_product >= theo_min * 0.99
    # Gaussian achieves relative efficiency very close to 1.0
    assert 0.95 <= rep_gauss.relative_efficiency <= 1.25


def test_fourier_synth_plot_widgets(qtbot):
    """Verify HarmonicBarPlotWidget and GibbsOscilloscopeWidget painting and updating."""
    # 1. HarmonicBarPlotWidget
    h_bar = HarmonicBarPlotWidget()
    qtbot.addWidget(h_bar)
    h_bar.resize(320, 240)
    harmonics_data = [(k, k * 440.0, 1.0 / k) for k in range(1, 10)]
    h_bar.set_harmonics(harmonics_data, a0=0.0, f0=440.0)
    h_bar.show()

    # 2. GibbsOscilloscopeWidget
    gibbs_w = GibbsOscilloscopeWidget()
    qtbot.addWidget(gibbs_w)
    gibbs_w.resize(320, 240)
    t_pts = [i * 0.001 for i in range(100)]
    y_tr = [math.sin(2.0 * math.pi * 50.0 * t) for t in t_pts]
    gibbs_w.set_data(
        t_points=t_pts,
        y_truncated=y_tr,
        y_smoothed=y_tr,
        y_ideal=y_tr,
        peak_t=0.005,
        peak_val=1.089,
        nominal_plateau=1.0,
        overshoot_pct=8.95,
        num_harmonics_K=11,
    )
    gibbs_w.show()


def test_signals_lab_tab12_ui_integration(qtbot, monkeypatch):
    """Verify SignalsLabPanel Tab 12 creation, preset switching, and Gibbs analysis."""
    monkeypatch.setattr(AudioPlaybackService, "play_samples", lambda *a, **k: True)
    monkeypatch.setattr(AudioPlaybackService, "play_wav_bytes", lambda *a, **k: True)

    panel = SignalsLabPanel()
    qtbot.addWidget(panel)
    panel.resize(900, 650)

    # 1. Verify Tab 12 exists and is selected
    assert panel.tabs.count() == 12
    assert "12. Síntesis de Fourier" in panel.tabs.tabText(11)
    panel.tabs.setCurrentIndex(11)

    # 2. Test changing presets
    panel.combo_fourier_preset.setCurrentIndex(1)  # Sawtooth
    panel.spin_fourier_k.setValue(9)
    panel._run_fourier_synth_analysis()
    html_out = panel.txt_fourier_res.toHtml()
    assert "Diente de Sierra" in html_out
    assert "Parseval" in html_out

    # 3. Test Lanczos smoothing toggle
    panel.combo_fourier_smooth.setCurrentIndex(1)  # Lanczos
    panel._run_fourier_synth_analysis()
    html_smooth = panel.txt_fourier_res.toHtml()
    assert "Lanczos" in html_smooth

    # 4. Test Audio Listen triggers
    panel._play_fourier_audio(smoothed=False)
    panel._play_fourier_audio(smoothed=True)
