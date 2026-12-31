# SPDX-License-Identifier: MIT
"""Verificación exacta y fail-closed de la segunda tanda de 50 mejoras (Mejoras 51-100)."""

from __future__ import annotations

import math

import pytest

from academic_core.application.deductive_chain import deduce
from academic_core.application.exam_export import (
    export_solution_csv,
    export_solution_python_script,
    solution_to_slides_markdown,
)
from academic_core.application.exam_laws_wave2 import (
    CIRCUIT_LAWS_WAVE2,
    MIXED_LAWS_WAVE2,
    PHYSICS_LAWS_WAVE2,
)
from academic_core.application.exam_solver import ExamPartResult, ExamQuantity, ExamSolution, solve_exam
from academic_core.application.exam_verification_tools import (
    audit_solution_report,
    check_conservation,
    check_physical_bounds,
    convert_angle,
    convert_energy,
    convert_frequency,
    convert_power_level,
    convert_pressure,
    convert_si_prefix,
    convert_temperature,
)


def test_package_6_physics_wave2_51_to_60():
    # 51-52. Relatividad especial (v = 0.6c -> γ = 1.25)
    c0 = 299_792_458.0
    d1 = deduce({"v": 0.6 * c0, "dt0": 4.0, "L0": 10.0, "m": 1.0}, ["gamma_rel", "dt_rel", "L_rel", "E0_rel", "Ek_rel"], PHYSICS_LAWS_WAVE2)
    assert d1.all_known["gamma_rel"] == pytest.approx(1.25, rel=1e-6)
    assert d1.all_known["dt_rel"] == pytest.approx(5.0, rel=1e-6)
    assert d1.all_known["L_rel"] == pytest.approx(8.0, rel=1e-6)
    assert d1.all_known["Ek_rel"] == pytest.approx(0.25 * c0 * c0, rel=1e-6)

    # 53-55. Fluidos (Bernoulli), Arquímedes, Gravitación
    d2 = deduce(
        {"v1": 2.0, "A1": 4.0, "A2": 2.0, "P1": 100_000.0, "rho_f": 1000.0, "V_sub": 0.1, "M_planet": 5.972e24, "R_planet": 6.371e6},
        ["v2", "P2", "E_buoy", "v_esc"],
        PHYSICS_LAWS_WAVE2,
    )
    assert d2.all_known["v2"] == pytest.approx(4.0, rel=1e-6)
    assert d2.all_known["P2"] == pytest.approx(94_000.0, rel=1e-6)
    assert d2.all_known["v_esc"] == pytest.approx(11186.0, rel=1e-2)

    # 56-60. Guía TE10, fibra óptica NA/V, efecto piel, Stefan-Boltzmann/Wien, péndulo
    d3 = deduce(
        {"a_wg": 0.02286, "eps_r": 1.0, "n1_core": 1.5, "n2_clad": 1.48, "a_core": 4e-6, "lambda_m": 1.55e-6, "f": 1e6, "sigma_cond": 5.8e7, "eps_rad": 1.0, "A_m2": 1.0, "T_K": 1000.0, "L_pend": 9.80665 / (4.0 * math.pi * math.pi)},
        ["fc_wg", "NA_fiber", "V_fiber", "delta_skin", "P_rad", "lambda_wien", "T_pend"],
        PHYSICS_LAWS_WAVE2,
    )
    assert not d3.missing
    assert d3.all_known["fc_wg"] == pytest.approx(6.557e9, rel=1e-2)
    assert d3.all_known["T_pend"] == pytest.approx(1.0, rel=1e-5)


def test_package_7_circuits_wave2_61_to_70():
    # 61-64. AC potencia, trifásica, Buck, Boost
    d1 = deduce(
        {"V_rms": 230.0, "I_rms": 10.0, "pf": 0.8, "V_line": 400.0, "I_line": 10.0, "V_in": 12.0, "V_out": 5.0},
        ["S_VA", "P_ac", "Q_var", "P_3ph", "D_buck"],
        CIRCUIT_LAWS_WAVE2,
    )
    assert d1.all_known["S_VA"] == pytest.approx(2300.0)
    assert d1.all_known["P_ac"] == pytest.approx(1840.0)
    assert d1.all_known["Q_var"] == pytest.approx(1380.0, rel=1e-5)
    assert d1.all_known["D_buck"] == pytest.approx(5.0 / 12.0, rel=1e-6)

    # 64b-70. Boost, ruido térmico, Friis, S21/IL, Neper->dB, 555, Zener
    d2 = deduce(
        {"V_in": 12.0, "V_out": 24.0, "T_K": 300.0, "R": 1000.0, "B_Hz": 1e6, "F1": 2.0, "F2": 10.0, "G1": 10.0, "S11_mag": 0.6, "alpha_Np": 1.0, "RA": 1000.0, "RB": 1000.0, "C": 1e-6, "V_Z": 5.1, "I_Z": 0.01, "I_L": 0.02},
        ["D_boost", "v_noise", "F_tot", "NF_tot_dB", "S21_mag", "IL_dB", "alpha_dB", "f_555", "R_s_zener"],
        CIRCUIT_LAWS_WAVE2,
    )
    assert not d2.missing
    assert d2.all_known["D_boost"] == pytest.approx(0.5, rel=1e-6)
    assert d2.all_known["F_tot"] == pytest.approx(2.9, rel=1e-6)
    assert d2.all_known["S21_mag"] == pytest.approx(0.8, rel=1e-6)
    assert d2.all_known["R_s_zener"] == pytest.approx(230.0, rel=1e-6)


