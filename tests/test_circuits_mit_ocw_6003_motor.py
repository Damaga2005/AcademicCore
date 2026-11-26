# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 (otono 2011), problemas con circuito/lazo: el MOTOR resuelve y se compara con la solucion oficial (regla 11).

Esperados: cifras y formulas impresas en ``*_sol07.pdf`` (HW7 P3) y ``*_sol04.pdf`` (HW4 P6), tal como las transcribio
``test_circuits_mit_ocw_6003.py``. CONTRASTADO el 2026-11-15 con el texto de sol07 (K = 8, T = 3,63 ms y 36,3 ms, w = sqrt(3)/RC) y sol04 (vo = vi/2, H(s) = 1/(1 + sL/R + s^2 LC)): coinciden. Ningun esperado sale del motor.
La respuesta de HW4 P6(c)-(e) es una formula H(s) impresa: su respuesta al escalon se obtiene con SymPy (independiente del
motor) a partir de esa formula.

El resto de 6.003 (HW1, HW3, HW5, HW6 P2/P5, HW8, HW11, HW12, quizzes y finales) es senales y sistemas abstractos
(convoluciones, series, transformada Z de expresiones): el motor de circuitos no tiene entrada para ellos y consta como NO SOPORTADO.
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.control.pid import ultimate_gain_routh
from academic_core.domain.circuits.control.tf import feedback, make_tf, tf_to_zpk
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "HW7 P3(a)": ("K = 8; T = 3,63 ms (RC = 1 ms) y 36,3 ms (RC = 10 ms)", "motor: ultimate_gain_routh"),
    "HW7 P3(b)": ("polos a lazo cerrado en el eje jw con K = 8, w = sqrt(3)/RC", "motor: feedback + tf_to_zpk"),
    "HW4 P6(a)(b)": ("vo = vi R2R3/(R1R2+R1R3+R2R3); vo = vi/2", "motor: resolver_dc"),
    "HW4 P6(c)(d)(e)": ("H(s) = 1/(1 + sL/R + s^2 LC)", "motor: resolver_laplace"),
    "HW9 P5": ("filtrado RC de onda cuadrada: asimetria, sobreimpulso", "NO SOPORTADO: respuestas graficas/cualitativas sobre series de Fourier"),
    "HW4 P4": ("teoremas de valor inicial/final", "NO SOPORTADO: Laplace puro, sin circuito"),
    "resto de HW, quizzes, finales": ("senales y sistemas abstractos", "NO SOPORTADO: fuera del motor de circuitos"),
}


def _planta(rc: F, k: F = F(1)):
    return make_tf([k], [rc ** 3, 3 * rc ** 2, 3 * rc, F(1)])


@pytest.mark.parametrize("rc,periodo_impreso", [(F(1, 1000), 3.63e-3), (F(1, 100), 36.3e-3)])
def test_hw7_p3a_el_motor_da_ganancia_critica_y_periodo(rc, periodo_impreso):
    u = ultimate_gain_routh(_planta(rc))
    assert F(u.ku) == 8                                                         # oficial: K = 8
    assert float(u.period_u) == pytest.approx(periodo_impreso, rel=2e-3)        # oficial redondeado a 3 cifras


@pytest.mark.parametrize("rc", [F(1, 1000), F(1, 100)])
def test_hw7_p3b_polos_del_lazo_cerrado_en_el_eje_jw(rc):
    z = tf_to_zpk(feedback(_planta(rc, F(8))))
    oscilantes = [p for p in z.poles if abs(float(p.im)) > 1e-6]
    assert len(oscilantes) == 2
    for p in oscilantes:
        assert abs(float(p.re)) < 1e-9 / float(rc)                              # sobre el eje jw
        assert abs(float(p.im)) == pytest.approx(math.sqrt(3) / float(rc), rel=1e-9)   # oficial: w = sqrt(3)/RC


def _comp(c, ref, t, x, pins):
    c.add(Component(ref, t, q(x), pins))


@pytest.mark.parametrize("r1,r2,r3", [(4, 12, 6), (3, 7, 11)])
def test_hw4_p6_ab_divisor_con_el_motor(r1, r2, r3):
    c = Circuit("div")
    _comp(c, "V1", "V", "10 V", {"+": "a", "-": "0"})
    _comp(c, "R1", "R", f"{r1} ohm", {"1": "a", "2": "o"})
    _comp(c, "R2", "R", f"{r2} ohm", {"1": "o", "2": "0"})
    _comp(c, "R3", "R", f"{r3} ohm", {"1": "o", "2": "0"})
    inf = resolver_dc(c)
    assert inf.sello.ok
    oficial = 10 * (r2 * r3) / (r1 * r2 + r1 * r3 + r2 * r3)                    # formula impresa
    assert float(inf.solucion.tensiones["o"]) == pytest.approx(oficial, abs=1e-9)
    if (r1, r2, r3) == (4, 12, 6):
        assert float(inf.solucion.tensiones["o"]) == pytest.approx(5.0, abs=1e-9)   # oficial: vo = vi/2


def test_hw4_p6_cde_rlc_con_el_motor_contra_la_h_impresa():
    sp = pytest.importorskip("sympy")
    c = Circuit("rlc")
    _comp(c, "V1", "V", "1 V", {"+": "a", "-": "0"})
    _comp(c, "L1", "L", "1 H", {"1": "a", "2": "n"})
    _comp(c, "R1", "R", "1 ohm", {"1": "n", "2": "0"})
    _comp(c, "C1", "C", "1 F", {"1": "n", "2": "0"})
    inf = LC.resolver_laplace(c, "n", {"C1": F(0), "L1": F(0)})
    s, t = sp.symbols("s t", positive=True)
    h = 1 / (1 + s * sp.Rational(1) + s ** 2 * sp.Rational(1))                  # oficial: H = 1/(1 + sL/R + s^2 LC)
    esc = sp.inverse_laplace_transform(h / s, s, t)
    for tv in (F(1, 2), F(2), F(5)):
        assert float(inf.evalua(tv)) == pytest.approx(float(esc.subs(t, sp.Rational(tv))), abs=1e-9)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert len(CATALOGO) == len(ok) + len(ns) and (len(ok), len(ns)) == (4, 3)
