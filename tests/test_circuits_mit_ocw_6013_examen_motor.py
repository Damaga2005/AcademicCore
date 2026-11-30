# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 examen final 2009 P4 (``MIT6_013S09_sol_exam.pdf``): el MOTOR (``rf.lines``) HALLA las distancias y se compara con lo impreso (regla 11).

El PDF se leyo en texto el 2026-11-16 (P1-P7 de las 7 p. visibles; P8-P10 no se leyeron). P4: linea de 100 ohm sin perdidas, carga R = 100 ohm + C = 1e-10/(2 pi) F en serie, 100 MHz
(lambda = 3 m). Impreso: Zn = 1 - j, F = |Gamma|^2 = 1/5; Dmin = 3/8 + phi/240 m (phi = 26,57 grados de la carta de Smith); adaptacion con un condensador serie en
D = 3/4 + phi/120 m con Cm = 1e-10/(2 pi) F.
A diferencia de ``test_circuits_mit_ocw_6013.py`` (que sustituye la formula impresa y comprueba), aqui el motor BARRE la linea (``input_impedance``) y localiza el maximo de
corriente (Zin real < Z0) y el punto de adaptacion (Re Zin = Z0, Im > 0); phi se calcula del propio Gamma que da el motor.
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): la impedancia de carga, |Gamma|^2, el barrido, la
biseccion y Cm los hace la prueba: P4 es PARCIAL (el motor no tiene «distancia al maximo de corriente» ni «adaptacion con elemento serie»).
Tolerancia: 1e-3 m en distancias (el impreso redondea phi a la decima de grado).
Limites: P1-P3, P5-P7 no tienen punto de entrada o son esquemas; P8-P10 no leidos.
"""
from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.math.decimal_complex import DecimalComplex as DC
from academic_core.domain.circuits.rf import lines as L

CATALOGO = {
    "P4(a) F = 1/5": ("F = |Gamma|^2 = 1/5", "PARCIAL: ZL = R + 1/(jwC) y |Gamma|^2 los calcula la prueba"),
    "P4(b) Dmin": ("3/8 + phi/240 m", "PARCIAL: barrido y biseccion en la prueba"),
    "P4(c) D y Cm": ("D = 3/4 + phi/120 m; Cm = 1e-10/(2 pi) F", "PARCIAL: barrido, biseccion y Cm = 1/(wX) en la prueba"),
    "P1-P3, P5-P7": ("capacitor con placa, linea con zeta variable, escalon en linea cortocircuitada", "NO SOPORTADO: figuras o sin calculadora"),
    "P8-P10": ("no leidos", "NO SOPORTADO: no leidos"),
}

LAM, Z0, F_HZ = 3.0, 100.0, 1e8
ZL = (100.0, -1.0 / (2 * math.pi * F_HZ * (1e-10 / (2 * math.pi))))              # R + 1/(j w C): 100 - j100 ohm


def _zin(d):
    zl = DC(D(str(ZL[0])), D(str(ZL[1])))
    linea = L.LineZGamma(DC(D(int(Z0)), D(0)), L.PropagationConstant(D(0), D(str(2 * math.pi / LAM))), D(str(d)))
    z = L.input_impedance(linea, L.load_impedance(zl)).require_finite()
    return complex(float(z.re), float(z.im))


def _gamma():
    zl = DC(D(str(ZL[0])), D(str(ZL[1])))
    g = L.reflection_coefficient(L.load_impedance(zl), DC(D(int(Z0)), D(0))).require_finite()
    return complex(float(g.re), float(g.im))


def _cruce(f, a, b):
    """Raiz de f en [a, b] por biseccion (f cambia de signo)."""
    fa = f(a)
    for _ in range(80):
        m = (a + b) / 2
        a, b = (m, b) if (f(m) > 0) == (fa > 0) else (a, m)
    return (a + b) / 2


def test_p4_a_potencia_reflejada_parcial():
    assert abs(_gamma()) ** 2 == pytest.approx(1 / 5, abs=1e-9)                     # oficial: F = 1/5


def _barrido():
    ds = [i * 0.0005 for i in range(1, 3001)]                                       # 0 < d <= 1,5 m = lambda/2
    return ds, [_zin(d) for d in ds]


def test_p4_b_distancia_al_maximo_de_corriente_parcial():
    ds, zs = _barrido()
    cand = [i for i in range(len(ds) - 1) if zs[i].imag * zs[i + 1].imag < 0 and zs[i].real < Z0]
    d = _cruce(lambda x: _zin(x).imag, ds[cand[0]], ds[cand[0] + 1])
    phi = math.degrees(math.atan(1 / 2))                                            # tan(phi) = 1/2 leido de Gamma = -j/(2-j) (impreso)
    assert d == pytest.approx(3 / 8 + phi / 240, abs=1e-3)                          # oficial: Dmin = 3/8 + phi/240 m


def test_p4_c_punto_de_adaptacion_y_condensador_parcial():
    ds, zs = _barrido()
    cand = [i for i in range(len(ds) - 1) if (zs[i].real - Z0) * (zs[i + 1].real - Z0) < 0 and zs[i].imag > 0]
    d = _cruce(lambda x: _zin(x).real - Z0, ds[cand[0]], ds[cand[0] + 1])
    phi = math.degrees(math.atan(1 / 2))
    assert d == pytest.approx(3 / 4 + phi / 120, abs=1e-3)                          # oficial: D = 3/4 + phi/120 m
    x = _zin(d).imag
    cm = 1 / (2 * math.pi * F_HZ * x)                                               # condensador serie que cancela +jX
    assert cm == pytest.approx(1e-10 / (2 * math.pi), rel=2e-3)                     # oficial: Cm = 1e-10/(2 pi) F


def test_catalogo_cuenta_honestamente():
    par = [k for k, x in CATALOGO.items() if x[1].startswith("PARCIAL")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(par), len(ns)) == (3, 2) and len(CATALOGO) == 5
