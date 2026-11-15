# SPDX-License-Identifier: MIT
"""MIT OCW 6.003 Signals and Systems (otono 2011): problema circuital de HW7 (oscilador de tres etapas RC, Hewlett-Packard).

Fuente: https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/ (CC BY-NC-SA 4.0).
Copia local (no versionada): ``Downloads/Circuits_Lab_Ejercicios/6-003-*/*_MIT6_003F11_sol07.pdf``.

Alcance y limites (AGENTS.md):
- Probado: HW7 problema 3 (a)(b): ganancia critica K = 8, frecuencia y periodo de oscilacion, polos en el eje jw.
- Probado tambien: HW4 P6 (divisor resistivo y RLC, metodo de la impedancia) y HW9 P5 (RC con onda cuadrada, serie de Fourier).
- NO probado: el resto de HW1-HW14, quizzes y finales (25 soluciones con texto): transformadas, convoluciones, series y
  sistemas abstractos. Revisadas con grep (circuit/RC/RLC/ohm): solo sol04, sol07 y sol09 contienen circuitos. HW4 P4
  (teoremas de valor inicial/final) es Laplace puro, sin motor de circuitos: no codificado.
- Oraculo propio: raices de ``numpy.roots`` del polinomio caracteristico (1 + sRC)^3 + K; el motor es
  ``control.pid.ultimate_gain_routh``.
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction as F

import numpy as np
import pytest

from academic_core.domain.circuits.control.pid import ultimate_gain_routh
from academic_core.domain.circuits.control.tf import make_tf

INVENTARIO = {
    "HW7-P3(a)": "probado (K=8, T=3,63 ms)", "HW7-P3(b)": "probado (R x10 -> T x10, K igual)",
    "HW4-P6": "probado", "HW9-P5": "probado (Fourier vs exacta vs motor)", "HW4-P4": "no probado: Laplace puro",
    "resto de HW, quizzes y finales": "no probado: señales abstractas",
}


def _planta(rc: F):
    return make_tf([F(1)], [rc ** 3, 3 * rc ** 2, 3 * rc, F(1)])


@pytest.mark.parametrize("rc,periodo_impreso", [(F(1, 1000), 3.63e-3), (F(1, 100), 36.3e-3)])
def test_hw7_p3_ganancia_critica_y_periodo_de_oscilacion(rc, periodo_impreso):
    u = ultimate_gain_routh(_planta(rc))
    assert F(u.ku) == 8                                                         # impreso: K = 8 (no depende de R)
    assert abs(float(u.period_u) - periodo_impreso) / periodo_impreso < 2e-3    # impreso: 3,63 ms y 36,3 ms
    assert abs(float(u.period_u) - 2 * math.pi * float(rc) / math.sqrt(3)) < 1e-12 * float(rc)   # T = 2 pi RC / sqrt(3)
    assert abs(float(u.omega_u) - math.sqrt(3) / float(rc)) < 1e-6


@pytest.mark.parametrize("rc", [1e-3, 1e-2])
def test_hw7_p3_los_polos_a_lazo_cerrado_cruzan_el_eje_jw_en_k_8(rc):
    """Oraculo numpy: polos de (1 + sRC)^3 + K. K<8 estable, K=8 en el eje imaginario, K>8 inestable."""
    def polos(k):
        a = rc
        return np.roots([a ** 3, 3 * a ** 2, 3 * a, 1 + k])

    assert max(p.real for p in polos(7.9)) < 0
    p8 = polos(8.0)
    assert max(p.real for p in p8) == pytest.approx(0, abs=1e-6 / rc * 1e-3)
    assert any(abs(abs(p.imag) - math.sqrt(3) / rc) < 1e-3 / rc for p in p8)
    assert max(p.real for p in polos(8.1)) > 0


# ---------------- HW4 P6 (metodo de la impedancia): divisores y RLC ----------------
def _comp(c, ref, t, x, pins):
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c.add(Component(ref, t, q(x), pins))


def test_hw4_p6_a_b_divisor_resistivo_vo_es_la_mitad_y_formula_general():
    from academic_core.domain.circuits.circuit import Circuit
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    for r1, r2, r3 in ((4, 12, 6), (3, 7, 11)):
        c = Circuit("div")
        _comp(c, "V1", "V", "10 V", {"+": "a", "-": "0"})
        _comp(c, "R1", "R", f"{r1} ohm", {"1": "a", "2": "o"})
        _comp(c, "R2", "R", f"{r2} ohm", {"1": "o", "2": "0"})
        _comp(c, "R3", "R", f"{r3} ohm", {"1": "o", "2": "0"})
        inf = resolver_dc(c)
        assert inf.sello.ok
        esperado = 10 * (r2 * r3) / (r1 * r2 + r1 * r3 + r2 * r3)                # impreso: R2R3/(R1R2+R1R3+R2R3)
        assert abs(float(inf.solucion.tensiones["o"]) - esperado) < 1e-9
    assert abs(10 * 12 * 6 / (4 * 12 + 4 * 6 + 12 * 6) - 5) < 1e-12              # impreso: vo = vi/2


def test_hw4_p6_c_d_e_rlc_paralelo_con_serie_L_h_igual_1_sobre_1_mas_sL_R_mas_s2LC():
    """H(s) = 1/(1 + sL/R + s^2 LC). Motor: escalon en V1 con L, R||C; oraculo: respuesta al escalon con sympy."""
    sp = pytest.importorskip("sympy")
    from academic_core.domain.circuits.circuit import Circuit
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    L_, R_, C_ = F(1), F(1), F(1)                                                # H = 1/(s^2 + s + 1), subamortiguado
    c = Circuit("rlc")
    _comp(c, "V1", "V", "1 V", {"+": "a", "-": "0"})
    _comp(c, "L1", "L", "1 H", {"1": "a", "2": "n"})
    _comp(c, "R1", "R", "1 ohm", {"1": "n", "2": "0"})
    _comp(c, "C1", "C", "1 F", {"1": "n", "2": "0"})
    inf = LC.resolver_laplace(c, "n", {"C1": F(0), "L1": F(0)})
    s, t = sp.symbols("s t", positive=True)
    H = 1 / (1 + s * sp.Rational(L_ / R_) + s ** 2 * sp.Rational(L_ * C_))
    esc = sp.inverse_laplace_transform(H / s, s, t)
    for tv in (F(1, 2), F(2), F(5)):
        assert abs(float(inf.evalua(tv)) - float(esc.subs(t, sp.Rational(tv)))) < 1e-9


# ---------------- HW9 P5 (filtrado RC de una onda cuadrada de +-1/2, fundamental = 1/RC) ----------------
def _serie(n_terminos, modo):
    """vo(t) por Fourier: vi = sum_{k impar} (2/(k pi)) sin(k w0 t), w0 = pi/T = 1/RC (T = pi, RC = 1).
    modo: 'rc' (modulo y fase), 'mod' (solo modulo), 'fase' (solo fase)."""
    def vo(t):
        s = 0.0
        for k in range(1, 2 * n_terminos, 2):
            h = 1 / (1 + 1j * k)
            m = abs(h) if modo in ("rc", "mod") else 1.0
            ph = cmath.phase(h) if modo in ("rc", "fase") else 0.0
            s += 2 / (k * math.pi) * m * math.sin(k * t + ph)
        return s
    return vo


def test_hw9_p5_rc_serie_de_fourier_coincide_con_la_solucion_exacta_y_con_el_motor():
    """Oraculo 1: regimen permanente exacto vo(0+) = -A tanh(T/2RC) (A=1/2). Motor: carga del RC desde esa condicion
    inicial hasta T devuelve +A tanh(T/2RC) (periodicidad)."""
    from academic_core.domain.circuits.circuit import Circuit
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    T, a = math.pi, 0.5
    v0 = -a * math.tanh(T / 2)
    vo = _serie(4000, "rc")
    assert abs(vo(1e-9) - v0) < 2e-3                                               # la serie converge a la exacta (RC = 1)
    assert abs(vo(T - 1e-9) - (-v0)) < 2e-3
    for t in (0.5, 1.0, 2.0, 3.0):                                                 # mitad positiva: carga exponencial
        exacta = a - (a - v0) * math.exp(-t)
        assert abs(vo(t) - exacta) < 2e-3
    c = Circuit("rc")
    _comp(c, "V1", "V", "0.5 V", {"+": "a", "-": "0"})
    _comp(c, "R1", "R", "1 ohm", {"1": "a", "2": "n"})
    _comp(c, "C1", "C", "1 F", {"1": "n", "2": "0"})
    inf = LC.resolver_laplace(c, "n", {"C1": F(v0).limit_denominator(10 ** 12)})
    t = F(314159265358979, 10 ** 14)                                               # T = pi
    assert abs(float(inf.evalua(t)) - (-v0)) < 1e-9
    assert abs(float(inf.evalua(F(1))) - (a - (a - v0) * math.exp(-1))) < 1e-9


def test_hw9_p5_a_solo_modulo_elimina_la_asimetria_de_carga_y_descarga():
    """Impreso: 'the asymmetry ... is gone'. Con fase 0 la salida es simetrica respecto a T/2 (par); la de RC completo no."""
    T = math.pi
    mod, rc = _serie(2000, "mod"), _serie(2000, "rc")
    for tau in (0.3, 0.9, 1.4):
        assert abs(mod(T / 2 + tau) - mod(T / 2 - tau)) < 1e-9
    assert abs(rc(T / 2 + 0.9) - rc(T / 2 - 0.9)) > 0.05                           # el RC real si es asimetrico


def test_hw9_p5_b_solo_fase_produce_sobreimpulso_mayor_que_la_amplitud():
    """Impreso: 'substantial peak' al no atenuar los armonicos. Con 46 terminos el maximo supera con holgura a A = 1/2."""
    pico = max(_serie(46, "fase")(i * math.pi / 4000) for i in range(1, 8001))
    assert pico > 0.5 * 1.3, pico
    assert max(_serie(46, "rc")(i * math.pi / 4000) for i in range(1, 8001)) < 0.5   # el RC real nunca rebasa A
