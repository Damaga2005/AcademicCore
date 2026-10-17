# SPDX-License-Identifier: MIT
"""Unit and UI test suite for Transfer Functions (Z and S), Fourier Series, and SignalsLabPanel."""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.application.signals_service import SignalsService
from academic_core.domain.engineering.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionS,
    TransferFunctionZ,
    find_polynomial_roots,
)
from academic_core.ui.signals_lab import SignalsLabPanel


# ---------------------------------------------------------------------------
# Polynomial Root Finding Tests
# ---------------------------------------------------------------------------

def test_find_polynomial_roots_linear_quadratic_and_higher():
    # 1. Linear: 2*z - 6 = 0 -> z = 3
    r_lin = find_polynomial_roots([2.0, -6.0])
    assert len(r_lin) == 1
    assert r_lin[0].real == pytest.approx(3.0)

    # 2. Quadratic: z^2 - 5z + 6 = 0 -> z = 2, 3
    r_quad = find_polynomial_roots([1.0, -5.0, 6.0])
    assert len(r_quad) == 2
    roots_re = sorted([r.real for r in r_quad])
    assert roots_re[0] == pytest.approx(2.0)
    assert roots_re[1] == pytest.approx(3.0)

    # 3. Complex conjugate: z^2 + 1 = 0 -> z = +j, -j
    r_comp = find_polynomial_roots([1.0, 0.0, 1.0])
    assert len(r_comp) == 2
    assert sorted([r.imag for r in r_comp]) == pytest.approx([-1.0, 1.0])

    # 4. Pure delay: z^3 = 0 -> triple root at z = 0
    r_cub = find_polynomial_roots([1.0, 0.0, 0.0, 0.0])
    assert len(r_cub) == 3
    for r in r_cub:
        assert abs(r) == pytest.approx(0.0, abs=1e-6)


# ---------------------------------------------------------------------------
# Discrete Transfer Function H(z) Tests
# ---------------------------------------------------------------------------

def test_transfer_function_z_first_order_exponential():
    """H(z) = 1 / (1 - 0.5 * z^-1).

    Zero at z = 0, Pole at z = 0.5.
    Stable: True. Impulse response h[n] = (0.5)^n.
    """
    tf = TransferFunctionZ(b=[1.0], a=[1.0, -0.5])
    assert tf.order_M == 0
    assert tf.order_N == 1

    poles = tf.poles()
    assert len(poles) == 1
    assert poles[0].real == pytest.approx(0.5)
    assert poles[0].imag == pytest.approx(0.0)

    assert tf.is_stable is True
    assert tf.roc_infimum == pytest.approx(0.5)

    # Impulse response h[n] = [1.0, 0.5, 0.25, 0.125, ...]
    h = tf.impulse_response(length=6)
    expected_h = [1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125]
    for actual, exp in zip(h, expected_h):
        assert actual == pytest.approx(exp, abs=1e-5)

    # Step response s[n] = (1 - 0.5^(n+1)) / (1 - 0.5) = 2 - 0.5^n
    s = tf.step_response(length=5)
    expected_s = [1.0, 1.5, 1.75, 1.875, 1.9375]
    for actual, exp in zip(s, expected_s):
        assert actual == pytest.approx(exp, abs=1e-5)


def test_transfer_function_z_unstable_system():
    """H(z) = 1 / (1 - 1.25 * z^-1).

    Pole at z = 1.25 (|p| > 1) -> Unstable!
    """
    tf = TransferFunctionZ(b=[1.0], a=[1.0, -1.25])
    assert tf.is_stable is False
    assert tf.roc_infimum == pytest.approx(1.25)


