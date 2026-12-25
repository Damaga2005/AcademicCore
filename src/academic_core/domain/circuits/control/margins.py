"""F8-P1 gain/phase/delay margins (NEW).

Margins come from direct L(jw) evaluations with bisection refinement
on bracketed monotone segments. Stored Bode tables are never
interpolated. Bracket intervals are always reported alongside refined
points. Missing crossovers -> UNSUPPORTED, never a silent infinite gain.

E0.1: ``margins``/``gain_crossovers``/``phase_crossovers`` accept an
optional ``observer`` (default None) that is told the real bisection
facts: ``bracket(kind, lo, hi)``, ``bisection(kind, k, lo, hi, mid,
f_mid, *, f_lo, f_hi, new_lo, new_hi, width)`` for every midpoint the
engine evaluates, and ``refined(kind, omega, reason)``. ``f_lo``/``f_hi``
are the values the engine really holds at that moment (``None`` when it
did not compute them: the phase bisection never evaluates Im L at ``hi``),
``new_lo``/``new_hi`` the interval it keeps, ``width`` the relative width
it tested. It never alters the computation.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.poly import durand_kerner_roots
from academic_core.domain.circuits.control.stability import routh_of_tf
from academic_core.domain.circuits.control.tf import TransferFunctionTF, feedback
from academic_core.domain.circuits.math import (
    DecimalComplex,
    decimal_atan2,
    decimal_cos,
    decimal_pi,
    decimal_sin,
    make_context,
)
from academic_core.domain.circuits.math.logarithm import decimal_log10
from academic_core.domain.circuits.math.logarithm import decimal_nth_root

BISECT_REL_TOL = Decimal("1e-12")
SCAN_W_MIN = Decimal("1e-6")
SCAN_W_MAX = Decimal("1e6")
SCAN_PER_DECADE = 40
MAX_BISECT_ITER = 200


def _eval_jw(loop: TransferFunctionTF, omega: Decimal) -> DecimalComplex:
    if not omega.is_finite() or omega <= 0:
        raise ControlError(ControlStatus.INVALID, "omega > 0 required")
    s = DecimalComplex(Decimal(0), omega)
    try:
        return loop.evaluate(s)
    except ControlError as exc:
        if exc.status == ControlStatus.SINGULAR:
            raise ControlError(ControlStatus.SINGULAR, "L(jw) pole evaluation") from exc
        raise


def _wrapped_phase_deg(value: DecimalComplex) -> Decimal:
    ctx = make_context()
    if value.is_zero_exact():
        return Decimal(0)
    rad = decimal_atan2(value.im, value.re, ctx)
    pi = decimal_pi(ctx)
    return ctx.divide(ctx.multiply(rad, Decimal(180)), pi)


def _phase_for_margins(value: DecimalComplex) -> Decimal:
    """Wrapped phase normalised into (-360, 0] for low-order loops."""
    ctx = make_context()
    ph = _wrapped_phase_deg(value)
    # Map (0, 180] onto (-360, -180] (single wrap; loop order <= 32 but the
    # certified test systems stay above -360 deg).
    while ph > 0:
        ph = ctx.subtract(ph, Decimal(360))
    return ph


def _scan_frequencies(omega_min=None, omega_max=None) -> list:
    """Log grid from ``omega_min`` to ``omega_max`` (defaults: the constants).

    The default path is the certified one (``SCAN_W_MIN`` .. ``SCAN_W_MAX``,
    40 points per decade, 12 decades); a caller that knows the band of the
    loop (e.g. a circuit whose poles are in kHz/MHz) can pass its own window
    so the crossovers are not cut off by the fixed grid. Nothing else changes.
    """
    from academic_core.domain.circuits.math.logarithm import decimal_nth_root

    ctx = make_context()
    # Ratio per step: 10 ** (1 / per_decade), exact Decimal root.
    ratio = decimal_nth_root(Decimal(10), SCAN_PER_DECADE, ctx)
    if omega_min is None and omega_max is None:
        total = SCAN_PER_DECADE * 12
        out: list = [SCAN_W_MIN]
        current = SCAN_W_MIN
        for _ in range(total):
            current = ctx.multiply(current, ratio)
            if current > SCAN_W_MAX:
                break
            out.append(ctx.plus(current))
        if out[-1] != SCAN_W_MAX:
            out.append(SCAN_W_MAX)
        return out
    wmin = _positive_decimal(SCAN_W_MIN if omega_min is None else omega_min,
                             "omega_min")
    wmax = _positive_decimal(SCAN_W_MAX if omega_max is None else omega_max,
                             "omega_max")
    if wmax <= wmin:
        raise ControlError(ControlStatus.INVALID,
                           "omega_max must be greater than omega_min")
    decades = decimal_log10(ctx.divide(wmax, wmin), ctx)
    total = int(ctx.multiply(decades, Decimal(SCAN_PER_DECADE)).to_integral_value())
    total = max(1, min(total + 1, SCAN_PER_DECADE * 40))
    out = [wmin]
    current = wmin
    for _ in range(total):
        current = ctx.multiply(current, ratio)
        if current >= wmax:
            break
        out.append(ctx.plus(current))
    out.append(wmax)
    return out


def _refine_gain_crossover(loop: TransferFunctionTF, lo: Decimal, hi: Decimal, observer=None) -> Decimal:
    ctx = make_context()
    flo = _eval_jw(loop, lo).modulus() - Decimal(1)
    fhi = _eval_jw(loop, hi).modulus() - Decimal(1)
    if observer is not None:
        observer.bracket("gain", lo, hi)
    if flo == 0:
        if observer is not None:
            observer.refined("gain", lo, "exact zero at the lower end")
        return lo
    if fhi == 0:
        if observer is not None:
            observer.refined("gain", hi, "exact zero at the upper end")
        return hi
    if (flo > 0) == (fhi > 0):
        raise ControlError(ControlStatus.INVALID, "gain bracket holds no crossing")
    reason = "iteration budget"
    for k in range(MAX_BISECT_ITER):
        width = ctx.divide(ctx.subtract(hi, lo), hi if hi > 0 else Decimal(1))
        if width.copy_abs() <= BISECT_REL_TOL:
            reason = "relative width <= BISECT_REL_TOL"
            break
        mid = ctx.divide(ctx.add(lo, hi), Decimal(2))
        fmid = _eval_jw(loop, mid).modulus() - Decimal(1)
        if fmid == 0:
            if observer is not None:
                observer.bisection("gain", k + 1, lo, hi, mid, fmid, f_lo=flo, f_hi=fhi, new_lo=mid, new_hi=mid,
                                   width=width)
                observer.refined("gain", mid, "exact zero at the midpoint")
            return mid
        old = (lo, hi, flo, fhi)
        if (flo > 0) == (fmid > 0):
            lo = mid
            flo = fmid
        else:
            hi = mid
            fhi = fmid
        if observer is not None:
            observer.bisection("gain", k + 1, old[0], old[1], mid, fmid, f_lo=old[2], f_hi=old[3], new_lo=lo,
                               new_hi=hi, width=width)
    out = ctx.divide(ctx.add(lo, hi), Decimal(2))
    if observer is not None:
        observer.refined("gain", out, reason)
    return out


def _refine_phase_crossover(loop: TransferFunctionTF, lo: Decimal, hi: Decimal, observer=None) -> Decimal:
    ctx = make_context()
    if observer is not None:
        observer.bracket("phase", lo, hi)
    reason = "iteration budget"
    for k in range(MAX_BISECT_ITER):
        width = ctx.divide(ctx.subtract(hi, lo), hi if hi > 0 else Decimal(1))
        if width.copy_abs() <= BISECT_REL_TOL:
            reason = "relative width <= BISECT_REL_TOL"
            break
        mid = ctx.divide(ctx.add(lo, hi), Decimal(2))
        try:
            vmid = _eval_jw(loop, mid)
        except ControlError:
            reason = "L(jw) not evaluable at the midpoint"
            break
        # Bisection on Im(L) with Re < 0 gate checked by the caller brackets.
        # Shrink toward the zero of Im: compare signs of Im(lo) and Im(mid).
        try:
            vlo = _eval_jw(loop, lo)
        except ControlError:
            lo = mid
            continue
        im_lo = vlo.im
        im_mid = vmid.im
        if im_mid == 0:
            if observer is not None:
                observer.bisection("phase", k + 1, lo, hi, mid, im_mid, f_lo=im_lo, f_hi=None, new_lo=mid,
                                   new_hi=mid, width=width)
                observer.refined("phase", mid, "exact zero at the midpoint")
            return mid
        old = (lo, hi)
        if (im_lo > 0) == (im_mid > 0):
            lo = mid
        else:
            hi = mid
        if observer is not None:
            observer.bisection("phase", k + 1, old[0], old[1], mid, im_mid, f_lo=im_lo, f_hi=None, new_lo=lo,
                               new_hi=hi, width=width)
    out = ctx.divide(ctx.add(lo, hi), Decimal(2))
    if observer is not None:
        observer.refined("phase", out, reason)
    return out


def gain_crossovers(loop: TransferFunctionTF, observer=None, *,
                    omega_min=None, omega_max=None) -> tuple:
    """Refined gain crossovers |L| = 1 with bracket intervals."""
    freqs = _scan_frequencies(omega_min, omega_max)
    out: list = []
    prev_w = freqs[0]
    try:
        prev_m = _eval_jw(loop, prev_w).modulus()
    except ControlError:
        prev_m = None
    for w in freqs[1:]:
        try:
            cur_m = _eval_jw(loop, w).modulus()
        except ControlError:
            prev_w = w
            prev_m = None
            continue
        if prev_m is not None:
            flo = prev_m - Decimal(1)
            fhi = cur_m - Decimal(1)
            if flo == 0:
                out.append((prev_w, prev_w, prev_w))
            elif (flo > 0) != (fhi > 0):
                refined = _refine_gain_crossover(loop, prev_w, w, observer)
                out.append((prev_w, w, refined))
        prev_w = w
        prev_m = cur_m
    return tuple(out)


def _real_on_the_axis(loop: TransferFunctionTF) -> bool:
    """``N(s) D(-s)`` even, exactly: then ``L(jw)`` has no imaginary part."""
    from academic_core.domain.circuits.control.ratio import mul

    n = tuple(Fraction(c) for c in loop.num.coeffs)
    d = tuple(Fraction(c) for c in loop.den.coeffs)
    mirrored = tuple(-c if (len(d) - 1 - i) % 2 else c for i, c in enumerate(d))
    product = mul(n, mirrored)
    return not any(c for i, c in enumerate(product) if (len(product) - 1 - i) % 2)


def phase_crossovers(loop: TransferFunctionTF, observer=None, *,
                     omega_min=None, omega_max=None) -> tuple:
    """Refined phase crossovers Im(L) = 0 with Re < 0, with brackets.

    When ``L(jw)`` is real at every frequency (``5/s^2``) the phase never
    crosses -180 degrees, it stays on it: there is no crossover to report.
    """
    if _real_on_the_axis(loop):
        return ()
    freqs = _scan_frequencies(omega_min, omega_max)
    out: list = []
    prev_w = freqs[0]
    try:
        prev_v = _eval_jw(loop, prev_w)
    except ControlError:
        prev_v = None
    for w in freqs[1:]:
        try:
            cur_v = _eval_jw(loop, w)
        except ControlError:
            prev_w = w
            prev_v = None
            continue
        if prev_v is not None:
            im_lo = prev_v.im
            im_hi = cur_v.im
            re_lo = prev_v.re
            re_hi = cur_v.re
            if im_lo == 0 and re_lo < 0:
                out.append((prev_w, prev_w, prev_w))
            elif im_lo != im_hi and ((im_lo > 0) != (im_hi > 0)) and re_lo < 0 and re_hi < 0:
                refined = _refine_phase_crossover(loop, prev_w, w, observer)
                # Verify the refined point keeps Re < 0 (true -180 crossing).
                try:
                    vr = _eval_jw(loop, refined)
                    if vr.re < 0:
                        out.append((prev_w, w, refined))
                except ControlError:
                    pass
        prev_w = w
        prev_v = cur_v
    return tuple(out)


def phase_crossover_bisection(loop: TransferFunctionTF, *, omega_min=None,
                              omega_max=None) -> tuple:
    """(omega, K) pairs for locus jw-crossings: K = 1/|L(jw_pc)|."""
    ctx = make_context()
    out: list = []
    for _lo, _hi, refined in phase_crossovers(
            loop, omega_min=omega_min, omega_max=omega_max):
        try:
            mag = _eval_jw(loop, refined).modulus()
        except ControlError:
            continue
        if mag == 0:
            continue
        gain = ctx.divide(Decimal(1), mag)
        out.append((refined, gain))
    return tuple(out)


@dataclass(frozen=True)
class MarginsReport:
    gain_margin: str
    gain_margin_db: str
    omega_pc: str
    phase_margin_deg: str
    omega_gc: str
    delay_margin_s: str
    gm_bracket: tuple
    gc_bracket: tuple
    gm_status: str
    pm_status: str
    detail: str = ""


def margins(loop: TransferFunctionTF, observer=None, *, omega_min=None,
            omega_max=None) -> MarginsReport:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "margins need a loop TF")
    from academic_core.domain.circuits.math.logarithm import decimal_log10

    ctx = make_context()
    gc = gain_crossovers(loop, observer, omega_min=omega_min,
                         omega_max=omega_max)
    pc = phase_crossovers(loop, observer, omega_min=omega_min,
                          omega_max=omega_max)
    gm_status = "UNSUPPORTED"
    pm_status = "UNSUPPORTED"
    gm = ""
    gm_db = ""
    wpc = ""
    pm = ""
    wgc = ""
    tdm = ""
    gm_bracket: tuple = ()
    gc_bracket: tuple = ()
    detail_parts: list = []
    if gc:
        # Critical gain crossover: the one whose phase is nearest to -180.
        def _distance(item: tuple) -> Decimal:
            try:
                return ctx.add(Decimal(180), _phase_for_margins(_eval_jw(loop, item[2]))).copy_abs()
            except ControlError:
                return Decimal(360)

        lo, hi, refined = min(gc, key=_distance)
        gc_bracket = (str(lo), str(hi))
        wgc = str(refined)
        try:
            val = _eval_jw(loop, refined)
            ph = _phase_for_margins(val)
            pm_val = ctx.add(Decimal(180), ph)
            pm = str(pm_val)
            pm_status = "COMPLETED"
            # Delay margin T_dm = PM_rad / w_gc.
            pi = decimal_pi(ctx)
            pm_rad = ctx.divide(ctx.multiply(pm_val, pi), Decimal(180))
            delay = ctx.divide(pm_rad, refined)
            if delay > 0:  # with several crossings, the first one a delay takes to -180
                for _lo, _hi, w in gc:
                    room = ctx.add(Decimal(180), _phase_for_margins(_eval_jw(loop, w)))
                    if room <= 0:
                        room = ctx.add(room, Decimal(360))
                    delay = min(delay, ctx.divide(ctx.divide(ctx.multiply(room, pi), Decimal(180)), w))
            tdm = str(delay)
            detail_parts.append("pm from direct evaluation + bisection")
        except ControlError as exc:
            pm_status = exc.status.value if isinstance(exc.status, ControlStatus) else "INVALID"
            detail_parts.append("pm evaluation failed")
    else:
        detail_parts.append("no gain crossover")
    if pc:
        # Primary phase crossover: smallest gain margin (most critical).
        best = None
        best_item = None
        for lo, hi, refined in pc:
            try:
                mag = _eval_jw(loop, refined).modulus()
            except ControlError:
                continue
            if mag == 0:
                continue
            cand = ctx.divide(Decimal(1), mag)
            if best is None or cand < best:
                best = cand
                best_item = (lo, hi, refined, mag)
        if best_item is not None:
            lo, hi, refined, mag = best_item
            gm_bracket = (str(lo), str(hi))
            wpc = str(refined)
            gm = str(best)
            try:
                gm_db = str(ctx.multiply(decimal_log10(best, ctx), Decimal(20)))
            except Exception:
                gm_db = ""
            gm_status = "COMPLETED"
            detail_parts.append("gm from direct evaluation + bisection")
    else:
        detail_parts.append("no phase crossover")
    return MarginsReport(
        gain_margin=gm,
        gain_margin_db=gm_db,
        omega_pc=wpc,
        phase_margin_deg=pm,
        omega_gc=wgc,
        delay_margin_s=tdm,
        gm_bracket=gm_bracket,
        gc_bracket=gc_bracket,
        gm_status=gm_status,
        pm_status=pm_status,
        detail="; ".join(detail_parts),
    )


# ---------------------------------------------------------------------------
# Nyquist by the argument principle (spec 13.3.6, CI-CT-06 / CI-CT-07).
#
# Convention (declared once, repeated on the report): the Nyquist contour is
# the standard CLOCKWISE boundary of the open right half-plane -- the
# imaginary axis traversed with increasing omega (negative omega first), closed
# by a large arc of radius ``omega_max`` through the RHP -- with small
# right-bulging semicircles (indentations) around every pole of L that lies ON
# the imaginary axis so those poles stay outside the enclosed region.
#
# ``n`` is the NET NUMBER OF CLOCKWISE ENCIRCLEMENTS of the critical point -1
# by L on that contour, so ``z = p + n`` holds with ``p`` the open-loop RHP
# poles and ``z`` the unstable closed-loop RHP poles.  The implemented rotation
# index is R = Delta arg(L + 1) / (2*pi) along the contour, and n = -R.
# ---------------------------------------------------------------------------

NYQUIST_OMEGA_MAX = Decimal("1e4")
NYQUIST_POINTS_PER_DECADE = 100
NYQUIST_MAX_POINTS_PER_DECADE = 2000
NYQUIST_INDENT_POINTS = 48
NYQUIST_ARC_POINTS = 120
NYQUIST_INDENT_RADIUS = Decimal("1e-4")
NYQUIST_JWAXIS_TOL = Decimal("1e-15")
NYQUIST_INTEGRAL_TOL = Decimal("0.25")
NYQUIST_MAX_CONTOUR_POINTS = 200000


def _positive_decimal(value: object, label: str) -> Decimal:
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
    if not out.is_finite() or out <= 0:
        raise ControlError(ControlStatus.INVALID, label + " must be finite and positive")
    return out


def _jomega_axis_poles(loop: TransferFunctionTF) -> tuple:
    """(omega, multiplicity) groups of the denominator roots with re ~ 0.

    Detection is a Durand-Kerner root pass on the denominator; a root counts as
    an imaginary-axis pole when |Re(root)| <= NYQUIST_JWAXIS_TOL.  The
    tolerance is absolute (a genuinely just-off-axis pole closer than 1e-15 is
    treated as an on-axis pole).  Roots are grouped so a multiple pole at the
    same omega is a single indentation.
    """
    res = durand_kerner_roots(loop.den)
    if res.status != ControlStatus.COMPLETED:
        raise ControlError(res.status, "Nyquist: denominator roots did not converge")
    omegas: list = []
    for z in res.roots:
        if z.re.copy_abs() <= NYQUIST_JWAXIS_TOL:
            omega = z.im
            if omega.copy_abs() <= NYQUIST_JWAXIS_TOL:
                omega = Decimal(0)
            omegas.append(omega)
    omegas.sort()
    groups: list = []
    for w in omegas:
        if groups and (w - groups[-1][0]).copy_abs() <= NYQUIST_JWAXIS_TOL:
            omega, mult = groups[-1]
            groups[-1] = (omega, mult + 1)
        else:
            groups.append((w, 1))
    return tuple(groups)


def _pole_indent_radius(omega_p: Decimal, signed_poles: list, omega_max: Decimal, ctx) -> Decimal:
    base = ctx.multiply(NYQUIST_INDENT_RADIUS, ctx.add(Decimal(1), omega_p.copy_abs()))
    radius = base
    for other in signed_poles:
        if other == omega_p:
            continue
        gap = ctx.subtract(other, omega_p).copy_abs()
        cand = ctx.divide(gap, Decimal(4))
        if cand < radius:
            radius = cand
    cap = ctx.divide(omega_max, Decimal(100))
    if cap < radius:
        radius = cap
    return radius


def _axis_segment(a: Decimal, b: Decimal, ratio: Decimal, per_decade: int, ctx) -> list:
    """Increasing omega values from a to b (a < b), geometrically in |omega|."""
    if b <= a:
        return []
    if a < 0 < b:
        # Segment straddles 0 with no pole there: uniform sampling.
        n = per_decade
        out = []
        span = ctx.subtract(b, a)
        for i in range(n + 1):
            frac = ctx.divide(Decimal(i), Decimal(n))
            out.append(ctx.add(a, ctx.multiply(span, frac)))
        return out
    if a >= 0:
        out = [a]
        x = a
        guard = 0
        while True:
            x = ctx.multiply(x, ratio)
            guard += 1
            if guard > NYQUIST_MAX_CONTOUR_POINTS:
                raise ControlError(ControlStatus.MAX_ITERATIONS, "Nyquist: contour sub-sampling overflow")
            if x >= b:
                break
            out.append(x)
        out.append(b)
        return out
    # both negative: mirror to positives, sample, mirror back.
    mags = _axis_segment(ctx.minus(b), ctx.minus(a), ratio, per_decade, ctx)
    return [ctx.minus(m) for m in reversed(mags)]


def _indent_points(omega_p: Decimal, radius: Decimal, ctx) -> list:
    """Right-bulging semicircle j*omega_p + radius*exp(j*phi), phi in [-pi/2, pi/2]."""
    pi = decimal_pi(ctx)
    half = ctx.divide(pi, Decimal(2))
    n = NYQUIST_INDENT_POINTS
    out = []
    for k in range(n + 1):
        frac = ctx.divide(Decimal(k), Decimal(n))
        phi = ctx.add(ctx.minus(half), ctx.multiply(pi, frac))
        c = decimal_cos(phi, ctx)
        s = decimal_sin(phi, ctx)
        out.append(DecimalComplex(ctx.multiply(radius, c), ctx.add(omega_p, ctx.multiply(radius, s))))
    return out


def _arc_points(radius: Decimal, ctx) -> list:
    """Large RHP arc radius*exp(j*theta), theta from +pi/2 down to -pi/2."""
    pi = decimal_pi(ctx)
    half = ctx.divide(pi, Decimal(2))
    n = NYQUIST_ARC_POINTS
    out = []
    for k in range(n + 1):
        frac = ctx.divide(Decimal(k), Decimal(n))
        theta = ctx.subtract(half, ctx.multiply(pi, frac))
        out.append(DecimalComplex(ctx.multiply(radius, decimal_cos(theta, ctx)),
                                  ctx.multiply(radius, decimal_sin(theta, ctx))))
    return out


def _nyquist_contour(omega_max: Decimal, signed_poles: list, per_decade: int,
                     ctx) -> tuple:
    """Ordered (label, points) pieces of the clockwise RHP contour."""
    ratio = decimal_nth_root(Decimal(10), per_decade, ctx)
    radii = {wp: _pole_indent_radius(wp, signed_poles, omega_max, ctx) for wp in signed_poles}
    pieces: list = []
    cursor = ctx.minus(omega_max)
    for wp in sorted(signed_poles):
        radius = radii[wp]
        lo = ctx.subtract(wp, radius)
        hi = ctx.add(wp, radius)
        if lo > cursor:
            ws = _axis_segment(cursor, lo, ratio, per_decade, ctx)
            pts = [DecimalComplex(Decimal(0), w) for w in ws]
            pieces.append(("jomega axis " + str(cursor) + " -> " + str(lo), pts))
        pieces.append(("indent jomega=" + str(wp) + " r=" + str(radius),
                       _indent_points(wp, radius, ctx)))
        cursor = hi
    if cursor < omega_max:
        ws = _axis_segment(cursor, omega_max, ratio, per_decade, ctx)
        pts = [DecimalComplex(Decimal(0), w) for w in ws]
        pieces.append(("jomega axis " + str(cursor) + " -> " + str(omega_max), pts))
    pieces.append(("large arc R=" + str(omega_max), _arc_points(omega_max, ctx)))
    return tuple(pieces), ratio


def _rotation_index(loop: TransferFunctionTF, pieces: tuple, ctx) -> tuple:
    """Unwrapped phase change of L+1 around the contour, with a running trail."""
    pi = decimal_pi(ctx)
    two_pi = ctx.multiply(pi, Decimal(2))
    total = Decimal(0)
    prev = None
    detail: list = []
    zeros = 0
    for label, pts in pieces:
        for s in pts:
            try:
                value = loop.evaluate(s) + DecimalComplex(Decimal(1), Decimal(0))
            except ControlError:
                continue
            if value.is_zero_exact():
                zeros += 1
                continue
            phase = decimal_atan2(value.im, value.re, ctx)
            if prev is not None:
                delta = ctx.subtract(phase, prev)
                if delta > pi:
                    delta = ctx.subtract(delta, two_pi)
                elif delta < ctx.minus(pi):
                    delta = ctx.add(delta, two_pi)
                total = ctx.add(total, delta)
            prev = phase
        detail.append((label, str(ctx.divide(total, two_pi))))
    return total, tuple(detail), zeros


@dataclass(frozen=True)
class NyquistReport:
    """Nyquist (argument-principle) verdict for a loop L(s).

    Convention: ``n`` is the net number of CLOCKWISE encirclements of -1 by L
    on the clockwise RHP contour, so ``z = p + n`` with ``p`` the open-loop RHP
    poles and ``z`` the closed-loop RHP poles.  ``n`` is the negative of the
    rotation index R = Delta arg(L + 1)/(2*pi).  ``crossings`` lists each pole
    of L found on the imaginary axis and the semicircle used to indent around
    it; ``encirclements_detail`` is the running rotation index at the end of
    every contour piece.  The closed-loop count is cross-checked against
    ``routh_of_tf(feedback(loop))``; a disagreement is reported as
    ``ControlStatus.INCONSISTENT`` rather than hidden.
    """

    p: int
    n: int
    z: int
    stable: bool
    crossings: tuple
    encirclements_detail: tuple
    convention: str
    status: ControlStatus
    detail: str = ""


def nyquist(loop: TransferFunctionTF, *, omega_max=None, points=None) -> NyquistReport:
    """Evaluate L on the Nyquist contour and count encirclements of -1.

    ``omega_max`` caps the sampled imaginary-axis frequency (default
    ``NYQUIST_OMEGA_MAX``); the contour mirrors it to negative omega and closes
    with a large RHP arc.  ``points`` is the number of samples per decade on
    the imaginary axis (default ``NYQUIST_POINTS_PER_DECADE``).  Poles of L on
    the jw axis are detected from the denominator roots (|Re| <= 1e-15) and
    indented with a small right-bulging semicircle, so the argument principle
    applies with ``p`` counting only strict RHP poles.

    ``n`` is the number of clockwise encirclements of -1 and ``z = p + n``.
    The rotation index is cross-checked against Routh on ``feedback(loop)``;
    disagreement sets ``ControlStatus.INCONSISTENT``.  A non-integral rotation
    index sets ``ControlStatus.NUMERIC_ERROR``.  Bad input raises a
    ``ControlError`` with ``ControlStatus.INVALID``.
    """
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "nyquist needs a loop TF")
    ctx = make_context()
    if omega_max is None:
        omax = NYQUIST_OMEGA_MAX
    else:
        omax = _positive_decimal(omega_max, "omega_max")
    if points is None:
        per_decade = NYQUIST_POINTS_PER_DECADE
    else:
        if isinstance(points, bool) or not isinstance(points, int):
            raise ControlError(ControlStatus.INVALID, "points must be an int")
        if points < 2 or points > NYQUIST_MAX_POINTS_PER_DECADE:
            raise ControlError(
                ControlStatus.INVALID,
                "points must be in [2, " + str(NYQUIST_MAX_POINTS_PER_DECADE) + "]",
            )
        per_decade = points

    routh_loop = routh_of_tf(loop)
    p = routh_loop.rhp_count
    groups = _jomega_axis_poles(loop)
    signed_poles = sorted({w for w, _mult in groups})
    pieces, _ratio = _nyquist_contour(omax, signed_poles, per_decade, ctx)

    crossings: list = []
    for omega, mult in sorted(groups, key=lambda gm: gm[0]):
        radius = _pole_indent_radius(omega, signed_poles, omax, ctx)
        crossings.append((
            str(omega), str(mult), str(radius), "180",
            "right (into the RHP)",
            "semicircle j*w_p + r*exp(j*phi), phi in [-pi/2, pi/2]",
        ))

    total_arg, detail_trail, zeros = _rotation_index(loop, pieces, ctx)
    two_pi = ctx.multiply(decimal_pi(ctx), Decimal(2))
    rotation = ctx.divide(total_arg, two_pi)
    nearest = ctx.to_integral_value(rotation)
    deviation = ctx.subtract(rotation, nearest).copy_abs()

    detail_parts: list = []
    status = ControlStatus.COMPLETED
    if deviation > NYQUIST_INTEGRAL_TOL:
        status = ControlStatus.NUMERIC_ERROR
        n = 0
        z = p
        detail_parts.append("rotation index R=" + str(rotation) + " is not integral")
    else:
        n = -int(nearest)
        z = p + n

    convention = ("n = clockwise encirclements of -1; z = p + n; "
                  "R = Delta arg(L+1)/(2*pi); n = -R")
    detail_parts.insert(0, "R=" + str(rotation) + ", p=" + str(p) + ", n=" + str(n) + ", z=" + str(z))
    if zeros:
        detail_parts.append("contour crossed a closed-loop zero " + str(zeros) + " time(s)")
    if groups:
        detail_parts.append("jomega-axis indentations: " + str(len(groups)))
    else:
        detail_parts.append("no jomega-axis poles")

    if status == ControlStatus.COMPLETED:
        try:
            closed = feedback(loop)
            routh_closed = routh_of_tf(closed)
            z_routh = routh_closed.rhp_count
            if z_routh == z:
                detail_parts.append("agrees with Routh of feedback (" + routh_closed.verdict + ", z=" + str(z_routh) + ")")
            else:
                status = ControlStatus.INCONSISTENT
                detail_parts.append(
                    "Routh of feedback gives z=" + str(z_routh) + " (" + routh_closed.verdict
                    + "), Nyquist gives z=" + str(z)
                )
        except ControlError as exc:
            status = ControlStatus.UNSUPPORTED
            detail_parts.append("closed-loop Routh cross-check unavailable: " + str(exc))

    return NyquistReport(
        p=p,
        n=n,
        z=z,
        stable=(z == 0),
        crossings=tuple(crossings),
        encirclements_detail=detail_trail,
        convention=convention,
        status=status,
        detail="; ".join(detail_parts),
    )


# -*- coding: utf-8 -*-

from dataclasses import dataclass
from decimal import Decimal

# appended to margins.py
@dataclass(frozen=True)
class NicholsReport:
    curva: tuple
    m_circulos: tuple
    n_circulos: tuple
    m_valores: tuple
    n_valores: tuple
    critico: tuple
    margenes: "MarginsReport"
    estable: bool
    status: "ControlStatus"
    detail: str = ""


def _as_decimal_value(value, label):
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
    return out


def _log_grid(desde, hasta, por_decada):
    ctx = make_context()
    ratio = decimal_nth_root(Decimal(10), por_decada, ctx)
    out = [desde]
    current = desde
    guard = 0
    max_points = 100000
    while True:
        guard += 1
        if guard > max_points:
            raise ControlError(ControlStatus.MAX_ITERATIONS, "nichols: grid overflow")
        current = ctx.multiply(current, ratio)
        if current >= hasta:
            break
        out.append(ctx.plus(current))
    if out[-1] != hasta:
        out.append(hasta)
    # de-duplicate adjacent equals
    dedup = []
    for w in out:
        if not dedup or w != dedup[-1]:
            dedup.append(w)
    return dedup


def _deg_to_rad(deg, ctx):
    pi = decimal_pi(ctx)
    return ctx.divide(ctx.multiply(deg, pi), Decimal(180))


_NICHOLS_M_DEFAULT = (Decimal("0.5"), Decimal("1.0"), Decimal("2.0"),
                      Decimal("3.0"), Decimal("6.0"))
_NICHOLS_N_DEFAULT = (Decimal("-60"), Decimal("-30"), Decimal("30"),
                      Decimal("60"))


def nichols(loop, *, desde=Decimal("0.01"), hasta=Decimal("1000"),
            por_decada=12, m_valores=None, n_valores=None):
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "nichols needs a loop TF")
    desde_d = _positive_decimal(desde, "desde")
    hasta_d = _positive_decimal(hasta, "hasta")
    if hasta_d <= desde_d:
        raise ControlError(ControlStatus.INVALID, "desde < hasta required")
    if isinstance(por_decada, bool) or not isinstance(por_decada, int):
        raise ControlError(ControlStatus.INVALID, "por_decada must be an int")
    if por_decada < 1 or por_decada > 1000:
        raise ControlError(ControlStatus.INVALID, "por_decada out of range")

    if m_valores is None:
        m_list = list(_NICHOLS_M_DEFAULT)
    else:
        if isinstance(m_valores, (str, bytes)):
            raise ControlError(ControlStatus.INVALID, "m_valores must be iterable")
        m_list = []
        try:
            for v in m_valores:
                m_list.append(_as_decimal_value(v, "M"))
        except ControlError:
            raise
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, "m_valores bad") from exc

    if n_valores is None:
        n_list = list(_NICHOLS_N_DEFAULT)
    else:
        if isinstance(n_valores, (str, bytes)):
            raise ControlError(ControlStatus.INVALID, "n_valores must be iterable")
        n_list = []
        try:
            for v in n_valores:
                n_list.append(_as_decimal_value(v, "N"))
        except ControlError:
            raise
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, "n_valores bad") from exc

    ctx = make_context()
    status = ControlStatus.COMPLETED
    detail_parts = []

    # Closed-loop stability via Routh of feedback(loop).
    estable = False
    try:
        closed = feedback(loop)
        routh_closed = routh_of_tf(closed)
        estable = (routh_closed.rhp_count == 0)
    except ControlError as exc:
        status = ControlStatus.UNSUPPORTED
        detail_parts.append("stability unavailable: " + str(exc))

    # Margins.
    try:
        margenes = margins(loop)
    except ControlError as exc:
        status = ControlStatus.UNSUPPORTED
        margenes = MarginsReport(
            gain_margin="", gain_margin_db="", omega_pc="", phase_margin_deg="",
            omega_gc="", delay_margin_s="", gm_bracket=(), gc_bracket=(),
            gm_status="UNSUPPORTED", pm_status="UNSUPPORTED",
            detail=str(exc),
        )
        detail_parts.append("margins unavailable: " + str(exc))

    # Nichols curve of L(jw).
    grid = _log_grid(desde_d, hasta_d, por_decada)
    curva = []
    for w in grid:
        try:
            L = _eval_jw(loop, w)
        except ControlError:
            continue
        phase = _wrapped_phase_deg(L)
        mod = L.modulus()
        if mod == 0:
            gain_str = str(Decimal("-Infinity"))
        else:
            gain_db = ctx.multiply(Decimal(20), decimal_log10(mod, ctx))
            gain_str = str(gain_db)
        curva.append((str(phase), gain_str))
    curva = tuple(curva)

    # M circles.
    two_pi = ctx.multiply(decimal_pi(ctx), Decimal(2))
    n_points = 72
    m_circulos = []
    for M in m_list:
        curve = []
        try:
            denom = ctx.subtract(Decimal(1), ctx.multiply(M, M))
            if denom == 0:
                # Vertical segment u = -1/2.
                for k in range(n_points):
                    frac = ctx.divide(Decimal(k), Decimal(n_points - 1)) if n_points > 1 else Decimal(0)
                    v = ctx.add(Decimal(-10), ctx.multiply(Decimal(20), frac))
                    u = Decimal("-0.5")
                    r2 = ctx.add(ctx.multiply(u, u), ctx.multiply(v, v))
                    if r2 <= Decimal("1e-70"):
                        continue
                    mod_pt = ctx.sqrt(r2)
                    phase_pt = _wrapped_phase_deg(DecimalComplex(u, v))
                    gain_pt = ctx.multiply(Decimal(20), decimal_log10(mod_pt, ctx))
                    curve.append((str(phase_pt), str(gain_pt)))
            else:
                # -M^2/(1-M^2)
                center_u = ctx.divide(ctx.multiply(Decimal(-1), ctx.multiply(M, M)), denom)
                radius = ctx.divide(M.copy_abs(), denom.copy_abs())
                for k in range(n_points):
                    theta = ctx.divide(ctx.multiply(two_pi, Decimal(k)), Decimal(n_points))
                    c = decimal_cos(theta, ctx)
                    s = decimal_sin(theta, ctx)
                    u = ctx.add(center_u, ctx.multiply(radius, c))
                    v = ctx.multiply(radius, s)
                    r2 = ctx.add(ctx.multiply(u, u), ctx.multiply(v, v))
                    if r2 <= Decimal("1e-70"):
                        continue
                    mod_pt = ctx.sqrt(r2)
                    phase_pt = _wrapped_phase_deg(DecimalComplex(u, v))
                    gain_pt = ctx.multiply(Decimal(20), decimal_log10(mod_pt, ctx))
                    curve.append((str(phase_pt), str(gain_pt)))
        except Exception as exc:
            status = ControlStatus.UNSUPPORTED
            detail_parts.append("M circle failed: " + str(exc))
        if not curve:
            # try not to leave empty for default; but mark unsupported
            status = ControlStatus.UNSUPPORTED
            detail_parts.append("empty M circle for M=" + str(M))
        m_circulos.append(tuple(curve))
    m_circulos = tuple(m_circulos)

    # N circles.
    n_circulos = []
    for Ndeg in n_list:
        curve = []
        try:
            Nrad = _deg_to_rad(Ndeg, ctx)
            sinN = decimal_sin(Nrad, ctx)
            cosN = decimal_cos(Nrad, ctx)
            if sinN == 0:
                raise ControlError(ControlStatus.UNSUPPORTED, "N degenerates (sin N = 0)")
            cotN = ctx.divide(cosN, sinN)
            center_y = ctx.divide(cotN, Decimal(2))
            radius = ctx.divide(Decimal(1), ctx.multiply(Decimal(2), sinN.copy_abs()))
            for k in range(n_points):
                theta = ctx.divide(ctx.multiply(two_pi, Decimal(k)), Decimal(n_points))
                c = decimal_cos(theta, ctx)
                s = decimal_sin(theta, ctx)
                u = ctx.add(Decimal("-0.5"), ctx.multiply(radius, c))
                v = ctx.add(center_y, ctx.multiply(radius, s))
                r2 = ctx.add(ctx.multiply(u, u), ctx.multiply(v, v))
                if r2 <= Decimal("1e-70"):
                    continue
                mod_pt = ctx.sqrt(r2)
                phase_pt = _wrapped_phase_deg(DecimalComplex(u, v))
                gain_pt = ctx.multiply(Decimal(20), decimal_log10(mod_pt, ctx))
                curve.append((str(phase_pt), str(gain_pt)))
        except Exception as exc:
            status = ControlStatus.UNSUPPORTED
            detail_parts.append("N circle failed: " + str(exc))
        if not curve:
            status = ControlStatus.UNSUPPORTED
            detail_parts.append("empty N circle for N=" + str(Ndeg))
        n_circulos.append(tuple(curve))
    n_circulos = tuple(n_circulos)

    m_valores_str = tuple(str(M) for M in m_list)
    n_valores_str = tuple(str(N) for N in n_list)

    report = NicholsReport(
        curva=curva,
        m_circulos=m_circulos,
        n_circulos=n_circulos,
        m_valores=m_valores_str,
        n_valores=n_valores_str,
        critico=("-180", "0"),
        margenes=margenes,
        estable=estable,
        status=status,
        detail="; ".join(detail_parts),
    )
    return report
