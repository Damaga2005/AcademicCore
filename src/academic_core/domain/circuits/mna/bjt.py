"""Ebers-Moll BJT model (NPN and PNP) for F8-I nonlinear DC operating point.

Transistor element: Q with pins ("C", "B", "E") (collector, base, emitter).
Model parameters (passed via `Component.parameters`):
    - polarity: "NPN" | "PNP" (string)
    - Is: transport saturation current (Quantity in amperes, > 0)
    - Bf: ideal forward maximum current gain (Quantity dimensionless, > 0)
    - Br: ideal reverse maximum current gain (Quantity dimensionless, > 0)
    - Nf: forward current ideality factor (Quantity dimensionless, > 0)
    - Nr: reverse current ideality factor (Quantity dimensionless, > 0)
    - Vt: thermal voltage k*T/q (Quantity in volts, > 0)
    - OPTIONAL Gummel-Poon DC parameters (2026-12-10). None given = the
      original Ebers-Moll equations, on the unchanged code path:
        Vaf, Var  forward/reverse Early voltages (V, > 0)
        Ikf, Ikr  forward/reverse knee currents (A, > 0)
        Ise, Ne   B-E leakage saturation current (A) and its ideality (both or none)
        Isc, Nc   B-C leakage saturation current (A) and its ideality (both or none)
      With them (V_F = VBE, V_R = VBC for NPN; VEB, VCB for PNP):
        q1 = 1/(1 - V_R/Vaf - V_F/Var),  q2 = IF/Ikf + IR/Ikr,
        qb = q1·(1 + sqrt(1 + 4·q2))/2,  ICT = (IF - IR)/qb,
        IC = ICT - IR/Br - ILC,  IB = IF/Bf + ILE + IR/Br + ILC,
        ILE = Ise·(exp(V_F/(Ne·Vt)) - 1),  ILC = Isc·(exp(V_R/(Nc·Vt)) - 1),
      the DC of SPICE Gummel-Poon; series resistances enter as separate resistors.
    - OPTIONAL modulated base resistance (2026-12-11), ngspice's RBM/IRB:
        Rbm  minimum base resistance (ohm, >= 0)
        Irb  current where the base resistance falls halfway (A, > 0; needs Rbm)
      The pin "B" is then the INTERNAL base: the circuit must hold exactly one
      resistor R (value Rb) between that net and the external base, and nothing
      else on the internal net (`base_resistor`). The DC solver replaces that
      resistor's 1/Rb by 1/rbb, with IB the intrinsic base current:
        no Irb:  rbb = Rbm + (Rb - Rbm)/qb      (qb as above; 1 for Ebers-Moll)
        Irb:     rbb = Rbm + 3·(Rb - Rbm)·(tan z - z)/(z·tan²z),
                 z = (-1 + sqrt(1 + 14.59025·x))/(2.4317·sqrt(x)), x = max(IB/Irb, 1e-9)
      Only the nonlinear DC operating point models it (`extract_bjt_params`
      refuses it unless called with ``allow_rbb=True``): every other analysis
      fails closed instead of using the constant Rb.

All calculations use Python `decimal.Decimal` under explicit contexts.
Float is strictly forbidden in physics and solver evaluation.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, Overflow

from academic_core.domain.circuits.circuit import Component
from academic_core.domain.circuits.mna.diode import depletion_charge  # noqa: F401  (re-export)
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.units import (
    CAPACITANCE,
    CURRENT,
    DIMENSIONLESS,
    RESISTANCE,
    TIME,
    VOLTAGE,
    Quantity,
)

PARAM_POLARITY = "polarity"
PARAM_IS = "Is"
PARAM_BF = "Bf"
PARAM_BR = "Br"
PARAM_NF = "Nf"
PARAM_NR = "Nr"
PARAM_VT = "Vt"
PARAM_VAF = "Vaf"
PARAM_VAR = "Var"
PARAM_IKF = "Ikf"
PARAM_IKR = "Ikr"
PARAM_ISE = "Ise"
PARAM_NE = "Ne"
PARAM_ISC = "Isc"
PARAM_NC = "Nc"
PARAM_RBM = "Rbm"
PARAM_IRB = "Irb"
#: optional junction charges (ngspice Gummel-Poon transient): depletion
#: (Cje/Vje/Mje and Cjc/Vjc/Mjc, each group complete) plus diffusion
#: (Tf/Tr) and the forward-bias fit parameter Fc (default 0.5, ngspice)
PARAM_CJE = "Cje"
PARAM_VJE = "Vje"
PARAM_MJE = "Mje"
PARAM_CJC = "Cjc"
PARAM_VJC = "Vjc"
PARAM_MJC = "Mjc"
PARAM_TF = "Tf"
PARAM_TR = "Tr"
PARAM_FC = "Fc"
PARAM_XTF = "Xtf"
PARAM_PTF = "Ptf"          # excess phase (degrees, AC only)
PARAM_VTF = "Vtf"
PARAM_ITF = "Itf"

REQUIRED_PARAMS = frozenset({
    PARAM_POLARITY,
    PARAM_IS,
    PARAM_BF,
    PARAM_BR,
    PARAM_NF,
    PARAM_NR,
    PARAM_VT,
})
#: optional modulated base resistance (ngspice RBM, IRB); only the nonlinear DC
#: operating point models it (see the module docstring)
RBB_PARAMS = frozenset({PARAM_RBM, PARAM_IRB})
#: optional junction charges for transient (and small-signal capacitance);
#: the depletion groups go complete or not at all
CHARGE_PARAMS = frozenset({PARAM_CJE, PARAM_VJE, PARAM_MJE, PARAM_CJC,
                           PARAM_VJC, PARAM_MJC, PARAM_TF, PARAM_TR, PARAM_FC,
                           PARAM_XTF, PARAM_VTF, PARAM_ITF, PARAM_PTF})
#: optional Gummel-Poon DC parameters; none = plain Ebers-Moll
OPTIONAL_PARAMS = frozenset({PARAM_VAF, PARAM_VAR, PARAM_IKF, PARAM_IKR,
                             PARAM_ISE, PARAM_NE, PARAM_ISC, PARAM_NC}) | RBB_PARAMS | CHARGE_PARAMS
_OPTIONAL_DIMS = {PARAM_VAF: VOLTAGE, PARAM_VAR: VOLTAGE, PARAM_IKF: CURRENT,
                  PARAM_IKR: CURRENT, PARAM_ISE: CURRENT, PARAM_NE: DIMENSIONLESS,
                  PARAM_ISC: CURRENT, PARAM_NC: DIMENSIONLESS,
                  PARAM_RBM: RESISTANCE, PARAM_IRB: CURRENT,
                  PARAM_CJE: CAPACITANCE, PARAM_VJE: VOLTAGE, PARAM_MJE: DIMENSIONLESS,
                  PARAM_CJC: CAPACITANCE, PARAM_VJC: VOLTAGE, PARAM_MJC: DIMENSIONLESS,
                  PARAM_TF: TIME, PARAM_TR: TIME, PARAM_FC: DIMENSIONLESS,
                  PARAM_XTF: DIMENSIONLESS, PARAM_VTF: VOLTAGE,
                  PARAM_ITF: CURRENT, PARAM_PTF: DIMENSIONLESS}


@dataclass(frozen=True)
class BJTParams:
    """Validated Ebers-Moll BJT parameters as base-unit Decimal values."""

    polarity: str  # "NPN" | "PNP"
    Is: Decimal    # ampere, > 0
    Bf: Decimal    # dimensionless, > 0
    Br: Decimal    # dimensionless, > 0
    Nf: Decimal    # dimensionless, > 0
    Nr: Decimal    # dimensionless, > 0
    Vt: Decimal    # volt, > 0
    alphaF: Decimal  # Bf / (Bf + 1)
    alphaR: Decimal  # Br / (Br + 1)
    Vaf: Decimal | None = None  # volt, > 0; None = no forward Early effect
    Var: Decimal | None = None  # volt, > 0; None = no reverse Early effect
    Ikf: Decimal | None = None  # ampere, > 0; None = no forward high injection
    Ikr: Decimal | None = None  # ampere, > 0; None = no reverse high injection
    Ise: Decimal | None = None  # ampere, > 0 (with Ne)
    Ne: Decimal | None = None
    Isc: Decimal | None = None  # ampere, > 0 (with Nc)
    Nc: Decimal | None = None
    Rbm: Decimal | None = None  # ohm, >= 0; None = no base-resistance modulation
    Irb: Decimal | None = None  # ampere, > 0 (only with Rbm)
    # junction charges (transient; ngspice defaults CJE=0, VJE=0.75, MJE=0.33,
    # TF=0, CJC=0, VJC=0.75, MJC=0.33, TR=0, FC=0.5 -- here None = absent)
    Cje: Decimal | None = None  # farad, > 0 (with Vje, Mje)
    Vje: Decimal | None = None  # volt, > 0
    Mje: Decimal | None = None  # dimensionless, in (0, 1)
    Cjc: Decimal | None = None  # farad, > 0 (with Vjc, Mjc)
    Vjc: Decimal | None = None  # volt, > 0
    Mjc: Decimal | None = None  # dimensionless, in (0, 1)
    Tf: Decimal | None = None   # second, > 0 (forward transit time)
    Tr: Decimal | None = None   # second, > 0 (reverse transit time)
    Fc: Decimal | None = None   # dimensionless, in (0, 1); None = 0.5 (ngspice)
    Xtf: Decimal | None = None  # dimensionless, > 0 (bias dependence of Tf; with Tf)
    Vtf: Decimal | None = None  # volt, > 0 (VBC factor of XTF; None = ovtf 0)
    Itf: Decimal | None = None  # ampere, > 0 (high-current factor of XTF)
    Ptf: Decimal | None = None  # degrees, > 0 (excess phase; AC only)

    @property
    def rb_modulated(self) -> bool:
        """True when the base resistance is modulated (Rbm given)."""
        return self.Rbm is not None

    @property
    def carga_de_base(self) -> bool:
        """True when 1/qb differs from 1 (Vaf, Var, Ikf, Ikr): ngspice divides Tf's charge by it."""
        return any(v is not None for v in (self.Vaf, self.Var, self.Ikf, self.Ikr))

    @property
    def con_cargas(self) -> bool:
        """True when the model carries junction charges (depletion and/or diffusion)."""
        return any(x is not None for x in (self.Cje, self.Cjc, self.Tf, self.Tr))

    @property
    def gummel_poon(self) -> bool:
        """True when any optional Gummel-Poon parameter is present."""
        return any(x is not None for x in (self.Vaf, self.Var, self.Ikf, self.Ikr,
                                            self.Ise, self.Isc))


