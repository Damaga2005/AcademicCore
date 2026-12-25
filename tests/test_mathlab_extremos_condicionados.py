# SPDX-License-Identifier: MIT
"""Qué es cada punto de Lagrange, límites con varias letras, derivadas de torres y recintos con desigualdades. Lo esperado, a mano."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.application.math_text import pretty


def _sale(texto):
    g = math_detect.detect(texto)
    assert g, texto
    return math_solver.solve(g[0].op, g[0].entry)


def _lagrange(f, g, letras):
    r = math_solver.solve("multivar", {"calculo": "lagrange", "expr": f, "ligadura": g, "vars": letras.split(",")})
    return {x["text"].split("): f = ")[0] + ")": x["text"].split(", ")[-1] if "imo" in x["text"] else "" for x in r.rows}


@pytest.mark.parametrize(("f", "g", "letras", "sale"), [
    ("x^2+y^2", "x+y-1", "x,y", {"(1/2, 1/2)": "mínimo relativo"}),
    ("x+y", "x*y-1", "x,y", {"(-1, -1)": "máximo relativo", "(1, 1)": "mínimo relativo"}),                    # x + 1/x
    ("x*y*z", "x+y+z-3", "x,y,z", {"(0, 0, 3)": "ni máximo ni mínimo", "(0, 3, 0)": "ni máximo ni mínimo", "(1, 1, 1)": "máximo relativo", "(3, 0, 0)": "ni máximo ni mínimo"}),
    ("x^2+y^2+z^2", ["x+y+z-1", "x-y-2"], "x,y,z", {"(4/3, -2/3, 1/3)": "mínimo relativo"}),                   # el punto de una recta más cercano al origen
    ("x+2*y", "x^2+y^2-5", "x,y", {"(-1, -2)": "mínimo absoluto", "(1, 2)": "máximo absoluto"}),
    ("x^3", "x-y", "x,y", {"(0, 0)": ""}),                                                                     # la segunda derivada es 0: no se dice nada
    ("x^4", "y", "x,y", {"(0, 0)": ""}),
])
def test_maximo_minimo_o_ninguno(f, g, letras, sale):
    assert _lagrange(f, g, letras) == sale


def test_un_punto_no_regular_no_se_clasifica():
    r = math_solver.solve("multivar", {"calculo": "lagrange", "expr": "x", "ligadura": "y^2-x^3", "vars": ["x", "y"]})
    assert "no regular" in r.rows[0]["text"] and "imo" not in r.rows[0]["text"]


@pytest.mark.parametrize(("f", "punto", "sale", "notas"), [
    ("(1+a/x)^(b*x)", "oo", "exp(a·b)", []), ("(1+a*x)^(b/x)", "0", "exp(a·b)", []),
    ("(a*x+b)/(c*x+d)", "oo", "a/c", ["Si c ≠ 0"]), ("sqrt(x^2+a*x)-sqrt(x^2+b*x)", "oo", "1/2·a - 1/2·b", []),
])
def test_un_limite_con_varias_letras_no_sale_como_dudoso(f, punto, sale, notas):
    """Salía bien y con el sello «Discrepa»: la comprobación no ponía números en las letras."""
    r = math_solver.solve("limite", {"expr": f, "var": "x", "punto": punto})
    assert (r.rows[0]["text"], r.seal["id"], r.notes) == (sale, "ok", notas)


def test_un_limite_mal_dado_con_letras_se_nota():
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from academic_core.domain.circuits.mathlab.calculadoras_limites import _con_numeros_en_las_letras
    from academic_core.domain.circuits.mathlab.limites_motor import Limite

    e = mx.parse("(a*x+b)/(c*x+d)")
    assert _con_numeros_en_las_letras(e, "x", "oo", [1], Limite("b/d", mx.parse("b/d")))[0].verdict == "discrepa"


def test_la_torre_de_potencias():
    """Los números de x^(x^x) crecen tanto que la diferencia finita fallaba y salía «Discrepa»."""
    r = _sale("derivada de x^x^x")
    assert (r.rows[0]["text"], r.seal["id"]) == ("x^x^x·(x^x·(ln(x) + 1)·ln(x) + x^(x - 1))", "ok")


@pytest.mark.parametrize(("texto", "sale"), [
    ("integral doble de x*y en 0<=x<=1, 0<=y<=x", "1/8"),
    ("integral doble de x+y sobre el recinto 0≤x≤1, x²≤y≤x", "3/20"),
    ("integral triple de z con 0<=x<=1, 0<=y<=1-x, 0<=z<=1-x-y", "1/24"),
    ("∫∫ x*y dx dy en D={0<=y<=1, y<=x<=1}", "1/8"),
])
def test_un_recinto_con_desigualdades(texto, sale):
    assert _sale(texto).rows[0]["text"] == sale


@pytest.mark.parametrize("texto", ["integral doble de x*y en 0<=x<=y, 0<=y<=x", "integral doble de x*z en 0<=x<=1, 0<=y<=1"])
def test_un_recinto_que_no_se_entiende_no_se_propone(texto):
    assert math_detect.detect(texto) == []


def test_euler_con_el_cuadrado_escrito_arriba():
    g = math_detect.detect("x²y'' - 2y = 0")
    assert g[0].op == "edo"                                         # se leía como una cónica
    assert math_solver.solve(g[0].op, g[0].entry).rows[0]["text"] == "y = C2/x + C1*x^2 (x > 0)"


def test_las_raices_se_leen_como_en_un_libro():
    assert pretty("raiz(5, 5)*sqrt(2)+sqrt(x+1)") == "⁵√5·√2+√(x+1)"
    assert pretty("sqrt(2)x+sqrt(a)^2") == "√(2)x+√(a)²"            # sin el paréntesis se leería otra cosa
