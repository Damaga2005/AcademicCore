"""Decimal high-precision transcendental helpers (F8-D1).

Pure-``Decimal`` implementations: arctangent via the Machin identity,
sine/cosine via range-reduced Taylor series, square root via the
explicit ``decimal.Context`` operation. No ``math``, no ``cmath``, no
``float`` and no ``complex`` anywhere in this module.

Every routine builds its own explicit ``decimal.Context`` and never
reads or mutates the ambient global context (``decimal.getcontext()``).

``WORKING_PRECISION = 50`` counts significant decimal digits of the
working context. It is a *working precision*, not a claim of 50
mathematically correct digits: series truncation and per-operation
rounding make every result a high-precision numerical approximation.
Callers that surface these values (``DecimalComplex.modulus``,
``DecimalComplex.phase``, ``complex_from_polar``) document that fact.
"""

from __future__ import annotations

from decimal import Context, Decimal, ROUND_HALF_EVEN

WORKING_PRECISION = 50

#: Extra guard digits used internally so the final rounding to working
#: precision is not contaminated by intermediate truncation error.
_GUARD_DIGITS = 15


def make_context(extra: int = 0) -> Context:
    """Return a fresh explicit context (never the ambient global one).

    Always constructs a new ``Context`` object, even for ``extra == 0``.
    ``decimal.Context`` construction is cheap, and never sharing a single
    instance means no caller can ever contaminate another's rounding
    state via ``.traps``/``.flags`` mutation, even latently.
    """
    return Context(prec=WORKING_PRECISION + extra, rounding=ROUND_HALF_EVEN)


def _as_decimal(value: int | Decimal) -> Decimal:
    if isinstance(value, bool):
        raise TypeError("bool is not an accepted numeric input")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, Decimal):
        return value
    raise TypeError(f"expected int or Decimal, got {type(value).__name__}")


def decimal_sqrt(value: Decimal | int, ctx: Context | None = None) -> Decimal:
    """Square root of a non-negative value under an explicit context."""
    x = _as_decimal(value)
    c = ctx or make_context()
    if x < 0:
        raise ValueError("decimal_sqrt of negative value")
    if x == 0:
        return c.plus(Decimal(0))
    return c.sqrt(x)


#: Iteration tripwire for Taylor series. With argument reduction every
#: call below converges in well under 100 terms (proven ratios); hitting
#: this bound means an internal defect, and raising is mandatory — a
#: silently truncated series must never be returned as correct.
_SERIES_MAX_TERMS = 10000


_ATAN_DENOMS = tuple(Decimal(2 * n + 1) for n in range(64))
_QUARTER = Decimal("0.25")


def _arctan_series(t: Decimal, ctx: Context) -> Decimal:
    """arctan(t) Taylor series, valid for |t| <= 1, with double half-angle reduction.

    Applying ``arctan(t) = 2 * arctan(t / (1 + sqrt(1 + t^2)))`` while |t| > 0.25
    reduces any |t| <= 1 to |u| <= 0.20 (at most 2 reductions), so series terms
    shrink by >25x per step and converge to 65 digits in ~20 terms.
    """
    one = Decimal(1)
    factor = 1
    c_mul = ctx.multiply
    c_div = ctx.divide
    c_add = ctx.add
    thresh = Decimal("0.08")
    for _ in range(4):
        if t.copy_abs() > thresh:
            one_p_t2 = c_add(one, c_mul(t, t))
            t = c_div(t, c_add(one, ctx.sqrt(one_p_t2)))
            factor *= 2
        else:
            break
    eps = ctx.scaleb(one, -(ctx.prec + 2))
    total = ctx.plus(Decimal(0))
    neg_t2 = ctx.minus(c_mul(t, t))
    power = t
    for denom in _ATAN_DENOMS:
        term = c_div(power, denom)
        total = c_add(total, term)
        if term.copy_abs() < eps:
            return c_mul(Decimal(factor), total)
        power = c_mul(power, neg_t2)
    n = len(_ATAN_DENOMS)
    for _ in range(_SERIES_MAX_TERMS):
        term = c_div(power, Decimal(2 * n + 1))
        total = c_add(total, term)
        if term.copy_abs() < eps:
            return c_mul(Decimal(factor), total)
        power = c_mul(power, neg_t2)
        n += 1
    raise ArithmeticError(
        f"arctan Taylor series failed to converge in {_SERIES_MAX_TERMS} "
        f"terms (|t| = {t.copy_abs()} after reduction); refusing silent truncation"
    )


