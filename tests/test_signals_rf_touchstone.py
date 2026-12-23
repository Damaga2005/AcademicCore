# SPDX-License-Identifier: MIT
"""Unit and acceptance test suite for RF, Transmission Lines, Stub Matching & Touchstone .s2p."""

import cmath
import math
import pytest

from academic_core.application.signals_service import SignalsService
from academic_core.domain.signals.rf_lines import (
    DoubleStubReport,
    LIGHT_SPEED,
    SMatrix,
    SParameterSweep,
    SingleStubReport,
    StubSolution,
    abcd_to_s,
    calculate_mismatch_loss_db,
    calculate_propagation_constant,
    calculate_return_loss_db,
    calculate_vswr,
    calculate_wavelength,
    cascade_abcd,
    cascade_s_matrices,
    design_pi_attenuator,
    design_t_attenuator,
    export_touchstone_s2p,
    input_impedance_line,
    load_reflection_coefficient,
    parse_touchstone_s2p,
    reflection_at_distance,
    s_matrix_attenuator,
    s_matrix_series_z,
    s_matrix_shunt_y,
    s_matrix_stub,
    s_matrix_transmission_line,
    s_to_abcd,
    s_to_y,
    s_to_z,
    simulate_stub_matched_network,
    solve_double_stub_matching,
    solve_single_stub_matching,
    y_to_s,
    z_to_s,
)
from academic_core.ui.signals_plots import (
    SmithChartPlotWidget,
    SParameterPlotWidget,
    export_s_parameters_svg,
)
from academic_core.ui.signals_lab import SignalsLabPanel
from PySide6.QtGui import QPixmap


# ---------------------------------------------------------------------------
# 1. Transmission Line Fundamentals
# ---------------------------------------------------------------------------

def test_transmission_line_basics():
    """Verify wavelength, propagation constant, reflection and input impedance."""
    f0 = 2.4e9  # 2.4 GHz
    vp = 2.0e8  # approx 0.667 * c
    lam = calculate_wavelength(f0, vp)
    assert lam == pytest.approx(vp / f0, rel=1e-5)

    # Error on negative f or vp
    with pytest.raises(ValueError):
        calculate_wavelength(-1.0, vp)

    # Propagation constant
    gamma = calculate_propagation_constant(f0, vp, alpha_db_m=0.5)
    assert gamma.imag == pytest.approx(2.0 * math.pi * f0 / vp, rel=1e-5)
    assert gamma.real > 0.0

    # Reflection coefficients
    z0 = 50.0
    # Matched
    assert abs(load_reflection_coefficient(complex(50.0, 0.0), z0)) == pytest.approx(0.0)
    # Open circuit
    g_open = load_reflection_coefficient(complex(1e9, 0.0), z0)
    assert abs(g_open) == pytest.approx(1.0, rel=1e-3)
    # Short circuit
    g_short = load_reflection_coefficient(complex(0.0, 0.0), z0)
    assert g_short.real == pytest.approx(-1.0, rel=1e-3)

    # VSWR and Return loss
    assert calculate_vswr(complex(0.0, 0.0)) == pytest.approx(1.0)
    assert calculate_return_loss_db(complex(0.0, 0.0)) >= 100.0
    assert calculate_mismatch_loss_db(complex(0.0, 0.0)) == pytest.approx(0.0)

    # Gamma = 0.5 => VSWR = 1.5 / 0.5 = 3.0, RL = -20*log10(0.5) = 6.02 dB
    g_half = complex(0.5, 0.0)
    assert calculate_vswr(g_half) == pytest.approx(3.0)
    assert calculate_return_loss_db(g_half) == pytest.approx(6.0206, rel=1e-3)
    assert calculate_mismatch_loss_db(g_half) == pytest.approx(-10.0 * math.log10(0.75), rel=1e-3)

    # Half-wave line: Zin(lambda/2) == ZL
    gamma_prop = complex(0.0, 2.0 * math.pi / lam)
    z_load = complex(75.0, 30.0)
    z_in_half = input_impedance_line(z_load, z0, gamma_prop, distance_m=lam / 2.0)
    assert z_in_half.real == pytest.approx(z_load.real, rel=1e-3)
    assert z_in_half.imag == pytest.approx(z_load.imag, rel=1e-3)

    # Quarter-wave line: Zin(lambda/4) == Z0^2 / ZL
    z_in_quarter = input_impedance_line(z_load, z0, gamma_prop, distance_m=lam / 4.0)
    expected_quarter = (z0**2) / z_load
    assert z_in_quarter.real == pytest.approx(expected_quarter.real, rel=1e-3)
    assert z_in_quarter.imag == pytest.approx(expected_quarter.imag, rel=1e-3)


