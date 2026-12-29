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


def test_math_implicit_curves_and_gauss_surfaces():
    # 1) Segmento sin parametrizar: F = (x, y, z) de (0, 0, 0) a (2, 0, 0) -> ∫_0^2 x dx = 2
    s_seg = solve_exam(
        "Dado F(x, y, z) = (x, y, z), calcula la integral de línea a lo largo del segmento de (0, 0, 0) a (2, 0, 0).",
        "maths",
    )
    assert s_seg.all_solved
    assert _val(s_seg.parts[0], "line_int") == pytest.approx(2.0, rel=1e-6)

    # 2) Circunferencia de radio R = 3 sin parametrizar: F = (-y, x, 0) -> ∫_0^(2π) 9 dt = 18π
    s_circ = solve_exam(
        "Dado F(x, y, z) = (-y, x, 0), calcula la circulación (integral de línea) sobre la circunferencia de radio 3.",
        "maths",
    )
    assert s_circ.all_solved
    assert _val(s_circ.parts[0], "line_int") == pytest.approx(18.0 * math.pi, rel=1e-5)

    # 3) Teorema de Gauss sobre esfera de radio 2: F = (x, y, z) -> div = 3 -> Φ = 3 * (4/3)π·2³ = 32π
    s_sph = solve_exam(
        "Dado F(x, y, z) = (x, y, z), calcula el flujo de superficie saliente por Gauss a través de una esfera de radio 2.",
        "maths",
    )
    assert s_sph.all_solved
    assert _val(s_sph.parts[0], "flux_S") == pytest.approx(32.0 * math.pi, rel=1e-5)

    # 4) Teorema de Gauss sobre cubo de lado 3: F = (2*x, y, z) -> div = 4 -> Φ = 4 * 27 = 108
    s_cube = solve_exam(
        "Dado F(x, y, z) = (2*x, y, z), calcula el flujo de superficie saliente a través de un cubo de lado 3.",
        "maths",
    )
    assert s_cube.all_solved
    assert _val(s_cube.parts[0], "flux_S") == pytest.approx(108.0, rel=1e-6)


def test_digital_verbal_fsm_synthesis_detector_and_counter():
    # Detector de secuencia "101" con solapamiento (Mealy: 3 estados, 2 biestables)
    # Entrada "10101" -> salidas "00101" (detecta en bit 3 y bit 5!)
    s_det = solve_exam(
        "Diseña un detector de secuencia 101 con solapamiento. "
        "a) Indica número de estados y biestables mínimos. "
        "b) Simula la FSM para la entrada 10101.",
        "digital",
    )
    assert s_det.all_solved, [(p.label, p.solved, p.error) for p in s_det.parts]
    assert _val(s_det.by_label("a"), "fsm_states") == pytest.approx(3.0)
    assert _val(s_det.by_label("a"), "fsm_ff") == pytest.approx(2.0)
    out_q = next(q for q in s_det.by_label("b").values if q.key == "fsm_out")
    assert out_q.value == "00101"

    # Contador módulo 6 (6 estados -> 3 biestables)
    s_cnt = solve_exam(
        "Analiza un contador módulo 6 e indica el número de estados y biestables mínimos.",
        "digital",
    )
    assert s_cnt.all_solved
    assert _val(s_cnt.parts[0], "fsm_states") == pytest.approx(6.0)
    assert _val(s_cnt.parts[0], "fsm_ff") == pytest.approx(3.0)


