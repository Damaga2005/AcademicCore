# SPDX-License-Identifier: MIT
"""Verificación integral de las 100 mejoras nuevas (80 leyes bidireccionales + 20 herramientas de ingeniería y estudio)."""

from __future__ import annotations

import math

import pytest

from academic_core.application.deductive_chain import deduce
from academic_core.application.exam_laws_control_dsp import CONTROL_DSP_LAWS
from academic_core.application.exam_laws_info_comm_comp import INFO_COMM_COMP_LAWS
from academic_core.application.exam_laws_rf_photonics import RF_PHOTONICS_LAWS
from academic_core.application.exam_laws_thermo_quantum_astro import THERMO_QUANTUM_ASTRO_LAWS
from academic_core.application.exam_study_analytics import (
    audit_100_catalog_summary,
    binary_ieee754_float32,
    crc_remainder,
    decibel_add_incoherent,
    decibel_subtract_noise,
    dimensional_consistency_check,
    exam_time_budget_allocator,
    grade_needed_on_final,
    gray_code_convert,
    hamming_7_4_encode_decode,
    parallel_impedances,
    phasor_to_rect,
    propagate_uncertainty,
    rect_to_phasor,
    series_impedances,
    significant_figures_round,
    standard_e12_resistor,
    study_spaced_repetition_next,
    twos_complement_encode,
    weighted_gpa_ects,
)
from academic_core.application.physics_parts import _PHYSICS_LAWS
from academic_core.application.circuit_exam_solver import _CIRCUIT_LAWS
from academic_core.application.signals_exam_solver import _SIGNALS_LAWS
from academic_core.application.logic_exam_solver import _TIMING_LAWS
from academic_core.application.aero_exam_solver import _AERO_LINK_LAWS
from academic_core.application.math_exam_solver import _PROB_LAWS


def test_01_to_20_rf_antennas_waveguides_and_photonics():
    # Antena parabólica: D=2m, λ=0.03m (10 GHz), η=0.6 -> G_dish, HPBW, R_ff
    r1 = deduce({"D_ant": 2.0, "lambda_m": 0.03, "eta_ant": 0.6, "G_lin": 100.0}, ["G_dish", "HPBW_deg", "R_ff", "A_eff"], RF_PHOTONICS_LAWS)
    assert not r1.missing
    assert r1.reached["HPBW_deg"] == pytest.approx(70.0 * 0.03 / 2.0)
    assert r1.reached["R_ff"] == pytest.approx(8.0 / 0.03)
    assert r1.reached["A_eff"] == pytest.approx((0.03 ** 2) * 100.0 / (4.0 * math.pi))

    # Friis + Radar + Coaxial + Microstrip + Bifilar
    r2 = deduce(
        {"P_tx_W": 10.0, "G_tx_lin": 10.0, "G_rx_lin": 10.0, "G_lin": 100.0, "lambda_m": 0.1, "d_m": 1000.0, "sigma_rcs": 5.0,
         "eps_r": 2.25, "b_coax": 4.0, "a_coax": 1.0, "h_sub": 1.6, "W_strip": 3.0, "D_sep": 10.0, "d_wire": 1.0},
        ["P_rx_W", "P_radar_W", "Z0_coax", "eps_eff", "Z0_2w"],
        RF_PHOTONICS_LAWS,
    )
    assert not r2.missing
    assert r2.reached["Z0_coax"] == pytest.approx(40.0 * math.log(4.0), rel=1e-4)

    # Guía de ondas (λ_g, v_p, v_g) + Fibra (θ_a, M_modes, disp) + Fabry-Perot + Fotodiodo + T_e
    r3 = deduce(
        {"lambda_m": 0.03, "fc_wg": 6.5e9, "f": 10e9, "v_luz": 3e8, "NA_fiber": 0.25, "V_fiber": 10.0,
         "n1_core": 1.48, "n2_clad": 1.46, "n_idx": 1.5, "L_cav": 0.01, "R_mirror": 0.9, "eta_q": 0.8,
         "I_ph": 1e-3, "B_Hz": 1e6, "F_tot": 2.0},
        ["lambda_g", "vp_wg", "vg_wg", "theta_acc_deg", "M_modes", "disp_s_m", "FSR_Hz", "finesse", "resp_AW", "i_shot", "T_eq_noise_K"],
        RF_PHOTONICS_LAWS,
    )
    assert not r3.missing
    assert r3.reached["M_modes"] == pytest.approx(50.0)
    assert r3.reached["T_eq_noise_K"] == pytest.approx(290.0)