def extract_bjt_params(comp: Component, *, allow_rbb: bool = False) -> BJTParams:
    """Validate and extract BJT parameters from a Q component.

    Raises `InvalidCircuitError` if:
    - Component is not type 'Q'
    - Component has a non-None value
    - Missing or unexpected parameters
    - Parameters are not Quantity instances (except polarity which is str)
    - Wrong dimensions, non-finite values, or non-positive values
    - polarity is not 'NPN' or 'PNP'
    - Rbm/Irb given and ``allow_rbb`` is False (only the nonlinear DC operating
      point models the modulated base resistance; the rest fail closed)
    Never invents defaults.
    """
    if comp.type.upper() != "Q":
        raise InvalidCircuitError(
            f"{comp.ref}: extract_bjt_params requires a Q component, got {comp.type!r}")
    if comp.value is not None:
        raise InvalidCircuitError(
            f"{comp.ref}: BJT component takes no value (must be None), got {comp.value.format()}")

    params = dict(comp.parameters or {})
    if not (REQUIRED_PARAMS <= set(params) <= REQUIRED_PARAMS | OPTIONAL_PARAMS):
        raise InvalidCircuitError(
            f"{comp.ref}: BJT needs exactly parameters {sorted(REQUIRED_PARAMS)} "
            f"(plus optional {sorted(OPTIONAL_PARAMS)}), got {sorted(params)}")

    if RBB_PARAMS & set(params):
        if not allow_rbb:
            raise InvalidCircuitError(
                f"{comp.ref}: modulated base resistance (Rbm, Irb) is only modelled by the "
                "nonlinear DC operating point; this analysis does not support it")
        if PARAM_IRB in params and PARAM_RBM not in params:
            raise InvalidCircuitError(f"{comp.ref}: BJT parameter 'Irb' needs 'Rbm'")

    raw_pol = params[PARAM_POLARITY]
    if not isinstance(raw_pol, str) or raw_pol.upper() not in ("NPN", "PNP"):
        raise InvalidCircuitError(
            f"{comp.ref}: polarity must be 'NPN' or 'PNP', got {raw_pol!r}")
    polarity = raw_pol.upper()

    expected_dims = {
        PARAM_IS: CURRENT,
        PARAM_BF: DIMENSIONLESS,
        PARAM_BR: DIMENSIONLESS,
        PARAM_NF: DIMENSIONLESS,
        PARAM_NR: DIMENSIONLESS,
        PARAM_VT: VOLTAGE,
    }
    for key, dim in _OPTIONAL_DIMS.items():
        if key in params:
            expected_dims[key] = dim
    for sat, ideal in ((PARAM_ISE, PARAM_NE), (PARAM_ISC, PARAM_NC)):
        if (sat in params) != (ideal in params):
            raise InvalidCircuitError(
                f"{comp.ref}: BJT parameters {sat!r} and {ideal!r} go together")

    base: dict[str, Decimal] = {}
    for key, dim in expected_dims.items():
        raw = params[key]
        if not isinstance(raw, Quantity):
            raise InvalidCircuitError(
                f"{comp.ref}: BJT parameter {key!r} must be a Quantity, got {type(raw).__name__}")
        if raw.dimension != dim:
            raise InvalidCircuitError(
                f"{comp.ref}: BJT parameter {key!r} has wrong dimension (got {raw.format()}, need {dim})")
        val = raw.to_base()
        if not val.is_finite():
            raise InvalidCircuitError(
                f"{comp.ref}: BJT parameter {key!r} is non-finite ({raw.format()})")
        if val < 0 or (val == 0 and key != PARAM_RBM):
            raise InvalidCircuitError(
                f"{comp.ref}: BJT parameter {key!r} must be > 0"
                f"{' (>= 0 for Rbm)' if key == PARAM_RBM else ''}, got {raw.format()}")
        base[key] = val

    for grupo in ((PARAM_CJE, PARAM_VJE, PARAM_MJE), (PARAM_CJC, PARAM_VJC, PARAM_MJC)):
        if bool({k in params for k in grupo} & {True}) and not all(k in params for k in grupo):
            raise InvalidCircuitError(
                f"{comp.ref}: BJT junction-charge parameters {grupo[0]!r}, {grupo[1]!r} "
                f"and {grupo[2]!r} go together")
    if PARAM_FC in params and not (PARAM_CJE in params or PARAM_CJC in params):
        raise InvalidCircuitError(
            f"{comp.ref}: BJT parameter 'Fc' needs a depletion group (Cje or Cjc)")
    for k in (PARAM_MJE, PARAM_MJC):
        if k in base and not base[k] < 1:
            raise InvalidCircuitError(
                f"{comp.ref}: BJT parameter {k!r} must be < 1, got {base[k]}")
    if PARAM_XTF in params and PARAM_TF not in params:
        raise InvalidCircuitError(
            f"{comp.ref}: BJT parameter 'Xtf' needs 'Tf' with it (ngspice: XTF "
            "only acts when TF != 0)")
    if PARAM_FC in base and not base[PARAM_FC] < 1:
        raise InvalidCircuitError(
            f"{comp.ref}: BJT parameter 'Fc' must be < 1, got {base[PARAM_FC]}")

    ctx = make_context()
    bf = base[PARAM_BF]
    br = base[PARAM_BR]
    alpha_f = ctx.divide(bf, ctx.add(bf, Decimal(1)))
    alpha_r = ctx.divide(br, ctx.add(br, Decimal(1)))

    return BJTParams(
        polarity=polarity,
        Is=base[PARAM_IS],
        Bf=bf,
        Br=br,
        Nf=base[PARAM_NF],
        Nr=base[PARAM_NR],
        Vt=base[PARAM_VT],
        alphaF=alpha_f,
        alphaR=alpha_r,
        Vaf=base.get(PARAM_VAF),
        Var=base.get(PARAM_VAR),
        Ikf=base.get(PARAM_IKF),
        Ikr=base.get(PARAM_IKR),
        Ise=base.get(PARAM_ISE),
        Ne=base.get(PARAM_NE),
        Isc=base.get(PARAM_ISC),
        Nc=base.get(PARAM_NC),
        Rbm=base.get(PARAM_RBM),
        Irb=base.get(PARAM_IRB),
        Cje=base.get(PARAM_CJE),
        Vje=base.get(PARAM_VJE),
        Mje=base.get(PARAM_MJE),
        Cjc=base.get(PARAM_CJC),
        Vjc=base.get(PARAM_VJC),
        Mjc=base.get(PARAM_MJC),
        Tf=base.get(PARAM_TF),
        Tr=base.get(PARAM_TR),
        Fc=base.get(PARAM_FC),
        Xtf=base.get(PARAM_XTF),
        Vtf=base.get(PARAM_VTF),
        Itf=base.get(PARAM_ITF),
        Ptf=base.get(PARAM_PTF),
    )


