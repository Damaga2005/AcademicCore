# SPDX-License-Identifier: MIT
"""∫₀^{2π} de senos y cosenos, la diferencial en el numerador, ecuaciones con números complejos. Lo esperado, a mano; las integrales, además contra Simpson."""

from __future__ import annotations

import itertools

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import mvexpr as mx


def _sale(texto):
    g = math_detect.detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok"
    return [f["text"] for f in r.rows]


def _integral(f, a, b):
    return math_solver.solve("integrar", {"integrando": f, "var": "x", "desde": a, "hasta": b})


@pytest.mark.parametrize(("f", "a", "b", "sale"), [
    ("1/(2+cos(x))", "0", "2*pi", "2/3·π·√3"),              # 2π/√(a² − b²)
    ("1/(2+cos(x))", "0", "pi", "1/3·π·√3"),                # salía con un tan(π/2) dentro
    ("1/(2+cos(x))", "0", "4*pi", "4/3·π·√3"),
    ("1/(5+4*sin(x))", "0", "2*pi", "2/3·π"),
    ("1/(2+cos(x))^2", "0", "2*pi", "4/9·π·√3"),            # 2πa/(a² − b²)^{3/2}
    ("1/(1+sin(x)^2)", "0", "2*pi", "π·√2"),
    ("cos(3*x)/(5-4*cos(x))", "0", "2*pi", "1/12·π"),       # (2π/3)·(1/2)³
])
def test_valor_exacto(f, a, b, sale):
    r = _integral(f, a, b)
    assert (r.rows[0]["text"], r.seal["id"]) == (sale, "ok")


@pytest.mark.parametrize(("p", "q", "r", "tramo"), [(p, q, r, t) for (p, q, r), t in itertools.product(((3, -2, 2), (5, 1, 2), (3, 1, 0)), (("0", "2*pi"), ("-pi", "pi"), ("pi/2", "2*pi"), ("1", "7")))])
def test_contra_simpson(p, q, r, tramo):
    f = f"1/({p}+({q})*cos(x)+{r}*sin(x))"
    e, (a, b) = mx.parse(f), (float(mx.valor_real(mx.parse(t), {})) for t in tramo)
    h = (b - a) / 400
    simpson = h / 3 * sum((1 if k in (0, 400) else 4 if k % 2 else 2) * mx.valor_real(e, {"x": a + k * h}) for k in range(401))
    res = _integral(f, *tramo)
    assert res.seal["id"] == "ok" and "tan(1/2·π)" not in res.rows[0]["text"]
    assert float(res.approx.replace(",", ".")) == pytest.approx(simpson, abs=1e-6)


def test_la_que_diverge_sigue_divergiendo():
    assert _integral("1/(1+cos(x))", "0", "pi").rows[0]["text"] == "diverge"


@pytest.mark.parametrize(("texto", "sale"), [
    ("∫ dx/(x*ln(x))", "ln|ln(x)|"),                        # la d se leía como una letra: salía Ei(ln x)·d
    ("∫ x dx/(x^2+1)", "1/2·ln(x² + 1)"), ("∫ (x+1) dx/x", "ln|x| + x"), ("∫ -dx/x^2", "1/x"), ("∫ 3dx/x", "3·ln|x|"),
    ("∫₀¹ dx/(1+x²)", "1/4·π"), ("∫_1^∞ dx/x²", "converge y vale 1"),
    ("∫ 1/(1+sin(x)^2) dx", "arctan(2·tan(x)/√2)/√2"),
])
def test_la_diferencial_arriba(texto, sale):
    assert _sale(texto) == [sale]


def test_si_no_se_sabe_a_que_multiplica_no_se_propone():
    assert math_detect.detect("∫ x+1 dx/x") == []


@pytest.mark.parametrize(("texto", "sale"), [
    ("z^3=-8i", ["z = √3 - i", "z = 2i", "z = -√3 - i"]), ("z^2+(1-i)z-i=0", ["z = i", "z = -1"]),
    ("i*z+2=3i", ["z = 3 + 2i"]), ("z^2-2z+1+2i=0", ["z = 2 - i", "z = i"]), ("z^2+2i*z-1=0", ["z = -i"]),
])
def test_ecuaciones_con_numeros_complejos(texto, sale):
    assert _sale(texto) == sale


def test_una_de_grado_tres_completa_se_rechaza():
    with pytest.raises(Exception, match="grado 1 y 2"):
        math_solver.solve("complejo", {"calculo": "ecuacion", "ecuacion": "z^3+i*z=1"})


@pytest.mark.parametrize(("texto", "sale"), [
    ("e^(A*t) con A=[0 1;-1 0]", ["[cos(t), sen(t); -sen(t), cos(t)]"]),
    ("centro de masas de la región entre y=x^2 e y=x", ["1/2", "2/5", "1/6"]),
    ("centroide de la región encerrada entre x^2 y 2x", ["1", "8/5", "4/3"]),     # da igual cuál va por encima
])
def test_otras_maneras_de_pedirlo(texto, sale):
    assert _sale(texto) == sale


def test_la_base_del_nucleo():
    assert math_detect.detect("base del núcleo de [1 2 3;2 4 6]")[0].entry["calculo"] == "nucleo"
