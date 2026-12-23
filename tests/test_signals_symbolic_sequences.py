"""Property tests of symbolic_sequences with *numeric* oracles (NumPy), never
SymPy checking itself: each symbolic result is instantiated and compared with
an independent numeric computation."""

from __future__ import annotations

import builtins
import math

import numpy as np
import pytest
import sympy as sp

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.symbolic_core import equivalent, is_zero, sympy_module
from academic_core.domain.signals.symbolic_sequences import (
    SymbolicSequence,
    estimate_rect_channel,
    pulse_energy,
    pulse_length_for_energy,
    roc_radius,
    z_transform,
)

n = sp.Symbol("n", integer=True)
z = sp.Symbol("z")


def _num(seq: SymbolicSequence, subs, count):
    return np.array([float(seq.value_at(k).subs(subs)) for k in range(count)])


@pytest.mark.parametrize(
    "f, a, g, b, subs",
    [
        (sp.Symbol("p") ** n, 0, sp.Symbol("q") ** n, 2, {"p": 0.7, "q": -0.4}),
        (n, 1, sp.exp(-sp.Symbol("c") * n), 0, {"c": 0.3}),
        (sp.Integer(1), 3, n ** 2, 0, {}),
    ],
)
def test_convolution_matches_numpy(f, a, g, b, subs):
    x = SymbolicSequence.causal(f, n, a)
    h = SymbolicSequence.causal(g, n, b) + SymbolicSequence.impulse(n, coef=2, at=1)
    y = x.convolve(h)
    N = 25
    xs, hs = _num(x, subs, N), _num(h, subs, N)
    ref = np.convolve(xs, hs)[:N]
    assert _num(y, subs, N) == pytest.approx(ref, rel=1e-9, abs=1e-9)


def test_impulse_times_impulse_and_merge():
    s = SymbolicSequence.impulse(n, 3, 2).convolve(SymbolicSequence.impulse(n, -1, 4))
    assert [(i.coef, i.at) for i in s.impulses] == [(-3, 6)]
    m = (SymbolicSequence.causal(n, n, 1) + SymbolicSequence.causal(-n, n, 1)).merged()
    assert m.terms == () and m.impulses == ()


def test_equals_detects_differences():
    alpha = sp.Symbol("alpha", positive=True)
    a = SymbolicSequence.causal(sp.exp(-alpha * n), n, 0)
    assert a.equals(SymbolicSequence.causal(sp.exp(-alpha * n), n, 0))
    assert not a.equals(SymbolicSequence.causal(sp.exp(-alpha * n), n, 1))
    assert not a.equals(SymbolicSequence.causal(sp.exp(-alpha * n) * 2, n, 0))
    assert not a.equals(a + SymbolicSequence.impulse(n, 1, 3))
    # same sequence written with an impulse plus a later term
    b = SymbolicSequence.impulse(n, 1, 0) + SymbolicSequence.causal(sp.exp(-alpha * n), n, 1)
    assert a.equals(b)
    # symbolic starts cannot be decided: fail closed
    L = sp.Symbol("L", integer=True)
    assert not a.equals(SymbolicSequence.causal(sp.exp(-alpha * n), n, L))


def _z_numeric(xs, zz):
    return sum(v * zz ** (-k) for k, v in enumerate(xs))


def test_z_transform_causal_and_polyphase_vs_series():
    c = sp.Symbol("c", positive=True)
    cases = [
        (c ** n, {c: 0.6}),
        (n * c ** n, {c: 0.5}),
        (c ** sp.floor(n / 2), {c: 0.7}),
        ((-1) ** n * c ** sp.floor(n / 3), {c: 0.4}),
    ]
    for expr, subs in cases:
        X = z_transform(expr, n, z)
        R = float(roc_radius(X.roc, z).subs(subs))
        zz = 1.3 * max(R, 0.5) + 0.2
        xs = [float(expr.subs(subs).subs(n, k)) for k in range(400)]
        assert complex(X.expr.subs(subs).subs(z, zz)) == pytest.approx(_z_numeric(xs, zz), rel=1e-9)


def test_z_transform_impulse_train_vs_series_and_roc():
    a = sp.Symbol("a", positive=True)
    k = sp.Symbol("k", integer=True)
    X = z_transform(sp.Sum(a ** k * sp.KroneckerDelta(n, 3 * k + 1), (k, 0, sp.oo)), n, z)
    xs = [0.0] * 400
    for kk in range(130):
        xs[3 * kk + 1] = 0.8 ** kk
    assert complex(X.expr.subs({a: 0.8, z: 1.5})) == pytest.approx(_z_numeric(xs, 1.5), rel=1e-9)
    assert equivalent(roc_radius(X.roc, z), a ** sp.Rational(1, 3))


