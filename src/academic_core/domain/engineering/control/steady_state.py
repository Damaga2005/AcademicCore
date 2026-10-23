"""F8-P1 steady-state errors and static error constants (NEW, spec 13.3.3 / CI-CT-03).

For the open loop ``L(s)`` under unity negative feedback the system type
is the multiplicity of the ``s = 0`` pole of ``L`` (the number of
integrators), read from the denominator. The static error constants are

    K_p = lim_{s->0} L(s),   K_v = lim_{s->0} s L(s),   K_a = lim_{s->0} s^2 L(s)

computed exactly from the polynomial coefficients (Fraction internally,
converted to Decimal) -- no float anywhere. Each is reported as an exact
``Decimal`` where the limit is finite and as the string ``"inf"`` where
the limit diverges.

The steady-state error follows spec 13.3.3

    step      e_ss = 1 / (1 + K_p)
    ramp      e_ss = 1 / K_v
    parabola  e_ss = 1 / K_a

via the final-value theorem ``e_ss = lim_{s->0} s E(s)``. That theorem is
valid ONLY when ``s E(s)`` is analytic in the closed right half-plane
except at ``s = 0`` -- i.e. the closed loop is stable with every pole
strictly in the open left half-plane and no pole on the ``j``-omega axis.
The solver therefore checks the closed loop with
``routh_of_tf(feedback(loop))`` (corroborated by the Durand-Kerner roots)
and, when the hypothesis fails, returns ``applicable=False`` with no
``e_ss`` instead of a meaningless value (spec 13.3.3 requires the solver
to warn).

Steady-state error due to a step disturbance at the plant input (spec
13.3.3, "Perturbaciones") is supported for the step case: with unity
negative feedback and ``D(s)`` entering at the plant input,
``E = (R - D)/(1 + L)``; for ``R = 0`` and a step disturbance
``D(s) = 1/s``, ``e_ss = -1/(1 + K_p)`` (zero for type >= 1). Only the
step disturbance is supported this wave; the ramp disturbance is declared
``UNSUPPORTED`` (not faked).

Everything is exact (Decimal/Fraction); no float anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.poly import durand_kerner_roots
from academic_core.domain.engineering.control.stability import routh_of_tf
from academic_core.domain.engineering.control.tf import TransferFunctionTF, feedback
from academic_core.domain.engineering.math import make_context

#: Reported value of a limit that diverges (no float, no fake finite value).
INF = "inf"
#: Neighbourhood of the j-omega axis treated as "pole on the axis" (Decimal).
LHP_TOL = Decimal("1e-18")

_KINDS = {
    "step": "step",
    "escalon": "step",
    "escalón": "step",
    "ramp": "ramp",
    "rampa": "ramp",
    "parabola": "parabola",
    "parábola": "parabola",
}


def _as_loop(loop: object) -> TransferFunctionTF:
    if not isinstance(loop, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "steady-state analysis needs a loop TF")
    return loop


def _canonical_kind(input_kind: object) -> str:
    if not isinstance(input_kind, str):
        raise ControlError(ControlStatus.INVALID, "input kind must be a string")
    key = input_kind.strip().lower()
    if key not in _KINDS:
        raise ControlError(ControlStatus.INVALID, "unknown input kind: " + input_kind)
    return _KINDS[key]


def _asc_frac(coeffs: tuple) -> tuple:
    """Descending Decimal coefficients -> ascending Fraction coefficients."""
    return tuple(Fraction(c) for c in reversed(coeffs))


def _origin_order(asc: tuple) -> int:
    """Multiplicity of the ``s = 0`` root for an ascending polynomial."""
    for index, coeff in enumerate(asc):
        if coeff != 0:
            return index
    return len(asc)


def _limit(asc_num: tuple, asc_den: tuple, power: int) -> object:
    """Exact ``lim_{s->0} s^power * N(s) / D(s)`` from the coefficients.

    Returns a ``Fraction`` (finite, possibly zero) or the ``INF`` string
    when the limit diverges. The lowest-order terms give
    ``(n_nd / d_dd) s^(nd + power - dd)`` with ``nd``/``dd`` the orders of
    the origin zeros of ``N``/``D``; the limit exists iff the exponent is
    non-negative.
    """
    if all(c == 0 for c in asc_num):
        return Fraction(0)
    nd = _origin_order(asc_num)
    dd = _origin_order(asc_den)
    exponent = nd + power - dd
    if exponent > 0:
        return Fraction(0)
    if exponent == 0:
        return asc_num[nd] / asc_den[dd]
    return INF


def _frac_to_decimal(value: Fraction) -> Decimal:
    ctx = make_context()
    return ctx.divide(Decimal(value.numerator), Decimal(value.denominator))


def _value(limit: object) -> object:
    """Fraction -> exact Decimal, or INF unchanged."""
    if limit == INF:
        return INF
    return _frac_to_decimal(limit)


def _fmt(limit: object) -> str:
    if limit == INF:
        return INF
    return str(limit)


def system_type(loop: TransferFunctionTF) -> int:
    """Number of integrators: the ``s = 0`` pole multiplicity of ``L``."""
    h = _as_loop(loop)
    return _origin_order(_asc_frac(h.den.coeffs))


@dataclass(frozen=True)
class ErrorConstants:
    """Static error constants of ``L`` (Decimal where finite, ``"inf"`` else)."""

    kp: object
    kv: object
    ka: object
    system_type: int
    status: ControlStatus
    detail: str = ""


def error_constants(loop: TransferFunctionTF) -> ErrorConstants:
    """Exact ``K_p``, ``K_v``, ``K_a`` and the system type of ``L``."""
    h = _as_loop(loop)
    asc_num = _asc_frac(h.num.coeffs)
    asc_den = _asc_frac(h.den.coeffs)
    st = _origin_order(asc_den)
    kp = _limit(asc_num, asc_den, 0)
    kv = _limit(asc_num, asc_den, 1)
    ka = _limit(asc_num, asc_den, 2)
    detail = "exact limits from the polynomial coefficients (Fraction)"
    if _origin_order(asc_num) >= 1 and st >= 1:
        detail += "; numerator/denominator share an s factor (origin cancellation)"
    return ErrorConstants(
        kp=_value(kp),
        kv=_value(kv),
        ka=_value(ka),
        system_type=st,
        status=ControlStatus.COMPLETED,
        detail=detail,
    )


@dataclass(frozen=True)
class SteadyStateError:
    """Steady-state error result with the final-value hypothesis tagged."""

    input_kind: str
    e_ss: object
    closed_loop_stable: bool
    applicable: bool
    constants: ErrorConstants
    steps: tuple
    status: ControlStatus
    detail: str = ""


def _closed_loop_check(loop: TransferFunctionTF) -> tuple:
    """(stable, agree, routh_verdict, dk_open_lhp, dk_ok) for unity feedback."""
    closed = feedback(loop)
    routh = routh_of_tf(closed)
    verdict = routh.verdict
    roots = durand_kerner_roots(closed.den)
    dk_ok = (roots.status == ControlStatus.COMPLETED
             and len(roots.roots) == closed.den.degree)
    if dk_ok:
        open_lhp = all(z.re < -LHP_TOL for z in roots.roots)
    else:
        open_lhp = None
    routh_stable = verdict == "STABLE"
    if dk_ok:
        stable = routh_stable and open_lhp
        agree = routh_stable == open_lhp
    else:
        stable = routh_stable
        agree = True
    return stable, agree, verdict, open_lhp, dk_ok


def steady_state_error(loop: TransferFunctionTF, input_kind: object) -> SteadyStateError:
    """Steady-state error for a step/ramp/parabola input (spec 13.3.3).

    ``input_kind`` accepts ``escalon``/``step``, ``rampa``/``ramp`` or
    ``parabola``. When the closed loop is not stable (or a pole lies on
    the ``j``-omega axis) the final-value hypothesis fails: the result is
    declared ``applicable=False`` with ``e_ss=None`` and no fabricated
    value.
    """
    h = _as_loop(loop)
    kind = _canonical_kind(input_kind)
    consts = error_constants(h)
    st = consts.system_type
    asc_num = _asc_frac(h.num.coeffs)
    asc_den = _asc_frac(h.den.coeffs)
    kp = _limit(asc_num, asc_den, 0)
    kv = _limit(asc_num, asc_den, 1)
    ka = _limit(asc_num, asc_den, 2)

    steps: list = []
    steps.append("system type = " + str(st) + " (integrators: denominator s=0 multiplicity)")
    steps.append("limit_{s->0} L(s) = " + _fmt(kp) + "  ->  K_p = " + _fmt(kp))
    steps.append("limit_{s->0} s*L(s) = " + _fmt(kv) + "  ->  K_v = " + _fmt(kv))
    steps.append("limit_{s->0} s^2*L(s) = " + _fmt(ka) + "  ->  K_a = " + _fmt(ka))

    try:
        stable, agree, verdict, open_lhp, dk_ok = _closed_loop_check(h)
    except ControlError as exc:
        steps.append("closed-loop check failed: " + str(exc))
        return SteadyStateError(
            input_kind=kind, e_ss=None, closed_loop_stable=False, applicable=False,
            constants=consts, steps=tuple(steps), status=exc.status,
            detail="closed-loop stability undetermined: " + str(exc),
        )

    if dk_ok:
        steps.append("closed loop: Routh " + verdict + ", Durand-Kerner open-LHP = "
                     + str(open_lhp))
    else:
        steps.append("closed loop: Routh " + verdict + ", Durand-Kerner cross-check unavailable")

    if not stable:
        steps.append("final-value theorem hypothesis FAILED (closed-loop poles must lie "
                     "strictly in the open left half-plane) -> e_ss declared non-applicable")
        if agree:
            status = ControlStatus.UNSUPPORTED
            detail = ("closed loop not stable (Routh " + verdict
                      + "); final-value theorem does not apply, no e_ss returned")
        else:
            status = ControlStatus.INCONSISTENT
            detail = "Routh and Durand-Kerner disagree on closed-loop stability"
        return SteadyStateError(
            input_kind=kind, e_ss=None, closed_loop_stable=False, applicable=False,
            constants=consts, steps=tuple(steps), status=status, detail=detail,
        )

    ess: object
    if kind == "step":
        if kp == INF:
            ess = Fraction(0)
            formula = "e_ss = 1/(1 + K_p), K_p = inf -> e_ss = 0"
        else:
            ess = Fraction(1) / (Fraction(1) + kp)
            formula = "e_ss = 1/(1 + K_p) = 1/(1 + " + str(kp) + ")"
    elif kind == "ramp":
        if kv == INF:
            ess = Fraction(0)
            formula = "e_ss = 1/K_v, K_v = inf -> e_ss = 0"
        elif kv == 0:
            ess = INF
            formula = "e_ss = 1/K_v, K_v = 0 -> e_ss = inf"
        else:
            ess = Fraction(1) / kv
            formula = "e_ss = 1/K_v = 1/" + str(kv)
    else:  # parabola
        if ka == INF:
            ess = Fraction(0)
            formula = "e_ss = 1/K_a, K_a = inf -> e_ss = 0"
        elif ka == 0:
            ess = INF
            formula = "e_ss = 1/K_a, K_a = 0 -> e_ss = inf"
        else:
            ess = Fraction(1) / ka
            formula = "e_ss = 1/K_a = 1/" + str(ka)

    e_ss = _value(ess)
    steps.append(formula)
    steps.append("closed-loop stable (Routh STABLE); final-value theorem applies")
    steps.append("e_ss = " + ("inf" if e_ss == INF else str(e_ss)))
    return SteadyStateError(
        input_kind=kind, e_ss=e_ss, closed_loop_stable=True, applicable=True,
        constants=consts, steps=tuple(steps), status=ControlStatus.COMPLETED,
        detail="final-value theorem applies (closed loop stable, no j-omega pole)",
    )


@dataclass(frozen=True)
class DisturbanceError:
    """Steady-state error due to a disturbance at the plant input."""

    kind: str
    e_ss: str
    closed_loop_stable: bool
    applicable: bool
    system_type: int
    status: ControlStatus
    detail: str = ""
    steps: tuple = ()


def _canonical_disturbance_kind(input_kind: object) -> str:
    if not isinstance(input_kind, str):
        raise ControlError(ControlStatus.INVALID, "disturbance kind must be a string")
    key = input_kind.strip().lower()
    if key in ("step", "escalon", "escalón"):
        return "step"
    if key in ("ramp", "rampa"):
        return "ramp"
    raise ControlError(ControlStatus.INVALID, "unknown disturbance kind: " + input_kind)


def disturbance_error(loop: object, kind: str = "escalon") -> DisturbanceError:
    """Steady-state error due to a step disturbance at the plant input.

    Unity negative feedback with the disturbance ``D(s)`` entering at the
    plant input: ``Y = L/(1+L) R + L/(1+L) D`` and
    ``E = R - Y = (R - D)/(1 + L)``. For a step disturbance
    ``D(s) = 1/s`` with ``R = 0``, ``E(s) = -1/((1+L) s)`` and the
    final-value theorem gives ``e_ss = -1/(1 + K_p)`` with
    ``K_p = lim_{s->0} L(s)`` (zero for type >= 1 systems).

    Only the step disturbance is supported this wave; the ramp disturbance
    is declared ``UNSUPPORTED`` (not faked).
    """
    h = _as_loop(loop)
    knd = _canonical_disturbance_kind(kind)

    asc_num = _asc_frac(h.num.coeffs)
    asc_den = _asc_frac(h.den.coeffs)
    st = _origin_order(asc_den)
    kp = _limit(asc_num, asc_den, 0)

    steps: list = []
    steps.append("system type = " + str(st) + " (integrators: denominator s=0 multiplicity)")
    steps.append("limit_{s->0} L(s) = " + _fmt(kp) + "  ->  K_p = " + _fmt(kp))

    if knd == "ramp":
        steps.append("ramp disturbance declared UNSUPPORTED this wave (only step supported)")
        return DisturbanceError(
            kind=knd, e_ss="", closed_loop_stable=False, applicable=False,
            system_type=st, status=ControlStatus.UNSUPPORTED,
            detail="ramp disturbance not supported this wave (only step disturbance)",
            steps=tuple(steps),
        )

    # Step disturbance: gate on closed-loop stability (final-value theorem).
    try:
        stable, agree, verdict, open_lhp, dk_ok = _closed_loop_check(h)
    except ControlError as exc:
        steps.append("closed-loop check failed: " + str(exc))
        return DisturbanceError(
            kind=knd, e_ss="", closed_loop_stable=False, applicable=False,
            system_type=st, status=exc.status,
            detail="closed-loop stability undetermined: " + str(exc),
            steps=tuple(steps),
        )

    if dk_ok:
        steps.append("closed loop: Routh " + verdict + ", Durand-Kerner open-LHP = "
                     + str(open_lhp))
    else:
        steps.append("closed loop: Routh " + verdict + ", Durand-Kerner cross-check unavailable")

    if not stable:
        steps.append("final-value theorem hypothesis FAILED (closed-loop poles must lie "
                     "strictly in the open left half-plane) -> e_ss declared non-applicable")
        if agree:
            status = ControlStatus.UNSUPPORTED
            detail = ("closed loop not stable (Routh " + verdict
                      + "); final-value theorem does not apply, no e_ss returned")
        else:
            status = ControlStatus.INCONSISTENT
            detail = "Routh and Durand-Kerner disagree on closed-loop stability"
        return DisturbanceError(
            kind=knd, e_ss="", closed_loop_stable=False, applicable=False,
            system_type=st, status=status, detail=detail, steps=tuple(steps),
        )

    # Step disturbance formula: e_ss = -1/(1 + K_p).
    if kp == INF:
        ess = Fraction(0)
        formula = "e_ss = -1/(1 + K_p), K_p = inf -> e_ss = 0"
    else:
        denom = Fraction(1) + kp
        if denom == 0:
            ess = INF
            formula = "e_ss = -1/(1 + K_p), 1 + K_p = 0 -> e_ss = inf"
        else:
            ess = -Fraction(1) / denom
            formula = "e_ss = -1/(1 + K_p) = -1/(1 + " + str(kp) + ")"

    e_ss_value = _value(ess)
    e_ss_str = INF if e_ss_value == INF else str(e_ss_value)
    steps.append(formula)
    steps.append("closed-loop stable (Routh STABLE); final-value theorem applies")
    steps.append("e_ss = " + e_ss_str)
    return DisturbanceError(
        kind=knd, e_ss=e_ss_str, closed_loop_stable=True, applicable=True,
        system_type=st, status=ControlStatus.COMPLETED,
        detail="final-value theorem applies (closed loop stable, no j-omega pole)",
        steps=tuple(steps),
    )
