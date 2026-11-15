# SPDX-License-Identifier: MIT
"""MIT OCW 6.013 Electromagnetics and Applications (primavera 2009, Staelin): lineas de transmision, Smith y adaptacion.

Fuente: https://ocw.mit.edu/courses/6-013-electromagnetics-and-applications-spring-2009/ (CC BY-NC-SA 4.0).
Copias locales (no versionadas): ``Downloads/Circuits_Lab_Ejercicios/6-013-*`` (``MIT6_013S09_pset07.pdf`` y ``..._sol_pset07.pdf``).

Alcance y limites (AGENTS.md):
- Solo PS7.1 (b)(c) y PS7.2 (a): lineas TEM sin perdidas, ROE, impedancia de carga a partir de un minimo de tension,
  adaptacion con condensador/stub en derivacion. Los datos salen del enunciado y de la solucion impresa.
- NO se prueba: PS7.1 (a) (medidas de una figura), PS7.2 (b) en serie, PS7.3 (Thevenin de lineas con figura),
  el resto de PS 1-12 (ondas planas, campos, antenas: fuera del motor de circuitos) ni los quizzes/examen.
- Oraculo propio: aritmetica compleja de ``cmath`` y la ecuacion de la linea; el motor es ``rf.lines/smith/matching``.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.math.decimal_complex import DecimalComplex as DC
from academic_core.domain.circuits.rf import lines as L
from academic_core.domain.circuits.rf import matching as M
from academic_core.domain.circuits.rf import smith as S

INVENTARIO = {
    "PS7.1(a)": "no probado: lectura de figura", "PS7.1(b)": "probado (carga desde VSWR y minimo a lambda/8)",
    "PS7.1(c)": "probado (condensador en derivacion)", "PS7.2(a)": "probado (ZA = 900 ohm)",
    "PS7.2(b)": "parcial: solo stub en derivacion con el motor; serie no probado",
    "PS7.3": "no probado: Thevenin de lineas con figuras", "PS1-PS6, PS8-PS12, quizzes, examen": "no examinado en este fichero",
}

PI = D("3.14159265358979323846264338327950288")


def _z(re, im=0):
    return DC(D(str(re)), D(str(im)))


def _c(z: DC) -> complex:
    return complex(float(z.re), float(z.im))


def test_ps7_1_b_carga_desde_roe_2_con_minimo_a_lambda_octavos():
    """VSWR = 2; en z = -lambda/8 hay un minimo de tension (z_N = 1/2). Impreso: ZL = Z0 (0,8 - 0,6j)."""
    roe = 2
    gamma_min = -(roe - 1) / (roe + 1)                                         # |G| = 1/3, negativo en el minimo
    g_load = gamma_min * cmath.exp(+2j * (2 * math.pi) * (1 / 8))              # girar hacia la carga: G(z) = GL e^{-2jkz}, z=-L/8
    zn = (1 + g_load) / (1 - g_load)
    assert abs(zn - (0.8 - 0.6j)) < 1e-12
    # el motor: de ZL impresa al minimo, rotando lambda/8 hacia el generador
    z0 = _z(50)
    gl = S.z_to_gamma_full(_z(40, -30), z0)
    gmin = S.rotate_along_line(gl, DC(D(0), 2 * PI / D(1)), D("0.125"))      # lambda = 1 m
    zmin = _c(S.gamma_to_z_full(gmin, z0)) / 50
    assert abs(zmin - 0.5) < 1e-12


def test_ps7_1_c_condensador_en_derivacion_en_la_primera_posicion():
    """ZL = Z0 (0,8 - 0,6j): se adapta en z = -0,22296 lambda con C = 0,7071/(w Z0) (impreso 0,22296 y 0,7071)."""
    z0 = D(50)
    zl = _z(40, -30)
    beta = 2 * PI                                                              # lambda = 1 m
    sols = M.single_stub_shunt_match(zl, z0, beta)
    distancias = sorted({round(float(s.tap_distance), 5) for s in sols})
    assert distancias == [0.02704, 0.22296]                                     # impreso: 0,02704 y 0,22296
    # con condensador: Y_N(z) = 1 + j b, b = -0,7071 en la posicion elegida (oraculo cmath)
    d = 0.22296
    t = math.tan(2 * math.pi * d)
    zn = (0.8 - 0.6j)
    yn = 1 / ((zn + 1j * t) / (1 + 1j * zn * t))                              # impedancia de entrada a la distancia d
    assert abs(yn.real - 1) < 5e-5
    assert abs(yn.imag + 0.7071) < 5e-4                                         # impreso: 1 - j0,7071
    # el motor (via la linea de entrada): Zin(d) de la carga
    linea = L.LineZGamma(DC(z0, D(0)), L.PropagationConstant(D(0), beta), D("0.22295663800765181754"))
    zin = _c(L.input_impedance(linea, L.load_impedance(zl)).require_finite()) / 50
    assert abs(1 / zin - yn) < 1e-4


@pytest.mark.parametrize("roe", [3])
def test_ps7_2_a_impedancia_de_antena_roe_3_y_maximo_de_corriente_a_un_metro(roe):
    """Z0 = 300 ohm, ROE = 3, lamparas cada 2 m (lambda = 4 m), maximo de corriente a 1 m = lambda/4: ZA = 900 ohm (impreso)."""
    gmod = (roe - 1) / (roe + 1)
    assert abs(gmod - 0.5) < 1e-15
    zl = 900.0
    # en el maximo de corriente (lambda/4 de la carga) la impedancia es Z0^2/ZL = 100 ohm = Z0/ROE (minimo de tension)
    linea = L.LineZGamma(DC(D(300), D(0)), L.PropagationConstant(D(0), 2 * PI / D(4)), D(1))
    zin = _c(L.input_impedance(linea, L.load_impedance(_z(900))).require_finite())
    assert abs(zin - 100) < 1e-9
    assert abs(300 / roe - zin.real) < 1e-9
    # ROE desde la carga: |G| = |(ZL - Z0)/(ZL + Z0)| = 1/2 -> ROE = 3
    g = (zl - 300) / (zl + 300)
    assert abs((1 + abs(g)) / (1 - abs(g)) - roe) < 1e-12
    r = L.reflection_coefficient(L.load_impedance(_z(900)), DC(D(300), D(0))).require_finite()
    assert abs(_c(r) - 0.5) < 1e-12


# ---------------- PS6 (ampliacion): lineas con escalon, cargas resistiva, capacitiva y diodo ----------------
def test_ps6_1_a_ancho_de_la_linea_de_placas_paralelas_de_50_ohm():
    """d = 1 um, mu = mu0, eps = 4 eps0: eta = 188,5 ohm; Z0 = eta d/W = 50 ohm -> W = 3,77 um (impreso)."""
    mu0, eps0 = 4e-7 * math.pi, 8.8541878128e-12
    eta = math.sqrt(mu0 / (4 * eps0))
    assert abs(eta - 188.5) < 0.2                                           # la solucion redondea eta0 a 377 ohm
    assert abs(eta * 1e-6 / 50 * 1e6 - 3.77) < 0.01


def test_ps6_2_a_carga_de_300_ohm_reflexion_y_tension_estacionaria():
    """Z0 = 100, fuente 2 V adaptada, carga 300: GL = 1/2; v+ = 1 V; a t = 3 tau/2 la onda reflejada cubre 15 cm y V = 1,5 V (impreso)."""
    gl = L.reflection_coefficient(L.load_impedance(_z(300)), DC(D(100), D(0))).require_finite()
    assert abs(_c(gl) - 0.5) < 1e-12
    vplus = 2 / 2
    assert abs(vplus * (1 + _c(gl)) - 1.5) < 1e-12                              # tension final sobre la linea
    # estacionario por el divisor 2 V / (100 + 300) x 300 = 1,5 V
    assert abs(2 * 300 / (100 + 300) - 1.5) < 1e-12
    # a t = 1,5 ns y c = 3e8: el frente reflejado ha recorrido (t - tau) c = 0,15 m desde la carga
    tau = 0.3 / 3e8
    assert abs((1.5e-9 - tau) * 3e8 - 0.15) < 1e-12


def test_ps6_2_b_carga_capacitiva_sigue_vc_igual_2vplus_por_uno_menos_exponencial():
    """C = 2 pF, Z0 = 100: vc(t) = 2 v+ (1 - e^{-t/(Z0 C)}) con tau = 200 ps. Motor: Thevenin 2 V + 100 ohm + 2 pF."""
    from fractions import Fraction as F
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("tev")
    c.add(Component("V1", "V", q("2 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "a", "2": "n"}))
    c.add(Component("C1", "C", q("2 pF"), {"1": "n", "2": "0"}))
    inf = LC.resolver_laplace(c, "n", {"C1": F(0)})
    for t_ps in (50, 200, 500, 1000):
        t = F(t_ps, 10 ** 12)
        esperado = 2 * (1 - math.exp(-t_ps / 200))
        assert abs(float(inf.evalua(t)) - esperado) < 1e-9


def test_ps6_2_c_diodo_en_inversa_con_bateria_de_1_v_corriente_y_tension_estacionarias():
    """Se dispara en la primera reflexion (v+ = 1 V): GL = -1 efectiva; estacionario V = 1 V, I = (2 - 1)/100 = 10 mA (impreso)."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("diodo")
    c.add(Component("V1", "V", q("2 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "a", "2": "n"}))
    c.add(Component("V2", "V", q("1 V"), {"+": "n", "-": "0"}))                 # el diodo conduciendo = su bateria de 1 V
    inf = resolver_dc(c)
    assert abs(float(inf.solucion.tensiones["n"]) - 1.0) < 1e-12
    assert abs((2 - float(inf.solucion.tensiones["n"])) / 100 - 0.01) < 1e-12


# ---------------- Examen (S09) P4 y Quiz 2 P4: linea con carga RC en serie y ROE ----------------
def _zin_motor(z0, beta, d, zl):
    linea = L.LineZGamma(DC(D(z0), D(0)), L.PropagationConstant(D(0), beta), D(str(d)))
    return _c(L.input_impedance(linea, L.load_impedance(zl)).require_finite())


def test_examen_p4_a_b_carga_r_mas_c_en_serie_potencia_reflejada_y_distancia_al_maximo_de_corriente():
    """Z0 = 100, R = 100, C = 1e-10/(2 pi) F (el '2 pi' se pierde en el texto: Zn = 1 - j es lo impreso), f = 100 MHz, lambda = 3 m.
    Impreso: Gamma = -j/(2-j), F = |G|^2 = 1/5; Dmin = lambda/8 + phi/720 con phi = 26,57 deg (tg phi = 1/2)."""
    c0, f, z0 = 3e8, 1e8, 100.0
    cap = 1e-10 / (2 * math.pi)
    zl = 100 + 1 / (1j * 2 * math.pi * f * cap)
    assert abs(zl - (100 - 100j)) < 1e-9 * 100
    g = (zl - z0) / (zl + z0)
    assert abs(g - (-1j) / (2 - 1j)) < 1e-12 and abs(abs(g) ** 2 - 1 / 5) < 1e-12
    lam = c0 / f
    phi = math.degrees(math.atan(1 / 2))
    dmin = lam * (1 / 8 + phi / 720)                                               # impreso
    # oraculo: Gamma(d) = G e^{-2 j beta d} real y negativa (tension minima = corriente maxima)
    gd = g * cmath.exp(-2j * (2 * math.pi / lam) * dmin)
    assert abs(gd.imag) < 1e-12 and gd.real < 0 and abs(abs(gd) - 1 / math.sqrt(5)) < 1e-12
    # motor: Zin en dmin es real y vale Z0 (1-|G|)/(1+|G|)
    zin = _zin_motor(100, 2 * PI / D(3), dmin, _z(100, -100))
    assert abs(zin.imag) < 1e-9 and abs(zin.real - z0 * (1 - abs(g)) / (1 + abs(g))) < 1e-9


def test_examen_p4_c_adaptacion_con_condensador_serie_a_lambda_cuartos_mas_phi_120():
    """Impreso: D = lambda/4 + phi/120 (m), Cm = 1e-10/(2 pi): en ese punto Zn = 1 + j y el condensador en serie (-j) adapta."""
    lam, z0 = 3.0, 100.0
    phi = math.degrees(math.atan(1 / 2))
    d = lam / 4 + phi / 120
    zin = _zin_motor(100, 2 * PI / D(3), d, _z(100, -100))
    assert abs(zin - (100 + 100j)) < 1e-6                                          # Zn = 1 + j
    xc = 1 / (2 * math.pi * 1e8 * (1e-10 / (2 * math.pi)))                         # 100 ohm
    assert abs(xc - 100) < 1e-9
    assert abs((zin - 1j * xc) - z0) < 1e-6                                        # tras el condensador: 100 ohm = Z0


def test_quiz2_p4_inductancia_por_metro_y_minimo_de_tension_con_roe_3():
    """Z0 = 100 ohm, c = 3e8: L' = Z0/c = 3,33e-7 H/m; ROE 3: |G| = 1/2, F = 1/4; en el minimo Z = Z0/3 = 33,3 ohm (impreso)."""
    assert abs(100 / 3e8 - 3.33e-7) < 1e-9
    roe = 3
    g = (roe - 1) / (roe + 1)
    assert g == 0.5 and g ** 2 == 0.25
    # carga con minimo de tension en la carga: Zl = Z0/ROE, el motor da |G| = 1/2 y G negativo real
    gam = L.reflection_coefficient(L.load_impedance(_z("33.3333333333333333333333333")), DC(D(100), D(0))).require_finite()
    assert abs(_c(gam) - (-0.5)) < 1e-12
    assert abs(100 * (1 - g) / (1 + g) - 100 / 3) < 1e-12
