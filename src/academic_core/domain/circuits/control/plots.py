"""F8-P1 plot-data layer for the coordinated control views (NEW).

Exact curves the UI paints without recomputing anything: root-locus
branches tracked across a deterministic gain grid, the closed-loop unit
step response, a Bode sweep and a mirrored Nyquist diagram. Every
coordinate or value is a ``str`` of a ``Decimal`` (or a pair of them);
nothing in this module converts to a binary floating-point number, and
no value is invented when it cannot be produced -- such cases are
declared through ``ControlStatus``/``detail`` instead of being faked.

The layer is a pure consumer of the F8-P1 engine: ``tf``/``locus``/
``response``/``margins``/``stability`` do all the analysis, and this
module only samples, orders and mirrors it. There is no second solver
and no duplicated argument-principle logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.locus import (
    MAX_LOCUS_GAINS,
    asymptote_report,
    jw_crossings,
    locus,
    locus_point,
)
from academic_core.domain.engineering.control.margins import (
    NYQUIST_OMEGA_MAX,
    NYQUIST_POINTS_PER_DECADE,
    _wrapped_phase_deg,
    nyquist,
)
from academic_core.domain.engineering.control.response import (
    MAX_TIME_POINTS,
    STEP_MIN_POINTS,
    _auto_t_end,
    _closed_loop_stability,
    _time_grid,
    step_response,
)
from academic_core.domain.engineering.control.stability import pole_inventory
from academic_core.domain.engineering.control.tf import (
    TransferFunctionTF,
    feedback,
    make_tf,
    tf_to_zpk,
)
from academic_core.domain.engineering.math import DecimalComplex, make_context
from academic_core.domain.engineering.math.logarithm import (
    decimal_log10,
    decimal_nth_root,
)

# Declared budgets (deterministic plotting policy, never a silent guess).
MAX_LOCUS_DECADES = 6
MAX_BODE_PER_DECADE = 200
MAX_BODE_POINTS = 20000
NYQUIST_CURVE_W_MIN = Decimal("1e-6")


def _as_decimal(value: object, label: str, *, positive: bool = False) -> Decimal:
    """Normalise a user scalar to Decimal (int/str/Decimal accepted, bool rejected)."""
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, label + " rejects bool")
    if isinstance(value, Decimal):
        out = value
    elif isinstance(value, int):
        out = Decimal(value)
    elif isinstance(value, str):
        try:
            out = Decimal(value.strip())
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, label + " bad numeric string") from exc
    else:
        raise ControlError(ControlStatus.INVALID, label + " must be Decimal/int/str")
    if not out.is_finite():
        raise ControlError(ControlStatus.INVALID, label + " must be finite")
    if positive and out <= 0:
        raise ControlError(ControlStatus.INVALID, label + " must be positive")
    return out


def _pos_int(value: object, label: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ControlError(ControlStatus.INVALID, label + " must be an int")
    if value < low or value > high:
        raise ControlError(ControlStatus.INVALID,
                           label + " must be in [" + str(low) + ", " + str(high) + "]")
    return value


def _geometric_grid(start: Decimal, stop: Decimal, count: int, ctx) -> tuple:
    """``count`` values from ``start`` to ``stop`` (constant log ratio, closed form)."""
    if count < 2:
        return (ctx.plus(start),)
    ratio = decimal_nth_root(ctx.divide(stop, start), count - 1, ctx)
    out: list = []
    current = start
    for _ in range(count):
        out.append(ctx.plus(current))
        current = ctx.multiply(current, ratio)
    out[-1] = ctx.plus(stop)
    return tuple(out)


def _log_grid(start: Decimal, stop: Decimal, per_decade: int, ctx) -> tuple:
    """Geometric grid from ``start`` to ``stop`` with ``per_decade`` samples/decade."""
    if stop <= start:
        return (ctx.plus(start),)
    ratio = decimal_nth_root(Decimal(10), per_decade, ctx)
    out: list = [ctx.plus(start)]
    current = start
    guard = 0
    while True:
        current = ctx.multiply(current, ratio)
        guard += 1
        if guard > MAX_BODE_POINTS:
            raise ControlError(ControlStatus.MAX_ITERATIONS, "log grid sub-sampling overflow")
        if current >= stop:
            break
        out.append(ctx.plus(current))
    out.append(ctx.plus(stop))
    return tuple(out)


# ==========================================================================
# 1) Root locus: branches tracked across a deterministic gain grid.
# ==========================================================================


@dataclass(frozen=True)
class SPlaneReport:
    """Open-loop poles/zeros, tracked branches and closed poles for a gain.

    ``polos``/``ceros`` are the OPEN-loop singularities ``(re_str, im_str)``;
    ``ramas`` are ``n`` branches, each a tuple of ``(re_str, im_str)`` ordered
    by increasing gain; ``cerrado`` are the closed-loop poles (roots of
    ``den + gain * num``) at ``gain``; ``cruces`` are the jw-axis crossings
    ``(omega_str, gain_str)``; ``asintotas`` and ``centroide`` come from the
    Evans asymptote report.
    """

    polos: tuple
    ceros: tuple
    ramas: tuple
    cerrado: tuple
    cruces: tuple
    gain: str
    n: int
    m: int
    asintotas: tuple
    centroide: tuple
    status: ControlStatus
    detail: str = ""


def _sq_dist(a: DecimalComplex, b: DecimalComplex, ctx) -> Decimal:
    """Squared distance ``(a - b)^2`` under the explicit context (no float)."""
    dr = ctx.subtract(a.re, b.re)
    di = ctx.subtract(a.im, b.im)
    return ctx.add(ctx.multiply(dr, dr), ctx.multiply(di, di))


def _track_branches(points: tuple, n: int, ctx):
    """Greedy nearest-neighbour branch tracking; ``None`` when not unambiguous.

    Each ``LocusPoint`` carries the ``n`` closed-loop poles at one gain. The
    assignment from the previous gain to the current one is the deterministic
    greedy matching of the sorted ``(squared distance, branch, pole)`` triples,
    so a complete bipartite graph always yields a perfect matching whenever the
    pole counts agree. A count mismatch -- the only way a bijection cannot be
    built -- is reported by returning ``None``.
    """
    if len(points) == 0:
        return None
    if len(points[0].poles) != n:
        return None
    branches: list = [[p] for p in points[0].poles]
    for point in points[1:]:
        current = point.poles
        if len(current) != n:
            return None
        pairs: list = []
        for bi in range(n):
            last = branches[bi][-1]
            for pi in range(n):
                pairs.append((_sq_dist(last, current[pi], ctx), bi, pi))
        pairs.sort(key=lambda item: (item[0], item[1], item[2]))
        assign: dict = {}
        used: set = set()
        for _dist, bi, pi in pairs:
            if bi in assign or pi in used:
                continue
            assign[bi] = pi
            used.add(pi)
        if len(assign) != n:
            return None
        branches = [branches[bi] + [current[assign[bi]]] for bi in range(n)]
    return tuple(tuple(branch) for branch in branches)


def _empty_splane(status: ControlStatus, detail: str) -> SPlaneReport:
    return SPlaneReport(
        polos=(), ceros=(), ramas=(), cerrado=(), cruces=(), gain="",
        n=0, m=0, asintotas=(), centroide=("", ""), status=status, detail=detail,
    )


def _sample_locus_impl(loop, gains, gain, puntos, decadas) -> SPlaneReport:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "locus plot needs a loop TF")
    ctx = make_context()
    _pos_int(puntos, "puntos", 2, MAX_LOCUS_GAINS)
    _pos_int(decadas, "decadas", 1, MAX_LOCUS_DECADES)

    try:
        zpk = tf_to_zpk(loop)
    except ControlError as exc:
        raise ControlError(exc.status, "open-loop structure unavailable: " + str(exc)) from exc
    polos = tuple((str(p.re), str(p.im)) for p in zpk.poles)
    ceros = tuple((str(z.re), str(z.im)) for z in zpk.zeros)
    n = len(zpk.poles)
    m = len(zpk.zeros)

    a_rep = asymptote_report(loop)
    asintotas = a_rep.angles_deg
    centroide = (a_rep.centroid_re, a_rep.centroid_im)
    cruces = tuple((c.omega, c.gain) for c in jw_crossings(loop))

    if gains is None:
        decade = ctx.power(Decimal(10), decadas)
        start = ctx.divide(Decimal(1), decade)
        grid = _geometric_grid(start, decade, puntos, ctx)
    else:
        if not isinstance(gains, (tuple, list)) or len(gains) == 0:
            raise ControlError(ControlStatus.INVALID, "gains must be a non-empty sequence")
        grid = tuple(_as_decimal(g, "gains[i]", positive=True) for g in gains)
    if len(grid) > MAX_LOCUS_GAINS:
        raise ControlError(ControlStatus.INVALID, "gain budget exceeded")

    if n < 1:
        return SPlaneReport(
            polos=polos, ceros=ceros, ramas=(), cerrado=(), cruces=cruces, gain="",
            n=n, m=m, asintotas=asintotas, centroide=centroide,
            status=ControlStatus.UNSUPPORTED,
            detail="the loop has no finite poles: no branch can depart",
        )

    try:
        points = locus(loop, grid)
    except ControlError as exc:
        return SPlaneReport(
            polos=polos, ceros=ceros, ramas=(), cerrado=(), cruces=cruces, gain="",
            n=n, m=m, asintotas=asintotas, centroide=centroide,
            status=exc.status, detail="locus core: " + str(exc),
        )

    branches = _track_branches(points, n, ctx)
    if branches is None:
        return SPlaneReport(
            polos=polos, ceros=ceros, ramas=(), cerrado=(), cruces=cruces, gain="",
            n=n, m=m, asintotas=asintotas, centroide=centroide,
            status=ControlStatus.UNSUPPORTED,
            detail="branches could not be tracked unambiguously across the gain grid",
        )
    ramas = tuple(tuple((str(z.re), str(z.im)) for z in branch) for branch in branches)

    if gain is None:
        if cruces:
            gain_val = _as_decimal(cruces[0][1], "crossing gain", positive=True)
        else:
            gain_val = Decimal(1)
    else:
        gain_val = _as_decimal(gain, "gain", positive=True)

    try:
        single = locus_point(loop, gain_val)
    except ControlError as exc:
        return SPlaneReport(
            polos=polos, ceros=ceros, ramas=ramas, cerrado=(), cruces=cruces,
            gain=str(gain_val), n=n, m=m, asintotas=asintotas, centroide=centroide,
            status=exc.status, detail="closed-loop poles at the requested gain: " + str(exc),
        )
    cerrado = tuple((str(p.re), str(p.im)) for p in single.poles)

    detail = ("root locus over " + str(len(grid)) + " gains (geometric, "
              + str(decadas) + " decades); " + str(n) + " branch(es)")
    return SPlaneReport(
        polos=polos, ceros=ceros, ramas=ramas, cerrado=cerrado, cruces=cruces,
        gain=str(gain_val), n=n, m=m, asintotas=asintotas, centroide=centroide,
        status=ControlStatus.COMPLETED, detail=detail,
    )


def sample_locus(loop, *, gains=None, gain=None, puntos: int = 80,
                 decadas: int = 3) -> SPlaneReport:
    """Sample the root locus of ``loop`` and track its branches for plotting.

    ``gains`` defaults to a deterministic geometric grid of ``puntos`` values
    from ``10**-decadas`` to ``10**decadas``; a supplied sequence is used
    verbatim. Branches are followed by nearest-neighbour matching across the
    consecutive gains. ``cerrado`` holds the closed-loop poles (the roots of
    ``den + gain * num``) at ``gain``, which defaults to the first jw-axis
    crossing gain when one exists, else ``1``.

    Bad input is DECLARED as ``ControlStatus.INVALID``; a loop with no finite
    poles or branches that cannot be tracked unambiguously as
    ``ControlStatus.UNSUPPORTED`` -- never a fabricated curve.
    """
    try:
        return _sample_locus_impl(loop, gains, gain, puntos, decadas)
    except ControlError as exc:
        return _empty_splane(exc.status, str(exc))


# ==========================================================================
# 2) Closed-loop unit-step response.
# ==========================================================================


@dataclass(frozen=True)
class StepCurve:
    """Sampled unit-step response of the closed loop, as string pairs."""

    tiempos: tuple
    valores: tuple
    gain: str
    status: ControlStatus
    detail: str = ""


def _empty_step(status: ControlStatus, detail: str) -> StepCurve:
    return StepCurve(tiempos=(), valores=(), gain="", status=status, detail=detail)


def _step_curve_impl(loop, gain, t_end, points) -> StepCurve:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "step curve needs a loop TF")
    gain_val = _as_decimal(gain, "gain", positive=True)
    _pos_int(points, "points", STEP_MIN_POINTS, MAX_TIME_POINTS)

    scaled = make_tf(loop.num.scale(gain_val), loop.den)
    closed = feedback(scaled)
    status, why = _closed_loop_stability(closed)
    if status != ControlStatus.COMPLETED:
        return StepCurve(tiempos=(), valores=(), gain=str(gain_val),
                         status=status, detail=why)

    if t_end is None:
        horizon = _auto_t_end(pole_inventory(closed).poles)
    else:
        horizon = _as_decimal(t_end, "t_end", positive=True)

    grid = _time_grid(horizon, points)
    curve = step_response(closed, grid)
    tiempos = tuple(str(t) for t in curve.times)
    valores = tuple(str(v) for v in curve.values)
    detail = ("unit step of T = feedback(" + str(gain_val) + " * L) on "
              + str(points) + " samples over [0, " + str(horizon) + "]")
    return StepCurve(tiempos=tiempos, valores=valores, gain=str(gain_val),
                     status=ControlStatus.COMPLETED, detail=detail)


def step_curve(loop, gain, *, t_end=None, points: int = 400) -> StepCurve:
    """Sample the unit-step response of the closed loop ``T = feedback(gain*L)``.

    ``t_end`` defaults to ``20 / slowest |Re(pole)|`` read from the
    closed-loop poles. An unstable or marginal closed loop is DECLARED and
    returns empty curves; bad input is declared as ``ControlStatus.INVALID``.
    """
    try:
        return _step_curve_impl(loop, gain, t_end, points)
    except ControlError as exc:
        return _empty_step(exc.status, str(exc))


# ==========================================================================
# 3) Bode sweep.
# ==========================================================================


@dataclass(frozen=True)
class BodeCurve:
    """Magnitude (dB) and wrapped phase (deg) of ``L(jw)`` over a log grid."""

    omega: tuple
    magnitud_db: tuple
    fase_deg: tuple
    status: ControlStatus
    detail: str = ""


def _empty_bode(status: ControlStatus, detail: str) -> BodeCurve:
    return BodeCurve(omega=(), magnitud_db=(), fase_deg=(), status=status, detail=detail)


def _bode_sweep_impl(loop, desde, hasta, por_decada) -> BodeCurve:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "bode sweep needs a loop TF")
    ctx = make_context()
    low = _as_decimal(desde, "desde", positive=True)
    high = _as_decimal(hasta, "hasta", positive=True)
    if high <= low:
        raise ControlError(ControlStatus.INVALID, "hasta must exceed desde")
    ppd = _pos_int(por_decada, "por_decada", 1, MAX_BODE_PER_DECADE)

    grid = _log_grid(low, high, ppd, ctx)
    omegas: list = []
    mags: list = []
    phases: list = []
    skipped = 0
    for w in grid:
        try:
            value = loop.evaluate(DecimalComplex(Decimal(0), w))
        except ControlError:
            skipped += 1
            continue
        magnitude = value.modulus()
        if magnitude == 0:
            skipped += 1
            continue
        db = ctx.multiply(decimal_log10(magnitude, ctx), Decimal(20))
        omegas.append(str(w))
        mags.append(str(db))
        phases.append(str(_wrapped_phase_deg(value)))
    detail = ("log grid " + str(low) + " .. " + str(high) + " at "
              + str(ppd) + " point(s)/decade")
    if skipped:
        detail += ("; " + str(skipped)
                   + " point(s) skipped (singular or zero magnitude)")
    return BodeCurve(omega=tuple(omegas), magnitud_db=tuple(mags),
                     fase_deg=tuple(phases), status=ControlStatus.COMPLETED,
                     detail=detail)


def bode_sweep(loop, *, desde: object = Decimal("0.01"),
               hasta: object = Decimal("1000"),
               por_decada: int = 12) -> BodeCurve:
    """Sample ``L(jw)`` on a deterministic log grid for a Bode plot.

    ``magnitud_db = 20*log10|L(jw)|``; ``fase_deg`` is the engine's exact
    wrapped phase (:func:`margins._wrapped_phase_deg`). Both are exact
    ``Decimal`` values rendered as strings. Bad input -- including
    ``desde >= hasta`` -- is declared as ``ControlStatus.INVALID``.
    """
    try:
        return _bode_sweep_impl(loop, desde, hasta, por_decada)
    except ControlError as exc:
        return _empty_bode(exc.status, str(exc))


# ==========================================================================
# 4) Nyquist diagram (mirrored curve, verdict reused from margins).
# ==========================================================================


@dataclass(frozen=True)
class NyquistCurve:
    """Ordered ``L`` samples over the mirrored contour plus the -1 marker."""

    puntos: tuple
    n: int
    p: int
    z: int
    estable: bool
    status: ControlStatus
    detail: str = ""
    marcador: tuple = ("-1", "0")


def _empty_nyquist(status: ControlStatus, detail: str) -> NyquistCurve:
    return NyquistCurve(puntos=(), n=0, p=0, z=0, estable=False,
                        status=status, detail=detail)


def _nyquist_curve_impl(loop, omega_max, points) -> NyquistCurve:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "nyquist curve needs a loop TF")
    if omega_max is None:
        omax = NYQUIST_OMEGA_MAX
    else:
        omax = _as_decimal(omega_max, "omega_max", positive=True)
    if points is None:
        ppd = NYQUIST_POINTS_PER_DECADE
    else:
        ppd = _pos_int(points, "points", 2, 2000)
    ctx = make_context()

    # The argument-principle verdict (n/p/z/estable, cross-checked against
    # Routh) is computed once, by the engine, and reused verbatim.
    report = nyquist(loop, omega_max=omax, points=ppd)

    grid = _log_grid(NYQUIST_CURVE_W_MIN, omax, ppd, ctx)
    positives: list = []
    for w in grid:
        try:
            positives.append(loop.evaluate(DecimalComplex(Decimal(0), w)))
        except ControlError:
            continue
    if not positives:
        return NyquistCurve(puntos=(), n=report.n, p=report.p, z=report.z,
                            estable=report.stable, status=report.status,
                            detail="no evaluable jw-axis point; " + report.detail)

    # Real coefficients: L(-jw) is the conjugate of L(jw), so the negative
    # frequency half is the reflected positive half -- the curve is symmetric.
    mirrored = [z.conjugate() for z in reversed(positives)]
    ordered = mirrored + positives
    puntos = tuple((str(z.re), str(z.im)) for z in ordered)
    detail = ("mirrored L(jw) sweep, " + str(len(puntos)) + " points; "
              + report.detail)
    return NyquistCurve(puntos=puntos, n=report.n, p=report.p, z=report.z,
                        estable=report.stable, status=report.status, detail=detail)


def nyquist_curve(loop, *, omega_max=None, points=None) -> NyquistCurve:
    """Sample ``L(jw)`` over a mirrored contour for a Nyquist plot.

    The positive-frequency sweep extends to ``omega_max`` and is mirrored to
    negative frequencies via conjugation (real coefficients), so the drawn
    curve is symmetric about the real axis. The ``n``/``p``/``z``/``estable``
    verdict is taken from :func:`margins.nyquist` unchanged -- the
    argument-principle logic is never duplicated here. ``marcador`` is the
    critical point ``-1``. Bad input is declared as ``ControlStatus.INVALID``.
    """
    try:
        return _nyquist_curve_impl(loop, omega_max, points)
    except ControlError as exc:
        return _empty_nyquist(exc.status, str(exc))