def test_circuits_multiswitch_2nd_order_rlc_topology_change():
    # RLC serie: R = 20 Ω, L = 10 mH, C = 10 µF, V_s = 10 V, v(0) = 0 V, i(0) = 0 A;
    # en t = 1 ms conmuta a V_s2 = 0 V y R2 = 100 Ω (pasa de subamortiguado ζ=0.316 a sobreamortiguado ζ=1.58!)
    s_rlc_sw = solve_exam(
        "Un circuito RLC serie tiene R = 20 Ω, L = 10 mH, C = 10 µF, V_s = 10 V, v(0) = 0 V e i(0) = 0 A. "
        "En t = 1 ms el interruptor conmuta a V_s2 = 0 V y R2 = 100 Ω. "
        "a) Calcula v_C(1 ms) e i_L(1 ms). "
        "b) Calcula v_C(2 ms) e i_L(2 ms).",
        "circuits",
    )
    assert s_rlc_sw.all_solved, [(p.label, p.solved, p.error) for p in s_rlc_sw.parts]
    # Verificación independiente por integración numérica RK4 (paso h = 1e-6 s)
    def rk4_rlc(v_init, i_init, r_val, l_val, c_val, vs, t_dur, steps=2000):
        h = t_dur / steps
        v, i = v_init, i_init
        for _ in range(steps):
            def f(vv, ii):
                return ii / c_val, (vs - r_val * ii - vv) / l_val
            k1v, k1i = f(v, i)
            k2v, k2i = f(v + 0.5 * h * k1v, i + 0.5 * h * k1i)
            k3v, k3i = f(v + 0.5 * h * k2v, i + 0.5 * h * k2i)
            k4v, k4i = f(v + h * k3v, i + h * k3i)
            v += (h / 6.0) * (k1v + 2 * k2v + 2 * k3v + k4v)
            i += (h / 6.0) * (k1i + 2 * k2i + 2 * k3i + k4i)
        return v, i

    v1_ref, i1_ref = rk4_rlc(0.0, 0.0, 20.0, 10e-3, 10e-6, 10.0, 1e-3)
    v2_ref, i2_ref = rk4_rlc(v1_ref, i1_ref, 100.0, 10e-3, 10e-6, 0.0, 1e-3)
    assert _val(s_rlc_sw.by_label("a"), "v_0.001") == pytest.approx(v1_ref, rel=1e-4)
    assert _val(s_rlc_sw.by_label("a"), "i_0.001") == pytest.approx(i1_ref, rel=1e-4)
    assert _val(s_rlc_sw.by_label("b"), "v_0.002") == pytest.approx(v2_ref, rel=1e-4)
    assert _val(s_rlc_sw.by_label("b"), "i_0.002") == pytest.approx(i2_ref, rel=1e-4)


def test_math_cylinder_cone_and_explicit_graph_surface():
    # 1) Cilindro R=2, H=5 con F=(x, y, z) -> div=3 -> Φ = 3 * π·2²·5 = 60π
    s_cyl = solve_exam(
        "Dado F(x, y, z) = (x, y, z), calcula el flujo de superficie saliente por Gauss a través de un cilindro de radio 2 y altura 5.",
        "maths",
    )
    assert s_cyl.all_solved
    assert _val(s_cyl.parts[0], "flux_S") == pytest.approx(60.0 * math.pi, rel=1e-5)

    # 2) Cono R=3, H=4 con F=(x, y, z) -> div=3 -> Φ = 3 * (1/3)π·3²·4 = 36π
    s_cone = solve_exam(
        "Dado F(x, y, z) = (x, y, z), calcula el flujo de superficie saliente por Gauss a través de un cono de radio 3 y altura 4.",
        "maths",
    )
    assert s_cone.all_solved
    assert _val(s_cone.parts[0], "flux_S") == pytest.approx(36.0 * math.pi, rel=1e-5)

    # 3) Superficie explícita z = x + y sobre [0, 2] x [0, 3] con F = (0, 0, z) -> ∬ (x + y) dx dy = 15
    s_g = solve_exam(
        "Dado F(x, y, z) = (0, 0, z) y la superficie z = x + y sobre [0, 2] x [0, 3], calcula el flujo de superficie.",
        "maths",
    )
    assert s_g.all_solved
    assert _val(s_g.parts[0], "flux_S") == pytest.approx(15.0, rel=1e-6)


def test_digital_parity_divisibility_and_spanish_prose_fsm():
    # 1) Comprobador de divisibilidad por 3 en flujo binario (3 estados R0, R1, R2; "110" = 6 -> divisible!)
    s_div3 = solve_exam(
        "Diseña una FSM que indique si un número binario es divisible por 3. "
        "a) Indica estados y biestables mínimos. "
        "b) Simula la FSM para la entrada 110.",
        "digital",
    )
    assert s_div3.all_solved, [(p.label, p.solved, p.error) for p in s_div3.parts]
    assert _val(s_div3.by_label("a"), "fsm_states") == pytest.approx(3.0)
    # 1 -> 1 (0), 11 -> 3 (1), 110 -> 6 (1) => salida "011"
    out_q = next(q for q in s_div3.by_label("b").values if q.key == "fsm_out")
    assert out_q.value == "011"

    # 2) Transiciones descritas en prosa natural española
    s_pr = solve_exam(
        "Una FSM cumple: en A si x=0 pasa a A con salida 0, en A si x=1 pasa a B con salida 1, "
        "en B si x=0 pasa a A con salida 0, en B si x=1 pasa a B con salida 0. "
        "Simula la FSM para la entrada 01101.",
        "digital",
    )
    assert s_pr.all_solved
    out_p = next(q for q in s_pr.parts[0].values if q.key == "fsm_out")
    assert out_p.value == "01001"