def _junction_voltages(vc, vb, ve, p, ctx):
    if p.polarity == "NPN":
        return ctx.subtract(vb, ve), ctx.subtract(vb, vc)
    return ctx.subtract(ve, vb), ctx.subtract(vc, vb)


def _leak(sat, n, v, p, ctx):
    """(I, dI/dV) of a leakage diode sat·(exp(v/(n·Vt)) − 1); (0, 0) if absent."""
    if sat is None:
        return Decimal(0), Decimal(0)
    nvt = ctx.multiply(n, p.Vt)
    e = ctx.exp(ctx.divide(v, nvt))
    return ctx.multiply(sat, ctx.subtract(e, Decimal(1))), ctx.divide(ctx.multiply(sat, e), nvt)


def _gp_eval(vf, vr, if_val, ir_val, gf, gr, p, ctx):
    """Gummel-Poon DC in NPN sign: ((fC, fB, fE), ((dfC/dVF, dfC/dVR), (dfB…), (dfE…))).

    ICT is written as (IF − IR)·u·r with u = 1/q1 = 1 − V_R/Vaf − V_F/Var and
    r = 2/(1 + s), s = sqrt(1 + 4·q2): no division by q1, so u ≤ 0 is not a
    singularity (SPICE's q1 = 1/u gives the same ICT there).
    """
    one, two = Decimal(1), Decimal(2)
    u, du_f, du_r = one, Decimal(0), Decimal(0)
    if p.Vaf is not None:
        u = ctx.subtract(u, ctx.divide(vr, p.Vaf))
        du_r = ctx.minus(ctx.divide(one, p.Vaf))
    if p.Var is not None:
        u = ctx.subtract(u, ctx.divide(vf, p.Var))
        du_f = ctx.minus(ctx.divide(one, p.Var))
    rr, dr_f, dr_r = one, Decimal(0), Decimal(0)
    if p.Ikf is not None or p.Ikr is not None:
        q2, dq2_f, dq2_r = Decimal(0), Decimal(0), Decimal(0)
        if p.Ikf is not None:
            q2 = ctx.add(q2, ctx.divide(if_val, p.Ikf))
            dq2_f = ctx.divide(gf, p.Ikf)
        if p.Ikr is not None:
            q2 = ctx.add(q2, ctx.divide(ir_val, p.Ikr))
            dq2_r = ctx.divide(gr, p.Ikr)
        rad = ctx.add(one, ctx.multiply(Decimal(4), q2))
        if rad <= 0:
            raise InvalidOperation("Gummel-Poon: 1 + 4·q2 <= 0")
        sq = rad.sqrt(ctx)
        rr = ctx.divide(two, ctx.add(one, sq))
        # dr/dx = −2/(1+s)² · ds/dx, ds/dx = (2/s)·dq2/dx
        k = ctx.minus(ctx.divide(Decimal(4), ctx.multiply(ctx.multiply(ctx.add(one, sq),
                                                                        ctx.add(one, sq)), sq)))
        dr_f, dr_r = ctx.multiply(k, dq2_f), ctx.multiply(k, dq2_r)
    delta = ctx.subtract(if_val, ir_val)
    ict = ctx.multiply(ctx.multiply(delta, u), rr)

    def d_ict(dd, du, dr):
        return ctx.add(ctx.add(ctx.multiply(ctx.multiply(dd, u), rr),
                               ctx.multiply(ctx.multiply(delta, du), rr)),
                       ctx.multiply(ctx.multiply(delta, u), dr))
    dict_f = d_ict(gf, du_f, dr_f)
    dict_r = d_ict(ctx.minus(gr), du_r, dr_r)
    ile, gle = _leak(p.Ise, p.Ne, vf, p, ctx)
    ilc, glc = _leak(p.Isc, p.Nc, vr, p, ctx)
    fc = ctx.subtract(ctx.subtract(ict, ctx.divide(ir_val, p.Br)), ilc)
    fb = ctx.add(ctx.add(ctx.divide(if_val, p.Bf), ile), ctx.add(ctx.divide(ir_val, p.Br), ilc))
    fe = ctx.minus(ctx.add(fc, fb))
    dfc = (dict_f, ctx.subtract(ctx.subtract(dict_r, ctx.divide(gr, p.Br)), glc))
    dfb = (ctx.add(ctx.divide(gf, p.Bf), gle), ctx.add(ctx.divide(gr, p.Br), glc))
    dfe = (ctx.minus(ctx.add(dfc[0], dfb[0])), ctx.minus(ctx.add(dfc[1], dfb[1])))
    return (fc, fb, fe), (dfc, dfb, dfe)


