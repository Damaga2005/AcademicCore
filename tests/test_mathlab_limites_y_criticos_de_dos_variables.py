# SPDX-License-Identifier: MIT
"""Límites dobles probados (no solo «por estos caminos») y puntos críticos con senos, exponenciales y logaritmos. Lo esperado, a mano."""

import math
import random

import pytest

from academic_core.application.math_solver import solve
from academic_core.application.math_text import pretty
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import varias as MV


def limite(f, p=("0", "0")):
    return MV.limites_direccionales(mx.parse(f), ["x", "y"], dict(zip("xy", p, strict=True)))


EXISTEN = [("sin(x*y)/x", ("0", "2"), "2"), ("sin(x*y)/(x*y)", ("0", "0"), "1"), ("(1-cos(x*y))/(x^2*y^2)", ("0", "0"), "1/2"), ("(exp(x*y)-1)/x", ("0", "0"), "0"),
           ("ln(1+x^2*y)/(x^2+y^2)", ("0", "0"), "0"), ("tan(x)*sin(y)/(x*y)", ("0", "0"), "1"), ("x*sin(1/y)", ("0", "0"), "0"), ("(x-1)*y/(x+1)", ("1", "2"), "0"),
           ("x*y*ln(x^2+y^2)", ("0", "0"), "0"), ("sin(x-y)/(x-y)", ("1", "1"), "1"), ("(cos(x)-1)*y/x^2", ("0", "3"), "-3/2"), ("(x+2)/(y+4)", ("0", "0"), "1/2")]


@pytest.mark.parametrize("f, p, valor", EXISTEN)
def test_el_limite_existe_y_se_prueba(f, p, valor):
    r = limite(f, p)
    assert r.existe is True and r.caminos[0][1] == valor
    e, azar, v = mx.parse(f), random.Random(3), float(mx.valor_real(mx.parse(valor), {}))
    for _ in range(60):                                         # y con números cerca del punto, por si la prueba fuera falsa
        t, h = azar.uniform(0, 2 * math.pi), 1e-2
        x = mx.valor_real(e, {"x": float(p[0]) + h * math.cos(t), "y": float(p[1]) + h * math.sin(t)})
        assert x is None or abs(x - v) < 2e-2


@pytest.mark.parametrize("f", ["x*y/(x+y)", "x^2/(x-y)", "sin(x*y)/(x^2+y^2)", "x^3*y/(x^6+y^2)", "sin(x)/y", "(1-cos(x))/(x^2+y^2)"])
def test_no_existe(f):
    assert limite(f).existe is False


@pytest.mark.parametrize("f", ["(y+2)*sin(1/(x+y))", "sin(1/(x^2+y^2))"])
def test_acotado_por_algo_que_no_va_a_cero_no_prueba_nada(f):
    try:
        assert limite(f).existe is not True
    except Exception as exc:  # noqa: BLE001 - también vale negarse
        assert "UNSUPPORTED" in str(exc) or "no" in str(exc)


def criticos(f):
    r = solve("multivar", {"calculo": "criticos", "expr": f, "vars": ["x", "y"]})
    return [(x["label"] + ": " if x["label"] else "") + pretty(x["text"]) for x in r.rows], r.notes


@pytest.mark.parametrize("f, puntos", [
    ("x*sin(y)", ["(0, 0): punto de silla", "(0, π): punto de silla"]), ("cos(x)+y^2", ["(0, 0): punto de silla", "(π, 0): mínimo"]),
    ("x*exp(y)-x", ["(0, 0): punto de silla"]), ("x*ln(y)", ["(0, 1): punto de silla"]), ("ln(x)+y^2-x", ["(1, 0): punto de silla"]), ("exp(x)-x+exp(y)-y", ["(0, 0): mínimo"]),
    ("exp(-x^2)*sin(y)", ["(0, 1/2·π): máximo", "(0, 3/2·π): mínimo"]), ("x*y+cos(x)", ["(0, 0): punto de silla"]), ("exp(x)*cos(y)", ["sin puntos críticos"]),
    ("y*cos(x)+y^2", ["(0, -1/2): mínimo", "(1/2·π, 0): punto de silla", "(π, 1/2): mínimo", "(3/2·π, 0): punto de silla"]),
    ("sin(x)*(y^2-1)", ["(0, -1): punto de silla", "(0, 1): punto de silla", "(1/2·π, 0): mínimo", "(π, -1): punto de silla", "(π, 1): punto de silla", "(3/2·π, 0): máximo"])])
def test_criticos_por_casos(f, puntos):
    assert criticos(f)[0] == puntos


@pytest.mark.parametrize("f, donde", [("sin(x)*sin(y)", "en x y en y"), ("cos(x)+y^2", "en x:"), ("x*sin(y)", "en y:"), ("x^2+y^2", "")])
def test_se_dice_cuando_se_repiten(f, donde):
    notas = [n for n in criticos(f)[1] if "se repite cada 2π" in n]
    assert bool(notas) is bool(donde) and all(donde in n for n in notas)


def test_rectas_enteras_de_puntos_criticos():
    assert criticos("sin(x+y)")[0] == ["Máximos, no estrictos: f = 1 en x + y = 1/2·π + π·k con k par (k ∈ ℤ)", "Mínimos, no estrictos: f = -1 en x + y = 1/2·π + π·k con k impar (k ∈ ℤ)"]
    assert criticos("x^2*y^2")[0] == ["Mínimos, no estrictos: f = 0 en todos los puntos con x·y = 0"]


def test_potencial_con_arcotangente():
    r = solve("vectorial", {"calculo": "potencial", "campo": ["-y/(x^2+y^2)", "x/(x^2+y^2)"]})
    assert "-atan(x/y)" in r.rows[0]["text"] and "LOCAL" in r.rows[0]["text"] and r.notes


def test_una_base_que_no_lo_es():
    with pytest.raises(Exception, match="linealmente dependientes"):
        solve("espacios", {"calculo": "cambio_base", "coords": [1, 0], "B1": [[1, 1], [1, 1]], "B2": [[1, 0], [0, 1]]})
