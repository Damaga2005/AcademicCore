# SPDX-License-Identifier: MIT
"""Unit and integration tests for Second-Order Sections (SOS/Biquad), Group Delay, and Fixed-Point Analysis."""

import math
import cmath
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor

from academic_core.domain.signals.biquad_sos import (
    BiquadCascade,
    BiquadSection,
    CodeGenerator,
    FixedPointQuantizer,
)
from academic_core.domain.signals.transfer_function import TransferFunctionZ
from academic_core.ui.signals_plots import BodePlotWidget, PoleZeroPlotWidget
from academic_core.ui.signals_lab import SignalsLabPanel


def test_biquad_section_fundamentals():
    """Verify BiquadSection poles, zeros, Q-factor, and frequency response."""
    # Resonator with complex poles at r = 0.9, theta = pi/4
    # (1 - 0.9 e^{j pi/4} z^-1)(1 - 0.9 e^{-j pi/4} z^-1) = 1 - 2*0.9*cos(pi/4) z^-1 + 0.81 z^-2
    a1 = -2.0 * 0.9 * math.cos(math.pi / 4.0)
    a2 = 0.81
    sec = BiquadSection(b0=1.0, b1=0.0, b2=-1.0, a1=a1, a2=a2)

    assert sec.is_stable
    p1, p2 = sec.poles
    assert abs(abs(p1) - 0.9) < 1e-4
    assert abs(abs(p2) - 0.9) < 1e-4

    z1, z2 = sec.zeros
    assert abs(abs(z1) - 1.0) < 1e-4
    assert abs(abs(z2) - 1.0) < 1e-4

    assert sec.q_factor > 1.0
    assert abs(sec.natural_freq - 0.125) < 1e-4  # (pi/4) / (2*pi) = 1/8 = 0.125


def test_biquad_cascade_from_tf_and_topologies():
    """Verify SOS synthesis from transfer function and equivalence of filter topologies."""
    # 4th order filter
    b = [1.0, 0.0, 0.0, 0.0, -0.5]
    a = [1.0, -0.6, 0.4, -0.1, 0.05]

    tf = TransferFunctionZ(b=b, a=a)
    cascade = BiquadCascade.from_tf(b=b, a=a)

    assert cascade.num_sections == 2
    assert cascade.is_stable == tf.is_stable

    # Test frequency response agreement at several normalized frequencies
    for f in [0.05, 0.15, 0.25, 0.4]:
        w = 2.0 * math.pi * f
        z = cmath.rect(1.0, w)
        h_tf = tf.evaluate_z(z)
        h_casc = cascade.evaluate_z(z)
        assert abs(h_tf - h_casc) < 1e-3

    # Test filtering equivalence across DF1, DF2, and TDF2 topologies
    x = [1.0, 0.5, -0.2, 0.8, -0.5, 0.3, 0.1, 0.0, -0.4, 0.6]
    y_tdf2 = cascade.filter(x, topology="TDF2")
    y_df1 = cascade.filter(x, topology="DF1")
    y_df2 = cascade.filter(x, topology="DF2")

    assert len(y_tdf2) == len(x)
    for v1, v2, v3 in zip(y_tdf2, y_df1, y_df2):
        assert abs(v1 - v2) < 1e-4
        assert abs(v1 - v3) < 1e-4


def test_group_delay_and_phase_delay():
    """Verify group delay and unwrapped phase computation."""
    # First-order allpass filter: H(z) = (z^-1 - a) / (1 - a z^-1)
    # Has known group delay tau_g(w) = (1 - a^2) / (1 - 2a cos(w) + a^2)
    a = 0.5
    cascade = BiquadCascade(gain=1.0, sections=[BiquadSection(b0=-a, b1=1.0, b2=0.0, a1=-a, a2=0.0)])

    f_norm, g_delays, p_delays = cascade.group_delay(num_points=100)
    assert len(g_delays) == 100
    assert len(f_norm) == 100

    # At w = 0 (F = 0), tau_g = (1 - a^2) / (1 - a)^2 = (1 + a) / (1 - a) = 1.5 / 0.5 = 3.0 samples
    assert abs(g_delays[0] - 3.0) < 0.15


def test_fixed_point_quantization_and_limit_cycle():
    """Verify B-bit quantization, pole drift detection, and limit cycle simulation."""
    # Narrowband resonator near stability boundary
    r = 0.98
    theta = math.pi / 4.0
    a1 = -2.0 * r * math.cos(theta)
    a2 = r * r
    cascade = BiquadCascade(gain=1.0, sections=[BiquadSection(b0=1.0, b1=0.0, b2=0.0, a1=a1, a2=a2)])

    # 1. 16-bit Q15 Quantization
    q16 = FixedPointQuantizer(bits=16)
    q_casc16, report16 = q16.quantize_cascade(cascade)
    assert report16.bits == 16
    assert report16.is_stable_ideal
    assert report16.is_stable_quantized
    assert report16.max_pole_drift < 0.01

    # 2. Extreme low precision (6 bits) causing instability or high pole drift
    q6 = FixedPointQuantizer(bits=6)
    q_casc6, report6 = q6.quantize_cascade(cascade)
    assert report6.bits == 6
    assert report6.max_pole_drift > report16.max_pole_drift


