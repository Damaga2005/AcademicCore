"""F8-P1 analytic time responses (NEW).

Partial-fraction expansion with real-signal pairing so outputs stay
real. Distinct poles via cover-up residues; repeated poles via a
collocation solve for the Jordan-chain coefficients (no hidden
rounding). Complex pairs combine to real damped sinusoids.
Metrics (PO, tp, ts, steady-state value) with applicability tags; the
final-value theorem is gated on its pole condition.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.poly import (
    Polynomial,
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.circuits.control.stability import pole_inventory
from academic_core.domain.circuits.control.tf import (
    TransferFunctionTF,
    feedback,
    tf_to_zpk,
)
from academic_core.domain.circuits.math import (
    DecimalComplex,
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.math.logarithm import (
    decimal_ln10,
    decimal_log10,
)

MAX_TIME_POINTS = 10001
GROUP_TOL = Decimal("1e-6")
REAL_TOL = Decimal("1e-12")

# CI-CT-01 / CI-CT-02 measurement policy (declared, no hidden magic).
STEP_DEFAULT_POINTS = 4001
STEP_MIN_POINTS = 3
STEP_DECAY_FACTOR = Decimal(20)      # horizon = 20 / slowest |Re(pole)|
STEP_TAIL_NUM = 9                    # tail mean over the last 10% of samples
STEP_TAIL_DEN = 10
STEP_BAND_2PCT = Decimal("0.02")
STEP_RISE_LOW = Decimal("0.1")
STEP_RISE_HIGH = Decimal("0.9")
DOMINANT_FACTOR = Decimal(5)         # poles within 5x the slowest |Re| count as dominant
DOMINANT_GROUP_TOL = Decimal("1e-12")
CANCEL_DEFAULT_TOL = Decimal("1e-6")


def decimal_exp(value: Decimal, ctx=None) -> Decimal:
    """exp(value) in pure Decimal (halving reduction + Taylor, guarded)."""
    c = ctx or make_context()
    g = make_context(15)
    if value == 0:
        return c.plus(Decimal(1))
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, "exp needs a finite argument")
    # Reduce by halving until |r| <= 1/2, then square back.
    halves = 0
    r = g.plus(value)
    while r.copy_abs() > Decimal("0.5"):
        r = g.divide(r, Decimal(2))
        halves += 1
        if halves > 10000:
            raise ControlError(ControlStatus.NUMERIC_ERROR, "exp reduction failed")
    eps = g.scaleb(Decimal(1), -(g.prec + 2))
    total = g.plus(Decimal(1))
    term = g.plus(Decimal(1))
    k = 1
    while True:
        term = g.divide(g.multiply(term, r), Decimal(k))
        total = g.add(total, term)
        if term.copy_abs() < eps:
            break
        k += 1
        if k > 10000:
            raise ControlError(ControlStatus.NUMERIC_ERROR, "exp series failed")
    out = total
    for _ in range(halves):
        out = g.multiply(out, out)
    return c.plus(out)


def _complex_exp(p: DecimalComplex, t: Decimal, ctx) -> DecimalComplex:
    at = ctx.multiply(p.re, t)
    bt = ctx.multiply(p.im, t)
    mag = decimal_exp(at, ctx)
    c = decimal_cos(bt, ctx)
    s = decimal_sin(bt, ctx)
    return DecimalComplex(ctx.multiply(mag, c), ctx.multiply(mag, s))


def _check_times(times: tuple) -> tuple:
    if not isinstance(times, tuple) or len(times) == 0:
        raise ControlError(ControlStatus.INVALID, "response needs a non-empty time tuple")
    if len(times) > MAX_TIME_POINTS:
        raise ControlError(ControlStatus.INVALID, "time budget exceeded")
    out: list = []
    for t in times:
        if isinstance(t, bool):
            raise ControlError(ControlStatus.INVALID, "time rejects bool")
        dec = t if isinstance(t, Decimal) else (Decimal(t) if isinstance(t, int) else None)
        if dec is None:
            try:
                dec = Decimal(str(t))
            except Exception as exc:
                raise ControlError(ControlStatus.INVALID, "time must be numeric") from exc
        if not dec.is_finite() or dec < 0:
            raise ControlError(ControlStatus.INVALID, "time must be finite t >= 0")
        out.append(dec)
    return tuple(out)


def _group_poles(roots: tuple) -> list:
    groups: list = []
    for r in roots:
        placed = False
        for grp in groups:
            if (r - grp[0]).modulus() <= GROUP_TOL:
                grp.append(r)
                placed = True
                break
        if not placed:
            groups.append([r])
    # Deterministic order: sort groups by (re, im) of their mean.
    groups.sort(key=lambda g: (str(sum([x.re for x in g], Decimal(0))), str(sum([x.im for x in g], Decimal(0)))))
    return groups


def _complex_linsolve(rows: list) -> list:
    """Gaussian elimination over DecimalComplex with deterministic pivoting."""
    n = len(rows)
    m = [list(r) for r in rows]
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if not m[r][col].is_zero_exact():
                pivot = r
                break
        if pivot is None:
            raise ControlError(ControlStatus.SINGULAR, "collocation system singular")
        m[col], m[pivot] = m[pivot], m[col]
        piv = m[col][col]
        m[col] = [v / piv for v in m[col]]
        for r in range(n):
            if r == col:
                continue
            factor = m[r][col]
            if not factor.is_zero_exact():
                m[r] = [m[r][k] - factor * m[col][k] for k in range(n + 1)]
    return [m[i][n] for i in range(n)]


def _partial_coefficients(num: Polynomial, den: Polynomial) -> tuple:
    """Collocation partial fractions: terms c/(s-p)^k for each group.

    Returns ((pole, power, coeff), ...) with coeff DecimalComplex.
    """
    res = durand_kerner_roots(den)
    if res.status != ControlStatus.COMPLETED:
        raise ControlError(res.status, "response pole core did not converge")
    groups = _group_poles(res.roots)
    terms: list = []
    for grp in groups:
        centre = grp[0]
        for power in range(1, len(grp) + 1):
            terms.append((centre, power))
    n_terms = len(terms)
    if n_terms == 0:
        return ()
    den_degree = den.degree
    if n_terms != den_degree:
        # Grouping merged distinct poles or split a multiple root: fall back
        # to simple-pole cover-up only when every group is a singleton.
        if any(len(g) > 1 for g in groups):
            raise ControlError(ControlStatus.UNSUPPORTED, "high-multiplicity grouping ambiguous")
    # Deterministic real sample points avoiding poles.
    samples: list = []
    cand = Decimal("0.37")
    step = Decimal("0.53")
    while len(samples) < n_terms:
        ok = True
        for r in res.roots:
            if (DecimalComplex(cand, Decimal(0)) - r).modulus() <= Decimal("1e-3"):
                ok = False
                break
        if ok:
            samples.append(DecimalComplex(cand, Decimal(0)))
        cand = cand + step
        if cand > Decimal("100000"):
            raise ControlError(ControlStatus.SINGULAR, "no clean collocation points")
    rows: list = []
    for s in samples:
        try:
            rhs = num.evaluate(s) / den.evaluate(s)
        except ZeroDivisionError as exc:
            raise ControlError(ControlStatus.SINGULAR, "collocation at pole") from exc
        row: list = []
        for (pole, power) in terms:
            diff = s - pole
            if diff.is_zero_exact():
                raise ControlError(ControlStatus.SINGULAR, "collocation at pole")
            basis = DecimalComplex(Decimal(1), Decimal(0))
            for _ in range(power):
                basis = basis / diff
            row.append(basis)
        row.append(rhs)
        rows.append(row)
    coeffs = _complex_linsolve(rows)
    return tuple((terms[i][0], terms[i][1], coeffs[i]) for i in range(n_terms))


def _eval_terms(terms: tuple, t: Decimal, ctx) -> Decimal:
    total = DecimalComplex(Decimal(0), Decimal(0))
    # t^k / k! factors for repeated poles.
    for (pole, power, coeff) in terms:
        basis = _complex_exp(pole, t, ctx)
        if power >= 2:
            t_pow = ctx.power(t, power - 1) if t != 0 else (Decimal(1) if power - 1 == 0 else Decimal(0))
            fact = Decimal(1)
            for k in range(2, power):
                fact = fact * k
            scale = ctx.divide(t_pow, fact)
            basis = basis * DecimalComplex(scale, Decimal(0))
        total = total + coeff * basis
    if total.im.copy_abs() > Decimal("1e-18") * (Decimal(1) + total.re.copy_abs()):
        raise ControlError(ControlStatus.NUMERIC_ERROR, "non-real time response")
    return ctx.plus(total.re)


@dataclass(frozen=True)
class TimeResult:
    values: tuple
    times: tuple
    status: str
    tags: tuple
    detail: str = ""


def _lhp_ok(h: TransferFunctionTF) -> bool:
    res = durand_kerner_roots(h.den)
    if res.status != ControlStatus.COMPLETED:
        return False
    for z in res.roots:
        if z.re >= 0:
            return False
    return True


def _has_jw_pole(h: TransferFunctionTF) -> bool:
    res = durand_kerner_roots(h.den)
    if res.status != ControlStatus.COMPLETED:
        return False
    for z in res.roots:
        if z.re.copy_abs() <= REAL_TOL:
            return True
    return False


def step_response(h: TransferFunctionTF, times: tuple) -> TimeResult:
    if not isinstance(h, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "step needs a TF")
    t_tuple = _check_times(times)
    ctx = make_context()
    # Y(s) = H(s) / s ; extra pole at the origin.
    s_poly = make_polynomial((Decimal(1), Decimal(0)))
    y_den = h.den.multiply(s_poly)
    terms = _partial_coefficients(h.num, y_den)
    values = tuple(_eval_terms(terms, t, ctx) for t in t_tuple)
    tags: list = []
    if _has_jw_pole(h):
        tags.append("marginal-pole-present")
    if _lhp_ok(h):
        try:
            yss = h.evaluate(DecimalComplex(Decimal(0), Decimal(0)))
            if yss.im.copy_abs() <= REAL_TOL:
                tags.append("final-value-ok:" + str(ctx.plus(yss.re)))
            else:
                tags.append("final-value-blocked")
        except ControlError:
            tags.append("final-value-blocked")
    else:
        tags.append("final-value-blocked")
    return TimeResult(values=values, times=t_tuple, status="COMPLETED",
                      tags=tuple(tags), detail="partial-fractions analytic")


def impulse_response(h: TransferFunctionTF, times: tuple) -> TimeResult:
    if not isinstance(h, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "impulse needs a TF")
    t_tuple = _check_times(times)
    ctx = make_context()
    terms = _partial_coefficients(h.num, h.den)
    values = tuple(_eval_terms(terms, t, ctx) for t in t_tuple)
    tags: list = []
    if _has_jw_pole(h):
        tags.append("marginal-pole-present")
    return TimeResult(values=values, times=t_tuple, status="COMPLETED",
                      tags=tuple(tags), detail="partial-fractions analytic")


def first_order_step(k: Decimal, tau: Decimal, t: Decimal) -> Decimal:
    ctx = make_context()
    if tau <= 0:
        raise ControlError(ControlStatus.INVALID, "tau > 0 required")
    if t < 0:
        raise ControlError(ControlStatus.INVALID, "t >= 0 required")
    ratio = ctx.divide(t, tau)
    exp_term = decimal_exp(ctx.minus(ratio), ctx)
    return ctx.multiply(k, ctx.subtract(Decimal(1), exp_term))


def first_order_impulse(k: Decimal, tau: Decimal, t: Decimal) -> Decimal:
    ctx = make_context()
    if tau <= 0:
        raise ControlError(ControlStatus.INVALID, "tau > 0 required")
    if t < 0:
        raise ControlError(ControlStatus.INVALID, "t >= 0 required")
    ratio = ctx.divide(t, tau)
    return ctx.divide(ctx.multiply(k, decimal_exp(ctx.minus(ratio), ctx)), tau)


@dataclass(frozen=True)
class SecondOrderMetrics:
    omega_n: str
    zeta: str
    overshoot: str
    peak_time: str
    settling_2pct: str
    poles_re: str
    poles_im: str
    regime: str


def second_order_metrics(omega_n: Decimal, zeta: Decimal) -> SecondOrderMetrics:
    ctx = make_context()
    if omega_n <= 0:
        raise ControlError(ControlStatus.INVALID, "omega_n > 0 required")
    if zeta < 0:
        raise ControlError(ControlStatus.INVALID, "zeta >= 0 required")
    pi = decimal_pi(ctx)
    if zeta < 1:
        one_minus = ctx.subtract(Decimal(1), ctx.multiply(zeta, zeta))
        root = decimal_sqrt(one_minus, ctx)
        wd = ctx.multiply(omega_n, root)
        po = decimal_exp(ctx.minus(ctx.divide(ctx.multiply(pi, zeta), root)), ctx)
        tp = ctx.divide(pi, wd)
        ts = ctx.divide(Decimal(4), ctx.multiply(zeta, omega_n))
        pre = ctx.minus(ctx.multiply(zeta, omega_n))
        pim = ctx.plus(wd)
        regime = "underdamped"
    elif zeta == 1:
        po = Decimal(0)
        tp = ""
        ts = ctx.divide(Decimal(4), omega_n)
        pre = ctx.minus(omega_n)
        pim = Decimal(0)
        regime = "critically-damped"
    else:
        po = Decimal(0)
        tp = ""
        ts = ""
        disc = ctx.subtract(ctx.multiply(zeta, zeta), Decimal(1))
        root = decimal_sqrt(disc, ctx)
        pre = ctx.minus(ctx.multiply(omega_n, ctx.add(zeta, root)))
        pim = Decimal(0)
        regime = "overdamped"
    return SecondOrderMetrics(
        omega_n=str(omega_n), zeta=str(zeta), overshoot=str(po),
        peak_time=str(tp), settling_2pct=str(ts),
        poles_re=str(pre), poles_im=str(pim), regime=regime,
    )


# ==========================================================================
# CI-CT-01 / CI-CT-02 (spec 13.3.2): time-response specifications.
#
# Two layers, kept apart on purpose:
#   * analytic closed forms -- first-order 10-90%/2%/95% ratios, the
#     overshoot inversion, and the second-order reference reused verbatim
#     from ``second_order_metrics``;
#   * an INDEPENDENT measurement read off the sampled step curve of the
#     closed loop T = L / (1 + L), so the report never merely repeats the
#     formula it already trusts.
# Everything stays Decimal/Fraction; no float crosses this layer. What
# cannot be measured honestly (unstable / marginal closed loop) is declared
# via ControlStatus instead of a meaningless number.
# ==========================================================================


def _to_decimal(value: object, label: str) -> Decimal:
    """Normalise a user scalar to Decimal (int/Fraction/str accepted, bool rejected)."""
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, label + " rejects bool")
    if isinstance(value, Decimal):
        out = value
    elif isinstance(value, int):
        out = Decimal(value)
    elif isinstance(value, Fraction):
        ctx = make_context()
        out = ctx.divide(Decimal(value.numerator), Decimal(value.denominator))
    elif isinstance(value, str):
        try:
            out = Decimal(value.strip())
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, label + " bad numeric string") from exc
    else:
        raise ControlError(ControlStatus.INVALID, label + " must be Decimal/int/Fraction/str")
    if not out.is_finite():
        raise ControlError(ControlStatus.INVALID, label + " must be finite")
    return out


def decimal_ln(value: Decimal, ctx=None) -> Decimal:
    """Natural logarithm ``ln(value)`` for ``value > 0`` (pure Decimal).

    Built from the shared primitives ``ln(x) = ln(10) * log10(x)`` (the
    ``logarithm`` module exposes ``decimal_ln10`` and ``decimal_log10``);
    no ``math`` module, no float, working precision 50.
    """
    c = ctx or make_context()
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, "ln needs a Decimal argument")
    if not value.is_finite() or value <= 0:
        raise ControlError(ControlStatus.INVALID, "ln domain is x > 0")
    return c.multiply(decimal_ln10(c), decimal_log10(value, c))


@dataclass(frozen=True)
class FirstOrderMetrics:
    """Analytic specifications of the first-order system ``K / (tau s + 1)``."""

    dc_gain: str
    rise_time_10_90: str
    settling_2pct: str
    t95: str
    tr_ratio: str
    ts_ratio: str
    t95_ratio: str
    status: ControlStatus
    detail: str = ""


def first_order_metrics(k, tau) -> FirstOrderMetrics:
    """Closed-form specs of ``K/(tau s + 1)``: ``tau*ln 9``, ``tau*ln 50``, ``tau*ln 20``.

    ``tr_ratio``/``ts_ratio``/``t95_ratio`` are the pure coefficients
    ``ln 9`` (~2.197), ``ln 50`` (~3.912) and ``ln 20`` (~2.996) so the
    scaling by ``tau`` is checkable without recomputing the logarithms.
    ``tau > 0`` is required; anything else is ``ControlStatus.INVALID``.
    """
    ctx = make_context()
    gain = _to_decimal(k, "k")
    time_constant = _to_decimal(tau, "tau")
    if time_constant <= 0:
        raise ControlError(ControlStatus.INVALID, "tau > 0 required")
    ln9 = decimal_ln(Decimal(9), ctx)
    ln50 = decimal_ln(Decimal(50), ctx)
    ln20 = decimal_ln(Decimal(20), ctx)
    return FirstOrderMetrics(
        dc_gain=str(gain),
        rise_time_10_90=str(ctx.multiply(time_constant, ln9)),
        settling_2pct=str(ctx.multiply(time_constant, ln50)),
        t95=str(ctx.multiply(time_constant, ln20)),
        tr_ratio=str(ln9),
        ts_ratio=str(ln50),
        t95_ratio=str(ln20),
        status=ControlStatus.COMPLETED,
        detail="first-order K/(tau s + 1); times are exact logarithm ratios of tau",
    )


def zeta_from_overshoot(overshoot) -> Decimal:
    """Invert the peak overshoot: ``zeta = -ln(Mp) / sqrt(pi^2 + ln^2 Mp)``.

    ``overshoot`` is the dimensionless fraction ``0 < Mp < 1`` (``0.1630``
    means 16.30 %). A value outside that open interval, or a non-numeric
    input, raises ``ControlError`` with ``ControlStatus.INVALID``.
    """
    ctx = make_context()
    mp = _to_decimal(overshoot, "overshoot")
    if not (mp > 0 and mp < 1):
        raise ControlError(ControlStatus.INVALID, "overshoot must satisfy 0 < Mp < 1")
    ln_mp = decimal_ln(mp, ctx)
    pi = decimal_pi(ctx)
    numerator = ctx.minus(ln_mp)
    denominator = decimal_sqrt(
        ctx.add(ctx.multiply(pi, pi), ctx.multiply(ln_mp, ln_mp)), ctx)
    return ctx.divide(numerator, denominator)


@dataclass(frozen=True)
class _Measured:
    """Raw measurement read off one sampled step curve (unavailable -> None)."""

    steady_state: Decimal
    overshoot_pct: Decimal
    peak_time: object
    rise_time: object
    settling: object


def _time_grid(t_end: Decimal, points: int) -> tuple:
    """Deterministic grid 0, dt, ..., t_end with ``points`` samples."""
    ctx = make_context()
    step = ctx.divide(t_end, Decimal(points - 1))
    out = [ctx.multiply(step, Decimal(i)) for i in range(points)]
    out[-1] = t_end
    return tuple(out)


def _first_crossing(times: tuple, values: tuple, target: Decimal):
    """First time the curve reaches ``target`` (linear interpolation), else None."""
    ctx = make_context()
    n = len(values)
    if values[0] >= target:
        return times[0]
    for i in range(1, n):
        if values[i] >= target:
            prev = values[i - 1]
            if values[i] == prev:
                return times[i]
            frac = ctx.divide(ctx.subtract(target, prev), ctx.subtract(values[i], prev))
            return ctx.add(times[i - 1],
                           ctx.multiply(frac, ctx.subtract(times[i], times[i - 1])))
    return None


def _measure(times: tuple, values: tuple) -> _Measured:
    """Measure overshoot, peak/rise/settling times and tail mean from a curve.

    Every step is a documented rule: the steady-state value is the mean of
    the last 10 % of samples; the peak time is refined by a three-point
    parabola; the rise time is the first 10 %/90 % crossing of the steady
    state; the settling time is the last excursion of the 2 % band,
    interpolated on its way back in.
    """
    ctx = make_context()
    n = len(values)
    if n < 2:
        raise ControlError(ControlStatus.INVALID, "measurement needs >= 2 samples")
    tail_start = (n * STEP_TAIL_NUM) // STEP_TAIL_DEN
    if tail_start >= n:
        tail_start = n - 1
    tail = values[tail_start:]
    total = Decimal(0)
    for v in tail:
        total = ctx.add(total, v)
    yss = ctx.divide(total, Decimal(len(tail)))
    if yss < 0:  # a response that settles below zero is measured upside down
        up = _measure(times, tuple(ctx.minus(v) for v in values))
        return replace(up, steady_state=yss)

    kmax = 0
    for i in range(1, n):
        if values[i] > values[kmax]:
            kmax = i
    peak = values[kmax]
    if yss != 0:
        over = ctx.divide(ctx.multiply(ctx.subtract(peak, yss), Decimal(100)), yss)
    else:
        over = Decimal(0)
    if over < 0:
        over = Decimal(0)

    peak_time = None
    if 0 < kmax < n - 1:
        y0, y1, y2 = values[kmax - 1], values[kmax], values[kmax + 1]
        curvature = ctx.add(ctx.subtract(y0, ctx.multiply(Decimal(2), y1)), y2)
        if curvature != 0:
            offset = ctx.divide(ctx.subtract(y0, y2),
                                ctx.multiply(Decimal(2), curvature))
            dt = ctx.subtract(times[kmax], times[kmax - 1])
            peak_time = ctx.add(times[kmax], ctx.multiply(offset, dt))
        else:
            peak_time = times[kmax]

    rise_time = None
    if yss > 0:
        t_low = _first_crossing(times, values, ctx.multiply(STEP_RISE_LOW, yss))
        t_high = _first_crossing(times, values, ctx.multiply(STEP_RISE_HIGH, yss))
        if t_low is not None and t_high is not None:
            rise_time = ctx.subtract(t_high, t_low)

    settling = None
    if yss != 0:
        threshold = ctx.multiply(STEP_BAND_2PCT, yss.copy_abs())
        last_bad = None
        for i in range(n - 1, -1, -1):
            if ctx.subtract(values[i], yss).copy_abs() > threshold:
                last_bad = i
                break
        if last_bad is None:
            settling = Decimal(0)
        elif last_bad != n - 1:
            d_last = ctx.subtract(values[last_bad], yss).copy_abs()
            d_next = ctx.subtract(values[last_bad + 1], yss).copy_abs()
            if d_last == d_next:
                settling = times[last_bad + 1]
            else:
                frac = ctx.divide(ctx.subtract(d_last, threshold),
                                  ctx.subtract(d_last, d_next))
                settling = ctx.add(
                    times[last_bad],
                    ctx.multiply(frac, ctx.subtract(times[last_bad + 1], times[last_bad])))

    return _Measured(steady_state=yss, overshoot_pct=over,
                     peak_time=peak_time, rise_time=rise_time, settling=settling)


@dataclass(frozen=True)
class StepSpecs:
    """Measured step specifications plus the analytic reference when available."""

    overshoot_pct: str
    peak_time: str
    rise_time_10_90: str
    settling_2pct: str
    steady_state_value: str
    samples: int
    grid: tuple
    analytic: dict
    status: ControlStatus
    detail: str = ""


def _closed_loop_stability(tf_h: TransferFunctionTF):
    """Declare the closed-loop stability (never measure a divergent curve)."""
    inv = pole_inventory(tf_h)
    verdict = inv.routh.verdict
    if verdict == "UNSTABLE":
        return (ControlStatus.INVALID,
                "closed loop unstable (" + str(inv.routh.rhp_count)
                + " RHP pole(s)); step specifications not defined")
    if verdict == "MARGINAL":
        return (ControlStatus.UNSUPPORTED,
                "closed loop marginal (pole(s) on the jw axis); no settling value")
    if inv.status == ControlStatus.INCONSISTENT:
        return ControlStatus.INCONSISTENT, "DK/Routh disagree on the closed-loop poles"
    if inv.status != ControlStatus.COMPLETED:
        return ControlStatus.UNSUPPORTED, "closed-loop pole core: " + inv.detail
    return ControlStatus.COMPLETED, "closed loop stable (0 RHP poles)"


def _auto_t_end(poles: tuple) -> Decimal:
    """Horizon ``20 / slowest |Re(pole)|`` (declared default, always finite here)."""
    ctx = make_context()
    slowest = None
    for z in poles:
        magnitude = z.re.copy_abs()
        if magnitude > 0 and (slowest is None or magnitude < slowest):
            slowest = magnitude
    if slowest is None or slowest == 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "no decaying pole to size the horizon")
    return ctx.divide(STEP_DECAY_FACTOR, slowest)


def _analytic_reference(closed: TransferFunctionTF) -> dict:
    """Second-order analytic reference via ``second_order_metrics`` (else empty)."""
    ctx = make_context()
    if closed.num.degree != 0 or closed.den.degree != 2:
        return {}
    a, b, c = closed.den.coeffs
    if a == 0 or c <= 0:
        return {}
    wn = decimal_sqrt(ctx.divide(c, a), ctx)
    if wn <= 0:
        return {}
    # den = a s^2 + b s + c -> s^2 + (b/a) s + (c/a); 2 zeta wn = b/a.
    zeta = ctx.divide(b, ctx.multiply(Decimal(2), ctx.multiply(a, wn)))
    try:
        met = second_order_metrics(wn, zeta)
    except ControlError:
        return {}
    return {
        "form": "second-order",
        "omega_n": str(wn),
        "zeta": str(zeta),
        "regime": met.regime,
        "overshoot_pct": str(ctx.multiply(Decimal(met.overshoot), Decimal(100))),
        "peak_time": met.peak_time,
        "settling_2pct": met.settling_2pct,
    }


def step_specifications(loop: TransferFunctionTF, *, t_end=None, points=None) -> StepSpecs:
    """Measure the step specifications of the unity-feedback closed loop.

    The closed loop is ``T = L / (1 + L)`` (``feedback(loop)``); its step
    response is sampled by :func:`step_response` on the deterministic grid
    ``0 .. t_end`` and the classic specifications are READ off the curve:
    overshoot, peak time, 10-90 % rise time, 2 % settling time and the
    steady-state value (mean of the tail). ``t_end`` defaults to
    ``20 / slowest |Re(pole)|`` and ``points`` to 4001 samples.

    When the closed loop is second order the analytic reference
    (``second_order_metrics``) is attached under ``analytic``. An unstable
    or marginal closed loop is DECLARED (``INVALID`` / ``UNSUPPORTED``)
    instead of returning a divergent curve turned into numbers.
    """
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "step specifications need a loop TF")
    closed = feedback(loop)
    status, why = _closed_loop_stability(closed)
    if status != ControlStatus.COMPLETED:
        return StepSpecs(
            overshoot_pct="", peak_time="", rise_time_10_90="",
            settling_2pct="", steady_state_value="", samples=0, grid=(),
            analytic={}, status=status, detail=why)

    if t_end is None:
        horizon = _auto_t_end(pole_inventory(closed).poles)
    else:
        horizon = _to_decimal(t_end, "t_end")
        if horizon <= 0:
            raise ControlError(ControlStatus.INVALID, "t_end > 0 required")
    npts = STEP_DEFAULT_POINTS if points is None else points
    if isinstance(npts, bool) or not isinstance(npts, int):
        raise ControlError(ControlStatus.INVALID, "points must be an int")
    if npts < STEP_MIN_POINTS or npts > MAX_TIME_POINTS:
        raise ControlError(ControlStatus.INVALID, "points must be in [3, 10001]")

    grid = _time_grid(horizon, npts)
    try:
        curve = step_response(closed, grid)
    except ControlError as exc:
        return StepSpecs(
            overshoot_pct="", peak_time="", rise_time_10_90="",
            settling_2pct="", steady_state_value="", samples=0, grid=(),
            analytic={}, status=exc.status,
            detail="step curve unavailable: " + str(exc))
    meas = _measure(curve.times, curve.values)
    analytic = _analytic_reference(closed)
    detail = ("measured on " + str(npts) + " samples over [0, " + str(horizon)
              + "]; steady state = tail mean (" + str(STEP_TAIL_NUM) + "/"
              + str(STEP_TAIL_DEN) + " of samples)")
    return StepSpecs(
        overshoot_pct=str(meas.overshoot_pct),
        peak_time="" if meas.peak_time is None else str(meas.peak_time),
        rise_time_10_90="" if meas.rise_time is None else str(meas.rise_time),
        settling_2pct="" if meas.settling is None else str(meas.settling),
        steady_state_value=str(meas.steady_state),
        samples=npts,
        grid=grid,
        analytic=analytic,
        status=ControlStatus.COMPLETED,
        detail=detail,
    )


@dataclass(frozen=True)
class DominantPoleReport:
    """Closed-loop poles and the dominant (slowest) subset."""

    poles: tuple
    dominant: tuple
    slowest_magnitude: str
    ratio: str
    verdict: str
    status: ControlStatus
    detail: str = ""


def _distinct_magnitudes(magnitudes: list) -> list:
    """Group near-equal |Re| values (relative tolerance, no float)."""
    out: list = []
    for value in sorted(magnitudes):
        if out and (value - out[-1]) <= DOMINANT_GROUP_TOL * (Decimal(1) + out[-1]):
            continue
        out.append(value)
    return out


def dominant_poles(loop: TransferFunctionTF) -> DominantPoleReport:
    """Dominant (slowest) closed-loop poles of ``T = L / (1 + L)``.

    A pole is called dominant when its ``|Re|`` is within
    ``DOMINANT_FACTOR`` (5x) of the slowest one; ``ratio`` reports how far
    the next distinct pole is (``""`` when there is no separation). An
    unstable or marginal closed loop is declared, not reported as dominant.
    """
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "dominant poles need a loop TF")
    closed = feedback(loop)
    status, why = _closed_loop_stability(closed)
    poles = pole_inventory(closed).poles
    rendered = tuple((str(z.re), str(z.im)) for z in poles)
    if status != ControlStatus.COMPLETED or not poles:
        return DominantPoleReport(poles=rendered, dominant=(), slowest_magnitude="",
                                  ratio="", verdict=why, status=status, detail=why)
    magnitudes = [z.re.copy_abs() for z in poles]
    distinct = _distinct_magnitudes(magnitudes)
    slowest = distinct[0]
    limit = slowest * DOMINANT_FACTOR
    dominant = tuple(rendered[i] for i, z in enumerate(poles)
                     if z.re.copy_abs() <= limit)
    ratio = "" if len(distinct) < 2 else str(distinct[1])
    verdict = (str(len(dominant)) + " of " + str(len(poles))
               + " poles within " + str(DOMINANT_FACTOR) + "x the slowest |Re|")
    detail = ("closed loop stable; slowest |Re| = " + str(slowest)
              + "; next distinct |Re| = " + (ratio if ratio else "none"))
    return DominantPoleReport(poles=rendered, dominant=dominant,
                              slowest_magnitude=str(slowest), ratio=ratio,
                              verdict=verdict, status=ControlStatus.COMPLETED,
                              detail=detail)


@dataclass(frozen=True)
class CancellationReport:
    """Near pole-zero cancellations of a TF (distance <= tol), declared and explained."""

    tol: str
    pairs: tuple
    near_count: int
    min_distance: str
    verdict: str
    status: ControlStatus
    detail: str = ""


def pole_zero_cancellation(loop: TransferFunctionTF,
                           tol: Decimal = CANCEL_DEFAULT_TOL) -> CancellationReport:
    """Report zero/pole pairs whose distance is ``<= tol`` (default 1e-6).

    Each flagged pair carries its zero and pole coordinates and the exact
    distance as strings; the minimum distance is always reported so a
    "no cancellation" verdict is checkable rather than asserted. A TF with
    no finite zeros cannot cancel, and is declared as such.
    """
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "cancellation needs a TF")
    threshold = _to_decimal(tol, "tol")
    if threshold < 0:
        raise ControlError(ControlStatus.INVALID, "tol >= 0 required")
    try:
        zpk = tf_to_zpk(loop)
    except ControlError as exc:
        return CancellationReport(tol=str(threshold), pairs=(), near_count=0,
                                  min_distance="",
                                  verdict="no finite zero/pole structure",
                                  status=exc.status, detail=str(exc))
    if len(zpk.zeros) == 0:
        return CancellationReport(tol=str(threshold), pairs=(), near_count=0,
                                  min_distance="",
                                  verdict="no zeros: no cancellation possible",
                                  status=ControlStatus.COMPLETED,
                                  detail="numerator has no finite zeros")
    best = None
    near: list = []
    for zero in zpk.zeros:
        for pole in zpk.poles:
            distance = (zero - pole).modulus()
            if best is None or distance < best:
                best = distance
            if distance <= threshold:
                near.append((str(zero.re), str(zero.im), str(pole.re),
                             str(pole.im), str(distance)))
    min_distance = Decimal(0) if best is None else best
    verdict = "near pole-zero cancellation" if near else "no near cancellation"
    detail = ("pairs with |z - p| <= tol = " + str(threshold)
              + "; minimum distance = " + str(min_distance))
    return CancellationReport(tol=str(threshold), pairs=tuple(near),
                              near_count=len(near), min_distance=str(min_distance),
                              verdict=verdict, status=ControlStatus.COMPLETED,
                              detail=detail)
