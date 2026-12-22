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
from typing import List

from academic_core.domain.circuits.certified.correct_rounding import certify_all, round_rational
from academic_core.domain.circuits.certified.rigorous_interval import Iv, sin_cos_pi_iv

__all__ = ["matching_path"]


def _rotated(gr: Fraction, gi: Fraction, s: Fraction, p: int):
    sin, cos = sin_cos_pi_iv(4 * s, p)          # exp(-j 4 pi s) = cos(4 pi s) - j sin(4 pi s)
    return cos * gr + sin * gi, cos * gi - sin * gr


def matching_path(gamma_l: complex, d_lambda: float, y_d: complex, series: bool, n: int) -> List[complex]:
    gr, gi = Fraction(float(gamma_l.real)), Fraction(float(gamma_l.imag))
    d = Fraction(float(d_lambda))
    steps = max(1, n - 1)
    path: List[complex] = []
    for k in range(n):
        s = Fraction(k, steps) * d
        re, im = certify_all(lambda p: _rotated(gr, gi, s, p), 2)
        path.append(complex(re, im))

    ar, ai = Fraction(float(y_d.real)), Fraction(float(y_d.imag))
    if series:                                  # z = 1/y_d; 1 + 0j if y_d is (numerically) zero
        q = ar * ar + ai * ai
        ar, ai = (ar / q, -ai / q) if q > Fraction(1, 10 ** 24) else (Fraction(1), Fraction(0))
    for k in range(1, n):
        x = ai * (1 - Fraction(k, steps))
        # (1-(1+jx))/(1+(1+jx)) = (-x^2 - 2jx)/(4 + x^2); the series form is its negative
        den = 4 + x * x
        re, im = -x * x / den, -2 * x / den
        if series:
            re, im = -re, -im
        path.append(complex(round_rational(re), round_rational(im)))
    return path
