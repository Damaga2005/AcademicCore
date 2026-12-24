# SPDX-License-Identifier: MIT
"""Ecuaciones diferenciales: qué solución toca con el dato inicial, dónde vale y cuáles no salen de la fórmula general."""

from __future__ import annotations

import math
import re

import pytest

from academic_core.application import math_solver as M
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import AcademicCoreError


def _filas(entrada: object) -> list[str]:
    s = M.solve("edo", entrada)
    assert s.seal["id"] == "ok", (entrada, s.rows, s.notes)
    return [f"{f['label']}: {f['text']}" if f["label"] else f["text"] for f in s.rows]


def _pvi(ecuacion: str, *iniciales: str, **mas) -> list[str]:
    return _filas({"calculo": "pvi", "ecuacion": ecuacion, "iniciales": list(iniciales), **mas})


def test_el_tramo_de_la_tangente_es_el_que_contiene_al_cero():
    """Decía «t ∈ (−∞, 1/2·π)», y en −π/2 la solución ya ha explotado."""
    assert _pvi("y' = 1+y^2", "0") == ["y = tan(t), t ∈ (-1/2*pi, 1/2*pi)"]
    assert _pvi("y' = y*tan(t)", "3") == ["y = 3/cos(t), t ∈ (-1/2*pi, 1/2*pi)"]
    assert _pvi("y' = y^2", "1") == ["y = -1/(t - 1), t ∈ (−∞, 1)"]


def test_la_rama_negativa_de_la_raiz():
    assert _pvi("y' = x/y", "2") == ["y = sqrt(x^2 + 4)"]
    assert _pvi("y' = x/y", "-2") == ["y = -sqrt(x^2 + 4)"]
    assert any("también es solución" in f for f in _filas("y' = x^2/y"))


def test_las_soluciones_constantes_que_la_formula_no_da():
    assert _filas("y' = x*y^2")[1].endswith("y = 0")
    general, suelta = _filas("y' = y^2-1")
    assert general == "y = (K*exp(2*t) + 1)/(1 - K*exp(2*t))" and suelta.endswith("y = -1")      # y = 1 ya sale con K = 0
    assert _filas("dy/dx = x*y") == ["y = exp(1/2*x^2)*C"]                                   # y = 0 ya sale con C = 0
    assert _pvi("y' = y*(1-y)", "1") == ["y = 1"]


def test_cuando_no_hay_una_sola_solucion_se_dice():
    filas = _pvi("y' = 2*sqrt(y)", "0")
    assert filas[0] == "y = 0" and "no es la única solución" in filas[1].lower()


@pytest.mark.parametrize("ecuacion, solucion", [
    ("y*y'' = y'^2", "y = exp(C1*t)*C"),                                                       # se tomaba por una de Cauchy-Euler y fallaba
    ("x*y'' + y' = 0", "y = ln(abs(x))*C + C2"),
    ("(1+x^2)*y'' + 2*x*y' = 0", "y = atan(x)*C + C2"),
])
def test_segundo_orden_que_se_reduce_a_primero(ecuacion, solucion):
    assert _filas(ecuacion) == [solucion]


def test_segundo_orden_reducible_con_iniciales():
    assert _pvi("y'' = 2*y*y'", "0", "1") == ["y = tan(t), t ∈ (-1/2*pi, 1/2*pi)"]
    assert _pvi("x*y'' + y' = 0", "1", "2", t0="1") == ["y = 2*ln(abs(x)) + 1"]


def test_la_envolvente_de_clairaut_sin_parametro():
    assert any(f.endswith("y = -1/4*x^2") for f in _filas("y = x*y' + y'^2"))


def test_si_falta_la_integral_se_dice_cual():
    with pytest.raises(AcademicCoreError, match="es lineal, pero falta una integral"):
        M.solve("edo", "y' = x*y + cos(x)")


@pytest.mark.parametrize("F, y0", [
    ("3*y^3", "2"), ("3*y^3", "-2"), ("exp(-x)*y^3", "2"), ("x/y", "-1"), ("exp(-x)*(y^2+1)", "1"), ("2*x*y+x", "1"), ("cos(x)*y^2", "1/2"),
    ("y*(2-y)", "3"), ("x*y+x*y^2", "1"), ("x^2*exp(-y)", "0"), ("(y-3)^2", "1"), ("y/(x+2)+x", "2"),
])
def test_contra_una_integracion_numerica(F, y0):
    """Runge-Kutta escrito aquí, con la función de Python: no usa nada del motor."""
    f = eval("lambda x, y: " + F.replace("^", "**"), {"exp": math.exp, "cos": math.cos})  # noqa: S307 - texto de esta prueba
    texto = _pvi("y' = " + F, y0)[0]
    limpio = re.sub(r"\([xt] ≥ 0\)|, [xt] ∈.*", "", texto).replace("y(x)", "y").replace("y(t)", "y").replace("sen(", "sin(").replace("·", "*").replace("√", "sqrt")
    limpio = re.sub("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", lambda m: "^(" + m.group().translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")) + ")", limpio)
    a, b = limpio.split("=", 1)
    for fin in (0.02, 0.035):
        x, y, h = 0.0, float(eval(y0)), fin / 400  # noqa: S307
        for _ in range(400):
            k1 = f(x, y)
            k2 = f(x + h / 2, y + h * k1 / 2)
            k3 = f(x + h / 2, y + h * k2 / 2)
            k4 = f(x + h, y + h * k3)
            x, y = x + h, y + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        assert mx.valor_real(mx.parse(f"({a})-({b})"), {"x": fin, "t": fin, "y": y}) == pytest.approx(0, abs=1e-6)