def test_transfer_function_z_bode_plot_data():
    """H(z) = 1 + z^-1 (Simple moving average).

    Zero at z = -1 (Normalized frequency F = 0.5).
    Magnitude at F = 0 is 2.0 (6.02 dB), magnitude at F = 0.5 is 0.0 (-inf dB).
    """
    tf = TransferFunctionZ(b=[1.0, 1.0], a=[1.0], fm_hz=1000.0)
    bode = tf.frequency_response(num_points=101)

    assert len(bode.freqs_norm) == 101
    assert bode.freqs_norm[0] == pytest.approx(0.0)
    assert bode.freqs_norm[-1] == pytest.approx(0.5)

    # Gain at DC (F = 0)
    assert bode.mag_linear[0] == pytest.approx(2.0, abs=1e-4)
    assert bode.mag_db[0] == pytest.approx(20.0 * math.log10(2.0), abs=1e-3)

    # Null at Nyquist (F = 0.5)
    assert bode.mag_linear[-1] == pytest.approx(0.0, abs=1e-4)

    # Check plot payload structure
    pz_data = tf.pole_zero_plot_data(circle_points=32)
    assert pz_data.is_stable is True
    assert len(pz_data.unit_circle) == 33


# ---------------------------------------------------------------------------
# Continuous Transfer Function H(s) Tests
# ---------------------------------------------------------------------------

def test_transfer_function_s_butterworth_second_order():
    """H(s) = w0^2 / (s^2 + sqrt(2)*w0*s + w0^2).

    w0 = 100 rad/s.
    Poles at s = (-100 / sqrt(2)) * (1 +/- j).
    Stable: True (real parts negative).
    Magnitude at s = j*w0 is 1 / sqrt(2) (-3 dB).
    """
    w0 = 100.0
    num = [w0 * w0]
    den = [1.0, math.sqrt(2.0) * w0, w0 * w0]

    tf_s = TransferFunctionS(num=num, den=den)
    assert tf_s.is_stable is True

    poles = tf_s.poles()
    assert len(poles) == 2
    for p in poles:
        assert p.real == pytest.approx(-w0 / math.sqrt(2.0), abs=1e-3)

    # Evaluate at cut-off w = w0
    H_cutoff = tf_s.evaluate_s(complex(0.0, w0))
    assert abs(H_cutoff) == pytest.approx(1.0 / math.sqrt(2.0), abs=1e-4)


# ---------------------------------------------------------------------------
# Fourier Series Analyzer Tests
# ---------------------------------------------------------------------------

def test_fourier_series_square_wave():
    """Square wave with amplitude 1.0 and period T0 = 0.02 s (f0 = 50 Hz).

    - DC component c_0 = 0.
    - Odd harmonics c_k = 2 / (j * pi * k).
    - Parseval total power P_avg = 1.0.
    """
    T0 = 0.02

    def square_fn(t: float) -> float:
        t_mod = t % T0
        return 1.0 if t_mod < (T0 / 2.0) else -1.0

    analyzer = FourierSeriesAnalyzer(T0=T0)
    report = analyzer.analyze_function(func=square_fn, max_harmonic_K=9, quad_points=2000)

    assert report.f0 == pytest.approx(50.0)
    assert abs(report.dc_component) < 1e-4

    # Check fundamental harmonic |c_1| = 2 / pi = 0.6366
    c1 = [ck for k, ck in report.c_k if k == 1][0]
    assert abs(c1) == pytest.approx(2.0 / math.pi, abs=1e-2)

    # Even harmonic k = 2 must be approximately 0
    c2 = [ck for k, ck in report.c_k if k == 2][0]
    assert abs(c2) < 1e-3

    # Check Parseval sum convergence towards 1.0
    assert report.total_power_parseval > 0.85
    assert report.total_power_parseval < 1.05


# ---------------------------------------------------------------------------
# SignalsService Application Facade Integration Tests
# ---------------------------------------------------------------------------

def test_signals_service_transfer_function_and_fourier_facade():
    svc = SignalsService()

    # Z-domain analysis
    z_res = svc.analyze_transfer_function_z(b=[1.0, -1.0], a=[1.0, -0.9], fm_hz=8000.0)
    assert z_res["is_stable"] is True
    assert z_res["roc_infimum"] == pytest.approx(0.9)
    assert "bode" in z_res
    assert "pole_zero_plot" in z_res

    # S-domain analysis
    s_res = svc.analyze_transfer_function_s(num=[10.0], den=[1.0, 10.0])
    assert s_res["is_stable"] is True
    assert len(s_res["poles"]) == 1

    # Fourier series analysis
    f_res = svc.analyze_fourier_series(func=lambda t: 5.0, T0=1.0, max_harmonic=3)
    assert f_res.dc_component == pytest.approx(5.0)


