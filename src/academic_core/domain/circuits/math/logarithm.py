"""Decimal logarithm and integer-root primitives (F8-D6).

Pure-``Decimal`` implementations in the D1 numeric model: no ``math``,
no ``cmath``, no ``float``/``complex``, no numpy. Every routine builds
its own explicit ``decimal.Context`` (working precision plus guard
digits) and never reads or mutates the ambient global context.

Two primitives, one coherent source:

* ``decimal_nth_root(x, n)`` — Newton's method for ``x**(1/n)``,
  ``x > 0``. Used for log-grid ratios ``r = 10**(1/ppd)``. Starting
  point ``x0 = 1`` for ``x < 1`` else ``x0 = x`` satisfies
  ``x0**n >= x``, hence monotone convergence from above; both the step
  and the residual ``|y**n - x|`` are verified before returning.
* ``decimal_log10(x)`` — ``x = m * 10**e`` decomposition (exact,
  ``m`` in ``[1, 10)``) with ``log10(x) = e + ln(m)/ln(10)``; ``ln``
  via the atanh series ``ln(m) = 2*S((m-1)/(m+1))``; ``ln(10)`` from the
  same series as ``ln(2) + ln(5)`` (fast arguments ``1/3``, ``1/2``... as
  ``(2-1)/(2+1)``, ``(5-1)/(5+1)``), cached per precision. Used for dB
  magnitudes.

Iteration caps are tripwires that raise ``ArithmeticError`` — a series
or Newton loop that exhausts its budget never returns a silently
truncated value (D1 ``trig`` precedent).
"""

from __future__ import annotations

from decimal import Context, Decimal, ROUND_HALF_EVEN

WORKING_PRECISION = 50

#: Guard digits for internal series/Newton evaluation (same margin as
#: D1 ``trig``; local constant to avoid coupling to a private name).
_GUARD_DIGITS = 15

#: Iteration tripwires (never hit in practice; see module docstring).
_MAX_NEWTON_ITERATIONS = 1000
_MAX_SERIES_TERMS = 10000


def make_context(extra: int = 0) -> Context:
    """Fresh explicit context (never the ambient global one)."""
    return Context(prec=WORKING_PRECISION + extra, rounding=ROUND_HALF_EVEN)


def _as_decimal(value: int | Decimal) -> Decimal:
    if isinstance(value, bool):
        raise TypeError("bool is not an accepted numeric input")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, Decimal):
        return value
    raise TypeError(f"expected int or Decimal, got {type(value).__name__}")


