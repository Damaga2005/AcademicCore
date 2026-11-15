# SPDX-License-Identifier: MIT
"""MIT OCW 6.003 (2009-2011): quizzes y examenes finales con solucion oficial, solo los apartados autonomos y legibles.

Fuente: https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/ (CC BY-NC-SA 4.0). PDF no versionados; huellas en
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md: S10q1, q1, q2, q3, F09q3, F09final, S10final.

Alcance y limites (AGENTS.md): senales y sistemas, no circuitos. Oraculo = SymPy/NumPy y, donde procede, el motor (``control.tf``).
- S10q1 P1 (diagrama de bloques: y''' + 4y' = x y h = (1 - cos 2t)/4 u(t); comprobado en la imagen de la pagina) y P2(a).
- q1 P1 (coeficientes), q2 P1 (h = e^{-|t|}), q3 P1 (Laplace de (1-2t)e^{-2t}u), F09q3 P1 (serie de Fourier con
  H = e^{s/4} - e^{-s/4}) y P2 (diseno CT con C, D), F09final P1(a) (respuesta a e^{-t}u), S10final P2 (polos).
- NO probado: todo lo que depende de figuras (diagramas polo-cero, formas de onda, respuestas en frecuencia graficas), p. ej.
  q1 P2, q3 P2-P4, F09q1, F09q2, S10q2, el resto de apartados de finales y las preguntas de seleccion o verdadero/falso.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import numpy as np
import pytest
import sympy as sp

from academic_core.domain.circuits.control.tf import make_tf, tf_to_zpk

INVENTARIO = {
    "S10q1 P1,P2a": "probado", "q1 P1": "probado", "q2 P1": "probado", "q3 P1": "probado", "F09q3 P1,P2": "probado",
    "F09final P1a": "probado", "S10final P2 (polos)": "probado", "resto (figuras)": "no probado",
}

t, s = sp.symbols("t s")


def test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso():
    """s W = X - s Y, s^2 Y = W - 3 Y -> y''' + 4 y' = x; h(t) = (1/4)(1 - cos 2t) u(t) (impreso, comprobado en imagen)."""
    x, y = sp.symbols("X Y")
    w = sp.symbols("W")
    sol = sp.solve([sp.Eq(s * w, x - s * y), sp.Eq(s ** 2 * y, w - 3 * y)], [w, y], dict=True)[0]
    assert sp.simplify(sol[y] / x - 1 / (s ** 3 + 4 * s)) == 0
    h = (1 - sp.cos(2 * t)) / 4
    assert sp.simplify(sp.diff(h, t, 3) + 4 * sp.diff(h, t)) == 0                       # homogenea para t > 0
    assert (h.subs(t, 0), sp.diff(h, t).subs(t, 0), sp.diff(h, t, 2).subs(t, 0)) == (0, 0, 1)   # salto 1 en h'' por la delta
    assert sp.simplify(sp.laplace_transform(h, t, s, noconds=True) - 1 / (s * (s ** 2 + 4))) == 0
    # el motor: polos de 1/(s^3 + 4 s): 0 y +-2j
    polos = tf_to_zpk(make_tf([F(1)], [F(1), F(0), F(4), F(0)])).poles
    assert sorted(float(p.im) for p in polos) == pytest.approx([-2.0, 0.0, 2.0], abs=1e-8)
    assert all(abs(float(p.re)) < 1e-8 for p in polos)


def test_s10q1_p2a_respuesta_al_muestra_unidad_pares_dos_polos_en_mas_menos_1():
    """h = 1 + R^2 + R^4 + ... = 1/(1 - R^2): polos en z = +1 y z = -1 (impreso: dos polos, z = ±1)."""
    assert sorted(np.roots([1.0, 0.0, -1.0]).real) == pytest.approx([-1.0, 1.0])
    r = sp.symbols("R")
    assert sp.series(1 / (1 - r ** 2), r, 0, 10).removeO() == sum(r ** (2 * k) for k in range(5))


def test_q1_p1_coeficientes_de_la_ecuacion_en_diferencias():
    """c1 y[n-1] + c2 y[n] + c3 y[n+1] = d[n] con y[n] = 2^n (n <= 0) y 3^-n (n > 0): c = (-2/5, 7/5, -3/5) (impreso)."""
    c1, c2, c3 = sp.symbols("c1 c2 c3")
    sol = sp.solve([c1 + 2 * c2 + 4 * c3, 9 * c1 + 3 * c2 + c3, sp.Rational(1, 2) * c1 + c2 + sp.Rational(1, 3) * c3 - 1], [c1, c2, c3])
    assert (sol[c1], sol[c2], sol[c3]) == (sp.Rational(-2, 5), sp.Rational(7, 5), sp.Rational(-3, 5))
    y = lambda n: F(2) ** n if n <= 0 else F(1, 3) ** n
    c = (F(-2, 5), F(7, 5), F(-3, 5))
    for n in range(-6, 7):
        assert c[0] * y(n - 1) + c[1] * y(n) + c[2] * y(n + 1) == (1 if n == 0 else 0), n


def test_q2_p1_ecuacion_diferencial_de_h_igual_e_menos_abs_t():
    """h = e^{-|t|}: H(s) = 2/(1 - s^2), |Re s| < 1 -> y - y'' = 2x (impreso)."""
    tau = sp.symbols("tau", real=True)
    H = sp.integrate(sp.exp(tau) * sp.exp(-s * tau), (tau, -sp.oo, 0), conds="none") + sp.integrate(sp.exp(-tau) * sp.exp(-s * tau), (tau, 0, sp.oo), conds="none")
    val = H.subs(s, sp.Rational(1, 3))
    assert sp.simplify(val - 2 / (1 - sp.Rational(1, 9))) == 0
    assert sp.simplify(2 / (1 - s ** 2) * (1 - s ** 2) - 2) == 0


def test_q3_p1_transformada_de_laplace_y_de_fourier():
    """x = (1 - 2t) e^{-2t} u(t): X(s) = 1/(s+2) - 2/(s+2)^2 = s/(s+2)^2; X(jw) = jw/(jw + 2)^2."""
    x = (1 - 2 * t) * sp.exp(-2 * t)
    X = sp.laplace_transform(x, t, s, noconds=True)
    assert sp.simplify(X - s / (s + 2) ** 2) == 0
    w = 1.7
    assert abs(complex(X.subs(s, 1j * w)) - 1j * w / (1j * w + 2) ** 2) < 1e-14


@pytest.mark.parametrize("k", [1, 2, 3, 4, 5])
def test_f09q3_p1_serie_de_fourier_de_la_salida_con_h_de_dos_exponenciales(k):
    """H(s) = e^{s/4} - e^{-s/4}: y(t) = x(t + 1/4) - x(t - 1/4); x tren de impulsos T = 3: d(t) + d(t-1) - d(t-2).
    b_k = H(j k w0) a_k = j2 sin(pi k/6) a_k (impreso, w0 = 2 pi/3). Oraculo: coeficientes del tren desplazado en el dominio del tiempo."""
    T, w0 = 3.0, 2 * np.pi / 3
    impulsos = [(0.0, 1.0), (1.0, 1.0), (2.0, -1.0)]
    a = sum(A * np.exp(-1j * w0 * k * tau) for tau, A in impulsos) / T
    b_tiempo = sum(A * (np.exp(-1j * w0 * k * (tau - 0.25)) - np.exp(-1j * w0 * k * (tau + 0.25))) for tau, A in impulsos) / T
    assert abs(b_tiempo - 1j * 2 * np.sin(np.pi * k / 6) * a) < 1e-12


def test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua():
    """h = C d(t) + D e^{-2t} u(t): cero en s = 2 -> D = -4C; ganancia DC = 1 -> C = -1, D = 4 (impreso C = -1)."""
    C, Dd = sp.symbols("C D")
    sol = sp.solve([sp.Eq(-(2 * C + Dd) / C, 2), sp.Eq(C + Dd / 2, 1)], [C, Dd], dict=True)[0]
    assert (sol[C], sol[Dd]) == (-1, 4)
    h = make_tf([F(-1), F(2)], [F(1), F(2)])                                      # (2 - s)/(s + 2)
    z = tf_to_zpk(h)
    assert [float(q.re) for q in z.zeros] == pytest.approx([2.0]) and [float(q.re) for q in z.poles] == pytest.approx([-2.0])
    assert float(h.evaluate(D(0)).re) == pytest.approx(1.0)


def test_f09final_p1a_respuesta_a_e_menos_t():
    """(s+1) Y = (s-1) X con x = e^{-t} u(t): y1 = e^{-t} u(t) - 2 t e^{-t} u(t) (impreso)."""
    Y = (s - 1) / (s + 1) * (1 / (s + 1))
    y1 = sp.inverse_laplace_transform(Y, s, t)
    assert sp.simplify(y1 - (sp.exp(-t) - 2 * t * sp.exp(-t)) * sp.Heaviside(t)) == 0


def test_s10final_p2_polos_menos_1_mas_menos_j_raiz_24():
    """s^2 + 2 s + 25 = 0 -> s = -1 ± sqrt(1 - 25) = -1 ± j sqrt(24) (impreso); con el motor: polos de 1/(s^2 + 2s + 25)."""
    polos = sorted((round(float(p.re), 9), round(float(p.im), 9)) for p in tf_to_zpk(make_tf([F(1)], [F(1), F(2), F(25)])).poles)
    assert polos == [(-1.0, -round(24 ** 0.5, 9)), (-1.0, round(24 ** 0.5, 9))]