def test_21_to_40_control_instrumentation_power_and_dsp():
    # Cadena SM Instrumentación (galga -> ΔR -> puente Wheatstone -> V_br; + INA + ENOB + Jitter + OSR)
    r1 = deduce(
        {"R": 120.0, "GF": 2.0, "eps_strain": 1e-3, "V_exc": 5.0, "R1": 10e3, "Rg": 2e3,
         "SINAD_dB": 74.0, "f_in": 1e6, "t_jitter": 1e-12, "OSR": 64.0},
        ["V_bridge", "G_ina", "ENOB", "SNR_jit_dB", "dSQNR_osr_dB"],
        CONTROL_DSP_LAWS,
    )
    assert not r1.missing
    assert r1.reached["V_bridge"] == pytest.approx(5.0 * (120.0 * 2.0 * 1e-3) / (4.0 * 120.0))
    assert r1.reached["G_ina"] == pytest.approx(11.0)
    assert r1.reached["ENOB"] == pytest.approx(12.0, rel=1e-2)

    # Control 2º orden + Buck/Boost + DSP (Butterworth, FFT, Matched, OFDM, Raised Cosine)
    r2 = deduce(
        {"zeta_rlc": 0.5, "w0_rlc": 100.0, "wd_rlc": 86.6, "K_p": 9.0, "K_v": 4.0,
         "V_in": 24.0, "V_out": 12.0, "D_buck": 0.5, "D_boost": 0.5, "f_sw": 100e3, "L": 100e-6, "C": 47e-6, "R_load": 20.0,
         "Ap_dB": 1.0, "As_dB": 40.0, "fp_Hz": 1000.0, "fs_Hz": 4000.0, "N_dft": 1024.0,
         "E_s": 1e-3, "N0_psd": 1e-5, "N_sub": 64.0, "B_Hz": 20e6, "Rs_baud": 1e6, "beta_ro": 0.25},
        ["ts_2pct", "ts_5pct", "tr_s", "ess_step", "ess_ramp", "PM_deg", "dV_out_buck", "L_crit",
         "N_butt", "G_fft_dB", "SNR_mf", "T_ofdm", "B_rc_Hz"],
        CONTROL_DSP_LAWS,
    )
    assert not r2.missing
    assert r2.reached["ess_step"] == pytest.approx(0.1)
    assert r2.reached["PM_deg"] == pytest.approx(50.0)
    assert r2.reached["B_rc_Hz"] == pytest.approx(625e3)


def test_41_to_60_info_theory_queues_architecture_and_embedded():
    # Teoría de la información + códigos + cola M/M/1 (cadena 3 saltos: λ, μ -> ρ -> L -> W)
    r1 = deduce(
        {"H_X": 2.0, "H_X_given_Y": 0.5, "L_avg": 2.5, "p_err": 0.5, "p_erase": 0.2,
         "k_code": 4.0, "n_code": 7.0, "d_min": 5.0, "lam_q": 6.0, "mu_q": 10.0},
        ["I_XY", "eta_code", "C_bsc", "C_bec", "R_code", "t_corr", "e_det", "W_q"],
        INFO_COMM_COMP_LAWS,
    )
    assert not r1.missing
    assert r1.reached["I_XY"] == pytest.approx(1.5)
    assert r1.reached["C_bsc"] == pytest.approx(0.0, abs=1e-9)
    assert r1.reached["t_corr"] == pytest.approx(2.0)
    assert r1.reached["W_q"] == pytest.approx(0.25)  # ρ=0.6 -> L=1.5 -> W=1.5/6 = 0.25 s

    # Arquitectura CPU + Embebidos + Térmica
    r2 = deduce(
        {"IC_instr": 1e9, "CPI": 2.0, "f_clk_hz": 2e9, "k_stages": 5.0, "stalls_cpi": 0.25,
         "p_par": 0.8, "N_cores": 8.0, "n_tasks": 3.0, "baud_rate": 115200.0, "n_data_b": 8.0, "n_stop_b": 1.0,
         "n_bytes": 1000.0, "f_spi_hz": 8e6, "Cap_mAh": 2000.0, "I_avg_mA": 50.0,
         "T_amb_C": 25.0, "P_diss_W": 2.0, "R_th_JA": 40.0, "T_jmax_C": 125.0},
        ["T_cpu_s", "MIPS", "S_pipe", "S_gust", "U_rms", "R_uart_bps", "t_spi_s", "t_bat_h", "T_j_C", "P_max_th_W"],
        INFO_COMM_COMP_LAWS,
    )
    assert not r2.missing
    assert r2.reached["T_cpu_s"] == pytest.approx(1.0)
    assert r2.reached["MIPS"] == pytest.approx(1000.0)
    assert r2.reached["t_bat_h"] == pytest.approx(40.0)
    assert r2.reached["T_j_C"] == pytest.approx(105.0)
    assert r2.reached["P_max_th_W"] == pytest.approx(2.5)


