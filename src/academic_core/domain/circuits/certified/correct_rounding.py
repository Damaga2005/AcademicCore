"""Correctly rounded binary64 results, certified per call (Ziv's strategy).

Added 2026-12-21 (SignalsLab SIG-GAP-07, third round).  ``certify(enclose)`` asks
``enclose(p)`` for a rigorous interval [lo, hi] that contains the exact value y
(``rigorous_interval``), at increasing precision p.  Round-to-nearest-even is
monotone, so if RN(lo) == RN(hi) then RN(y) == RN(lo): the returned double is the
correctly rounded exact value (<= ½ ulp, ties to even).  If no precision up to the
cap separates the endpoints (y on, or too close to, a rounding boundary) the call
fails closed with ``CertificationError``: it never returns an uncertified value.

Termination is not proven in general (an exact midpoint of a non-rational
expression would need infinite precision); rational and exactly representable
values come out as point intervals and are decided at once, and an exact zero is
decided once its enclosure lies inside (−2^−1075, 2^−1075), where every value rounds
to ±0.  The sign of a zero result is not certified (−0.0 and +0.0 compare equal).
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Callable, List, Sequence

from academic_core.domain.circuits.certified.rigorous_interval import IntervalError, Iv

__all__ = ["CertificationError", "PRECISIONS", "certify", "certify_all", "round_rational", "round_interval"]

#: decimal digits tried in turn by the Ziv loop
PRECISIONS = (30, 60, 120, 250, 500, 1000)

_MANT = 53
_EMIN = -1074  # exponent of the smallest subnormal (2^-1074)


class CertificationError(ArithmeticError):
    """No precision up to the cap certified the correctly rounded value (fail closed)."""


def round_rational(q) -> float:
    """Round-to-nearest-even of an exact rational to binary64 (overflow → ±inf, gradual underflow).

    Pure integer implementation, independent of the platform's division."""
    q = Fraction(q)
    if q == 0:
        return 0.0
    neg = q < 0
    n, d = abs(q.numerator), q.denominator

    def mant(e):  # floor(n / (d·2^e)) and the remainder test against the half
        if e >= 0:
            den = d << e
            m, r = divmod(n, den)
        else:
            den = d
            m, r = divmod(n << -e, d)
        return m, r, den

    e = n.bit_length() - d.bit_length() - _MANT
    m, r, den = mant(e)
    while m >= (1 << _MANT):
        e += 1
        m, r, den = mant(e)
    while m < (1 << (_MANT - 1)):
        e -= 1
        m, r, den = mant(e)
    if e < _EMIN:  # subnormal range: fixed exponent, fewer significant bits
        e = _EMIN
        m, r, den = mant(e)
    if 2 * r > den or (2 * r == den and (m & 1)):
        m += 1
    if m == (1 << _MANT):
        m >>= 1
        e += 1
    if m and e + m.bit_length() > 1024:
        return -math.inf if neg else math.inf
    out = math.ldexp(float(m), e)  # m < 2^53: exact
    return -out if neg else out


def round_interval(x: Iv):
    """The common rounding of both endpoints, or None if they round differently."""
    a, b = round_rational(x.lo), round_rational(x.hi)
    if a != b:
        return None
    if b == 0:
        return -0.0 if x.hi < 0 else 0.0
    return b


def certify(enclose: Callable[[int], Iv], precisions: Sequence[int] = PRECISIONS) -> float:
    """Correctly rounded value of the quantity that ``enclose(p)`` encloses, or CertificationError."""
    last = None
    for p in precisions:
        try:
            x = enclose(p)
        except IntervalError as exc:
            last = exc
            continue
        r = round_interval(x)
        if r is not None:
            return r
    raise CertificationError(f"value not certified up to {precisions[-1]} digits ({last!r})")


def certify_all(enclose: Callable[[int], Sequence[Iv]], count: int,
                precisions: Sequence[int] = PRECISIONS) -> List[float]:
    """Like ``certify`` for several quantities computed together; each is fixed once its endpoints agree."""
    out: List = [None] * count
    last = None
    for p in precisions:
        try:
            xs = enclose(p)
        except IntervalError as exc:
            last = exc
            continue
        for i, x in enumerate(xs):
            if out[i] is None and x is not None:
                out[i] = round_interval(x)
        if all(v is not None for v in out):
            return out
    raise CertificationError(f"{sum(v is None for v in out)} of {count} values not certified up to "
                             f"{precisions[-1]} digits ({last!r})")
