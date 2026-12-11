# SPDX-License-Identifier: MIT
"""Paris con Y(a) variable (capa ORACULO): oráculo Simpson float independiente."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    fatigue_paris_life,
    fatigue_paris_life_variable_y,
)


def _numeric_life(ai, ac, d_sigma, coef_c, exponent_m, coeffs, steps=20000):
    def y_at(a):
        return sum(c * a**k for k, c in enumerate(coeffs))

    lo, hi = math.log(ai), math.log(ac)
    h = (hi - lo) / steps
    total = 0.0
    for i in range(steps + 1):
        a = math.exp(lo + i * h)
        dk = y_at(a) * d_sigma * math.sqrt(math.pi * a)
        integrand = a / (coef_c * dk**exponent_m)
        weight = 1.0 if i in (0, steps) else (4.0 if i % 2 else 2.0)
        total += weight * integrand
    return total * h / 3.0


def test_paris_variable_y_contra_simpson():
    ai, ac, dsig, coef_c, expo = 0.001, 0.02, 200.0, 3e-11, 3.2
    coeffs = (1.1, 3.0, 50.0)  # Y(a) = 1.1 + 3a + 50a²
    r = fatigue_paris_life_variable_y(
        initial_crack_m=D("0.001"), critical_crack_m=D("0.02"),
        stress_range_mpa=D(200), paris_coefficient=D("3e-11"),
        paris_exponent=D("3.2"),
        y_coefficients=(D("1.1"), D(3), D(50)))
    numeric = _numeric_life(ai, ac, dsig, coef_c, expo, coeffs)
    assert abs(float(r.cycles) / numeric - 1) < 1e-5
    assert not r.stopped_at_threshold


def test_paris_variable_y_constante_reproduce_analitica():
    r_var = fatigue_paris_life_variable_y(
        initial_crack_m=D("0.001"), critical_crack_m=D("0.01"),
        stress_range_mpa=D(200), paris_coefficient=D("3e-11"),
        paris_exponent=D("3.2"), y_coefficients=(D("1.12"),))
    r_const = fatigue_paris_life(
        initial_crack_m=D("0.001"), critical_crack_m=D("0.01"),
        stress_range_mpa=D(200), paris_coefficient=D("3e-11"),
        paris_exponent=D("3.2"), geometry_factor=D("1.12"))
    assert abs(float(r_var.cycles) / float(r_const.cycles) - 1) < 1e-5


def test_paris_variable_y_umbral_y_dominio():
    r = fatigue_paris_life_variable_y(
        initial_crack_m=D("0.001"), critical_crack_m=D("0.01"),
        stress_range_mpa=D(50), paris_coefficient=D("3e-11"),
        paris_exponent=D("3.2"), y_coefficients=(D(1),),
        threshold_delta_k_mpa_sqrt_m=D(5))
    assert float(r.cycles) == 0.0
    assert r.stopped_at_threshold
    with pytest.raises(ControlError):  # sin coeficientes
        fatigue_paris_life_variable_y(
            initial_crack_m=D("0.001"), critical_crack_m=D("0.01"),
            stress_range_mpa=D(200), paris_coefficient=D("3e-11"),
            paris_exponent=D("3.2"), y_coefficients=())
    with pytest.raises(ControlError):  # Y no positiva en el intervalo
        fatigue_paris_life_variable_y(
            initial_crack_m=D("0.001"), critical_crack_m=D("0.01"),
            stress_range_mpa=D(200), paris_coefficient=D("3e-11"),
            paris_exponent=D("3.2"), y_coefficients=(D("-1"),))