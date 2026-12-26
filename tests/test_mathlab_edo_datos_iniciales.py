"""Valores iniciales escritos como a mano, en cualquier punto y con cualquier segundo miembro que se sepa integrar.

Las soluciones se contrastan con un Runge–Kutta de cuarto orden escrito aquí, que no comparte nada con el motor.
"""

from __future__ import annotations

import math
import re

import pytest

from academic_core.application import math_detect, math_entry, math_solver
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.edo_datos_iniciales import lee, separa
from academic_core.errors import AcademicCoreError


def _solucion(texto: str):
    s = math_solver.solve("edo", texto)
    assert s.seal["id"] == "ok"
    return s, s.rows[0]["text"].partition("= ")[2]


def _vale(expr: str, x: float) -> float:
    limpio = re.split(r", [a-z] ∈ | \([a-z] [>≥] 0\)", expr)[0]
    for a, b in (("·", "*"), ("sen", "sin"), ("²", "^2"), ("³", "^3")):
        limpio = limpio.replace(a, b)
    return float(mx.valor_real(mx.parse(limpio), {"x": x, "t": x}))


def _rk4(f, x0: float, y0: list[float], x1: float, n: int = 4000) -> float:
    h, x, y = (x1 - x0) / n, x0, list(y0)

    def g(x, y):
        return [*y[1:], f(x, *y)]
    for _ in range(n):
        k1 = g(x, y)
        k2 = g(x + h / 2, [a + h / 2 * b for a, b in zip(y, k1)])
        k3 = g(x + h / 2, [a + h / 2 * b for a, b in zip(y, k2)])
        k4 = g(x + h, [a + h * b for a, b in zip(y, k3)])
        y = [a + h / 6 * (p + 2 * q + 2 * r + s) for a, p, q, r, s in zip(y, k1, k2, k3, k4)]
        x += h
    return y[0]


@pytest.mark.parametrize("texto, f, x0, y0, x1", [
    ("y''+y=1/cos(t); y(0)=0; y'(0)=0", lambda t, y, v: 1 / math.cos(t) - y, 0, [0, 0], 1.2),
    ("y''+y=tan(t), y(0)=1, y'(0)=2", lambda t, y, v: math.tan(t) - y, 0, [1, 2], -1.1),
    ("y''-2*y'+y=e^t/t, y(1)=0, y'(1)=0", lambda t, y, v: math.exp(t) / t - y + 2 * v, 1, [0, 0], 2.3),
    ("y''-2*y'+y=e^t/(1+t^2), y(0)=1, y'(0)=0", lambda t, y, v: math.exp(t) / (1 + t * t) - y + 2 * v, 0, [1, 0], 1.5),
    ("y''+3*y'+2*y=e^x, y(1)=0, y'(1)=5", lambda x, y, v: math.exp(x) - 3 * v - 2 * y, 1, [0, 5], 2.5),
    ("y''+4*y=0 con y(pi/2)=1 e y'(pi/2)=3", lambda x, y, v: -4 * y, math.pi / 2, [1, 3], 3.0),
    ("x^2*y''+x*y'+y=0, y(1)=1, y'(1)=2", lambda x, y, v: -(x * v + y) / x ** 2, 1, [1, 2], 3.0),
    ("x^2*y''-3*x*y'+4*y=x^2, y(1)=1, y'(1)=0", lambda x, y, v: (x * x + 3 * x * v - 4 * y) / x ** 2, 1, [1, 0], 2.0),
    ("y'''-y'=x, y(1)=1, y'(1)=0, y''(1)=2", lambda x, y, v, a: x + v, 1, [1, 0, 2], 2.0),
    ("y'+y=1 con y(2)=3", lambda t, y: 1 - y, 2, [3], 3.5),
    ("y'=2*y, y(1)=1", lambda t, y: 2 * y, 1, [1], 1.7),
    ("y'=y^2-1, y(0)=0", lambda t, y: y * y - 1, 0, [0], 1.7),
    ("y'=e^y, y(0)=0", lambda t, y: math.exp(y), 0, [0], 0.8),
])
def test_solucion_frente_a_runge_kutta(texto, f, x0, y0, x1):
    _s, sol = _solucion(texto)
    assert _vale(sol, x0) == pytest.approx(y0[0], abs=1e-9)
    assert _vale(sol, x1) == pytest.approx(_rk4(f, x0, y0, x1), rel=1e-7, abs=1e-7)


def test_un_punto_distinto_de_cero_ya_no_se_ignora():
    # antes: exp(2t), con el sello «Verificado», como si el dato estuviera en 0
    s = math_solver.solve("edo", {"calculo": "pvi", "ecuacion": "y'=2*y", "iniciales": ["1"], "t0": "1"})
    assert _vale(s.rows[0]["text"].partition("= ")[2], 1.0) == pytest.approx(1)
    assert not any("no se ha usado" in n for n in s.notes)


