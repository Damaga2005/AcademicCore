# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 (otono 2011): apartados de transformadas resueltos por el motor del Math Lab (``mathlab.contract.calcular``) y comparados con lo impreso (regla 11).

Fuentes: solucion de HW1 (``sol01``, P1 EDO con condiciones iniciales), HW3 (``sol03``, P3(a)(b) transformada Z) y quiz 3 (``q3_sol``, P1 Laplace); huellas en
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md. Los esperados son las expresiones impresas; el motor da la expresion (``exacto_expr``) y se evalua en puntos fuera de
los polos, sin pasar por el texto. Tolerancia 1e-9 relativa (aritmetica de doubles sobre expresiones exactas).
Limites: el motor del Math Lab solo transforma senales causales con ``u``; la ecuacion en diferencias con condiciones iniciales (HW1 P2) la resuelve desde el 2026-11-30 ``circuits.sfg_discreto.recurrencia_cerrada``.
"""
from __future__ import annotations

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import mvexpr as mx

CATALOGO = {
    "HW1 P1 EDO con c.i.": ("y = -4e^-t + 4e^(-t/2) + 1", "motor: mathlab edo pvi"),
    "HW3 P3(a) Z de (1/2)^n u[n-3]": ("1/(8 z^2 (z-1/2))", "motor: mathlab transformada_z"),
    "HW3 P3(b) Z de (1+n)(1/3)^n u[n]": ("z^2/(z-1/3)^2", "motor: mathlab transformada_z"),
    "q3 P1 Laplace de (1-2t)e^-2t u(t)": ("s/(s+2)^2", "motor: mathlab laplace"),
    "HW1 P2 diferencias con c.i.": ("y[n] = (1/6)(1/4)^n + (1/2)(1/2)^n + 1/3", "motor: circuits.sfg_discreto.recurrencia_cerrada (2026-11-30)"),
}

def oficial(x):
    """Marca la expresion que imprime la solucion oficial (comparacion, no solucion; regla 11)."""
    return x


def enunciado(x):
    """Marca un dato literal del enunciado (regla 11)."""
    return x



def _expr(op, entrada):
    r = ML.calcular(ML.Peticion(op, entrada))
    assert r.sello.verdict == "verificado"
    return r.exacto_expr


def test_hw1_p1_edo_con_condiciones_iniciales():
    r = ML.calcular(ML.Peticion("edo", {"calculo": "pvi", "ecuacion": "2*y''+3*y'+y=1", "iniciales": ["1", "2"]}))   # y + 3y' + 2y'' = 1, y(0) = 1, y'(0) = 2
    assert r.sello.verdict == "verificado"
    rhs = r.exacto.split("=", 1)[1].split("(t")[0].replace("·", "*")          # 'y(t) = 4·exp(-1/2·t) - ... + 1 (t ≥ 0)' -> la expresion del motor (el motor no da exacto_expr en edo)
    e = mx.parse(rhs)
    for t in (0.25, 0.5, 1.0, 3.0):
        assert mx.valor_real(e, {"t": t}) == pytest.approx(oficial(-4 * pow(2.718281828459045, -t) + 4 * pow(2.718281828459045, -t / 2) + 1), rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("z", [2.0, 3.5, -2.0, 1.2])
def test_hw3_p3a_z_de_la_exponencial_retrasada(z):
    e = _expr("transformada_z", "(1/2)^n*u[n-3]")
    assert mx.valor_real(e, {"z": z}) == pytest.approx(1 / (8 * z ** 2 * (z - 0.5)), rel=1e-9)


@pytest.mark.parametrize("z", [2.0, 3.5, -2.0, 1.2])
def test_hw3_p3b_z_de_n_mas_1_por_potencia(z):
    e = _expr("transformada_z", "(1+n)(1/3)^n u[n]")
    assert mx.valor_real(e, {"z": z}) == pytest.approx(z ** 2 / (z - 1 / 3) ** 2, rel=1e-9)


@pytest.mark.parametrize("s", [1.0, 2.5, 7.0])
def test_q3_p1_laplace_de_1_menos_2t_por_exp(s):
    e = _expr("laplace", "(1-2t)e^(-2t)u(t)")
    assert mx.valor_real(e, {"s": s}) == pytest.approx(s / (s + 2) ** 2, rel=1e-9)


def test_hw1_p2_diferencias_con_condiciones_iniciales():
    """Enunciado (sol01): 8 y[n] - 6 y[n-1] + y[n-2] = 1 para n >= 0, y[0] = 1, y[-1] = 2. Lo resuelve el motor de
    circuitos (``sfg_discreto``); el Math Lab sigue sin esta entrada y no se ha tocado."""
    from fractions import Fraction as Fr

    from academic_core.domain.circuits.circuits.sfg_discreto import recurrencia_cerrada
    r = recurrencia_cerrada(enunciado(["8", "-6", "1"]), enunciado("1"), enunciado({0: "1", -1: "2"}))
    modos = {(rr, k): c for c, rr, k in r.modos}
    assert modos == oficial({(Fr(1, 4), 0): Fr(1, 6), (Fr(1, 2), 0): Fr(1, 2)})      # (1/6)(1/4)^n + (1/2)(1/2)^n
    assert r.constante == oficial(Fr(1, 3))                                           # + 1/3


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (5, 0) and len(CATALOGO) == 5