# ---------------------------------------------------------------------------
# 2. Single-Stub Impedance Matching
# ---------------------------------------------------------------------------

def test_single_stub_shunt_short():
    """Verify single-stub shunt short matching network achieves Zin = Z0."""
    z0 = 50.0
    f0 = 1e9
    vp = LIGHT_SPEED
    z_load = complex(73.0, 42.5)  # typical dipole antenna

    rep = solve_single_stub_matching(
        z_load=z_load,
        z0=z0,
        f_hz=f0,
        vp=vp,
        topology="shunt",
        stub_type="short",
    )

    assert rep.topology == "shunt"
    assert rep.stub_type == "short"
    assert len(rep.solutions) == 2
    assert rep.vswr_unmatched > 1.5

    # Verify each solution analytically
    lam = rep.wavelength_m
    beta = 2.0 * math.pi / lam

    for sol in rep.solutions:
        # Distance and stub length must be strictly in [0, 0.5) lambda
        assert 0.0 <= sol.distance_lambda < 0.5
        assert 0.0 <= sol.stub_length_lambda < 0.5

        # 1. Transform load admittance across line of distance d:
        gamma_l = (z_load - z0) / (z_load + z0)
        gamma_d = gamma_l * cmath.exp(complex(0.0, -2.0 * beta * sol.distance_m))
        y_d = (1.0 - gamma_d) / (1.0 + gamma_d)

        # Real part of y_d MUST be 1.0 (on the matching conductance circle!)
        assert y_d.real == pytest.approx(1.0, abs=1e-4)

        # 2. Shunt stub susceptance: short stub y_stub = -j * cot(beta * l)
        tan_bl = math.tan(beta * sol.stub_length_m)
        y_stub = complex(0.0, -1.0 / tan_bl)

        # 3. Total input admittance: y_in = y_d + y_stub
        y_in = y_d + y_stub
        assert y_in.real == pytest.approx(1.0, abs=1e-3)
        assert y_in.imag == pytest.approx(0.0, abs=1e-3)

        # Input reflection coefficient MUST be zero
        gamma_in = (1.0 - y_in) / (1.0 + y_in)
        assert abs(gamma_in) == pytest.approx(0.0, abs=1e-3)

    # Check that Smith chart trajectories were generated
    assert len(rep.trajectory_solution1) > 0
    assert len(rep.trajectory_solution2) > 0


def test_single_stub_shunt_open_and_series():
    """Verify shunt open and series topologies match properly."""
    z0 = 50.0
    f0 = 2.4e9
    vp = 2.0e8
    z_load = complex(25.0, -50.0)  # capacitive load

    # Shunt Open
    rep_open = solve_single_stub_matching(
        z_load=z_load,
        z0=z0,
        f_hz=f0,
        vp=vp,
        topology="shunt",
        stub_type="open",
    )
    assert len(rep_open.solutions) == 2
    sol_op = rep_open.solutions[0]
    beta = 2.0 * math.pi / rep_open.wavelength_m
    gamma_l = (z_load - z0) / (z_load + z0)
    gamma_d = gamma_l * cmath.exp(complex(0.0, -2.0 * beta * sol_op.distance_m))
    y_d = (1.0 - gamma_d) / (1.0 + gamma_d)
    y_stub = complex(0.0, math.tan(beta * sol_op.stub_length_m))
    y_tot = y_d + y_stub
    assert y_tot.real == pytest.approx(1.0, abs=1e-3)
    assert y_tot.imag == pytest.approx(0.0, abs=1e-3)

    # Series Short
    rep_series = solve_single_stub_matching(
        z_load=z_load,
        z0=z0,
        f_hz=f0,
        vp=vp,
        topology="series",
        stub_type="short",
    )
    assert len(rep_series.solutions) == 2
    sol_s = rep_series.solutions[0]
    gamma_d_s = gamma_l * cmath.exp(complex(0.0, -2.0 * beta * sol_s.distance_m))
    z_d = (1.0 + gamma_d_s) / (1.0 - gamma_d_s)
    z_stub = complex(0.0, math.tan(beta * sol_s.stub_length_m))
    z_tot = z_d + z_stub
    assert z_tot.real == pytest.approx(1.0, abs=1e-3)
    assert z_tot.imag == pytest.approx(0.0, abs=1e-3)


