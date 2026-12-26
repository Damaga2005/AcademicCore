# SPDX-License-Identifier: MIT
"""Σ de términos con (número)ⁿ. Oráculo: sumar los términos, que caen deprisa. Σ (1/4)ⁿ/(2n+1) daba arctan(−1/4), y vale ln 3 (encontrado el 2026-12-26)."""

from __future__ import annotations

import math
import re

import pytest

from academic_core.application.math_solver import solve

TERMS = ("1/(2n+1)", "1/(n+1)", "1/(n+2)", "1/n!", "1", "n", "(2n+1)")
RATES = ("(1/4)^n", "(-1/4)^n", "(1/3)^n", "(-2/3)^(2n+1)", "(1/2)^(2n)", "3^n/4^(2n)")


def _direct(term: str, n0: int) -> float:
    python = re.sub(r"(?<=\d)(?=n)", "*", term).replace("n!", "math.factorial(n)").replace("^", "**")
    return math.fsum(eval(python, {"math": math, "n": n}) for n in range(n0, n0 + 120))          # noqa: S307 (los textos son los de arriba)


@pytest.mark.parametrize("rate", RATES)
@pytest.mark.parametrize("term", TERMS)
@pytest.mark.parametrize("n0", [0, 2])
def test_the_closed_form_is_what_the_terms_add_up_to(rate, term, n0):
    text = f"{rate}*{term}" if not term.startswith("1/") else f"{rate}/{term[2:]}"
    said = solve("serie", {"calculo": "suma", "termino": text, "n0": n0}).rows[0]["text"]
    number = re.search(r"≈ (-?[\d,]+)", said)
    value = float(number[1].replace(",", ".")) if number else eval(said)                         # noqa: S307 (una fracción)
    assert value == pytest.approx(_direct(text, n0), rel=1e-9, abs=1e-11), said


@pytest.mark.parametrize("term, said", [
    ("(1/3)^(2n)", "9/8"), ("((-1/3)^n)^2", "9/8"), ("8^n/9^n", "9"), ("(1/3)^n+(1/2)^n", "7/2"), ("(1/4)^n/(2n+1)", "ln(3) ≈ 1,09861228867"), ("1/(5^n*(n+1))", "-5·ln(4/5) ≈ 1,11571775657"),
])
def test_it_is_written_in_the_simple_way(term, said):
    assert solve("serie", {"calculo": "suma", "termino": term, "n0": 0}).rows[0]["text"] == said
