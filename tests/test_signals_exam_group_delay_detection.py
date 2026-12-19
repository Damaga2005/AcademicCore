# SPDX-License-Identifier: MIT
"""Regla 11 — casos oficiales para el retardo de grupo, las regiones
P_FA/P_D, la superficie de error, el barrido del círculo unidad, el barrido de f_m y el histograma
(ES-172..ES-178; ES-66 y ES-76 también por el barrido de f_m), resueltos por el motor
(2026-12-19).

Fuentes oficiales (PDF descargados el 2026-12-19, fuera del repo):
- MIT OCW 6.341 Discrete-Time Signal Processing, Fall 2005, Problem Set 2
  (ocw.mit.edu, ``2fc844f5…_ps2.pdf``) y sus soluciones (``9ab0a408…_ps2soln.pdf``).
- University of Illinois ECE 313, Fall 2017, Final Exam con soluciones
  (courses.physics.illinois.edu/ece313/fa2017/exams/final_sol.pdf).
- University of Maryland ENEE630 (Fall 2012), Recitación Parte II «w/
  solution», problema 7 (ece.umd.edu/class/enee630.F2012/recitation/
  630_rec_p2_sol5.pdf).
- University of Nevada, Reno, CS474/674 Image Processing, Sample Midterm Exam
  Solutions (cse.unr.edu/~bebis/CS474/Handouts/SampleMidtermExamSolutions.pdf),
  problema 5 (solución manuscrita del profesor, leída en la página 6).

Las respuestas oficiales de ES-172..174 son cualitativas (signo, constancia,
igualdad) y las de ES-175/176 son fracciones exactas; el test transcribe el
enunciado y compara con la salida del motor. No se calcula ningún valor
esperado a mano (1.25 − 5/21 es la expresión oficial transcrita).
Tolerancias: 1e-9 en la constancia/integralidad de τ_g (redondeo de coma
flotante de la derivada analítica del motor) y 1e-12 en P_FA = P_miss.
"""

import math

import pytest

from academic_core.application.signals_service import SignalsService


def test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0():
    """MIT 6.341 F05 PS2, problema 2.2(a): «si el filtro es causal, su retardo
    de grupo debe ser no negativo en |ω| < π». Oficial: FALSO, contraejemplo
    H(e^jω) = 1 − ½ e^(−jω): «in the vicinity of ω = 0 … the group delay τ(ω)
    is negative». El motor evalúa τ_g de B(z) = 1 − ½ z⁻¹ en ω = 0."""
    F, tau, _ = SignalsService.group_delay([1.0, -0.5], [1.0], num_points=64)
    assert F[0] == 0.0
    assert tau[0] < 0.0


def test_es173_mit6341_ps2_2b_retardo_constante_entero_sin_ser_retardo_puro():
    """MIT 6.341 F05 PS2, problema 2.2(b): «si el retardo de grupo es un entero
    positivo constante en |ω| < π, el filtro debe ser un retardo entero puro».
    Oficial: FALSO, contraejemplo causal y estable H(z) = 1 + 2z⁻¹ + z⁻²
    (un FIR de fase cero retardado tiene la fase del retardo). El motor debe
    dar τ_g constante, positivo y entero en |ω| < π (F < 0,5), y el sistema
    no es un retardo puro (tres coeficientes no nulos del enunciado)."""
    b = [1.0, 2.0, 1.0]
    F, tau, _ = SignalsService.group_delay(b, [1.0], num_points=129)
    inside = [t for f, t in zip(F, tau) if f < 0.5]
    assert len(inside) == 128 and all(math.isfinite(t) for t in inside)
    assert max(inside) - min(inside) < 1e-9
    assert inside[0] > 0.0 and abs(inside[0] - round(inside[0])) < 1e-9
    assert sum(1 for c in b if c != 0.0) > 1


def test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss():
    """UIUC ECE 313 Fall 2017 Final, problema 11(d), primera afirmación:
    H0: X ~ N(0,1), H1: X ~ N(1,1); «si se emplea la regla ML, P_FA = P_miss».
    Oficial: TRUE. El motor resuelve la regla ML (observación escalar, medias
    0 y 1, σ = 1) y su estadístico de densidades (regiones sombreadas §19.2)."""
    rep = SignalsService.binary_performance_ml([0.0], [1.0], 1.0)
    assert abs(rep.pfa - rep.pm) < 1e-12
    dens = SignalsService.binary_statistic_densities([0.0], [1.0], 1.0)
    assert abs(dens.pfa - dens.pm) < 1e-12
    assert abs(dens.pfa - rep.pfa) < 1e-12


def _umd_p7(input_lags):
    # Enunciado: r(0) = 1.25, r(±1) = 0.5, r(k) = 0 para |k| ≥ 2; predecir
    # u(n + 1) con las entradas indicadas. El motor forma R, p, r_dd y la
    # superficie de error (w_o, J_min) que dibuja la gráfica §19.2.
    R, p, r_dd = SignalsService.autocorrelation_mse_statistics([1.25, 0.5], input_lags, 1)
    return SignalsService.error_surface(R, p, r_dd, levels=[2.0])


def test_es175_umd_enee630_p7_b2_wiener_dos_coeficientes():
    """UMD ENEE630 F12, Recitación II, problema 7(b2): entradas u(n) y u(n−1).
    Oficial: y(n) = 10/21 u(n) − 4/21 u(n−1), MSE = 1.25 − 5/21 ≃ 1.01.
    Tolerancia 1e-12 (resolución 2×2 en coma flotante)."""
    surf = _umd_p7([0, 1])
    assert surf.w_opt[0] == pytest.approx(10 / 21, abs=1e-12)
    assert surf.w_opt[1] == pytest.approx(-4 / 21, abs=1e-12)
    assert surf.j_min == pytest.approx(1.25 - 5 / 21, abs=1e-12)


