# SPDX-License-Identifier: MIT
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


@pytest.mark.parametrize("examen", sorted(EXAMENES_VCO))
def test_q1_vco_cifras_impresas(examen):
    args, (g, ind, c, it) = EXAMENES_VCO[examen]
    r = vco(*args)
    for clave, impreso in (("gtk", g), ("L", ind), ("C", c), ("itail", it)):
        assert abs(r[clave] - impreso) / impreso < 0.06, (examen, clave, r[clave], impreso)


@pytest.mark.parametrize("examen", sorted(EXAMENES_VCO))
def test_q1_vco_ganancia_de_lazo_y_amplitud(examen):
    """Comprobaciones impresas: vs = 2 Itail/(pi GTK) = 0,4 V y gm/(2 GTK) = Itail/(4 VT GTK) >= 1 (impreso 6,1; 6,0; -; 6)."""
    args, _ = EXAMENES_VCO[examen]
    r = vco(*args)
    assert abs(2 * r["itail"] / (math.pi * r["gtk"]) - 0.4) < 1e-12
    ganancia = r["itail"] / (4 * VT * r["gtk"])
    assert ganancia >= 1 and abs(ganancia - 6.08) < 0.1                 # = pi vs/(8 VT) = 6,07, independiente del examen


def test_q1_vco_mutacion_sin_el_mas_uno_del_factor_de_ruido_se_nota():
    """Contraejemplo: usar A en vez de (1 + A) cambia GTK mas de un 10 % (el impreso usa 5kT, 6kT, 8kT, 6kT)."""
    args, (g, *_r) = EXAMENES_VCO["2007-08-30"]
    f0, pn, df, vs, q_tk, a, k_c = args
    mal = vco(f0, pn, df, vs, q_tk, a - 1, k_c)["gtk"]            # factor A en lugar de 1 + A
    assert abs(mal - g) / g > 0.1


def test_q1_q_total_de_la_tanque_con_los_factores_de_calidad_impresos():
    """2007: 1/Q = 1/30 + 3/(4*40) = 1/19,2. 2009: 1/Q = 1/15 + 7/(8*30) = 23/240 = 1/10,43 (impreso lo redondea a 10)."""
    assert abs(1 / (1 / 30 + 3 / (4 * 40)) - 19.2) < 1e-12
    q09 = 1 / (F(1, 15) + F(7, 240))
    assert q09 == F(240, 23) and abs(float(q09) - 10.43) < 0.01 and abs(float(q09) - 10) / 10 < 0.05
    assert 1 / (F(1, 20) + F(1, 30)) == 12 and 1 / (F(1, 15) + F(1, 30)) == 10   # 2008-01-23 y 2008-08-28


def test_q1f_tolerancias_del_10_por_ciento_delta_exacto_frente_al_aprox_20():
    """2009: C = CV nominales; con L, C, CV +10 %, CV debe cambiar delta para mantener L C CV/(C+CV): delta = +33 % / -55 % (impresos).
    2007-2008 (un solo condensador): L C constante -> C debe moverse 1/1,21 - 1 = -17,4 % y 1/0,81 - 1 = +23,5 %: el «20 %» impreso es aproximado."""
    d = sp.symbols("delta")
    for s, impreso in ((sp.Rational(11, 10), 0.33), (sp.Rational(9, 10), -0.55)):
        # 1/2 = s * s(s - d)/(2s - d): se mantiene L C CV/(C + CV) = L0 C0/2 (C = CV = C0 nominales)
        sol = sp.solve(sp.Eq(sp.Rational(1, 2), s * s * (s - d) / (2 * s - d)), d)[0]
        assert abs(float(sol) - impreso) < 0.01
    assert abs(1 / 1.21 - 1 + 0.174) < 1e-3 and abs(1 / 0.81 - 1 - 0.2346) < 1e-3
    assert abs(abs(1 / 1.21 - 1) - 0.20) < 0.03 and abs(abs(1 / 0.81 - 1) - 0.20) < 0.04   # «aprox. 20 %»


# --------------------------------------------------------------------------- #
# Q2(a): puente de diodos como lazo translineal
# --------------------------------------------------------------------------- #
# (nodal: I1 + I2 = a ; I1 + b = I3 ; I2 + c = I4 ; lazo I1 I3 = I2 I4) y resultados impresos (mA)
PUENTES = {
    "2007-08-30": ((6, 10, 2), (2, 4, 12, 6), "13"),
    "2008-01-23": ((5, 7, 3), (2, 3, 9, 6), "13"),
    "2009-01-21": ((5, 4, 1), (2, 3, 6, 4), "13"),
}


