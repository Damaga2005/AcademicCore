# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 examen 1 de otono 2009, P2: diodo con zona lineal gradual, resuelto por el MOTOR y comparado con lo impreso en la solucion
oficial (``MIT6_012F09_exam1.pdf`` y ``MIT6_012F09_exam1_sol.pdf``; huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md).

Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): la version anterior escribia la ecuacion de Poisson
a mano (E = (1/eps)∫rho con rho = 160x ya multiplicado por q) y E(x) = 8e13(x^2 - 2,5e-9) para integrarla con el Math Lab. Ahora se transcribe
el perfil del enunciado (Nd - Na neto: -1e17 cm^-3 hasta -1 um, lineal hasta +1e17 cm^-3 en +1 um, constante despues; vaciamiento entre
-0,5 y +0,5 um) y lo resuelve ``calc_poisson_tramos``; P2(a) lo da ``calc_pn_potenciales`` con la regla de 60 mV que pide el enunciado.
Constantes: ni = 1e10 cm^-3, eps_Si = 1e-12 F/cm (1e-10 F/m). Tolerancias: media unidad de la ultima cifra impresa (el motor usa
q = 1,602e-19 C).
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as F

CATALOGO = {
    "F09 e1 P2(a)": ("phi(-1,5 um) = -0,42 V, phi(1,5 um) = 0,42 V, Dphi_b = 0,84 V", "motor: calc_pn_potenciales (regla de 60 mV del enunciado)"),
    "F09 e1 P2(c)": ("E(0) = -2e5 V/cm (pico), E = 0 en los bordes", "motor: calc_poisson_tramos"),
    "F09 e1 P2(d)": ("Dphi en la zona de vaciamiento = 13,34 V", "motor: calc_poisson_tramos"),
    "F09 e1 P2(e)(g)": ("0,018 V en la zona gradual neutra; VAB = -12,54 V", "motor: calc_diodo_tramos_polarizado (regla de 60 mV del enunciado)"),
    "F09 e1 P2(b)(f)": ("croquis de rho y phi", "NO SOPORTADO: respuesta grafica"),
}

PERFIL = "-2e-6:-1e23;-1e-6:-1e23;1e-6:1e23;2e-6:1e23"           # x (m) : Nd - Na (m^-3), figura del enunciado


def _p2():
    r = F.calc_poisson_tramos(PERFIL, "-0.5 um", "0.5 um", eps_s="1e-10", puntos=("-0.5 um", "0 um", "0.5 um"))
    assert r.sello.veredicto == "verificado", r.sello
    return r


def test_f09_e1_p2a_potenciales_de_equilibrio():
    r = F.calc_pn_potenciales("1e23", "1e23", ni="1e16", phi_decada="0.06 V")
    assert float(r.valor["phi_p"]) == pytest.approx(-0.42, abs=0.005)         # oficial: phi(-1,5 um) = -0,42 V
    assert float(r.valor["phi_n"]) == pytest.approx(0.42, abs=0.005)          # oficial: phi(1,5 um) = 0,42 V
    assert float(r.valor["phi_B"]) == pytest.approx(0.84, abs=0.005)          # oficial: 0,84 V


def test_f09_e1_p2c_campo():
    e_borde_p, e0, e_borde_n = (float(x) * 1e-2 for x in _p2().valor["E"])  # V/m -> V/cm
    assert e0 == pytest.approx(-2e5, abs=0.05e5)                               # oficial: pico -2e5 V/cm en x = 0
    assert e_borde_p == 0 and e_borde_n == pytest.approx(0, abs=1)             # oficial: E = 0 en los bordes
    assert float(_p2().valor["x_extremo"]) == 0


def test_f09_e1_p2d_salto_de_potencial_en_el_vaciamiento():
    assert float(_p2().valor["delta_phi"]) == pytest.approx(13.34, abs=0.02)   # oficial: 13,34 V


def test_f09_e1_p2eg_zonas_neutras_y_tension_aplicada():
    r = F.calc_diodo_tramos_polarizado(PERFIL, "-0.5 um", "0.5 um", ni="1e16", eps_s="1e-10", regla_60mv=True)
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["dphi_qn_n"]) == pytest.approx(0.018, abs=0.0005)        # oficial: 0,06 x 0,3 = 0,018 V
    assert float(r.valor["dphi_qn_p"]) == pytest.approx(0.018, abs=0.0005)        # oficial: 0,018 V tambien en el lado p
    # oficial: VAB = 0,84 - 13,38 = -12,54 V; la tolerancia es la de P2(d) (el motor usa q = 1,602e-19, la solucion 1,6e-19)
    assert float(r.valor["VAB"]) == pytest.approx(-12.54, abs=0.02)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (4, 1) and len(CATALOGO) == 5