def bjt_injection_currents(
    vc: Decimal, vb: Decimal, ve: Decimal, p: BJTParams, ctx, trace: list | None = None
) -> tuple[Decimal, Decimal]:
    """Calculate diode injection currents (IF, IR).

    For NPN:
        V_F = VBE = VB - VE
        V_R = VBC = VB - VC
    For PNP:
        V_F = VEB = VE - VB
        V_R = VCB = VC - VB

    IF = Is * (exp(V_F / (Nf * Vt)) - 1)
    IR = Is * (exp(V_R / (Nr * Vt)) - 1)

    Returns (IF, IR). May return Decimal("Infinity") on overflow.

    E0.3: when ``trace`` is a list, ``(V_F, V_R, IF, IR)`` exactly as
    computed here is appended to it (observation only; ``None`` = inert).
    """
    if p.polarity == "NPN":
        vf = ctx.subtract(vb, ve)
        vr = ctx.subtract(vb, vc)
    else:  # PNP
        vf = ctx.subtract(ve, vb)
        vr = ctx.subtract(vc, vb)

    try:
        arg_f = ctx.divide(vf, ctx.multiply(p.Nf, p.Vt))
        if_val = ctx.multiply(p.Is, ctx.subtract(ctx.exp(arg_f), Decimal(1)))
    except (Overflow, InvalidOperation):
        if_val = Decimal("Infinity")

    try:
        arg_r = ctx.divide(vr, ctx.multiply(p.Nr, p.Vt))
        ir_val = ctx.multiply(p.Is, ctx.subtract(ctx.exp(arg_r), Decimal(1)))
    except (Overflow, InvalidOperation):
        ir_val = Decimal("Infinity")

    if trace is not None:
        trace.append((vf, vr, if_val, ir_val))
    return if_val, ir_val


