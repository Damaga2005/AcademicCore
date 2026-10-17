# SPDX-License-Identifier: MIT
"""Unit and UI integration test suite for Module 4: TRS Avanzado (Canal Real, Heatmap Ojo DSO, EVM, Monte Carlo)."""

import math
import pytest
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from academic_core.domain.engineering.signals.trs_advanced import (
    AdvancedConstellationPoint,
    ChannelImpairments,
    EVMReport,
    EyeMaskRegion,
    EyePersistenceData,
    MappingScheme,
    MonteCarloResult,
    apply_channel_impairments,
    calculate_evm_mer,
    generate_apsk16_points,
    generate_eye_persistence,
    generate_qam256_points,
    get_gray_code_table,
    get_standard_eye_mask,
    simulate_monte_carlo_ber,
    wilson_score_interval,
)
from academic_core.domain.engineering.signals.trs_digital import (
    generate_eye_diagram_traces,
)
from academic_core.ui.signals_plots import (
    BERWaterfallPlotWidget,
    ConstellationPlotWidget,
    EyeDiagramPlotWidget,
)
from academic_core.ui.signals_lab import SignalsLabPanel


# ---------------------------------------------------------------------------
# Test Suite 1: Constellations (256-QAM, 16-APSK, Gray Mapping)
# ---------------------------------------------------------------------------

def test_gray_code_table():
    """Verify recursive Gray code generator properties."""
    gray_3 = get_gray_code_table(3)
    assert len(gray_3) == 8
    assert gray_3 == ["000", "001", "011", "010", "110", "111", "101", "100"]

    # Verify Hamming distance between adjacent words is exactly 1
    for i in range(len(gray_3)):
        w1 = gray_3[i]
        w2 = gray_3[(i + 1) % len(gray_3)]
        diff = sum(c1 != c2 for c1, c2 in zip(w1, w2))
        assert diff == 1


def test_256_qam_constellation():
    """Verify 256-QAM points, normalized average power Es=1, and Gray mapping."""
    pts = generate_qam256_points()
    assert len(pts) == 256

    # Unit average energy: Es = (1/256) * sum(i^2 + q^2) ~ 1.0
    total_energy = sum(p.i * p.i + p.q * p.q for p in pts)
    es_avg = total_energy / 256.0
    assert math.isclose(es_avg, 1.0, rel_tol=1e-3)

    # 8 bits per symbol
    for p in pts:
        assert len(p.gray_bits) == 8
        assert len(p.natural_bits) == 8


def test_16_apsk_satellite_constellation():
    """Verify DVB-S2 16-APSK concentric rings and energy normalization."""
    pts = generate_apsk16_points(radius_ratio_gamma=2.6)
    assert len(pts) == 16

    # 4 points on inner ring, 12 on outer
    radii = [math.hypot(p.i, p.q) for p in pts]
    inner_radii = radii[:4]
    outer_radii = radii[4:]

    r1 = inner_radii[0]
    r2 = outer_radii[0]
    for r in inner_radii:
        assert math.isclose(r, r1, rel_tol=1e-4)
    for r in outer_radii:
        assert math.isclose(r, r2, rel_tol=1e-4)

    assert math.isclose(r2 / r1, 2.6, rel_tol=1e-3)

    # Average energy Es = 1.0
    es_avg = sum(p.i * p.i + p.q * p.q for p in pts) / 16.0
    assert math.isclose(es_avg, 1.0, rel_tol=1e-3)


# ---------------------------------------------------------------------------
# Test Suite 2: Channel Impairments, EVM and MER
# ---------------------------------------------------------------------------

def test_evm_and_mer_clean_channel():
    """Verify EVM is near zero and MER is very high under clean channel conditions."""
    ideal = [(1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0)]
    report = calculate_evm_mer(ideal, ideal)

    assert report.evm_rms_pct == pytest.approx(0.0, abs=1e-5)
    assert report.mer_db > 80.0
    assert report.mag_error_pct == pytest.approx(0.0, abs=1e-5)
    assert report.phase_error_deg == pytest.approx(0.0, abs=1e-5)