def test_es176_umd_enee630_p7_b3_wiener_con_u_n_menos_2():
    """UMD ENEE630 F12, Recitación II, problema 7(b3): entradas u(n) y u(n−2).
    Oficial: y(n) = 2/5 u(n) + 0 u(n−2), «exactly the same with (b1)», cuyo
    MSE oficial es 1.25 − 0.2 = 1.05."""
    surf = _umd_p7([0, 2])
    assert surf.w_opt[0] == pytest.approx(2 / 5, abs=1e-12)
    assert surf.w_opt[1] == pytest.approx(0.0, abs=1e-12)
    assert surf.j_min == pytest.approx(1.05, abs=1e-12)


def test_autocorrelation_statistics_rejects_invalid_statements():
    from academic_core.domain.signals.errors import SignalsError

    for args in (([], [0], 1), ([0.0, 0.5], [0], 1), ([1.0, float("nan")], [0], 1), ([1.0], [], 1), ([1.0], [0, 0], 1)):
        with pytest.raises(SignalsError):
            SignalsService.autocorrelation_mse_statistics(*args)


def test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido():
    """MIT 6.341 F05 PS2, problema 2.3(a): H(z) = (1 − 2z⁻¹)(1 − 0.75z⁻¹) /
    (z⁻¹(1 − 0.5z⁻¹)) como cascada de un sistema de fase mínima H1(z) y un
    paso todo de ganancia unidad HA(z). Oficial: el sistema de fase mínima
    queda con el cero en z = 3/4 (H_M1(z) = 1 − ¾ z⁻¹); el paso todo con el
    cero en z = 2, el polo en z = 1/2 y el polo en ∞; el par z = 1/2 se
    cancela en la parte de fase mínima; única salvo un factor de escala.
    El barrido §19.3 del motor recorre el círculo unidad con HA: |HA| = 1."""
    dec = SignalsService.minimum_phase_allpass([[1.0, -2.0], [1.0, -0.75]], [[0.0, 1.0], [1.0, -0.5]])
    mp, ap = dec.min_phase, dec.all_pass
    assert len(mp.zeros) == 1 and abs(mp.zeros[0] - 0.75) < 1e-9 and mp.poles == () and mp.delay == 0
    assert len(ap.zeros) == 1 and abs(ap.zeros[0] - 2.0) < 1e-9
    assert len(ap.poles) == 1 and abs(ap.poles[0] - 0.5) < 1e-9
    assert ap.delay == -1          # z¹: el polo en ∞ va al paso todo
    sweep = SignalsService.unit_circle_sweep(list(ap.b), list(ap.a), n_frames=61, whole=True)
    assert max(abs(f.mag_db) for f in sweep.frames) < 1e-9


def test_es66_upc_control_2019_fm_minima_en_el_fotograma_de_nyquist():
    """UPC Tratamiento de Señal, 2.º control 29-05-2019, Ej2b (ES-66 del
    corpus): x(t) con espectro hasta 1 kHz. Oficial: fm ≥ 2000 (se toma 2000).
    El barrido §19.3 del motor siempre incluye el fotograma de la tasa de
    Nyquist: su f_m debe ser la mínima oficial y estar sin aliasing (la
    frontera cuenta como válida, «≥»), y el fotograma anterior con aliasing."""
    frames = SignalsService.fm_sweep_frames([1000.0], n_frames=41)
    k = next(i for i, f in enumerate(frames) if f.fm_hz == f.nyquist_rate_hz)
    assert frames[k].fm_hz == 2000.0 and frames[k].is_clean is True
    assert frames[k - 1].fm_hz < 2000.0 and frames[k - 1].is_clean is False


def test_es76_upc_parcial_2022_alias_a_continua_en_el_barrido():
    """UPC Examen Parcial 20-12-2022 Ej1, apartados 6-8 (ES-76 del corpus):
    x(t) = 4 cos(2π·2 kHz·t) muestreada a fm = 1 kHz. Oficial: Fx = 2 →
    x1[n] = 4 constante y la salida D/A es y(t) = 4 (aliasing: el tono se ve
    en 0 Hz). Fotograma del barrido en la f_m del enunciado."""
    (frame,) = SignalsService.fm_sweep_frames([2000.0], fm_values=[1000.0])
    assert frame.is_clean is False
    assert frame.apparent == [(2000.0, 0.0)]


def test_es178_unr_cs474_ecualizacion_de_histograma_3x3():
    """UNR CS474 Sample Midterm, problema 5: imagen 3×3 [[3,1,1],[1,7,6],[0,2,1]],
    niveles en [0..7]; calcular la imagen ecualizada mostrando los pasos.
    Oficial: n_r = 1,4,1,1,0,0,1,1; p_r = 1/9,4/9,1/9,1/9,0,0,1/9,1/9;
    s = 1,4,5,5,5,5,6,7; imagen ecualizada [[5,4,4],[4,7,6],[1,5,4]].
    El histograma p_r es el de ``histogram_density`` (renderer §19.2)."""
    image = [3, 1, 1, 1, 7, 6, 0, 2, 1]
    eq = SignalsService.histogram_equalization(image, 8)
    assert eq.counts == [1, 4, 1, 1, 0, 0, 1, 1]
    assert eq.p == pytest.approx([1 / 9, 4 / 9, 1 / 9, 1 / 9, 0, 0, 1 / 9, 1 / 9], abs=1e-12)
    assert eq.mapping == [1, 4, 5, 5, 5, 5, 6, 7]
    assert eq.equalized == [5, 4, 4, 4, 7, 6, 1, 5, 4]

