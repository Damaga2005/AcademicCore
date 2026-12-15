"""JFET square-law model (N-channel and P-channel) for F8-K.

Transistor element: J with pins ("D", "G", "S") (drain, gate, source).

Model parameters (via ``Component.parameters``, all required, no defaults):
    - polarity: "NCHAN" | "PCHAN" (string)
    - Idss: zero-gate saturation current (Quantity in amperes, > 0)
    - Vp: pinch-off voltage magnitude (Quantity in volts, > 0)
    - Lambda: channel-length modulation (Quantity in 1/V, >= 0;
      ``Lambda = 0`` honestly disables it)

Physics (per DESIGN §6.2). With s = +1 (NCHAN) / -1 (PCHAN):

    VGS = s*(VG - VS),  VDS = s*(VD - VS)

    cutoff:     VGS <= -Vp              -> ID = 0
    triode:     VGS > -Vp, VDS < VGS+Vp -> ID = Idss*(2*(1+VGS/Vp)*(VDS/Vp) - (VDS/Vp)^2)*(1 + Lambda*VDS)
    saturation: VGS > -Vp, VDS >= VGS+Vp-> ID = Idss*(1 + VGS/Vp)^2*(1 + Lambda*VDS)

OPTIONAL (2026-12-10), together: ``B`` (doping-tail parameter, dimensionless,
> 0) and ``Pb`` (gate junction potential, V, > 0): the SPICE/ngspice "Sydney"
JFET. With beta = Idss/Vp^2, vgst = VGS + Vp, F = (1 - B)/(Pb + Vp):

    saturation: ID = beta*vgst^2*(B + F*vgst)*(1 + Lambda*VDS)
    triode:     ID = beta*VDS*(VDS*(F*VDS - B) + vgst*(2B + 3F*(vgst - VDS)))*(1 + Lambda*VDS)

B = 1 is the square law above.

Inverse mode (VDS < 0), for both laws, as ngspice: drain and source swap
roles, ID = -f(VGD, -VDS) with VGD = VGS - VDS. 2026-12-10: before, the square
law was evaluated with VDS < 0 directly, which disagreed with ngspice when
Lambda != 0 and in inverse saturation (regression:
tests/test_circuits_spice_jfet_sydney.py, INVERSOS).

OPTIONAL (2026-12-10), together: ``Is`` (A, > 0), ``N`` (> 0), ``Vt`` (V, > 0):
the gate-source and gate-drain junctions, ``Is*(exp(V/(N*Vt)) - 1)`` each
(``_gate_diodes``), as in ngspice without its GMIN and its cubic reverse tail.

``ID`` is the signed terminal current entering the drain. Without ``Is`` the
gate draws no DC current. The region predicate keeps the model C0-continuous at the
cutoff boundary (near ``VGS = -Vp`` any macroscopic ``VDS > 0`` falls in
saturation, where ``ID -> 0``). ``VDS < 0``: inverse mode above.

No ``exp`` is used: the only non-finite hazards are Decimal overflow on
extreme products (standard ``Infinity`` / ``None`` contract, never clipped).
All calculations use ``decimal.Decimal`` under explicit contexts. Float is
strictly forbidden.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, Overflow

from academic_core.domain.circuits.circuit import Component
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.units import (
    CAPACITANCE,
    CURRENT,
    VOLTAGE,
    Quantity,
)

PARAM_POLARITY = "polarity"
PARAM_IDSS = "Idss"
PARAM_VP = "Vp"
PARAM_LAMBDA = "Lambda"
PARAM_B = "B"
PARAM_PB = "Pb"
PARAM_IS = "Is"
PARAM_N = "N"
PARAM_VT = "Vt"
PARAM_CGS = "Cgs"
PARAM_CGD = "Cgd"
PARAM_FC = "Fc"
SYDNEY_PARAMS = frozenset({PARAM_B, PARAM_PB})
GATE_PARAMS = frozenset({PARAM_IS, PARAM_N, PARAM_VT})
CHARGE_PARAMS_J = frozenset({PARAM_CGS, PARAM_CGD, PARAM_FC})

REQUIRED_PARAMS = frozenset({
    PARAM_POLARITY,
    PARAM_IDSS,
    PARAM_VP,
    PARAM_LAMBDA,
})

# Lambda: 1 / V (integer SI exponents).
LAMBDA_DIM = (-1, -2, 3, 1, 0, 0, 0)

REGION_CUTOFF = "cutoff"
REGION_TRIODE = "triode"
REGION_SATURATION = "saturation"


@dataclass(frozen=True)
class JFETParams:
    """Validated JFET square-law parameters as base-unit Decimal values."""

    polarity: str  # "NCHAN" | "PCHAN"
    Idss: Decimal  # A, > 0
    Vp: Decimal    # V, > 0 (magnitude)
    Lambda: Decimal  # 1/V, >= 0
    B: Decimal | None = None   # Sydney doping-tail parameter (> 0), with Pb
    Pb: Decimal | None = None  # gate junction potential (V, > 0), with B
    Is: Decimal | None = None  # gate junction saturation current (A, > 0), with N, Vt
    N: Decimal | None = None   # gate junction emission coefficient (> 0)
    Vt: Decimal | None = None  # thermal voltage of the gate junctions (V, > 0)
    Cgs: Decimal | None = None  # farad, > 0 (gate-source depletion cap, with Pb)
    Cgd: Decimal | None = None  # farad, > 0 (gate-drain depletion cap, with Pb)
    Fc: Decimal | None = None   # dimensionless, in [0, 1); None = 0.5 (ngspice)


def _sign(polarity: str) -> Decimal:
    return Decimal(1) if polarity == "NCHAN" else Decimal(-1)


def extract_jfet_params(comp: Component) -> JFETParams:
    """Validate and extract JFET parameters from a J component.

    Raises ``InvalidCircuitError`` for: wrong type, non-None value,
    missing/unexpected parameters, non-Quantity values (except polarity),
    wrong dimensions, non-finite values, out-of-domain values, or a
    polarity other than NCHAN/PCHAN. Never invents defaults.
    """
    if comp.type.upper() != "J":
        raise InvalidCircuitError(
            f"{comp.ref}: extract_jfet_params requires a J component, "
            f"got {comp.type!r}")
    if comp.value is not None:
        raise InvalidCircuitError(
            f"{comp.ref}: JFET component takes no value (must be None), "
            f"got {comp.value.format()}")

    params = dict(comp.parameters or {})
    opcionales = set(params) - REQUIRED_PARAMS
    grupos_ok = all(opcionales & g in (set(), set(g)) for g in (GATE_PARAMS,))
    if PARAM_B in opcionales and PARAM_PB not in opcionales:
        grupos_ok = False
    if (opcionales & CHARGE_PARAMS_J) and PARAM_PB not in params:
        raise InvalidCircuitError(
            f"{comp.ref}: JFET parameters Cgs/Cgd/Fc need 'Pb' (junction potential)")
    if PARAM_FC in opcionales and not ({PARAM_CGS, PARAM_CGD} & opcionales):
        raise InvalidCircuitError(
            f"{comp.ref}: JFET parameter 'Fc' needs 'Cgs' or 'Cgd'")
    if (not REQUIRED_PARAMS <= set(params) or not grupos_ok
            or not opcionales <= SYDNEY_PARAMS | GATE_PARAMS | CHARGE_PARAMS_J):
        raise InvalidCircuitError(
            f"{comp.ref}: JFET needs exactly parameters "
            f"{sorted(REQUIRED_PARAMS)} (plus optional B and Pb together, Is, N, Vt "
            f"together, and Cgs/Cgd/Fc charges with Pb), got {sorted(params)}")

    raw_pol = params[PARAM_POLARITY]
    if not isinstance(raw_pol, str) or raw_pol.upper() not in ("NCHAN", "PCHAN"):
        raise InvalidCircuitError(
            f"{comp.ref}: polarity must be 'NCHAN' or 'PCHAN', "
            f"got {raw_pol!r}")
    polarity = raw_pol.upper()

    expected_dims = {
        PARAM_IDSS: CURRENT,
        PARAM_VP: VOLTAGE,
        PARAM_LAMBDA: LAMBDA_DIM,
    }
    strict = {PARAM_IDSS: True, PARAM_VP: True, PARAM_LAMBDA: False}
    from academic_core.domain.circuits.units import DIMENSIONLESS
    if PARAM_B in opcionales:
        expected_dims.update({PARAM_B: DIMENSIONLESS, PARAM_PB: VOLTAGE})
        strict.update({PARAM_B: True, PARAM_PB: True})
    if PARAM_IS in opcionales:
        expected_dims.update({PARAM_IS: CURRENT, PARAM_N: DIMENSIONLESS, PARAM_VT: VOLTAGE})
        strict.update({PARAM_IS: True, PARAM_N: True, PARAM_VT: True})
    if PARAM_PB in opcionales:
        expected_dims.setdefault(PARAM_PB, VOLTAGE)
        strict.setdefault(PARAM_PB, True)
    if opcionales & CHARGE_PARAMS_J:
        expected_dims.update({PARAM_CGS: CAPACITANCE, PARAM_CGD: CAPACITANCE,
                              PARAM_FC: DIMENSIONLESS})
        strict.update({PARAM_CGS: True, PARAM_CGD: True, PARAM_FC: False})
    if PARAM_FC in opcionales:
        pass  # Fc se valida tras el bucle (0 <= Fc < 1)
    expected_dims = {k: v for k, v in expected_dims.items() if k in params}
    base: dict[str, Decimal] = {}
    for key, dim in expected_dims.items():
        raw = params[key]
        if not isinstance(raw, Quantity):
            raise InvalidCircuitError(
                f"{comp.ref}: JFET parameter {key!r} must be a Quantity, "
                f"got {type(raw).__name__}")
        if raw.dimension != dim:
            raise InvalidCircuitError(
                f"{comp.ref}: JFET parameter {key!r} has wrong dimension "
                f"(got {raw.format()}, need dimension {dim})")
        val = raw.to_base()
        if not val.is_finite():
            raise InvalidCircuitError(
                f"{comp.ref}: JFET parameter {key!r} is non-finite "
                f"({raw.format()})")
        if strict[key] and val <= 0:
            raise InvalidCircuitError(
                f"{comp.ref}: JFET parameter {key!r} must be > 0, "
                f"got {raw.format()}")
        if not strict[key] and val < 0:
            raise InvalidCircuitError(
                f"{comp.ref}: JFET parameter {key!r} must be >= 0, "
                f"got {raw.format()}")
        base[key] = val

    if PARAM_FC in base and not base[PARAM_FC] < 1:
        raise InvalidCircuitError(
            f"{comp.ref}: JFET parameter 'Fc' must be < 1, got {base[PARAM_FC]}")
    return JFETParams(
        polarity=polarity,
        Idss=base[PARAM_IDSS],
        Vp=base[PARAM_VP],
        Lambda=base[PARAM_LAMBDA],
        B=base.get(PARAM_B),
        Pb=base.get(PARAM_PB),
        Is=base.get(PARAM_IS),
        N=base.get(PARAM_N),
        Vt=base.get(PARAM_VT),
        Cgs=base.get(PARAM_CGS),
        Cgd=base.get(PARAM_CGD),
        Fc=base.get(PARAM_FC),
    )


def jfet_charges(vd, vg, vs, p: JFETParams, ctx):
    """((Qgs, Qgd), (Cgs, Cgd)) deplexion en signo forward, o None.

    Cargas de las uniones de puerta (jfetload.c): deplexion con el
    exponente fijo 1/2 de ngspice (la formula general de
    `diode.depletion_charge` con M=1/2 coincide termino a termino).
    Solo con Cgs/Cgd dados (Pb requerido por el extractor)."""


    if not (p.Cgs is not None or p.Cgd is not None):
        return (Decimal(0), Decimal(0)), (Decimal(0), Decimal(0))
    from academic_core.domain.circuits.mna.diode import depletion_charge

    s = _sign(p.polarity)
    fc = p.Fc if p.Fc is not None else Decimal("0.5")
    try:
        vgs_n = ctx.multiply(s, ctx.subtract(vg, vs))
        vgd_n = ctx.multiply(s, ctx.subtract(vg, vd))
        qgs, cgs = (depletion_charge(vgs_n, p.Cgs, p.Pb, Decimal("0.5"), fc, ctx)
                    if p.Cgs is not None else (Decimal(0), Decimal(0)))
        qgd, cgd = (depletion_charge(vgd_n, p.Cgd, p.Pb, Decimal("0.5"), fc, ctx)
                    if p.Cgd is not None else (Decimal(0), Decimal(0)))
        vals = (qgs, qgd, cgs, cgd)
        if not all(v.is_finite() for v in vals):
            return None
        return (qgs, qgd), (cgs, cgd)
    except (Overflow, InvalidOperation):
        return None


def _gate_diodes(vd, vg, vs, p: JFETParams, ctx):
    """(igs, igd, ggs, ggd) of the gate junctions, polarity-signed (2026-12-10).

    igs = Is*(exp(VGS/(N*Vt)) - 1) with VGS = s*(VG - VS), likewise igd with
    VGD; ggs, ggd are their derivatives. Zero when Is is absent. ngspice adds
    GMIN across each junction and a cubic reverse tail below -3*N*Vt (bounded
    by Is); neither is modelled here.
    """
    z = Decimal(0)
    if p.Is is None:
        return z, z, z, z
    s = _sign(p.polarity)
    nvt = ctx.multiply(p.N, p.Vt)
    out = []
    for v in (ctx.multiply(s, ctx.subtract(vg, vs)), ctx.multiply(s, ctx.subtract(vg, vd))):
        e = ctx.exp(ctx.divide(v, nvt))
        out.append((ctx.multiply(p.Is, ctx.subtract(e, Decimal(1))),
                    ctx.divide(ctx.multiply(p.Is, e), nvt)))
    (igs, ggs), (igd, ggd) = out
    return igs, igd, ggs, ggd


def jfet_operating_point(
    vd: Decimal, vg: Decimal, vs: Decimal,
    p: JFETParams, ctx, trace: list | None = None,
) -> tuple[str, Decimal, Decimal, Decimal] | None:
    """Region, unsigned channel current and small-signal pair at a bias point.

    Returns ``(region, IDM, gm_mag, gds_mag)`` with ``gm_mag = dIDM/dVGS``
    and ``gds_mag = dIDM/dVDS``. ``None`` if any term is non-finite.

    E0.4: when ``trace`` is a list, ``(VGS, VDS, result)`` exactly as
    computed here is appended to it (observation only; ``None`` = inert).
    """
    op = _jfet_operating_point(vd, vg, vs, p, ctx)
    if op is not None and trace is not None:
        trace.append(op)
    return None if op is None else op[2]


def _sydney(vgs, vds, p: JFETParams, ctx):
    """(region, id, dID/dVGS, dID/dVDS) of the Sydney JFET for VDS >= 0 (magnitudes)."""
    vgst = ctx.add(vgs, p.Vp)
    if vgst <= 0:
        z = Decimal(0)
        return REGION_CUTOFF, z, z, z
    beta = ctx.divide(p.Idss, ctx.multiply(p.Vp, p.Vp))
    f = ctx.divide(ctx.subtract(Decimal(1), p.B), ctx.add(p.Pb, p.Vp))
    grow = ctx.add(Decimal(1), ctx.multiply(p.Lambda, vds))
    two, three = Decimal(2), Decimal(3)
    if vds < vgst:
        apart = ctx.add(ctx.multiply(two, p.B), ctx.multiply(ctx.multiply(three, f), ctx.subtract(vgst, vds)))
        core = ctx.multiply(vds, ctx.add(ctx.multiply(vds, ctx.subtract(ctx.multiply(f, vds), p.B)),
                                         ctx.multiply(vgst, apart)))
        dg = ctx.multiply(vds, ctx.add(apart, ctx.multiply(ctx.multiply(three, f), vgst)))
        dd = ctx.multiply(ctx.subtract(vgst, vds), apart)
        region = REGION_TRIODE
    else:
        core = ctx.multiply(ctx.multiply(vgst, vgst), ctx.add(p.B, ctx.multiply(f, vgst)))
        dg = ctx.multiply(vgst, ctx.add(ctx.multiply(two, p.B), ctx.multiply(ctx.multiply(three, f), vgst)))
        dd = Decimal(0)
        region = REGION_SATURATION
    idm = ctx.multiply(ctx.multiply(beta, core), grow)
    gm = ctx.multiply(ctx.multiply(beta, dg), grow)
    gds = ctx.add(ctx.multiply(ctx.multiply(beta, dd), grow), ctx.multiply(ctx.multiply(beta, core), p.Lambda))
    return region, idm, gm, gds


def _square_law(vgs, vds, p: JFETParams, ctx):
    """(region, id, dID/dVGS, dID/dVDS) of the square law for VDS >= 0 (magnitudes)."""
    neg_vp = ctx.minus(p.Vp)
    if vgs <= neg_vp:
        zero = Decimal(0)
        return (REGION_CUTOFF, zero, zero, zero)
    a = ctx.add(Decimal(1), ctx.divide(vgs, p.Vp))
    grow = ctx.add(Decimal(1), ctx.multiply(p.Lambda, vds))
    edge = ctx.add(vgs, p.Vp)
    if vds < edge:
        b = ctx.divide(vds, p.Vp)
        core = ctx.subtract(
            ctx.multiply(ctx.multiply(Decimal(2), a), b),
            ctx.multiply(b, b))
        idm = ctx.multiply(ctx.multiply(p.Idss, core), grow)
        gm_m = ctx.multiply(
            ctx.multiply(p.Idss, ctx.divide(
                ctx.multiply(Decimal(2), b), p.Vp)), grow)
        # d/dVDS of Idss*(2*a*b - b^2)*grow with a VDS-independent:
        # Idss*(2*(a-b)/Vp)*grow + Idss*core*Lambda.
        two_a_minus_b = ctx.multiply(Decimal(2), ctx.subtract(a, b))
        gds_m = ctx.add(
            ctx.multiply(ctx.multiply(p.Idss, ctx.divide(two_a_minus_b, p.Vp)), grow),
            ctx.multiply(ctx.multiply(p.Idss, core), p.Lambda))
        return (REGION_TRIODE, idm, gm_m, gds_m)
    a2 = ctx.multiply(a, a)
    idm = ctx.multiply(ctx.multiply(p.Idss, a2), grow)
    gm_m = ctx.multiply(
        ctx.multiply(p.Idss, ctx.divide(
            ctx.multiply(Decimal(2), a), p.Vp)), grow)
    gds_m = ctx.multiply(ctx.multiply(p.Idss, a2), p.Lambda)
    return (REGION_SATURATION, idm, gm_m, gds_m)


def _jfet_operating_point(vd, vg, vs, p: JFETParams, ctx):
    f = _square_law if p.B is None else _sydney
    try:
        s = _sign(p.polarity)
        vgs = ctx.multiply(s, ctx.subtract(vg, vs))
        vds = ctx.multiply(s, ctx.subtract(vd, vs))
        if vds >= 0:
            region, idm, gm_m, gds_m = f(vgs, vds, p, ctx)
        else:
            # inverse mode (2026-12-10, as ngspice): the drain acts as source;
            # id = −f(VGD, −VDS), so dID/dVGS = −f_g and dID/dVDS = f_g + f_d
            # (VGD = VGS − VDS). Before, the square law was evaluated with VDS < 0
            # directly: wrong with Lambda ≠ 0 and in inverse saturation.
            region, fi, fg, fd = f(ctx.subtract(vgs, vds), ctx.minus(vds), p, ctx)
            idm, gm_m, gds_m = ctx.minus(fi), ctx.minus(fg), ctx.add(fg, fd)
        if not all(v.is_finite() for v in (idm, gm_m, gds_m)):
            return None
        return (vgs, vds, (region, idm, gm_m, gds_m))
    except (Overflow, InvalidOperation):
        return None


def jfet_terminal_currents(
    vd: Decimal, vg: Decimal, vs: Decimal,
    p: JFETParams, ctx, trace: list | None = None,
) -> tuple[Decimal, Decimal, Decimal]:
    """Terminal currents entering the device ``(ID, IG, IS)``.

    The gate draws no DC current unless ``Is`` is given. Non-finite evaluation yields
    ``Decimal('Infinity')`` entries (caller MUST check finiteness).
    """
    op = jfet_operating_point(vd, vg, vs, p, ctx, trace)
    if op is None:
        inf = Decimal("Infinity")
        return inf, inf, inf
    _, idm, _, _ = op
    s = _sign(p.polarity)
    try:
        igs, igd, _, _ = _gate_diodes(vd, vg, vs, p, ctx)
        idc = ctx.multiply(s, ctx.subtract(idm, igd))
        ig = ctx.multiply(s, ctx.add(igs, igd))
        isc = ctx.minus(ctx.multiply(s, ctx.add(idm, igs)))
        if not all(v.is_finite() for v in (idc, ig, isc)):
            raise Overflow
        return idc, ig, isc
    except (Overflow, InvalidOperation):
        inf = Decimal("Infinity")
        return inf, inf, inf


def jfet_conductances(
    vd: Decimal, vg: Decimal, vs: Decimal,
    p: JFETParams, ctx,
) -> tuple[Decimal, Decimal] | None:
    """Small-signal pair ``(gm, gds)`` with actual-terminal meaning.

    ``gm = dID/dVG``, ``gds = dID/dVD`` (others held). ``None`` if
    non-finite.
    """
    op = jfet_operating_point(vd, vg, vs, p, ctx)
    if op is None:
        return None
    _, _, gm_m, gds_m = op
    # s^2 = 1 folds the polarity out of both derivatives.
    if not (gm_m.is_finite() and gds_m.is_finite()):
        return None
    return gm_m, gds_m


def jfet_jacobian(
    vd: Decimal, vg: Decimal, vs: Decimal,
    p: JFETParams, ctx, trace: list | None = None,
) -> tuple[tuple[Decimal, Decimal, Decimal], ...] | None:
    """Analytic 3x3 Jacobian for ``(ID, IG, IS)`` w.r.t. ``(VD, VG, VS)``.

    Row order (D, G, S). Without ``Is`` the gate row is identically zero
    and the source row is -(drain row); with ``Is`` the gate junction
    conductances ggs, ggd enter (columns of every row sum to zero).
    ``None`` when non-finite.
    """
    op = jfet_operating_point(vd, vg, vs, p, ctx, trace)
    if op is None:
        return None
    try:
        _, _, gm_m, gds_m = op
        _, _, ggs, ggd = _gate_diodes(vd, vg, vs, p, ctx)
        z = Decimal(0)
        j_d = (ctx.add(gds_m, ggd), ctx.subtract(gm_m, ggd), ctx.minus(ctx.add(gm_m, gds_m)))
        j_g = (ctx.minus(ggd), ctx.add(ggs, ggd), ctx.minus(ggs))
        j_s = (ctx.minus(gds_m), ctx.minus(ctx.add(gm_m, ggs)), ctx.add(ctx.add(gm_m, gds_m), ggs))
        if p.Is is None:
            j_g = (z, z, z)
        for row in (j_d, j_g, j_s):
            for val in row:
                if not val.is_finite():
                    return None
        return (j_d, j_g, j_s)
    except (Overflow, InvalidOperation):
        return None


def jfet_region(
    vd: Decimal, vg: Decimal, vs: Decimal,
    p: JFETParams, ctx,
) -> str | None:
    """Operating region name at a bias point (``None`` when non-finite)."""
    op = jfet_operating_point(vd, vg, vs, p, ctx)
    return None if op is None else op[0]


def jfet_companion(
    vd: Decimal, vg: Decimal, vs: Decimal,
    p: JFETParams, ctx,
) -> tuple[
    tuple[Decimal, Decimal, Decimal],
    tuple[tuple[Decimal, Decimal, Decimal], ...] | None,
    tuple[Decimal, Decimal, Decimal] | None,
]:
    """Linearized companion model at an operating point.

    ``I_k^(k+1) ~= sum_m (J_km * V_m^(k+1)) + I_k,eq`` with
    ``I_k,eq = I_k^(k) - sum_m (J_km * V_m^(k))``.
    """
    currents = jfet_terminal_currents(vd, vg, vs, p, ctx)
    jac = jfet_jacobian(vd, vg, vs, p, ctx)
    if not (all(i.is_finite() for i in currents) and jac is not None):
        return currents, None, None
    v_vec = (vd, vg, vs)
    eq_list: list[Decimal] = []
    try:
        for row, i_curr in zip(jac, currents):
            lin = Decimal(0)
            for j_val, v_val in zip(row, v_vec):
                lin = ctx.add(lin, ctx.multiply(j_val, v_val))
            eq_list.append(ctx.subtract(i_curr, lin))
        return currents, jac, (eq_list[0], eq_list[1], eq_list[2])
    except (Overflow, InvalidOperation):
        return currents, jac, None