@pytest.mark.parametrize("texto, tramo", [
    ("y''+y=1/cos(t), y(0)=0, y'(0)=0", "t ∈ (-1/2*pi, 1/2*pi)"),
    ("y''+y=tan(t), y(pi)=1, y'(pi)=2", "t ∈ (1/2*pi, 3/2*pi)"),
    ("y'=(y^2-1)/x, y(1)=2", "x ∈ (0, sqrt(3))"),
    ("y'=1/x, y(-1)=0", "x ∈ (−∞, 0)"),
])
def test_intervalo_donde_vale(texto, tramo):
    assert _solucion(texto)[1].endswith(tramo)


@pytest.mark.parametrize("texto, ecuacion, datos", [
    ("y' = 2*y, y(1) = 3", "y' = 2*y", ["y(1) = 3"]),
    ("y'=2y y y(0)=1", "y'=2y", ["y(0) = 1"]),
    ("Resuelve la ecuación diferencial y''-y=0, con y(0)=1 e y'(0)=1/2.", "y''-y=0", ["y(0) = 1", "y'(0) = 1/2"]),
    ("y″ + y = 0; y(π) = 1; y′(π) = 0", "y'' + y = 0", ["y(π) = 1", "y'(π) = 0"]),
])
def test_separa_la_ecuacion_de_sus_datos(texto, ecuacion, datos):
    assert separa(texto) == (ecuacion, datos)


@pytest.mark.parametrize("texto", ["y'' + y = 0", "y''(x) + y(x) = 0", "y' = sin(1)*y", "f(x) = 3"])
def test_lo_que_no_es_un_dato_se_queda(texto):
    assert separa(texto) == (texto, [])


def test_datos_en_cualquier_orden():
    assert lee(["x'(1) = 0", "x(1) = 3"]) == ("1", ["3", "0"])
    assert lee(["y(1) = 3; y'(1) = 0"]) == lee("y(1) = 3, y'(1) = 0") == ("1", ["3", "0"])
    assert lee(["3", "0"], "pi") == ("pi", ["3", "0"])


@pytest.mark.parametrize("datos, dice", [
    (["y(0) = 0", "y(1) = 1"], "problema de contorno"), (["y'(0) = 1"], "falta el valor de y(0)"),
    (["y(0) = 1", "2"], "unos valores iniciales dicen su punto"), (["y(0) = 1", "y(0) = 2"], "dos valores para y(0)"), (["z = 1"], "no se entiende"),
])
def test_datos_mal_puestos(datos, dice):
    with pytest.raises(AcademicCoreError, match=re.escape(dice)):
        lee(datos)


@pytest.mark.parametrize("texto", ["y''+y=0, y(0)=1", "x^2*y''-2*y=0, y(0)=1, y'(0)=0", "y''+y=1/t, y(0)=0, y'(0)=0"])
def test_se_rechaza_lo_que_no_se_puede(texto):
    with pytest.raises(AcademicCoreError):
        math_solver.solve("edo", texto)


def test_se_detecta_en_una_frase():
    g, = math_detect.detect("y'' + 4y = 0 con y(0)=1 e y'(0)=2")
    assert (g.op, g.entry) == ("edo", {"calculo": "pvi", "ecuacion": "y'' + 4y = 0", "iniciales": ["y(0) = 1", "y'(0) = 2"]})


def test_los_pasos_llevan_formula_y_los_nombres_de_quien_pregunta():
    s = math_solver.solve("edo", "dv/dt = g - k*v, v(0) = 1")
    escrito = " ".join(p["title"] + p["tex"] + p["why"] for p in s.steps)
    assert "v' = g - k v" in escrito and not re.search(r"(?<![A-Za-z\\])y['(′]", escrito)
    s = math_solver.solve("edo", "x'' + 4*x = sin(2*t), x(0) = 0, x'(0) = 1")
    assert {"Se parte en fracciones de la tabla", "Se despeja la transformada de la solución"} <= {p["title"] for p in s.steps if p["tex"]}


def test_soluciones_constantes_que_se_repiten():
    s = math_solver.solve("edo", "y' = cos(y)^2")
    assert s.rows[1]["text"] == "y = 1/2*pi + pi*k"         # antes, seis sueltas: −31π/2, −29π/2…


def test_el_enunciado_ensena_los_datos():
    dada = {"calculo": "pvi", "ecuacion": "dv/dt = -v", "iniciales": ["1"]}
    assert math_entry.statement("edo", dada).endswith(r"v\left(0\right) = 1")
    assert r"y'\left(\pi\right) = 0" in math_entry.statement("edo", {"calculo": "pvi", "ecuacion": "y''+y=0", "iniciales": ["y(pi) = 1", "y'(pi) = 0"]})
