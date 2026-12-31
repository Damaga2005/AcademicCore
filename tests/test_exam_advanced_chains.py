# SPDX-License-Identifier: MIT
"""Pruebas de cadenas avanzadas de los 6 laboratorios desde texto libre (solve_exam)."""

from __future__ import annotations

import math

import pytest

from academic_core.application.exam_solver import solve_exam


def _val(part, key: str) -> float:
    for q in part.values:
        if q.key == key and isinstance(q.value, (int, float)):
            return float(q.value)
    raise KeyError(f"{key} not in {[q.key for q in part.values]}")


def test_math_ode_laplace_vector_and_eigen_chains():
    # 1) EDO de 2º orden -> encadenada a Transformada de Laplace en el apartado b)
    s_ode = solve_exam(
        "Resuelve la EDO y'' - y = 0 con y(0) = 1 y y'(0) = 1. "
        "a) Resuelve la ecuación diferencial y(t). "
        "b) Calcula la transformada de Laplace de la solución.",
        "maths",
    )
    assert s_ode.all_solved, [(p.label, p.solved, p.error) for p in s_ode.parts]
    assert "exp(t)" in s_ode.by_label("a").summary
    assert "1/(s - 1)" in s_ode.by_label("b").summary

    # 2) Cálculo vectorial: divergencia y rotacional en apartados encadenados
    s_vec = solve_exam(
        "Dado el campo F(x, y, z) = (x^2, y^2, z^2). "
        "a) Calcula la divergencia de F. "
        "b) Calcula el rotacional de F.",
        "maths",
    )
    assert s_vec.all_solved
    assert "2*x + 2*y + 2*z" in s_vec.by_label("a").summary
    assert "(0, 0, 0)" in s_vec.by_label("b").summary

    # 3) Autovalores y diagonalización
    s_eig = solve_exam(
        "Dada la matriz A = [[4, 1], [2, 3]]. "
        "a) Halla los autovalores de A. "
        "b) Diagonaliza A.",
        "maths",
    )
    assert s_eig.all_solved
    assert _val(s_eig.by_label("a"), "lambda_1") == pytest.approx(5.0)
    assert _val(s_eig.by_label("a"), "lambda_2") == pytest.approx(2.0)
    assert "mat_D" in {q.key for q in s_eig.by_label("b").values}


def test_circuits_rlc_transient_bode_and_semiconductors():
    # 1) Transitorio RLC subamortiguado en 4 saltos (R, L, C -> α, ω0, ζ, ωd, Mp, tp)
    s_rlc = solve_exam(
        "Un circuito RLC serie tiene R = 20 Ω, L = 10 mH y C = 10 µF. "
        "a) Calcula el factor de amortiguamiento α, la frecuencia natural ω0 y el coeficiente de amortiguamiento ζ. "
        "b) Calcula la frecuencia amortiguada ωd, el sobreimpulso Mp y el tiempo de pico tp.",
        "circuits",
    )
    assert s_rlc.all_solved, [(p.label, p.solved, p.error) for p in s_rlc.parts]
    assert _val(s_rlc.by_label("a"), "alpha_rlc") == pytest.approx(1000.0, rel=1e-4)
    assert _val(s_rlc.by_label("a"), "zeta_rlc") == pytest.approx(1000.0 / math.sqrt(1.0 / (10e-3 * 10e-6)), rel=1e-4)
    assert _val(s_rlc.by_label("b"), "Mp_pct") > 0

    # 2) Bode RC sin netlist (R, C, f -> fc -> |H|, dB, fase)
    s_bode = solve_exam(
        "Un circuito RC con R = 1 kΩ y C = 159.15 nF opera a f = 1 kHz. "
        "Calcula la ganancia en dB de Bode y la fase de transferencia ∠H.",
        "circuits",
    )
    assert s_bode.all_solved
    assert _val(s_bode.parts[0], "H_dB") == pytest.approx(-3.01, abs=0.05)
    assert _val(s_bode.parts[0], "phase_deg") == pytest.approx(-45.0, abs=0.2)

    # 3) MOSFET zona triodo + r_on
    s_mos = solve_exam(
        "Un MOSFET en zona triodo tiene K = 2 mA/V², V_ov = 2 V y V_DS = 0.5 V. "
        "Calcula la corriente en zona triodo y la resistencia de canal r_on.",
        "circuits",
    )
    assert s_mos.all_solved
    assert _val(s_mos.parts[0], "ID_triode") == pytest.approx(2e-3 * (2.0 * 0.5 - 0.5 * 0.25), rel=1e-4)
    assert _val(s_mos.parts[0], "r_on") == pytest.approx(250.0, rel=1e-4)


def test_signals_digital_comms_evm_and_ber():
    # EVM desde SNR_dB (2 saltos: SNR_dB -> SNR_lin -> EVM_pct -> EVM_dB) + BER 16-QAM
    s_com = solve_exam(
        "Un enlace 16-QAM opera con SNR = 20 dB, Eb/N0 = 10 dB y Rb = 40 Mbps. "
        "a) Calcula la EVM en porcentaje y la EVM en dB. "
        "b) Calcula la tasa de símbolos Rs y la BER de 16-QAM.",
        "signals",
    )
    assert s_com.all_solved, [(p.label, p.solved, p.error) for p in s_com.parts]
    assert _val(s_com.by_label("a"), "EVM_pct") == pytest.approx(10.0, rel=1e-4)
    assert _val(s_com.by_label("a"), "EVM_dB") == pytest.approx(-20.0, rel=1e-4)
    assert _val(s_com.by_label("b"), "Rs_baud") == pytest.approx(10e6, rel=1e-4)
    assert 0 < _val(s_com.by_label("b"), "BER_mqam") < 1e-2


