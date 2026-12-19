# SPDX-License-Identifier: MIT
"""Regla 11 — casos oficiales para el retardo de grupo y las regiones
P_FA/P_D (ES-172..ES-174), resueltos por el motor (2026-12-19).

Fuentes oficiales (PDF descargados el 2026-12-19, fuera del repo):
- MIT OCW 6.341 Discrete-Time Signal Processing, Fall 2005, Problem Set 2
  (ocw.mit.edu, ``2fc844f5…_ps2.pdf``) y sus soluciones (``9ab0a408…_ps2soln.pdf``).
- University of Illinois ECE 313, Fall 2017, Final Exam con soluciones
  (courses.physics.illinois.edu/ece313/fa2017/exams/final_sol.pdf).

Las respuestas oficiales son cualitativas (signo, constancia, igualdad); el
test transcribe el sistema del enunciado y compara la propiedad oficial con
la salida del motor. No se calcula ningún valor esperado a mano.
Tolerancias: 1e-9 en la constancia/integralidad de τ_g (redondeo de coma
flotante de la derivada analítica del motor) y 1e-12 en P_FA = P_miss.
"""

import math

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
