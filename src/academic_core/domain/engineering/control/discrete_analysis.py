# SPDX-License-Identifier: MIT
"""F8-P1 discrete steady-state errors and step response (CI-CT-13, spec 13.3.9).

For the discretised open loop ``G(z)`` under unity negative feedback the
system type is the multiplicity of the ``z = 1`` pole of ``G``. With sampling
period ``T`` the static error constants are

    K_p = lim_{z->1} G(z),   K_v = lim_{z->1} (z-1)/T G(z),
    K_a = lim_{z->1} (z-1)^2/T^2 G(z)

and the errors follow

    step      e_ss = 1 / (1 + K_p)
    ramp      e_ss = 1 / K_v
    parabola  e_ss = 1 / K_a

via the discrete final-value theorem ``e_ss = lim_{z->1} (z-1) E(z)``, valid
only when every closed-loop pole lies strictly inside the unit circle. The
behaviour is the exact mirror of :mod:`...control.steady_state`: limits come
from the polynomial coefficients (Fraction), each is an exact ``Decimal`` or
the string ``"inf"``, and an unstable closed loop yields ``applicable=False``
with no fabricated error.

Everything is exact (Decimal/Fraction); no float anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.poly import durand_kerner_roots
from academic_core.domain.engineering.control.stability import jury_of_poly
from academic_core.domain.engineering.control.tf import TransferFunctionTF, feedback
from academic_core.domain.engineering.math import make_context

#: Reported value of a limit that diverges.
INF = "inf"
#: Neighbourhood of the unit circle treated as "pole on the circle" (Decimal).
UNIT_TOL = Decimal("1e-18")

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
        raise ControlError(ControlStatus.INVALID, "discrete analysis needs a loop TF")
    return loop


def _canonical_kind(input_kind: object) -> str:
    if not isinstance(input_kind, str):
        raise ControlError(ControlStatus.INVALID, "input kind must be a string")
    key = input_kind.strip().lower()
    if key not in _KINDS:
        raise ControlError(ControlStatus.INVALID, "unknown input kind: " + input_kind)
    return _KINDS[key]


def _req_decimal(value: object, label: str) -> Decimal:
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
            raise ControlError(ControlStatus.INVALID, label + " bad string") from exc
    else:
        raise ControlError(ControlStatus.INVALID, label + " must be Decimal/int/str")
    if not out.is_finite() or out <= 0:
        raise ControlError(ControlStatus.INVALID, label + " must be finite and > 0")
    return out


def _asc_frac(coeffs: tuple) -> tuple:
    """Descending Decimal coefficients -> ascending Fraction coefficients."""
    return tuple(Fraction(c) for c in reversed(coeffs))


def _shift_one(asc: tuple) -> tuple:
    """Ascending ``P(z)`` -> ascending ``P(u + 1)`` (Horner)."""
    result = [Fraction(asc[-1])]
    for coeff in reversed(asc[:-1]):
        new = [Fraction(0)] * (len(result) + 1)
        for i, r in enumerate(result):
            new[i] += r              # * u
            new[i + 1] += r          # * 1
        new[0] += coeff
        result = new
    return tuple(result)


def _origin_order(asc: tuple) -> int:
    for index, coeff in enumerate(asc):
        if coeff != 0:
            return index
    return len(asc)


def _limit(asc_num_s: tuple, asc_den_s: tuple, power: int) -> object:
    """Exact ``lim_{u->0} u^power N(u)/D(u)`` on the shifted polynomials."""
    if all(c == 0 for c in asc_num_s):
        return Fraction(0)
    nd = _origin_order(asc_num_s)
    dd = _origin_order(asc_den_s)
    exponent = nd + power - dd
    if exponent > 0:
        return Fraction(0)
    if exponent == 0:
        return asc_num_s[nd] / asc_den_s[dd]
    return INF


def _frac_to_decimal(value: Fraction) -> Decimal:
    ctx = make_context()
    return ctx.divide(Decimal(value.numerator), Decimal(value.denominator))


def _value(limit: object) -> object:
    return INF if limit == INF else _frac_to_decimal(limit)


def _fmt(limit: object) -> str:
    return INF if limit == INF else str(limit)


def system_type(loop: TransferFunctionTF) -> int:
    """Number of poles at ``z = 1`` (upper-case Z system type) of ``G``."""
    h = _as_loop(loop)
    return _origin_order(_shift_one(_asc_frac(h.den.coeffs)))


@dataclass(frozen=True)
class DiscreteErrorConstants:
    """Static error constants of the discrete ``G(z)`` (Decimal or ``"inf"``)."""

    kp: object
    kv: object
    ka: object
    system_type: int
    t: Decimal
    status: ControlStatus
    detail: str = ""


def _raw_constants(h: TransferFunctionTF, period: Decimal) -> tuple:
    """(K_p, K_v, K_a, type) as exact Fraction (or ``INF``) and int."""
    asc_num = _shift_one(_asc_frac(h.num.coeffs))
    asc_den = _shift_one(_asc_frac(h.den.coeffs))
    st = _origin_order(asc_den)
    frac_t = Fraction(period)
    kp = _limit(asc_num, asc_den, 0)
    kv = _limit(asc_num, asc_den, 1)
    ka = _limit(asc_num, asc_den, 2)
    kv = INF if kv == INF else kv / frac_t
    ka = INF if ka == INF else ka / (frac_t * frac_t)
    return kp, kv, ka, st


def error_constants(loop: TransferFunctionTF, t: object) -> DiscreteErrorConstants:
    """Exact ``K_p``, ``K_v``, ``K_a`` and the type of the discrete loop."""
    h = _as_loop(loop)
    period = _req_decimal(t, "t")
    kp, kv, ka, st = _raw_constants(h, period)
    return DiscreteErrorConstants(
        kp=_value(kp), kv=_value(kv), ka=_value(ka), system_type=st, t=period,
        status=ControlStatus.COMPLETED,
        detail="exact limits at z=1 from the shifted polynomial coefficients (Fraction)",
    )


def _closed_loop_check(loop: TransferFunctionTF) -> tuple:
    """(stable, agree, jury_stable, roots_inside, dk_ok) for unity feedback."""
    closed = feedback(loop)
    jury = jury_of_poly(closed.den)
    if jury.status != ControlStatus.COMPLETED:
        raise ControlError(jury.status, "Jury could not decide the closed loop")
    roots = durand_kerner_roots(closed.den)
    dk_ok = (roots.status == ControlStatus.COMPLETED
             and len(roots.roots) == closed.den.degree)
    inside = all(z.modulus() < Decimal(1) - UNIT_TOL for z in roots.roots) if dk_ok else None
    if dk_ok:
        stable = jury.stable and inside
        agree = jury.stable == inside
    else:
        stable = jury.stable
        agree = True
    return stable, agree, jury.stable, inside, dk_ok


@dataclass(frozen=True)
class DiscreteSteadyStateError:
    """Discrete steady-state error with the final-value hypothesis tagged."""

    input_kind: str
    e_ss: object
    closed_loop_stable: bool
    applicable: bool
    constants: DiscreteErrorConstants
    steps: tuple
    status: ControlStatus
    detail: str = ""


def steady_state_error(loop: TransferFunctionTF, input_kind: object,
                       t: object) -> DiscreteSteadyStateError:
    """Discrete steady-state error for a step/ramp/parabola input."""
    h = _as_loop(loop)
    kind = _canonical_kind(input_kind)
    period = _req_decimal(t, "t")
    consts = error_constants(h, period)
    kp, kv, ka, _st = _raw_constants(h, period)
    steps: list = []
    steps.append("system type (poles at z=1) = " + str(consts.system_type))
    steps.append("K_p = " + _fmt(kp) + ", K_v = " + _fmt(kv) + ", K_a = " + _fmt(ka))

    try:
        stable, agree, jury_stable, inside, dk_ok = _closed_loop_check(h)
    except ControlError as exc:
        steps.append("closed-loop check failed: " + str(exc))
        return DiscreteSteadyStateError(
            input_kind=kind, e_ss=None, closed_loop_stable=False, applicable=False,
            constants=consts, steps=tuple(steps), status=exc.status,
            detail="closed-loop stability undetermined: " + str(exc),
        )

    steps.append("closed loop: Jury " + str(jury_stable) + ", roots inside unit circle = "
                 + str(inside))
    if not stable:
        steps.append("final-value hypothesis FAILED (closed-loop poles must lie strictly "
                     "inside the unit circle) -> e_ss declared non-applicable")
        status = ControlStatus.UNSUPPORTED if agree else ControlStatus.INCONSISTENT
        detail = ("closed loop not stable; the discrete final-value theorem does not apply, "
                  "no e_ss returned") if agree else \
            "Jury and Durand-Kerner disagree on closed-loop stability"
        return DiscreteSteadyStateError(
            input_kind=kind, e_ss=None, closed_loop_stable=False, applicable=False,
            constants=consts, steps=tuple(steps), status=status, detail=detail,
        )

    if kind == "step":
        ess = Fraction(0) if kp == INF else Fraction(1) / (Fraction(1) + kp)
        formula = "e_ss = 1/(1 + K_p)"
    elif kind == "ramp":
        if kv == INF:
            ess = Fraction(0)
        elif kv == 0:
            ess = INF
        else:
            ess = Fraction(1) / Fraction(kv)
        formula = "e_ss = 1/K_v"
    else:
        if ka == INF:
            ess = Fraction(0)
        elif ka == 0:
            ess = INF
        else:
            ess = Fraction(1) / Fraction(ka)
        formula = "e_ss = 1/K_a"

    e_ss = _value(ess)
    steps.append(formula)
    steps.append("closed-loop stable; discrete final-value theorem applies")
    steps.append("e_ss = " + _fmt(e_ss))
    return DiscreteSteadyStateError(
        input_kind=kind, e_ss=e_ss, closed_loop_stable=True, applicable=True,
        constants=consts, steps=tuple(steps), status=ControlStatus.COMPLETED,
        detail="discrete final-value theorem applies (closed loop inside the unit circle)",
    )


def step_response(loop: TransferFunctionTF, samples: int) -> tuple:
    """First ``samples`` values of the closed-loop unit-step response ``y[k]``.

    Exact recursion on the closed-loop difference equation
    ``sum_i a_i y[k-i] = sum_j b_j u[k-(n-m)-j]`` with ``u[k] = 1``.
    """
    h = _as_loop(loop)
    if isinstance(samples, bool) or not isinstance(samples, int) or samples < 0:
        raise ControlError(ControlStatus.INVALID, "samples must be a non-negative int")
    closed = feedback(h)
    a = closed.den.coeffs
    b = closed.num.coeffs
    a0 = a[0]
    if a0 == 0:
        raise ControlError(ControlStatus.INVALID, "zero leading denominator")
    delay = len(a) - len(b)          # n - m
    ctx = make_context()
    out: list = []
    for k in range(samples):
        acc = Decimal(0)
        for j, bj in enumerate(b):
            if k - delay - j >= 0:
                acc = ctx.add(acc, bj)
        for i in range(1, len(a)):
            if k - i >= 0:
                acc = ctx.subtract(acc, ctx.multiply(a[i], out[k - i]))
        out.append(ctx.divide(acc, a0))
    return tuple(out)
