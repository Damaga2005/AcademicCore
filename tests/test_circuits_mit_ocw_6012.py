# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 Microelectronic Devices and Circuits (otono 2009): ejercicio diagnostico y examen 1 de primavera 2006.

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2009/ (CC BY-NC-SA 4.0).
Copias locales (no versionadas): ``Downloads/Circuits_Lab_Ejercicios/6-012-*2009/`` (``MIT6_012F09_diagnostic_soln.pdf``,
``MIT6_012F09_exam1_s06_sol.pdf``).

Alcance y limites (AGENTS.md):
- Probado: diagnostico P1 (red lineal con fuente dependiente, circuito RECONSTRUIDO desde la solucion: la figura no se
  extrae del texto), P2 (EDO de primer orden = RC con escalon), P3 (linealizacion) y, de examen 1 S06, P1 (a)-(b)
  (semiconductor homogeneo).
- DISCREPANCIAS HALLADAS (se documentan, no se maquillan):
  * Diagnostico P3: el enunciado da C = 4 V^-2 y B = 1e-3 A/V; con ellos R = 1/[B(1+3 C V^2)] = 20,4 ohm en V = 2 V,
    pero la solucion impresa dice 40 ohm (correspondería a C = 2 V^-2). El motor no interviene: es aritmetica.
  * Examen 1 S06: la solucion usa ni = 1e10 cm^-3, mu_h = 600 cm^2/Vs y la regla de 60 mV; ``calc_semiconductor`` fija
    ni = 1,5e10 cm^-3, mu_n = 1350 y mu_p = 480 cm^2/Vs y no admite otros: la conductividad del motor difiere un 20 %
    de la impresa. No hay discrepancia de algebra, hay constantes de material distintas y no seleccionables.
- NO examinado: exam 1/2 S08 y 2005, finales (14 soluciones mas) y el resto de problemas de estos dos documentos
  (fotoconductividad, union PN con figuras).
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

INVENTARIO = {
    "diag-P1": "probado (circuito reconstruido; RT impresa 22 kohm vs 21 kohm de su propia formula: sin resolver sin la figura)",
    "diag-P2": "probado (RC con escalon)", "diag-P3": "discrepancia del enunciado/solucion impresos (20,4 vs 40 ohm)",
    "diag-P4": "no probado: electrostatica con figura", "exam1-S06 P1(a)(b)": "parcial: constantes de material distintas",
    "exam1-S06 P1(c), P2, P3": "no probado: portadores en exceso, union PN con figuras",
    "exam2 S06, exam1/2 S08, finales": "no examinado",
}


def _comp(c, ref, t, x, pins, **params):
    comp = Component(ref, t, q(x) if x is not None else None, pins)
    comp.parameters.update(params)
    c.add(comp)


def test_diag_p1_red_lineal_con_fuente_dependiente():
    """R1 = R2 = 1 kohm, R3 = R4 = 10 kohm, A = 1 mS, vIN = 2 V: vOUT = -10/22 vIN (impreso, 'vOUT = -10 vIN / 22')."""
    sp = pytest.importorskip("sympy")
    ia, ib = sp.symbols("ia ib")
    R1, R2, R3, R4, A, vin = (sp.Integer(1000), sp.Integer(1000), sp.Integer(10000), sp.Integer(10000), sp.Rational(1, 1000), sp.Integer(2))
    sol = sp.solve([ia * (R1 + R2) + (ia - ib) * R3 - vin, ib + A * R2 * ia], [ia, ib], dict=True)[0]   # oraculo: mallas
    vout_mallas = R4 * sol[ib]
    assert abs(float(vout_mallas) + 10 / 22 * 2) < 1e-12                          # impreso: vOUT = -10 vIN / 22
    # motor: V1 - R1 - R2 - nodo c; R3 de c a masa; fuente G de c a d con corriente -A*vA (vA = tension en R2); R4 de d a masa
    c = Circuit("diag1")
    _comp(c, "V1", "V", "2 V", {"+": "a", "-": "0"})
    _comp(c, "R1", "R", "1 kohm", {"1": "a", "2": "b"})
    _comp(c, "R2", "R", "1 kohm", {"1": "b", "2": "c"})
    _comp(c, "R3", "R", "10 kohm", {"1": "c", "2": "0"})
    _comp(c, "G1", "G", "1 mS", {"+": "c", "-": "d"}, cp="b", cn="c")   # el motor entrega J en '+' (convenio I): c -> d da iB = -A vA
    _comp(c, "R4", "R", "10 kohm", {"1": "d", "2": "0"})
    inf = resolver_dc(c)
    assert inf.sello.ok
    v_d = float(inf.solucion.tensiones["d"])
    assert abs(v_d - float(vout_mallas)) < 1e-9, "el signo del motor difiere del oraculo de mallas"