def test_package_8_mixed_wave2_71_to_80():
    d = deduce(
        {"sigma": 10.0, "n_samp": 100.0, "p_bin": 0.5, "r_rate": 0.1, "p_par": 0.8, "N_cores": 4.0, "V_ref": 5.12, "N_bits": 8.0, "m_data": 4.0, "df_norm": 0.1, "P_c": 100.0, "m_am": 1.0, "df_fm": 75e3, "fm_max": 15e3, "r_p": 7000.0, "r_a": 14000.0, "mu_km3": 398600.4418, "r_km": 7000.0},
        ["se_mean", "ME_95", "H_bin", "t_double", "S_amdahl", "LSB_V", "r_hamming", "N_fir", "tau_g", "P_am", "BW_fm", "a_orb", "e_orb", "v_visviva"],
        MIXED_LAWS_WAVE2,
    )
    assert not d.missing
    assert d.all_known["se_mean"] == pytest.approx(1.0)
    assert d.all_known["H_bin"] == pytest.approx(1.0)
    assert d.all_known["S_amdahl"] == pytest.approx(2.5, rel=1e-6)
    assert d.all_known["r_hamming"] == pytest.approx(3.0)
    assert d.all_known["P_am"] == pytest.approx(150.0)
    assert d.all_known["BW_fm"] == pytest.approx(180e3)
    assert d.all_known["a_orb"] == pytest.approx(10500.0)
    assert d.all_known["e_orb"] == pytest.approx(1.0 / 3.0, rel=1e-6)


def test_packages_9_and_10_converters_bounds_exports_and_bridge(tmp_path):
    # 81-87. Conversores universales SI
    assert convert_si_prefix(1.5, "k", "m") == pytest.approx(1.5e6)
    assert convert_angle(180.0, "deg", "rad") == pytest.approx(math.pi)
    assert convert_temperature(100.0, "C", "F") == pytest.approx(212.0)
    with pytest.raises(ValueError):
        convert_temperature(-300.0, "C", "K")
    assert convert_pressure(1.0, "atm", "Pa") == pytest.approx(101325.0)
    assert convert_energy(1.0, "Wh", "J") == pytest.approx(3600.0)
    assert convert_frequency(60.0, "rpm", "Hz") == pytest.approx(1.0)
    assert convert_power_level(30.0, "dBm", "W") == pytest.approx(1.0)

    # 88-90. Plausibilidad física fail-closed, conservación y auditoría
    bad_sol = ExamSolution("physics", (ExamPartResult("a", "v?", True, "physics", "v = 5e8 m/s", (ExamQuantity("v", "v", 5e8, "m/s"),)),))
    ok_b, alerts_b = check_physical_bounds(bad_sol)
    assert ok_b is False and len(alerts_b) == 1
    ok_c, err_c = check_conservation(100.0, 80.0, 20.0)
    assert ok_c is True and err_c == pytest.approx(0.0)
    rep = audit_solution_report(bad_sol)
    assert rep.physically_plausible is False and rep.solved_count == 1

    # 91-93. Exportación CSV, Python script y Diapositivas Marp
    sol = solve_exam("NETLIST:\nV1 1 0 12\nR1 1 2 1k\nR2 2 0 2k\n\na) Calcula las tensiones en los nodos.", "circuits")
    p_csv = export_solution_csv(sol, tmp_path / "res.csv")
    p_py = export_solution_python_script(sol, tmp_path / "res.py", statement="Divisor")
    slides = solution_to_slides_markdown(sol, statement="Divisor")
    assert "apartado,clave,magnitud" in p_csv.read_text(encoding="utf-8")
    assert "RESULTS = {" in p_py.read_text(encoding="utf-8")
    assert "marp: true" in slides

    # 94-99. ExamSolverBridge: checkUserAnswer, cleanStatementHeaders, liveStats, exportToPath("csv"/"py"/"slides")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from academic_core.ui.qml_exam_solver import ExamSolverBridge

    _app = QApplication.instance() or QApplication([])
    b = ExamSolverBridge()
    b.setText("UNIVERSITAT POLITÈCNICA DE CATALUNYA\nETSETB\nCalculeu la freqüència.")
    b.cleanStatementHeaders()
    assert "UNIVERSITAT" not in b.view["text"]
    assert "CA" in b.view["liveStats"]
    b._apply_solution(sol)
    assert b.view["physicalOk"] is True
    chk_ok = b.checkUserAnswer(0, "8.01")
    chk_bad = b.checkUserAnswer(0, "3.0")
    assert chk_ok["ok"] is True and chk_bad["ok"] is False
    assert b.exportToPath("csv", str(tmp_path / "b.csv")) is True
    assert b.exportToPath("py", str(tmp_path / "b.py")) is True
    assert b.exportToPath("slides", str(tmp_path / "b.md")) is True


