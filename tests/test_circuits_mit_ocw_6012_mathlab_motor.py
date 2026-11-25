# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 examen 1 de otono 2009, P2(b)(c)(d): campo y salto de potencial de una densidad de carga lineal, resueltos por el MOTOR (Math Lab ``integrar``) y comparados con lo
impreso en la solucion oficial (``MIT6_012F09_exam1_sol.pdf``; huella en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). Datos: rho = 160 x C/cm^3 en |x| < 0,5 um, eps = 1e-12 F/cm.
Esperados impresos: E(0) = -2e5 V/cm (pico), E = 0 en el borde, salto de potencial 13,3 V (2/3 del pico por la anchura). Tolerancias: 1e-9 relativa (integrales exactas del motor).
"""
from __future__ import annotations

import pytest

import academic_core.domain.circuits.mathlab as ML

CATALOGO = {"F09 e1 P2(b)(c)(d)": ("E(0) = -2e5 V/cm, E(borde) = 0, salto = 13,3 V", "motor: mathlab integrar")}


def _int(expr, a, b):
    r = ML.calcular(ML.Peticion("integrar", {"expr": expr, "var": "x", "a": a, "b": b}))
    assert r.sello.verdict == "verificado", r.sello
    return float(r.aproximado.real)


def _E(x):                      # E(x) = (1/eps) * integral de rho desde -0,5 um hasta x (V/cm)
    return _int("160*x/0.000000000001", "-0.00005", x)


def test_f09_e1_p2_campo_y_salto_de_potencial():
    assert _E("0") == pytest.approx(-2e5, rel=1e-9)                       # impreso: pico -2e5 V/cm
    assert _E("0.00005") == pytest.approx(0.0, abs=1e-3)                  # nulo en el borde
    # salto de potencial = -integral de E sobre la region: la integral de E la hace el motor con E(x) = 8e13 (x^2 - 2,5e-9), forma que sale de la integral anterior
    for x in ("-0.00003", "0.00002"):
        xv = float(x)
        assert _E(x) == pytest.approx(8e13 * (xv ** 2 - 2.5e-9), rel=1e-9)
    assert -_int("8*10^13*(x^2-0.0000000025)", "-0.00005", "0.00005") == pytest.approx(13.333, abs=0.01)


def test_catalogo_cuenta_honestamente():
    assert len(CATALOGO) == 1
