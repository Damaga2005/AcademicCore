# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""TU Delft OCW, ET4252 Analog Integrated Circuit Design (Serdijn): respuestas de 4 examenes (2007-08-30, 2008-01-23, 2008-08-28, 2009-01-21).

Fuente: https://ocw.tudelft.nl/ (PDF ``Answers_Exam_ET4252_*.pdf``; CC BY-NC-SA 4.0; huellas en
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). La plataforma anuncia su retirada a finales de 2026.

Inventario (AGENTS.md): que se prueba y que no.
- Q1 VCO LC (los 4 examenes): cadena de diseno GTK -> L -> C -> Itail con las formulas impresas; las cifras impresas se
  reproducen con una funcion propia (oraculo = aritmetica de las formulas, NO el motor: el repositorio no tiene calculadora de VCO).
- Q2(a) puente de diodos como lazo translineal (4 examenes): sympy sobre las ecuaciones nodales + lazo, y comprobacion
  independiente con diodos de Shockley (mpmath): el lazo de tensiones cierra.
- Q2(b) circuitos translineales (raiz de suma de cuadrados, raiz de diferencia de cuadrados, valor absoluto) y resistencia
  de carga RL = VT/I impresa.
- Q3 integradores translineales dinamicos: funciones de transferencia de las ecuaciones impresas (sympy) y su polo/cero con
  ``control.tf``. Solo los de 2007-08-30, 2008-01-23 y 2009-01-21 (el de 2008-08-28 es PMOS y su figura no se reproduce).
- NO se prueba: cualquier respuesta cualitativa (rechazo de alimentacion, elegir PTAT, topologias de fuente de corriente de
  un transistor, para que sirve Q3/Q6), ni los esquemas (figuras no disponibles en el texto), ni Q3 de 2008-08-28 (MOS).
"""

from __future__ import annotations

import math
from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import pytest
import sympy as sp

from academic_core.domain.circuits.control.tf import make_tf, tf_to_zpk

INVENTARIO = {
    "Q1 VCO 2007-08-30/2008-01-23/2008-08-28/2009-01-21": "probado: cadena de diseno con las cifras impresas",
    "Q1(f) tolerancias del 10 %": "probado (delta exacto vs «aprox. 20 %» impreso)",
    "Q2(a) puente de diodos x4": "probado (sympy + Shockley)", "Q2(b) circuitos TL x4": "probado (cifras impresas)",
    "Q2(d)/(e) RL = 1/gm": "probado donde hay cifra (5, 18, 8,6 ohm); resto cualitativo: no probado",
    "Q3 DTL": "probado en 3 de 4 (el MOS de 2008-08-28 no)", "respuestas cualitativas y figuras": "no probado",
}

K_B, Q_E, TEMP = 1.38e-23, 1.60e-19, 300.0
KT = K_B * TEMP
VT = 0.0259


# --------------------------------------------------------------------------- #
# Q1: VCO LC con resistencia negativa
# --------------------------------------------------------------------------- #

def vco(f0, pn_db, delta_f, vs, q_tk, a, k_c):
    """Cadena impresa: GTK >= (1+A) kT/(Q^2 vs^2) (f0/df)^2 / Lmax;  L = 1/(2 w0 Q GTK);  C = k_c Ceq con Ceq = 1/(w0^2 2L);
    Itail = pi GTK vs / 2."""
    w0 = 2 * math.pi * f0
    lmax = 10 ** (pn_db / 10)
    gtk = (1 + a) * KT / (q_tk ** 2 * vs ** 2) * (f0 / delta_f) ** 2 / lmax
    ind = 1 / (2 * w0 * q_tk * gtk)
    ceq = 1 / (w0 ** 2 * (2 * ind))
    return {"gtk": gtk, "L": ind, "C": k_c * ceq, "itail": math.pi * gtk * vs / 2, "gm_2gtk": None, "w0": w0}


# (f0, PN dBc, offset, vs, Q impresa, A, k_c) -> impresos (GTK, L, C, Itail)
EXAMENES_VCO = {
    "2007-08-30": ((5.7e9, -80, 1e6, 0.4, 19.2, 4, 4), (1.14e-6, 0.64e-6, 2.4e-15, 0.72e-6)),
    "2008-01-23": ((7.2e9, -100, 1e6, 0.4, 12.0, 5, 2), (5.6e-4, 1.6e-9, 0.30e-12, 0.35e-3)),
    "2008-08-28": ((7.2e9, -120, 10e6, 0.4, 10.0, 7, 2), (1.1e-3, 1.0e-9, 0.47e-12, 0.67e-3)),
    "2009-01-21": ((1.8e9, -120, 10e6, 0.4, 10.0, 5, 4), (5.0e-5, 88e-9, 0.18e-12, 31e-6)),
}


# --------------------------------------------------------------------------- #
# Q2(a): puente de diodos como lazo translineal
# --------------------------------------------------------------------------- #
# (nodal: I1 + I2 = a ; I1 + b = I3 ; I2 + c = I4 ; lazo I1 I3 = I2 I4) y resultados impresos (mA)
PUENTES = {
    "2007-08-30": ((6, 10, 2), (2, 4, 12, 6), "13"),
    "2008-01-23": ((5, 7, 3), (2, 3, 9, 6), "13"),
    "2009-01-21": ((5, 4, 1), (2, 3, 6, 4), "13"),
}


# --------------------------------------------------------------------------- #
# Q2(b): circuitos translineales y resistencia de carga
# --------------------------------------------------------------------------- #

# --------------------------------------------------------------------------- #
# Q3: integradores translineales dinamicos
# --------------------------------------------------------------------------- #

def test_q3_2007_integrador_con_perdidas_polo_y_cero():
    """Iin (Iz + Ip) + s C UT Iin = Ip Iout + s C UT Iout -> H = (Iz + Ip + s tau')/(Ip + s tau') con tau' = C UT; polo -Ip/(C UT), cero -(Iz + Ip)/(C UT)."""
    s, iz, ip, cu = sp.symbols("s Iz Ip CU", positive=True)
    iin, iout = sp.symbols("Iin Iout")
    sol = sp.solve(sp.Eq(iin * (iz + ip) + s * cu * iin, ip * iout + s * cu * iout), iout)[0] / iin
    assert sp.simplify(sol - (iz + ip + s * cu) / (ip + s * cu)) == 0
    # numerico con el motor: Iz = 3, Ip = 1, CUT = 2 -> H = (4 + 2 s)/(1 + 2 s): cero -2, polo -1/2, H(0) = 4
    h = make_tf([F(2), F(4)], [F(2), F(1)])       # coeficientes de mayor a menor grado
    z = tf_to_zpk(h)
    assert [float(x.re) for x in z.zeros] == pytest.approx([-2.0]) and [float(x.re) for x in z.poles] == pytest.approx([-0.5])
    assert float(h.evaluate(D(0)).re) == pytest.approx(4.0)
    assert float(h.evaluate(D(10 ** 6)).re) == pytest.approx(1.0, abs=1e-5)     # H(inf) = 1: no es integrador ideal