def test_natural_language_solve_exam_wired_for_extended_laws():
    # Física en texto libre (lente delgada, guía TE10, fibra óptica y relatividad)
    s_lens = solve_exam(
        "Una lente delgada de distancia focal 10 cm tiene un objeto a 30 cm. "
        "a) Calcula la posición de la imagen s' y el aumento lateral. "
        "b) Calcula la potencia óptica en dioptrías.",
        "physics",
    )
    assert s_lens.all_solved is True
    assert any(math.isclose(q.value, 0.15, rel_tol=1e-4) for q in s_lens.parts[0].values if isinstance(q.value, float))
    assert any(math.isclose(q.value, 10.0, rel_tol=1e-4) for q in s_lens.parts[1].values if isinstance(q.value, float))

    s_wg = solve_exam("Una guía de onda rectangular tiene a = 22.86 mm. Calcula la frecuencia de corte del modo TE10.", "physics")
    assert s_wg.all_solved is True
    assert s_wg.parts[0].values[0].value == pytest.approx(6.557e9, rel=1e-2)

    s_rel = solve_exam("Una nave viaja a v = 0.6 c con tiempo propio Δt0 = 4 s. Calcula el factor de Lorentz γ y la dilatación temporal Δt.", "physics")
    assert s_rel.all_solved is True
    vrel = {q.key: q.value for q in s_rel.parts[0].values}
    assert vrel["gamma_rel"] == pytest.approx(1.25, rel=1e-5)
    assert vrel["dt_rel"] == pytest.approx(5.0, rel=1e-5)

    # Circuitos en texto libre (RLC resonancia + Friis + adaptador λ/4)
    s_rlc = solve_exam(
        "Un circuito RLC serie tiene R = 10 Ω, L = 1 mH y C = 1 µF. "
        "a) Calcula la frecuencia de resonancia f0 y el factor de calidad Q. "
        "b) Calcula el ancho de banda BW.",
        "circuits",
    )
    assert s_rlc.all_solved is True

    s_friis = solve_exam("Dos etapas RF en cascada tienen F1 = 2, G1 = 10 y F2 = 10. Calcula el factor de ruido total de Friis y la figura de ruido NF.", "circuits")
    assert s_friis.all_solved is True
    vf = {q.key: q.value for q in s_friis.parts[0].values}
    assert vf["F_tot"] == pytest.approx(2.9, rel=1e-5)

    # PPE en texto libre (Normal, Exponencial y Uniforme)
    s_norm = solve_exam("Sea X ~ N(10, 2). Calcula P(X <= 10).", "maths")
    assert s_norm.all_solved is True
    assert s_norm.parts[0].values[-1].value == pytest.approx(0.5, rel=1e-5)

    s_exp = solve_exam("Sea X ~ Exp(0.5). a) Calcula la media E[X]. b) Calcula P(X > 2).", "maths")
    assert s_exp.all_solved is True
    assert s_exp.parts[0].values[0].value == pytest.approx(2.0, rel=1e-5)
    assert s_exp.parts[1].values[0].value == pytest.approx(math.exp(-1.0), rel=1e-5)

    # Lógica Digital en texto libre (memoria, Amdahl y Hamming)
    s_mem = solve_exam("Una memoria tiene 4096 palabras de 16 bits. Calcula los bits de dirección y la capacidad en KiB.", "digital")
    assert s_mem.all_solved is True
    vmem = {q.key: q.value for q in s_mem.parts[0].values}
    assert vmem["addr_bits"] == pytest.approx(12.0) and vmem["mem_KiB"] == pytest.approx(8.0)

    s_amd = solve_exam("Un programa es 80% paralelizable en 4 núcleos. Calcula la aceleración por ley de Amdahl.", "digital")
    assert s_amd.all_solved is True and s_amd.parts[0].values[0].value == pytest.approx(2.5, rel=1e-5)

    # Señales en texto libre (Shannon 2-hop, FIR Hamming 2-hop, FM Carson)
    s_sh = solve_exam("Un canal de ancho de banda B = 1 kHz tiene SNR = 0 dB. Calcula la capacidad de Shannon C.", "signals")
    assert s_sh.all_solved is True
    assert any(math.isclose(q.value, 1000.0, rel_tol=1e-5) for q in s_sh.parts[0].values if isinstance(q.value, float))

    s_fir = solve_exam("Un filtro FIR con ventana Hamming tiene ancho de transición ΔF = 0.1. Calcula el orden N y el retardo de grupo τ_g.", "signals")
    assert s_fir.all_solved is True
    vfir = {q.key: q.value for q in s_fir.parts[0].values}
    assert vfir["N_fir"] == pytest.approx(33.0) and vfir["tau_g"] == pytest.approx(16.0)

    # Aeroespacial en texto libre (Tsiolkovsky + Link Budget 3-hop P_rx -> C/N0 -> Eb/N0)
    s_rock = solve_exam("Un cohete tiene Isp = 300 s, m0 = 1000 kg y mf = 500 kg. Calcula el impulso Δv de Tsiolkovsky.", "aerospace")
    assert s_rock.all_solved is True
    assert s_rock.parts[0].values[0].value == pytest.approx(300.0 * 9.80665 * math.log(2.0), rel=1e-4)

    s_lnk = solve_exam("Un enlace satélite tiene EIRP = 40 dBW, FSPL = 160 dB, G_rx = 20 dBi, T_sys = 290 K y tasa Rb = 1 Mbps. Calcula P_rx, C/N0 y Eb/N0.", "aerospace")
    assert s_lnk.all_solved is True
    vlnk = {q.key: q.value for q in s_lnk.parts[0].values}
    assert vlnk["Prx_dBW"] == pytest.approx(-100.0, rel=1e-5)
    assert len(s_lnk.parts[0].steps) >= 3

    # Nuevas cadenas multi-salto en texto libre (Carnot, Radiactivo 2-hop, Parámetros S 2-hop, Potencia AC 2-hop, TLC->IC95 2-hop, Entropía)
    s_rad = solve_exam("Una muestra radiactiva tiene N0 = 1000 y semivida t_half = 10 s. Calcula N(t) tras 20 s.", "physics")
    assert s_rad.all_solved is True and any(math.isclose(q.value, 250.0, rel_tol=1e-4) for q in s_rad.parts[0].values if isinstance(q.value, float))

    s_car = solve_exam("Una máquina térmica opera entre foco caliente 600 K y foco frío 300 K. Calcula el rendimiento máximo de Carnot.", "physics")
    assert s_car.all_solved is True and s_car.parts[0].values[0].value == pytest.approx(0.5, rel=1e-5)

    s_sp = solve_exam("Una red sin pérdidas tiene |S11| = 0.6. Calcula |S21| y las pérdidas de inserción IL.", "circuits")
    assert s_sp.all_solved is True
    vsp = {q.key: q.value for q in s_sp.parts[0].values}
    assert vsp["S21_mag"] == pytest.approx(0.8, rel=1e-5)

    s_ac = solve_exam("Una carga AC tiene V_rms = 230 V, I_rms = 10 A y factor de potencia 0.8. Calcula la potencia aparente, la potencia activa y la potencia reactiva.", "circuits")
    assert s_ac.all_solved is True
    vac = {q.key: q.value for q in s_ac.parts[0].values}
    assert vac["P_ac"] == pytest.approx(1840.0, rel=1e-5) and vac["Q_var"] == pytest.approx(1380.0, rel=1e-4)

    s_tlc = solve_exam("Una muestra de 100 datos tiene desviación = 10. Calcula el margen de error del intervalo de confianza IC 95.", "maths")
    assert s_tlc.all_solved is True
    assert any(math.isclose(q.value, 1.96, rel_tol=1e-2) for q in s_tlc.parts[0].values if isinstance(q.value, float))

    s_ent = solve_exam("Una fuente binaria tiene p = 0.5. Calcula la entropía de Shannon H(p).", "maths")
    assert s_ent.all_solved is True and s_ent.parts[0].values[0].value == pytest.approx(1.0, rel=1e-5)
