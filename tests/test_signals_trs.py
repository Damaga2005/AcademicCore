# SPDX-License-Identifier: MIT
"""Unit and acceptance test suite for TRS (Transmissió de Senyals) domain and UI."""

import math
import pytest

from academic_core.application.signals_service import SignalsService
from academic_core.domain.signals.modulation import tdm_demultiplex, tdm_multiplex
from academic_core.domain.signals.trs_analog import (
    AMReport,
    FMReport,
    analyze_am_modulation,
    analyze_fm_modulation,
    bessel_j,
    generate_am_dsb_lc,
    generate_am_dsb_sc,
    generate_fm_signal,
    demodulate_fm_signal,
    generate_ssb,
    snr_post_detection_am,
    snr_post_detection_fm,
)
from academic_core.domain.signals.trs_digital import (
    ConstellationPoint,
    EyeDiagramData,
    LineCodeType,
    ModulationKind,
    compute_ber,
    compute_ber_curve,
    compute_line_code_psd,
    generate_eye_diagram_traces,
    generate_line_code_waveform,
    get_constellation_ideal_points,
    q_func,
    raised_cosine_pulse,
    root_raised_cosine_pulse,
    shannon_spectral_efficiency,
    simulate_noisy_constellation,
)
from academic_core.domain.signals.trs_noise_link import (
    FriisCascadeReport,
    LinkBudgetParameters,
    LinkBudgetReport,
    StageNoise,
    compute_free_space_path_loss,
    compute_friis_cascade,
    compute_link_budget,
)
from academic_core.ui.signals_plots import (
    BERWaterfallPlotWidget,
    ConstellationPlotWidget,
    EyeDiagramPlotWidget,
    LinkBudgetPlotWidget,
    SmithChartPlotWidget,
    export_ber_waterfall_svg,
    export_constellation_svg,
    export_eye_diagram_svg,
    export_link_budget_svg,
    export_smith_chart_svg,
)
from PySide6.QtGui import QColor, QPixmap



# ---------------------------------------------------------------------------
# Test Suite 1: TRS Analog Modulations
# ---------------------------------------------------------------------------

def test_am_analysis_and_waveforms():
    """Verify AM DSB-LC / DSB-SC parameters, efficiency, and waveforms."""
    # 100% modulation (m = 1.0) with pure tone (Pm = 0.5)
    rep = analyze_am_modulation(ac=10.0, m=1.0, fm=5000.0, fc=100000.0, pm=0.5)
    assert rep.bandwidth_hz == 10000.0
    # eta = 0.5 / (1 + 0.5) = 1/3 ~ 33.33%
    assert rep.power_efficiency == pytest.approx(1.0 / 3.0, rel=1e-3)
    assert rep.max_rc_diagonal_clipping == pytest.approx(0.0)

    # 50% modulation (m = 0.5)
    rep50 = analyze_am_modulation(ac=10.0, m=0.5, fm=5000.0, fc=100000.0, pm=0.5)
    # eta = (0.25 * 0.5) / (1 + 0.125) = 0.125 / 1.125 = 1/9 ~ 11.11%
    assert rep50.power_efficiency == pytest.approx(1.0 / 9.0, rel=1e-3)
    # RC condition: sqrt(1 - 0.25) / (0.5 * 2 * pi * 5000)
    expected_rc = math.sqrt(0.75) / (0.5 * 2.0 * math.pi * 5000.0)
    assert rep50.max_rc_diagonal_clipping == pytest.approx(expected_rc, rel=1e-3)

    # Waveform generations
    t_vals = [k * 1e-6 for k in range(20)]
    lc_sig = generate_am_dsb_lc(ac=2.0, m=0.8, fm=1000.0, fc=10000.0, t_vals=t_vals)
    sc_sig = generate_am_dsb_sc(ac=2.0, fm=1000.0, fc=10000.0, t_vals=t_vals)
    assert len(lc_sig) == len(t_vals)
    assert len(sc_sig) == len(t_vals)

    # SSB Hilbert USB and LSB
    usb_sig = generate_ssb(ac=2.0, fm=1000.0, fc=10000.0, t_vals=t_vals, sideband="usb")
    lsb_sig = generate_ssb(ac=2.0, fm=1000.0, fc=10000.0, t_vals=t_vals, sideband="lsb")
    assert len(usb_sig) == len(t_vals)
    assert len(lsb_sig) == len(t_vals)
    # USB at t=0 should be Ac * cos(0) = 2.0
    assert usb_sig[0] == pytest.approx(2.0)
    assert lsb_sig[0] == pytest.approx(2.0)


