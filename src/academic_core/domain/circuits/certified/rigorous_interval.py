"""Rigorous interval enclosures with exact rational endpoints.

Added 2026-12-21 (SignalsLab SIG-GAP-07, third round of residual limits) as the
kernel of the correctly rounded float adapters (``correct_rounding.certify``).

Every function returns an interval ``Iv(lo, hi)`` with ``fractions.Fraction``
endpoints that is guaranteed to contain the exact mathematical value.  The
guarantee rests on:

* exact rational arithmetic (``Fraction``: +, −, ×, ÷ are exact);
* ``math.isqrt`` (exact integer square root) for square roots;
* the documented correct rounding of ``Decimal.exp``, ``Decimal.ln`` and
  ``Decimal.log10`` (CPython docs: "always uses the ROUND_HALF_EVEN mode and the
  result is correctly rounded"): the result r satisfies |r − y| ≤ ½ ulp, so y lies
  strictly between ``r.next_minus()`` and ``r.next_plus()``;
* series with an explicit, inductively tracked error bound (π by Machin, sin/cos,
  expm1, the Gaussian tail series) and the bracketing property of continued
  fractions with positive elements (Mills ratio of the Gaussian tail).

Each lemma is spelled out in docs/labs/SIGNALS_FLOAT_DECIMAL_BOUND.md.  Point
intervals stay points through exact operations, so structural zeros (a lossless
line, a purely reactive load) are exact.
"""
from __future__ import annotations

import math
from decimal import MAX_EMAX, MIN_EMIN, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Context, Decimal
from decimal import DecimalException
from fractions import Fraction
from functools import lru_cache

__all__ = [
    "IntervalError", "Iv", "attenuation_iv", "atan_iv", "atan2_turns_iv", "bits_for", "cdiv", "cmul", "exp_iv", "exp10_iv", "exp10m1_iv", "expm1_iv", "gauss_tail_iv",
    "hull", "intersect", "ln_iv", "log10_iv", "pi_iv", "pi_times", "sin_cos_iv", "sin_cos_pi_iv", "sinc_series_iv", "sqrt_iv",
]


class IntervalError(ArithmeticError):
    """The enclosure cannot be formed at this precision (e.g. division by an interval containing 0)."""


def _frac(x) -> Fraction:
    if isinstance(x, Fraction):
        return x
    if isinstance(x, bool):
        raise TypeError("bool is not a number here")
    if isinstance(x, int):
        return Fraction(x)
    if isinstance(x, float):
        if not math.isfinite(x):
            raise IntervalError("non-finite float")
        return Fraction(x)  # exact binary value
    if isinstance(x, Decimal):
        if not x.is_finite():
            raise IntervalError("non-finite Decimal")
        return Fraction(x)
    raise TypeError(f"unsupported number type {type(x).__name__}")


