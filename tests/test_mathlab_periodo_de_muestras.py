# SPDX-License-Identifier: MIT
"""El periodo de una secuencia no es el de la función: sen(3πn/4) se repite cada 8 muestras, no cada 8/3. Oráculo: repetir la cuenta con enteros."""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve


def _rows(text):
    g = detect(text)[0]
    return {r["label"]: r["text"] for r in solve(g.op, g.entry).rows}


@pytest.mark.parametrize("p, q", [(1, 8), (3, 8), (5, 12), (2, 5), (7, 4), (6, 9)])
def test_one_cosine(p, q):
    samples = [math.cos(2 * math.pi * Fraction(p * n % q, q)) for n in range(4 * q)]
    N = next(N for N in range(1, q + 1) if all(math.isclose(samples[n], samples[n + N], abs_tol=1e-12) for n in range(2 * q)))
    assert f"se repite cada {N} muestras" in _rows(f"Periodo de cos(2π·{p}·n/{q})").values()


@pytest.mark.parametrize("text, said", [
    ("¿Es periódica x[n] = cos(2πn/8) + sin(πn/3)?", "se repite cada 24 muestras"),                    # mcm(8, 6)
    ("¿Es periódica cos(3n)?", "no es periódica (ningún número entero de muestras es un número entero de periodos)"),
    ("periodo de sin(πn)", "se repite cada muestra: es constante"),
])
def test_other_sequences(text, said):
    assert said in _rows(text).values()


def test_a_function_of_x_says_nothing_about_samples():
    assert not any("muestra" in v for v in _rows("¿Es periódica sen(2x)?").values())
    assert detect("¿Es periódica la señal?") == []


@pytest.mark.parametrize("a", [Fraction(1, 2), Fraction(2, 3), Fraction(-1, 3)])
def test_the_energy_of_a_decaying_sequence(a):
    g = detect(f"Energía de la señal x[n] = ({a})^n u[n]")[0]
    assert solve(g.op, g.entry).rows[0]["text"] == str(1 / (1 - a * a))