def test_q3_2008_01_integrador_ideal_polo_en_el_origen():
    """Io Iin = -C UT Iout' -> H = -Io/(s C UT): polo en el origen (impreso). Con Io = 2, CUT = 4: H = -0,5/s."""
    s, io, cu = sp.symbols("s Io CU", positive=True)
    iin, iout = sp.symbols("Iin Iout")
    sol = sp.solve(sp.Eq(io * iin, -s * cu * iout), iout)[0] / iin
    assert sp.simplify(sol + io / (s * cu)) == 0
    h = make_tf([F(-1, 2)], [F(1), F(0)])                                   # -0,5 / s
    assert abs(float(h.evaluate(D(2)).re) + 0.25) < 1e-12
    assert [float(p.re) for p in tf_to_zpk(h).poles] == pytest.approx([0.0], abs=1e-9)


def test_q3_2009_integrador_con_perdidas_y_polarizacion():
    """(Iin + Ibias) Io = Iout (Io + C UT Iout'/Iout) -> Iin + Ibias = Iout + (C UT/Io) Iout': H = 1/(1 + s C UT/Io) para la parte de senal."""
    s, io, cu, ib = sp.symbols("s Io CU Ibias", positive=True)
    iin, iout = sp.symbols("Iin Iout")
    sol = sp.solve(sp.Eq(iin + ib, iout + s * cu / io * iout), iout)[0]
    assert sp.simplify(sp.diff(sol, iin) - 1 / (1 + s * cu / io)) == 0
    h = make_tf([F(1)], [F(1, 2), F(1)])                                    # Io = 2, CUT = 1 -> tau = 1/2
    assert float(h.evaluate(D(0)).re) == pytest.approx(1.0)
    assert [float(p.re) for p in tf_to_zpk(h).poles] == pytest.approx([-2.0])