class Iv:
    """Closed interval [lo, hi] with exact rational endpoints."""

    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi=None):
        lo = _frac(lo)
        if hi is None:  # a point needs no ordering check
            self.lo = self.hi = lo
            return
        hi = _frac(hi)
        if lo > hi:
            raise IntervalError("empty interval")
        self.lo, self.hi = lo, hi

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Iv({float(self.lo)!r}, {float(self.hi)!r})"

    @property
    def is_point(self) -> bool:
        return self.lo == self.hi

    def mid(self) -> Fraction:
        return (self.lo + self.hi) / 2

    def width(self) -> Fraction:
        return self.hi - self.lo

    def contains(self, x) -> bool:
        x = _frac(x)
        return self.lo <= x <= self.hi

    def sign(self):
        """+1 / −1 if the interval is strictly positive / negative, 0 if it is the point 0, else None."""
        if self.lo > 0:
            return 1
        if self.hi < 0:
            return -1
        if self.lo == 0 and self.hi == 0:
            return 0
        return None

    def __add__(self, o):
        o = _iv(o)
        return _mk(self.lo + o.lo, self.hi + o.hi)

    __radd__ = __add__

    def __sub__(self, o):
        o = _iv(o)
        return _mk(self.lo - o.hi, self.hi - o.lo)

    def __rsub__(self, o):
        return _iv(o) - self

    def __neg__(self):
        return _mk(-self.hi, -self.lo)

    def __mul__(self, o):
        o = _iv(o)
        a, b, c, d = self.lo, self.hi, o.lo, o.hi
        # by signs: the extreme products are known without computing and comparing all four
        if a.numerator >= 0:
            if c.numerator >= 0:
                return _mk(a * c, b * d)
            if d.numerator <= 0:
                return _mk(b * c, a * d)
        elif b.numerator <= 0:
            if c.numerator >= 0:
                return _mk(a * d, b * c)
            if d.numerator <= 0:
                return _mk(b * d, a * c)
        p = (a * c, a * d, b * c, b * d)
        return _mk(min(p), max(p))

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = _iv(o)
        if o.lo <= 0 <= o.hi:
            raise IntervalError("division by an interval containing 0")
        return self * Iv(1 / o.hi, 1 / o.lo)

    def __rtruediv__(self, o):
        return _iv(o) / self

    def sqr(self):
        """x² (tight: [0, …] when the interval contains 0)."""
        a, b = self.lo * self.lo, self.hi * self.hi
        if self.lo >= 0:
            return Iv(a, b)
        if self.hi <= 0:
            return Iv(b, a)
        return Iv(0, max(a, b))

    def abs(self):
        if self.lo >= 0:
            return self
        if self.hi <= 0:
            return -self
        return Iv(0, max(-self.lo, self.hi))

    def round_out(self, bits: int):
        """Outward rounding of both endpoints to ``bits`` significant bits (keeps sizes bounded)."""
        return Iv(_floor_rel(self.lo, bits), _ceil_rel(self.hi, bits))


def _mk(lo: Fraction, hi: Fraction) -> Iv:
    """Iv from endpoints that are already ordered Fractions (results of the operations above)."""
    v = Iv.__new__(Iv)
    v.lo, v.hi = lo, hi
    return v


def _iv(x) -> Iv:
    return x if isinstance(x, Iv) else Iv(x)


def hull(*ivs: Iv) -> Iv:
    return Iv(min(v.lo for v in ivs), max(v.hi for v in ivs))


def intersect(a: Iv, b: Iv) -> Iv:
    """Intersection of two enclosures of the same value (both valid ⇒ the intersection is valid)."""
    return Iv(max(a.lo, b.lo), min(a.hi, b.hi))


def bits_for(p: int) -> int:
    """Binary working bits for ``p`` decimal digits (p·log2 10 plus guard bits)."""
    return int(p * 3.3219280948873626) + 24


# ----------------------------------------------------------------- complex intervals (pairs re, im)

def cmul(a, b):
    """(a_re + j a_im)(b_re + j b_im) on interval pairs; exact point zeros stay exact."""
    return (a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0])


def cdiv(a, b):
    """a / b on interval pairs, as a·conj(b)/|b|²; IntervalError if |b|² may vanish."""
    den = b[0].sqr() + b[1].sqr()
    return ((a[0] * b[0] + a[1] * b[1]) / den, (a[1] * b[0] - a[0] * b[1]) / den)


# ----------------------------------------------------------------- dyadic rounding helpers

def _ilog2(q: Fraction) -> int:
    """floor(log2 q) for q > 0."""
    n, d = q.numerator, q.denominator
    e = n.bit_length() - d.bit_length()
    if (n << max(0, -e)) < (d << max(0, e)):
        e -= 1
    return e


def _floor_scaled(q: Fraction, e: int) -> int:
    """floor(q · 2^e) exactly."""
    if e >= 0:
        return (q.numerator << e) // q.denominator
    return q.numerator // (q.denominator << -e)


def _from_scaled(n: int, e: int) -> Fraction:
    return Fraction(n, 1 << e) if e >= 0 else Fraction(n << -e)


def _floor_rel(q: Fraction, bits: int) -> Fraction:
    if q == 0:
        return q
    e = bits - _ilog2(abs(q))
    return _from_scaled(_floor_scaled(q, e), e)


def _ceil_rel(q: Fraction, bits: int) -> Fraction:
    return -_floor_rel(-q, bits)


def _floor_abs(q: Fraction, bits: int) -> Fraction:
    """Largest multiple of 2^-bits that is <= q."""
    return _from_scaled(_floor_scaled(q, bits), bits)


def _ceil_abs(q: Fraction, bits: int) -> Fraction:
    return -_floor_abs(-q, bits)