def _check_n(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError(f"root index must be an int, got {type(n).__name__}")
    if n < 1:
        raise ValueError(f"root index must be >= 1, got {n}")
    return n


def decimal_nth_root(x: Decimal | int, n: int,
                     ctx: Context | None = None) -> Decimal:
    """Principal real ``x**(1/n)`` for ``x >= 0``, integer ``n >= 1``.

    Newton's method on ``y**n - x = 0`` from above. The starting point
    is ``x0 = 10**(floor(adjusted(x)/n) + 1)`` (``adjusted()`` is
    context-free), so ``x0**n >= x`` and convergence is monotone from
    above; a bounded safety loop bumps ``x0`` by decades until that
    holds. The old ``x0 = x`` start needed ~2000 linear steps for
    inputs like ``1E100`` with ``n = 10`` and tripped the iteration
    tripwire. Returns only when both the step and the residual
    ``|y**n - x|`` clear explicit tolerances derived from the working
    precision; otherwise raises ``ArithmeticError``.
    """
    n = _check_n(n)
    xv = _as_decimal(x)
    c = ctx or make_context()
    if xv < 0:
        raise ValueError("decimal_nth_root of negative value")
    if xv == 0:
        return c.plus(Decimal(0))
    if n == 1:
        return c.plus(xv)
    g = make_context(_GUARD_DIGITS)
    # Step gate: Newton converges quadratically, so a threshold a few
    # ulps above the guard-precision rounding floor is crossed in a
    # single step once close — while a threshold AT the floor (or the
    # series-style prec+2 used for genuinely vanishing Taylor terms)
    # would stall forever on rounding noise. The residual gate below is
    # the real correctness check; the step gate only stops the loop.
    eps = g.scaleb(Decimal(1), 5 - g.prec)
    # Residual gate: y**n needs n-1 rounded multiplications at guard
    # precision, so the checkable residual floor is ~n ulps of |x|.
    # Anything tighter would be unprovable (and would trip on its own
    # rounding); anything looser would weaken the guarantee. The final
    # result is still rounded to the caller precision far above this.
    scale = xv.copy_abs()
    if scale < 1:
        scale = Decimal(1)
    tol = g.multiply(g.multiply(Decimal(n), g.scaleb(Decimal(10), 2 - g.prec)),
                     scale)
    # Exponent-based start: 10**(floor(e/n) + 1) with e = adjusted(x).
    # adjusted() is exact and context-free; scaleb of the single digit
    # 1 is exact too, so the start itself never depends on any context.
    y = g.scaleb(Decimal(1), xv.adjusted() // n + 1)
    for _ in range(1000):
        if g.power(y, n) >= xv:
            break
        y = g.multiply(y, Decimal(10))
    else:  # pragma: no cover - estimate construction guarantees exit
        raise ArithmeticError(
            f"decimal_nth_root could not bracket x={xv}, n={n}"
        )
    root = _newton_root(xv, n, y, g, eps, tol)
    if root is None:
        # CI-16 (2026-11-23): from the decade start, Newton shrinks the error by only
        # ~(n-1)/n per step while far from the root, so for large ``n`` (e.g. 10**(1/500),
        # a log grid with 500 points per decade) it ran out of iterations. Retry from
        # exp(ln(x)/n) (libmpdec, deterministic). Newton on the convex y**n - x lands above
        # the root after one step from any y > 0 and then descends monotonically; the same
        # step and residual gates decide. Inputs that converged before never reach this
        # branch, so their results are unchanged bit for bit.
        y0 = g.exp(g.divide(g.ln(xv), Decimal(n)))
        root = _newton_root(xv, n, y0, g, eps, tol)
    if root is not None:
        return c.plus(root)
    raise ArithmeticError(
        f"decimal_nth_root failed to converge for x={xv}, n={n}; "
        f"refusing silent truncation"
    )


def _newton_root(xv: Decimal, n: int, y: Decimal, g: Context, eps: Decimal,
                 tol: Decimal) -> Decimal | None:
    """Newton on ``y**n - x`` from ``y``; the root at guard precision, or None."""
    nn = Decimal(n)
    for _ in range(_MAX_NEWTON_ITERATIONS):
        y_pow = g.power(y, n - 1) if n > 1 else g.plus(Decimal(1))
        y_new = g.divide(
            g.add(g.multiply(Decimal(n - 1), y), g.divide(xv, y_pow)),
            nn,
        )
        # copy_abs(): bare abs() would round through the ambient global
        # context (same bug class as DecimalComplex.modulus()).
        step = g.subtract(y_new, y).copy_abs()
        y = y_new
        if step < eps:
            if g.subtract(g.power(y, n), xv).copy_abs() <= tol:
                return y
            return None
    return None


_ODD_DECIMALS = tuple(Decimal(2 * k + 1) for k in range(128))


def _atanh_series(t: Decimal, ctx: Context) -> Decimal:
    """S(t) = t + t^3/3 + t^5/5 + ... ; caller keeps |t| well below 1."""
    eps = ctx.scaleb(Decimal(1), -(ctx.prec + 2))
    total = ctx.plus(Decimal(0))
    t2 = ctx.multiply(t, t)
    power = t
    odds = _ODD_DECIMALS
    n_odds = len(odds)
    mul = ctx.multiply
    add = ctx.add
    div = ctx.divide
    for k in range(_MAX_SERIES_TERMS):
        term = div(power, odds[k] if k < n_odds else Decimal(2 * k + 1))
        total = add(total, term)
        if term.copy_abs() < eps:
            return total
        power = mul(power, t2)
    raise ArithmeticError(
        "atanh series failed to converge; refusing silent truncation"
    )


_D1 = Decimal(1)
_D2 = Decimal(2)
_D_LO = Decimal("0.8")
_D_HI = Decimal("1.25")


def _ln_of(m: Decimal, ctx: Context) -> Decimal:
    """ln(m) for m > 0 via argument reduction m -> m^(1/2^r) and t = (u-1)/(u+1)."""
    u = m
    mult = 2
    # Reduce u towards 1 via up to 4 exact square roots so |t| <= 0.08 -> ~25 series terms
    if u > _D_HI or u < _D_LO:
        sqrt = ctx.sqrt
        for _ in range(4):
            u = sqrt(u)
            mult <<= 1
            if _D_LO <= u <= _D_HI:
                break
    t = ctx.divide(ctx.subtract(u, _D1), ctx.add(u, _D1))
    return ctx.multiply(Decimal(mult), _atanh_series(t, ctx))


_LN10_CACHE: dict[int, Decimal] = {}


def decimal_ln10(ctx: Context | None = None) -> Decimal:
    """ln(10) = ln(2) + ln(5) from the shared atanh series.

    Single coherent source for every logarithm here; cached per
    precision (explicit-precision key, deterministic, no ambient state).
    """
    c = ctx or make_context()
    hit = _LN10_CACHE.get(c.prec)
    if hit is not None:
        return c.plus(hit)
    g = make_context(_GUARD_DIGITS)
    value = g.add(_ln_of(Decimal(2), g), _ln_of(Decimal(5), g))
    _LN10_CACHE[g.prec] = value
    return c.plus(value)


def decimal_log10(x: Decimal | int, ctx: Context | None = None) -> Decimal:
    """log10(x) for x > 0: exact ``x = m * 10**e`` split, ``m`` in [1, 10).

    ``log10(x) = e + ln(m)/ln(10)``; ``log10(1)`` is exactly ``0`` (the
    series term vanishes and ``e`` is ``0``). Raises ``ValueError`` for
    ``x <= 0``.
    """
    xv = _as_decimal(x)
    c = ctx or make_context()
    if xv <= 0:
        raise ValueError(f"decimal_log10 domain is x > 0, got {xv}")
    g = make_context(_GUARD_DIGITS)
    e = xv.adjusted()
    m = g.scaleb(xv, -e)
    if m == 1:
        return c.plus(Decimal(e))
    ln_m = _ln_of(m, g)
    ln10 = decimal_ln10(g)
    return c.plus(g.add(Decimal(e), g.divide(ln_m, ln10)))
