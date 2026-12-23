# SPDX-License-Identifier: MIT
"""Extremes of the DTFT magnitude of a causal sequence given as an expression.

Topic: «where is |X(F)| largest/smallest and how large is it» for a sequence
written as in a statement (``a**n`` for ``aⁿu[n]``). The z-transform is taken
symbolically (``symbolic_sequences.z_transform``); the unit circle must lie in
the region of convergence (fails closed otherwise), then ``z = e^{j2πF}`` is
substituted and |X(F)| is scanned on F ∈ [0, ½] (real sequences have an even
magnitude) and refined around the best grid points by golden-section search.

Added 2026-12-20 (SIG-GAP-04, rule-11 rework of ES-25).

Limits: the extremes are found numerically (grid of ``points`` plus refinement);
an extreme narrower than the grid step can be missed. Complex sequences are
rejected (their magnitude is not even in F).
"""
from __future__ import annotations

import cmath  # noqa: F401  (lambdify target)
import math
from dataclasses import dataclass

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.symbolic_core import sympy_module
from academic_core.domain.signals.symbolic_sequences import roc_radius, z_transform
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed


@dataclass(frozen=True)
class DtftMagnitudeExtrema:
    transform: object  # X(z), SymPy
    max_value: float
    F_at_max: float
    min_value: float
    F_at_min: float


def _golden(fun, a: float, b: float, maximize: bool, iters: int = 80) -> float:
    g = (math.sqrt(5.0) - 1.0) / 2.0
    s = -1.0 if maximize else 1.0
    c, d = b - g * (b - a), a + g * (b - a)
    for _ in range(iters):
        if s * fun(c) < s * fun(d):
            b = d
        else:
            a = c
        c, d = b - g * (b - a), a + g * (b - a)
    return (a + b) / 2.0


@fail_closed
def dtft_magnitude_extrema(expr, n, points: int = 4097) -> DtftMagnitudeExtrema:
    """Max and min of |X(F)| (F in [0, 1/2]) of the causal sequence ``expr``(n)."""
    require_finite("dtft_magnitude_extrema", locals(), positive=("points",))
    sp = sympy_module()
    z = sp.Symbol("z")
    expr = sp.nsimplify(sp.sympify(expr), rational=True)  # 0.8 -> 4/5 (closed-form sums)
    zt = z_transform(expr, n, z)
    if zt.roc is not sp.true:
        R = roc_radius(zt.roc, z)
        if not bool(sp.N(R) < 1):
            raise SignalsError(SignalsStatus.INVALID,
                               f"the unit circle is not in the ROC |z| > {R}: the DTFT does not converge")
    F = sp.Symbol("F", real=True)
    XF = zt.expr.subs(z, sp.exp(2 * sp.pi * sp.I * F))
    f = sp.lambdify(F, XF, "cmath")

    def mag(x: float) -> float:
        v = abs(complex(f(x)))
        if not math.isfinite(v):
            raise SignalsError(SignalsStatus.INVALID, "the DTFT is not finite on the unit circle")
        return v

    grid = [0.5 * k / (points - 1) for k in range(points)]
    vals = [mag(x) for x in grid]
    if any(abs(complex(sp.N(expr.subs(n, k))).imag) > 0 for k in range(4)):
        raise SignalsError(SignalsStatus.INVALID, "only real sequences are supported")
    step = grid[1]

    def refine(k: int, maximize: bool):
        a, b = max(0.0, grid[k] - step), min(0.5, grid[k] + step)
        x = _golden(mag, a, b, maximize)
        v = mag(x)
        better = v > vals[k] * (1 + 1e-12) if maximize else v < vals[k] * (1 - 1e-12)
        return (v, x) if better else (vals[k], grid[k])  # keep the grid point on ties

    vmax, Fmax = refine(max(range(points), key=vals.__getitem__), True)
    vmin, Fmin = refine(min(range(points), key=vals.__getitem__), False)
    return DtftMagnitudeExtrema(zt.expr, vmax, Fmax, vmin, Fmin)
