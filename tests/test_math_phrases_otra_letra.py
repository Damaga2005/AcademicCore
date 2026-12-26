# SPDX-License-Identifier: MIT
"""El nombre de la variable no cambia el problema: con t, z, s o u sale lo mismo que con x, escrito con esa letra."""

from __future__ import annotations

import re

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve

ASKED = (
    "derivada de x^2*sen(x)", "integral de x*e^x", "integral de x^2 entre 0 y 3", "límite de sen(x)/x cuando x tiende a 0", "transformada de Laplace de x*e^(2x)",
    "transformada de Fourier de e^(-2|x|)", "transformada de Fourier de e^(-x^2)", "serie de Fourier de x en [-pi,pi]", "asíntotas de (x^2+1)/(x-1)", "continuidad de 1/x en 0",
    "¿es derivable |x| en 0?", "factoriza x^3-6x^2+11x-6", "factoriza x^2-1", "resuelve 2^(x+1)=16", "resuelve sen(x)=1/2", "resuelve x^2-5x+6>0", "mcm de x^2-1 y x^2-2x+1",
    "suma de las raíces de x^2+3x+1", "recta tangente a x^2 en x=1", "valor medio de x^2 en [0,3]", "bisección de x^3-x-1 en [1,2]", "residuo de 1/x en 0",
)


def _with(text: str, letter: str) -> str:
    return re.sub(r"(?<![A-Za-zÀ-ÿ])x(?![A-Za-zÀ-ÿ])", letter, text)


def _rows(text: str) -> list[tuple[str, str]]:
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    # «|x|²» de la energía, «f(−x) = f(x)» y «eje X» no son la variable del problema
    return [(x["label"], x["text"]) for x in r.rows if not x["label"].startswith(("energía", "Simetría"))] + [("sello", r.seal["id"])]


@pytest.mark.parametrize("text", ASKED)
@pytest.mark.parametrize("letter", ["t", "z", "s", "u"])
def test_the_letter_does_not_matter(text, letter):
    assert _rows(_with(text, letter)) == [(_with(a, letter), _with(b, letter)) for a, b in _rows(text)]
