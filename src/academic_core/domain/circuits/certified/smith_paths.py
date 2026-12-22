"""Certified points of the single-stub matching paths drawn on the Smith chart.

Added 2026-12-22 (SignalsLab SIG-GAP-07).  Inputs (the float Gamma_L, stub
distance and admittance) are read as exact rationals; each component of each
point is the double nearest to the exact value of its formula.

Path: n points rotating along the line, Gamma_L * exp(-j 4 pi s), s from 0 to d,
then n - 1 points removing the reactive part: (1 - y)/(1 + y) with
y = 1 + j b (1 - k/(n-1)) in shunt, or (z - 1)/(z + 1) with z = 1 + j x(...) in
series.
"""
from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
from typing import List

from academic_core.domain.circuits.certified.correct_rounding import certify_all
from academic_core.domain.circuits.certified.rigorous_interval import Iv, _alt_series, _pi_fixed, sin_cos_pi_iv

__all__ = ["matching_path"]


def _rotated(gr: Fraction, gi: Fraction, s: Fraction, p: int):
    sin, cos = sin_cos_pi_iv(4 * s, p)          # exp(-j 4 pi s) = cos(4 pi s) - j sin(4 pi s)
    return cos * gr + sin * gi, cos * gi - sin * gr


#: binary places of the integer fast path (the rigorous fall-back takes over when it cannot decide)
_BITS = 128


@lru_cache(maxsize=1)
def _pi_scaled():
    return _pi_fixed(_BITS)


def _sin_cos_fixed(s: Fraction):
    """(sin 4πs, cos 4πs, err) as integers in units of 2^-_BITS, with |value − exact| <= err."""
    r = 4 * s
    num, den = r.numerator, r.denominator
    n = (4 * num + den) // (2 * den)            # a nearest integer to 2r: f = r − n/2 has |f| <= 1/4
    f_num = 2 * num - n * den                   # f = f_num / (2·den)
    one = 1 << _BITS
    if f_num == 0:
        sin, cos, err = 0, one, 0
    else:
        pi, pi_err = _pi_scaled()
        a = abs(f_num)
        y = pi * a // (2 * den)                 # π·|f|, off by at most pi_err/4 + 1
        y_err = pi_err + 2
        sin, sin_err = _alt_series(y, _BITS, _BITS, y, 6, lambda k: (2 * k + 2) * (2 * k + 3))
        cos, cos_err = _alt_series(y, _BITS, _BITS, one, 2, lambda k: (2 * k + 1) * (2 * k + 2))
        err = max(sin_err, cos_err) + y_err     # sin and cos are 1-Lipschitz
        if f_num < 0:
            sin = -sin
    sin, cos = ((sin, cos), (cos, -sin), (-sin, -cos), (-cos, sin))[n % 4]
    return sin, cos, err


def _decide(value: int, err: int, den: int):
    """The double nearest to every number of [value − err, value + err]/den, or None.  Python's integer
    true division is correctly rounded and rounding is monotone, so equal ends settle it."""
    if err == 0:
        return value / den
    if -err <= value <= err:
        return None                             # the sign (or a zero) is not settled
    low, high = (value - err) / den, (value + err) / den
    return low if low == high else None


def _rotated_float(gr: Fraction, gi: Fraction, s: Fraction) -> complex:
    """Γ·exp(−j4πs), correctly rounded in both components."""
    sin, cos, err = _sin_cos_fixed(s)
    scale = max(gr.denominator, gi.denominator)  # both are powers of two
    a, b = gr.numerator * (scale // gr.denominator), gi.numerator * (scale // gi.denominator)
    bound, den = (abs(a) + abs(b)) * err, scale << _BITS
    re, im = _decide(cos * a + sin * b, bound, den), _decide(cos * b - sin * a, bound, den)
    if re is None or im is None:
        re, im = certify_all(lambda p: _rotated(gr, gi, s, p), 2)
    return complex(re, im)


def matching_path(gamma_l: complex, d_lambda: float, y_d: complex, series: bool, n: int) -> List[complex]:
    gr, gi = Fraction(float(gamma_l.real)), Fraction(float(gamma_l.imag))
    d = Fraction(float(d_lambda))
    steps = max(1, n - 1)
    path: List[complex] = []
    for k in range(n):
        path.append(_rotated_float(gr, gi, Fraction(k, steps) * d))

    ar, ai = Fraction(float(y_d.real)), Fraction(float(y_d.imag))
    if series:                                  # z = 1/y_d; 1 + 0j if y_d is (numerically) zero
        q = ar * ar + ai * ai
        ar, ai = (ar / q, -ai / q) if q > Fraction(1, 10 ** 24) else (Fraction(1), Fraction(0))
    for k in range(1, n):
        x_num, x_den = ai.numerator * (steps - k), ai.denominator * steps
        # (1-(1+jx))/(1+(1+jx)) = (-x^2 - 2jx)/(4 + x^2); the series form is its negative
        den = 4 * x_den * x_den + x_num * x_num
        re, im = -x_num * x_num, -2 * x_num * x_den
        if series:
            re, im = -re, -im
        path.append(complex(re / den, im / den))  # exact integers: correctly rounded division
    return path