def test_fm_analysis_carson_and_bessel():
    """Verify FM Carson bandwidth, Bessel coefficients, and de-emphasis."""
    # Bessel series check
    # J_0(0) = 1, J_1(0) = 0
    assert bessel_j(0, 0.0) == pytest.approx(1.0)
    assert bessel_j(1, 0.0) == pytest.approx(0.0)
    # J_0(2.4048) ~ 0
    assert abs(bessel_j(0, 2.4048)) < 0.01

    # FM Report with Delta_f = 75 kHz, fm = 15 kHz (Commercial FM standard)
    # beta = 75 / 15 = 5.0
    rep = analyze_fm_modulation(fc=1e8, delta_f=75e3, fm=15e3, deemphasis_tau=50e-6)
    assert rep.beta == pytest.approx(5.0)
    # Carson BT = 2 * (75 + 15) = 180 kHz
    assert rep.carson_bandwidth == pytest.approx(180000.0)
    assert rep.is_narrowband is False
    # De-emphasis improvement should be > 10 dB for 50 us tau at 15 kHz
    assert rep.deemphasis_snr_improvement_db > 10.0

    # Signal generation
    t_vals = [k * 1e-7 for k in range(50)]
    fm_sig = generate_fm_signal(ac=1.0, fc=1e6, delta_f=50e3, fm=10e3, t_vals=t_vals)
    assert len(fm_sig) == len(t_vals)

    # Post-detection SNR calculations
    snr_b = 100.0  # 20 dB linear
    snr_am = snr_post_detection_am(snr_b, m=1.0, pm=0.5)
    assert snr_am == pytest.approx(snr_b / 3.0)

    snr_fm = snr_post_detection_fm(snr_b, beta=5.0)
    # 3 * 25 * 6 * 100 = 45000 (huge FM modulation gain)
    assert snr_fm == pytest.approx(3.0 * 25.0 * 6.0 * snr_b)


# ---------------------------------------------------------------------------
# Test Suite 2: TRS Noise Models & Link Budget
# ---------------------------------------------------------------------------

def test_friis_cascade_formula():
    """Verify Friis noise factor and equivalent temperature cascade."""
    # 3-stage receiver:
    # Stage 1 (LNA): Gain = 20 dB (100 lin), NF = 2 dB (F = 1.585)
    # Stage 2 (Cable): Gain = -3 dB (0.5 lin), NF = 3 dB (F = 2.0)
    # Stage 3 (Mixer): Gain = 10 dB (10 lin), NF = 8 dB (F = 6.31)
    stages = [
        StageNoise("LNA", gain_db=20.0, noise_figure_db=2.0),
        StageNoise("Cable", gain_db=-3.0, noise_figure_db=3.0),
        StageNoise("Mixer", gain_db=10.0, noise_figure_db=8.0),
    ]
    rep = compute_friis_cascade(stages)

    assert rep.total_gain_db == pytest.approx(27.0)
    # F_casc = F1 + (F2 - 1)/G1 + (F3 - 1)/(G1*G2)
    # F1 = 10^(0.2) ~ 1.5849
    # F2 = 10^(0.3) ~ 1.9953
    # G1 = 100
    # F_casc should be dominated by F1 (~1.595)
    assert rep.cascade_noise_factor == pytest.approx(1.5849 + (1.9953 - 1.0) / 100.0 + (10**0.8 - 1.0) / 50.0, rel=1e-2)
    assert rep.cascade_noise_figure_db == pytest.approx(10.0 * math.log10(rep.cascade_noise_factor), rel=1e-3)
    assert rep.cascade_equivalent_temp_k == pytest.approx(290.0 * (rep.cascade_noise_factor - 1.0), rel=1e-3)