def test_channel_impairments_simulation():
    """Verify AWGN, CFO rotation, and I/Q gain imbalance impact on constellation."""
    tx_symbols = [(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0)] * 50

    # 1. Pure AWGN: EVM should be inversely related to SNR
    # At Eb/N0 = 20 dB, EVM should be small (< 12%)
    imp_clean = ChannelImpairments(eb_n0_db=20.0, cfo_hz=0.0)
    rx_clean = apply_channel_impairments(tx_symbols, imp_clean, bits_per_symbol=2, seed=42)
    rep_clean = calculate_evm_mer(tx_symbols, rx_clean)
    assert rep_clean.evm_rms_pct < 15.0

    # At low Eb/N0 = 5 dB, EVM should be significantly higher
    imp_noisy = ChannelImpairments(eb_n0_db=5.0, cfo_hz=0.0)
    rx_noisy = apply_channel_impairments(tx_symbols, imp_noisy, bits_per_symbol=2, seed=42)
    rep_noisy = calculate_evm_mer(tx_symbols, rx_noisy)
    assert rep_noisy.evm_rms_pct > rep_clean.evm_rms_pct

    # 2. I/Q Gain Imbalance: should introduce amplitude distortion
    imp_imb = ChannelImpairments(eb_n0_db=30.0, iq_gain_imbalance_db=2.0)
    rx_imb = apply_channel_impairments(tx_symbols, imp_imb, bits_per_symbol=2, seed=42)
    rep_imb = calculate_evm_mer(tx_symbols, rx_imb)
    assert rep_imb.mag_error_pct > 5.0


# ---------------------------------------------------------------------------
# Test Suite 3: Eye Persistence Heatmap & DSO Mask Testing
# ---------------------------------------------------------------------------

def test_eye_persistence_generation_and_metrics():
    """Verify 2D density matrix, jitter RMS/pp, Q-factor, and ITU-T mask test."""
    # Generate clean RC traces
    traces_data = generate_eye_diagram_traces(
        bits=None,
        t_sym=1.0,
        alpha=0.35,
        samples_per_symbol=32,
        num_traces=40,
        pulse_type="rc",
    )
    mask = get_standard_eye_mask()

    p_data = generate_eye_persistence(
        traces=traces_data.traces,
        t_trace=traces_data.t_trace,
        t_sym=1.0,
        mask=mask,
        grid_w=80,
        grid_h=60,
    )

    assert isinstance(p_data, EyePersistenceData)
    assert p_data.grid_width == 80
    assert p_data.grid_height == 60
    assert len(p_data.density_matrix) == 60
    assert len(p_data.density_matrix[0]) == 80

    # Peak density should be normalized in [0.0, 1.0]
    max_d = max(max(r) for r in p_data.density_matrix)
    assert 0.8 <= max_d <= 1.0

    # Clean signal should have high Q-factor and pass mask
    assert p_data.eye_height > 0.5
    assert p_data.q_factor > 3.0
    assert p_data.mask_pass is True
    assert p_data.mask_violations_count == 0


# ---------------------------------------------------------------------------
# Test Suite 4: Monte Carlo BER & Wilson Score Confidence Intervals
# ---------------------------------------------------------------------------

def test_wilson_score_interval():
    """Verify statistical correctness of Wilson score 95% confidence intervals."""
    # 0 errors in 1000 trials: lower is 0.0, upper is small positive
    low0, high0 = wilson_score_interval(0, 1000)
    assert low0 == 0.0
    assert 0.0 < high0 < 0.005

    # 100 errors in 1000 trials (p = 0.10)
    low100, high100 = wilson_score_interval(100, 1000)
    assert 0.08 < low100 < 0.10
    assert 0.10 < high100 < 0.125


def test_monte_carlo_ber_simulation():
    """Verify empirical Monte Carlo execution and comparison between Gray and Natural mapping."""
    imp = ChannelImpairments(eb_n0_db=7.0)

    # 1. Gray mapping for 16-QAM
    res_gray = simulate_monte_carlo_ber(
        kind_str="16-QAM",
        impairments=imp,
        mapping=MappingScheme.GRAY,
        num_symbols=1500,
        seed=42,
    )
    assert isinstance(res_gray, MonteCarloResult)
    assert res_gray.num_symbols == 1500
    assert res_gray.num_bits == 6000
    assert res_gray.ber_emp > 0.0
    assert res_gray.ber_ci_lower_95 <= res_gray.ber_emp <= res_gray.ber_ci_upper_95

    # 2. Natural mapping: adjacent errors cause multiple bit flips, so BER is typically higher
    res_nat = simulate_monte_carlo_ber(
        kind_str="16-QAM",
        impairments=imp,
        mapping=MappingScheme.NATURAL,
        num_symbols=1500,
        seed=42,
    )
    # Symbol error rates should be identical (same decision regions)
    assert res_gray.symbol_errors == res_nat.symbol_errors
    # Bit errors under natural mapping should be greater than or equal to Gray mapping
    assert res_nat.bit_errors >= res_gray.bit_errors