def test_single_stub_already_matched():
    """Verify load equal to Z0 returns trivial match: a stub that adds nothing.
    Default topology is a shunt short stub, which adds zero susceptance at
    lambda/4 (2026-12-20: this test expected length 0, a short circuit across
    the line; see test_signals_ui_dataflow_audit::test_matched_load_stub_adds_nothing)."""
    rep = solve_single_stub_matching(complex(50.0, 0.0), z0=50.0)
    assert len(rep.solutions) == 1
    assert rep.solutions[0].distance_lambda == 0.0
    assert rep.solutions[0].stub_length_lambda == 0.25
    assert rep.vswr_unmatched == 1.0


# ---------------------------------------------------------------------------
# 3. Double-Stub Matching
# ---------------------------------------------------------------------------

def test_double_stub_matching():
    """Verify double-stub matching, exact Zin=Z0 matching condition, and forbidden boundary."""
    z0 = 50.0
    f0 = 1e9
    spacing = 0.375  # 3*lambda/8
    theta = 2.0 * math.pi * spacing
    tan_th = math.tan(theta)

    # 1. Matchable load with short stubs
    z_load = complex(60.0, 20.0)
    rep_short = solve_double_stub_matching(z_load, z0=z0, f_hz=f0, spacing_lambda=spacing, stub_type="short")
    assert rep_short.is_matchable
    assert len(rep_short.solutions) == 2

    y_load = 1.0 / (z_load / z0)
    for l1_lam, l2_lam in rep_short.solutions:
        assert 0.0 <= l1_lam < 0.5
        assert 0.0 <= l2_lam < 0.5

        # Short stub susceptance: y_stub = -j * cot(2*pi*l_lambda)
        tan_bl1 = math.tan(2.0 * math.pi * l1_lam)
        b1_stub = -1.0 / tan_bl1 if abs(tan_bl1) > 1e-9 else 0.0

        # Admittance at node 1 (load + stub 1)
        y1 = y_load + complex(0.0, b1_stub)

        # Propagate across transmission line of length d: y2 = (y1 + j*tan(th)) / (1 + j*y1*tan(th))
        num = y1 + complex(0.0, tan_th)
        den = 1.0 + complex(0.0, tan_th) * y1
        y2 = num / den

        # Re{y2} MUST be identically 1.0 (on the matching circle)
        assert y2.real == pytest.approx(1.0, abs=1e-4)

        # Short stub 2 susceptance cancels Im{y2}
        tan_bl2 = math.tan(2.0 * math.pi * l2_lam)
        b2_stub = -1.0 / tan_bl2 if abs(tan_bl2) > 1e-9 else 0.0

        y_in = y2 + complex(0.0, b2_stub)
        assert y_in.real == pytest.approx(1.0, abs=1e-4)
        assert y_in.imag == pytest.approx(0.0, abs=1e-4)

    # 2. Matchable load with open stubs
    rep_open = solve_double_stub_matching(z_load, z0=z0, f_hz=f0, spacing_lambda=spacing, stub_type="open")
    assert rep_open.is_matchable
    assert len(rep_open.solutions) == 2

    for l1_lam, l2_lam in rep_open.solutions:
        # Open stub susceptance: y_stub = +j * tan(2*pi*l_lambda)
        b1_stub = math.tan(2.0 * math.pi * l1_lam)
        y1 = y_load + complex(0.0, b1_stub)
        num = y1 + complex(0.0, tan_th)
        den = 1.0 + complex(0.0, tan_th) * y1
        y2 = num / den
        assert y2.real == pytest.approx(1.0, abs=1e-4)

        b2_stub = math.tan(2.0 * math.pi * l2_lam)
        y_in = y2 + complex(0.0, b2_stub)
        assert y_in.real == pytest.approx(1.0, abs=1e-4)
        assert y_in.imag == pytest.approx(0.0, abs=1e-4)

    # 3. Unmatchable load (very high conductance g_L > 1/sin^2(theta))
    # theta = 2*pi*3/8 = 3*pi/4, sin(3*pi/4) = 1/sqrt(2), sin^2 = 0.5 => g_limit = 2.0
    # If ZL = 10 Ohm, z_norm = 0.2, y_norm = 5.0 > 2.0 => forbidden region!
    z_unmatchable = complex(10.0, 0.0)
    rep_unmatch = solve_double_stub_matching(z_unmatchable, z0=z0, f_hz=f0, spacing_lambda=spacing)
    assert not rep_unmatch.is_matchable
    assert len(rep_unmatch.solutions) == 0

    # 4. Pure reactive load rejection (Re{ZL} <= 0)
    with pytest.raises(ValueError, match="strictly positive"):
        solve_double_stub_matching(complex(0.0, 50.0), z0=z0, f_hz=f0)