def test_link_budget_and_path_loss():
    """Verify free-space path loss and full Link Budget calculations."""
    # Free space loss formula: 32.44 + 20*log10(d_km) + 20*log10(f_MHz)
    # At d = 1 km, f = 1000 MHz: Lfs = 32.44 + 0 + 60 = 92.44 dB
    lfs_1k = compute_free_space_path_loss(distance_km=1.0, frequency_mhz=1000.0)
    assert lfs_1k == pytest.approx(92.44, abs=0.05)

    params = LinkBudgetParameters(
        ptx_dbm=30.0,
        gtx_dbi=15.0,
        tx_losses_db=1.0,
        distance_km=10.0,
        frequency_mhz=2400.0,
        grx_dbi=18.0,
        rx_losses_db=1.0,
        bandwidth_hz=20e6,
        rx_noise_figure_db=5.0,
        required_snr_db=10.0,
    )
    rep = compute_link_budget(params)

    # EIRP = 30 + 15 - 1 = 44 dBm
    assert rep.eirp_dbm == pytest.approx(44.0)
    # Lfs = 32.44 + 20 + 20*log10(2400) = 52.44 + 67.60 = 120.04 dB
    assert rep.free_space_loss_db == pytest.approx(120.04, abs=0.1)
    # Prx = 44 + 18 - 120.04 - 1 = -59.04 dBm
    assert rep.prx_dbm == pytest.approx(-59.04, abs=0.2)
    assert rep.link_viable is True
    assert rep.fade_margin_db > 0.0
    assert len(rep.level_waterfall) >= 6


# ---------------------------------------------------------------------------
# Test Suite 3: TRS Digital Communications & BER
# ---------------------------------------------------------------------------

def test_q_function():
    """Verify standard Gaussian Q-function values."""
    assert q_func(0.0) == pytest.approx(0.5)
    # Q(1) ~ 0.158655
    assert q_func(1.0) == pytest.approx(0.158655, rel=1e-3)
    # Q(3) ~ 0.00135
    assert q_func(3.0) == pytest.approx(0.00135, rel=1e-2)
    # Symmetry
    assert q_func(-1.0) == pytest.approx(1.0 - q_func(1.0))


def test_line_codes_and_psd():
    """Verify line code waveform generation and PSD computation."""
    bits = [1, 0, 1, 1, 0]
    for code_type in LineCodeType:
        t_vals, v_vals = generate_line_code_waveform(bits, code=code_type, samples_per_bit=16, amplitude=2.0)
        assert len(t_vals) == len(bits) * 16
        assert len(v_vals) == len(bits) * 16

    f_vals = [k * 10.0 for k in range(50)]
    psd_polar = compute_line_code_psd(LineCodeType.NRZ_POLAR, f_vals, rb=1000.0)
    psd_manch = compute_line_code_psd(LineCodeType.MANCHESTER, f_vals, rb=1000.0)
    assert len(psd_polar) == len(f_vals)
    assert len(psd_manch) == len(f_vals)
    # Manchester PSD must be zero at DC (f = 0)
    assert psd_manch[0] == pytest.approx(0.0)


def test_nyquist_pulses_and_eye_diagram():
    """Verify Raised Cosine and Root Raised Cosine pulse evaluations and singularities."""
    T = 1.0
    alpha = 0.5
    # Value at t = 0 must be 1.0 for RC
    assert raised_cosine_pulse(0.0, T, alpha) == pytest.approx(1.0)
    # Value at t = T must be 0.0 (Nyquist condition)
    assert abs(raised_cosine_pulse(1.0, T, alpha)) < 1e-6
    # Singularity at t = T / (2 * alpha) = 1.0
    assert abs(raised_cosine_pulse(1.0 / (2.0 * alpha), T, alpha)) < 1.0

    # RRC pulse at t = 0
    rrc_0 = root_raised_cosine_pulse(0.0, T, alpha)
    assert rrc_0 == pytest.approx(1.0 - alpha + (4.0 * alpha / math.pi))

    # Eye diagram generation
    eye_data = generate_eye_diagram_traces(
        bits=None,
        t_sym=1.0,
        alpha=0.35,
        samples_per_symbol=16,
        num_traces=20,
        pulse_type="rc",
    )
    assert isinstance(eye_data, EyeDiagramData)
    assert len(eye_data.traces) == 20
    assert eye_data.eye_height > 0.0
    assert eye_data.eye_width > 0.0