def test_z_transform_rejects_unsupported_shapes():
    k = sp.Symbol("k", integer=True)
    with pytest.raises(SignalsError):
        z_transform(sp.Sum(n * sp.KroneckerDelta(n, k), (k, 0, sp.oo)), n, z)
    with pytest.raises(SignalsError):
        z_transform(sp.floor(sp.sqrt(2) * n), n, z)
    with pytest.raises(SignalsError):  # z outside Abs
        roc_radius(sp.StrictLessThan(1 / z, 1), z)
    with pytest.raises(SignalsError):  # not a strict inequality
        roc_radius(sp.Eq(sp.Abs(z), 1), z)


def test_pulses_and_rect_channel_vs_numpy():
    L = sp.Symbol("L", positive=True, integer=True)
    assert equivalent(pulse_energy(3, L), 9 * L)
    with pytest.raises(SignalsError):  # amplitud 0: ninguna L da energia 5 (sin solucion)
        pulse_length_for_energy(0, 5, L)
    est = estimate_rect_channel(x_amp=2, x_start=1, y_amp=-0.5, y_start=9, length=L, fm=8000)
    Ln = 6
    x = np.zeros(30)
    x[1:1 + Ln] = 2
    y = np.zeros(30)
    y[9:9 + Ln] = -0.5
    r_yx = np.correlate(y, x, "full")
    lags = np.arange(-29, 30)
    r_x = np.correlate(x, x, "full")
    peak = lags[np.argmax(np.abs(r_yx))]
    assert int(est.delay_samples.subs(L, Ln)) == peak
    assert float(est.rx_peak.subs(L, Ln)) == pytest.approx(r_x.max())
    assert float(est.ryx_peak.subs(L, Ln)) == pytest.approx(r_yx[np.argmax(np.abs(r_yx))])
    assert float(est.attenuation) == pytest.approx(-0.25)
    assert float(est.delay_seconds) == pytest.approx(8 / 8000)


def test_is_zero_fail_closed_and_unavailable(monkeypatch):
    x = sp.Symbol("x")
    assert is_zero(sp.sin(x) ** 2 + sp.cos(x) ** 2 - 1)
    assert not is_zero(x)
    real_import = builtins.__import__

    def fake(name, *a, **kw):
        if name == "sympy":
            raise ImportError("no sympy")
        return real_import(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", fake)
    with pytest.raises(SignalsError) as e:
        sympy_module()
    assert e.value.status is SignalsStatus.UNAVAILABLE
    assert math.isfinite(1.0)


def test_equals_differences_away_from_knots():
    one = SymbolicSequence.causal(1, n, 0)
    # equal at every knot (0 and 3), different only for n >= 5
    later = one + SymbolicSequence.causal((n - 3) * (n - 4), n, 3)
    assert not one.equals(later)
    # equal at the knots 0 and 10 and after them, different strictly inside
    box = one + SymbolicSequence.causal(-1, n, 10)
    bump = SymbolicSequence.causal(1 + n * (n - 10), n, 0) + SymbolicSequence.causal(-1 - n * (n - 10), n, 10)
    assert not box.equals(bump)
    assert box.equals(SymbolicSequence(n, box.terms[::-1]))


def test_numeric_confirmation_of_symbolic_zero():
    from academic_core.domain.signals.symbolic_core import numerically_zero
    xp = sp.Symbol("x", positive=True)
    xr = sp.Symbol("x", real=True)
    # depends on the assumptions: |x| - x is zero only for x > 0
    assert numerically_zero(sp.sqrt(xp ** 2) - xp)
    assert not numerically_zero(sp.Abs(xr) - xr)
    assert not numerically_zero(sp.sin(xr) ** 2 - sp.cos(xr) ** 2)  # not an identity
    assert numerically_zero(sp.sin(xr) ** 2 + sp.cos(xr) ** 2 - 1)
    m = sp.Symbol("m", integer=True, positive=True)
    assert numerically_zero(sp.sin(sp.pi * m))
    assert not numerically_zero(sp.sin(sp.pi * m / 2) - 1)  # m = 2 -> -1, m = 4 -> -1...
    # nothing evaluates -> fail closed
    assert not numerically_zero(sp.zoo * xp)
    # constant expressions
    assert numerically_zero(sp.pi - sp.pi) and not numerically_zero(sp.Rational(1, 10**6))


def test_equivalent_rejects_a_false_symbolic_zero(monkeypatch):
    import academic_core.domain.signals.symbolic_core as core
    xr = sp.Symbol("x", real=True)
    monkeypatch.setattr(core, "is_zero", lambda e: True)  # simulated simplifier bug
    assert core.equivalent(xr + 1, xr + 1)
    assert not core.equivalent(xr, xr + 1)


def test_numeric_confirmation_needs_evaluable_points():
    from academic_core.domain.signals.symbolic_core import numerically_zero
    g = sp.Function("signals_undefined_probe_fn")
    assert not numerically_zero(g(sp.Symbol("x", positive=True)))  # never evaluates