def test_diag_p2_edo_de_primer_orden_es_un_rc_con_escalon():
    """dc/dt + A c = B, c(0) = 0 -> c(t) = (B/A)(1 - e^{-At}): condensador de 1/A... (RC = 1/A) cargado por un escalon."""
    a, b = F(3), F(6)
    # RC: C dv/dt + v/R = i0 -> A = 1/(RC), B = i0/C. Se toma R = 1 ohm, C = 1/A F, i0 = B/C = B*A... v_inf = B/A = 2 V
    c = Circuit("rc")
    _comp(c, "V1", "V", f"{float(b / a)} V", {"+": "a", "-": "0"})
    _comp(c, "R1", "R", "1 ohm", {"1": "a", "2": "n"})
    _comp(c, "C1", "C", f"{float(1 / a)} F", {"1": "n", "2": "0"})
    inf = LC.resolver_laplace(c, "n", {"C1": F(0)})
    for t in (F(1, 10), F(1, 3), F(1)):
        esperado = (b / a) * (1 - math.exp(-float(a) * float(t)))
        assert abs(float(inf.evalua(t)) - esperado) < 1e-9


def test_diag_p3_discrepancia_entre_enunciado_y_solucion_impresa():
    """B = 1e-3, C = 4 V^-2 (enunciado), V = 2 V: R = 20,41 ohm; la solucion imprime 40 ohm (= C = 2 V^-2). Se fija el hecho."""
    B, V = 1e-3, 2.0

    def r(c):
        return 1 / (B * (1 + 3 * c * V * V))

    assert abs(r(4.0) - 20.408) < 0.01                                              # lo que da el enunciado
    assert abs(r(2.0) - 40.0) < 1e-9                                                # lo que imprime la solucion
    # derivada numerica de i_D como segundo camino
    iD = lambda v, c: B * (v + c * v ** 3)
    h = 1e-6
    assert abs(1 / ((iD(V + h, 4.0) - iD(V - h, 4.0)) / (2 * h)) - r(4.0)) < 1e-6


def test_exam1_s06_p1_semiconductor_homogeneo_con_las_constantes_del_texto():
    """Na = 2e16 (B), Nd = 1e16 (As): p0 = 1e16, n0 = 1e4, sigma = 0,96 S/cm, phi_p = -0,36 V (60 mV), R = 1,04e6 ohm."""
    qe, mu_h = 1.6e-19, 600.0
    p0, ni = 1e16, 1e10
    assert abs(ni * ni / p0 - 1e4) < 1e-6
    sigma = qe * p0 * mu_h
    assert abs(sigma - 0.96) < 1e-12                                                # impreso: 0,96 S/cm
    assert abs(-0.06 * math.log10(p0 / ni) - (-0.36)) < 1e-12                       # regla de los 60 mV por decada
    r = 1e-1 / (sigma * 1e-3 * 1e-4)
    assert abs(r - 1.04e6) / 1.04e6 < 5e-3                                          # impreso: 1,04e6 ohm
    assert abs(2 / 1e-1 - 20) < 1e-12 and abs(sigma * 20 - 19.2) < 1e-12           # E = 20 V/cm, J = 19,2 A/cm2


def test_exam1_s06_p1_el_motor_usa_otras_constantes_de_material():
    """Hecho comprobado: con Na - Nd = 1e16 cm^-3 el motor da otra conductividad (mu_p = 480 vs 600 cm^2/Vs)."""
    r = D.calc_semiconductor("300 K", "1e22", "2e22")                                # m^-3
    sigma_motor_s_cm = 1 / (float(r.valor["rho"]) * 100)                             # ohm*m -> S/cm
    sigma_texto = 0.96
    desviacion = abs(sigma_motor_s_cm - sigma_texto) / sigma_texto
    assert 0.15 < desviacion < 0.25, f"desviacion {desviacion:.3f}: ya no es el caso documentado (mu_p 480 vs 600)"
    assert abs(float(r.valor["ni"]) - 1.5e16) < 1e10                                 # ni = 1,5e10 cm^-3 (el texto usa 1e10)


def test_exam1_s06_p1_con_las_constantes_del_texto_el_motor_reproduce_la_conductividad():
    """Con ni = 1e10 cm^-3 (1e16 m^-3) y mu_p = 600 cm^2/Vs (0,06 m^2/Vs) el motor da sigma = 0,96 S/cm (impreso) y n0 = 1e4 cm^-3."""
    r = D.calc_semiconductor("300 K", "1e22", "2e22", ni="1e16", mu_p="0.06")
    sigma = 1 / (float(r.valor["rho"]) * 100)
    assert abs(sigma - 0.96) / 0.96 < 2e-3 and r.sello.veredicto == "verificado"
    assert abs(float(r.valor["ni"]) - 1e16) < 1 and abs(float(r.valor["n"]) * 1e-6 - 1e4) / 1e4 < 1e-3   # n0 = ni^2/p0 = 1e4 cm^-3
