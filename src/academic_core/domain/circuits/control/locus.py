"""F8-P1 Evans root locus (NEW).

Branches satisfy angle(L) = +/-180 (2q+1) deg with |K| = 1/|L(s)|
for the loop TF L(s). Real-axis segments, asymptote angles, centroid,
breakaway dK/ds = 0 on the real axis and jw-axis crossings with gain.
Closed-loop poles per gain come from the same DK core (no second solver).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.poly import (
    Polynomial,
    durand_kerner_roots,
    roots_with_multiplicity,
)
from academic_core.domain.circuits.control.tf import (
    TransferFunctionTF,
    tf_to_zpk,
)
from academic_core.domain.circuits.math import (
    DecimalComplex,
    decimal_atan2,
    decimal_pi,
    make_context,
)

MAX_LOCUS_GAINS = 2000
LOCUS_ABS_TOL = Decimal("1e-24")
LOCUS_REL_TOL = Decimal("1e-9")
ANGLE_TOL_DEG = Decimal("1e-9")
# Real singularities are DK roots with |Im| <= this gate; a real part no
# larger than REAL_SNAP_TOL is the numerical image of an exact zero (the
# DK backward error alone is <= 1e-30 * scale), so it is snapped to 0 for
# the real-axis narrative. Neither tolerance decides a mathematical fact.
REAL_AXIS_TOL = Decimal("1e-12")
REAL_SNAP_TOL = Decimal("1e-24")


def _deg_of(rad: Decimal) -> Decimal:
    ctx = make_context()
    pi = decimal_pi(ctx)
    return ctx.divide(ctx.multiply(rad, Decimal(180)), pi)


def _angle_deg(value: DecimalComplex) -> Decimal:
    ctx = make_context()
    if value.is_zero_exact():
        return Decimal(0)
    rad = decimal_atan2(value.im, value.re, ctx)
    return _deg_of(rad)


def _modulus(value: DecimalComplex) -> Decimal:
    return value.modulus()


@dataclass(frozen=True)
class AsymptoteReport:
    n_minus_m: int
    centroid_re: str
    centroid_im: str
    angles_deg: tuple
    detail: str = ""


def asymptote_report(loop: TransferFunctionTF) -> AsymptoteReport:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "asymptotes need a loop TF")
    zpk = tf_to_zpk(loop)
    n = len(zpk.poles)
    m = len(zpk.zeros)
    rel = n - m
    ctx = make_context()
    if rel <= 0:
        return AsymptoteReport(n_minus_m=rel, centroid_re="", centroid_im="",
                               angles_deg=(), detail="no asymptotes")
    sum_p_re = Decimal(0)
    sum_p_im = Decimal(0)
    for p in zpk.poles:
        sum_p_re = ctx.add(sum_p_re, p.re)
        sum_p_im = ctx.add(sum_p_im, p.im)
    sum_z_re = Decimal(0)
    sum_z_im = Decimal(0)
    for z in zpk.zeros:
        sum_z_re = ctx.add(sum_z_re, z.re)
        sum_z_im = ctx.add(sum_z_im, z.im)
    diff_re = ctx.subtract(sum_p_re, sum_z_re)
    diff_im = ctx.subtract(sum_p_im, sum_z_im)
    centroid_re = ctx.divide(diff_re, Decimal(rel))
    centroid_im = ctx.divide(diff_im, Decimal(rel))
    angles: list = []
    for q in range(rel):
        angles.append(str(ctx.divide(Decimal(180 * (2 * q + 1)), Decimal(rel))))
    return AsymptoteReport(
        n_minus_m=rel,
        centroid_re=str(centroid_re),
        centroid_im=str(centroid_im),
        angles_deg=tuple(angles),
        detail="ok",
    )


@dataclass(frozen=True)
class AngleCheck:
    angle_deg: str
    ok: bool
    residual_deg: str


def angle_condition(loop: TransferFunctionTF, s: DecimalComplex) -> AngleCheck:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "angle check needs a loop TF")
    if not isinstance(s, DecimalComplex):
        raise ControlError(ControlStatus.INVALID, "angle check needs a DecimalComplex point")
    try:
        value = loop.evaluate(s)
    except ControlError as exc:
        raise ControlError(exc.status, "angle check at pole") from exc
    ang = _angle_deg(value)
    ctx = make_context()
    # Distance to the nearest odd multiple of 180 deg.
    half = ctx.divide(ang, Decimal(180))
    nearest = int(half.to_integral_value(rounding=ROUND_HALF_UP))
    nearest_dec = Decimal(nearest)
    residual = (ang - ctx.multiply(nearest_dec, Decimal(180))).copy_abs()
    ok = (nearest % 2 == 1) and residual <= ANGLE_TOL_DEG
    return AngleCheck(angle_deg=str(ang), ok=bool(ok), residual_deg=str(residual))


def magnitude_gain(loop: TransferFunctionTF, s: DecimalComplex) -> Decimal:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "magnitude gain needs a loop TF")
    if not isinstance(s, DecimalComplex):
        raise ControlError(ControlStatus.INVALID, "magnitude gain needs a DecimalComplex point")
    try:
        value = loop.evaluate(s)
    except ControlError as exc:
        raise ControlError(exc.status, "magnitude gain at pole") from exc
    mag = value.modulus()
    if mag == 0:
        raise ControlError(ControlStatus.SINGULAR, "zero loop magnitude")
    ctx = make_context()
    return ctx.divide(Decimal(1), mag)


@dataclass(frozen=True)
class LocusPoint:
    gain: str
    poles: tuple
    residuals: tuple
    ok: bool


def _check_residual(loop: TransferFunctionTF, gain: Decimal, root: DecimalComplex) -> Decimal:
    ctx = make_context()
    try:
        lval = loop.evaluate(root)
    except ControlError:
        return Decimal("1e30")
    kl = lval * DecimalComplex(gain, Decimal(0))
    one = DecimalComplex(Decimal(1), Decimal(0))
    res = (one + kl).modulus()
    _ = ctx
    return res


def _residual_ok(loop: TransferFunctionTF, gain: Decimal, root: DecimalComplex) -> tuple:
    try:
        lval = loop.evaluate(root)
    except ControlError:
        return False, Decimal("1e30")
    mag = lval.modulus()
    ctx = make_context()
    cap = Decimal(1) if mag < 1 else mag
    bound = ctx.add(LOCUS_ABS_TOL, ctx.multiply(LOCUS_REL_TOL, cap))
    res = _check_residual(loop, gain, root)
    return res <= bound, res


def locus_point(loop: TransferFunctionTF, gain: Decimal) -> LocusPoint:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "locus needs a loop TF")
    if isinstance(gain, bool) or not isinstance(gain, Decimal):
        raise ControlError(ControlStatus.INVALID, "locus gain must be Decimal")
    if not gain.is_finite() or gain <= 0:
        raise ControlError(ControlStatus.INVALID, "locus gain K > 0 required")
    ctx = make_context()
    scaled = loop.num.scale(gain)
    char = loop.den.add(scaled)
    if all(c == 0 for c in char.coeffs):
        raise ControlError(ControlStatus.SINGULAR, "locus singular (1 + K L = 0 identically)")
    res = durand_kerner_roots(char)
    if res.status != ControlStatus.COMPLETED:
        raise ControlError(res.status, "locus DK did not converge")
    ok_all = True
    residuals: list = []
    for root in res.roots:
        ok, res_val = _residual_ok(loop, gain, root)
        residuals.append(str(res_val))
        if not ok:
            ok_all = False
    _ = ctx
    return LocusPoint(gain=str(gain), poles=res.roots, residuals=tuple(residuals), ok=ok_all)


def locus(loop: TransferFunctionTF, gains: tuple) -> tuple:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "locus needs a loop TF")
    if not isinstance(gains, tuple) or len(gains) == 0:
        raise ControlError(ControlStatus.INVALID, "locus needs a non-empty gain tuple")
    if len(gains) > MAX_LOCUS_GAINS:
        raise ControlError(ControlStatus.INVALID, "locus gain budget exceeded")
    ordered = list(gains)
    for g in ordered:
        if isinstance(g, bool) or not isinstance(g, Decimal):
            raise ControlError(ControlStatus.INVALID, "locus gains must be Decimal")
        if not g.is_finite() or g <= 0:
            raise ControlError(ControlStatus.INVALID, "locus gains K > 0 required")
    ordered_sorted = sorted(ordered)
    return tuple(locus_point(loop, g) for g in ordered_sorted)


@dataclass(frozen=True)
class BreakawayReport:
    points: tuple
    detail: str = ""


def _breakaway_core(loop: TransferFunctionTF) -> tuple:
    """Shared dK/ds core: real candidates as (s, K, valid).

    ``K(s) = -D(s)/N(s)`` and the candidates are the distinct real roots of
    ``D'(s)N(s) - D(s)N'(s) = 0``, once the common factors of ``N`` and ``D``
    are cancelled (a cancelled pole does not move with ``K``). The third field
    is the acceptance gate: a real point belongs to the locus exactly when
    its ``K`` is positive. Multiple poles are also roots of that polynomial,
    with ``K = 0``: they are listed as rejected; multiple zeros (``K``
    infinite) are not listed.
    """
    from academic_core.domain.circuits.control.ratio import _gcd, _quotient, add, mul

    n = tuple(Fraction(c) for c in loop.num.coeffs)
    d = tuple(Fraction(c) for c in loop.den.coeffs)
    common = _gcd(d, n)
    if len(common) > 1:
        n, d = _quotient(n, common), _quotient(d, common)
    if len(d) == 1 and len(n) == 1:
        return (), "degenerate dK/ds"
    if len(n) == 1 and len(d) == 2:
        return (), "no interior breakaway possible"

    def slope(p: tuple) -> tuple:
        return tuple(c * (len(p) - 1 - i) for i, c in enumerate(p[:-1])) or (Fraction(0),)

    e_poly = add(mul(slope(d), n), mul((Fraction(-1),), d, slope(n)))
    if not any(e_poly):
        return (), "degenerate dK/ds"
    ctx = make_context()

    def real_roots(p: tuple):
        """Distinct real roots, or None when the root core does not converge."""
        if len(p) < 2:
            return []
        res = roots_with_multiplicity(Polynomial(coeffs=tuple(
            ctx.divide(Decimal(c.numerator), Decimal(c.denominator)) for c in p)))
        if res.status != ControlStatus.COMPLETED:
            return None
        return sorted({ctx.plus(z.re) for z in res.roots if z.im.copy_abs() <= REAL_AXIS_TOL})

    double_poles = _gcd(d, slope(d)) if len(d) > 2 else (Fraction(1),)
    double_zeros = _gcd(n, slope(n)) if len(n) > 2 else (Fraction(1),)
    inside = real_roots(_quotient(_quotient(e_poly, double_poles), double_zeros))
    stuck = real_roots(double_poles)
    if inside is None or stuck is None:
        return (), "candidate core non-converged"
    out: list = [(s, Decimal(0), False) for s in stuck]
    num, den = loop.num, loop.den
    if len(common) > 1:
        num, den = (Polynomial(coeffs=tuple(ctx.divide(Decimal(c.numerator), Decimal(c.denominator)) for c in p)) for p in (n, d))
    for s_real in inside:
        nval = num.evaluate_decimal(s_real)
        if nval == 0:
            continue
        kval = ctx.divide(ctx.minus(den.evaluate_decimal(s_real)), nval)
        out.append((s_real, kval, kval > 0))
    return tuple(sorted(out, key=lambda item: item[0])), "ok"


def breakaway_points(loop: TransferFunctionTF) -> BreakawayReport:
    """Real-axis breakaway/break-in: roots of D'N - D N' with K > 0 on locus."""
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "breakaway needs a loop TF")
    candidates, kind = _breakaway_core(loop)
    if kind != "ok":
        return BreakawayReport(points=(), detail=kind)
    accepted = tuple((s, k) for s, k, valid in candidates if valid)
    accepted_sorted = tuple(sorted(accepted, key=lambda kv: str(kv[0])))
    rendered = tuple((str(s), str(k)) for s, k in accepted_sorted)
    return BreakawayReport(points=rendered, detail="ok")


@dataclass(frozen=True)
class JwCrossing:
    omega: str
    gain: str
    detail: str = ""


def jw_crossings(loop: TransferFunctionTF, *, omega_min=None,
                 omega_max=None) -> tuple:
    """jw-axis crossings: phase(L(jw)) = -180 deg via bisection, K = 1/|L|."""
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "crossings need a loop TF")
    from academic_core.domain.circuits.control.margins import phase_crossover_bisection
    found = phase_crossover_bisection(loop, omega_min=omega_min,
                                      omega_max=omega_max)
    if not found:
        return ()
    out: list = []
    for omega, gain in found:
        out.append(JwCrossing(omega=str(omega), gain=str(gain), detail="bisection"))
    return tuple(out)


# ---------------------------------------------------------------------------
# Spec 13.3.5 (CI-CT-05): the Evans rules explained one by one.
# ---------------------------------------------------------------------------


def _norm180(deg: Decimal) -> Decimal:
    """Normalise an angle in degrees into (-180, 180]."""
    ctx = make_context()
    turns = ctx.divide(deg, Decimal(360)).to_integral_value(rounding=ROUND_HALF_UP)
    deg = ctx.subtract(deg, ctx.multiply(turns, Decimal(360)))
    if deg <= Decimal(-180):
        deg = ctx.add(deg, Decimal(360))
    return deg


def _real_singularities(zpk) -> tuple:
    """Real poles and zeros (multiplicity kept), tiny roots snapped to 0."""
    out: list = []
    for singleton in tuple(zpk.zeros) + tuple(zpk.poles):
        if singleton.im.copy_abs() > REAL_AXIS_TOL:
            continue
        value = singleton.re
        if value.copy_abs() <= REAL_SNAP_TOL:
            value = Decimal(0)
        out.append(value)
    return tuple(out)


def _real_axis_segments(zpk) -> tuple:
    """Maximal real-axis locus intervals as (lo, hi) strings.

    A point of the real axis belongs to the locus iff an odd number of
    real poles and zeros lies to its right; each interval between
    consecutive real singularities is decided by one interior probe.
    """
    reals = _real_singularities(zpk)
    crit = sorted(set(reals))
    if not crit:
        return ()
    ctx = make_context()

    def on_locus(probe: Decimal) -> bool:
        count = 0
        for value in reals:
            if value > probe:
                count += 1
        return (count % 2) == 1

    out: list = []
    if on_locus(ctx.subtract(crit[0], Decimal(1))):
        out.append(("-inf", str(crit[0])))
    for index in range(len(crit) - 1):
        probe = ctx.divide(ctx.add(crit[index], crit[index + 1]), Decimal(2))
        if on_locus(probe):
            out.append((str(crit[index]), str(crit[index + 1])))
    return tuple(out)


def _segment_point(lo: str, hi: str) -> Decimal:
    """A point strictly interior to a real-axis segment (lo, hi)."""
    ctx = make_context()
    if lo == "-inf" and hi == "+inf":
        return Decimal(0)
    if lo == "-inf":
        return ctx.subtract(Decimal(hi), Decimal(1))
    if hi == "+inf":
        return ctx.add(Decimal(lo), Decimal(1))
    return ctx.divide(ctx.add(Decimal(lo), Decimal(hi)), Decimal(2))


def _departure_deg(zpk, index: int) -> Decimal:
    """Departure angle from complex pole ``index``: 180 + sum(zeros) - sum(poles)."""
    ctx = make_context()
    pole = zpk.poles[index]
    total = Decimal(180)
    for zero in zpk.zeros:
        total = ctx.add(total, _angle_deg(pole - zero))
    for other_index, other in enumerate(zpk.poles):
        if other_index == index:
            continue
        diff = pole - other
        if diff.is_zero_exact():
            continue
        total = ctx.subtract(total, _angle_deg(diff))
    return _norm180(total)


def _arrival_deg(zpk, index: int) -> Decimal:
    """Arrival angle at complex zero ``index``: 180 + sum(poles) - sum(zeros)."""
    ctx = make_context()
    zero = zpk.zeros[index]
    total = Decimal(180)
    for pole in zpk.poles:
        total = ctx.add(total, _angle_deg(zero - pole))
    for other_index, other in enumerate(zpk.zeros):
        if other_index == index:
            continue
        diff = zero - other
        if diff.is_zero_exact():
            continue
        total = ctx.subtract(total, _angle_deg(diff))
    return _norm180(total)


@dataclass(frozen=True)
class LocusStep:
    """One Evans rule: a short id, its explanation and the concrete values."""

    regla: str
    texto: str
    datos: dict
    status: ControlStatus = ControlStatus.COMPLETED


@dataclass(frozen=True)
class LocusSteps:
    """Ordered rule-by-rule root-locus narrative (spec 13.3.5)."""

    steps: tuple
    n_polos: int
    m_ceros: int
    status: ControlStatus
    detail: str = ""


def locus_steps(loop: TransferFunctionTF) -> LocusSteps:
    """Root locus with the Evans rules explained one by one.

    Emits the ordered steps: branches, symmetry, real-axis segments,
    asymptotes (only when n != m), breakaway points (valid and rejected
    candidates), departure/arrival angles (only with complex poles or
    zeros), jw-axis crossings and K by the magnitude condition. Every
    rule that cannot be produced is declared ``UNSUPPORTED`` with its
    reason in ``texto`` instead of being dropped silently.
    """
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "locus steps need a loop TF")
    zpk = tf_to_zpk(loop)
    n_polos = len(zpk.poles)
    m_ceros = len(zpk.zeros)
    steps: list = []

    # (1) branches.
    pole_strs = tuple((str(p.re), str(p.im)) for p in zpk.poles)
    steps.append(LocusStep(
        regla="ramas",
        texto=(str(n_polos) + " branches, one starting at each of the "
               + str(n_polos) + " finite poles."),
        datos={"n_polos": n_polos, "polos": pole_strs},
    ))

    # (2) symmetry.
    complex_poles = tuple(i for i, p in enumerate(zpk.poles)
                          if p.im.copy_abs() > REAL_AXIS_TOL)
    complex_zeros = tuple(i for i, z in enumerate(zpk.zeros)
                          if z.im.copy_abs() > REAL_AXIS_TOL)
    conjugates = len(complex_poles) + len(complex_zeros)
    steps.append(LocusStep(
        regla="simetria",
        texto=("Real coefficients: the locus is symmetric about the real "
               "axis; " + str(conjugates) + " complex singularity(ies) "
               "appear in conjugate pairs."),
        datos={"pares_conjugados": conjugates, "eje": "real"},
    ))

    # (3) real-axis segments.
    segments = _real_axis_segments(zpk)
    if segments:
        seg_txt = ", ".join("(" + lo + ", " + hi + ")" for lo, hi in segments)
        eje_texto = ("Real-axis locus where an odd number of real poles+zeros "
                     "lies to the right: " + seg_txt + ".")
    else:
        eje_texto = ("No real-axis segment: no point of the real axis has an "
                     "odd number of real poles+zeros to its right.")
    steps.append(LocusStep(
        regla="eje_real",
        texto=eje_texto,
        datos={"segmentos": segments},
    ))

    # (4) asymptotes, only when n != m.
    if n_polos != m_ceros:
        arep = asymptote_report(loop)
        ang_txt = ", ".join(arep.angles_deg)
        steps.append(LocusStep(
            regla="asintotas",
            texto=(str(arep.n_minus_m) + " asymptotes at " + ang_txt
                   + " deg with centroid " + arep.centroid_re + "."),
            datos={"n_minus_m": arep.n_minus_m, "angulos_deg": arep.angles_deg,
                   "centroide_re": arep.centroid_re, "centroide_im": arep.centroid_im},
        ))

    # (5) breakaway points: valid and rejected dK/ds roots.
    candidates, kind = _breakaway_core(loop)
    if kind == "ok":
        items = tuple((str(s), str(k), bool(valid)) for s, k, valid in candidates)
        valid_items = tuple((s, k) for s, k, valid in items if valid)
        if items:
            desc = "; ".join(
                s + " (K=" + k + ", " + ("on locus" if valid else "rejected") + ")"
                for s, k, valid in items)
            ruptura_texto = "Real dK/ds = 0 candidates: " + desc + "."
        else:
            ruptura_texto = "No real dK/ds = 0 candidate."
        steps.append(LocusStep(
            regla="ruptura",
            texto=ruptura_texto,
            datos={"candidatos": items, "validos": valid_items,
                   "k_formula": "K = -D(s)/N(s)"},
        ))
    elif kind == "no interior breakaway possible":
        steps.append(LocusStep(
            regla="ruptura",
            texto="No interior breakaway is possible for this loop.",
            datos={"candidatos": (), "validos": (), "k_formula": "K = -D(s)/N(s)"},
        ))
    else:
        steps.append(LocusStep(
            regla="ruptura",
            texto="dK/ds roots could not be resolved (" + kind + ").",
            datos={"candidatos": (), "validos": (), "k_formula": "K = -D(s)/N(s)"},
            status=ControlStatus.UNSUPPORTED,
        ))

    # (6) departure/arrival angles, only with complex poles or zeros.
    if complex_poles or complex_zeros:
        salidas = tuple(
            (str(zpk.poles[i].re), str(zpk.poles[i].im),
             str(_departure_deg(zpk, i)))
            for i in complex_poles)
        llegadas = tuple(
            (str(zpk.zeros[i].re), str(zpk.zeros[i].im),
             str(_arrival_deg(zpk, i)))
            for i in complex_zeros)
        parts: list = []
        if salidas:
            parts.append("departure " + "; ".join(
                re + "+j" + im + " at " + ang + " deg" for re, im, ang in salidas))
        if llegadas:
            parts.append("arrival " + "; ".join(
                re + "+j" + im + " at " + ang + " deg" for re, im, ang in llegadas))
        steps.append(LocusStep(
            regla="salida",
            texto="Complex singularities: " + "; ".join(parts) + ".",
            datos={"salidas": salidas, "llegadas": llegadas},
        ))

    # (7) jw-axis crossings.
    crossings = jw_crossings(loop)
    cruces = tuple((c.omega, c.gain) for c in crossings)
    if cruces:
        cruce_texto = "jomega-axis crossings: " + "; ".join(
            "omega=" + w + ", K=" + g for w, g in cruces) + "."
    else:
        cruce_texto = "No jomega-axis crossing with K > 0."
    steps.append(LocusStep(
        regla="cruce_jw",
        texto=cruce_texto,
        datos={"cruces": cruces},
    ))

    # (8) K by the magnitude condition at a certified locus point.
    point = None
    fuente = ""
    if kind == "ok":
        for s_val, _k_val, valid in candidates:
            if valid:
                point = DecimalComplex(s_val, Decimal(0))
                fuente = "ruptura"
                break
    if point is None and segments:
        lo, hi = segments[0]
        point = DecimalComplex(_segment_point(lo, hi), Decimal(0))
        fuente = "eje_real"
    if point is None and crossings:
        point = DecimalComplex(Decimal(0), Decimal(crossings[0].omega))
        fuente = "cruce_jw"
    if point is None:
        steps.append(LocusStep(
            regla="modulo",
            texto="No certified locus point is available for the "
                  "magnitude condition K = 1/|L(s)|.",
            datos={"fuente": "none"},
            status=ControlStatus.UNSUPPORTED,
        ))
    else:
        try:
            gain = magnitude_gain(loop, point)
        except ControlError:
            steps.append(LocusStep(
                regla="modulo",
                texto="The magnitude condition K = 1/|L(s)| is singular at "
                      "the chosen point.",
                datos={"fuente": fuente},
                status=ControlStatus.UNSUPPORTED,
            ))
        else:
            imag_txt = "" if point.im == 0 else ("+j" + str(point.im))
            steps.append(LocusStep(
                regla="modulo",
                texto=("K by the magnitude condition K = 1/|L(s)| at s = "
                       + str(point.re) + imag_txt + " gives K = " + str(gain)
                       + " (point source: " + fuente + ")."),
                datos={"s_re": str(point.re), "s_im": str(point.im),
                       "K": str(gain), "fuente": fuente},
            ))

    unsupported = tuple(s.regla for s in steps if s.status == ControlStatus.UNSUPPORTED)
    if unsupported:
        status = ControlStatus.COMPLETED_WITH_FAILURES
        detail = "unsupported rules: " + ", ".join(unsupported)
    else:
        status = ControlStatus.COMPLETED
        detail = "ok: " + str(len(steps)) + " rules"
    return LocusSteps(steps=tuple(steps), n_polos=n_polos, m_ceros=m_ceros,
                      status=status, detail=detail)
