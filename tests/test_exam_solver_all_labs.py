# SPDX-License-Identifier: MIT
"""Pruebas de resolución tipo examen (cálculos previos + apartados a)->b)->c)) en los 6 laboratorios.

Valida que cada motor:
1. Deduzca cálculos previos dentro de un mismo apartado y entregue el paso a paso completo.
2. Encadene resultados verificados entre apartados a) -> b) -> c).
3. Falle cerrado cuando faltan datos o un apartado no se puede resolver.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application.exam_solver import solve_exam


def test_physics_chained_parts_and_multistep():
    text = (
        "Se deja caer una piedra de 2 kg desde una torre durante 3 s. "
        "a) ¿Qué velocidad final alcanza y desde qué altura cayó? "
        "b) ¿Cuál es su energía cinética al llegar al suelo?"
    )
    sol = solve_exam(text, "physics")
    assert sol.domain == "physics"
    assert len(sol.parts) == 2
    assert sol.parts[0].solved is True
    assert sol.parts[1].solved is True
    assert sol.parts[1].inherited  # heredó v = 29,4 m/s del apartado a)
    vals_a = {q.key: q.value for q in sol.parts[0].values}
    assert vals_a["velocidad_final_m_s"] == pytest.approx(29.4, rel=1e-3)
    assert vals_a["altura_en_caida_m"] == pytest.approx(44.1, rel=1e-3)
    vals_b = {q.key: q.value for q in sol.parts[1].values}
    # E_k = 0.5 * 2 * 29.4^2 = 864.36 J
    assert vals_b["energia_cinetica_J"] == pytest.approx(0.5 * 2.0 * 29.4**2, rel=1e-3)
    assert len(sol.parts[0].steps) >= 2


def test_maths_multistep_tangent_and_chained_extrema():
    text = (
        "Dada la función f(x) = x^3 - 3*x^2 + 2. "
        "a) Calcula la recta tangente en x = 2. "
        "b) Halla los extremos relativos y clasifícalos. "
        "c) Calcula la integral definida entre 0 y 2."
    )
    sol = solve_exam(text, "maths")
    assert sol.all_solved is True
    assert len(sol.parts) == 3

    # Apartado a): f(2) = -2, f'(x) = 3x^2 - 6x, m = f'(2) = 0 -> y = -2
    pa = sol.by_label("a")
    assert pa is not None and len(pa.steps) >= 4
    assert any(st.source == "cálculo previo" for st in pa.steps)
    va = {q.key: q.value for q in pa.values}
    assert va["y0"] == pytest.approx(-2.0)
    assert va["m"] == pytest.approx(0.0)
    assert "-2" in str(va["recta"])

    # Apartado b): puntos críticos x=0 (máximo, f(0)=2) y x=2 (mínimo, f(2)=-2)
    pb = sol.by_label("b")
    assert pb is not None and pb.inherited
    assert "máximo local" in pb.summary and "mínimo local" in pb.summary

    # Apartado c): ∫_0^2 (x^3 - 3x^2 + 2) dx = [x^4/4 - x^3 + 2x]_0^2 = 4 - 8 + 4 = 0
    pc = sol.by_label("c")
    assert pc is not None and pc.inherited
    assert "0" in pc.summary


def test_circuits_thevenin_multistep_and_rf_chain():
    # Un mismo apartado requiere 2 cálculos previos (Vth con divisor y Rth con paralelo) antes de P_max
    text_th = (
        "Un divisor resistivo tiene Vin = 12 V, R1 = 4 kΩ y R2 = 4 kΩ. "
        "a) Halla el equivalente de Thévenin y la máxima potencia que puede entregar a una carga."
    )
    sol_th = solve_exam(text_th, "circuits")
    assert sol_th.all_solved is True
    pa = sol_th.parts[0]
    assert any(st.source == "cálculo previo" for st in pa.steps)
    keys = {q.key for q in pa.values}
    assert {"Vth", "Rth"}.issubset(keys)

    # Encadenado RF: a) Gamma_L -> b) ROE (VSWR) y pérdidas de retorno
    text_rf = (
        "Una línea de transmisión tiene Z0 = 50 Ω y carga ZL = 100 Ω. "
        "a) Calcula el coeficiente de reflexión en la carga. "
        "b) Calcula la ROE (VSWR) y las pérdidas de retorno en dB."
    )
    sol_rf = solve_exam(text_rf, "circuits")
    assert sol_rf.all_solved is True
    assert sol_rf.parts[1].inherited
    vb = {q.key: q.value for q in sol_rf.parts[1].values}
    # Gamma = 1/3 -> ROE = (1 + 1/3)/(1 - 1/3) = 2.0; RL = -20*log10(1/3) = 9.5424 dB
    assert vb["ROE"] == pytest.approx(2.0, rel=1e-3)
    assert vb["RL_dB"] == pytest.approx(9.5424, rel=1e-3)


def test_digital_chained_boolean_etsetb_and_timing():
    # Problema real ETSETB DD QT26 P1a (CLZ4 Y1 = Σm(1,2,3)) en varios apartados seguidos
    text_bool = (
        "Sea la función booleana F = Σm(1, 2, 3) de 4 variables. "
        "a) Obtén la forma mínima en suma de productos (SOP). "
        "b) Analiza los riesgos estáticos de la expresión mínima."
    )
    sol = solve_exam(text_bool, "digital")
    assert sol.all_solved is True
    assert len(sol.parts) == 2
    assert any(st.source == "cálculo previo" for st in sol.parts[0].steps)
    assert sol.parts[1].inherited
    assert any(q.key == "hazards" for q in sol.parts[1].values)

    # Cadena temporal: t_cq + t_comb + t_setup -> T_min (previo) -> f_max + comprobación hold
    text_time = (
        "Un circuito síncrono tiene t_cq = 2 ns, t_comb = 6 ns, t_setup = 2 ns y t_hold = 1 ns. "
        "Calcula la frecuencia máxima de reloj y comprueba si cumple el tiempo de hold."
    )
    sol_t = solve_exam(text_time, "digital")
    assert sol_t.all_solved is True
    vt = {q.key: q.value for q in sol_t.parts[0].values}
    assert vt["T_min"] == pytest.approx(10.0)
    assert vt["f_max"] == pytest.approx(100.0)
    assert vt["hold_margin"] == pytest.approx(7.0)


def test_signals_chained_discrete_etsetb_and_sampling():
    # ETSETB SST Parcial 1 2022 Eje 1e: sistema en cascada y[n] = y[n-1] - 0.25*y[n-2] + x[n]
    text_sys = (
        "Dado el sistema discreto y[n] = y[n-1] - 0.25*y[n-2] + x[n]. "
        "a) Estudia su causalidad y estabilidad BIBO. "
        "b) Obtén la respuesta impulsional h[n]. "
        "c) Calcula la ganancia en continua |H(e^j0)| y en Nyquist |H(e^jπ)|."
    )
    sol = solve_exam(text_sys, "signals")
    assert sol.all_solved is True
    assert len(sol.parts) == 3
    assert "estable" in sol.parts[0].summary.lower()
    assert "h[2]=0.75" in sol.parts[1].summary
    vc = {q.key: q.value for q in sol.parts[2].values}
    # H(1) = 1/(1 - 0.5)^2 = 4; H(-1) = 1/(1 + 0.5)^2 = 4/9 ≈ 0.4444
    assert vc["H_dc"] == pytest.approx(4.0, rel=1e-2)
    assert vc["H_nyq"] == pytest.approx(4.0 / 9.0, rel=1e-2)

    # Cadena de muestreo: f_max -> f_Nyquist (previo) -> bit rate
    text_samp = (
        "Una señal de audio de 4 kHz se cuantifica con 8 bits en 1 canal. "
        "a) ¿Cuál es la frecuencia mínima de Nyquist? "
        "b) ¿Cuál es la tasa de bits resultante?"
    )
    sol_s = solve_exam(text_samp, "signals")
    assert sol_s.all_solved is True
    assert sol_s.parts[1].inherited
    va = {q.key: q.value for q in sol_s.parts[0].values}
    vb = {q.key: q.value for q in sol_s.parts[1].values}
    assert va["f_nyq"] == pytest.approx(8.0)  # 8 kHz
    assert vb["R_b"] == pytest.approx(64.0)   # 64 kbps


def test_aerospace_chained_orbit_hohmann_and_link():
    text = (
        "Un satélite en órbita circular alrededor de la Tierra a 400 km de altitud. "
        "a) Calcula su velocidad orbital y su período. "
        "b) Calcula los impulsos Δv y el tiempo de una transferencia de Hohmann hasta 35786 km. "
        "c) Calcula las pérdidas en espacio libre (FSPL) a 2 GHz con elevación de 90°."
    )
    sol = solve_exam(text, "aerospace")
    assert sol.all_solved is True
    assert len(sol.parts) == 3

    va = {q.key: q.value for q in sol.parts[0].values}
    assert va["v_p"] == pytest.approx(7.672, rel=1e-2)
    assert va["T_min"] == pytest.approx(92.5, rel=1e-2)

    vb = {q.key: q.value for q in sol.parts[1].values}
    # LEO 400 km -> GEO 35786 km: Δv_total ≈ 3.85 km/s, t_trans ≈ 5.25 h ≈ 315 min
    assert vb["dv_total_kms"] == pytest.approx(3.85, rel=2e-2)
    assert vb["t_trans_min"] == pytest.approx(315.0, rel=2e-2)
    assert any(st.source == "cálculo previo" for st in sol.parts[1].steps)

    vc = {q.key: q.value for q in sol.parts[2].values}
    # FSPL(400 km, 2 GHz) = 20*log10(4*pi*4e5*2e9/299792458) ≈ 150.5 dB
    expected_fspl = 20.0 * math.log10(4.0 * math.pi * 400_000.0 * 2e9 / 299_792_458.0)
    assert vc["FSPL_dB"] == pytest.approx(expected_fspl, rel=1e-3)


def test_maths_matrix_chain_and_circuits_filter_chain():
    # Matemáticas: A -> det(A) (previo) -> A^-1 (previo) -> x = A^-1·b
    text_mat = (
        "Sea la matriz A = [[2, 1], [1, 3]] y el vector b = [5, 10]. "
        "a) Calcula el determinante de A. "
        "b) Calcula la matriz inversa A^-1 y resuelve el sistema A·x = b."
    )
    sol_m = solve_exam(text_mat, "maths")
    assert sol_m.all_solved is True
    assert sol_m.parts[0].values[0].value == pytest.approx(5.0)
    assert any(st.source == "cálculo previo" for st in sol_m.parts[1].steps)
    # 2x+y=5, x+3y=10 -> x=1, y=3
    assert "1" in sol_m.parts[1].summary and "3" in sol_m.parts[1].summary

    # Circuitos: filtro RC paso bajo con R, C y f -> fc + ganancia dB + fase
    text_rc = (
        "Un filtro paso bajo RC tiene R = 1 kΩ y C = 100 nF. "
        "a) Calcula la frecuencia de corte. "
        "b) Calcula la ganancia en dB y fase a f = 10 kHz."
    )
    sol_c = solve_exam(text_rc, "circuits")
    assert sol_c.all_solved is True
    assert len(sol_c.parts) == 2
    assert sol_c.parts[1].inherited


def test_deep_multihop_minimal_data_all_six_labs():
    # 1. Física (4 saltos desde pocos datos: m, h, t, V, η -> E_p -> P_útil -> P_eléc -> I; y luego E_Wh)
    sol_f = solve_exam(
        "Un motor eleva una carga de 50 kg una altura de 20 m en 10 s. "
        "a) ¿Qué corriente consume a 230 V si su rendimiento es del 80%? "
        "b) ¿Cuánta energía eléctrica en Wh consume en ese tiempo?",
        "physics",
    )
    assert sol_f.all_solved is True
    assert len(sol_f.parts[0].steps) >= 4
    vf_a = {q.key: q.value for q in sol_f.parts[0].values}
    # E_p = 50*9.8*20 = 9800 J; P_util = 980 W; P_elec = 1225 W; I = 1225/230 = 5.326087 A
    assert vf_a["E_p"] == pytest.approx(9800.0, rel=1e-3)
    assert vf_a["P_util"] == pytest.approx(980.0, rel=1e-3)
    assert vf_a["P_elec"] == pytest.approx(1225.0, rel=1e-3)
    assert vf_a["I"] == pytest.approx(1225.0 / 230.0, rel=1e-3)
    vf_b = {q.key: q.value for q in sol_f.parts[1].values}
    assert vf_b["E_Wh"] == pytest.approx(1225.0 * 10.0 / 3600.0, rel=1e-3)

    # 2. Circuitos (pocos datos R, P, t -> I, V, E_Wh; y RF Z0, ZL, P_inc -> Γ, ROE, P_ref, P_trans)
    sol_c = solve_exam(
        "Una resistencia de 100 Ω disipa 4 W durante 5 minutos. "
        "a) ¿Qué corriente, tensión y energía en Wh tiene? "
        "b) Si ahora en una línea con Z0 = 50 Ω y ZL = 100 Ω la potencia incidente es 90 W, calcula el coeficiente de reflexión, ROE, potencia reflejada y potencia transmitida.",
        "circuits",
    )
    assert sol_c.all_solved is True
    vc_a = {q.key: q.value for q in sol_c.parts[0].values}
    assert vc_a["I"] == pytest.approx(0.2, rel=1e-3)
    assert vc_a["V"] == pytest.approx(20.0, rel=1e-3)
    assert vc_a["E_Wh"] == pytest.approx(4.0 * 300.0 / 3600.0, rel=1e-3)
    vc_b = {q.key: q.value for q in sol_c.parts[1].values}
    assert vc_b["Gamma_L"] == pytest.approx(1.0 / 3.0, rel=1e-3)
    assert vc_b["ROE"] == pytest.approx(2.0, rel=1e-3)
    assert vc_b["P_ref"] == pytest.approx(10.0, rel=1e-3)
    assert vc_b["P_trans"] == pytest.approx(80.0, rel=1e-3)

    # 3. Matemáticas (5 pasos sin dar x0: tangente en punto de inflexión + extremos e integral en el mismo apartado)
    sol_m = solve_exam(
        "Dada f(x) = x^3 - 6*x^2 + 9*x + 1. "
        "a) Halla la recta tangente en su punto de inflexión. "
        "b) Halla los extremos relativos y la integral definida entre 0 y 3.",
        "maths",
    )
    assert sol_m.all_solved is True
    assert len(sol_m.parts[0].steps) >= 5
    vm_a = {q.key: q.value for q in sol_m.parts[0].values}
    assert vm_a["x_inf"] == pytest.approx(2.0)
    assert vm_a["m"] == pytest.approx(-3.0)
    assert "máximo local" in sol_m.parts[1].summary and "mínimo local" in sol_m.parts[1].summary
    assert "Integral" in sol_m.parts[1].summary

    # 4. Lógica digital (presupuesto temporal inverso 3 saltos + SOP/POS/riesgos en un mismo apartado)
    sol_d = solve_exam(
        "Un sistema con reloj a 50 MHz tiene t_cq = 2 ns, t_setup = 1.5 ns y puertas de retardo 1.5 ns por nivel. "
        "a) ¿Cuál es el período, el retardo combinacional máximo y cuántos niveles lógicos caben como máximo? "
        "b) Para F = Σm(0, 1, 2, 5, 6, 7) obtén la mínima SOP, la mínima POS y sus riesgos estáticos.",
        "digital",
    )
    assert sol_d.all_solved is True
    vd_a = {q.key: q.value for q in sol_d.parts[0].values}
    assert vd_a["T_clk"] == pytest.approx(20.0)
    assert vd_a["t_comb_max"] == pytest.approx(16.5)
    assert vd_a["max_levels"] == pytest.approx(11.0)
    vd_b = {q.key for q in sol_d.parts[1].values}
    assert {"sop", "pos", "hazards"}.issubset(vd_b)

    # 5. Señales (Nyquist + SQNR + R_b en un apartado -> Shannon B_min heredando R_b y SNR)
    sol_s = solve_exam(
        "Una señal de 4 kHz se cuantifica con 8 bits y se transmite por un canal con SNR = 30 dB. "
        "a) Calcula la frecuencia mínima de Nyquist, la SQNR de cuantificación y la tasa de bits. "
        "b) Calcula el ancho de banda mínimo de canal según Shannon.",
        "signals",
    )
    assert sol_s.all_solved is True
    vs_a = {q.key: q.value for q in sol_s.parts[0].values}
    assert vs_a["f_nyq_hz"] == pytest.approx(8000.0)
    assert vs_a["SQNR_dB"] == pytest.approx(49.92, rel=1e-3)
    assert vs_a["R_b_bps"] == pytest.approx(64000.0)
    vs_b = {q.key: q.value for q in sol_s.parts[1].values}
    assert vs_b["B_min_hz"] == pytest.approx(64000.0 / math.log2(1001.0), rel=1e-3)

    # 6. Aeroespacial (6 saltos enlazados: h, el -> d -> λ -> FSPL -> P_rx -> N0 -> C/N0 -> Eb/N0)
    sol_a = solve_exam(
        "Un satélite en órbita circular LEO a 500 km transmite a 2.2 GHz con EIRP = 20 dBW, G_rx = 15 dBi, T_sys = 500 K y tasa R_b = 1 Mbps con elevación de 30°. "
        "a) Calcula su velocidad orbital y período. "
        "b) Calcula la distancia oblicua, FSPL, P_rx, C/N0 y Eb/N0.",
        "aerospace",
    )
    assert sol_a.all_solved is True
    assert len(sol_a.parts[1].steps) >= 6
    va_b = {q.key: q.value for q in sol_a.parts[1].values}
    assert {"d_km", "FSPL_dB", "P_rx", "CN0_dBHz", "EbN0_dB"}.issubset(va_b.keys())
    assert va_b["EbN0_dB"] == pytest.approx(va_b["CN0_dBHz"] - 60.0, abs=1e-6)


def test_etsetb_eafo_mosfet_dft_and_ai_rescue():
    # EAFO: onda plana en medio acuoso n = 1.73 a f = 85 MHz con <S> = 83 mW/m²
    sol_eafo = solve_exam(
        "Una onda plana uniforme a 85 MHz se propaga en agua con índice de refracción n = 1.73 y densidad de potencia 83 mW/m². "
        "a) Calcula la velocidad de fase, longitud de onda, impedancia intrínseca y amplitud del campo eléctrico. "
        "b) Si incide hacia aire con n2 = 1.0, calcula el ángulo crítico de reflexión total y el ángulo de Brewster.",
        "physics",
    )
    assert sol_eafo.all_solved is True
    va = {q.key: q.value for q in sol_eafo.parts[0].values}
    assert va["v_luz"] == pytest.approx(299_792_458.0 / 1.73, rel=1e-3)
    assert va["eta_medio"] == pytest.approx(376.7303 / 1.73, rel=1e-3)
    assert va["E0"] == pytest.approx(math.sqrt(2.0 * (376.7303 / 1.73) * 0.083), rel=1e-3)
    vb = {q.key: q.value for q in sol_eafo.parts[1].values}
    assert vb["theta_c"] == pytest.approx(math.degrees(math.asin(1.0 / 1.73)), rel=1e-3)
    assert vb["theta_B"] == pytest.approx(math.degrees(math.atan(1.0 / 1.73)), rel=1e-3)

    # AC MOSFET: K = 0.4 mA/V², VT = 1 V, VGS = 3 V, RD = 10 kΩ, RL = 2.5 kΩ -> ID, gm, Av_carga
    sol_mos = solve_exam(
        "Un MOSFET tiene K = 0.4 mA/V², VT = 1 V, VGS = 3 V, RD = 10 kΩ y RL = 2.5 kΩ. "
        "Calcula la corriente de drenador ID, la transconductancia gm y la ganancia con carga.",
        "circuits",
    )
    assert sol_mos.all_solved is True
    vm = {q.key: q.value for q in sol_mos.parts[0].values}
    # ID = 0.5*0.4e-3*(3-1)^2 = 0.8 mA; gm = 0.4e-3*2 = 0.8 mS; RD||RL = 2 kΩ -> Av_carga = -1.6
    assert vm["ID"] == pytest.approx(0.8e-3, rel=1e-3)
    assert vm["gm"] == pytest.approx(0.8e-3, rel=1e-3)
    assert vm["Av_carga"] == pytest.approx(-1.6, rel=1e-3)

    # SST Control 2 (2020-21): N = 2000, f_m = 1 MHz, pico en k_a = 397 -> Δf, F_k, f_k
    sol_dft = solve_exam(
        "Se calcula una DFT con N = 2000 a frecuencia de muestreo 1 MHz y aparece un pico en k_a = 397. "
        "Calcula la resolución en frecuencia, la frecuencia normalizada y la frecuencia analógica en Hz.",
        "signals",
    )
    assert sol_dft.all_solved is True
    vd = {q.key: q.value for q in sol_dft.parts[0].values}
    assert vd["df_hz"] == pytest.approx(500.0)
    assert vd["F_norm"] == pytest.approx(0.1985)
    assert vd["f_k_hz"] == pytest.approx(198500.0)

    # Respaldo opcional con IA local (stub determinista de Ollama) para un enunciado no cubierto por reglas
    class _StubAI:
        def ready(self) -> str:
            return "qwen2.5:1.5b"

        def choose(self, system: str, message: str, schema: dict) -> dict:
            return {"operacion": "logic_table", "enunciado_canonico": "F = A'·B + A·C"}

    sol_ai = solve_exam("Quiero analizar la expresión rara que no dice tabla ni minimiza: A'·B + A·C", "digital", ai_reader=_StubAI())
    assert sol_ai.all_solved is True
    assert any("IA local" in st.source for st in sol_ai.parts[0].steps)


def test_catalan_support_all_six_labs_and_exam_extractor():
    from academic_core.application.exam_extract import extract_problems

    # 1. Física / EAFO en catalán
    sol_f = solve_exam(
        "Una ona plana uniforme a 85 MHz es propaga en aigua amb índex de refracció n = 1.73 i densitat de potència 83 mW/m². "
        "a) Calculeu la velocitat de fase, la longitud d'ona, la impedància intrínseca i el camp elèctric. "
        "b) Si incideix cap a aire amb n2 = 1.0, trobeu l'angle crític i l'angle de Brewster.",
        "physics",
    )
    assert sol_f.all_solved is True

    # 2. Circuitos en catalán
    sol_c = solve_exam(
        "Una línia de transmissió té Z0 = 50 Ω i càrrega ZL = 100 Ω. "
        "a) Calculeu el coeficient de reflexió. "
        "b) Trobeu la ROE i les pèrdues de retorn en dB.",
        "circuits",
    )
    assert sol_c.all_solved is True

    # 3. Matemáticas en catalán
    sol_m = solve_exam(
        "Donada la funció f(x) = x^3 - 3*x^2 + 2. "
        "a) Trobeu la recta tangent en x = 2. "
        "b) Calculeu els extrems relatius i la integral definida entre 0 i 2.",
        "maths",
    )
    assert sol_m.all_solved is True

    # 4. Lógica digital en catalán
    sol_d = solve_exam(
        "Sigui F = Σm(1, 2, 3) de 4 variables. "
        "a) Obtingueu la forma mínima en suma de productes (SOP). "
        "b) Analitzeu els riscos estàtics.",
        "digital",
    )
    assert sol_d.all_solved is True

    # 5. Señales en catalán
    sol_s = solve_exam(
        "Donat el sistema discret y[n] = y[n-1] - 0.25*y[n-2] + x[n]. "
        "a) Estudieu la causalitat i l'estabilitat BIBO. "
        "b) Obtingueu la resposta impulsional h[n].",
        "signals",
    )
    assert sol_s.all_solved is True

    # 6. Aeroespacial en catalán
    sol_a = solve_exam(
        "Un satèl·lit en òrbita circular al voltant de la Terra a 400 km d'altitud. "
        "a) Calculeu la velocitat orbital i el període. "
        "b) Calculeu la transferència de Hohmann fins a 35786 km.",
        "aerospace",
    )
    assert sol_a.all_solved is True

    # 7. Extractor limpio de problemas saltando cabecera UPC/ETSETB/ATENEA y sección de solución
    raw_pages = [
        "UNIVERSITAT POLITÈCNICA DE CATALUNYA\nETSETB\nPublicació de les notes a ATENEA.\nAl·legacions fins 10/7/24.\n"
        "Problema 1. (2 punts) Al circuit de la figura R1=2 kΩ.\n"
        "Problema 2. (3 punts) Una línia de transmissió té Z0 = 50 Ω i ZL = 100 Ω.\n"
        "Solució\nResposta del professor aquí."
    ]
    probs = extract_problems(raw_pages)
    assert len(probs) == 2
    assert probs[0].has_figure_ref is True
    assert probs[1].has_figure_ref is False
    assert "ATENEA" not in probs[0].text and "Resposta del professor" not in probs[1].text


def test_ppe_probability_chains_and_pdf_unicode_cleanup():
    from academic_core.application.exam_extract import clean_pdf_math_unicode

    # 1. PPE: Probabilidad total + Bayes con letras de suceso arbitrarias (F y A)
    sol_b = solve_exam(
        "Un detector de humo tiene P(F) = 0.02, P(A|F) = 0.95 y P(A|Fc) = 0.05. "
        "a) Calcule la probabilidad total P(A). "
        "b) Calcule la probabilidad a posteriori P(F|A) por Bayes.",
        "maths",
    )
    assert sol_b.all_solved is True
    assert sol_b.parts[0].values[0].value == pytest.approx(0.068, rel=1e-6)
    assert sol_b.parts[1].values[-1].value == pytest.approx(0.019 / 0.068, rel=1e-6)

    # 2. PPE: Binomial B(10, 0.3) -> E[X], σ, P(X=3) y Poisson(4) -> P(X=2)
    sol_bin = solve_exam(
        "Sea X ~ B(10, 0.3). "
        "a) Calcula la esperanza y la desviación típica. "
        "b) Calcula P(X = 3).",
        "maths",
    )
    assert sol_bin.all_solved is True
    va = {q.key: q.value for q in sol_bin.parts[0].values}
    vb = {q.key: q.value for q in sol_bin.parts[1].values}
    assert va["E_X"] == pytest.approx(3.0, rel=1e-6)
    assert va["sigma_X"] == pytest.approx(math.sqrt(2.1), rel=1e-6)
    assert vb["P_X_k"] == pytest.approx(120.0 * (0.3 ** 3) * (0.7 ** 7), rel=1e-6)

    sol_pois = solve_exam("Sea X ~ Poisson(4). Calcula P(X = 2).", "maths")
    assert sol_pois.all_solved is True
    assert sol_pois.parts[0].values[0].value == pytest.approx(math.exp(-4.0) * 16.0 / 2.0, rel=1e-6)

    # 3. Limpieza de glifos matemáticos Unicode fake-bold en PDF (SST)
    raw = "Sigui \U0001d465\U0001d465[\U0001d45b\U0001d45b] amb \U0001d453\U0001d453\U0001d45a\U0001d45a = 10 kHz, \U0001d441\U0001d441 = 2000 i \U0001d458\U0001d458 = 397."
    assert clean_pdf_math_unicode(raw) == "Sigui x[n] amb fm = 10 kHz, N = 2000 i k = 397."
    sol_dft = solve_exam(
        raw + " a) Calculeu la resolució en freqüència de la DFT. b) Calculeu la freqüència analògica del bin k = 397.",
        "signals",
    )
    assert sol_dft.all_solved is True
    assert sol_dft.parts[0].values[0].value == pytest.approx(5.0, rel=1e-6)
    assert sol_dft.parts[1].values[-1].value == pytest.approx(1985.0, rel=1e-6)


def test_fail_closed_when_unsolvable_or_noisy():
    sol = solve_exam("Calcula el color del caballo blanco de Santiago.", "circuits")
    assert sol.all_solved is False
    assert sol.parts[0].solved is False
    assert sol.parts[0].error != ""

    # Regresión de falsos positivos detectados en auditoría real de PDFs:
    # 1) Ecuación diferencial pura sin magnitudes físicas NO debe producir temperatura en Física
    sol_ode = solve_exam("Resuelve la ecuación x3dy + (yx2 + x)dx = 0", "physics")
    assert sol_ode.solved_count == 0

    # 2) Ruido OCR de página escaneada NO debe producir números ficticios
    sol_ocr = solve_exam("➔ 'k • ( '\"- E(z) ) -jl(c = (jx -jy)e-1 z = J >( - e_ • • •", "physics")
    assert sol_ocr.solved_count == 0

    # 3) Opciones tipo test ("a) 0 b) 1 c) 2 d) 3") NO deben dividirse en sub-apartados ficticios
    from academic_core.application.exam_solver import split_exam_parts
    _stem, pts = split_exam_parts("Test. Selecciona la opción correcta: a) 0 b) 1 c) 2 d) 3")
    assert len(pts) == 1


def test_formal_proofs_and_symbolic_identity_verification():
    # 1. Demostraciones axiomáticas catalogadas (Cálculo Vectorial, Pau Martín 2022)
    sol_th = solve_exam(
        "a) Demuestra el teorema de Schwarz sobre derivadas cruzadas. "
        "b) Demostreu el teorema dels multiplicadors de Lagrange.",
        "maths",
    )
    assert sol_th.all_solved is True
    assert len(sol_th.parts[0].steps) >= 7
    assert "Q.E.D." in sol_th.parts[0].summary
    assert "Q.E.D." in sol_th.parts[1].summary

    # 2. Verificación simbólica exacta de identidades con SymPy
    sol_id = solve_exam(
        "a) Demuestra que sin(x)^2 + cos(x)^2 = 1. "
        "b) Comprueba que (x + 1)^2 = x^2 + 2*x + 1.",
        "maths",
    )
    assert sol_id.all_solved is True
    assert "LHS − RHS = 0" in sol_id.parts[0].summary
    assert "LHS − RHS = 0" in sol_id.parts[1].summary

    # 3. Identidad FALSA debe fallar cerrado (jamás darla por demostrada)
    sol_false = solve_exam("Demuestra que sin(x) = cos(x).", "maths")
    assert sol_false.solved_count == 0

    # 4. Catálogo ampliado de teoremas (Cálculo 1D, Álgebra Lineal, PPE, Vectorial)
    sol_extra = solve_exam(
        "a) Demuestra la desigualdad de Cauchy-Schwarz. "
        "b) Demuestra la desigualdad de Chebyshev. "
        "c) Demuestra el teorema de rango-nulidad.",
        "maths",
    )
    assert sol_extra.all_solved is True
    assert all("Q.E.D." in p.summary for p in sol_extra.parts)

    # 5. Demostración por inducción (caso base + paso inductivo verificados en SymPy)
    sol_ind = solve_exam(
        "a) Demuestra por inducción que sum(k, k=1..n) = n*(n+1)/2. "
        "b) Demuestra por inducción que sum(k^2, k=1..n) = n*(n+1)*(2*n+1)/6.",
        "maths",
    )
    assert sol_ind.all_solved is True
    assert len(sol_ind.parts[0].steps) == 3
    assert len(sol_ind.parts[1].steps) == 3
    # Inducción FALSA debe fallar cerrado
    sol_ind_bad = solve_exam("Demuestra por inducción que sum(k, k=1..n) = n^2.", "maths")
    assert sol_ind_bad.solved_count == 0

    # 6. Demostración de solución de EDO + derivada + desigualdad por cuadrado perfecto
    sol_ode_p = solve_exam(
        "a) Demuestra que y(x) = cos(2*x) es solución de y'' + 4*y = 0. "
        "b) Demuestra que d/dx(x^3*sin(x)) = 3*x^2*sin(x) + x^3*cos(x). "
        "c) Demuestra que a^2 + b^2 >= 2*a*b.",
        "maths",
    )
    assert sol_ode_p.all_solved is True
    assert all("Q.E.D." in p.summary for p in sol_ode_p.parts)
    # EDO FALSA debe fallar cerrado
    sol_ode_bad = solve_exam("Demuestra que y(x) = cos(2*x) es solución de y'' + 9*y = 0.", "maths")
    assert sol_ode_bad.solved_count == 0


def test_exam_pdf_vision_pipeline_text_and_scanned_fail_closed(tmp_path):
    fitz = pytest.importorskip("fitz")

    from academic_core.application.exam_pdf_vision import solve_exam_from_file

    # 1. PDF con texto limpio + glifos matemáticos
    pdf_ok = tmp_path / "examen_ppe.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (50, 72),
        "Un detector tiene P(F) = 0.02, P(A|F) = 0.95 y P(A|Fc) = 0.05.\n"
        "a) Calcule la probabilidad total P(A).\n"
        "b) Calcule la probabilidad a posteriori P(F|A) por Bayes.",
    )
    doc.save(str(pdf_ok))
    doc.close()

    res_ok = solve_exam_from_file(pdf_ok, domain="maths", use_vlm=False)
    assert res_ok.pages_processed == 1
    assert res_ok.solution.all_solved is True
    assert res_ok.solution.parts[0].values[0].value == pytest.approx(0.068, rel=1e-6)
    assert res_ok.solution.parts[1].values[-1].value == pytest.approx(19.0 / 68.0, rel=1e-6)

    # 2. PDF escaneado sin texto y sin VLM -> falla cerrado limpiamente con aviso
    pdf_blank = tmp_path / "escaneado_vacio.pdf"
    doc2 = fitz.open()
    doc2.new_page()
    doc2.save(str(pdf_blank))
    doc2.close()

    res_blank = solve_exam_from_file(pdf_blank, domain="circuits", use_vlm=False)
    assert res_blank.pages_processed == 1
    assert res_blank.solution.solved_count == 0

    # 3. Foto simulada con sombra y desenfoque (100% CPU, sin VLM/GPU) -> OCR local + motor exacto
    from academic_core.infrastructure import vision as _v
    if _v.tesseract() is not None:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont

        img_path = tmp_path / "foto_sombra_cpu.png"
        im = Image.new("RGB", (960, 280), (210, 210, 205))
        dr = ImageDraw.Draw(im)
        try:
            font = ImageFont.truetype("arial.ttf", 24)
        except Exception:
            font = ImageFont.load_default()
        dr.text((28, 40), "Un detector tiene P(F) = 0.02, P(A|F) = 0.95 y P(A|Fc) = 0.05.", fill=(35, 35, 35), font=font)
        dr.text((28, 100), "a) Calcule la probabilidad total P(A).", fill=(35, 35, 35), font=font)
        dr.text((28, 160), "b) Calcule la probabilidad a posteriori P(F|A) por Bayes.", fill=(35, 35, 35), font=font)
        im.filter(ImageFilter.GaussianBlur(radius=0.8)).save(img_path)

        res_cpu = solve_exam_from_file(img_path, domain="maths", use_vlm=False)
        assert res_cpu.used_vlm is False
        assert res_cpu.solution.all_solved is True
        assert res_cpu.solution.parts[0].values[0].value == pytest.approx(0.068, rel=1e-6)
        assert res_cpu.solution.parts[1].values[-1].value == pytest.approx(19.0 / 68.0, rel=1e-6)


def test_circuit_general_netlist_mna_and_pdf_figure_crops(tmp_path):
    fitz = pytest.importorskip("fitz")
    from PIL import Image

    from academic_core.application.exam_pdf_vision import extract_figure_crops_from_pdf

    # 1. Netlist general extraída de una figura -> resuelta por el solver MNA exacto (circuit_desk)
    sol = solve_exam(
        "Circuito de la figura:\nNETLIST:\nV1 1 0 12\nR1 1 2 1k\nR2 2 0 2k\n\n"
        "a) Calcula las tensiones en los nodos.\n"
        "b) Calcula las corrientes de rama.\n"
        "c) Calcula las potencias disipadas.",
        "circuits",
    )
    assert sol.all_solved is True
    assert "8" in sol.parts[0].summary
    assert "4" in sol.parts[1].summary

    # 2. Recorte automático de figura raster incrustada en un PDF
    fig_png = tmp_path / "esquema.png"
    Image.new("RGB", (300, 180), "white").save(fig_png)
    pdf_fig = tmp_path / "examen_con_figura.pdf"
    doc = fitz.open()
    pg = doc.new_page()
    pg.insert_text((50, 50), "Al circuit de la figura calculeu la tensio del node 2.")
    pg.insert_image(fitz.Rect(50, 90, 350, 270), filename=str(fig_png))
    doc.save(str(pdf_fig))
    doc.close()

    crops = extract_figure_crops_from_pdf(pdf_fig, max_pages=1)
    assert len(crops) >= 1