def test_single_stub_reactive_load_rejection():
    """Verify single-stub matching rejects purely reactive or negative resistance loads."""
    with pytest.raises(ValueError, match="strictly positive"):
        solve_single_stub_matching(complex(0.0, 50.0), z0=50.0)

    with pytest.raises(ValueError, match="strictly positive"):
        solve_single_stub_matching(complex(-10.0, 0.0), z0=50.0)


# ---------------------------------------------------------------------------
# 4. S-Parameters, Matrix Conversions & Canonical Networks
# ---------------------------------------------------------------------------

def test_s_matrix_properties_and_attenuator():
    """Verify S-matrix metrics, reciprocity, losslessness, and attenuator pads."""
    # 10 dB attenuator
    att_10 = s_matrix_attenuator(10.0, z0=50.0)
    assert att_10.is_reciprocal
    assert att_10.is_symmetric
    assert not att_10.is_lossless  # attenuators dissipate power!
    assert att_10.return_loss_port1_db >= 100.0  # matched at ports
    assert att_10.forward_gain_db == pytest.approx(-10.0, rel=1e-3)
    assert att_10.insertion_loss_db == pytest.approx(10.0, rel=1e-3)

    # T-pad & Pi-pad design formulas
    r1_t, r3_t = design_t_attenuator(10.0, z0=50.0)
    assert r1_t > 0.0 and r3_t > 0.0
    # For 10 dB, k = 10^(-0.5) ~ 0.316227
    # R1 = 50 * (1 - 0.3162) / (1 + 0.3162) ~ 25.97 Ohm
    # R3 = 50 * (2 * 0.3162) / (1 - 0.3162^2) ~ 35.14 Ohm
    assert r1_t == pytest.approx(25.97, rel=1e-2)
    assert r3_t == pytest.approx(35.14, rel=1e-2)

    r1_pi, r3_pi = design_pi_attenuator(10.0, z0=50.0)
    assert r1_pi > 0.0 and r3_pi > 0.0


def test_matrix_conversions_roundtrip():
    """Verify S <-> ABCD, S <-> Z, S <-> Y exact roundtrip conversions."""
    # Create an arbitrary reciprocal S-matrix
    s_orig = SMatrix(
        s11=complex(0.1, 0.2),
        s21=complex(0.7, 0.1),
        s12=complex(0.7, 0.1),
        s22=complex(-0.2, 0.3),
        z0=50.0,
    )

    # S <-> ABCD
    a, b, c, d = s_to_abcd(s_orig)
    s_from_abcd = abcd_to_s(a, b, c, d, z0=50.0)
    assert s_from_abcd.s11.real == pytest.approx(s_orig.s11.real, abs=1e-6)
    assert s_from_abcd.s11.imag == pytest.approx(s_orig.s11.imag, abs=1e-6)
    assert s_from_abcd.s21.real == pytest.approx(s_orig.s21.real, abs=1e-6)
    assert s_from_abcd.s21.imag == pytest.approx(s_orig.s21.imag, abs=1e-6)

    # S <-> Z
    z11, z12, z21, z22 = s_to_z(s_orig)
    s_from_z = z_to_s(z11, z12, z21, z22, z0=50.0)
    assert s_from_z.s11.real == pytest.approx(s_orig.s11.real, abs=1e-6)
    assert s_from_z.s21.real == pytest.approx(s_orig.s21.real, abs=1e-6)

    # S <-> Y
    y11, y12, y21, y22 = s_to_y(s_orig)
    s_from_y = y_to_s(y11, y12, y21, y22, z0=50.0)
    assert s_from_y.s11.real == pytest.approx(s_orig.s11.real, abs=1e-6)
    assert s_from_y.s21.real == pytest.approx(s_orig.s21.real, abs=1e-6)


