# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 Quiz 1 y Quiz 2 (``MIT6_013S09_sol_quiz01.pdf``, ``..._quiz02.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

Los dos PDF (2 paginas cada uno) se leyeron enteros en texto el 2026-11-16.
Quiz1 P4(b): L = mu0 N^2 A / (pi D) (toroide delgado: longitud media pi D). N, A y D no estan en la solucion: se eligen valores y se compara la formula impresa con el motor.
Quiz2 P4 (lineas de 100 ohm, c = 3e8, ROE 3): lo cubre ``test_circuits_mit_ocw_6013.py`` con ``rf.lines/smith`` (``test_quiz2_p4_...``).
Limites: Quiz1 P1 (unidades ficticias omega = k = 1), P2, P3, P4(c) (relleno parcial de hierro); Quiz2 P1 (grafica), P2 (linea con epsilon complejo y alpha < 0: el motor
solo modela lineas pasivas y lo rechaza), P3 (onda TM con kz = 1, ky = 0,6 j): sin punto de entrada.
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular

MU0 = 4e-7 * math.pi

CATALOGO = {
    "Quiz1 P4(b)": ("L = mu0 N^2 A / (pi D)", "PARCIAL: N, A y D elegidos por la prueba (la respuesta impresa es simbolica)"),
    "Quiz1 P1-P3, P4(c)": ("onda con unidades ficticias, fuerza en conductor, continuidad de H, relleno parcial", "NO SOPORTADO: sin calculadora"),
    "Quiz2 P4": ("L = 3,33e-7 H/m; F = 1/4; Z = 33,3 ohm", "EN OTRO FICHERO: test_circuits_mit_ocw_6013.py (PARCIAL)"),
    "Quiz2 P2": ("alpha = -pi/10: la linea amplifica", "NO SOPORTADO: el motor rechaza alpha < 0 (solo pasivos)"),
    "Quiz2 P1, P3": ("grafica de reflexiones; TM con omega = 0,8 c", "NO SOPORTADO: figura / sin calculadora"),
}


@pytest.mark.parametrize("n,a,d", [(50.0, 1e-4, 0.2), (200.0, 3e-4, 0.5)])
def test_quiz1_p4_b_inductancia_del_toroide_parcial(n, a, d):
    r = calcular({"operacion": "autoinduccio_geometries_canoniques",
                  "entrada": {"tipo": "solenoide", "N": n, "l": math.pi * d, "area": a, "Km": 1.0}}).valores
    assert r["L_H"] == pytest.approx(MU0 * n ** 2 * a / (math.pi * d), rel=1e-9)     # oficial: L = mu0 N^2 A / (pi D)


def test_catalogo_cuenta_honestamente():
    par = [k for k, x in CATALOGO.items() if x[1].startswith("PARCIAL")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(par), len(ns)) == (1, 3) and len(CATALOGO) == 5