def test_digital_cache_paging_and_cmos_power():
    # 1) Caché 4-vías (3 saltos: offset, conjuntos -> index -> tag) + AMAT
    s_cache = solve_exam(
        "Una caché de 32 KiB con bloques de 64 B, asociatividad de 4 vías y direcciones físicas de 32 bits tiene t_hit = 1, tasa de fallos 5% y penalización 40. "
        "a) Calcula los bits de offset, los bits de índice y los bits de tag. "
        "b) Calcula el AMAT.",
        "digital",
    )
    assert s_cache.all_solved, [(p.label, p.solved, p.error) for p in s_cache.parts]
    assert _val(s_cache.by_label("a"), "offset_bits") == pytest.approx(6.0)
    assert _val(s_cache.by_label("a"), "index_bits") == pytest.approx(7.0)
    assert _val(s_cache.by_label("a"), "tag_bits") == pytest.approx(19.0)
    assert _val(s_cache.by_label("b"), "AMAT") == pytest.approx(3.0)

    # 2) Potencia total CMOS (dinámica + estática -> total)
    s_cmos = solve_exam(
        "Un circuito CMOS opera a 500 MHz con α = 0.5, C_L = 10 pF, V_DD = 1.2 V e I_leak = 2 mA. "
        "Calcula la potencia dinámica, la potencia estática y el consumo total CMOS.",
        "digital",
    )
    assert s_cmos.all_solved
    p_dyn = 0.5 * 10e-12 * (1.2 ** 2) * 500e6
    p_stat = 1.2 * 2e-3
    assert _val(s_cmos.parts[0], "P_cmos_W") == pytest.approx(p_dyn + p_stat, rel=1e-4)


def test_aero_plane_change_visibility_thermal_and_bieliptic():
    # 1) Cambio de plano + horizonte de satélite + balance térmico + potencia solar
    s_aero = solve_exam(
        "Un satélite en órbita a 800 km con velocidad orbital de 7.45 km/s realiza un cambio de inclinación de 10°. "
        "El flujo solar es S = 1361 W/m², absortividad α = 0.6, emisividad ε = 0.8, área de paneles A = 4 m² y eficiencia 25%. "
        "a) Calcula el Δv del cambio de plano orbital. "
        "b) Calcula el semiángulo de cobertura al horizonte y la distancia al horizonte. "
        "c) Calcula la temperatura de equilibrio térmico y la potencia de los paneles solares.",
        "aerospace",
    )
    assert s_aero.all_solved, [(p.label, p.solved, p.error) for p in s_aero.parts]
    assert _val(s_aero.by_label("a"), "dv_plane") == pytest.approx(2 * 7450 * math.sin(math.radians(5.0)), rel=1e-3)
    assert _val(s_aero.by_label("b"), "d_hor_km") == pytest.approx(math.sqrt(7171.0 ** 2 - 6371.0 ** 2), rel=1e-3)
    assert _val(s_aero.by_label("c"), "P_solar_W") == pytest.approx(0.25 * 4.0 * 1361.0, rel=1e-3)

    # 2) Transferencia bi-elíptica
    s_bi = solve_exam(
        "Una transferencia bi-elíptica parte de r1 = 7000 km hasta r2 = 105000 km con apogeo intermedio rb = 210000 km. "
        "Calcula el Δv de la transferencia bi-elíptica.",
        "aerospace",
    )
    assert s_bi.all_solved
    assert _val(s_bi.parts[0], "dv_biel_kms") > 0


def test_physics_2d_projectile_collisions_and_rotation():
    # 1) Tiro parabólico 2D (resuelto por motor de Física con t_vuelo, h_max, alcance)
    s_proj = solve_exam(
        "Un proyectil se lanza con velocidad inicial v0 = 20 m/s y ángulo θ = 30°. "
        "Calcula el tiempo de vuelo, la altura máxima y el alcance.",
        "physics",
    )
    assert s_proj.all_solved, [(p.label, p.solved, p.error) for p in s_proj.parts]
    vals_p = {q.key: q.value for q in s_proj.parts[0].values if isinstance(q.value, (int, float))}
    t_v = vals_p.get("t_vuelo", vals_p.get("tiempo_vuelo_en_parabolico_s"))
    h_m = vals_p.get("h_max", vals_p.get("altura_maxima_en_parabolico_m"))
    alc = vals_p.get("R_alcance", vals_p.get("alcance_m"))
    assert t_v == pytest.approx(2.0 * 10.0 / 9.80665, rel=5e-3)
    assert h_m == pytest.approx(100.0 / (2.0 * 9.80665), rel=5e-3)
    assert alc == pytest.approx((20.0 * math.cos(math.radians(30.0))) * (20.0 / 9.80665), rel=5e-3)

    # 2) Dinámica rotacional (4 saltos: m, R, τ, t -> I -> α -> ω -> L y Ek_rot)
    s_rot = solve_exam(
        "Un disco de masa 4 kg y radio R = 0.5 m recibe un torque τ = 2 N·m durante 5 s. "
        "Calcula el momento de inercia, la aceleración angular, la velocidad angular y la energía cinética rotacional.",
        "physics",
    )
    assert s_rot.all_solved
    # I = 0.5 * 4 * 0.25 = 0.5; alpha = 4; omega = 20; Ek_rot = 0.5 * 0.5 * 400 = 100 J
    assert _val(s_rot.parts[0], "I_rot") == pytest.approx(0.5, rel=1e-4)
    assert _val(s_rot.parts[0], "omega_rot") == pytest.approx(20.0, rel=1e-4)
    assert _val(s_rot.parts[0], "Ek_rot") == pytest.approx(100.0, rel=1e-4)
