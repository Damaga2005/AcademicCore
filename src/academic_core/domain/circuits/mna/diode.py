"""Shockley diode model for F8-H nonlinear DC operating point.

Single certified nonlinear element:

    I = Is * (exp(Vd / (n * Vt)) - 1)

with ``Vd = V(A) - V(K)`` (anode minus cathode), ``Is > 0`` (ampere),
``n > 0`` (dimensionless), ``Vt > 0`` (volt). No defaults: all three
parameters are required explicitly as ``Quantity`` objects in the
component's ``parameters`` dict (``{"Is": ..., "n": ..., "Vt": ...}``),
validated by :func:`extract_diode_params` (dimension, finiteness,
positivity). The component carries no ``value`` (``None``, mirroring
the ideal op-amp precedent); netlist ``parameters`` are NOT serialized
(declared F8-H limitation, same AUDIT-002 class as E/G/H/F control
data — structural roundtrip only).

All numerics are ``Decimal`` under an explicit working context
(``trig.make_context``, 50 digits); ``float`` never appears. The
exponential can overflow to ``Infinity`` for extreme arguments —
evaluation helpers return the raw ``Decimal`` and callers MUST check
``is_finite()`` (see ``mna.nonlinear``: non-finite evaluation is a
``DIVERGED`` verdict, never a silent value). No clipping is applied:
limiting ``Vd`` would change the mathematics without declaration.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, Overflow

from academic_core.domain.circuits.circuit import Component
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.units import (
    CAPACITANCE,
    CURRENT,
    DIMENSIONLESS,
    TIME,
    VOLTAGE,
    Quantity,
)

# Parameter keys in ``Component.parameters``.
PARAM_IS = "Is"
PARAM_N = "n"
PARAM_VT = "Vt"
PARAM_IKF = "Ikf"  # optional (2026-12-10): forward knee current, high injection
# optional together (2026-12-10): recombination current of ngspice (ISR, NR, VJ, M)
PARAM_ISR, PARAM_NR, PARAM_VJ, PARAM_M = "Isr", "Nr", "Vj", "M"
REC_PARAMS = frozenset({PARAM_ISR, PARAM_NR, PARAM_VJ, PARAM_M})
# optional flag (2026-12-11): ngspice's reverse region, value exactly 1 (on)
PARAM_REVTAIL = "RevTail"
#: junction charges (transient): diffusion TT and depletion CJO (with Vj/M,
#: shared with the ISR group) and the forward-bias fit FC (ngspice default .5)
PARAM_TT = "Tt"
PARAM_CJO = "Cjo"
PARAM_CJSW = "Cjsw"
PARAM_VJSW = "Vjsw"
PARAM_MJSW = "Mjsw"
PARAM_FC = "Fc"
OPTIONAL_PARAMS = REC_PARAMS | {PARAM_IKF, PARAM_REVTAIL, PARAM_TT, PARAM_CJO,
                                PARAM_FC, PARAM_CJSW, PARAM_VJSW, PARAM_MJSW}


@dataclass(frozen=True)
class DiodeParams:
    """Validated Shockley parameters as base-unit ``Decimal`` values."""

    Is: Decimal  # ampere, > 0
    n: Decimal  # dimensionless, > 0
    Vt: Decimal  # volt, > 0
    Ikf: Decimal | None = None  # ampere, > 0; None = no high-injection roll-off
    Isr: Decimal | None = None  # ampere, > 0; recombination saturation current
    Nr: Decimal | None = None   # > 0; its emission coefficient
    Vj: Decimal | None = None   # volt, > 0; junction potential of its voltage factor
    M: Decimal | None = None    # > 0; grading exponent of its voltage factor
    Vjsw: Decimal | None = None  # volt, > 0 (sidewall junction potential)
    Mjsw: Decimal | None = None  # > 0 (sidewall grading exponent)
    RevTail: Decimal | None = None  # 1 = ngspice reverse tail below -3*n*Vt; None = pure exp
    Tt: Decimal | None = None  # second, > 0 (transit time; diffusion charge)
    Cjo: Decimal | None = None  # farad, > 0 (zero-bias depletion capacitance, with Vj/M)
    Cjsw: Decimal | None = None  # farad, > 0 (sidewall depletion total, with Vjsw/Mjsw)
    Fc: Decimal | None = None  # dimensionless, in (0, 1); None = 0.5 (ngspice)

    @property
    def con_cargas(self) -> bool:
        """True with transit-time (Tt) and/or depletion (Cjo/Cjsw) charge."""
        return (self.Tt is not None or self.Cjo is not None
                or self.Cjsw is not None)


def _reverse_tail(vd: Decimal, p, ctx) -> tuple[Decimal, Decimal] | None:
    """(I, dI/dV) of ngspice's reverse region, or None when it does not apply (2026-12-11).

    For V < -3*n*Vt with RevTail: I = -Is*(1 + a^3), a = 3*n*Vt/(e*V), dI/dV = 3*Is*a^3/V.
    It meets the exponential at -3*n*Vt (both -Is*(1 - e^-3)). Measured on an ngspice 42
    sweep to 1e-14 relative (tests/test_circuits_spice_diodo_cola_inversa.py).
    """
    if p.RevTail is None:
        return None
    nvt3 = ctx.multiply(Decimal(3), ctx.multiply(p.n, p.Vt))
    if vd >= ctx.minus(nvt3):
        return None
    a = ctx.divide(nvt3, ctx.multiply(vd, ctx.exp(Decimal(1))))
    a3 = ctx.multiply(ctx.multiply(a, a), a)
    i_tail = ctx.minus(ctx.multiply(p.Is, ctx.add(Decimal(1), a3)))
    if p.Isr is not None:
        # ngspice 47 (dioload.c, rama inversa): suma constante del termino
        # de recombinacion evaluado en -3*n*Vt (la 42 saltaba a la cola sin
        # ISR; medido en barrido: -8.07e-11 con ISR=1e-10 en ngspice 47)
        nrvt = ctx.multiply(p.Nr, p.Vt)
        rec_m3 = ctx.multiply(p.Isr, ctx.subtract(
            ctx.exp(ctx.divide(ctx.minus(nvt3), nrvt)), Decimal(1)))
        u3 = ctx.subtract(Decimal(1), ctx.divide(ctx.minus(nvt3), p.Vj))
        gen3 = ctx.power(ctx.add(ctx.multiply(u3, u3), Decimal("0.005")),
                         ctx.divide(p.M, Decimal(2)))
        i_tail = ctx.add(i_tail, ctx.multiply(gen3, rec_m3))
    return (i_tail,
            ctx.divide(ctx.multiply(ctx.multiply(Decimal(3), p.Is), a3), vd))


def _recombination(vd: Decimal, p, ctx) -> tuple[Decimal, Decimal]:
    """(Irec, dIrec/dV) of ngspice's ISR term, or zeros (2026-12-10).

    Irec = Isr*(exp(V/(Nr*Vt)) - 1) * ((1 - V/Vj)^2 + 0.005)^(M/2), only for
    V >= -3*n*Vt: below, ngspice switches to its reverse tail without it (a
    jump of ~Isr there, reproduced on purpose). Identified on ngspice 42 sweeps
    to 1e-13 relative (tests/test_circuits_spice_diodo_isr.py).
    """
    z = Decimal(0)
    if p.Isr is None or vd < ctx.multiply(Decimal(-3), ctx.multiply(p.n, p.Vt)):
        return z, z
    nrvt = ctx.multiply(p.Nr, p.Vt)
    e = ctx.exp(ctx.divide(vd, nrvt))
    u = ctx.subtract(Decimal(1), ctx.divide(vd, p.Vj))
    w = ctx.add(ctx.multiply(u, u), Decimal("0.005"))
    fac = ctx.power(w, ctx.divide(p.M, Decimal(2)))
    base = ctx.multiply(p.Isr, ctx.subtract(e, Decimal(1)))
    dfac = ctx.divide(ctx.minus(ctx.multiply(ctx.multiply(p.M, u), fac)), ctx.multiply(p.Vj, w))
    i = ctx.multiply(base, fac)
    g = ctx.add(ctx.multiply(ctx.divide(ctx.multiply(p.Isr, e), nrvt), fac),
                ctx.multiply(base, dfac))
    return i, g


def _high_injection(ib: Decimal, gb: Decimal, ikf, ctx) -> tuple[Decimal, Decimal]:
    """(I, dI/dV) with the forward knee: I = Ib/(1 + sqrt(Ib/Ikf)) for Ib > 0.

    dI/dV = gb*(1 + s/2)/(1 + s)^2 with s = sqrt(Ib/Ikf). Ib <= 0 (reverse) is
    left unchanged, as ngspice applies the knee only to forward current.
    """
    if ikf is None or ib <= 0:
        return ib, gb
    sq = ctx.sqrt(ctx.divide(ib, ikf))
    one_s = ctx.add(Decimal(1), sq)
    i = ctx.divide(ib, one_s)
    g = ctx.divide(ctx.multiply(gb, ctx.add(Decimal(1), ctx.divide(sq, Decimal(2)))),
                   ctx.multiply(one_s, one_s))
    return i, g


def depletion_charge(v, cjo, vj, m, fc, ctx) -> tuple[Decimal, Decimal]:
    """(Q, C) of a junction depletion capacitance at voltage `v` (forward sign).

    SPICE form: C = CJO·(1−v/VJ)^(−M) for v < FC·VJ, linear in v beyond
    (C and Q both continuous at FC·VJ). Q(0) = 0. `m` in (0, 1), `fc` in (0, 1).
    """
    if cjo == 0:
        return Decimal(0), Decimal(0)
    fcv = ctx.multiply(fc, vj)
    if v < fcv:
        u = ctx.subtract(Decimal(1), ctx.divide(v, vj))
        c = ctx.multiply(cjo, ctx.power(u, ctx.minus(m)))
        if m == 1:
            q = ctx.minus(ctx.multiply(ctx.multiply(cjo, vj), ctx.ln(u)))
        else:
            q = ctx.multiply(ctx.divide(ctx.multiply(cjo, vj),
                                        ctx.subtract(Decimal(1), m)),
                             ctx.subtract(Decimal(1), ctx.power(u, ctx.subtract(Decimal(1), m))))
        return q, c
    denom = ctx.power(ctx.subtract(Decimal(1), fc), ctx.add(Decimal(1), m))
    alfa = ctx.divide(ctx.multiply(cjo, ctx.subtract(Decimal(1),
                        ctx.multiply(fc, ctx.add(Decimal(1), m)))), denom)
    beta = ctx.divide(ctx.multiply(cjo, m), ctx.multiply(vj, denom))
    c = ctx.add(alfa, ctx.multiply(beta, v))
    u_fc = ctx.subtract(Decimal(1), fc)
    if m == 1:
        q_fc = ctx.minus(ctx.multiply(ctx.multiply(cjo, vj), ctx.ln(u_fc)))
    else:
        q_fc = ctx.multiply(ctx.divide(ctx.multiply(cjo, vj),
                                       ctx.subtract(Decimal(1), m)),
                            ctx.subtract(Decimal(1),
                                         ctx.power(u_fc, ctx.subtract(Decimal(1), m))))
    q = ctx.add(q_fc, ctx.add(ctx.multiply(alfa, ctx.subtract(v, fcv)),
                              ctx.multiply(beta, ctx.divide(
                                  ctx.subtract(ctx.multiply(v, v),
                                               ctx.multiply(fcv, fcv)), Decimal(2)))))
    return q, c


def _optional_ikf(comp: Component, params: dict) -> Decimal | None:
    return _optional_positive(comp, params, PARAM_IKF, CURRENT)


def _optional_positive(comp: Component, params: dict, key: str, dim) -> Decimal | None:
    if key not in params:
        return None
    raw = params[key]
    if not isinstance(raw, Quantity) or raw.dimension != dim:
        raise InvalidCircuitError(f"{comp.ref}: diode parameter {key!r} must be a Quantity "
                                  f"of dimension {dim}")
    val = raw.to_base()
    if not val.is_finite() or val <= 0:
        raise InvalidCircuitError(f"{comp.ref}: diode parameter {key!r} must be finite and > 0")
    return val


def _optional_fields(comp: Component, params: dict) -> dict:
    """Validated optional fields (Ikf; Isr, Nr, Vj, M all or none).

    Charges: Cjo needs Vj and M (shared with the ISR group when both are
    present); Fc needs Cjo and must be < 1; Tt is independent."""
    if PARAM_ISR in params and not {PARAM_NR, PARAM_VJ, PARAM_M} <= set(params):
        raise InvalidCircuitError(f"{comp.ref}: diode parameters Isr, Nr, Vj, M go together, "
                                  f"got {sorted(set(params) & REC_PARAMS)}")
    if PARAM_NR in params and PARAM_ISR not in params:
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter 'Nr' needs 'Isr'")
    if PARAM_CJO in params and not {PARAM_VJ, PARAM_M} <= set(params):
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter 'Cjo' needs 'Vj' and 'M' with it")
    if PARAM_CJSW in params and not {PARAM_VJSW, PARAM_MJSW} <= set(params):
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter 'Cjsw' needs 'Vjsw' and 'Mjsw' with it")
    if PARAM_FC in params and PARAM_CJO not in params and PARAM_CJSW not in params:
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter 'Fc' needs 'Cjo' or 'Cjsw'")
    dims = {PARAM_IKF: CURRENT, PARAM_ISR: CURRENT, PARAM_NR: DIMENSIONLESS,
            PARAM_VJ: VOLTAGE, PARAM_M: DIMENSIONLESS, PARAM_REVTAIL: DIMENSIONLESS,
            PARAM_TT: TIME, PARAM_CJO: CAPACITANCE, PARAM_FC: DIMENSIONLESS,
            PARAM_CJSW: CAPACITANCE, PARAM_VJSW: VOLTAGE,
            PARAM_MJSW: DIMENSIONLESS}
    out = {k: _optional_positive(comp, params, k, d) for k, d in dims.items()}
    if out[PARAM_REVTAIL] is not None and out[PARAM_REVTAIL] != 1:
        raise InvalidCircuitError(f"{comp.ref}: diode parameter 'RevTail' must be exactly 1")
    if out[PARAM_FC] is not None and not out[PARAM_FC] < 1:
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter 'Fc' must be < 1, got {out[PARAM_FC]}")
    return out


def extract_diode_params(comp: Component) -> DiodeParams:
    """Validate and extract ``Is``/``n``/``Vt`` from a ``D`` component.

    Raises ``InvalidCircuitError`` for: missing/extra parameters,
    non-``Quantity`` values, wrong dimensions, non-finite values, or
    non-positive values. Never invents defaults.
    """
    if comp.type.upper() != "D":
        raise InvalidCircuitError(
            f"{comp.ref}: extract_diode_params needs a D component, "
            f"got {comp.type!r}")
    params = dict(comp.parameters or {})
    if set(params) - OPTIONAL_PARAMS != {PARAM_IS, PARAM_N, PARAM_VT}:
        raise InvalidCircuitError(
            f"{comp.ref}: diode needs exactly parameters "
            f"{sorted([PARAM_IS, PARAM_N, PARAM_VT])} (plus optional Ikf and Isr/Nr/Vj/M), "
            f"got {sorted(params)}")
    expected = {PARAM_IS: CURRENT, PARAM_N: DIMENSIONLESS, PARAM_VT: VOLTAGE}
    base: dict[str, Decimal] = {}
    for key in (PARAM_IS, PARAM_N, PARAM_VT):
        raw = params[key]
        if not isinstance(raw, Quantity):
            raise InvalidCircuitError(
                f"{comp.ref}: diode parameter {key!r} must be a Quantity, "
                f"got {type(raw).__name__}")
        if raw.dimension != expected[key]:
            raise InvalidCircuitError(
                f"{comp.ref}: diode parameter {key!r} has wrong dimension "
                f"(got {raw.format()}, need {expected[key]})")
        val = raw.to_base()
        if not val.is_finite():
            raise InvalidCircuitError(
                f"{comp.ref}: diode parameter {key!r} is non-finite "
                f"({raw.format()})")
        if val <= 0:
            raise InvalidCircuitError(
                f"{comp.ref}: diode parameter {key!r} must be > 0, "
                f"got {raw.format()}")
        base[key] = val
    return DiodeParams(Is=base[PARAM_IS], n=base[PARAM_N], Vt=base[PARAM_VT],
                       **_optional_fields(comp, params))


def shockley_current(vd: Decimal, p: DiodeParams, ctx) -> Decimal:
    """Diode current ``I = Is*(exp(Vd/(n*Vt)) - 1)`` (ampere).

    May return non-finite ``Decimal`` (``Infinity`` on exp overflow);
    the caller MUST check ``is_finite()``. No clipping is applied.
    """
    try:
        tail = _reverse_tail(vd, p, ctx)
        if tail is not None:
            return tail[0]  # below -3*n*Vt: no recombination term, no knee (ngspice)
        arg = ctx.divide(vd, ctx.multiply(p.n, p.Vt))
        ib = ctx.multiply(p.Is, ctx.subtract(ctx.exp(arg), Decimal(1)))
        if p.Ikf is None and p.Isr is None:
            return ib
        # ngspice: the knee acts on diffusion + recombination (fitted, 2026-12-10)
        ib = ctx.add(ib, _recombination(vd, p, ctx)[0])
        return _high_injection(ib, Decimal(0), p.Ikf, ctx)[0]
    except (Overflow, InvalidOperation):
        return Decimal("Infinity")


def shockley_conductance(vd: Decimal, p: DiodeParams, ctx) -> Decimal:
    """Small-signal conductance ``g = dI/dV = Is/(n*Vt)*exp(Vd/(n*Vt))``.

    Same overflow contract as :func:`shockley_current`.
    """
    try:
        tail = _reverse_tail(vd, p, ctx)
        if tail is not None:
            return tail[1]
        arg = ctx.divide(vd, ctx.multiply(p.n, p.Vt))
        e = ctx.exp(arg)
        gb = ctx.multiply(ctx.divide(p.Is, ctx.multiply(p.n, p.Vt)), e)
        if p.Ikf is None and p.Isr is None:
            return gb
        ib = ctx.multiply(p.Is, ctx.subtract(e, Decimal(1)))
        irec, grec = _recombination(vd, p, ctx)
        return _high_injection(ctx.add(ib, irec), ctx.add(gb, grec), p.Ikf, ctx)[1]
    except (Overflow, InvalidOperation):
        return Decimal("Infinity")


def companion(vd: Decimal, p: DiodeParams, ctx
              ) -> tuple[Decimal, Decimal, Decimal]:
    """Linearized companion model ``I ~= g*Vd + Ieq`` at ``vd``.

    Returns ``(I, g, Ieq)`` with ``Ieq = I - g*Vd``. Any entry may be
    non-finite on exp overflow; the caller MUST check all three with
    ``is_finite()`` before stamping.
    """
    i_val = shockley_current(vd, p, ctx)
    g_val = shockley_conductance(vd, p, ctx)
    if not (i_val.is_finite() and g_val.is_finite()):
        inf = Decimal("Infinity")
        return (inf, inf, inf)
    try:
        ieq = ctx.subtract(i_val, ctx.multiply(g_val, vd))
    except (Overflow, InvalidOperation):
        inf = Decimal("Infinity")
        return (inf, inf, inf)
    return i_val, g_val, ieq


def diode_charges(vd: Decimal, p: DiodeParams, ctx):
    """(Q, C) of the diode charge at `vd`, or None if non-finite.

    Q = Tt*I(vd) + Qdepl(vd), C = Tt*g(vd) + Cdepl(vd) (ngspice: diffusion
    charge from the transit time plus the depletion charge)."""
    if not p.con_cargas:
        return Decimal(0), Decimal(0)
    try:
        i_val, g_val, _ieq = companion(vd, p, ctx)
        if not (i_val.is_finite() and g_val.is_finite()):
            return None
        fc = p.Fc if p.Fc is not None else Decimal("0.5")
        qd, cd = (depletion_charge(vd, p.Cjo, p.Vj, p.M, fc, ctx)
                  if p.Cjo is not None else (Decimal(0), Decimal(0)))
        if p.Cjsw is not None:
            qsw, csw = depletion_charge(vd, p.Cjsw, p.Vjsw, p.Mjsw, fc, ctx)
            qd = ctx.add(qd, qsw)
            cd = ctx.add(cd, csw)
        q = ctx.add(qd, ctx.multiply(p.Tt, i_val)) if p.Tt is not None else qd
        c = ctx.add(cd, ctx.multiply(p.Tt, g_val)) if p.Tt is not None else cd
        if not (q.is_finite() and c.is_finite()):
            return None
        return q, c
    except (Overflow, InvalidOperation):
        return None


# ---------------------------------------------------------------------------
# F8-K diode-kind variants (Zener, LED, Schottky, photodiode).
#
# All variants reuse the letter ``D`` (SPICE convention: every two-terminal
# junction is a diode with a distinct model card) and are discriminated by a
# required string parameter ``kind``. RECT is the F8-H Shockley diode
# bit-for-bit: ``variant_current``/``variant_conductance`` with kind RECT
# delegate to :func:`shockley_current`/:func:`shockley_conductance`.
#
# DESIGN DEVIATION-01 (documented in GATE-F8K.md): the Zener reverse branch
# is formulated as
#     I = Is*(exp(Vd/(n*Vt)) - 1) - Iz*(exp(-(Vd+Vz)/(nz*Vt)) - exp(-Vz/(nz*Vt)))
# for Vd < 0 (pure Shockley for Vd >= 0), instead of the design draft
# ``-Is - Iz*(exp(-(Vd+Vz)/(nz*Vt)) - 1)``. The draft jumps by ~Iz at Vd = 0
# (its reverse limit is ``-Is + Iz`` while forward gives exactly 0); the
# implemented form is C0-continuous (both branches give exactly 0 at Vd = 0)
# and C1-continuous up to the negligible ``exp(-Vz/(nz*Vt))`` term, while
# keeping identical parameters, regions, breakdown growth and emergent
# dynamic resistance. Same overflow contract (non-finite on exp overflow).
# ---------------------------------------------------------------------------

PARAM_KIND = "kind"

KIND_RECT = "RECT"
KIND_ZENER = "ZENER"
KIND_LED = "LED"
KIND_SCHOTTKY = "SCHOTTKY"
KIND_PHOTO = "PHOTO"

DIODE_KINDS = frozenset({KIND_RECT, KIND_ZENER, KIND_LED, KIND_SCHOTTKY,
                         KIND_PHOTO})

PARAM_VZ = "Vz"
PARAM_NZ = "nz"
PARAM_IZ = "Iz"
PARAM_IPH = "Iph"


@dataclass(frozen=True)
class DiodeVariantParams:
    """Validated diode-kind parameters as base-unit ``Decimal`` values."""

    kind: str  # one of DIODE_KINDS
    Is: Decimal  # ampere, > 0
    n: Decimal  # dimensionless, > 0
    Vt: Decimal  # volt, > 0
    Vz: Decimal | None = None  # volt, > 0 (ZENER only)
    nz: Decimal | None = None  # dimensionless, > 0 (ZENER only)
    Iz: Decimal | None = None  # ampere, > 0 (ZENER only)
    Iph: Decimal | None = None  # ampere, >= 0 (PHOTO only)
    Ikf: Decimal | None = None  # ampere, > 0 (optional, any kind; forward part only)
    Isr: Decimal | None = None  # optional recombination term (with Nr, Vj, M)
    Nr: Decimal | None = None
    Vj: Decimal | None = None
    M: Decimal | None = None
    RevTail: Decimal | None = None  # optional ngspice reverse region (1 = on)

    Tt: Decimal | None = None  # second, > 0 (transit time; with Cjo/Vj/M charges)
    Cjo: Decimal | None = None  # farad, > 0 (with Vj, M below)
    Cjsw: Decimal | None = None  # farad, > 0 (sidewall total, with Vjsw/Mjsw)
    Vjsw: Decimal | None = None
    Mjsw: Decimal | None = None
    Fc: Decimal | None = None  # dimensionless, in (0, 1); None = 0.5

    @property
    def con_cargas(self) -> bool:
        return any(x is not None for x in (self.Tt, self.Cjo, self.Cjsw))

    def as_shockley(self) -> DiodeParams:
        """Shared Shockley triple (every kind carries it), with the optional fields."""
        return DiodeParams(Is=self.Is, n=self.n, Vt=self.Vt, Ikf=self.Ikf,
                           Isr=self.Isr, Nr=self.Nr, Vj=self.Vj, M=self.M,
                           RevTail=self.RevTail, Tt=self.Tt, Cjo=self.Cjo,
                           Cjsw=self.Cjsw, Vjsw=self.Vjsw, Mjsw=self.Mjsw,
                           Fc=self.Fc)


def _validate_base_quantity(comp: Component, key: str, dim) -> Decimal:
    raw = comp.parameters[key]
    if not isinstance(raw, Quantity):
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter {key!r} must be a Quantity, "
            f"got {type(raw).__name__}")
    if raw.dimension != dim:
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter {key!r} has wrong dimension "
            f"(got {raw.format()}, need {dim})")
    val = raw.to_base()
    if not val.is_finite():
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter {key!r} is non-finite "
            f"({raw.format()})")
    return val


def extract_diode_variant_params(comp: Component) -> DiodeVariantParams:
    """Validate and extract diode-kind parameters from a ``D`` component.

    Requires an exact per-kind parameter set (plus ``kind`` itself):

    * RECT / LED / SCHOTTKY: ``{kind, Is, n, Vt}``
    * ZENER: ``{kind, Is, n, Vt, Vz, nz, Iz}``
    * PHOTO: ``{kind, Is, n, Vt, Iph}``

    LED and SCHOTTKY share the Shockley positivity/domain validation with
    RECT (they ARE Shockley physics with application domains); the ``kind``
    tag records the intended application. No silent defaults, no magic
    ranges. Raises ``InvalidCircuitError`` otherwise.
    """
    if comp.type.upper() != "D":
        raise InvalidCircuitError(
            f"{comp.ref}: extract_diode_variant_params needs a D component, "
            f"got {comp.type!r}")
    params = dict(comp.parameters or {})
    raw_kind = params.get(PARAM_KIND)
    if not isinstance(raw_kind, str) or raw_kind.upper() not in DIODE_KINDS:
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameter 'kind' must be one of "
            f"{sorted(DIODE_KINDS)}, got {raw_kind!r}")
    kind = raw_kind.upper()

    want = {PARAM_KIND, PARAM_IS, PARAM_N, PARAM_VT}
    if kind == KIND_ZENER:
        want |= {PARAM_VZ, PARAM_NZ, PARAM_IZ}
    elif kind == KIND_PHOTO:
        want |= {PARAM_IPH}
    if set(params) - OPTIONAL_PARAMS != want:
        raise InvalidCircuitError(
            f"{comp.ref}: diode kind {kind} needs exactly parameters "
            f"{sorted(want)} (plus optional Ikf and Isr/Nr/Vj/M), got {sorted(params)}")

    is_v = _validate_base_quantity(comp, PARAM_IS, CURRENT)
    n_v = _validate_base_quantity(comp, PARAM_N, DIMENSIONLESS)
    vt_v = _validate_base_quantity(comp, PARAM_VT, VOLTAGE)
    if is_v <= 0 or n_v <= 0 or vt_v <= 0:
        raise InvalidCircuitError(
            f"{comp.ref}: diode parameters Is/n/Vt must be > 0")

    vz_v: Decimal | None = None
    nz_v: Decimal | None = None
    iz_v: Decimal | None = None
    iph_v: Decimal | None = None
    if kind == KIND_ZENER:
        vz_v = _validate_base_quantity(comp, PARAM_VZ, VOLTAGE)
        nz_v = _validate_base_quantity(comp, PARAM_NZ, DIMENSIONLESS)
        iz_v = _validate_base_quantity(comp, PARAM_IZ, CURRENT)
        if vz_v <= 0 or nz_v <= 0 or iz_v <= 0:
            raise InvalidCircuitError(
                f"{comp.ref}: Zener parameters Vz/nz/Iz must be > 0")
    if kind == KIND_PHOTO:
        iph_v = _validate_base_quantity(comp, PARAM_IPH, CURRENT)
        if iph_v < 0:
            raise InvalidCircuitError(
                f"{comp.ref}: photodiode parameter Iph must be >= 0")

    return DiodeVariantParams(kind=kind, Is=is_v, n=n_v, Vt=vt_v,
                              Vz=vz_v, nz=nz_v, Iz=iz_v, Iph=iph_v,
                              **_optional_fields(comp, params))


def variant_current(vd: Decimal, p: DiodeVariantParams, ctx,
                    trace: list | None = None) -> Decimal:
    """Diode-kind current (ampere).

    * RECT / LED / SCHOTTKY: pure Shockley.
    * ZENER: Shockley for ``Vd >= 0``; Shockley minus the breakdown term
      for ``Vd < 0`` (see DEVIATION-01 above).
    * PHOTO: Shockley minus ``Iph`` (``Iph = 0`` is exact darkness).

    May return non-finite ``Decimal`` on exp overflow; caller MUST check.

    E0.4: when ``trace`` is a list, the branch this call takes is appended
    (``"shockley"``, ``"photo"``, ``"zener-forward"``, ``"zener-breakdown"``).
    """
    if p.kind in (KIND_RECT, KIND_LED, KIND_SCHOTTKY):
        if trace is not None:
            trace.append("shockley")
        return shockley_current(vd, p.as_shockley(), ctx)
    if p.kind == KIND_PHOTO:
        assert p.Iph is not None
        if trace is not None:
            trace.append("photo")
        try:
            base = shockley_current(vd, p.as_shockley(), ctx)
            return ctx.subtract(base, p.Iph)
        except (Overflow, InvalidOperation):
            return Decimal("Infinity")
    if p.kind == KIND_ZENER:
        assert p.Vz is not None and p.nz is not None and p.Iz is not None
        try:
            fwd = shockley_current(vd, p.as_shockley(), ctx)
            if vd >= 0:
                if trace is not None:
                    trace.append("zener-forward")
                return fwd
            if trace is not None:
                trace.append("zener-breakdown")
            nzv = ctx.multiply(p.nz, p.Vt)
            arg_now = ctx.divide(ctx.minus(ctx.add(vd, p.Vz)), nzv)
            if p.RevTail is not None:
                # ngspice (2026-12-11): reverse tail down to -Vz, then only -Iz*e^{-(V+Vz)/(nz*Vt)}
                if vd >= ctx.minus(p.Vz):
                    return fwd
                return ctx.minus(ctx.multiply(p.Iz, ctx.exp(arg_now)))
            arg_ref = ctx.divide(ctx.minus(p.Vz), nzv)
            brk = ctx.multiply(p.Iz, ctx.subtract(ctx.exp(arg_now),
                                                  ctx.exp(arg_ref)))
            return ctx.subtract(fwd, brk)
        except (Overflow, InvalidOperation):
            return Decimal("Infinity")
    raise InvalidCircuitError(f"unknown diode kind: {p.kind!r}")


def variant_conductance(vd: Decimal, p: DiodeVariantParams, ctx) -> Decimal:
    """Diode-kind dynamic conductance ``g = dI/dVd`` (siemens).

    Same branch structure as :func:`variant_current`. May return
    non-finite ``Decimal`` on exp overflow; caller MUST check.
    """
    if p.kind in (KIND_RECT, KIND_LED, KIND_SCHOTTKY):
        return shockley_conductance(vd, p.as_shockley(), ctx)
    if p.kind == KIND_PHOTO:
        return shockley_conductance(vd, p.as_shockley(), ctx)
    if p.kind == KIND_ZENER:
        assert p.Vz is not None and p.nz is not None and p.Iz is not None
        try:
            g_fwd = shockley_conductance(vd, p.as_shockley(), ctx)
            if vd >= 0:
                return g_fwd
            nzv = ctx.multiply(p.nz, p.Vt)
            arg_now = ctx.divide(ctx.minus(ctx.add(vd, p.Vz)), nzv)
            g_brk = ctx.multiply(ctx.divide(p.Iz, nzv), ctx.exp(arg_now))
            if p.RevTail is not None:
                return g_fwd if vd >= ctx.minus(p.Vz) else g_brk
            return ctx.add(g_fwd, g_brk)
        except (Overflow, InvalidOperation):
            return Decimal("Infinity")
    raise InvalidCircuitError(f"unknown diode kind: {p.kind!r}")


def variant_companion(vd: Decimal, p: DiodeVariantParams, ctx,
                      trace: list | None = None
                      ) -> tuple[Decimal, Decimal, Decimal]:
    """Linearized companion model ``I ~= g*Vd + Ieq`` for a diode kind.

    Returns ``(I, g, Ieq)`` with ``Ieq = I - g*Vd``. Any entry may be
    non-finite on exp overflow; the caller MUST check all three with
    ``is_finite()`` before stamping.
    """
    i_val = variant_current(vd, p, ctx, trace)
    g_val = variant_conductance(vd, p, ctx)
    if not (i_val.is_finite() and g_val.is_finite()):
        inf = Decimal("Infinity")
        return (inf, inf, inf)
    try:
        ieq = ctx.subtract(i_val, ctx.multiply(g_val, vd))
    except (Overflow, InvalidOperation):
        inf = Decimal("Infinity")
        return (inf, inf, inf)
    return i_val, g_val, ieq


def variant_charges(vd: Decimal, p: "DiodeVariantParams", ctx):
    """(Q, C) of a diode-variant charge at `vd`, or None if non-finite."""
    if not p.con_cargas:
        return Decimal(0), Decimal(0)
    try:
        i_val = variant_current(vd, p, ctx)
        g_val = variant_conductance(vd, p, ctx)
        if not (i_val.is_finite() and g_val.is_finite()):
            return None
        fc = p.Fc if p.Fc is not None else Decimal("0.5")
        qd, cd = (depletion_charge(vd, p.Cjo, p.Vj, p.M, fc, ctx)
                  if p.Cjo is not None else (Decimal(0), Decimal(0)))
        if p.Cjsw is not None:
            qsw, csw = depletion_charge(vd, p.Cjsw, p.Vjsw, p.Mjsw, fc, ctx)
            qd = ctx.add(qd, qsw)
            cd = ctx.add(cd, csw)
        q = ctx.add(qd, ctx.multiply(p.Tt, i_val)) if p.Tt is not None else qd
        c = ctx.add(cd, ctx.multiply(p.Tt, g_val)) if p.Tt is not None else cd
        if not (q.is_finite() and c.is_finite()):
            return None
        return q, c
    except (Overflow, InvalidOperation):
        return None