# ---------------------------------------------------------------------------
# Test Suite 5: Graphical Plot Widgets and SignalsLab Integration
# ---------------------------------------------------------------------------

def test_eye_diagram_plot_widget_modes(qtbot):
    """Verify EyeDiagramPlotWidget rendering in vector, phosphor heat, and phosphor green modes."""
    w = EyeDiagramPlotWidget("Diagrama de Ojo Test")
    qtbot.addWidget(w)
    w.resize(400, 300)
    w.show()

    traces_data = generate_eye_diagram_traces(
        bits=None,
        t_sym=1.0,
        alpha=0.35,
        samples_per_symbol=16,
        num_traces=20,
    )
    mask = get_standard_eye_mask()
    p_data = generate_eye_persistence(
        traces=traces_data.traces,
        t_trace=traces_data.t_trace,
        mask=mask,
        grid_w=40,
        grid_h=30,
    )

    # 1. Vector mode
    w.set_persistence_data(p_data, alpha=0.35, mask=mask, display_mode="vector")
    w.update()
    QApplication.processEvents()

    # 2. Phosphor heat mode
    w.set_persistence_data(p_data, alpha=0.35, mask=mask, display_mode="phosphor_heat")
    w.update()
    QApplication.processEvents()

    # 3. Phosphor green mode
    w.set_persistence_data(p_data, alpha=0.35, mask=mask, display_mode="phosphor_green")
    w.update()
    QApplication.processEvents()


def test_ber_waterfall_plot_with_monte_carlo(qtbot):
    """Verify BERWaterfallPlotWidget with added Monte Carlo empirical points."""
    w = BERWaterfallPlotWidget("Curvas BER Test")
    qtbot.addWidget(w)
    w.resize(400, 300)
    w.show()

    w.set_curve("BPSK", [0.0, 5.0, 10.0], [0.078, 0.0059, 3.8e-6], QColor(26, 115, 232))
    w.add_monte_carlo_point(
        eb_n0_db=5.0,
        ber_emp=0.0061,
        ci_low=0.0045,
        ci_high=0.0080,
        label="MC BPSK",
        color=QColor(234, 67, 53),
    )
    w.update()
    QApplication.processEvents()
    assert len(w.monte_carlo_points) == 1

    w.clear_monte_carlo_points()
    assert len(w.monte_carlo_points) == 0


def test_signals_lab_tab8_and_tab9_advanced_execution(qtbot):
    """Verify that Tab 8 and Tab 9 in SignalsLabWidget run smoothly with 256-QAM and DSO persistence."""
    lab = SignalsLabPanel()
    qtbot.addWidget(lab)
    lab.resize(900, 600)
    lab.show()

    # Switch to 256-QAM in Tab 8
    lab.combo_trs_mod.setCurrentText("256-QAM")
    lab._run_trs_constellation()
    assert lab.plot_trs_constellation.evm_report is not None
    assert "256-QAM" in lab.txt_trs_const_res.toHtml()

    # Run Monte Carlo
    lab._run_monte_carlo_ber()
    assert len(lab.plot_trs_ber.monte_carlo_points) >= 1
    assert "Simulación Empírica de Monte Carlo" in lab.txt_trs_const_res.toHtml()

    # Switch to 16-APSK
    lab.combo_trs_mod.setCurrentText("16-APSK")
    lab._run_trs_constellation()

    # Test Tab 9 Eye Diagram with Heatmap
    lab.combo_trs_eye_mode.setCurrentIndex(0)  # Inferno Heatmap
    lab._run_trs_eye()
    assert lab.plot_trs_eye.persistence_data is not None
    assert "ITU-T G.957" in lab.txt_trs_eye_res.toHtml()


def test_wilson_score_interval_respeta_el_nivel_de_confianza():
    """El parámetro confidence se usa: a mayor confianza, intervalo más ancho."""
    lo90, hi90 = wilson_score_interval(100, 1000, confidence=0.90)
    lo99, hi99 = wilson_score_interval(100, 1000, confidence=0.99)
    assert hi99 - lo99 > hi90 - lo90