def bjt_terminal_currents(
    vc: Decimal, vb: Decimal, ve: Decimal, p: BJTParams, ctx, trace: list | None = None
) -> tuple[Decimal, Decimal, Decimal]:
    """Terminal currents entering the device (IC, IB, IE).

    For NPN:
        IC = IF - IR / alphaR
        IB = IF / Bf + IR / Br
        IE = -IF / alphaF + IR
    For PNP:
        IC = -IF + IR / alphaR
        IB = -IF / Bf - IR / Br
        IE = IF / alphaF - IR

    In all cases: IC + IB + IE == 0 identically.
    Returns (IC, IB, IE). If any term overflows, entries are Decimal('Infinity').
    """
    if_val, ir_val = bjt_injection_currents(vc, vb, ve, p, ctx, trace)
    if not (if_val.is_finite() and ir_val.is_finite()):
        inf = Decimal("Infinity")
        return inf, inf, inf

    if p.gummel_poon:
        try:
            vf, vr = _junction_voltages(vc, vb, ve, p, ctx)
            gf, gr = bjt_conductances(vc, vb, ve, p, ctx)
            (fc, fb, fe), _d = _gp_eval(vf, vr, if_val, ir_val, gf, gr, p, ctx)
            if p.polarity == "NPN":
                return fc, fb, fe
            return ctx.minus(fc), ctx.minus(fb), ctx.minus(fe)
        except (Overflow, InvalidOperation):
            inf = Decimal("Infinity")
            return inf, inf, inf

    try:
        if p.polarity == "NPN":
            # IC = IF - IR / alphaR
            ic = ctx.subtract(if_val, ctx.divide(ir_val, p.alphaR))
            # IB = IF / Bf + IR / Br
            ib = ctx.add(ctx.divide(if_val, p.Bf), ctx.divide(ir_val, p.Br))
            # IE = -IF / alphaF + IR
            ie = ctx.add(ctx.minus(ctx.divide(if_val, p.alphaF)), ir_val)
        else:  # PNP
            # IC = -IF + IR / alphaR
            ic = ctx.add(ctx.minus(if_val), ctx.divide(ir_val, p.alphaR))
            # IB = -IF / Bf - IR / Br
            ib = ctx.subtract(ctx.minus(ctx.divide(if_val, p.Bf)), ctx.divide(ir_val, p.Br))
            # IE = IF / alphaF - IR
            ie = ctx.subtract(ctx.divide(if_val, p.alphaF), ir_val)
        return ic, ib, ie
    except (Overflow, InvalidOperation):
        inf = Decimal("Infinity")
        return inf, inf, inf


def bjt_conductances(
    vc: Decimal, vb: Decimal, ve: Decimal, p: BJTParams, ctx, trace: list | None = None
) -> tuple[Decimal, Decimal]:
    """Small-signal junction conductances (gF, gR).

    gF = d(IF) / d(V_F) = Is / (Nf * Vt) * exp(V_F / (Nf * Vt))
    gR = d(IR) / d(V_R) = Is / (Nr * Vt) * exp(V_R / (Nr * Vt))
    """
    if p.polarity == "NPN":
        vf = ctx.subtract(vb, ve)
        vr = ctx.subtract(vb, vc)
    else:  # PNP
        vf = ctx.subtract(ve, vb)
        vr = ctx.subtract(vc, vb)

    try:
        arg_f = ctx.divide(vf, ctx.multiply(p.Nf, p.Vt))
        gf = ctx.multiply(ctx.divide(p.Is, ctx.multiply(p.Nf, p.Vt)), ctx.exp(arg_f))
    except (Overflow, InvalidOperation):
        gf = Decimal("Infinity")

    try:
        arg_r = ctx.divide(vr, ctx.multiply(p.Nr, p.Vt))
        gr = ctx.multiply(ctx.divide(p.Is, ctx.multiply(p.Nr, p.Vt)), ctx.exp(arg_r))
    except (Overflow, InvalidOperation):
        gr = Decimal("Infinity")

    if trace is not None:  # E0.3 observation of (V_F, V_R, gF, gR); None = inert
        trace.append((vf, vr, gf, gr))
    return gf, gr