def test_61_to_80_acoustics_thermo_quantum_solidstate_and_astro():
    r1 = deduce(
        {"I_ac": 1e-6, "r1_m": 2.0, "r2_m": 20.0, "V_room": 200.0, "A_abs": 40.0,
         "k_th": 200.0, "A_m2": 0.5, "dT_K": 50.0, "L_th": 0.1,
         "T1_K": 300.0, "V1_m3": 1.0, "V2_m3": 2.0, "gamma_ad": 1.4, "n_mol": 1.0, "T_K": 300.0,
         "T_cold": 250.0, "T_hot": 300.0, "n_q": 1.0, "m_q": 9.1093837e-31, "L_well": 1e-9, "dx_m": 1e-10,
         "n_i": 1.5e10, "N_D": 1e16, "N_A": 1e17, "n0_sc": 1e16, "mu_n": 1350.0, "mu_p": 480.0,
         "I_H": 0.01, "B_H": 0.5, "n_hall": 1e22, "t_H": 1e-3,
         "mdot_kgs": 5.0, "Isp_s": 300.0, "rho_atm": 1e-11, "v_orb_ms": 7500.0, "C_D": 2.2, "A_sc": 2.0, "m_sc": 500.0,
         "h_sat_km": 400.0, "rho_refl": 0.9, "S_solar": 1361.0, "A_sail": 100.0},
        ["L_I_dB", "dL_dist_dB", "T60_s", "Qdot_W", "T2_K", "W_iso_J", "dS_iso", "COP_ref",
         "E_well_eV", "dp_min", "p0_sc", "V_bi", "sigma_sc", "V_hall",
         "F_thrust_N", "a_drag", "g_h_ms2", "T_orb_s", "r_sync_km", "F_srp_N"],
        THERMO_QUANTUM_ASTRO_LAWS,
    )
    assert not r1.missing
    assert r1.reached["L_I_dB"] == pytest.approx(60.0)
    assert r1.reached["dL_dist_dB"] == pytest.approx(20.0)
    assert r1.reached["COP_ref"] == pytest.approx(5.0)
    assert r1.reached["r_sync_km"] == pytest.approx(6371.0 + 400.0, rel=1e-4)  # cadena T_orb_s -> r_sync_km!


def test_81_to_100_study_and_engineering_analytics_tools():
    # 81-83: Dimensional, cifras significativas, propagación gaussiana de incertidumbre
    ok_dim, _, _ = dimensional_consistency_check("V", [("A", 1), ("Ω", 1)])
    assert ok_dim is True
    assert significant_figures_round(1234.56, 3) == "1.23e+03"
    val_u, sig_u = propagate_uncertainty("V / R", {"V": (10.0, 0.1), "R": (100.0, 2.0)})
    assert val_u == pytest.approx(0.1)
    assert sig_u == pytest.approx(math.sqrt((0.1 / 100.0) ** 2 + (10.0 * 2.0 / 10000.0) ** 2))

    # 84-90: dB, impedancias complejas, fasores, resistencia E12
    assert decibel_add_incoherent([60.0, 60.0]) == pytest.approx(63.0103, rel=1e-3)
    assert decibel_subtract_noise(63.0103, 60.0) == pytest.approx(60.0, abs=0.02)
    assert parallel_impedances([100 + 0j, 100 + 0j]) == pytest.approx(50 + 0j)
    assert series_impedances([3 + 0j, 0 + 4j]) == pytest.approx(3 + 4j)
    z = phasor_to_rect(5.0, 53.130102)
    mag, deg = rect_to_phasor(z)
    assert mag == pytest.approx(5.0, rel=1e-4) and deg == pytest.approx(53.13, abs=0.02)
    r_e12, err_e12 = standard_e12_resistor(4650.0)
    assert r_e12 == pytest.approx(4700.0) and err_e12 < 0.02

    # 91-94: Nota final, GPA ECTS, SM-2, reparto tiempo de examen
    need, ok = grade_needed_on_final([(6.0, 0.3), (8.0, 0.2)], 0.5, target=5.0)
    assert ok is True and need == pytest.approx(3.2)
    gpa10, gpa4 = weighted_gpa_ects([(8.0, 6.0), (6.0, 6.0)])
    assert gpa10 == pytest.approx(7.0) and gpa4 > 2.0
    ease, days = study_spaced_repetition_next(2.5, 6, 5)
    assert ease >= 2.5 and days >= 15
    budget = exam_time_budget_allocator({"P1": 4.0, "P2": 6.0}, 100.0)
    assert budget["P1"] == pytest.approx(36.0) and budget["P2"] == pytest.approx(54.0)

    # 95-100: IEEE-754, C2, Gray, Hamming(7,4), CRC, auditoría 100
    f32 = binary_ieee754_float32(-12.5)
    assert f32["sign"] == "1" and f32["hex"] == "0xC1480000"
    b8, h8 = twos_complement_encode(-5, 8)
    assert b8 == "11111011" and h8 == "0xFB"
    assert gray_code_convert(gray_code_convert(13), to_binary=True) == 13
    ham = hamming_7_4_encode_decode("1011", flip_pos_1idx=5)
    assert ham["syndrome"] == 5 and ham["decoded"] == "1011"
    assert crc_remainder("11010011101100", "1011") == "100"

    summary = audit_100_catalog_summary()
    assert summary["total"] == 100
    # Verificar que los 6 laboratorios ya cargan el grafo ampliado (> 320 leyes totales)
    total_wired = len(_PHYSICS_LAWS) + len(_CIRCUIT_LAWS) + len(_SIGNALS_LAWS) + len(_TIMING_LAWS) + len(_AERO_LINK_LAWS) + len(_PROB_LAWS)
    assert total_wired >= 320