# ---------------------------------------------------------------------------
# SignalsLabPanel UI Widget Tests
# ---------------------------------------------------------------------------

def test_signals_lab_panel_ui_creation(qtbot):
    panel = SignalsLabPanel()
    qtbot.addWidget(panel)

    assert panel.tabs.count() == 12
    assert panel.tabs.tabText(0) == "1. Muestreo y Aliasing"
    assert panel.tabs.tabText(1) == "2. Sistemas LTI y Plano Z"
    assert panel.tabs.tabText(2) == "3. Convolución"
    assert panel.tabs.tabText(3) == "4. Diseño de Filtros"
    assert panel.tabs.tabText(4) == "5. Radar y Filtro Adaptado"
    assert panel.tabs.tabText(5) == "6. Cuantización ADC"
    assert panel.tabs.tabText(6) == "7. Modulación y FDM"
    assert "8. TRS: Constelaciones I/Q y BER" in panel.tabs.tabText(7)
    assert "9. TRS: Banda Base y Ojo" in panel.tabs.tabText(8)
    assert "10. TRS: Ruido y Enlace RF" in panel.tabs.tabText(9)
    assert "11. Laboratorio Acústico" in panel.tabs.tabText(10)
    assert "12. Síntesis de Fourier" in panel.tabs.tabText(11)

    # Test interactive execution of Sampling tab
    panel.tabs.setCurrentIndex(0)
    panel.spin_f1.setValue(120.0)
    panel.spin_fs.setValue(500.0)
    panel._run_sampling_analysis()
    assert "Informe de Muestreo" in panel.txt_sampling_res.toPlainText() or len(panel.txt_sampling_res.toHtml()) > 50
    assert len(panel.plot_sampling.series) == 1
    assert panel.plot_sampling.envelope_curve is not None

    # Test interactive execution of LTI Z-Plane tab
    panel.tabs.setCurrentIndex(1)
    panel.edit_b.setText("1.0, -0.5")
    panel.edit_a.setText("1.0, -0.7")
    panel._run_lti_analysis()
    assert "Análisis de Sistema Discreto" in panel.txt_lti_res.toPlainText() or len(panel.txt_lti_res.toHtml()) > 50
    assert len(panel.plot_lti_zplane.poles) >= 1

    # Test interactive execution of Convolution tab
    panel.tabs.setCurrentIndex(2)
    panel.edit_conv_x.setText("1.0, 1.0, 1.0")
    panel.edit_conv_h.setText("0.5, 0.5")
    panel._run_convolution()
    assert len(panel.plot_conv.series) == 1
    assert len(panel.plot_conv.series[0][2]) == 4  # 3 + 2 - 1 = 4

    # Test interactive execution of Filter Design tab
    panel.tabs.setCurrentIndex(3)
    panel._run_filter_design()
    assert len(panel.txt_filter_res.toHtml()) > 50
    assert len(panel.plot_filter.freqs_F) == 128
    assert len(panel.plot_filter.mag_db) == 128

    # Test interactive execution of Radar tab
    panel.tabs.setCurrentIndex(4)
    panel._run_radar_detection()
    assert len(panel.txt_radar_res.toHtml()) > 50
    assert len(panel.plot_radar.tau_samples) > 0
    assert panel.plot_radar.peak_delay is not None

    # Test interactive execution of Quantization tab
    panel.tabs.setCurrentIndex(5)
    panel.spin_bits.setValue(4)
    panel._run_quantization()
    assert "SQNR" in panel.txt_quant_res.toHtml()
    assert panel.plot_quant.num_bits == 4

    # Test interactive execution of FDM tab
    panel.tabs.setCurrentIndex(6)
    panel._run_fdm()
    assert "FDM" in panel.txt_fdm_res.toHtml()
    assert len(panel.plot_fdm.channels) == 3