# ----------------------------------------------------------------- Decimal-backed monotone functions

def _ctx(p: int, rounding: str) -> Context:
    return Context(prec=p, rounding=rounding, Emax=MAX_EMAX, Emin=MIN_EMIN)


def _dec(q: Fraction, p: int, rounding: str) -> Decimal:
    """q rounded to p digits in the given direction (division is rounded by the context rounding)."""
    return _ctx(p, rounding).divide(Decimal(q.numerator), Decimal(q.denominator))


#: largest |decimal exponent| an enclosure may carry (beyond it the call fails closed)
_MAX_DEC_EXP = 100000


def _mono(name: str, x: Iv, p: int) -> Iv:
    """Enclosure of an increasing ``Decimal`` method (exp, ln, log10) over x, p digits."""
    c = _ctx(p, ROUND_HALF_EVEN)
    try:
        lo = getattr(_dec(x.lo, p, ROUND_FLOOR), name)(c).next_minus(c)
        hi = getattr(_dec(x.hi, p, ROUND_CEILING), name)(c).next_plus(c)
    except DecimalException as exc:
        raise IntervalError(f"Decimal {name} failed: {exc!r}") from exc
    if not (lo.is_finite() and hi.is_finite()):
        raise IntervalError(f"Decimal {name} out of range")
    if name != "exp":
        # a logarithm that rounds to 0 (argument within one ulp of 1) has a neighbour of astronomically
        # small magnitude: widen that endpoint outwards to 10^-_MAX_DEC_EXP (still an enclosure)
        tiny = Decimal((0, (1,), -_MAX_DEC_EXP))
        if lo and lo.adjusted() < -_MAX_DEC_EXP:
            lo = Decimal(0) if lo > 0 else tiny.copy_negate()
        if hi and hi.adjusted() < -_MAX_DEC_EXP:
            hi = tiny if hi > 0 else Decimal(0)
    for v in (lo, hi):
        if v and abs(v.adjusted()) > _MAX_DEC_EXP:
            # fail closed instead of building a rational with a million-digit denominator
            raise IntervalError(f"Decimal {name} result outside 10^±{_MAX_DEC_EXP}")
    return Iv(Fraction(lo), Fraction(hi))


def exp_iv(x: Iv, p: int) -> Iv:
    if x.is_point and x.lo == 0:
        return Iv(1)
    return _mono("exp", x, p)


def ln_iv(x: Iv, p: int) -> Iv:
    if x.lo <= 0:
        raise IntervalError("ln of an interval that reaches 0")
    if x.is_point and x.lo == 1:
        return Iv(0)
    return _mono("ln", x, p)


def _power_of_ten(q: Fraction):
    """k if q == 10^k exactly (k integer), else None."""
    if q <= 0:
        return None
    n, d = q.numerator, q.denominator
    if d == 1:
        k = len(str(n)) - 1
        return k if n == 10 ** k else None
    if n == 1:
        k = len(str(d)) - 1
        return -k if d == 10 ** k else None
    return None


def log10_iv(x: Iv, p: int) -> Iv:
    """log10 over x > 0; exact (a point) when x is the point 10^k."""
    if x.lo <= 0:
        raise IntervalError("log10 of an interval that reaches 0")
    if x.is_point:
        k = _power_of_ten(x.lo)
        if k is not None:
            return Iv(k)
    return _mono("log10", x, p)


@lru_cache(maxsize=64)
def _ln10(p: int) -> Iv:
    return ln_iv(Iv(10), p)


def exp10_iv(y: Iv, p: int) -> Iv:
    """10^y; exact when y is an integer point (10^y is rational only then)."""
    if y.is_point and y.lo.denominator == 1:
        return Iv(_ten_pow(int(y.lo)))
    return exp_iv(y * _ln10(p), p)


def _ten_pow(k: int) -> Fraction:
    if abs(k) > _MAX_DEC_EXP:
        raise IntervalError(f"10^{k} outside 10^±{_MAX_DEC_EXP}")
    return Fraction(10) ** k


def attenuation_iv(y: Fraction, p: int) -> Iv:
    """10^(−y) for an exact y >= 0.  Beyond y = p + 2200 the enclosure is [0, 10^−(p+2200)] (far below
    any binary64 magnitude), so an enormous loss does not build an enormous rational."""
    cap = p + 2200
    if y > cap:
        return Iv(0, Fraction(1, 10 ** cap))
    return exp10_iv(Iv(-y), p)