def test_free_text_multipart_solve_exam_wired_for_new_100():
    from academic_core.application.exam_solver import solve_exam

    # 1) SM Instrumentación encadenado (2 apartados: galga -> ΔR -> Wheatstone; + INA)
    s_sm = solve_exam(
        "Una galga extensométrica de R = 120 Ω con factor de galga GF = 2 y deformación 0.001 se conecta a un puente con V_exc = 5 V. "
        "Además un amplificador de instrumentación tiene R1 = 10 kΩ y Rg = 2 kΩ. "
        "a) Calcula la tensión del puente de Wheatstone. "
        "b) Calcula la ganancia del amplificador de instrumentación.",
        "circuits",
    )
    assert s_sm.all_solved, [(p.label, p.solved, p.error) for p in s_sm.parts]
    assert any(isinstance(q.value, float) and math.isclose(q.value, 0.0025, rel_tol=1e-3) for q in s_sm.by_label("a").values)
    assert any(isinstance(q.value, float) and math.isclose(q.value, 11.0, rel_tol=1e-3) for q in s_sm.by_label("b").values)

    # 2) PPE Cola M/M/1 encadenada en 3 apartados (λ=6, μ=10 -> ρ=0.6 -> L=1.5 -> W=0.25 s)
    s_mm1 = solve_exam(
        "Un servidor M/M/1 tiene tasa de llegadas λ = 6 clientes/s y tasa de servicio μ = 10 clientes/s. "
        "a) Calcula la utilización ρ de la cola. "
        "b) Calcula los clientes medios en el sistema. "
        "c) Calcula el tiempo medio en el sistema por la Ley de Little.",
        "maths",
    )
    assert s_mm1.all_solved, [(p.label, p.solved, p.error) for p in s_mm1.parts]
    assert any(
        math.isclose(float(str(q.value).replace(",", ".")), 0.25, rel_tol=1e-3)
        for q in s_mm1.by_label("c").values
        if str(q.value).replace(",", ".").replace(".", "", 1).isdigit()
    )

    # 3) RF Antena parabólica en 3 apartados (D=2m, λ=3cm, η=0.6 -> G_dish, HPBW, Fraunhofer)
    s_rf = solve_exam(
        "Una antena parabólica tiene diámetro D_ant = 2 m, longitud de onda 3 cm y eficiencia de antena 0.6. "
        "a) Calcula la ganancia de la antena parabólica. "
        "b) Calcula el ancho de haz HPBW. "
        "c) Calcula la distancia de campo lejano de Fraunhofer.",
        "physics",
    )
    assert s_rf.all_solved, [(p.label, p.solved, p.error) for p in s_rf.parts]
    assert any(isinstance(q.value, float) and math.isclose(q.value, 1.05, rel_tol=1e-2) for q in s_rf.by_label("b").values)
    assert any(isinstance(q.value, float) and math.isclose(q.value, 8.0 / 0.03, rel_tol=1e-2) for q in s_rf.by_label("c").values)

    # 4) Puente QML runQuickTool (herramientas rápidas de pantalla ExamSolver.qml)
    from academic_core.ui.qml_exam_solver import ExamSolverBridge
    bridge = ExamSolverBridge()
    assert "4700" in bridge.runQuickTool("e12", "4650")
    assert "0xC1480000" in bridge.runQuickTool("ieee754", "-12.5")
    assert "Síndrome=5" in bridge.runQuickTool("hamming", "1011", "5")
    assert "100" in bridge.runQuickTool("crc", "11010011101100", "1011")
    assert "3.20" in bridge.runQuickTool("final_grade", "6:0.3, 8:0.2", "0.5")
    assert "consistente" in bridge.runQuickTool("dim_check", "V", "A^1 * Ω^1")