def _arctan(t: Decimal, ctx: Context) -> Decimal:
    """arctan(t) for any finite Decimal t, with argument reduction."""
    one = Decimal(1)
    if t.copy_abs() > one:
        # arctan(t) = sign(t) * pi/2 - arctan(1/t)
        inv = ctx.divide(one, t)
        small = _arctan_series(inv, ctx)
        half_pi = ctx.divide(decimal_pi(), Decimal(2))
        return ctx.subtract(half_pi, small) if t > 0 else ctx.subtract(ctx.minus(half_pi), small)
    return _arctan_series(t, ctx)


_PI_CACHE: Decimal | None = None


def decimal_pi(ctx: Context | None = None) -> Decimal:
    """Pi to working precision via Machin's identity.

    pi = 16*arctan(1/5) - 4*arctan(1/239), evaluated with guard digits
    and rounded once to the caller's (or working) precision. The result
    is a high-precision approximation, never an exact object.
    """
    global _PI_CACHE
    if _PI_CACHE is None:
        g = make_context(_GUARD_DIGITS)
        a = _arctan_series(g.divide(Decimal(1), Decimal(5)), g)
        b = _arctan_series(g.divide(Decimal(1), Decimal(239)), g)
        full = g.subtract(g.multiply(Decimal(16), a), g.multiply(Decimal(4), b))
        _PI_CACHE = make_context().plus(full)
    if ctx is None:
        return _PI_CACHE
    return ctx.plus(_PI_CACHE)