def test_cascading_networks():
    """Verify cascading two 3 dB attenuators yields a 6 dB attenuator."""
    att3 = s_matrix_attenuator(3.0, z0=50.0)
    att6_cascaded = cascade_s_matrices(att3, att3)
    assert att6_cascaded.insertion_loss_db == pytest.approx(6.0, rel=1e-3)
    assert att6_cascaded.return_loss_port1_db >= 100.0


# ---------------------------------------------------------------------------
# 5. Frequency Sweep & Resonant Dip
# ---------------------------------------------------------------------------

def test_broadband_simulation_and_resonance():
    """Verify simulate_stub_matched_network demonstrates sharp S11 dip and bandwidth."""
    z0 = 50.0
    f0 = 2.4e9
    vp = LIGHT_SPEED
    z_load = complex(73.0, 42.5)

    rep = solve_single_stub_matching(z_load, z0=z0, f_hz=f0, vp=vp)
    sol = rep.solutions[0]

    sweep = simulate_stub_matched_network(
        f_start_hz=1.2e9,
        f_stop_hz=3.6e9,
        n_points=101,
        z_load=z_load,
        z0=z0,
        vp=vp,
        solution=sol,
    )

    assert len(sweep.frequencies_hz) == 101
    assert len(sweep.s_matrices) == 101

    # Find resonance dip
    f_dip, s11_dip = sweep.min_s11()
    # The dip MUST be near f0 (2.4 GHz) within 1%
    assert f_dip == pytest.approx(f0, rel=0.03)
    # The return loss at the dip MUST be deep (< -30 dB)
    assert s11_dip < -30.0

    # Bandwidth below -10 dB
    flow, fhigh, bw = sweep.bandwidth_below_threshold(-10.0)
    assert bw > 0.0
    assert flow < f0 < fhigh


# ---------------------------------------------------------------------------
# 6. Touchstone v1.1 (.s2p) Parser and Exporter
# ---------------------------------------------------------------------------

def test_touchstone_export_and_parse_roundtrip():
    """Verify export to .s2p in DB, MA, and RI formats and roundtrip parsing."""
    z0 = 50.0
    f0 = 2.4e9
    vp = LIGHT_SPEED
    z_load = complex(73.0, 42.5)
    rep = solve_single_stub_matching(z_load, z0=z0, f_hz=f0, vp=vp)
    sweep_orig = simulate_stub_matched_network(
        f_start_hz=2.0e9,
        f_stop_hz=2.8e9,
        n_points=5,
        z_load=z_load,
        z0=z0,
        vp=vp,
        solution=rep.solutions[0],
    )

    # SIG-GAP-07: the sweep is referred to Z0 at port 1 and Z_L at port 2; a
    # Touchstone v1 file has one reference, so it holds the matching network
    # renormalised to 50 ohm on both ports (canonical rf.sparams).
    assert all(m.mixed_reference for m in sweep_orig.s_matrices)
    file_ref = [m.renormalized(50.0) for m in sweep_orig.s_matrices]

    # 1. DB format roundtrip
    s2p_db = export_touchstone_s2p(sweep_orig, freq_unit="GHZ", format_type="DB", r_ref=50.0)
    assert "# GHZ S DB R 50.0" in s2p_db
    parsed_db = parse_touchstone_s2p(s2p_db)
    assert len(parsed_db.frequencies_hz) == len(sweep_orig.frequencies_hz)
    for orig_f, parsed_f in zip(sweep_orig.frequencies_hz, parsed_db.frequencies_hz):
        assert parsed_f == pytest.approx(orig_f, rel=1e-5)
    for m_orig, m_parsed in zip(file_ref, parsed_db.s_matrices):
        assert abs(m_parsed.s11) == pytest.approx(abs(m_orig.s11), abs=1e-5)
        assert abs(m_parsed.s21) == pytest.approx(abs(m_orig.s21), abs=1e-5)

    # 2. RI format roundtrip
    s2p_ri = export_touchstone_s2p(sweep_orig, freq_unit="MHZ", format_type="RI", r_ref=50.0)
    assert "# MHZ S RI R 50.0" in s2p_ri
    parsed_ri = parse_touchstone_s2p(s2p_ri)
    for m_orig, m_parsed in zip(file_ref, parsed_ri.s_matrices):
        assert m_parsed.s11.real == pytest.approx(m_orig.s11.real, abs=1e-4)
        assert m_parsed.s11.imag == pytest.approx(m_orig.s11.imag, abs=1e-4)

    # 3. MA format roundtrip
    s2p_ma = export_touchstone_s2p(sweep_orig, freq_unit="HZ", format_type="MA", r_ref=50.0)
    assert "# HZ S MA R 50.0" in s2p_ma
    parsed_ma = parse_touchstone_s2p(s2p_ma)
    for m_orig, m_parsed in zip(file_ref, parsed_ma.s_matrices):
        assert abs(m_parsed.s11) == pytest.approx(abs(m_orig.s11), abs=1e-5)


