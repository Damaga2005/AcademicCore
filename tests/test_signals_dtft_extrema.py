# SPDX-License-Identifier: MIT
"""dtft_extrema (2026-12-20). Oráculo independiente: la DTFT de una secuencia truncada
(N = 4000 muestras, cola < 1e-300) evaluada con numpy en una rejilla densa; además
fronteras del dominio (ROC en el círculo unidad, fuera de él, secuencia compleja)."""
import numpy as np
import pytest
import sympy as sp

from academic_core.domain.signals.dtft_extrema import dtft_magnitude_extrema
from academic_core.domain.signals.errors import SignalsError

n = sp.Symbol("n", integer=True, nonnegative=True)
CASOS = [sp.Rational(4, 5) ** n, sp.Rational(-4, 5) ** n, n * sp.Rational(1, 2) ** n,
         sp.Rational(1, 2) ** n + sp.Rational(-1, 3) ** n, sp.Rational(9, 10) ** n - sp.Rational(1, 5) ** n,
         sp.Rational(1, 100) ** n]


def _oracle(expr):
    k = np.arange(4000, dtype=float)
    x = np.asarray(sp.lambdify(n, expr, "numpy")(k), dtype=float) * np.ones_like(k)
    X = np.abs(np.fft.rfft(x, 40000))  # F = m / 40000, m = 0..20000
    Fg = np.arange(len(X)) / 40000
    return X.max(), Fg[X.argmax()], X.min(), Fg[X.argmin()]


@pytest.mark.parametrize("expr", CASOS)
def test_extrema_match_a_truncated_fft_oracle(expr):
    r = dtft_magnitude_extrema(expr, n)
    vmax, Fmax, vmin, Fmin = _oracle(expr)
    assert r.max_value == pytest.approx(vmax, rel=1e-6)
    assert r.min_value == pytest.approx(vmin, rel=1e-6)
    assert r.max_value >= vmax * (1 - 1e-12) and r.min_value <= vmin * (1 + 1e-12)
    assert r.F_at_max == pytest.approx(Fmax, abs=1e-4) and r.F_at_min == pytest.approx(Fmin, abs=1e-4)


@pytest.mark.parametrize("bad", [sp.Integer(2) ** n, sp.Integer(1) ** n, sp.Integer(-1) ** n, n])
def test_unit_circle_outside_or_on_the_roc_fails_closed(bad):
    with pytest.raises(SignalsError):
        dtft_magnitude_extrema(bad, n)


def test_float_coefficients_are_read_as_their_decimal_value():
    r = dtft_magnitude_extrema(sp.Float(0.8) ** n, n)
    assert r.max_value == pytest.approx(5.0, rel=1e-12) and r.min_value == pytest.approx(1 / 1.8, rel=1e-12)
