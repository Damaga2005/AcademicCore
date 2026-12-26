# SPDX-License-Identifier: MIT
"""Límites con otras letras en la función o en el punto: contra la función evaluada muy cerca, y contra derivadas conocidas."""

from __future__ import annotations

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import limite_con_letras as L
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.errors import AcademicCoreError


@pytest.mark.parametrize(("frase", "sale"), [
    ("limite de (x²-a²)/(x-a) cuando x tiende a a", "2·a"), ("limite de (x³-a³)/(x-a) cuando x tiende a a", "3·a²"), ("limite de (sen(x)-sen(a))/(x-a) cuando x tiende a a", "cos(a)"),
    ("limite de (√x-√a)/(x-a) cuando x tiende a a", "1/(2·√a)"), ("limite de ((x+h)²-x²)/h cuando h tiende a 0", "2·x"), ("limite de (1/(x+h)-1/x)/h cuando h tiende a 0", "-1/x²"),
    ("limite de (sen(x+h)-sen(x))/h cuando h tiende a 0", "cos(x)"), ("limite de x²+1 cuando x tiende a a", "a² + 1"), ("limite de (e^(ax)-1)/x cuando x tiende a 0", "a"), ("limite de (a^x-1)/x cuando x tiende a 0", "ln(a)"),
    ("limite de sen(ax)/sen(bx) cuando x tiende a 0", "a/b"), ("limite de (1-cos(ax))/x² cuando x tiende a 0", "a²/2"), ("limite de sen(ax)/x cuando x tiende a 0", "a"), ("limite de (x^n-1)/(x-1) cuando x tiende a 1", "n"),
    ("limite de 1/(x-a)² cuando x tiende a a", "+∞"), ("limite de 1/(x-a) cuando x tiende a a", "por la izquierda -∞, por la derecha +∞"),
])
def test_limits(frase, sale):
    g = detect(frase)[0]
    r = solve(g.op, g.entry)
    assert (r.rows[0]["text"], r.seal["id"]) == (sale, "ok")


def test_one_side():
    r = solve("limite", {"expr": "1/(x-a)", "var": "x", "punto": "a", "lado": "-"})
    assert r.rows[0]["text"] == "-∞"


def test_the_sign_is_not_guessed():
    with pytest.raises(AcademicCoreError, match="signo depende de las letras"):
        solve("limite", {"expr": "b/(x-a)", "var": "x", "punto": "a"})


@pytest.mark.parametrize(("f", "punto", "bueno", "malo"), [("(x^2-a^2)/(x-a)", "a", "2*a", "a"), ("sin(a*x)/x", "0", "a", "1"), ("(1-cos(a*x))/x^2", "0", "a^2/2", "a^2")])
def test_the_check_catches_a_wrong_answer(f, punto, bueno, malo):
    p = mvexpr_parser.parse
    assert L.comprueba(p(f), "x", p(punto), p(bueno), ["a"]) is True
    assert L.comprueba(p(f), "x", p(punto), p(malo), ["a"]) is False