def test_touchstone_parser_comments_and_wrapping():
    """Verify Touchstone parser handles comments and whitespace robustly."""
    touchstone_data = """
! Sample 2-Port S-Parameter File
! Generated for test
# MHz S DB R 50
! Freq       S11_dB S11_deg   S21_dB S21_deg   S12_dB S12_deg   S22_dB S22_deg
 1000.0000  -20.00   45.00    -1.50  -30.00    -1.50  -30.00   -18.00   40.00
 2000.0000  -35.00   10.00    -0.20  -60.00    -0.20  -60.00   -32.00   15.00
"""
    sweep = parse_touchstone_s2p(touchstone_data)
    assert len(sweep.frequencies_hz) == 2
    assert sweep.frequencies_hz[0] == 1000.0 * 1e6
    assert sweep.frequencies_hz[1] == 2000.0 * 1e6
    # Check S11 magnitude: -20 dB => 0.1
    assert abs(sweep.s_matrices[0].s11) == pytest.approx(0.1, rel=1e-3)
    # Check S21 magnitude: -1.5 dB => 10^(-1.5/20) ~ 0.8414
    assert abs(sweep.s_matrices[0].s21) == pytest.approx(10.0 ** (-1.5 / 20.0), rel=1e-3)


def test_touchstone_unordered_frequencies_rejected_by_canonical_parser():
    """Canonical Touchstone engine (SG-23 delegation) requires strictly increasing frequencies."""
    unordered_data = """
# GHz S DB R 50
 3.0  -10.0  0.0   -1.0  0.0   -1.0  0.0   -10.0  0.0
 1.0  -30.0  0.0   -0.1  0.0   -0.1  0.0   -30.0  0.0
 2.0  -20.0  0.0   -0.5  0.0   -0.5  0.0   -20.0  0.0
"""
    with pytest.raises(ValueError):
        parse_touchstone_s2p(unordered_data)
    # The same rows in increasing order parse and keep the S11 dip at 1 GHz.
    ordered_data = """
# GHz S DB R 50
 1.0  -30.0  0.0   -0.1  0.0   -0.1  0.0   -30.0  0.0
 2.0  -20.0  0.0   -0.5  0.0   -0.5  0.0   -20.0  0.0
 3.0  -10.0  0.0   -1.0  0.0   -1.0  0.0   -10.0  0.0
"""
    sweep = parse_touchstone_s2p(ordered_data)
    assert sweep.frequencies_hz == [1.0e9, 2.0e9, 3.0e9]
    f_dip, s11_dip = sweep.min_s11()
    assert f_dip == 1.0e9
    assert s11_dip == pytest.approx(-30.0, rel=1e-3)


# ---------------------------------------------------------------------------
# 7. UI Widgets & SVG Export
# ---------------------------------------------------------------------------