def exp10m1_iv(y: Iv, p: int) -> Iv:
    """10^y − 1 without cancellation for small y (expm1 form); exact for an integer point y."""
    if y.is_point and y.lo.denominator == 1:
        return Iv(_ten_pow(int(y.lo)) - 1)
    return expm1_iv(y * _ln10(p), p)


def sqrt_iv(x: Iv, p: int) -> Iv:
    """√x by exact integer square roots; exact for a point that is a rational square."""
    if x.lo < 0:
        raise IntervalError("sqrt of a negative interval")
    bits = bits_for(p)
    return Iv(_sqrt_down(x.lo, bits), _sqrt_up(x.hi, bits))


def _sqrt_exact(q: Fraction):
    n, d = q.numerator, q.denominator  # lowest terms: √q rational ⇔ n and d are squares
    rn, rd = math.isqrt(n), math.isqrt(d)
    if rn * rn == n and rd * rd == d:
        return Fraction(rn, rd)
    return None


def _sqrt_down(q: Fraction, bits: int) -> Fraction:
    if q == 0:
        return q
    ex = _sqrt_exact(q)
    if ex is not None:
        return ex
    e = bits - _ilog2(q) // 2
    n = math.floor(q * Fraction(4) ** e)
    return Fraction(math.isqrt(n)) / Fraction(2) ** e  # isqrt(n)² <= n <= q·4^e


def _sqrt_up(q: Fraction, bits: int) -> Fraction:
    if q == 0:
        return q
    ex = _sqrt_exact(q)
    if ex is not None:
        return ex
    e = bits - _ilog2(q) // 2
    n = math.ceil(q * Fraction(4) ** e)
    s = math.isqrt(n)
    if s * s < n:
        s += 1  # s² >= n >= q·4^e
    return Fraction(s) / Fraction(2) ** e


# ----------------------------------------------------------------- π (Machin) with a tracked error