def bjt_jacobian(
    vc: Decimal, vb: Decimal, ve: Decimal, p: BJTParams, ctx, trace: list | None = None
) -> tuple[tuple[Decimal, Decimal, Decimal], ...] | None:
    """Analytic 3x3 Jacobian matrix for terminal currents [IC, IB, IE] w.r.t. [VC, VB, VE].

    Order:
        Row 0: dIC/dVC, dIC/dVB, dIC/dVE
        Row 1: dIB/dVC, dIB/dVB, dIB/dVE
        Row 2: dIE/dVC, dIE/dVB, dIE/dVE

    Algebraically identical for NPN and PNP when expressed in terms of (gF, gR):
        [ +gR / alphaR,   gF - gR / alphaR,    -gF          ]
        [ -gR / Br,        gF / Bf + gR / Br,   -gF / Bf     ]
        [ -gR,             -gF / alphaF + gR,   +gF / alphaF ]

    Returns 3x3 tuple of Decimals, or None if any term is non-finite.
    """
    gf, gr = bjt_conductances(vc, vb, ve, p, ctx, trace)
    if not (gf.is_finite() and gr.is_finite()):
        return None
    if p.gummel_poon:
        return _gp_jacobian(vc, vb, ve, gf, gr, p, ctx)

    try:
        # Row 0: dIC
        j00 = ctx.divide(gr, p.alphaR)
        j01 = ctx.subtract(gf, ctx.divide(gr, p.alphaR))
        j02 = ctx.minus(gf)

        # Row 1: dIB
        j10 = ctx.minus(ctx.divide(gr, p.Br))
        j11 = ctx.add(ctx.divide(gf, p.Bf), ctx.divide(gr, p.Br))
        j12 = ctx.minus(ctx.divide(gf, p.Bf))

        # Row 2: dIE
        j20 = ctx.minus(gr)
        j21 = ctx.add(ctx.minus(ctx.divide(gf, p.alphaF)), gr)
        j22 = ctx.divide(gf, p.alphaF)

        for row in ((j00, j01, j02), (j10, j11, j12), (j20, j21, j22)):
            for val in row:
                if not val.is_finite():
                    return None

        return (
            (j00, j01, j02),
            (j10, j11, j12),
            (j20, j21, j22),
        )
    except (Overflow, InvalidOperation):
        return None


def _gp_jacobian(vc, vb, ve, gf, gr, p, ctx):
    """Gummel-Poon Jacobian. For a current f(V_F, V_R) (NPN sign) the row over
    [VC, VB, VE] is [-df/dV_R, df/dV_F + df/dV_R, -df/dV_F]; the PNP has both
    the currents and (V_F, V_R) negated, so the same row results."""
    if_val, ir_val = bjt_injection_currents(vc, vb, ve, p, ctx)
    if not (if_val.is_finite() and ir_val.is_finite()):
        return None
    try:
        vf, vr = _junction_voltages(vc, vb, ve, p, ctx)
        _f, parts = _gp_eval(vf, vr, if_val, ir_val, gf, gr, p, ctx)
        rows = tuple((ctx.minus(dr), ctx.add(df, dr), ctx.minus(df)) for df, dr in parts)
        for row in rows:
            for val in row:
                if not val.is_finite():
                    return None
        return rows
    except (Overflow, InvalidOperation):
        return None


def bjt_companion(
    vc: Decimal, vb: Decimal, ve: Decimal, p: BJTParams, ctx
) -> tuple[
    tuple[Decimal, Decimal, Decimal],
    tuple[tuple[Decimal, Decimal, Decimal], ...] | None,
    tuple[Decimal, Decimal, Decimal] | None,
]:
    """Linearized companion model at operating point (vc, vb, ve).

    I_k^(k+1) ~= sum_m (J_km * V_m^(k+1)) + I_k,eq
    where I_k,eq = I_k^(k) - sum_m (J_km * V_m^(k)).

    Returns:
        (IC, IB, IE), J_3x3, (IC_eq, IB_eq, IE_eq)
    Any entry can be non-finite on overflow.
    """
    currents = bjt_terminal_currents(vc, vb, ve, p, ctx)
    jac = bjt_jacobian(vc, vb, ve, p, ctx)
    if not (all(i.is_finite() for i in currents) and jac is not None):
        return currents, None, None

    ic, ib, ie = currents
    v_vec = (vc, vb, ve)
    eq_list: list[Decimal] = []
    try:
        for row, i_curr in zip(jac, (ic, ib, ie)):
            linear_sum = Decimal(0)
            for j_val, v_val in zip(row, v_vec):
                linear_sum = ctx.add(linear_sum, ctx.multiply(j_val, v_val))
            eq_list.append(ctx.subtract(i_curr, linear_sum))
        return currents, jac, (eq_list[0], eq_list[1], eq_list[2])
    except (Overflow, InvalidOperation):
        return currents, jac, None


# ---------------------------------------------------------------------------
# Modulated base resistance (2026-12-11): ngspice RBM / IRB
# ---------------------------------------------------------------------------

#: constants of ngspice's IRB formula (bjtload.c), dimensionless
_IRB_A = Decimal("14.59025")
_IRB_B = Decimal("2.4317")
_IRB_XMIN = Decimal("1e-9")