@pytest.mark.parametrize("examen", sorted(PUENTES))
def test_q2a_puente_de_diodos_sympy_y_shockley(examen):
    (a, b, c), impreso, _ = PUENTES[examen]
    i1, i2, i3, i4 = sp.symbols("I1 I2 I3 I4", positive=True)
    sols = sp.solve([sp.Eq(i1 + i2, a), sp.Eq(i1 + b, i3), sp.Eq(i2 + c, i4), sp.Eq(i1 * i3, i2 * i4)], [i1, i2, i3, i4], dict=True)
    assert len(sols) == 1
    s = sols[0]
    assert tuple(int(s[x]) for x in (i1, i2, i3, i4)) == impreso
    # oraculo independiente: con diodos de Shockley el lazo de tensiones V1 + V3 - V2 - V4 = VT ln(I1 I3 /(I2 I4)) = 0
    mp.mp.dps = 30
    v = [mp.mpf("0.0259") * mp.log(mp.mpf(x) * 1e-3 / mp.mpf("1e-14")) for x in impreso]
    assert abs(v[0] + v[2] - v[1] - v[3]) < mp.mpf("1e-25")


def test_q2a_2008_08_28_puente_con_otro_lazo():
    """2008-08-28: lazo I1 I2 = I3 I4; nodal I1 + I3 = 6, I1 + 2 = I2, I3 + 10 = I4 -> (4, 6, 2, 12) mA."""
    i1, i2, i3, i4 = sp.symbols("I1 I2 I3 I4", positive=True)
    sols = sp.solve([sp.Eq(i1 + i3, 6), sp.Eq(i1 + 2, i2), sp.Eq(i3 + 10, i4), sp.Eq(i1 * i2, i3 * i4)], [i1, i2, i3, i4], dict=True)
    assert len(sols) == 1 and tuple(int(sols[0][x]) for x in (i1, i2, i3, i4)) == (4, 6, 2, 12)


def test_q2a_mutacion_un_lazo_equivocado_da_otras_corrientes():
    """Contraejemplo: con I1 I2 = I3 I4 (lazo de 2008-08-28) y los datos de 2007-08-30 no salen las corrientes impresas."""
    i1, i2, i3, i4 = sp.symbols("I1 I2 I3 I4", positive=True)
    sols = sp.solve([sp.Eq(i1 + i2, 6), sp.Eq(i1 + 10, i3), sp.Eq(i2 + 2, i4), sp.Eq(i1 * i2, i3 * i4)], [i1, i2, i3, i4], dict=True)
    assert not sols or tuple(sols[0].get(x) for x in (i1, i2, i3, i4)) != (2, 4, 12, 6)


# --------------------------------------------------------------------------- #
# Q2(b): circuitos translineales y resistencia de carga
# --------------------------------------------------------------------------- #

def test_q2b_2007_io_es_raiz_de_la_diferencia_de_cuadrados():
    """Io^2 = (I1 - I2)(I1 + I2) -> Io = sqrt(I1^2 - I2^2); con (5, 3) -> 4 y restriccion I1 >= I2 (impresa)."""
    i1, i2 = sp.symbols("I1 I2", positive=True)
    assert sp.simplify(sp.sqrt((i1 - i2) * (i1 + i2)) - sp.sqrt(i1 ** 2 - i2 ** 2)) == 0
    assert sp.sqrt(sp.Integer(5) ** 2 - 3 ** 2) == 4
    assert sp.sqrt(sp.Integer(3) ** 2 - 5 ** 2).is_real is False             # I1 < I2: fuera de la restriccion impresa


def test_q2b_2008_01_iout_raiz_de_4io2_mas_iin2_y_rl():
    """Iout = sqrt(4 Io^2 + Iin^2); Iin = 3 mA, Io = 2 mA -> Iout = 5 mA, I1 = 1 mA, I2 = 4 mA y RL = VT/(I1 + I2) = 5,18 ohm (impreso 5)."""
    iout = math.sqrt(4 * 2 ** 2 + 3 ** 2)
    assert iout == 5.0
    i1 = (iout - 3) / 2
    i2 = i1 + 3
    assert (i1, i2) == (1.0, 4.0) and i1 * i2 == 2 ** 2                    # lazo impreso Io^2 = I1 I2
    rl = VT / ((i1 + i2) * 1e-3)
    assert abs(rl - 5.18) < 0.01 and abs(rl - 5) / 5 < 0.05