def test_signals_plots_widgets_and_svg_export(qtbot):
    from academic_core.ui.signals_plots import (
        BodePlotWidget,
        ConvolutionRegimesPlotWidget,
        CorrelationRadarPlotWidget,
        FDMSpectrumPlotWidget,
        FrequencyResponsePlotWidget,
        PoleZeroPlotWidget,
        QuantizationPlotWidget,
        SamplingSpectrumPlotWidget,
        SpectrogramPlotWidget,
        StemPlotWidget,
        WindowedSpectrumPlotWidget,
        export_bode_svg,
        export_convolution_regimes_svg,
        export_fdm_spectrum_svg,
        export_frequency_response_svg,
        export_pole_zero_svg,
        export_quantization_svg,
        export_radar_correlation_svg,
        export_sampling_spectrum_svg,
        export_spectrogram_svg,
        export_stem_svg,
        export_windowed_spectrum_svg,
    )

    # 1. PoleZeroPlotWidget rendering & SVG
    pz = PoleZeroPlotWidget()
    qtbot.addWidget(pz)
    pz.resize(300, 300)
    pz.set_data(poles=[complex(0.5, 0.5), complex(0.5, -0.5)], zeros=[complex(-1.0, 0.0)], roc_radius=math.sqrt(0.5))
    pz.repaint()

    svg_pz = export_pole_zero_svg(
        poles=[complex(0.5, 0.5), complex(0.5, -0.5)],
        zeros=[complex(-1.0, 0.0)],
        roc_radius=math.sqrt(0.5),
    )
    assert "<svg" in svg_pz and "</svg>" in svg_pz

    # 2. StemPlotWidget rendering & SVG
    stem = StemPlotWidget()
    qtbot.addWidget(stem)
    stem.resize(400, 200)
    stem.set_discrete_series("s[n]", [0, 1, 2, 3], [1.0, 2.0, -1.0, 0.5])
    stem.add_series("h[n]", [0, 1, 2], [0.5, 1.0, 0.5])
    stem.repaint()

    svg_stem = export_stem_svg([0, 1, 2], [1.0, 0.5, -0.5])
    assert "<svg" in svg_stem and "</svg>" in svg_stem

    # 3. FrequencyResponsePlotWidget rendering & SVG
    freq_plot = FrequencyResponsePlotWidget()
    qtbot.addWidget(freq_plot)
    freq_plot.resize(400, 200)
    freq_plot.set_response([0.0, 0.25, 0.5], [0.0, -6.0, -40.0], template_bounds=(0.2, 0.3, 1.0, 30.0))
    freq_plot.repaint()

    svg_freq = export_frequency_response_svg([0.0, 0.25, 0.5], [0.0, -6.0, -40.0], template_bounds=(0.2, 0.3, 1.0, 30.0))
    assert "<svg" in svg_freq and "</svg>" in svg_freq

    # 4. SamplingSpectrumPlotWidget rendering & SVG
    samp_plot = SamplingSpectrumPlotWidget()
    qtbot.addWidget(samp_plot)
    samp_plot.resize(400, 200)
    samp_plot.set_parameters(f_max=150.0, fs=400.0, reconstructor="ideal_sinc")
    samp_plot.repaint()

    svg_samp = export_sampling_spectrum_svg(f_max=150.0, fs=400.0)
    assert "<svg" in svg_samp and "</svg>" in svg_samp

    # 5. BodePlotWidget rendering & SVG
    bode_plot = BodePlotWidget()
    qtbot.addWidget(bode_plot)
    bode_plot.resize(400, 240)
    bode_plot.set_bode([0.0, 0.25, 0.5], [0.0, -3.0, -20.0], [0.0, -45.0, -90.0])
    bode_plot.repaint()

    svg_bode = export_bode_svg([0.0, 0.25, 0.5], [0.0, -3.0, -20.0], [0.0, -45.0, -90.0])
    assert "<svg" in svg_bode and "</svg>" in svg_bode

    # 6. WindowedSpectrumPlotWidget rendering & SVG
    win_plot = WindowedSpectrumPlotWidget()
    qtbot.addWidget(win_plot)
    win_plot.resize(400, 200)
    win_plot.set_window_spectrum([0.0, 0.1, 0.2], [0.0, -13.3, -40.0], window_name="Hamming", sidelobe_db=-42.7)
    win_plot.repaint()

    svg_win = export_windowed_spectrum_svg([0.0, 0.1, 0.2], [0.0, -13.3, -40.0])
    assert "<svg" in svg_win and "</svg>" in svg_win

    # 7. QuantizationPlotWidget rendering & SVG
    q_plot = QuantizationPlotWidget()
    qtbot.addWidget(q_plot)
    q_plot.resize(400, 240)
    q_plot.set_quantizer(num_bits=3, v_max=1.0, mid_tread=True)
    q_plot.repaint()

    svg_q = export_quantization_svg(num_bits=3, v_max=1.0)
    assert "<svg" in svg_q and "</svg>" in svg_q

    # 8. FDMSpectrumPlotWidget rendering & SVG
    fdm_plot = FDMSpectrumPlotWidget()
    qtbot.addWidget(fdm_plot)
    fdm_plot.resize(400, 200)
    fdm_plot.set_channels([("Ch1", 50.0, 10.0, None), ("Ch2", 80.0, 15.0, None)])
    fdm_plot.repaint()

    svg_fdm = export_fdm_spectrum_svg([("Ch1", 50.0, 10.0), ("Ch2", 80.0, 15.0)])
    assert "<svg" in svg_fdm and "</svg>" in svg_fdm

    # 9. ConvolutionRegimesPlotWidget rendering & SVG
    conv_r_plot = ConvolutionRegimesPlotWidget()
    qtbot.addWidget(conv_r_plot)
    conv_r_plot.resize(400, 200)
    conv_r_plot.set_convolution_data([0, 1, 2, 3], [0.0, 1.0, 2.0, 1.0], [{"start": 0, "end": 1}, {"start": 2, "end": 3}])
    conv_r_plot.repaint()

    svg_cr = export_convolution_regimes_svg([0, 1, 2, 3], [0.0, 1.0, 2.0, 1.0], [{"start": 0, "end": 1}, {"start": 2, "end": 3}])
    assert "<svg" in svg_cr and "</svg>" in svg_cr

    # 10. CorrelationRadarPlotWidget rendering & SVG
    radar_plot = CorrelationRadarPlotWidget()
    qtbot.addWidget(radar_plot)
    radar_plot.resize(400, 200)
    radar_plot.set_correlation([0, 1, 2, 3, 4], [0.1, 0.2, 0.95, 0.2, 0.1], peak_delay=2, threshold=0.5)
    radar_plot.repaint()

    svg_radar = export_radar_correlation_svg([0, 1, 2, 3, 4], [0.1, 0.2, 0.95, 0.2, 0.1], peak_delay=2, threshold=0.5)
    assert "<svg" in svg_radar and "</svg>" in svg_radar
    assert "Objetivo: τ = 2" in svg_radar

    # 11. SpectrogramPlotWidget rendering & SVG
    spec_plot = SpectrogramPlotWidget()
    qtbot.addWidget(spec_plot)
    spec_plot.resize(400, 200)
    spec_mat = [[-60.0, -20.0, 0.0], [-50.0, -10.0, -5.0]]
    spec_plot.set_spectrogram(times=[0.0, 0.1, 0.2], freqs=[100.0, 200.0], matrix_db=spec_mat)
    spec_plot.repaint()

    svg_spec = export_spectrogram_svg([0.0, 0.1, 0.2], [100.0, 200.0], spec_mat)
    assert "<svg" in svg_spec and "</svg>" in svg_spec