def bjt_charges(vc, vb, ve, p: BJTParams, ctx):
    """((Qbe, Qbc), (Cbe, Cbc, Cross)) in forward (NPN) sign, or None.

    Depletion charges of both junctions plus diffusion charges. With
    `Xtf` given (and Vf > 0) the forward diffusion charge carries ngspice's
    XTF/VTF/ITF bias dependence (bjtload.c line652: argtf/arg2/arg3 with
    ovtf = 1/(1.44·Vtf)). The 1/qb factor of the same code applies with or
    without Xtf (until 2026-12-26 it was only applied with it: with Tf and Ikf
    the capacitance came out up to 4 times ngspice's), and `Cross` is
    dQbe/dV_R (the transcapacitance term of the same code, geqcb).
    Only meaningful when `p.con_cargas`."""
    zero = Decimal(0)
    if not p.con_cargas:
        return (zero, zero), (zero, zero, zero)
    try:
        vf, vr = _junction_voltages(vc, vb, ve, p, ctx)
        if_val, ir_val = bjt_injection_currents(vc, vb, ve, p, ctx)
        gf, gr = bjt_conductances(vc, vb, ve, p, ctx)
        if not all(v.is_finite() for v in (if_val, ir_val, gf, gr)):
            return None
        fc = p.Fc if p.Fc is not None else Decimal("0.5")
        qje, cje = (depletion_charge(vf, p.Cje, p.Vje, p.Mje, fc, ctx)
                    if p.Cje is not None else (zero, zero))
        qjc, cjc = (depletion_charge(vr, p.Cjc, p.Vjc, p.Mjc, fc, ctx)
                    if p.Cjc is not None else (zero, zero))
        cross = zero
        if p.Tf is not None:
            if (p.Xtf is not None or p.carga_de_base) and vf > 0:
                w, dw_f, dw_r = _inverse_qb(vf, vr, if_val, ir_val, gf, gr, p, ctx)
                ovtf = (ctx.divide(Decimal(1),
                                   ctx.multiply(Decimal("1.44"), p.Vtf))
                        if p.Vtf is not None else zero)
                argtf = p.Xtf if p.Xtf is not None else zero
                if ovtf != 0:
                    argtf = ctx.multiply(argtf, ctx.exp(ctx.multiply(vr, ovtf)))
                arg2 = argtf
                if p.Itf is not None:
                    _den = ctx.add(if_val, p.Itf)
                    _temp = ctx.divide(if_val, _den) if _den != 0 else zero
                    argtf = ctx.multiply(argtf, ctx.multiply(_temp, _temp))
                    arg2 = ctx.multiply(argtf, ctx.subtract(Decimal(3),
                                                            ctx.add(_temp, _temp)))
                arg3 = ctx.multiply(ctx.multiply(if_val, argtf), ovtf)
                _uno_arg = ctx.add(Decimal(1), argtf)
                qdiff = ctx.multiply(p.Tf, ctx.multiply(
                    ctx.multiply(if_val, _uno_arg), w))
                cdiff = ctx.multiply(p.Tf, ctx.add(
                    ctx.multiply(ctx.multiply(gf, ctx.add(Decimal(1), arg2)), w),
                    ctx.multiply(ctx.multiply(if_val, _uno_arg), dw_f)))
                cross = ctx.multiply(p.Tf, ctx.add(
                    ctx.multiply(arg3, w),
                    ctx.multiply(ctx.multiply(if_val, _uno_arg), dw_r)))
            else:
                qdiff = ctx.multiply(p.Tf, if_val)
                cdiff = ctx.multiply(p.Tf, gf)
            qbe = ctx.add(qje, qdiff)
            cbe = ctx.add(cje, cdiff)
        else:
            qbe = qje
            cbe = cje
        qbc = ctx.add(qjc, ctx.multiply(p.Tr, ir_val)) if p.Tr is not None else qjc
        cbc = ctx.add(cjc, ctx.multiply(p.Tr, gr)) if p.Tr is not None else cjc
        if not all(v.is_finite() for v in (qbe, qbc, cbe, cbc, cross)):
            return None
        return (qbe, qbc), (cbe, cbc, cross)
    except (Overflow, InvalidOperation):
        return None


def base_resistor(circuit, comp: Component) -> tuple[Component, str, Decimal]:
    """The series base resistor of a BJT with ``Rbm``: ``(R, external net, Rb in ohm)``.

    The BJT's pin "B" is the internal base. Raises ``InvalidCircuitError``
    unless exactly two pins touch that net, the BJT's "B" and one side of a
    resistor ``R`` whose other side is another net, with a finite value > 0.
    Without that structure the modulation has no resistor to act on: fail closed.
    """
    nb = comp.pins["B"]
    if nb in (comp.pins["C"], comp.pins["E"]):
        raise InvalidCircuitError(
            f"{comp.ref}: modulated base resistance needs an internal base net of its own")
    touching = [(c, pin) for c in circuit.components for pin, net in c.pins.items()
                if net == nb and not (c is comp and pin == "B")]
    if len(touching) != 1 or touching[0][0].type.upper() != "R":
        raise InvalidCircuitError(
            f"{comp.ref}: modulated base resistance (Rbm) needs exactly one resistor R "
            f"between the internal base net {nb!r} and the external base, and nothing "
            f"else on {nb!r}; found {sorted(c.ref + ':' + pin for c, pin in touching)}")
    r, pin = touching[0]
    other = r.pins["2" if pin == "1" else "1"]
    if other == nb:
        raise InvalidCircuitError(f"{comp.ref}: base resistor {r.ref} is shorted on {nb!r}")
    val = r.value
    if not isinstance(val, Quantity) or val.dimension != RESISTANCE \
            or not val.to_base().is_finite() or val.to_base() <= 0:
        raise InvalidCircuitError(f"{comp.ref}: base resistor {r.ref} needs a finite value > 0")
    return r, other, val.to_base()


def _inverse_qb(vf, vr, if_val, ir_val, gf, gr, p, ctx):
    """(1/qb, ∂/∂V_F, ∂/∂V_R) in NPN sign: 1/qb = u·r with u = 1 − V_R/Vaf − V_F/Var and
    r = 2/(1 + sqrt(1 + 4·q2)), the same factors as `_gp_eval` (1 for Ebers-Moll)."""
    one, two = Decimal(1), Decimal(2)
    u, du_f, du_r = one, Decimal(0), Decimal(0)
    if p.Vaf is not None:
        u = ctx.subtract(u, ctx.divide(vr, p.Vaf))
        du_r = ctx.minus(ctx.divide(one, p.Vaf))
    if p.Var is not None:
        u = ctx.subtract(u, ctx.divide(vf, p.Var))
        du_f = ctx.minus(ctx.divide(one, p.Var))
    rr, dr_f, dr_r = one, Decimal(0), Decimal(0)
    if p.Ikf is not None or p.Ikr is not None:
        q2, dq2_f, dq2_r = Decimal(0), Decimal(0), Decimal(0)
        if p.Ikf is not None:
            q2 = ctx.add(q2, ctx.divide(if_val, p.Ikf))
            dq2_f = ctx.divide(gf, p.Ikf)
        if p.Ikr is not None:
            q2 = ctx.add(q2, ctx.divide(ir_val, p.Ikr))
            dq2_r = ctx.divide(gr, p.Ikr)
        rad = ctx.add(one, ctx.multiply(Decimal(4), q2))
        if rad <= 0:
            raise InvalidOperation("Gummel-Poon: 1 + 4·q2 <= 0")
        sq = rad.sqrt(ctx)
        rr = ctx.divide(two, ctx.add(one, sq))
        k = ctx.minus(ctx.divide(Decimal(4), ctx.multiply(ctx.multiply(ctx.add(one, sq),
                                                                        ctx.add(one, sq)), sq)))
        dr_f, dr_r = ctx.multiply(k, dq2_f), ctx.multiply(k, dq2_r)
    w = ctx.multiply(u, rr)
    return (w, ctx.add(ctx.multiply(du_f, rr), ctx.multiply(u, dr_f)),
            ctx.add(ctx.multiply(du_r, rr), ctx.multiply(u, dr_r)))


