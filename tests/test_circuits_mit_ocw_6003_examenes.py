# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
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

# Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): las tres pruebas que quedan hacen la solucion
# en la prueba (SymPy resuelve el diagrama de bloques y el diseno de C y D; la alfa = 2 de S10final P2 la deduce la solucion de |H(j5)| = 50
# y la prueba la da al motor): son PARCIALES y no cuentan como resueltas. q3 P1 esta en ``..._mathlab_motor.py`` y S10final P2 en ``..._pdf_motor.py``.
CATALOGO = {
    "S10q1 P1": ("y(3) + 4y(1) = x; h = (1 - cos 2t)/4 u(t)", "PARCIAL: SymPy resuelve el diagrama de bloques en la prueba"),
    "F09q3 P2": ("C = -1, D = 4", "PARCIAL: SymPy resuelve las condiciones de diseno en la prueba"),
    "resto (figuras)": ("diagramas, formas de onda", "NO SOPORTADO: no transcrito"),
}
PARCIALES = {k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")}

t, s = sp.symbols("t s")


def test_s10q1_p1_diagrama_de_bloques_y_respuesta_al_impulso_parcial():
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


def test_f09q3_p2_diseno_ct_ceros_y_ganancia_en_continua_parcial():
    """h = C d(t) + D e^{-2t} u(t): cero en s = 2 -> D = -4C; ganancia DC = 1 -> C = -1, D = 4 (impreso C = -1)."""
    C, Dd = sp.symbols("C D")
    sol = sp.solve([sp.Eq(-(2 * C + Dd) / C, 2), sp.Eq(C + Dd / 2, 1)], [C, Dd], dict=True)[0]
    assert (sol[C], sol[Dd]) == (-1, 4)
    h = make_tf([F(-1), F(2)], [F(1), F(2)])                                      # (2 - s)/(s + 2)
    z = tf_to_zpk(h)
    assert [float(q.re) for q in z.zeros] == pytest.approx([2.0]) and [float(q.re) for q in z.poles] == pytest.approx([-2.0])
    assert float(h.evaluate(D(0)).re) == pytest.approx(1.0)


def test_catalogo_cuenta_honestamente():
    assert len(PARCIALES) == 2 and len(CATALOGO) == 3