def _ceil_div(a: int, b: int) -> int:
    return -((-a) // b)


@lru_cache(maxsize=32)
def _pi_fixed(scale: int):
    """(P, E) with |P − π·2^scale| <= E, by π = 16·atan(1/5) − 4·atan(1/239)."""

    def atan_inv(k: int):
        total, err = 0, 0
        pw, pw_err = (1 << scale) // k, 1  # |pw − 2^scale/k^(2n+1)| <= pw_err
        k2, n, sgn = k * k, 0, 1
        while True:
            t = pw // (2 * n + 1)
            t_err = _ceil_div(pw_err, 2 * n + 1) + 1  # |t − exact term| <= t_err
            if t == 0:
                # alternating series with decreasing terms: |remainder| <= |exact term n| <= t_err
                err += t_err
                return total, err
            total += sgn * t
            err += t_err
            pw, pw_err = pw // k2, _ceil_div(pw_err, k2) + 1
            sgn, n = -sgn, n + 1

    a5, e5 = atan_inv(5)
    a239, e239 = atan_inv(239)
    return 16 * a5 - 4 * a239, 16 * e5 + 4 * e239


def pi_iv(bits: int) -> Iv:
    scale = bits + 8
    p, e = _pi_fixed(scale)
    return Iv(Fraction(p - e, 1 << scale), Fraction(p + e, 1 << scale))


def pi_times(q, p: int) -> Iv:
    """π·q for an exact rational q, with π precise enough that the product keeps ``bits_for(p)`` bits
    of absolute accuracy whatever the size of q (needed before reducing a large angle)."""
    q = _frac(q)
    if q == 0:
        return Iv(0)
    return pi_iv(bits_for(p) + max(0, _ilog2(abs(q))) + 8) * q


# ----------------------------------------------------------------- sin / cos

def _alt_series(y_num: int, y_scale: int, out_scale: int, start: int, first_den: int, step):
    """Σ_{n>=0} (−1)^n t_n in fixed point 2^out_scale with t_0 = start (exact) and
    t_{n+1} = t_n · y² / den_n, y = y_num/2^y_scale (|y| small enough that the terms decrease).
    Returns (sum, err) with |sum − exact| <= err (units of 2^-out_scale)."""
    a = y_num * y_num  # y² · 2^(2·y_scale), exact
    sh = 2 * y_scale
    total, err = 0, 0
    t, t_err, n, sgn = start, 0, 0, 1
    den = first_den
    while True:
        if t == 0 and t_err == 0:
            return total, err
        if t == 0:
            return total, err + t_err  # remainder of an alternating decreasing series
        total += sgn * t
        err += t_err
        num = t * a
        q, r = divmod(num, den << sh)
        t_err = _ceil_div(t_err * a, den << sh) + (1 if r else 0)
        t = q
        n += 1
        den = step(n)
        sgn = -sgn


def _sin_cos_dyadic(y: Fraction, bits: int):
    """(sin y, cos y) for a dyadic |y| <= 2 whose denominator divides 2^bits."""
    y_num = y.numerator * ((1 << bits) // y.denominator)
    neg = y_num < 0
    y_abs = -y_num if neg else y_num
    one = 1 << bits
    # sin: t_0 = y, den_n = (2n+2)(2n+3); cos: t_0 = 1, den_n = (2n+1)(2n+2)
    s, se = _alt_series(y_abs, bits, bits, y_abs, 6, lambda n: (2 * n + 2) * (2 * n + 3))
    c, ce = _alt_series(y_abs, bits, bits, one, 2, lambda n: (2 * n + 1) * (2 * n + 2))
    sin_iv = Iv(Fraction(s - se, one), Fraction(s + se, one))
    if neg:
        sin_iv = -sin_iv
    return sin_iv, Iv(Fraction(c - ce, one), Fraction(c + ce, one))


def _widen(x: Iv, r: Fraction) -> Iv:
    return x if r == 0 else Iv(x.lo - r, x.hi + r)


def _clip(x: Iv, lo, hi) -> Iv:
    return Iv(max(x.lo, lo), min(x.hi, hi)) if x.lo <= hi and x.hi >= lo else x


def sin_cos_iv(x: Iv, p: int):
    """(sin X, cos X) enclosures: exact argument reduction by k·π/2 with an interval π, a Taylor series
    at a dyadic centre with a tracked error, and the Lipschitz bound |sin' |, |cos' | <= 1 for the radius."""
    bits = bits_for(p)
    if x.width() > 1:
        return Iv(-1, 1), Iv(-1, 1)
    if -2 <= x.lo and x.hi <= 2:
        # no reduction: sin X = X·(sin X / X) keeps relative accuracy near 0; cos is even and
        # decreasing on [0, 2], so it comes from the endpoints of |X| rounded outward
        a = x.abs()
        c_lo = _sin_cos_dyadic(_ceil_abs(a.hi, bits), bits)[1].lo
        c_hi = _sin_cos_dyadic(_floor_abs(a.lo, bits), bits)[1].hi
        return _clip(x * sinc_series_iv(x, p), -1, 1), _clip(Iv(min(c_lo, c_hi), max(c_lo, c_hi)), -1, 1)
    c = _floor_abs(x.mid(), bits)
    r = max(x.hi - c, c - x.lo)
    if c == 0:
        k, red = 0, Iv(0)
    else:
        extra = max(0, _ilog2(abs(c))) + 16
        pi = pi_iv(bits + extra)
        k = round(c / (pi.mid() / 2))
        red = c - k * (pi * Fraction(1, 2))
    y0 = _floor_abs(red.mid(), bits)
    ry = max(red.hi - y0, y0 - red.lo)
    if abs(y0) > 2:
        raise IntervalError("argument reduction failed")
    s0, c0 = _sin_cos_dyadic(y0, bits)
    s0, c0 = _widen(s0, ry), _widen(c0, ry)
    q = k % 4
    sin_x = (s0, c0, -s0, -c0)[q]
    cos_x = (c0, -s0, -c0, s0)[q]
    return _clip(_widen(sin_x, r), -1, 1), _clip(_widen(cos_x, r), -1, 1)


def sin_cos_pi_iv(r, p: int):
    """(sin πr, cos πr) for an exact rational r: the reduction r = n/2 + f, |f| <= 1/4, is exact, so
    multiples of π/2 give exact points and a large r costs nothing (added 2026-12-21, fourth round)."""
    r = _frac(r)
    n = round(2 * r)
    f = r - Fraction(n, 2)
    s, c = (Iv(0), Iv(1)) if f == 0 else sin_cos_iv(pi_times(f, p), p)
    return ((s, c), (c, -s), (-s, -c), (-c, s))[n % 4]


def _sinc_point(w: Fraction, bits: int) -> Iv:
    """sin(w)/w for a dyadic 0 <= w <= 2 (Taylor series Σ (−1)^n w^(2n)/(2n+1)!, tracked error)."""
    if w == 0:
        return Iv(1)
    w_num = w.numerator * ((1 << bits) // w.denominator)
    one = 1 << bits
    s, se = _alt_series(w_num, bits, bits, one, 6, lambda n: (2 * n + 2) * (2 * n + 3))
    return Iv(Fraction(s - se, one), Fraction(s + se, one))


def sinc_series_iv(w: Iv, p: int) -> Iv:
    """sin(W)/W for |W| <= 2 with no division (removable singularity at 0); even and decreasing on
    [0, 2], so the enclosure comes from the endpoints of |W| rounded outward."""
    bits = bits_for(p)
    a = w.abs()
    if a.hi > 2:
        raise IntervalError("sinc series used outside |w| <= 2")
    lo = _sinc_point(_ceil_abs(a.hi, bits), bits).lo
    hi = _sinc_point(_floor_abs(a.lo, bits), bits).hi
    return Iv(min(lo, hi), max(lo, hi))


# ----------------------------------------------------------------- expm1

def _expm1_ratio_point(y: Fraction, bits: int) -> Iv:
    """h(y) = (e^y − 1)/y = Σ y^n/(n+1)! for a dyadic 0 < |y| <= 1/2, in fixed point 2^bits."""
    ys = y.denominator.bit_length() - 1  # y = num / 2^ys (dyadic)
    ya = abs(y.numerator)
    neg = y < 0
    one = 1 << bits
    total, err = 0, 0
    t, t_err, n = one, 0, 0
    while True:
        if t == 0:
            # y > 0: positive terms with ratio <= y/2 <= 1/4 → remainder <= (4/3)·t_err;
            # y < 0: alternating and decreasing → remainder <= t_err
            err += 2 * t_err
            break
        total += (-t if (neg and n % 2) else t)
        err += t_err
        den = (n + 2) << ys
        q, r = divmod(t * ya, den)
        t_err = _ceil_div(t_err * ya, den) + (1 if r else 0)
        t, n = q, n + 1
    return Iv(Fraction(total - err, one), Fraction(total + err, one))


def _expm1_point(y: Fraction, p: int, bits: int, upper: bool) -> Fraction:
    """A lower (upper) bound of e^y − 1, using a relative dyadic rounding of y in the safe direction."""
    if y == 0:
        return Fraction(0)
    if abs(y) > Fraction(1, 2):
        v = exp_iv(Iv(y), p) - 1
        return v.hi if upper else v.lo
    yd = _ceil_rel(y, bits) if upper else _floor_rel(y, bits)  # expm1 is increasing
    if abs(yd) > Fraction(1, 2):
        yd = Fraction(1, 2) if yd > 0 else Fraction(-1, 2)
        if (upper and yd < y) or (not upper and yd > y):  # pragma: no cover - cannot happen
            raise IntervalError("expm1 rounding")
    v = Iv(yd) * _expm1_ratio_point(yd, bits)
    return v.hi if upper else v.lo


def expm1_iv(x: Iv, p: int) -> Iv:
    """e^x − 1 (increasing) with relative accuracy near 0; the point 0 maps to the point 0."""
    if x.is_point and x.lo == 0:
        return Iv(0)
    bits = bits_for(p)
    return Iv(_expm1_point(x.lo, p, bits, False), _expm1_point(x.hi, p, bits, True))


# ----------------------------------------------------------------- atan (added 2026-12-21, fourth round)

_ATAN_SERIES_MAX = Fraction(1, 4)


def _atan_series_fixed(zf: int, scale: int):
    """Σ (−1)^n z^(2n+1)/(2n+1) for z = zf/2^scale, 0 <= z <= 1/4, in fixed point 2^scale.
    Returns (sum, err) with |sum − atan(z)·2^scale| <= err."""
    z2 = zf * zf  # z²·2^(2·scale), exact
    sh = 2 * scale
    pw, pw_err = zf, 0  # |pw − z^(2n+1)·2^scale| <= pw_err
    total, err, n, sgn = 0, 0, 0, 1
    while True:
        t = pw // (2 * n + 1)
        t_err = _ceil_div(pw_err, 2 * n + 1) + 1
        if t == 0:
            # alternating series with decreasing terms (z < 1): |remainder| <= |exact term n| <= t_err
            return total, err + t_err
        total += sgn * t
        err += t_err
        pw, pw_err = (pw * z2) >> sh, _ceil_div(pw_err * z2, 1 << sh) + 1
        n, sgn = n + 1, -sgn


def _atan_halved(q: Fraction, p: int) -> Iv:
    """Enclosure of tan(atan(q)/4) for 0 < q <= 1 by two half-angle steps y ← y/(1 + √(1 + y²))."""
    y = Iv(q)
    for _ in range(2):
        y = y / (1 + sqrt_iv(1 + y.sqr(), p))
    return y


def _atan_bound(q: Fraction, p: int, upper: bool) -> Fraction:
    """A lower (upper) bound of atan(q) for an exact rational q; atan is odd and increasing."""
    if q == 0:
        return Fraction(0)
    if q < 0:
        return -_atan_bound(-q, p, not upper)
    bits = bits_for(p)
    if q > 1:
        # atan q = π/2 − atan(1/q)
        half_pi = pi_iv(bits + 8) * Fraction(1, 2)
        return (half_pi.hi - _atan_bound(1 / q, p, False)) if upper else (half_pi.lo - _atan_bound(1 / q, p, True))
    y = _atan_halved(q, p)  # 0 < y <= tan(π/16) < 0.2
    if y.hi > _ATAN_SERIES_MAX or y.lo <= 0:  # pragma: no cover - cannot happen for 0 < q <= 1
        raise IntervalError("atan reduction failed")
    # relative accuracy for tiny q: the fixed-point scale follows the magnitude of y
    scale = bits + 8 - min(0, _ilog2(y.lo))
    zf = _ceil_div(y.hi.numerator << scale, y.hi.denominator) if upper else (y.lo.numerator << scale) // y.lo.denominator
    s, e = _atan_series_fixed(zf, scale)
    v = Fraction(s + e, 1 << scale) if upper else Fraction(s - e, 1 << scale)
    return 4 * v


def atan_iv(x: Iv, p: int) -> Iv:
    """atan over x (increasing): argument inversion for |x| > 1 (π/2 − atan(1/x)), two half-angle
    steps to |y| < 0.2 and the alternating series with a tracked error; the point 0 maps to 0."""
    if x.is_point and x.lo == 0:
        return Iv(0)
    return Iv(_atan_bound(x.lo, p, False), _atan_bound(x.hi, p, True))


def atan2_turns_iv(y: Fraction, x: Fraction, p: int) -> Iv:
    """atan2(y, x)/(2π) in (−1/2, 1/2] for exact rationals (not both 0), as an enclosure.  The
    quadrant offsets ±1/4 and 1/2 are exact rationals, so axis directions give exact points."""
    if x == 0 and y == 0:
        raise IntervalError("atan2(0, 0) is undefined")
    if y == 0:
        return Iv(0) if x > 0 else Iv(Fraction(1, 2))
    if x == 0:
        return Iv(Fraction(1, 4) if y > 0 else Fraction(-1, 4))
    two_pi = pi_iv(bits_for(p) + 8) * 2
    t = atan_iv(Iv(y / x), p) / two_pi  # in (−1/4, 1/4)
    if x > 0:
        return t
    return t + (Fraction(1, 2) if y > 0 else Fraction(-1, 2))


# ----------------------------------------------------------------- Gaussian tail Q(x) = P(N(0,1) > x)

_SERIES_LIMIT = Fraction(5)
#: for a >= 40, 0 < Q(a) <= φ(a)/a < e^(−800) < 2^(−1154): far below half the smallest subnormal
_TAIL_ZERO = Fraction(40)
_TAIL_BOUND = Fraction(1, 1 << 1154)


def _gauss_series(a: Fraction, bits: int, out_bits: int) -> Iv:
    """S(a) = Σ a^(2n+1)/(1·3·…·(2n+1)) (positive terms) for a dyadic 0 < a <= 5; Φ(a) − ½ = φ(a)·S(a)."""
    a_num = a.numerator * ((1 << bits) // a.denominator)
    aa = a_num * a_num  # a² · 2^(2·bits)
    sh = 2 * bits
    one_shift = out_bits - bits
    t, t_err = a_num << one_shift, 0  # a at scale 2^out_bits, exact
    total, err, n = 0, 0, 0
    while True:
        ratio_small = 2 * (a * a) <= (2 * n + 3)  # a²/(2n+3) <= 1/2 from here on
        if t == 0 and ratio_small:
            err += 2 * t_err  # geometric tail with ratio <= 1/2
            break
        total += t
        err += t_err
        den = (2 * n + 3) << sh
        q, r = divmod(t * aa, den)
        t_err = _ceil_div(t_err * aa, den) + (1 if r else 0)
        t, n = q, n + 1
    scale = 1 << out_bits
    return Iv(Fraction(total - err, scale), Fraction(total + err, scale))


def _mills_ratio(a: Fraction, bits: int) -> Iv:
    """R(a) = Q(a)/φ(a) for a > 0 by Laplace's continued fraction 1/(a + 1/(a + 2/(a + 3/(a + …)))).

    The convergents C_k = P_k/Q_k come exactly from the forward recurrence P_k = a·P_{k−1} + (k−1)·P_{k−2}
    (same for Q; P_0 = 0, P_1 = 1, Q_0 = 1, Q_1 = a), scaled by 2^(s·k) so that a dyadic a = N/2^s keeps
    them integers.  The elements are positive, so the value lies between consecutive convergents."""
    n_, d_ = a.numerator, a.denominator  # dyadic: d_ = 2^s
    d2 = d_ * d_
    p0, p1 = 0, d_          # 2^(s·k)·P_k for k = 0, 1
    q0, q1 = 1, n_          # 2^(s·k)·Q_k
    k = 1
    tol_shift = bits + 4
    while True:
        k += 1
        p0, p1 = p1, n_ * p1 + (k - 1) * d2 * p0
        q0, q1 = q1, n_ * q1 + (k - 1) * d2 * q0
        if k % 4 == 0 or k > 1 << 17:
            # C_k − C_{k−1} = (p1·q0 − p0·q1·2^s… ) compared on a common scale: C_{k−1} = (p0·2^s)/(q0·2^s)
            c_hi_num, c_lo_num = p1 * q0, p0 * q1  # both over q0·q1 (the 2^s factors cancel)
            diff = abs(c_hi_num - c_lo_num)
            if (diff << tol_shift) <= min(c_hi_num, c_lo_num) or k > 1 << 17:
                c1, c2 = Fraction(p1, q1), Fraction(p0, q0)
                return Iv(min(c1, c2), max(c1, c2))  # wide on the cap: still rigorous; Ziv decides


def _sqrt_2pi(p: int) -> Iv:
    return sqrt_iv(pi_iv(bits_for(p) + 8) * 2, p)


def _q_point(a: Fraction, p: int) -> Iv:
    """Q at a dyadic point a."""
    if a == 0:
        return Iv(Fraction(1, 2))
    if a < 0:
        return Iv(1) - _q_point(-a, p)
    if a >= _TAIL_ZERO:
        return Iv(0, _TAIL_BOUND)
    bits = bits_for(p)
    phi = exp_iv(Iv(-a * a / 2), p + 8) / _sqrt_2pi(p + 8)
    if a <= _SERIES_LIMIT:
        s = _gauss_series(a, bits, bits + 48)
        out = Iv(Fraction(1, 2)) - phi * s
    else:
        out = phi * _mills_ratio(a, bits)
    return _clip(out, 0, Fraction(1, 2))


def gauss_tail_iv(x: Iv, p: int) -> Iv:
    """Q(X) for an interval X (Q is decreasing): [Q(hi↑), Q(lo↓)] with dyadic outward-rounded endpoints."""
    bits = bits_for(p)
    lo = _q_point(_ceil_abs(x.hi, bits), p).lo
    hi = _q_point(_floor_abs(x.lo, bits), p).hi
    return _clip(Iv(min(lo, hi), max(lo, hi)), 0, 1)
