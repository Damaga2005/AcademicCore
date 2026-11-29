# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 Signals and Systems (otono 2011): ampliacion con HW1, HW3 y HW6 (soluciones oficiales).

Fuente: https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/ (CC BY-NC-SA 4.0); PDF no versionados, huellas en
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (``*_sol01.pdf``, ``*_sol03.pdf``, ``*_sol06.pdf``).

ESTADO 2026-11-29 (regla 11): queda solo HW1 P6, PARCIAL (ver ``CATALOGO_REGLA11`` al final); la lista de abajo es historica: los demas
apartados se retiraron o estan en ``..._mathlab2_motor.py`` y ``..._pdf2_motor.py`` con su estado.
Alcance y limites (AGENTS.md): estos ficheros son de senales y sistemas, no de circuitos. Se prueban solo los problemas cuyo
enunciado y respuesta impresa son legibles en el texto del PDF, con SymPy/NumPy como oraculo independiente y, donde existe,
el motor (``control.tf``: lazo cerrado y polos; ``dsp.ztrans``: lazo cerrado discreto).
- HW1: P1 (EDO), P2 (ecuacion en diferencias), P3 (series geometricas), P4(c) (transformacion de tiempo), P6 (dos depositos
  = dos sistemas de primer orden en cascada, analogo RC). P4(a)(b) y P5 dependen de figuras/razonamiento: no probados.
- HW3: P1 (numeros complejos), P2 (funcional del sistema), P3(a)(b) (transformada Z).  P3(c)(d) y P4 (inversas con ROC
  lateral) no probados: las respuestas dependen de la region de convergencia y de tablas con figuras.
- HW5: P1 (convoluciones DT) y P2 (convolucion CT). HW8: P1 (series de Fourier de pulsos periodicos; integracion numerica como oraculo).
  HW11: P1 (desenfoque con un polo en 0,985 y su inverso: solo la identidad de filtros, las imagenes no se reconstruyen).
  HW12: P2 (inversa de Fourier DT). El resto de HW10, HW12-HW14 depende de figuras: no probado.
- HW6: P2 (fase), P3 (estabilidad CT con el motor), P4 (estabilidad DT con el motor), P5 (suspension: polos reales si B >= 2).
  P1 (maxima ganancia) y P6 (tonos DTMF, graficos) no probados.
- Revisados y NO probados en esta entrega: HW2, HW5, HW8-HW14 y los quizzes/finales (ver el manifiesto).
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D
from fractions import Fraction as F

import numpy as np
import pytest
import sympy as sp

from academic_core.domain.circuits.control.tf import feedback, make_tf, tf_to_zpk
from academic_core.domain.circuits.dsp.ztrans import feedback_z, make_hz


t, n, s, z = sp.symbols("t n s z")


# ------------------------------- HW1 ------------------------------------------------------------------------------


def test_hw1_p6_dos_depositos_en_cascada_ecuacion_y_polos_parcial():
    """A1/k1 = 20 s, A2/k2 = 10 s: 200 y'' + 30 y' + y = x (impreso); polos reales -1/20 y -1/10 (constantes de tiempo 20 y 10 s)."""
    A1, A2, k1, k2 = F(4), F(2), F(1, 5), F(1, 5)
    a2, a1 = (A1 / k1) * (A2 / k2), A1 / k1 + A2 / k2
    assert (a2, a1) == (200, 30)
    h = make_tf([F(1)], [a2, a1, F(1)])
    poles = sorted(float(p.re) for p in tf_to_zpk(h).poles)
    assert poles == pytest.approx([-0.1, -0.05], rel=1e-9)
    assert float(h.evaluate(D(0)).re) == pytest.approx(1.0)               # en regimen permanente r2 = r0
    # oraculo: la respuesta al escalon de dos RC en cascada es 1 - 2 e^{-t/20} + e^{-t/10}
    y = sp.Function("y")
    sol = sp.dsolve(sp.Eq(200 * y(t).diff(t, 2) + 30 * y(t).diff(t) + y(t), 1), y(t), ics={y(0): 0, y(t).diff(t).subs(t, 0): 0})
    assert sp.simplify(sol.rhs - (1 - 2 * sp.exp(-t / 20) + sp.exp(-t / 10))) == 0


# ------------------------------- HW3 ------------------------------------------------------------------------------


# ------------------------------- HW6 ------------------------------------------------------------------------------


# ------------------------------- HW5 ------------------------------------------------------------------------------
def _conv(f, g, n_max=12):
    return [sum(f(k) * g(m - k) for k in range(0, m + 1)) for m in range(n_max)]


# ------------------------------- HW8 ------------------------------------------------------------------------------
def _coef(x, periodo, k, pts=200000):
    tt = (np.arange(pts) + 0.5) * periodo / pts
    return np.sum(x(tt) * np.exp(-2j * np.pi * k * tt / periodo)) / pts


def _pulso(ancho, retraso=0.0):
    return lambda tt: ((tt - retraso) % 10 < ancho) & ((tt - retraso) % 10 >= 0)


# Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba», AGENTS.md regla 11):
# HW6 P3/P4 y HW11 P1 estan en ..._pdf2_motor.py (PARCIALES, sin repetir aqui). Todas las pruebas de este fichero hacen la solucion en la prueba (A1/k1 y productos de datos, barridos de K para hallar el umbral de estabilidad, SymPy para la EDO, la recurrencia del desenfoque): son PARCIALES y no cuentan como resueltas por el motor.
CATALOGO_REGLA11 = {k: "PARCIAL" for k in (
    'HW1 P6',
)}
PARCIALES = set(CATALOGO_REGLA11)


def test_catalogo_regla11_cuenta_honestamente():
    assert len(PARCIALES) == 1
