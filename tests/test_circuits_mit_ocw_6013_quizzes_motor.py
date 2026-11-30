# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 Quiz 1 y Quiz 2 (``MIT6_013S09_sol_quiz01.pdf``, ``..._quiz02.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

Los dos PDF (2 paginas cada uno) se leyeron enteros en texto el 2026-11-16.
Quiz1 P4(b): L = mu0 N^2 A / (pi D) (toroide delgado: longitud media pi D). N, A y D no estan en la solucion: se eligen valores y se compara la formula impresa con el motor.
Quiz2 P4 (lineas de 100 ohm, c = 3e8, ROE 3): lo cubre ``test_circuits_mit_ocw_6013.py`` con ``rf.lines/smith`` (``test_quiz2_p4_...``).
Quiz2 P2 y P3 (2026-11-30): ``rf_lineas.calc_propagacion_medio`` (admite medios activos, alpha < 0) y ``calc_onda_plana``.
Limites: Quiz1 P1 (unidades ficticias omega = k = 1), P2, P3, P4(c) (relleno parcial de hierro); Quiz2 P1 (grafica): sin punto de entrada.
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits import rf_lineas as RF
from academic_core.domain.circuits.physics.calculadoras import calcular

MU0 = 4e-7 * math.pi

CATALOGO = {
    "Quiz1 P4(b)": ("L = mu0 N^2 A / (pi D)", "PARCIAL: N, A y D elegidos por la prueba (la respuesta impresa es simbolica)"),
    "Quiz1 P1-P3, P4(c)": ("onda con unidades ficticias, fuerza en conductor, continuidad de H, relleno parcial", "NO SOPORTADO: sin calculadora"),
    "Quiz2 P4": ("L = 3,33e-7 H/m; F = 1/4; Z = 33,3 ohm", "EN OTRO FICHERO: test_circuits_mit_ocw_6013.py (PARCIAL)"),
    "Quiz2 P2(a)": ("lambda = 10 cm a 1 GHz (eps = 9 eps0)", "motor: rf_lineas.calc_propagacion_medio"),
    "Quiz2 P2(b)": ("alpha = -pi/10 = -0,314 m^-1: la linea amplifica", "motor: rf_lineas.calc_propagacion_medio (medio activo)"),
    "Quiz2 P3": ("TM; omega = 0,8 c = 2,4e8 r/s", "motor: rf_lineas.calc_onda_plana"),
    "Quiz2 P1": ("grafica de reflexiones", "NO SOPORTADO: figura"),
}


@pytest.mark.parametrize("n,a,d", [(50.0, 1e-4, 0.2), (200.0, 3e-4, 0.5)])
def test_quiz1_p4_b_inductancia_del_toroide_parcial(n, a, d):
    r = calcular({"operacion": "autoinduccio_geometries_canoniques",
                  "entrada": {"tipo": "solenoide", "N": n, "l": math.pi * d, "area": a, "Km": 1.0}}).valores
    assert r["L_H"] == pytest.approx(MU0 * n ** 2 * a / (math.pi * d), rel=1e-9)     # oficial: L = mu0 N^2 A / (pi D)


# Quiz 2 P2 y P3 (2026-11-30): el enunciado da eps = 9 eps0, f = 1 GHz y eps = 9 eps0 (1 + 0,01j); P3 da H = x Ho e^(-jz - 0,6y).
# El motor usa c = 299792458 m/s; la solucion, 3e8: tolerancia de media unidad de la cifra impresa.
def test_quiz2_p2_a_longitud_de_onda():
    r = RF.calc_propagacion_medio("1 GHz", "9")
    assert float(r.valor["lambda"]) * 100 == pytest.approx(10.0, abs=0.05)           # oficial: lambda = 10 cm


def test_quiz2_p2_b_alfa_negativa():
    r = RF.calc_propagacion_medio("1 GHz", "9", "1+0.01j")
    assert r.sello.veredicto == "verificado" and r.valor["activo"]                  # oficial: «this transmission line amplifies»
    assert float(r.valor["alfa"]) == pytest.approx(-0.314, abs=0.0005)              # oficial: alpha = -pi/10 = -0,314 m^-1


def test_quiz2_p3_tm_y_omega():
    r = RF.calc_onda_plana({"z": "-j", "y": "-0.6"}, campo="H", componentes="x")
    assert r.valor["tipo"] == "TM"                                                  # oficial: TM (H perpendicular a z)
    assert float(r.valor["omega"]) == pytest.approx(2.4e8, abs=0.05e8)              # oficial: omega = 0,8 c = 2,4e8 r/s


def test_catalogo_cuenta_honestamente():
    par = [k for k, x in CATALOGO.items() if x[1].startswith("PARCIAL")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    motor = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    assert (len(motor), len(par), len(ns)) == (3, 1, 2) and len(CATALOGO) == 7