def test_constellations_and_ber():
    """Verify ideal constellations and theoretical BER waterfall formulas."""
    for kind in ModulationKind:
        pts = get_constellation_ideal_points(kind)
        assert len(pts) >= 2
        # Verify bits labeling
        for p in pts:
            assert isinstance(p.bits, str)
            assert isinstance(p.i, float)
            assert isinstance(p.q, float)

    # AWGN simulation
    cloud = simulate_noisy_constellation(ModulationKind.QPSK, eb_n0_db=10.0, num_symbols=50, seed=42)
    assert len(cloud) == 50

    # Analytical BER check
    # For BPSK/QPSK at Eb/N0 = 0 dB (lin = 1): Pb = Q(sqrt(2)) ~ Q(1.414) ~ 0.0786
    ber_qpsk_0 = compute_ber(ModulationKind.QPSK, 0.0)
    assert ber_qpsk_0 == pytest.approx(q_func(math.sqrt(2.0)), rel=1e-3)

    # High SNR gives very small BER
    ber_qpsk_10 = compute_ber(ModulationKind.QPSK, 10.0)
    assert ber_qpsk_10 < 1e-4

    # 16-QAM requires more power than QPSK for the same BER
    ber_16qam_10 = compute_ber(ModulationKind.QAM16, 10.0)
    assert ber_16qam_10 > ber_qpsk_10

    # BER curve
    eb_range = [0.0, 5.0, 10.0]
    curve = compute_ber_curve(ModulationKind.BPSK, eb_range)
    assert len(curve) == 3
    assert curve[0] > curve[1] > curve[2]

    # Shannon spectral efficiency
    # At Eb/N0 = -1.59 dB, efficiency is 0.0
    eta_shannon = shannon_spectral_efficiency(-2.0)
    assert eta_shannon == 0.0
    # At Eb/N0 = 10 dB, efficiency should be > 2 bit/s/Hz
    eta_10 = shannon_spectral_efficiency(10.0)
    assert eta_10 > 2.0


# ---------------------------------------------------------------------------
# Test Suite 4: TRS Graphical Widgets & Standalone SVG Exporters
# ---------------------------------------------------------------------------

def test_trs_plotting_widgets_and_svg_export(qtbot):
    """Verify instantiation, data update, and SVG export for all 5 TRS plots."""
    # 1. Constellation Widget
    w_const = ConstellationPlotWidget()
    qtbot.addWidget(w_const)
    w_const.resize(300, 300)
    ideal_pts = [("00", 0.707, 0.707), ("01", -0.707, 0.707), ("11", -0.707, -0.707), ("10", 0.707, -0.707)]
    noisy_pts = [(0.72, 0.69), (-0.68, 0.75)]
    w_const.set_constellation_data("QPSK", ideal_pts, noisy_pts, eb_n0_db=8.0, pb_theoretical=1e-3)
    svg_const = export_constellation_svg("QPSK", ideal_pts, noisy_pts, eb_n0_db=8.0)
    assert "<svg" in svg_const and "</svg>" in svg_const
    assert "Constel·lació I/Q: QPSK" in svg_const

    # 2. Eye Diagram Widget
    w_eye = EyeDiagramPlotWidget()
    qtbot.addWidget(w_eye)
    w_eye.resize(400, 200)
    t_tr = [-1.0 + 0.1 * k for k in range(21)]
    traces = [[math.cos(math.pi * t) for t in t_tr], [-math.cos(math.pi * t) for t in t_tr]]
    w_eye.set_eye_data(t_tr, traces, alpha=0.35, eye_height=0.85, eye_width=0.75, max_isi=0.15)
    svg_eye = export_eye_diagram_svg(t_tr, traces, alpha=0.35, eye_height=0.85)
    assert "<svg" in svg_eye and "</svg>" in svg_eye
    assert "Diagrama de Ojo" in svg_eye

    # 3. BER Waterfall Widget
    w_ber = BERWaterfallPlotWidget()
    qtbot.addWidget(w_ber)
    w_ber.resize(400, 250)
    from PySide6.QtGui import QColor
    w_ber.set_curve("QPSK", [0.0, 5.0, 10.0], [0.078, 0.005, 1e-5], QColor(26, 115, 232))
    w_ber.set_active_operating_point("QPSK", 5.0)
    svg_ber = export_ber_waterfall_svg({"QPSK": ([0.0, 5.0, 10.0], [0.078, 0.005, 1e-5], "#1a73e8")})
    assert "<svg" in svg_ber and "</svg>" in svg_ber
    assert "Curvas de Cascada BER" in svg_ber

    # 4. Smith Chart Widget
    w_smith = SmithChartPlotWidget()
    qtbot.addWidget(w_smith)
    w_smith.resize(300, 300)
    w_smith.set_load_impedance(r_norm=1.5, x_norm=0.8, z0=50.0)
    assert w_smith.vswr > 1.0
    assert w_smith.gamma_mag > 0.0
    svg_smith = export_smith_chart_svg(complex(1.5, 0.8), z0=50.0)
    assert "<svg" in svg_smith and "</svg>" in svg_smith
    assert "Carta de Smith" in svg_smith

    # 5. Link Budget Widget
    w_link = LinkBudgetPlotWidget()
    qtbot.addWidget(w_link)
    w_link.resize(400, 200)
    waterfall = [("P_tx", 30.0), ("EIRP", 44.0), ("P_rx", -59.0)]
    w_link.set_budget_data(waterfall, noise_floor_dbm=-110.0, sensitivity_dbm=-95.0, fade_margin_db=36.0)
    svg_link = export_link_budget_svg(waterfall, fade_margin_db=36.0)
    from PySide6.QtGui import QPixmap
    # Render all 5 widgets to QPixmap to guarantee paintEvent executes without runtime errors
    for w in [w_const, w_eye, w_ber, w_smith, w_link]:
        pm = QPixmap(w.size())
        w.render(pm)
        assert not pm.isNull()