def _irb_factor(x, ctx):
    """(f, df/dx) of f(x) = (tan z − z)/(z·tan²z), z(x) of ngspice's IRB formula (x > 0)."""
    from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin
    one, two = Decimal(1), Decimal(2)
    sx = x.sqrt(ctx)
    s = ctx.add(one, ctx.multiply(_IRB_A, x)).sqrt(ctx)
    z = ctx.divide(ctx.subtract(s, one), ctx.multiply(_IRB_B, sx))
    t = ctx.divide(decimal_sin(z, ctx), decimal_cos(z, ctx))
    t2 = ctx.multiply(t, t)
    f = ctx.divide(ctx.subtract(t, z), ctx.multiply(z, t2))
    # f'(z) = [z·t⁴ − (t − z)·(t² + 2·z·t·(1 + t²))] / (z²·t⁴)
    num = ctx.subtract(ctx.multiply(z, ctx.multiply(t2, t2)),
                       ctx.multiply(ctx.subtract(t, z),
                                    ctx.add(t2, ctx.multiply(ctx.multiply(two, ctx.multiply(z, t)),
                                                             ctx.add(one, t2)))))
    df_dz = ctx.divide(num, ctx.multiply(ctx.multiply(z, z), ctx.multiply(t2, t2)))
    # z'(x) = [A·sqrt(x)/(2·s) − (s − 1)/(2·sqrt(x))] / (B·x)
    dz_dx = ctx.divide(ctx.subtract(ctx.divide(ctx.multiply(_IRB_A, sx), ctx.multiply(two, s)),
                                    ctx.divide(ctx.subtract(s, one), ctx.multiply(two, sx))),
                       ctx.multiply(_IRB_B, x))
    return f, ctx.multiply(df_dz, dz_dx)


def bjt_rbb(vc: Decimal, vb: Decimal, ve: Decimal, p: BJTParams, rb: Decimal, ctx
            ) -> tuple[Decimal, tuple[Decimal, Decimal, Decimal]]:
    """Modulated base resistance ``rbb`` and its gradient over [VC, VB, VE] (VB internal).

    ``rb`` is the series resistor's value (ngspice's RB). See the module
    docstring for the two forms. Raises ``InvalidOperation`` when the
    evaluation is non-finite or rbb <= 0 (callers treat it as a failed
    evaluation, never as a result).
    """
    if p.Rbm is None:
        raise InvalidOperation("bjt_rbb needs Rbm")
    span = ctx.subtract(rb, p.Rbm)
    zero = Decimal(0)
    if p.Irb is not None:
        _ic, ib, _ie = bjt_terminal_currents(vc, vb, ve, p, ctx)
        jac = bjt_jacobian(vc, vb, ve, p, ctx)
        if jac is None or not ib.is_finite():
            raise InvalidOperation("BJT evaluation non-finite")
        sign = Decimal(1) if p.polarity == "NPN" else Decimal(-1)
        x = ctx.divide(ctx.multiply(sign, ib), p.Irb)
        if x < _IRB_XMIN:                    # ngspice: MAX(cb/xjrb, 1e-9), flat there
            f, _df = _irb_factor(_IRB_XMIN, ctx)
            grad = (zero, zero, zero)
        else:
            f, df = _irb_factor(x, ctx)
            k = ctx.divide(ctx.multiply(ctx.multiply(Decimal(3), span), df), p.Irb)
            grad = tuple(ctx.multiply(k, ctx.multiply(sign, jac[1][j])) for j in range(3))
        rbb = ctx.add(p.Rbm, ctx.multiply(ctx.multiply(Decimal(3), span), f))
    else:
        if_val, ir_val = bjt_injection_currents(vc, vb, ve, p, ctx)
        gf, gr = bjt_conductances(vc, vb, ve, p, ctx)
        if not all(v.is_finite() for v in (if_val, ir_val, gf, gr)):
            raise InvalidOperation("BJT evaluation non-finite")
        vf, vr = _junction_voltages(vc, vb, ve, p, ctx)
        w, dw_f, dw_r = _inverse_qb(vf, vr, if_val, ir_val, gf, gr, p, ctx)
        rbb = ctx.add(p.Rbm, ctx.multiply(span, w))
        d_f, d_r = ctx.multiply(span, dw_f), ctx.multiply(span, dw_r)
        if p.polarity == "NPN":    # V_F = VB − VE, V_R = VB − VC
            grad = (ctx.minus(d_r), ctx.add(d_f, d_r), ctx.minus(d_f))
        else:                      # V_F = VE − VB, V_R = VC − VB
            grad = (d_r, ctx.minus(ctx.add(d_f, d_r)), d_f)
    if not (rbb.is_finite() and all(g.is_finite() for g in grad)) or rbb <= 0:
        raise InvalidOperation(f"modulated base resistance non-finite or <= 0 ({rbb})")
    return rbb, grad