def test_q2b_2008_08_iout_pitagorica_y_rl():
    """Iout = sqrt(Ix^2 + Iy^2); Ix = Iy = 1 mA: Iout = 1,414 mA; I3 = (Iout - Iy)/2, I4 = (Iout + Iy)/2; lazo Ix^2/4 = I3 I4;
    RL = VT/(I3 + I4) = 18,3 ohm (impreso 18)."""
    ix = iy = 1.0
    iout = math.hypot(ix, iy)
    i3, i4 = (iout - iy) / 2, (iout + iy) / 2
    assert abs(ix ** 2 / 4 - i3 * i4) < 1e-12
    assert abs(i3 + i4 - iout) < 1e-12
    assert abs(VT / (iout * 1e-3) - 18.3) < 0.1


def test_q2b_2009_valor_absoluto_y_rl():
    """Iout^2 = Iin^2 -> Iout = |Iin| (restriccion impresa -Io <= Iin <= Io); con Io = 4, Iin = 2 mA: I2 = (Io + Iin)/2 = 3 mA y RL = VT/I2 = 8,63 ohm (impreso 8,6)."""
    io, iin = 4.0, 2.0
    i1, i2 = (io - iin) / 2, (io + iin) / 2
    i5, i7 = (io - iin) / 2, (io + iin) / 2                                # con Iout = Iin
    assert abs(i1 * i2 - i5 * i7) < 1e-12                                   # lazo impreso I1 I2 = I5 I7
    assert abs(VT / (i2 * 1e-3) - 8.6) < 0.05
    # simetria: Iin -> -Iin intercambia I1 e I2 y la salida sigue siendo |Iin|
    j1, j2 = (io + iin) / 2, (io - iin) / 2
    assert j1 * j2 == i1 * i2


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


def test_q3_2007_integrador_ideal_por_realimentacion_de_iout():
    """Anadir Ip/Iz de Iout a la entrada: (Iin + (Ip/Iz) Iout) Iz = Ip Iout + C UT Iout' -> Iout = (Iz/(C UT)) integral(Iin)."""
    s, iz, ip, cu = sp.symbols("s Iz Ip CU", positive=True)
    iin, iout = sp.symbols("Iin Iout")
    sol = sp.solve(sp.Eq((iin + ip / iz * iout) * iz, ip * iout + s * cu * iout), iout)[0] / iin
    assert sp.simplify(sol - iz / (s * cu)) == 0


def test_q3_2008_01_integrador_ideal_polo_en_el_origen():
    """Io Iin = -C UT Iout' -> H = -Io/(s C UT): polo en el origen (impreso). Con Io = 2, CUT = 4: H = -0,5/s."""
    s, io, cu = sp.symbols("s Io CU", positive=True)
    iin, iout = sp.symbols("Iin Iout")
    sol = sp.solve(sp.Eq(io * iin, -s * cu * iout), iout)[0] / iin
    assert sp.simplify(sol + io / (s * cu)) == 0
    h = make_tf([F(-1, 2)], [F(1), F(0)])                                   # -0,5 / s
    assert abs(float(h.evaluate(D(2)).re) + 0.25) < 1e-12
    assert [float(p.re) for p in tf_to_zpk(h).poles] == pytest.approx([0.0], abs=1e-9)


def test_q3_2008_01_integrador_con_perdidas_sin_el_termino_io_iout():
    """Quitando Io Iout del lado izquierdo: Io Iin = Io' Iout... = CU Iout' + Io Iout: H = 1/(1 + s C UT/Io): polo en -Io/(C UT)."""
    s, io, cu = sp.symbols("s Io CU", positive=True)
    iin, iout = sp.symbols("Iin Iout")
    sol = sp.solve(sp.Eq(iin, iout + s * cu / io * iout), iout)[0] / iin
    assert sp.simplify(sol - 1 / (1 + s * cu / io)) == 0


def test_q3_2009_integrador_con_perdidas_y_polarizacion():
    """(Iin + Ibias) Io = Iout (Io + C UT Iout'/Iout) -> Iin + Ibias = Iout + (C UT/Io) Iout': H = 1/(1 + s C UT/Io) para la parte de senal."""
    s, io, cu, ib = sp.symbols("s Io CU Ibias", positive=True)
    iin, iout = sp.symbols("Iin Iout")
    sol = sp.solve(sp.Eq(iin + ib, iout + s * cu / io * iout), iout)[0]
    assert sp.simplify(sp.diff(sol, iin) - 1 / (1 + s * cu / io)) == 0
    h = make_tf([F(1)], [F(1, 2), F(1)])                                    # Io = 2, CUT = 1 -> tau = 1/2
    assert float(h.evaluate(D(0)).re) == pytest.approx(1.0)
    assert [float(p.re) for p in tf_to_zpk(h).poles] == pytest.approx([-2.0])
