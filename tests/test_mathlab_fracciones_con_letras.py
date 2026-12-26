# SPDX-License-Identifier: MIT
"""Fracciones, potencias y logaritmos con varias letras: contra ``fractions.Fraction`` y ``math`` con números en las letras."""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import fracciones_con_letras as F
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser


def _al_azar(rnd: random.Random, hondo: int) -> str:
    if hondo == 0:
        return rnd.choice(["a", "b", "c", "2", "3", "(a+b)", "(a-c)"])
    x, y = _al_azar(rnd, hondo - 1), _al_azar(rnd, rnd.randint(0, hondo - 1))
    return f"({x}{rnd.choice('+-*//')}{y})"


def test_random_fractions_keep_their_value():
    rnd = random.Random(5)
    hechas = 0
    for _ in range(400):
        texto = _al_azar(rnd, 3)
        e = mvexpr_parser.parse(texto)
        try:
            r = F.una_sola(e)
        except Exception as exc:                            # noqa: BLE001 - solo se admite el aviso de que es demasiado grande
            assert "UNSUPPORTED" in str(exc), (texto, exc)
            continue
        if r is None:
            continue
        for a, b, c in ((Fraction(7, 3), Fraction(5, 2), Fraction(11, 7)), (Fraction(-3, 5), Fraction(13, 4), Fraction(2, 9))):
            try:
                debe = eval(texto.replace("2", "Fraction(2)").replace("3", "Fraction(3)"), {"a": a, "b": b, "c": c, "Fraction": Fraction})      # noqa: S307 - lo escribe esta prueba
            except ZeroDivisionError:
                continue
            sale = mvexpr_evaluacion_especiales.valor_real(r[0], {"a": float(a), "b": float(b), "c": float(c)})
            assert sale == pytest.approx(float(debe), rel=1e-9, abs=1e-9), texto
            hechas += 1
    assert hechas > 200


@pytest.mark.parametrize(("frase", "sale"), [
    ("simplifica 1/(1/R1+1/R2)", "R1·R2/(R1 + R2)"), ("a/b + c/d", "(a·d + b·c)/(b·d)"), ("simplifica (a/b)/(c/d)", "a·d/(b·c)"), ("simplifica (1/a-1/b)/(a-b)", "-1/(a·b)"), ("simplifica (a+b)/(a²-b²)", "1/(a - b)"),
    ("simplifica a^m·a^n", "a^(m + n)"), ("simplifica a^m/a^n", "a^(m - n)"), ("simplifica (x^a)^b", "x^(a·b)"), ("simplifica ln(ab)-ln(b)", "ln(a)"), ("simplifica ln(a)+ln(b)-ln(ab)", "0"),
])
def test_as_in_class(frase, sale):
    g = detect(frase)[0]
    r = solve(g.op, g.entry)
    assert (r.rows[0]["text"], r.seal["id"]) == (sale, "ok")


def test_what_cannot_be_zero_is_said():
    g = detect("simplifica 1/(1/R1+1/R2)")[0]
    assert set(solve(g.op, g.entry).notes) == {"Donde R1 ≠ 0", "Donde R2 ≠ 0"}


@pytest.mark.parametrize(("frase", "trozo"), [("my''+ky=0", "sqrt(k/m)"), ("Li'+Ri=V", "V/R"), ("Lq''+q/C=0", "1/(C*L)")])
def test_equations_of_physics_written_together(frase, trozo):
    g = detect(frase)[0]
    r = solve(g.op, g.entry)
    assert r.seal["id"] == "ok" and trozo in r.rows[0]["text"]
