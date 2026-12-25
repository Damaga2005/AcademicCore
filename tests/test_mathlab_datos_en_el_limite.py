# SPDX-License-Identifier: MIT
"""Datos en el límite que rompían la cuenta: la raíz del cero complejo y una letra de más en los puntos críticos."""

from __future__ import annotations

import pytest

from academic_core.application.math_solver import solve
from academic_core.errors import AcademicCoreError


@pytest.mark.parametrize("text", ["√(0i)", "(0i)^(1/3)", "(0i)^2"])
def test_the_roots_of_zero(text):
    assert solve("complejo", text).rows[0]["text"] == "0"


def test_the_logarithm_of_zero_is_refused():
    with pytest.raises(AcademicCoreError, match="logaritmo"):
        solve("complejo", "ln(0i)")


def test_a_letter_too_many_is_refused():
    with pytest.raises(AcademicCoreError, match="aparece k"):
        solve("multivar", {"calculo": "criticos", "expr": "x^3 + k", "vars": ["x", "y"]})