# ---------------------------------------------------------------------------
# Test Suite 5: SignalsLabPanel UI Tab Integration
# ---------------------------------------------------------------------------

def test_signals_lab_panel_has_all_17_tabs(qtbot):
    """SignalsLabPanel exposes the 17 tabs of docs/labs/SIGNALS_UI_TABS.md, in
    order, and every page paints (SIG-GAP-03: was a 10-tab test asserting 17)."""
    from academic_core.ui.signals_lab import SignalsLabPanel

    panel = SignalsLabPanel()
    qtbot.addWidget(panel)
    panel.show()

    expected = [
        "1. Muestreo y Aliasing",
        "2. Sistemas LTI y Plano Z",
        "3. Convolución",
        "4. Diseño de Filtros",
        "5. Radar y Filtro Adaptado",
        "6. Cuantización ADC",
        "7. Modulación y FDM",
        "8. TRS: Constelaciones I/Q y BER",
        "9. TRS: Banda Base y Ojo",
        "10. TRS: Ruido y Enlace RF",
        "11. Laboratorio Acústico y Audio Real",
        "12. Síntesis de Fourier y Fenómeno de Gibbs",
        "13. Procesos, Deteccion y Estimacion",
        "14. Wiener y Filtrado Adaptativo",
        "15. Transformadas y Compresion",
        "16. OFDM, FEC y MIMO",
        "17. Sincronizacion, Sensores y Punto Fijo",
        "18. Calculadoras (C1-C25) y Prototipos",
        "19. Ejercicios y Correccion",
        "20. Practicas P0-P11 e Informes",
    ]
    assert panel.tabs.count() == len(expected)
    assert [panel.tabs.tabText(i) for i in range(panel.tabs.count())] == expected

    # Verify TRS widgets exist on panel
    assert hasattr(panel, "plot_trs_constellation")
    assert hasattr(panel, "plot_trs_ber")
    assert hasattr(panel, "plot_trs_eye")
    assert hasattr(panel, "plot_trs_link_budget")
    assert hasattr(panel, "plot_trs_smith")

    # Cycle through all 17 tabs and render each to QPixmap to verify no painting crash
    for i in range(panel.tabs.count()):
        panel.tabs.setCurrentIndex(i)
        pm = QPixmap(panel.size())
        panel.render(pm)
        assert not pm.isNull()


def test_fm_demodulate_recovers_tone():
    import math as _m
    fs = 8000.0
    fc, fm_hz, delta_f = 1000.0, 100.0, 300.0
    t_vals = [n / fs for n in range(800)]
    sig = generate_fm_signal(1.5, fc, delta_f, fm_hz, t_vals)
    m_hat = demodulate_fm_signal(sig, fs, fc, delta_f)
    # Comparar en el interior (bordes de la Hilbert FFT circular).
    ref = [_m.cos(2 * _m.pi * fm_hz * t) for t in t_vals]
    interior = list(range(100, 700))
    mse = sum((m_hat[i] - ref[i]) ** 2 for i in interior) / len(interior)
    assert mse < 0.02  # tono recuperado con error pequeno


def test_tdm_multiplex_roundtrip_and_rates():
    ch1 = [1.0, 2.0, 3.0, 4.0]
    ch2 = [10.0, 20.0, 30.0, 40.0]
    ch3 = [100.0, 200.0, 300.0, 400.0]
    mux, report = tdm_multiplex([ch1, ch2, ch3], 1000.0)
    assert mux == [1.0, 10.0, 100.0, 2.0, 20.0, 200.0, 3.0, 30.0, 300.0, 4.0, 40.0, 400.0]
    assert report.slot_rate_hz == 3000.0
    assert report.frame_count == 4
    assert tdm_demultiplex(mux, 3, 4) == [ch1, ch2, ch3]
    with pytest.raises(Exception):
        tdm_multiplex([ch1, [1.0]], 1000.0)
