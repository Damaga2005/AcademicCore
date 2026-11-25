# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023), Assessments A10 y A5: el MOTOR (``solve_ac``) resuelve el filtro y se compara con lo impreso (regla 11).

Esperados (solucion manuscrita mit6_622_s23_assess10_sol.pdf y assess05_sol.pdf (Tj = 141,22 C, paginas 3-4), paginas 3-5, LEIDA como imagen el 2026-11-15: Hi, |Hi(jw0)| = sqrt(1+Q0^2), Q0 < 0,92, R=1, L=63,7 uH, C=15,91 uF, rE=-40, R||rE=1,02): |Hi(j w0)| = sqrt(1 + Q0^2); pico |Hi|max < sqrt(2) si Q0 < 0,92. La topologia
(R || L serie con la fuente, C a masa) es la de ese fichero, deducida de la funcion de transferencia impresa.
Tolerancias: 1e-6 relativo en el modulo (solucion exacta impresa); el umbral 0,92 se comprueba con 0,92 y 0,93 (cifra impresa de 2 digitos).
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as Dsp
from tests.test_circuits_mit_ocw_6622_evaluaciones import _filtro

CATALOGO = {
    "A10 |Hi(jw0)| = sqrt(1+Q0^2)": ("sqrt(1+Q0^2)", "motor: solve_ac"),
    "A10 umbral Q0 < 0,92": ("pico < sqrt(2) si Q0 < 0,92", "motor: solve_ac"),
    "A10(b) rE = -40 ohm, R||rE = 1,02": ("1,02 ohm", "NO SOPORTADO: resistencia incremental negativa de carga de potencia constante (sin calculadora)"),
    "A2 zeta V2/V1 = D/(1-D)": ("D/(1-D)", "NO SOPORTADO en calc_dcdc (sin zeta); resuelto por el disparo periodico en test_circuits_mit_ocw_6622_assess02_zeta_motor.py"),
    "A4 inductor con toma": ("D/((1+N1/N2)D - N1/N2)", "NO SOPORTADO en calculadoras de dominio; (b) resuelto por el disparo periodico con transformador ideal en test_circuits_mit_ocw_6622_assess04_inductor_toma_motor.py"),
    "A3 transformador 3 devanados": ("I3 = (N3/R)(V1/N1+V2/N2)", "NO SOPORTADO: sin modelo de nucleo magnetico"),
    "A5 (a)(b)": ("Tj = 70 + 6 (0,27 + 1,6 + 10) = 141,22 C", "motor: calc_red_termica"),
    "A1/A6/A7/A8": ("rectificador parcial, inversores, promediado", "NO SOPORTADO: armonicos/PWM/promediado sin calculadora"),
}

W0 = 1.0e4


def _mod(q0, w):
    """|iY/iX| del motor con w0 = 1e4 rad/s: R = 1 ohm, L = R/(Q0 w0), C = Q0/(R w0)."""
    l, c = 1.0 / (q0 * W0), q0 / W0
    return _filtro("1 ohm", f"{l:.12e} H", f"{c:.12e} F", f"{w / (2 * math.pi):.12e} Hz")


@pytest.mark.parametrize("q0", [0.5, 1.0, 2.0])
def test_a10_modulo_en_w0(q0):
    assert _mod(q0, W0) == pytest.approx(math.sqrt(1 + q0 ** 2), rel=1e-6)          # oficial: sqrt(1 + Q0^2)


def _pico(q0):
    return max(_mod(q0, W0 * 10 ** (k / 100)) for k in range(-100, 101))


def test_a10_umbral_de_q0_para_pico_menor_que_raiz_de_2():
    assert _pico(0.92) < math.sqrt(2) < _pico(0.93)                                   # oficial: Q0 < 0,92


def test_a5_temperatura_de_union():
    # Rth,cs = 4,0 C cm2/W / 2,5 cm2 = 1,6 C/W (enunciado); Rth,jc = 0,27 C/W (grafica del fabricante, impresa en el modelo de la solucion)
    r = Dsp.calc_red_termica("6", ta="70", etapas=[("jc", "0.27"), ("cs", "1.6"), ("sa", "10")])
    assert float(r.valor["Tj"]) == pytest.approx(141.22, abs=0.005)                    # oficial: 141,22 C (pagina 3; casilla: 141 C)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (3, 5) and len(CATALOGO) == 8