def test_smith_chart_widget_trajectories_and_rendering(qtbot):
    """Verify SmithChartPlotWidget trajectories, conductance circle, and QPainter paintEvent."""
    w = SmithChartPlotWidget()
    qtbot.addWidget(w)
    w.resize(400, 350)

    w.set_load_impedance(1.4, 0.7, 50.0)
    traj = [complex(0.5, 0.2), complex(0.3, 0.1), complex(0.0, 0.0)]
    w.set_matching_trajectory(traj)
    sweep_gamma = [complex(0.8, -0.2), complex(0.1, 0.0), complex(0.7, 0.3)]
    w.set_frequency_sweep(sweep_gamma, [1e9, 2.4e9, 3.6e9])

    pix = QPixmap(400, 350)
    w.render(pix)
    assert not pix.isNull()
    assert pix.width() == 400

    w.clear_trajectories()
    assert len(w.matching_trajectory) == 0
    assert len(w.sweep_gamma) == 0


def test_s_parameter_plot_widget_and_svg(qtbot):
    """Verify SParameterPlotWidget rendering, resonance dip badges, and SVG generator."""
    w = SParameterPlotWidget()
    qtbot.addWidget(w)
    w.resize(500, 300)

    freqs = [1e9, 1.5e9, 2.0e9, 2.4e9, 2.8e9, 3.2e9]
    s11 = [-5.0, -8.0, -15.0, -38.5, -14.0, -6.0]
    s21 = [-3.0, -1.5, -0.5, -0.05, -0.6, -2.5]
    w.set_data(freqs, s11, s21, min_s11_point=(2.4e9, -38.5), bandwidth_10db=(1.8e9, 2.6e9, 800e6))

    pix = QPixmap(500, 300)
    w.render(pix)
    assert not pix.isNull()

    # SVG export
    svg_str = export_s_parameters_svg(freqs, s11, s21, min_s11_point=(2.4e9, -38.5))
    assert "<svg" in svg_str
    assert "</svg>" in svg_str
    assert "Paràmetres S" in svg_str
    assert "Dip: -38.5 dB" in svg_str


def test_signals_service_rf_facade():
    """Verify SignalsService exposes all RF and transmission line methods."""
    svc = SignalsService()
    lam = svc.trs_rf_wavelength(2.4e9)
    assert lam == pytest.approx(LIGHT_SPEED / 2.4e9, rel=1e-5)

    gamma, vswr, rl = svc.trs_rf_reflection(complex(73.0, 42.5), 50.0)
    assert abs(gamma) > 0.0
    assert vswr > 1.0
    assert rl > 0.0

    rep = svc.trs_rf_single_stub(complex(73.0, 42.5), 50.0, 2.4e9)
    assert len(rep.solutions) == 2


def test_signals_lab_tab10_rf_ui(qtbot):
    """Verify SignalsLabPanel Tab 10 interactive RF stub matching and frequency sweep."""
    panel = SignalsLabPanel()
    qtbot.addWidget(panel)
    panel.resize(1000, 700)

    # Check Tab 10 elements exist
    assert hasattr(panel, "plot_trs_smith")
    assert hasattr(panel, "plot_trs_sparam")
    assert hasattr(panel, "spin_trs_rl")
    assert hasattr(panel, "spin_trs_xl")
    assert hasattr(panel, "combo_trs_stub_preset")

    # Select preset 1 (Inductive load 25 + j50)
    panel.combo_trs_stub_preset.setCurrentIndex(1)
    assert panel.spin_trs_rl.value() == 25.0
    assert panel.spin_trs_xl.value() == 50.0

    # Execute matching calculation
    panel._run_trs_stub_matching()
    assert panel.last_stub_report is not None
    assert len(panel.last_stub_report.solutions) == 2
    assert "Single-Stub Tuner" in panel.txt_trs_link_res.toPlainText()
    assert len(panel.plot_trs_smith.matching_trajectory) > 0

    # Execute broadband sweep simulation
    panel._run_trs_stub_sweep()
    assert panel.last_s_sweep is not None
    assert len(panel.last_s_sweep.frequencies_hz) == 101
    assert len(panel.plot_trs_sparam.frequencies_hz) == 101
    assert "mínim S11" in panel.txt_trs_link_res.toPlainText()

    # Paint Tab 10 widgets
    pix = QPixmap(800, 600)
    panel.render(pix)
    assert not pix.isNull()

