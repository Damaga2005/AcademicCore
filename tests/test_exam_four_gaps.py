# SPDX-License-Identifier: MIT
"""Pruebas para integrales de línea/superficie, Monte Carlo BER, FSM en prosa y transitorios con conmutación múltiple."""

from __future__ import annotations

import math

import pytest

from academic_core.application.exam_solver import solve_exam


def _val(part, key: str) -> float:
    for q in part.values:
        if q.key == key and isinstance(q.value, (int, float)):
            return float(q.value)
    raise KeyError(f"{key} not in {[q.key for q in part.values]}")


def test_math_parametrized_line_and_surface_integrals():
    # 1) Integral de línea: F = (x, y, z), r(t) = (t, t^2, t^3), t en [0, 1]
    # F(r(t))·r'(t) = t + 2t^3 + 3t^5 -> ∫_0^1 = 1/2 + 1/2 + 1/2 = 3/2 = 1.5
    s_line = solve_exam(
        "Dado el campo F(x, y, z) = (x, y, z) y la curva r(t) = (t, t^2, t^3) con t en [0, 1]. "
        "Calcula la integral de línea de F a lo largo de la curva.",
        "maths",
    )
    assert s_line.all_solved, [(p.label, p.solved, p.error) for p in s_line.parts]
    assert _val(s_line.parts[0], "line_int") == pytest.approx(1.5, rel=1e-6)

    # 2) Integral de superficie (flujo): F = (0, 0, z), r(u, v) = (u, v, 2) con u en [0, 3], v en [0, 4]
    # r_u × r_v = (0, 0, 1), F·(r_u × r_v) = 2 -> Φ = 2 * 3 * 4 = 24
    s_surf = solve_exam(
        "Dado F(x, y, z) = (0, 0, z) y la superficie r(u, v) = (u, v, 2) con u en [0, 3] y v en [0, 4]. "
        "Calcula el flujo de la integral de superficie.",
        "maths",
    )
    assert s_surf.all_solved, [(p.label, p.solved, p.error) for p in s_surf.parts]
    assert _val(s_surf.parts[0], "flux_S") == pytest.approx(24.0, rel=1e-6)


def test_signals_monte_carlo_ber_bpsk_and_16qam():
    # BPSK en AWGN a Eb/N0 = 4 dB -> BER teórica ≈ 0.01250
    s_mc = solve_exam(
        "Un enlace BPSK opera en canal AWGN con Eb/N0 = 4 dB. "
        "a) Calcula la BER por simulación Monte Carlo con N = 50000 bits. "
        "b) Calcula la BER teórica.",
        "signals",
    )
    assert s_mc.all_solved, [(p.label, p.solved, p.error) for p in s_mc.parts]
    ber_mc = _val(s_mc.by_label("a"), "BER_mc")
    ber_teo = _val(s_mc.by_label("a"), "BER_teo")
    assert ber_mc == pytest.approx(ber_teo, rel=0.15)

    # 16-QAM Monte Carlo a Eb/N0 = 8 dB
    s_qam = solve_exam(
        "Un sistema 16-QAM opera con Eb/N0 = 8 dB. "
        "Calcula la BER mediante simulación Monte Carlo con N = 60000 bits.",
        "signals",
    )
    assert s_qam.all_solved
    assert _val(s_qam.parts[0], "BER_mc") == pytest.approx(_val(s_qam.parts[0], "BER_teo"), rel=0.2)


def test_digital_fsm_from_prose_structure_and_simulation():
    # Detector de secuencia Mealy "11" (2 estados S0, S1)
    s_fsm = solve_exam(
        "Una máquina de estados FSM tiene transiciones: S0 --0/0--> S0, S0 --1/0--> S1, S1 --0/0--> S0, S1 --1/1--> S1. "
        "a) Indica el número de estados, biestables mínimos y tipo de FSM. "
        "b) Simula la FSM para la entrada 011011.",
        "digital",
    )
    assert s_fsm.all_solved, [(p.label, p.solved, p.error) for p in s_fsm.parts]
    assert _val(s_fsm.by_label("a"), "fsm_states") == pytest.approx(2.0)
    assert _val(s_fsm.by_label("a"), "fsm_ff") == pytest.approx(1.0)
    out_q = next(q for q in s_fsm.by_label("b").values if q.key == "fsm_out")
    assert out_q.value == "001001"


def test_circuits_multiswitch_piecewise_rc_transient():
    # RC con R = 1 kΩ, C = 100 µF (τ = 0.1 s), V_s = 10 V, v(0) = 0 V;
    # en t = 0.1 s conmuta a V_s2 = 0 V -> descarga exponencial desde v(0.1) = 10*(1 - e^-1)
    s_sw = solve_exam(
        "Un circuito RC tiene R = 1 kΩ, C = 100 µF, V_s = 10 V y v(0) = 0 V. "
        "En t = 0.1 s el interruptor conmuta a V_s2 = 0 V. "
        "a) Calcula v(0.1 s). "
        "b) Calcula v(0.2 s) e i(0.2 s).",
        "circuits",
    )
    assert s_sw.all_solved, [(p.label, p.solved, p.error) for p in s_sw.parts]
    v_01 = 10.0 * (1.0 - math.exp(-1.0))
    v_02 = v_01 * math.exp(-1.0)
    i_02 = (0.0 - v_02) / 1000.0
    assert _val(s_sw.by_label("a"), "v_0.1") == pytest.approx(v_01, rel=1e-4)
    assert _val(s_sw.by_label("b"), "v_0.2") == pytest.approx(v_02, rel=1e-4)
    assert _val(s_sw.by_label("b"), "i_0.2") == pytest.approx(i_02, rel=1e-4)
