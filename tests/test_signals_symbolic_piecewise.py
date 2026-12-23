"""Property tests of symbolic_piecewise against numeric oracles (NumPy
sampling/quadrature on instances), never SymPy checking itself."""

from __future__ import annotations

import numpy as np
import pytest
import sympy as sp

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.symbolic_piecewise import (
    PiecewiseSignal,
    fourier_series_multiplier,
    moving_average_kernel,
)

t = sp.Symbol("t", real=True)
S = sp.Symbol("S", positive=True)
a = sp.Symbol("a", real=True)
SUBS = {S: 1.6, a: -0.7}
DT = 1e-4


def _sample(x: PiecewiseSignal, grid):
    out = np.zeros_like(grid)
    for lo, hi, p in x.pieces:
        f = sp.lambdify(t, p.subs(SUBS), "numpy")
        lo_n, hi_n = float(lo * SUBS[S]), float(hi * SUBS[S])
        m = (grid >= lo_n) & (grid < hi_n)
        out[m] += np.broadcast_to(f(grid[m]), grid[m].shape)
    return out


def _signals():
    r = PiecewiseSignal.rect(a, S / 3, S / 2, t, S)
    tri = PiecewiseSignal.triangle(2, -S / 4, S / 4, t, S)
    ramp = PiecewiseSignal(t, S, [(0, 1, t / S), (1, sp.Rational(3, 2), 3 * t ** 2 / S ** 2)])
    return r, tri, ramp


def test_energy_inner_and_integral_vs_quadrature():
    grid = np.arange(-3.0, 3.0, DT)
    for x in _signals():
        xs = _sample(x, grid)
        assert float(x.energy().subs(SUBS)) == pytest.approx(np.sum(xs ** 2) * DT, rel=2e-3, abs=1e-4)
        assert float(x.integral().subs(SUBS)) == pytest.approx(np.sum(xs) * DT, rel=2e-3, abs=1e-4)
    r, tri, ramp = _signals()
    assert float(r.inner(ramp).subs(SUBS)) == pytest.approx(
        np.sum(_sample(r, grid) * _sample(ramp, grid)) * DT, rel=2e-3, abs=1e-4)


@pytest.mark.parametrize("i,j", [(0, 1), (1, 2), (2, 2), (0, 0)])
def test_convolution_vs_numpy(i, j):
    sigs = _signals()
    x, y = sigs[i], sigs[j]
    grid = np.arange(-3.0, 3.0, DT)
    ref = np.convolve(_sample(x, grid), _sample(y, grid)) * DT
    lag0 = 2 * grid[0]
    c = x.convolve(y)
    for tau in (-0.9, -0.31, 0.0, 0.27, 0.8, 1.9):
        k = int(round((tau - lag0) / DT))
        got = float(c.value_at(sp.nsimplify(tau) / 1.6 * S).subs(SUBS))
        assert got == pytest.approx(ref[k], abs=5e-3)


def test_correlation_convention_and_triangle_sum_reconstruction():
    r, tri, _ = _signals()
    cr = r.correlate(tri)
    # r_xy(tau) = int x(t+tau) y(t) dt, checked at one lag numerically
    grid = np.arange(-3.0, 3.0, DT)
    xs, ys = _sample(r, grid), _sample(tri, grid)
    tau = 0.4
    shift = int(round(tau / DT))
    ref = np.sum(xs[shift:] * ys[:-shift]) * DT
    assert float(cr.value_at(sp.Rational(1, 4) * S).subs(SUBS)) == pytest.approx(ref, abs=5e-3)
    # rect * rect of equal width is a triangle; its triangle expansion rebuilds it
    p = PiecewiseSignal.rect(1, 0, S, t, S)
    ts = p.correlate(p.delayed(S)).as_triangle_sum()
    rebuilt = PiecewiseSignal.zero(t, S)
    for k, c in ts.coeffs.items():
        rebuilt = rebuilt + PiecewiseSignal.triangle(c, k * ts.step, ts.step, t, S)
    for q in (-2, -sp.Rational(3, 2), -1, -sp.Rational(1, 3), 0, 1):
        assert sp.simplify(rebuilt.value_at(q * S) - p.correlate(p.delayed(S)).value_at(q * S)) == 0


def test_fourier_transform_vs_quadrature():
    grid = np.arange(-3.0, 3.0, DT)
    f = sp.Symbol("f", real=True)
    for x in _signals():
        X = x.fourier_transform(f)
        xs = _sample(x, grid)
        for fv in (0.37, 1.3):
            ref = np.sum(xs * np.exp(-2j * np.pi * fv * grid)) * DT
            assert complex(X.subs(SUBS).subs(f, fv)) == pytest.approx(ref, abs=2e-3)


def test_moving_average_multiplier_vs_numeric_average():
    h = sp.Symbol("h", positive=True)
    n = sp.Symbol("n", integer=True, nonzero=True)
    m = fourier_series_multiplier(moving_average_kernel(h, t), n)
    # (A_h e^{j2pi n x})(0) = (1/2h) int_{-h}^{h} e^{j 2 pi n y} dy, numerically
    for hv, nv in ((0.1, 1), (0.3, 2), (0.45, 3)):
        y = np.linspace(-hv, hv, 20001)
        ref = np.trapezoid(np.exp(2j * np.pi * nv * y), y) / (2 * hv)
        assert complex(m.subs({h: hv, n: nv})) == pytest.approx(ref, abs=1e-6)


def test_fail_closed_inputs():
    with pytest.raises(SignalsError):
        PiecewiseSignal.rect(1, sp.sqrt(2) * S, S, t, S)  # centre not a rational multiple
    with pytest.raises(SignalsError):
        PiecewiseSignal.rect(1, 0, -S, t, S)
    with pytest.raises(SignalsError):
        PiecewiseSignal.rect(1, 0, S, t, S).as_triangle_sum()  # discontinuous
    with pytest.raises(SignalsError):
        PiecewiseSignal(t, S, [(0, 1, t ** 2)]).as_triangle_sum()  # not linear
    other = sp.Symbol("U", positive=True)
    with pytest.raises(SignalsError):
        PiecewiseSignal.rect(1, 0, S, t, S) + PiecewiseSignal.rect(1, 0, other, t, other)
    assert PiecewiseSignal.zero(t, S).convolve(PiecewiseSignal.rect(1, 0, S, t, S)).pieces == []


def test_triangle_grid_uses_gcd_of_all_knots_and_period_scaling():
    ts = PiecewiseSignal.triangle(3, S, S, t, S).as_triangle_sum()  # knots 0, S, 2S
    assert sp.simplify(ts.step - S) == 0 and ts.coeffs == {1: 3}
    h = sp.Symbol("h", positive=True)
    n = sp.Symbol("n", integer=True, nonzero=True)
    m2 = fourier_series_multiplier(moving_average_kernel(h, t), n, period=2)
    for hv, nv in ((0.1, 1), (0.3, 3)):
        y = np.linspace(-hv, hv, 20001)
        ref = np.trapezoid(np.exp(2j * np.pi * nv / 2 * y), y) / (2 * hv)
        assert complex(m2.subs({h: hv, n: nv})) == pytest.approx(ref, abs=1e-6)
