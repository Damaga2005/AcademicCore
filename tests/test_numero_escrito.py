# SPDX-License-Identifier: MIT
"""``fourier_study.written_number``: las celdas de la tabla de Fourier, sin ``eval``."""

from __future__ import annotations

import math

import pytest

from academic_core.application.fourier_study import written_number


@pytest.mark.parametrize("text,expected", [
    ("3", 3.0), ("-2", -2.0), ("−2/3", -2 / 3), ("0,5", 0.5), ("2π", 2 * math.pi), ("π/2", math.pi / 2),
    ("4/(3·π)", 4 / (3 * math.pi)), ("90°", 90.0), ("1/π**2", 1 / math.pi ** 2), (" +1 ", 1.0),
])
def test_written_values(text, expected):
    assert written_number(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", [
    "", "-", "—", "1/0", "2(3)", "pi pi", "x+1", "__import__('os')", "abs(1)", "1 if 1 else 2", "9**9**9", "2**99", "1j", "(" * 300 + "1",
])
def test_anything_else_is_not_a_number(text):
    assert written_number(text) is None
