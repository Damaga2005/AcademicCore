# SPDX-License-Identifier: MIT
"""Impropias con valor exacto y sin primitiva elemental. Lo esperado son los resultados conocidos (o la cuenta por residuos hecha a mano)."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect, math_solver


def _vale(f, a="0", b="oo"):
    r = math_solver.solve("impropia", {"expr": f, "var": "x", "a": a, "b": b})
    return r.rows[0]["text"].removeprefix("converge y vale "), r.seal["id"], r.approx


@pytest.mark.parametrize(("f", "a", "sale"), [
    ("cos(x)/(1+x^2)", "0", "1/2·e^(-1)·π"), ("x*sin(x)/(x^2+1)", "-oo", "e^(-1)·π"), ("sin(x)/x", "0", "1/2·π"), ("sin(3*x)/x", "-oo", "π"),
    ("sin(x)/(x*(x^2+1))", "0", "-1/2·e^(-1)·π + 1/2·π"), ("cos(x)/(x^2+1)^2", "0", "1/2·e^(-1)·π"), ("cos(x)/(x^2+1)^3", "-oo", "7/8·e^(-1)·π"),
    ("cos(x)/(x^2+2*x+5)", "-oo", "1/2·cos(1)·e^(-2)·π"), ("cos(x)/((x^2+1)*(x^2+4))", "-oo", "1/3·e^(-1)·π - 1/6·e^(-2)·π"), ("cos(x+1)/(x^2+1)", "-oo", "cos(1)·e^(-1)·π"),
    ("(1-cos(x))/x^2", "0", "1/2·π"), ("sin(x)^2/x^2", "0", "1/2·π"), ("sin(x)^3/x^3", "0", "3/8·π"), ("cos(x)^2/(x^2+1)", "0", "1/4·e^(-2)·π + 1/4·π"), ("sin(x)*sin(2*x)/x^2", "0", "1/2·π"),
    ("x^3/(exp(x)-1)", "0", "1/15·π⁴"), ("x/(exp(x)+1)", "0", "1/12·π²"), ("x/(exp(2*x)-1)", "0", "1/24·π²"), ("x^3/(1-exp(x))", "0", "-1/15·π⁴"),
    ("(exp(-x)-exp(-2*x))/x", "0", "ln(2)"), ("(cos(x)-cos(2*x))/x", "0", "ln(2)"), ("exp(-2*x)*sin(3*x)/x", "0", "arctan(3/2)"),
    ("exp(-x^2)*cos(2*x)", "-oo", "e^(-1)·√π"), ("ln(x)/(x^2+1)", "0", "0"), ("ln(x)/(x^2+4)", "0", "1/4·ln(2)·π"),
])
def test_valor_exacto(f, a, sale):
    assert _vale(f, a)[:2] == (sale, "ok")


def test_con_pi_en_la_frecuencia():
    texto, sello, aprox = _vale("cos(pi*x)/(x^2+1)")
    assert sello == "ok" and "exp(-π)" in texto and float(aprox.replace(",", ".")) == pytest.approx(0.0678802640800, rel=1e-8)          # π·e^(−π)/2


@pytest.mark.parametrize("f", ["sin(x)/(x^2+1)", "x^2/(exp(x)-1)"])
def test_las_que_no_tienen_un_valor_de_estos_siguen_en_decimales(f):
    assert _vale(f)[1] == "warn"                                       # la mitad de una impar no es nada; ζ(3) no se sabe escribir


@pytest.mark.parametrize("f", ["cos(x)/x", "cos(x)/x^2", "x*cos(x)", "cos(x)^2/x"])
def test_las_que_divergen_no_reciben_valor(f):
    """1/x en el origen, o un sumando sin onda que no decrece bastante: el valor de la fórmula no se da."""
    try:
        texto, _sello, aprox = _vale(f)
    except Exception:  # noqa: BLE001 - rechazarla también es correcto
        return
    assert texto == "diverge" and not aprox


@pytest.mark.parametrize(("texto", "sale"), [("∫_0^inf cos(x)/(1+x^2) dx", "converge y vale 1/2·e^(-1)·π"), ("∫_0^infinito e^(-x) dx", "converge y vale 1"), ("∫_-inf^inf 1/(1+x^2) dx", "converge y vale π")])
def test_el_infinito_escrito_con_letras(texto, sale):
    g = math_detect.detect(texto)[0]
    assert math_solver.solve(g.op, g.entry).rows[0]["text"] == sale


@pytest.mark.parametrize(("texto", "filas"), [
    ("d²/dx² de x^4", ["12·x²"]), ("d^2/dx^2 (x^3+x)", ["6·x"]), ("recta tangente a y=x^2 paralela a y=4x+1", ["tangente y = 4·x - 4"]),
    ("rectas tangentes a f(x)=x^3 con pendiente 3", ["tangente y = 3·x + 2", "tangente y = 3·x - 2"]), ("derivada de log2(x)", ["1/(x·ln(2))"]),
])
def test_derivadas_pedidas_de_otra_manera(texto, filas):
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry)
    assert [f["text"] for f in r.rows] == filas and r.seal["id"] == "ok"