def test_circuits_general_multinode_switched_mna_transient():
    # Red de 2 mallas RC/RLC con cambio arbitrario de topología en t = 1 ms:
    # Tramo 1 (0..1 ms): V1=10V carga C1=10uF a través de R1=100 Ω (τ = 1 ms -> v(n2, 1ms) = 10*(1 - e^-1) = 6.3212 V)
    # Tramo 2 (1..2 ms): se desconecta V1 y se conecta una segunda rama paralela R2=100 Ω (R_eq = 50 Ω -> τ2 = 0.5 ms -> v(n2, 2ms) = v1 * e^-2)
    s_mna = solve_exam(
        "Un circuito conmutado tiene dos topologías. "
        "NETLIST1: V1 n1 0 10V; R1 n1 n2 100; C1 n2 0 10uF "
        "Conmuta en t = 1 ms a "
        "NETLIST2: R1 n2 0 100; R2 n2 0 100; C1 n2 0 10uF "
        "a) Calcula v(n2, 1 ms). "
        "b) Calcula v(n2, 2 ms).",
        "circuits",
    )
    assert s_mna.all_solved, [(p.label, p.solved, p.error) for p in s_mna.parts]
    v1_exact = 10.0 * (1.0 - math.exp(-1.0))
    v2_exact = v1_exact * math.exp(-2.0)
    assert _val(s_mna.by_label("a"), "v_n2_0.001") == pytest.approx(v1_exact, rel=2e-3)
    assert _val(s_mna.by_label("b"), "v_n2_0.002") == pytest.approx(v2_exact, rel=2e-3)


def test_ellipse_fsm_minimization_and_nonlinear_diode_mna():
    # 1) Circulación sobre elipse de semiejes a=3, b=2 con F=(-y, x, 0) -> 2 * Área = 2 * π*a*b = 12π
    s_ell = solve_exam(
        "Dado F(x, y, z) = (-y, x, 0), calcula la circulación (integral de línea) sobre la elipse de semiejes 3 y 2.",
        "maths",
    )
    assert s_ell.all_solved
    assert _val(s_ell.parts[0], "line_int") == pytest.approx(12.0 * math.pi, rel=1e-5)

    # 2) Minimización exacta de FSM con 2 estados equivalentes (S1 y S2 idénticos con salida (1,0), distintos de S0 (0,1) -> 2 estados)
    s_min = solve_exam(
        "Una FSM tiene transiciones: S0 --0/0--> S1, S0 --1/1--> S2, S1 --0/1--> S0, S1 --1/0--> S0, S2 --0/1--> S0, S2 --1/0--> S0. "
        "Minimiza el número de estados equivalentes de la FSM.",
        "digital",
    )
    assert s_min.all_solved
    assert _val(s_min.parts[0], "fsm_min_states") == pytest.approx(2.0)

    # 3) MNA no lineal con diodo (V_gamma = 0.7 V): carga directa en Tramo 1 (V1=10V -> v_n2 -> 9.3V) y bloqueo en Tramo 2 (V1=0V -> diodo corta, C1 mantiene carga ~9.3V!)
    s_dio = solve_exam(
        "Circuito rectificador conmutado con diodo. "
        "NETLIST1: V1 n1 0 10V; D1 n1 n2 0.7V; R1 n2 0 10k; C1 n2 0 1uF "
        "Conmuta en t = 1 ms a "
        "NETLIST2: V1 n1 0 0V; D1 n1 n2 0.7V; R1 n2 0 10k; C1 n2 0 1uF "
        "a) Calcula v(n2, 1 ms). "
        "b) Calcula v(n2, 2 ms).",
        "circuits",
    )
    assert s_dio.all_solved, [(p.label, p.solved, p.error) for p in s_dio.parts]
    # Tramo 1: diodo conduce -> C1 se carga rápidamente a ~9.3 V
    v1_d = _val(s_dio.by_label("a"), "v_n2_0.001")
    assert 9.0 <= v1_d <= 9.35
    # Tramo 2: V1=0V -> diodo bloqueado, C1 solo se descarga por R1=10k (τ = 10 ms -> en 1 ms cae a v1*e^-0.1 ≈ 8.4 V)
    v2_d = _val(s_dio.by_label("b"), "v_n2_0.002")
    assert v2_d == pytest.approx(v1_d * math.exp(-0.1), rel=2e-2)
