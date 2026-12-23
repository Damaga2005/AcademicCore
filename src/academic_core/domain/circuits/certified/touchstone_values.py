"""Certified Touchstone values: reading MA/DB and Y/Z/H/G files, writing MA/DB text.

Added 2026-12-22 (SignalsLab SIG-GAP-07).  Read side: the file's numbers are exact
rationals (the decimal text); each component of the S matrix is the double nearest
to the exact value of the whole conversion, or the call fails closed.  Write side:
each MA/DB number is the correct rounding to ``digits`` significant decimals (ties
to even) of the exact magnitude, angle or level of the stored double complex.

Formulas are those of ``circuits.touchstone`` (which keeps doing the parsing, the
domain checks and the layout): v1.x Y/Z/H/G are normalised by R; G is inverted
into H, H converted to Z, then S = (z - I)(z + I)^-1 with z = Z/sqrt(Ri Rj), or
(I - y)(I + y)^-1 with y = Y sqrt(Ri Rj).
"""
from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Context, Decimal
from fractions import Fraction
from typing import List, Tuple

from academic_core.domain.circuits.certified.correct_rounding import (
    CertificationError,
    PRECISIONS,
    certify_all,
)
from academic_core.domain.circuits.certified.rigorous_interval import (
    Iv,
    atan2_turns_iv,
    cdiv,
    cmul,
    exp10_iv,
    log10_iv,
    sin_cos_pi_iv,
    sqrt_iv,
)

__all__ = ["s_from_pairs", "pair_decimals"]


def _value(a: Fraction, b: Fraction, fmt: str, p: int):
    """One file pair as a complex interval pair."""
    if fmt == "RI":
        return Iv(a), Iv(b)
    mag = Iv(a) if fmt == "MA" else exp10_iv(Iv(a / 20), p)
    s, c = sin_cos_pi_iv(b / 180, p)
    return mag * c, mag * s


def _neg(z):
    return Iv(0) - z[0], Iv(0) - z[1]


def _add(x, y):
    return x[0] + y[0], x[1] + y[1]


def _sub(x, y):
    return x[0] - y[0], x[1] - y[1]


def _inv2(m):
    det = _sub(cmul(m[0][0], m[1][1]), cmul(m[0][1], m[1][0]))
    return [[cdiv(m[1][1], det), cdiv(_neg(m[0][1]), det)],
            [cdiv(_neg(m[1][0]), det), cdiv(m[0][0], det)]]


def _mm(a, b):
    return [[_add(cmul(a[i][0], b[0][j]), cmul(a[i][1], b[1][j])) for j in range(2)] for i in range(2)]


def _factors(param: str, r: Fraction):
    """Normalised -> real multipliers of v1.x files."""
    inv = 1 / r
    return {"Z": ((r, r), (r, r)), "Y": ((inv, inv), (inv, inv)),
            "H": ((r, 1), (1, inv)), "G": ((inv, 1), (1, r))}[param]


def _s_matrix(pairs, fmt: str, param: str, normalised: bool, z0: Tuple[Fraction, Fraction], p: int):
    m = [[_value(*pairs[i][j], fmt, p) for j in range(2)] for i in range(2)]
    if param == "S":
        return m
    if normalised:
        f = _factors(param, z0[0])
        m = [[(m[i][j][0] * f[i][j], m[i][j][1] * f[i][j]) for j in range(2)] for i in range(2)]
    if param == "G":
        m = _inv2(m)
    if param in ("H", "G"):
        h = m
        det = _sub(cmul(h[0][0], h[1][1]), cmul(h[0][1], h[1][0]))
        h22 = h[1][1]
        m = [[cdiv(det, h22), cdiv(h[0][1], h22)],
             [cdiv(_neg(h[1][0]), h22), cdiv((Iv(1), Iv(0)), h22)]]
    root = [[sqrt_iv(Iv(z0[i] * z0[j]), p) if i != j else Iv(z0[i]) for j in range(2)] for i in range(2)]
    one, zero = (Iv(1), Iv(0)), (Iv(0), Iv(0))
    eye = ((one, zero), (zero, one))
    if param == "Y":
        t = [[(m[i][j][0] * root[i][j], m[i][j][1] * root[i][j]) for j in range(2)] for i in range(2)]
        num = [[_sub(eye[i][j], t[i][j]) for j in range(2)] for i in range(2)]
    else:
        t = [[(m[i][j][0] / root[i][j], m[i][j][1] / root[i][j]) for j in range(2)] for i in range(2)]
        num = [[_sub(t[i][j], eye[i][j]) for j in range(2)] for i in range(2)]
    den = [[_add(t[i][j], eye[i][j]) for j in range(2)] for i in range(2)]
    return _mm(num, _inv2(den))


def s_from_pairs(pairs, fmt: str, param: str, normalised: bool, z0) -> List[List[complex]]:
    """2x2 S matrix from the 2x2 raw file pairs [(a, b)] (Decimals), correctly rounded."""
    q = [[(Fraction(a), Fraction(b)) for a, b in row] for row in pairs]
    r = tuple(Fraction(v) for v in z0)

    def enclose(p):
        s = _s_matrix(q, fmt, param, normalised, r, p)
        return [c for row in s for z in row for c in z]

    v = certify_all(enclose, 8)
    return [[complex(v[0], v[1]), complex(v[2], v[3])], [complex(v[4], v[5]), complex(v[6], v[7])]]


def _round_digits(x: Iv, ctx: Context):
    lo, hi = (ctx.divide(Decimal(q.numerator), Decimal(q.denominator)) for q in (x.lo, x.hi))
    return lo if lo == hi else None


def _certify_decimal(enclose, digits: int) -> Decimal:
    ctx = Context(prec=digits, rounding=ROUND_HALF_EVEN)
    for p in PRECISIONS:
        if p <= digits:
            continue
        v = _round_digits(enclose(p), ctx)
        if v is not None:
            return v
    raise CertificationError(f"decimal value not certified up to {PRECISIONS[-1]} digits")


def pair_decimals(z: complex, fmt: str, digits: int) -> Tuple[Decimal, Decimal]:
    """(magnitude or dB, angle in degrees) of ``z`` for MA or DB; ValueError for 0 in DB."""
    re, im = Fraction(float(z.real)), Fraction(float(z.imag))
    q = re * re + im * im
    if q == 0:
        if fmt == "DB":
            raise ValueError("a zero value has no dB level")
        return Decimal(0), Decimal(0)
    if fmt == "DB":
        level = _certify_decimal(lambda p: log10_iv(Iv(q), p) * 10, digits)
    else:
        level = _certify_decimal(lambda p: sqrt_iv(Iv(q), p), digits)
    angle = _certify_decimal(lambda p: atan2_turns_iv(im, re, p) * 360, digits)
    return level, angle
