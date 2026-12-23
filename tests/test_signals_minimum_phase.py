# SPDX-License-Identifier: MIT
"""Properties of the minimum-phase × all-pass decomposition (engine
``minimum_phase.minimum_phase_allpass``), checked against direct evaluation
of the input factors (independent of the decomposition's root handling)."""
import cmath
import math

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.minimum_phase import minimum_phase_allpass


def _eval_factors(factors, z):
    out = 1.0 + 0j
    for f in factors:
        out *= sum(c * z ** (-k) for k, c in enumerate(f))
    return out


def _eval(fac, z):
    num = sum(c * z ** (-k) for k, c in enumerate(fac.b))
    den = sum(c * z ** (-k) for k, c in enumerate(fac.a))
    return num / den * z ** (-fac.delay)


CASES = [
    ([[1.0, -2.0], [1.0, -0.75]], [[0.0, 1.0], [1.0, -0.5]]),
    ([[1.0, -2.0 * 1.5 * math.cos(1.0), 1.5 ** 2]], [[1.0, -0.9]]),        # complex pair outside
    ([[0.0, 0.0, 3.0, -1.0]], [[1.0, 0.2, 0.3]]),                          # delay 2, zero 1/3·… inside
    ([[1.0, 1.0]], [[1.0, -0.25]]),                                        # zero on the circle stays
]


@pytest.mark.parametrize("num,den", CASES)
def test_product_equals_h_and_parts_are_min_phase_and_unity_all_pass(num, den):
    dec = minimum_phase_allpass(num, den)
    for k in range(24):
        z = cmath.exp(1j * (2 * math.pi * k / 24 + 0.05))
        h = _eval_factors(num, z) / _eval_factors(den, z)
        assert _eval(dec.min_phase, z) * _eval(dec.all_pass, z) == pytest.approx(h, rel=1e-9, abs=1e-9)
        assert abs(_eval(dec.all_pass, z)) == pytest.approx(1.0, abs=1e-9)
        assert abs(_eval(dec.min_phase, z)) == pytest.approx(abs(h), rel=1e-9, abs=1e-9)
    assert all(abs(c) <= 1.0 + 1e-9 for c in dec.min_phase.zeros)
    assert all(abs(p) < 1.0 for p in dec.min_phase.poles + dec.all_pass.poles)
    assert dec.min_phase.delay == 0


def test_rejects_unstable_or_invalid_input():
    for num, den in (([[1.0]], [[1.0, -1.5]]), ([[1.0]], [[1.0, -1.0]]), ([], [[1.0]]),
                     ([[float("nan")]], [[1.0]]), ([[0.0]], [[1.0]])):
        with pytest.raises(SignalsError):
            minimum_phase_allpass(num, den)