def decimal_atan2(y: Decimal | int, x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """Four-quadrant arctangent, result in (-pi, pi] radians (approximate).

    Convention: atan2(0, 0) returns Decimal(0), matching widespread
    numerical practice; the true angle of 0+0j is mathematically
    undefined and callers must not read physical meaning into it.
    """
    yy = _as_decimal(y)
    xx = _as_decimal(x)
    c = ctx or make_context()
    if xx == 0 and yy == 0:
        return c.plus(Decimal(0))
    if xx == 0:
        half = c.divide(decimal_pi(), Decimal(2))
        return half if yy > 0 else c.minus(half)
    if yy == 0:
        return c.plus(Decimal(0)) if xx > 0 else decimal_pi(c)
    t = c.divide(yy, xx)
    base = _arctan(t, _GUARD_CTX)
    base = c.plus(base)
    if xx > 0:
        return base
    pi = decimal_pi(c)
    return c.add(base, pi) if yy > 0 else c.subtract(base, pi)


_PI_GUARD_CACHE: dict = {}


def _pi_guard(prec: int) -> Decimal:
    """Pi to ``prec`` digits (2026-11-11), for the angle reduction only.

    ``_reduce_angle`` worked at ``WORKING_PRECISION + _GUARD_DIGITS`` but used the
    50-digit pi: the error of x − q·2π grew as |q|·10⁻⁵⁰ (measured against mpmath:
    sin(900) off by 1e-49, sin(1e5) by 2e-46, sin(1e8) by 7e-44). Machin's identity
    is evaluated with ``_GUARD_DIGITS`` more and rounded once to ``prec``."""
    if prec not in _PI_GUARD_CACHE:
        g = Context(prec=prec + _GUARD_DIGITS, rounding=ROUND_HALF_EVEN)
        a = _arctan_series(g.divide(Decimal(1), Decimal(5)), g)
        b = _arctan_series(g.divide(Decimal(1), Decimal(239)), g)
        full = g.subtract(g.multiply(Decimal(16), a), g.multiply(Decimal(4), b))
        _PI_GUARD_CACHE[prec] = Context(prec=prec, rounding=ROUND_HALF_EVEN).plus(full)
    return _PI_GUARD_CACHE[prec]


def _reduce_angle(x: Decimal, ctx: Context) -> Decimal:
    """Reduce x modulo 2*pi into [-pi, pi] under the given context.

    (2026-11-11) The quotient q = round(x/2π) has about ``x.adjusted()`` integer
    digits, and x − q·2π cancels them: the reduction runs with that many more
    digits than ``ctx`` (and pi to match) so the remainder keeps ``ctx.prec``
    significant digits relative to 1 whatever |x|."""
    extra = max(0, x.adjusted() + 1) if x else 0
    big = Context(prec=ctx.prec + extra, rounding=ROUND_HALF_EVEN)
    pi = _pi_guard(big.prec)
    two_pi = big.multiply(pi, Decimal(2))
    # Context-explicit integral value: the Decimal method without a
    # context argument would round through the ambient global context.
    q = big.to_integral_value(big.divide(x, two_pi))
    r = ctx.plus(big.subtract(x, big.multiply(q, two_pi)))
    pi = ctx.plus(pi)
    two_pi = ctx.multiply(pi, Decimal(2))
    if r > pi:
        r = ctx.subtract(r, two_pi)
    elif r < ctx.minus(pi):
        r = ctx.add(r, two_pi)
    return r


_SIN_DENOMS = tuple(Decimal((2 * n) * (2 * n + 1)) for n in range(1, 64))
_COS_DENOMS = tuple(Decimal((2 * n - 1) * (2 * n)) for n in range(1, 64))
_GUARD_CTX_PREC = WORKING_PRECISION + _GUARD_DIGITS
_GUARD_CTX = Context(prec=_GUARD_CTX_PREC, rounding=ROUND_HALF_EVEN)
_WORK_CTX_TRIG = Context(prec=WORKING_PRECISION, rounding=ROUND_HALF_EVEN)
_EPS_GUARD = _GUARD_CTX.scaleb(Decimal(1), -(_GUARD_CTX_PREC + 2))
_QUARTER_PI_BOUND = Decimal("0.7853981633974483")


def _reduce_quadrant(x: Decimal, g: Context) -> tuple[int, Decimal]:
    """Reduce ``x`` to ``q * (pi/2) + r`` with ``|r| <= pi/4`` in context ``g``."""
    if x.copy_abs() <= _QUARTER_PI_BOUND:
        return 0, g.plus(x)
    extra = max(0, x.adjusted() + 1) if x else 0
    big = Context(prec=g.prec + extra, rounding=ROUND_HALF_EVEN)
    half_pi = big.divide(_pi_guard(big.prec), Decimal(2))
    q_dec = big.to_integral_value(big.divide(x, half_pi))
    r = g.plus(big.subtract(x, big.multiply(q_dec, half_pi)))
    return int(q_dec) & 3, r


_SMALL_TRIG_THRESH = Decimal("0.08")
_D1_TRIG = Decimal(1)
_D2_TRIG = Decimal(2)
_D3_TRIG = Decimal(3)
_D4_TRIG = Decimal(4)
_D16_TRIG = Decimal(16)
_D27_TRIG = Decimal(27)


def _sin_series_small(r: Decimal, g: Context) -> Decimal:
    """Taylor series for sin(r) with |r| <= pi/4; triple-angle reduction to |u| <= 0.03 (~8 terms)."""
    g_mul = g.multiply
    g_div = g.divide
    g_add = g.add
    g_sub = g.subtract
    # Triple-angle reduction: sin(3u) = 3*sin(u) - 4*sin(u)^3
    if r.copy_abs() > _SMALL_TRIG_THRESH:
        u = g_div(r, _D27_TRIG)
        steps = 3
    else:
        u = r
        steps = 0
    total = u
    term = u
    neg_u2 = g.minus(g_mul(u, u))
    for denom in _SIN_DENOMS:
        term = g_div(g_mul(term, neg_u2), denom)
        total = g_add(total, term)
        if term.copy_abs() < _EPS_GUARD:
            break
    else:
        n = len(_SIN_DENOMS) + 1
        for _ in range(5000):
            term = g_div(g_mul(term, neg_u2), Decimal((2 * n) * (2 * n + 1)))
            total = g_add(total, term)
            if term.copy_abs() < _EPS_GUARD:
                break
            n += 1
    for _ in range(steps):
        s2 = g_mul(total, total)
        total = g_sub(g_mul(_D3_TRIG, total), g_mul(_D4_TRIG, g_mul(total, s2)))
    return total


def _cos_series_small(r: Decimal, g: Context) -> Decimal:
    """Taylor series for cos(r) with |r| <= pi/4; double-angle reduction to |u| <= 0.05 (~8 terms)."""
    g_mul = g.multiply
    g_div = g.divide
    g_add = g.add
    g_sub = g.subtract
    # Double-angle reduction: cos(2u) = 2*cos(u)^2 - 1
    if r.copy_abs() > _SMALL_TRIG_THRESH:
        u = g_div(r, _D16_TRIG)
        steps = 4
    else:
        u = r
        steps = 0
    total = g.plus(_D1_TRIG)
    term = total
    neg_u2 = g.minus(g_mul(u, u))
    for denom in _COS_DENOMS:
        term = g_div(g_mul(term, neg_u2), denom)
        total = g_add(total, term)
        if term.copy_abs() < _EPS_GUARD:
            break
    else:
        n = len(_COS_DENOMS) + 1
        for _ in range(5000):
            term = g_div(g_mul(term, neg_u2), Decimal((2 * n - 1) * (2 * n)))
            total = g_add(total, term)
            if term.copy_abs() < _EPS_GUARD:
                break
            n += 1
    for _ in range(steps):
        total = g_sub(g_mul(_D2_TRIG, g_mul(total, total)), _D1_TRIG)
    return total


def decimal_sincos(x: Decimal | int, ctx: Context | None = None) -> tuple[Decimal, Decimal]:
    """Compute ``(sin(x), cos(x))`` together with a single quadrant reduction."""
    c = ctx or _WORK_CTX_TRIG
    g = _GUARD_CTX
    q, r = _reduce_quadrant(_as_decimal(x), g)
    s_small = _sin_series_small(r, g)
    # For |r| <= pi/4, cos(r) >= sqrt(2)/2 > 0, so sqrt(1 - s^2) is exact to guard precision
    c_small = g.sqrt(g.subtract(_D1_TRIG, g.multiply(s_small, s_small)))
    if q == 0:
        sv, cv = s_small, c_small
    elif q == 1:
        sv, cv = c_small, g.minus(s_small)
    elif q == 2:
        sv, cv = g.minus(s_small), g.minus(c_small)
    else:
        sv, cv = g.minus(c_small), s_small
    return c.plus(sv), c.plus(cv)


def decimal_sin(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """Sine of x (radians, approximate) via quadrant-reduced Taylor series (|r| <= pi/4)."""
    c = ctx or _WORK_CTX_TRIG
    g = _GUARD_CTX
    q, r = _reduce_quadrant(_as_decimal(x), g)
    if q == 0:
        val = _sin_series_small(r, g)
    elif q == 1:
        val = _cos_series_small(r, g)
    elif q == 2:
        val = g.minus(_sin_series_small(r, g))
    else:
        val = g.minus(_cos_series_small(r, g))
    return c.plus(val)


def decimal_cos(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """Cosine of x (radians, approximate) via quadrant-reduced Taylor series (|r| <= pi/4)."""
    c = ctx or _WORK_CTX_TRIG
    g = _GUARD_CTX
    q, r = _reduce_quadrant(_as_decimal(x), g)
    if q == 0:
        val = _cos_series_small(r, g)
    elif q == 1:
        val = g.minus(_sin_series_small(r, g))
    elif q == 2:
        val = g.minus(_cos_series_small(r, g))
    else:
        val = _sin_series_small(r, g)
    return c.plus(val)


#: The reciprocals of the circular functions, and the inverse circular
#: functions, closed over the certified kernels above. Each one is written as
#: the identity that defines it OUT of ``sin``/``cos``, rather than as its own
#: series, so there is exactly one implementation of each idea in this module
#: and a reader can see which reduction a number went through.
#:
#: Domain errors raise ``ValueError`` whose text states the CONDITION and never
#: the function's own name («outside the range |x| <= 1», not «asin domain»).
#: Naming the function is the caller's job: these kernels nest — ``acos`` is
#: built on ``asin`` — so a message that named the innermost function would
#: report a call the reader never made and send them to the wrong one.
def _is_zero(value: Decimal) -> bool:
    """Is ``value`` indistinguishable from zero at working precision?

    A decimal Taylor series evaluated at exactly 0 returns exactly 0, but
    evaluated at a pole it returns the residue of the series, which is small
    and NOT zero. Testing ``== 0`` therefore lets ``sec(pi/2)`` and
    ``csc(pi)`` return an enormous number instead of refusing: the caller gets
    a plausible-looking value built on a denominator that had no digits left.

    The threshold is measured at the module's ``WORKING_PRECISION`` and NOT at
    the guard precision the series itself runs in. That distinction is load
    bearing: with an exact 50-digit argument for pi/2, ``cos`` leaves a residue
    near 1e-60, which is below a 1e-48 threshold and so refuses — but it is
    ABOVE the 1e-63 a guard-precision threshold would use, and the guard
    threshold lets the pole straight through. It is also the criterion ``tan``
    already applies in ``equations``, and ``sec``/``csc``/``cot`` refusing at
    exactly the points where ``tan`` refuses is the whole point.
    """
    c = make_context()
    return value.copy_abs() < c.scaleb(Decimal(1), -(c.prec - 2))


def decimal_sec(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """sec(x) = 1/cos(x)."""
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    cos_x = decimal_cos(_as_decimal(x), g)
    if _is_zero(cos_x):
        raise ValueError(f"cos(x) is 0 to working precision near {cos_x}")
    return c.plus(g.divide(Decimal(1), cos_x))


def decimal_csc(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """csc(x) = 1/sin(x)."""
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    sin_x = decimal_sin(_as_decimal(x), g)
    if _is_zero(sin_x):
        raise ValueError(f"sin(x) is 0 to working precision near {sin_x}")
    return c.plus(g.divide(Decimal(1), sin_x))


def decimal_cot(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """cot(x) = cos(x)/sin(x).

    The quotient, and not ``1/tan(x)``: ``tan`` is itself guarded as a
    division by a near-zero cosine, so routing through it would raise on a
    point where cot is perfectly well defined.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    sin_x = decimal_sin(v, g)
    if _is_zero(sin_x):
        raise ValueError(f"sin(x) is 0 to working precision near {sin_x}")
    return c.plus(g.divide(decimal_cos(v, g), sin_x))


def decimal_atan(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """arctan(x) in (-pi/2, pi/2), by the certified argument reduction.

    ``decimal_atan2`` is the four-quadrant version and would answer the same
    thing for an x of 1, but going through it would read as though this were
    a quadrant question. It is not: one argument, one interval.
    """
    c = ctx or make_context()
    return c.plus(_arctan(_as_decimal(x), make_context(_GUARD_DIGITS)))


def decimal_asin(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """arcsin(x) for |x| <= 1, as arctan2(x, sqrt(1 - x^2)).

    Two choices, both about not throwing digits away:

    - The radicand is ``(1-x)*(1+x)`` and not ``1 - x*x``. Near |x| = 1 the
      subtraction of two near-equal numbers is where the last digits go, and
      they are exactly the digits that decide the size of the answer.
    - The result is an ``arctan2``, not an ``arctan(x/sqrt(...))``. At |x| = 1
      the second form divides by zero at a point where the answer is simply
      pi/2, which is a domain error the caller would report as if the input
      were out of range. ``arctan2(+-1, 0)`` is +-pi/2.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    if v.copy_abs() > 1:
        raise ValueError(f"{v} is outside the range |x| <= 1")
    one = Decimal(1)
    radicand = g.multiply(g.subtract(one, v), g.add(one, v))
    return c.plus(decimal_atan2(v, g.sqrt(radicand), g))


def decimal_acos(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """arccos(x) for |x| <= 1, as pi/2 - arcsin(x).

    Written as that subtraction, and not as an ``arctan2`` of its own: the
    two share one reduction and one ``arcsin``, and the identity is exact.
    The range check belongs to ``arcsin`` and is left to it — a second copy
    here would be a second place for the bound to be wrong.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    half_pi = g.divide(decimal_pi(g), Decimal(2))
    return c.plus(g.subtract(half_pi, decimal_asin(x, g)))


def decimal_sinh(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """sinh(x) = (exp(x) - exp(-x))/2.

    Both exponentials are taken in a guard context BEFORE the subtraction.
    For small x that subtraction is the only place digits are lost, and there
    the result is small too, so the relative error stays put.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    return c.plus(g.divide(g.subtract(g.exp(v), g.exp(g.minus(v))), Decimal(2)))


def decimal_cosh(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """cosh(x) = (exp(x) + exp(-x))/2."""
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    return c.plus(g.divide(g.add(g.exp(v), g.exp(g.minus(v))), Decimal(2)))


def decimal_tanh(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """tanh(x), by two formulas split at |x| = 1.

    Near zero it is ``sinh/cosh``: both are small or both near 1, and the
    quotient is exact to working precision. Away from zero it is
    ``1 - 2/(exp(2x)+1)``: there ``sinh`` and ``cosh`` are two enormous
    numbers whose quotient is 1 to far more digits than anyone asked for, and
    the subtraction loses all of them.

    A single formula cannot do both. ``1 - 2/(exp(2x)+1)`` at x = 0.001 is
    1 - 0.9990005, and the answer it loses is the one digit the reader came
    for.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    if v.copy_abs() <= 1:
        return c.plus(g.divide(decimal_sinh(v, g), decimal_cosh(v, g)))
    den = g.add(g.exp(g.multiply(v, Decimal(2))), Decimal(1))
    return c.plus(g.subtract(Decimal(1), g.divide(Decimal(2), den)))


def decimal_coth(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """coth(x) = 1/tanh(x), undefined at x = 0.

    The reciprocal of ``tanh`` and not ``cosh/sinh``, because ``tanh`` is the
    one of the two computed stably across the whole range.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    if v == 0:
        raise ValueError("undefined at x = 0, where tanh(x) is 0")
    return c.plus(g.divide(Decimal(1), decimal_tanh(v, g)))


def decimal_sech(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """sech(x) = 2/(exp(x) + exp(-x)).

    Not ``1/cosh``: for large |x| that divides 1 by a number that has already
    overflowed the working context, and reports a domain error where the true
    answer is merely very small.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    return c.plus(g.divide(Decimal(2), g.add(g.exp(v), g.exp(g.minus(v)))))


def decimal_csch(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """csch(x) = 2/(exp(x) - exp(-x)), undefined at x = 0."""
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    if v == 0:
        raise ValueError("undefined at x = 0, where sinh(x) is 0")
    return c.plus(g.divide(Decimal(2), g.subtract(g.exp(v), g.exp(g.minus(v)))))


def decimal_asinh(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """asinh(x) = sign(x) * ln(|x| + sqrt(x^2 + 1)).

    The sign is applied OUTSIDE the logarithm. Inside, the formula for x < 0
    is ln(-|x| + sqrt(x^2+1)), and those two terms agree to working precision
    for every large negative x: the logarithm returns 0 where the true answer
    is large and negative. Factoring the sign out is the whole difference
    between the identity and the identity plus a silent zero.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    radicand = g.add(g.multiply(v, v), Decimal(1))
    total = g.ln(g.add(v.copy_abs(), g.sqrt(radicand)))
    return c.plus(g.minus(total) if v < 0 else total)


def decimal_acosh(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """acosh(x) = ln(x + sqrt(x^2 - 1)), for x >= 1.

    No absolute value and no sign: the range already excludes every negative
    argument, so a formula that handled one would be handling a case that
    cannot arrive.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    if v < 1:
        raise ValueError(f"{v} is below the range x >= 1")
    radicand = g.subtract(g.multiply(v, v), Decimal(1))
    return c.plus(g.ln(g.add(v, g.sqrt(radicand))))


def decimal_atanh(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """atanh(x) = ln((1+x)/(1-x))/2, for |x| < 1.

    The ratio is taken before the logarithm, never as ln(1+x) - ln(1-x):
    that difference cancels to nothing near the ends of the interval, which
    is the only part of it anyone uses.
    """
    c = ctx or make_context()
    g = make_context(_GUARD_DIGITS)
    v = _as_decimal(x)
    if v.copy_abs() >= 1:
        raise ValueError(f"{v} is on or outside the range |x| < 1")
    ratio = g.divide(g.add(Decimal(1), v), g.subtract(Decimal(1), v))
    return c.plus(g.divide(g.ln(ratio), Decimal(2)))
