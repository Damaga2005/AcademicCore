"""Symbolic piecewise-polynomial continuous-time signals.

A ``PiecewiseSignal`` is a finite-support sum of polynomial pieces whose
breakpoints are *rational multiples of one positive scale symbol* (``T``,
``To``, ``h``...).  That restriction makes the order of breakpoints exact (no
case analysis on symbols) and covers the pulses exams draw: rectangles
``A Pi((t-c)/w)`` and triangles ``A Lambda((t-c)/w)`` with c, w proportional to
the scale.  Amplitudes may be any symbols.

Exact operations:

* sum, scalar product, delay by a multiple of the scale, reflection, product;
* integral, energy, inner product (``integrate`` of polynomials);
* convolution: on every interval between candidate knots (sums of
  breakpoints) the result is a polynomial of degree <= d1 + d2 + 1, so it is
  determined exactly by its values at d+1 lags inside the interval, each an
  exact inner product (Lagrange interpolation, no sampling error);
* correlation with the convention of the UPC solutions,
  ``r_xy(tau) = x(tau) * y(-tau) = int x(t + tau) y(t) dt``;
* decomposition of a continuous piecewise-linear result in the triangle
  basis ``sum_k c_k Lambda((tau - k h)/h)`` (exact: each c_k is the value at a
  knot of the uniform grid);
* Fourier transform ``int x(t) e^{-j 2 pi f t} dt`` (generic branch f != 0).

Exam cases: UPC Parcial 20-12-2023 Ej3 (ES-79), UPC 1er control G30
22-10-2014 Ej3/4 (ES-106), Stanford EE261 2006 Q1 (ES-124).
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import gcd, lcm
from typing import Dict, List, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.symbolic_core import sympy_module


def _ratio(value, scale):
    sp = sympy_module()
    ratio = sp.sympify(value) / scale
    if isinstance(ratio, sp.Rational):  # already what simplify/nsimplify would return
        return ratio
    q = sp.nsimplify(sp.simplify(ratio))
    if not q.is_Rational:
        raise SignalsError(SignalsStatus.INVALID,
                           f"{value} is not a rational multiple of the scale {scale}")
    return sp.Rational(q)


def _surely_nonzero(sp, e, t) -> bool:
    """True only when the expanded ``e`` is a non-zero polynomial in ``t`` with rational coefficients;
    anything else is left to ``simplify``."""
    return (e != 0 and all(a == t or a.is_Rational for a in e.atoms()) and bool(e.is_polynomial(t)))


def _polynomial_integral(sp, p, t, a, b):
    """Exact integral over [a, b] of a polynomial with rational coefficients, rational limits: the
    antiderivative term by term (the same rational number ``integrate`` returns, without its machinery)."""
    return sum((c * (b ** (k + 1) - a ** (k + 1)) / (k + 1) for (k,), c in sp.Poly(p, t).terms()), sp.Integer(0))


class PiecewiseSignal:
    """Pieces ``(lo, hi, poly)``: ``poly(t)`` on ``[lo*S, hi*S)``, zero elsewhere."""

    def __init__(self, t, scale, pieces):
        sp = sympy_module()
        self.t = t
        self.scale = scale
        cleaned = []
        for lo, hi, p in pieces:
            lo, hi = sp.Rational(lo), sp.Rational(hi)
            if hi > lo:
                e = sp.expand(p)
                if _surely_nonzero(sp, e, t) or sp.simplify(p) != 0:
                    cleaned.append((lo, hi, e))
        self.pieces: List[Tuple] = sorted(cleaned, key=lambda x: x[0])

    # ------------------------------------------------------------ constructors
    @classmethod
    def zero(cls, t, scale) -> "PiecewiseSignal":
        return cls(t, scale, [])

    @classmethod
    def rect(cls, amplitude, center, width, t, scale) -> "PiecewiseSignal":
        """``amplitude * Pi((t - center)/width)``."""
        sp = sympy_module()
        c, w = _ratio(center, scale), _ratio(width, scale)
        if w <= 0:
            raise SignalsError(SignalsStatus.INVALID, "width must be positive")
        return cls(t, scale, [(c - w / 2, c + w / 2, sp.sympify(amplitude))])

    @classmethod
    def triangle(cls, amplitude, center, half_width, t, scale) -> "PiecewiseSignal":
        """``amplitude * Lambda((t - center)/half_width)`` (support 2*half_width)."""
        sp = sympy_module()
        c, w = _ratio(center, scale), _ratio(half_width, scale)
        if w <= 0:
            raise SignalsError(SignalsStatus.INVALID, "half width must be positive")
        A = sp.sympify(amplitude)
        cS, wS = c * scale, w * scale
        return cls(t, scale, [(c - w, c, A * (1 + (t - cS) / wS)), (c, c + w, A * (1 - (t - cS) / wS))])

    # ------------------------------------------------------------ structure
    def knots(self) -> List:
        ks = set()
        for lo, hi, _ in self.pieces:
            ks.add(lo)
            ks.add(hi)
        return sorted(ks)

    def _poly_on(self, a, b):
        sp = sympy_module()
        mid = (a + b) / 2  # strictly inside (a, b): never equal to a knot
        total = sp.Integer(0)
        for lo, hi, p in self.pieces:
            if lo <= mid < hi:
                total += p
        return total

    def _rebuild(self, knots, fn) -> "PiecewiseSignal":
        out = []
        for a, b in zip(knots[:-1], knots[1:]):
            out.append((a, b, fn(a, b)))
        return PiecewiseSignal(self.t, self.scale, out)

    def _check(self, other):
        if other.t != self.t or other.scale != self.scale:
            raise SignalsError(SignalsStatus.INVALID, "signals must share the variable and the scale")

    def __add__(self, other: "PiecewiseSignal") -> "PiecewiseSignal":
        self._check(other)
        ks = sorted(set(self.knots()) | set(other.knots()))
        return self._rebuild(ks, lambda a, b: self._poly_on(a, b) + other._poly_on(a, b))

    def __sub__(self, other: "PiecewiseSignal") -> "PiecewiseSignal":
        return self + other.scaled(-1)

    def scaled(self, c) -> "PiecewiseSignal":
        sp = sympy_module()
        return PiecewiseSignal(self.t, self.scale, [(lo, hi, sp.sympify(c) * p) for lo, hi, p in self.pieces])

    def delayed(self, d) -> "PiecewiseSignal":
        """x(t - d), d a rational multiple of the scale."""
        q = _ratio(d, self.scale)
        dS = q * self.scale
        return PiecewiseSignal(self.t, self.scale, [(lo + q, hi + q, p.subs(self.t, self.t - dS))
                                                    for lo, hi, p in self.pieces])

    def reflected(self) -> "PiecewiseSignal":
        """x(-t)."""
        return PiecewiseSignal(self.t, self.scale, [(-hi, -lo, p.subs(self.t, -self.t))
                                                    for lo, hi, p in self.pieces])

    def times(self, other: "PiecewiseSignal") -> "PiecewiseSignal":
        self._check(other)
        ks = sorted(set(self.knots()) | set(other.knots()))
        return self._rebuild(ks, lambda a, b: self._poly_on(a, b) * other._poly_on(a, b))

    def degree(self) -> int:
        sp = sympy_module()
        return max((sp.degree(p, self.t) for _, _, p in self.pieces), default=0)

    # ------------------------------------------------------------ integrals
    def integral(self):
        sp = sympy_module()
        S = self.scale
        total = sp.Integer(0)
        exact = bool(S.is_Rational) if isinstance(S, sp.Basic) else isinstance(S, int)
        for lo, hi, p in self.pieces:
            if exact and _surely_nonzero(sp, p, self.t):
                total += _polynomial_integral(sp, p, self.t, lo * S, hi * S)
            else:
                total += sp.integrate(p, (self.t, lo * S, hi * S))
        return sp.simplify(total)

    def energy(self):
        """int x(t)^2 dt (real-valued signals)."""
        return self.times(self).integral()

    def inner(self, other: "PiecewiseSignal"):
        return self.times(other).integral()

    def average_power(self):
        """Finite support: the average power over the whole line is 0."""
        sp = sympy_module()
        return sp.Integer(0)

    def value_at(self, tau):
        """x(tau) for tau a rational multiple of the scale (right-continuous)."""
        sp = sympy_module()
        q = _ratio(tau, self.scale)
        total = sp.Integer(0)
        for lo, hi, p in self.pieces:
            if lo <= q < hi:
                total += p.subs(self.t, q * self.scale)
        return sp.simplify(total)

    # ------------------------------------------------------------ convolution
    def convolve(self, other: "PiecewiseSignal") -> "PiecewiseSignal":
        """(x * y)(tau) = int x(t) y(tau - t) dt, exact (see module docstring)."""
        sp = sympy_module()
        self._check(other)
        if not self.pieces or not other.pieces:
            return PiecewiseSignal.zero(self.t, self.scale)
        S = self.scale
        cand = sorted({a + b for a in self.knots() for b in other.knots()})
        D = self.degree() + other.degree() + 1
        yr = other.reflected()
        out = []
        for a, b in zip(cand[:-1], cand[1:]):
            pts = []
            for j in range(D + 1):
                q = a + (b - a) * sp.Rational(j + 1, D + 2)
                val = self.inner(yr.delayed(q * S))
                pts.append((q * S, val))
            poly = sp.expand(sp.interpolate(pts, self.t)) if len(pts) > 1 else pts[0][1]
            out.append((a, b, poly))
        return PiecewiseSignal(self.t, S, out)

    def correlate(self, other: "PiecewiseSignal") -> "PiecewiseSignal":
        """r_xy(tau) = x(tau) * y(-tau) = int x(t + tau) y(t) dt."""
        return self.convolve(other.reflected())

    # ------------------------------------------------------------ readings
    def as_triangle_sum(self) -> "TriangleSum":
        """Exact expansion ``sum_k c_k Lambda((t - k h)/h)`` of a continuous
        piecewise-linear signal on the coarsest uniform grid holding its knots."""
        sp = sympy_module()
        if self.degree() > 1:
            raise SignalsError(SignalsStatus.NOT_FOUND, "not piecewise linear")
        ks = self.knots()
        if not ks:
            return TriangleSum(self.scale, {}, self.t)
        for k in ks:  # continuity at every knot
            left = self._poly_on(k - sp.Rational(1, 10**9), k).subs(self.t, k * self.scale)
            right = self._poly_on(k, k + sp.Rational(1, 10**9)).subs(self.t, k * self.scale)
            if sp.simplify(left - right) != 0:
                raise SignalsError(SignalsStatus.NOT_FOUND, "piecewise-linear signal is not continuous")
        fr = [Fraction(int(k.p), int(k.q)) for k in ks]
        num = 0
        den = 1
        for f in fr:
            num = gcd(num, f.numerator)
            den = lcm(den, f.denominator)
        hq = sp.Rational(num, den) if num else sp.Rational(1)
        coeffs: Dict[int, object] = {}
        kmin, kmax = int(ks[0] / hq), int(ks[-1] / hq)
        for k in range(kmin, kmax + 1):
            v = self.value_at(k * hq * self.scale)
            if v != 0:
                coeffs[k] = v
        return TriangleSum(sp.simplify(hq * self.scale), coeffs, self.t)

    def fourier_transform(self, f):
        """X(f) = int x(t) e^{-j 2 pi f t} dt (generic branch, f != 0)."""
        sp = sympy_module()
        S = self.scale
        total = sp.Integer(0)
        for lo, hi, p in self.pieces:
            total += sp.integrate(p * sp.exp(-2 * sp.pi * sp.I * f * self.t), (self.t, lo * S, hi * S),
                                  conds="none")
        return sp.simplify(total)


@dataclass(frozen=True)
class TriangleSum:
    """``sum_k coeffs[k] * Lambda((t - k*step)/step)``."""

    step: object
    coeffs: Dict[int, object]
    t: object


def moving_average_kernel(half_width, t, scale=None) -> PiecewiseSignal:
    """Kernel of ``(A_h f)(x) = 1/(2h) int_{x-h}^{x+h} f``: ``(1/2h) Pi(t/(2h))``
    (the operator is the convolution of f with this kernel, which is even)."""
    sp = sympy_module()
    h = sp.sympify(half_width)
    S = h if scale is None else scale
    return PiecewiseSignal.rect(1 / (2 * h), 0, 2 * h, t, S)


def fourier_series_multiplier(kernel: PiecewiseSignal, harmonic, period=1):
    """Factor that convolving a period-``period`` signal with ``kernel`` applies
    to its coefficient c_n: ``K(n / period)`` (generic branch, n != 0)."""
    sp = sympy_module()
    return sp.simplify(kernel.fourier_transform(sp.sympify(harmonic) / sp.sympify(period)))