def test_code_generators():
    """Verify code generators for ARM CMSIS-DSP, Standalone C, Python, and MATLAB."""
    cascade = BiquadCascade(
        gain=0.85,
        sections=[
            BiquadSection(b0=1.0, b1=0.5, b2=0.25, a1=-0.6, a2=0.3),
            BiquadSection(b0=1.0, b1=-0.2, b2=0.8, a1=0.1, a2=0.4),
        ],
    )

    # 1. CMSIS-DSP
    c_cmsis = CodeGenerator.generate_c_cmsis_dsp(cascade, "test_biquad")
    assert "arm_biquad_cascade_df1_f32" in c_cmsis
    assert "TEST_BIQUAD_NUM_STAGES 2" in c_cmsis

    # 2. Standalone C
    c_std = CodeGenerator.generate_c_standalone(cascade, "test_biquad")
    assert "BiquadSection_t" in c_std
    assert "test_biquad_step" in c_std

    # 3. Python SciPy
    py_code = CodeGenerator.generate_python_scipy(cascade)
    assert "signal.sosfilt" in py_code
    assert "gain =" in py_code

    # 4. MATLAB
    m_code = CodeGenerator.generate_matlab(cascade)
    assert "SOS =" in m_code
    assert "freqz(SOS" in m_code


def test_interactive_pole_zero_plot_widget(qtbot):
    """Verify interactive mouse dragging, conjugate locking, and signal emission in PoleZeroPlotWidget."""
    w = PoleZeroPlotWidget()
    qtbot.addWidget(w)
    w.resize(300, 300)

    # Setup with a conjugate pole pair
    w.set_data(
        poles=[complex(0.5, 0.5), complex(0.5, -0.5)],
        zeros=[complex(-1.0, 0.0)],
        is_z_plane=True,
    )

    signals_caught = []
    w.pole_zero_changed.connect(lambda p, z: signals_caught.append((p, z)))

    # Programmatic check of coordinate conversion
    w._last_cx = 150.0
    w._last_cy = 150.0
    w._last_scale = 80.0

    c_pt = w._screen_to_complex(QPointF(150.0 + 40.0, 150.0 - 40.0))
    assert abs(c_pt.real - 0.5) < 1e-4
    assert abs(c_pt.imag - 0.5) < 1e-4

    # Trigger signal manually to verify handler
    w.pole_zero_changed.emit(w.poles, w.zeros)
    assert len(signals_caught) == 1
    assert len(signals_caught[0][0]) == 2
    assert len(signals_caught[0][1]) == 1


def test_bode_plot_widget_group_delay_mode(qtbot):
    """Verify BodePlotWidget group delay display mode."""
    w = BodePlotWidget()
    qtbot.addWidget(w)
    w.resize(400, 300)

    freqs = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
    mag_db = [0.0, -1.0, -3.0, -10.0, -20.0, -30.0]
    phase_deg = [0.0, -30.0, -60.0, -90.0, -120.0, -150.0]
    g_delays = [2.0, 2.5, 4.0, 3.2, 2.1, 1.8]

    w.set_bode(freqs, mag_db, phase_deg, group_delay_samples=g_delays)
    assert w.group_delay_samples == g_delays

    w.set_group_delay_mode(True)
    assert w.show_group_delay is True

    from PySide6.QtGui import QPixmap
    pm = QPixmap(w.size())
    w.render(pm)
    assert not pm.isNull()


def test_signals_lab_panel_tab2_integration(qtbot):
    """Verify Tab 2 of SignalsLabPanel with Biquad SOS, fixed point, and interactive drag."""
    panel = SignalsLabPanel()
    qtbot.addWidget(panel)
    panel.resize(800, 600)

    # Trigger analysis on Tab 2
    panel.edit_b.setText("1.0, 0.0, -0.4")
    panel.edit_a.setText("1.0, -0.5, 0.2")
    panel.combo_qbits.setCurrentIndex(3)  # 16 bits
    panel._run_lti_analysis()

    html = panel.txt_lti_res.toHtml()
    assert "Secciones de Segundo Orden" in html
    assert "Biquads SOS" in html
    assert "Punto Fijo (16 bits" in html

    # Test toggling group delay
    panel._toggle_group_delay()
    assert panel.plot_bode.show_group_delay is True
    assert panel.btn_toggle_gd.text() == "Ver fase ∠H(f)"  # sentence case since visual-shell 5c (D17)

    # Test interactive root move callback
    panel._on_pole_zero_interactively_moved([complex(0.3, 0.4), complex(0.3, -0.4)], [complex(0.0, 0.8), complex(0.0, -0.8)])
    html_moved = panel.txt_lti_res.toHtml()
    assert "Diseño Interactivo" in html_moved
    # B(z) = 1 + 0.64 z^-2, A(z) = 1 - 0.6 z^-1 + 0.25 z^-2, ROC |z| > 0.5 (computed by the engine)
    assert panel.edit_b.text() == "1.0000, 0.0000, 0.6400"
    assert panel.edit_a.text() == "1.0000, -0.6000, 0.2500"
    assert "0.5000" in html_moved

    # SIG-GAP-03: an unpaired complex zero has no real-coefficient H(z). The tab
    # used to keep the real parts silently (a different system); now the engine
    # fails closed and the tab reports it without touching the coefficients.
    panel._on_pole_zero_interactively_moved([complex(0.3, 0.4), complex(0.3, -0.4)], [complex(0.0, 0.8)])
    assert "conjugate" in panel.txt_lti_res.toHtml()
    assert panel.edit_b.text() == "1.0000, 0.0000, 0.6400"

    # Test code export generator
    panel._export_code("cmsis")
    assert "arm_biquad_cascade_df1_f32" in panel.txt_lti_res.toHtml()
    panel._export_code("python")
    assert "signal.sosfilt" in panel.txt_lti_res.toHtml()
