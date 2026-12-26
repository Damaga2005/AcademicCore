"""MOSFET Level 1 / Shichman-Hodges model (NMOS and PMOS) for F8-K.

Transistor element: M with pins ("D", "G", "S", "B") (drain, gate, source,
bulk). The bulk is explicit: 3-terminal discrete use ties B to S in the
netlist. There is no implicit bulk.

Model parameters (via ``Component.parameters``, all required, no defaults):
    - polarity: "NMOS" | "PMOS" (string)
    - Kp: transconductance parameter (Quantity in A/V^2, > 0)
    - Vto: zero-bias threshold voltage in polarity-normalised coordinates
      (Quantity in volts, finite): ``VGS`` of an NMOS, ``VSG`` of a PMOS.
      ``Vto > 0`` is an enhancement device; ``Vto <= 0`` a depletion one
      (2026-12-08: before, Level 1 required ``Vto > 0``). The SPICE ``VTO``
      maps as ``Vto = VTO`` (NMOS) and ``Vto = -VTO`` (PMOS); for every
      enhancement device that is ``|VTO|``, as before. EKV takes either sign too.
    - Lambda: channel-length modulation (Quantity in 1/V, >= 0;
      ``Lambda = 0`` honestly disables it, giving infinite output resistance)
    - Phi: surface potential (Quantity in volts, >= 0)
    - Gamma: body-effect coefficient (Quantity dimensionless carrying the
      sqrt(V) magnitude, >= 0; ``Gamma = 0`` honestly disables body effect).
      The dimension registry (``units.py``) only supports integer SI
      exponent tuples, so sqrt(V) has no exact dimension entry; the
      dimensionless magnitude is validated instead (documented decision,
      see GATE-F8K-DESIGN.md).

Physics (per DESIGN §6.1). With s = +1 (NMOS) / -1 (PMOS):

    VGS = s*(VG - VS),  VDS = s*(VD - VS),  VSB = s*(VS - VB)
    Vth = Vto + Gamma*(sqrt(max(Phi + VSB, 0)) - sqrt(Phi))
    Vov = VGS - Vth                                      (overdrive)

    cutoff:     Vov <= 0                 -> ID = 0
    triode:     Vov > 0, VDS < Vov       -> ID = Kp*(Vov*VDS - VDS^2/2)*(1 + Lambda*VDS)
    saturation: Vov > 0, VDS >= Vov      -> ID = (Kp/2)*Vov^2*(1 + Lambda*VDS)

``ID`` is the signed channel current (entering the drain, leaving the
source); gate and bulk draw no DC current. VDS < 0 is evaluated with drain
and source swapped (reverse conduction, symmetric evaluation as in SPICE
level 1): ``ID(VGS, VDS, VSB) = -ID(VGD, -VDS, VDB)``.

**EKV (CI-7/§7.4 «EKV simplificado (opc.)», ola 44).** With the string
parameter ``Model = "EKV"`` the device uses the simplified long-channel EKV
model instead of Level 1. Its parameter set is exactly
``{polarity, Model, Kp, Vto, N, Ut}`` (``N`` slope factor >= 1, ``Ut``
thermal voltage > 0; no Lambda/Phi/Gamma: the body effect is the one of
``N``). With voltages referred to the bulk (polarity-normalised)::

    VP = (VGB - Vto)/N                       (pinch-off voltage)
    IF = ln^2(1 + exp((VP - VSB)/(2 Ut))),   IR = ln^2(1 + exp((VP - VDB)/(2 Ut)))
    ID = IS (IF - IR),                       IS = 2 N Kp Ut^2

One expression for weak, moderate and strong inversion (continuous with all
derivatives). In strong inversion with ``N = 1`` it tends to Level 1 with
``Lambda = Gamma = 0``; in weak inversion
``ID ~ IS exp((VP - VSB)/Ut)(1 - exp(-VDS/Ut))`` (slope ``N Ut ln 10`` per
decade). Regions (labels): ``weak_inversion`` if ``VP <= VSB`` (i.e.
``VGS <= Vth = Vto + (N-1) VSB``), ``saturation`` if ``VP <= VDB`` (i.e.
``VDS >= Vov/N``), ``triode`` otherwise. Not modelled: channel-length
modulation, velocity saturation, mobility degradation, charges/capacitances.
The Level 1 path is unchanged (same code, same parameters, same provenance).

All calculations use ``decimal.Decimal`` under explicit contexts. Float is
strictly forbidden. No ``exp`` is used anywhere in this model, so the only
non-finite hazards are Decimal overflow on extreme products (reported via
the standard ``Infinity`` / ``None`` contract, never clipped).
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
    VOLTAGE,
    Quantity,
)

PARAM_POLARITY = "polarity"
PARAM_KP = "Kp"
PARAM_VTO = "Vto"
PARAM_LAMBDA = "Lambda"
PARAM_PHI = "Phi"
PARAM_GAMMA = "Gamma"
PARAM_MODEL = "Model"
PARAM_N = "N"
PARAM_UT = "Ut"
MODEL_EKV = "EKV"
MODEL_L2 = "L2"
# Level 2 (ngspice MOS2; see mosfet_nivel2.py). Kp here is PER SQUARE
# (ngspice KP), unlike Level 1 where the importer already folds W/Leff in.
PARAM_W = "W"
PARAM_LE = "Le"
PARAM_TOX = "Tox"
PARAM_UEXP = "Uexp"
PARAM_UCRIT = "Ucrit"
PARAM_VMAX = "Vmax"
PARAM_DELTA = "Delta"
PARAM_XJ = "Xj"
PARAM_XD = "Xd"
PARAM_NEFF = "Neff"
PARAM_U0 = "U0"
# small-signal capacitances (ngspice MOS2 via capacidades.de_mos): overlaps
# per width (F/m), junction caps per area (F/m^2) scaled by Ad/As
PARAM_CGSO = "Cgso"
PARAM_CGDO = "Cgdo"
PARAM_CGBO = "Cgbo"
PARAM_CBD = "Cbd"
PARAM_CBS = "Cbs"
# the same junctions as a total zero-bias capacitance (F), which is what CBD/CBS mean in a
# SPICE card (CJ is the per-area one); Level 1 and Level 2
PARAM_CJBD = "Cjbd"
PARAM_CJBS = "Cjbs"
PARAM_AD = "Ad"
PARAM_AS = "As"
PARAM_PB = "Pb"
PARAM_MJ = "Mj"
PARAM_FC = "Fc"
# substrate junction diodes (L2): saturation currents per junction (A;
# drain/source may differ, as JS*Ad / JS*As in ngspice) and thermal voltage
PARAM_ISBD = "Isbd"
PARAM_ISBS = "Isbs"
PARAM_VT = "Vt"
PARAM_NFS = "Nfs"          # fast surface-state density (m^-2)
NFS_DIM = (0, -2, 0, 0, 0, 0, 0)  # 1/m^2
# k(300.15 K)/q with ngspice-42 CODATA constants (VT_TNOM in spice_modelos;
# the substrate diodes see the circuit temperature, which for a native
# component is the parameter set's own Vt when given)
VT_SUB_DEFAULT = Decimal("0.025864917007157467067690718359032991826315382469473")
CAP_PER_WIDTH_DIM = (-1, -3, 4, 2, 0, 0, 0)
CAP_PER_AREA_DIM = (-1, -4, 4, 2, 0, 0, 0)
AREA_DIM = (0, 2, 0, 0, 0, 0, 0)
# electric field (V/m), velocity (m/s), mobility (m^2/(V s))
FIELD_DIM = (1, 1, -3, -1, 0, 0, 0)
VELOCITY_DIM = (0, 1, -1, 0, 0, 0, 0)
MOBILITY_DIM = (-1, 0, 4, 1, 0, 0, 0)

REQUIRED_PARAMS = frozenset({
    PARAM_POLARITY,
    PARAM_KP,
    PARAM_VTO,
    PARAM_LAMBDA,
    PARAM_PHI,
    PARAM_GAMMA,
})

# Kp: A / V^2 = CURRENT - 2*VOLTAGE (integer SI exponents).
KP_DIM = (-2, -4, 6, 3, 0, 0, 0)
# Lambda: 1 / V.
LAMBDA_DIM = (-1, -2, 3, 1, 0, 0, 0)

REGION_CUTOFF = "cutoff"
REGION_TRIODE = "triode"
REGION_SATURATION = "saturation"
REGION_WEAK = "weak_inversion"          # EKV only

EKV_PARAMS = frozenset({PARAM_POLARITY, PARAM_MODEL, PARAM_KP, PARAM_VTO, PARAM_N, PARAM_UT})

L2_REQUIRED = frozenset({PARAM_POLARITY, PARAM_MODEL, PARAM_KP, PARAM_VTO,
                         PARAM_LAMBDA, PARAM_PHI, PARAM_GAMMA, PARAM_W,
                         PARAM_LE, PARAM_TOX})
L2_OPTIONAL = frozenset({PARAM_UEXP, PARAM_UCRIT, PARAM_VMAX, PARAM_DELTA,
                         PARAM_XJ, PARAM_XD, PARAM_NEFF, PARAM_U0,
                         PARAM_CGSO, PARAM_CGDO, PARAM_CGBO, PARAM_CBD,
                         PARAM_CBS, PARAM_AD, PARAM_AS, PARAM_PB, PARAM_MJ,
                         PARAM_FC, PARAM_ISBD, PARAM_ISBS, PARAM_VT,
                         PARAM_NFS, PARAM_CJBD, PARAM_CJBS})
#: optional overlap capacitances of Level 1 (per metre of W or L, so they need W and Le)
_OVERLAPS = frozenset({PARAM_CGSO, PARAM_CGDO, PARAM_CGBO})


@dataclass(frozen=True)
class MOSParams:
    """Validated MOSFET Level 1 parameters as base-unit Decimal values."""

    polarity: str  # "NMOS" | "PMOS"
    Kp: Decimal    # A/V^2, > 0
    Vto: Decimal   # V, polarity-normalised; > 0 enhancement, <= 0 depletion
    Lambda: Decimal  # 1/V, >= 0
    Phi: Decimal   # V, >= 0
    Gamma: Decimal  # sqrt(V) magnitude, dimensionless, >= 0
    model: str = "L1"            # "L1" (Level 1) | "EKV" | "L2"
    N: Decimal = Decimal(1)      # EKV slope factor, >= 1
    Ut: Decimal = Decimal(0)     # EKV thermal voltage, > 0
    # Level 2 only (ngspice MOS2 subset; see mosfet_nivel2.py). Kp is then
    # per-square and W/Le are explicit; U0 (cm^2/(V s)) is derived from
    # Kp/Cox at extraction when not given.
    W: Decimal = Decimal(0)
    Le: Decimal = Decimal(0)
    Tox: Decimal = Decimal(0)
    Uexp: Decimal = Decimal(0)
    Ucrit: Decimal = Decimal(0)      # V/m
    Vmax: Decimal = Decimal(0)       # m/s
    Delta: Decimal = Decimal(0)      # narrow factor (eta = 1 + factor(Delta))
    Xj: Decimal = Decimal(0)         # m
    Xd: Decimal | None = None        # m; None = no substrate doping (NSUB=0)
    Neff: Decimal = Decimal(1)       # channel charge coefficient (Baum branch)
    U0: Decimal = Decimal(0)         # cm^2/(V s) surface mobility
    # small-signal capacitances (L2; overlaps F/m, junctions F/m^2 x Ad/As)
    Cgso: Decimal = Decimal(0)
    Cgdo: Decimal = Decimal(0)
    Cgbo: Decimal = Decimal(0)
    Cbd: Decimal = Decimal(0)
    Cbs: Decimal = Decimal(0)
    Ad: Decimal = Decimal(0)         # m^2 (0 = sin superficie: CBD=0 fuera)
    As: Decimal = Decimal(0)         # m^2
    Pb: Decimal = Decimal("0.8")     # V (ngspice default when junctions present)
    Mj: Decimal = Decimal("0.5")
    Fc: Decimal = Decimal("0.5")
    # substrate junction saturation currents (L2; A each, 0 = off) and Vt
    Isbd: Decimal = Decimal(0)
    Isbs: Decimal = Decimal(0)
    Vtsub: Decimal = VT_SUB_DEFAULT
    Nfs: Decimal = Decimal(0)        # m^-2 fast surface states (0 = off)
    # total zero-bias junction capacitances (F): CBD/CBS of a SPICE card, or Cbd·Ad and Cbs·As
    Cjbd: Decimal = Decimal(0)
    Cjbs: Decimal = Decimal(0)

    @property
    def solapes_o_uniones(self) -> bool:
        """True when it has overlap or junction capacitances of its own."""
        return any(v > 0 for v in (self.Cgso, self.Cgdo, self.Cgbo, self.Cjbd, self.Cjbs))

    @property
    def con_cargas(self) -> bool:
        """True when it stores charge (transient and AC): Level 2 always, Level 1 with Tox or with
        overlap or junction capacitances; EKV never (static, declared)."""
        return self.model == MODEL_L2 or (self.model == "L1" and (self.Tox > 0 or self.solapes_o_uniones))


def _sign(polarity: str) -> Decimal:
    return Decimal(1) if polarity == "NMOS" else Decimal(-1)


def extract_mosfet_params(comp: Component) -> MOSParams:
    """Validate and extract MOSFET parameters from an M component.

    Raises ``InvalidCircuitError`` for: wrong type, non-None value,
    missing/unexpected parameters, non-Quantity values (except polarity),
    wrong dimensions, non-finite values, out-of-domain values, or a
    polarity other than NMOS/PMOS. Never invents defaults.
    """
    if comp.type.upper() != "M":
        raise InvalidCircuitError(
            f"{comp.ref}: extract_mosfet_params requires an M component, "
            f"got {comp.type!r}")
    if comp.value is not None:
        raise InvalidCircuitError(
            f"{comp.ref}: MOSFET component takes no value (must be None), "
            f"got {comp.value.format()}")

    params = dict(comp.parameters or {})
    if PARAM_MODEL in params:
        _mv = params[PARAM_MODEL]
        if isinstance(_mv, str) and _mv.upper() == MODEL_L2:
            return _extract_l2(comp, params)
        return _extract_ekv(comp, params)
    _opt_l1 = (_OVERLAPS | {PARAM_TOX, PARAM_W, PARAM_LE, PARAM_ISBD, PARAM_ISBS, PARAM_VT,
                            PARAM_CJBD, PARAM_CJBS, PARAM_PB, PARAM_MJ, PARAM_FC}) & set(params)
    if set(params) - _opt_l1 != REQUIRED_PARAMS or not REQUIRED_PARAMS <= set(params):
        raise InvalidCircuitError(
            f"{comp.ref}: MOSFET needs exactly parameters "
            f"{sorted(REQUIRED_PARAMS)} (plus optional Tox/W/Le for Meyer "
            f"charges, Cgso/Cgdo/Cgbo and Cjbd/Cjbs), got {sorted(params)}")
    _size = _opt_l1 & {PARAM_W, PARAM_LE}
    _per_size = _opt_l1 & (_OVERLAPS | {PARAM_TOX})
    if bool(_size) != bool(_per_size) or len(_size) == 1:
        raise InvalidCircuitError(
            f"{comp.ref}: MOSFET Tox/W/Le (Meyer charges) go together, and so do "
            f"Cgso/Cgdo/Cgbo with W/Le; got {sorted(_opt_l1)}")

    raw_pol = params[PARAM_POLARITY]
    if not isinstance(raw_pol, str) or raw_pol.upper() not in ("NMOS", "PMOS"):
        raise InvalidCircuitError(
            f"{comp.ref}: polarity must be 'NMOS' or 'PMOS', got {raw_pol!r}")
    polarity = raw_pol.upper()

    expected_dims = {
        PARAM_KP: KP_DIM,
        PARAM_VTO: VOLTAGE,
        PARAM_LAMBDA: LAMBDA_DIM,
        PARAM_PHI: VOLTAGE,
        PARAM_GAMMA: DIMENSIONLESS,
    }
    # (param, strictly-positive?): Lambda/Phi/Gamma admit exact zero.
    # Vto (polarity-normalised threshold) admits any finite sign: depletion
    # devices have Vto <= 0 (2026-12-08). ``None`` = no sign restriction.
    strict = {PARAM_KP: True, PARAM_VTO: None, PARAM_LAMBDA: False,
              PARAM_PHI: False, PARAM_GAMMA: False}
    base: dict[str, Decimal] = {}
    for key, dim in expected_dims.items():
        raw = params[key]
        if not isinstance(raw, Quantity):
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} must be a Quantity, "
                f"got {type(raw).__name__}")
        if raw.dimension != dim:
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} has wrong dimension "
                f"(got {raw.format()}, need dimension {dim})")
        val = raw.to_base()
        if not val.is_finite():
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} is non-finite "
                f"({raw.format()})")
        if strict[key] is None:
            pass
        elif strict[key] and val <= 0:
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} must be > 0, "
                f"got {raw.format()}")
        elif not strict[key] and val < 0:
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} must be >= 0, "
                f"got {raw.format()}")
        base[key] = val

    _tox_wl = {PARAM_TOX: Decimal(0), PARAM_W: Decimal(0), PARAM_LE: Decimal(0)}
    _dims_l1 = {PARAM_TOX: None, PARAM_W: None, PARAM_LE: None}
    for _k in _opt_l1:
        _raw = params[_k]
        if not isinstance(_raw, Quantity):
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {_k!r} must be a Quantity, "
                f"got {type(_raw).__name__}")
        from academic_core.domain.circuits.units import LENGTH as _LENGTH
        _dim_k = {PARAM_ISBD: CURRENT, PARAM_ISBS: CURRENT,
                  PARAM_VT: VOLTAGE, PARAM_CGSO: CAP_PER_WIDTH_DIM,
                  PARAM_CGDO: CAP_PER_WIDTH_DIM, PARAM_CGBO: CAP_PER_WIDTH_DIM,
                  PARAM_CJBD: CAPACITANCE, PARAM_CJBS: CAPACITANCE, PARAM_PB: VOLTAGE,
                  PARAM_MJ: DIMENSIONLESS, PARAM_FC: DIMENSIONLESS}.get(_k, _LENGTH)
        if _raw.dimension != _dim_k:
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {_k!r} has wrong dimension "
                f"(got {_raw.format()}, need dimension {_dim_k})")
        _v = _raw.to_base()
        if not _v.is_finite() or _v <= 0:
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {_k!r} must be finite and > 0")
        _tox_wl[_k] = _v
    if _tox_wl.get(PARAM_FC, Decimal(0)) >= 1:
        raise InvalidCircuitError(f"{comp.ref}: MOSFET parameter 'Fc' must be < 1")
    return MOSParams(
        polarity=polarity,
        Kp=base[PARAM_KP],
        Vto=base[PARAM_VTO],
        Lambda=base[PARAM_LAMBDA],
        Phi=base[PARAM_PHI],
        Gamma=base[PARAM_GAMMA],
        Tox=_tox_wl[PARAM_TOX],
        W=_tox_wl[PARAM_W],
        Le=_tox_wl[PARAM_LE],
        Isbd=_tox_wl.get(PARAM_ISBD, Decimal(0)),
        Isbs=_tox_wl.get(PARAM_ISBS, Decimal(0)),
        Vtsub=_tox_wl.get(PARAM_VT, VT_SUB_DEFAULT),
        **{k: _tox_wl[k] for k in (PARAM_CGSO, PARAM_CGDO, PARAM_CGBO, PARAM_CJBD, PARAM_CJBS,
                                   PARAM_PB, PARAM_MJ, PARAM_FC) if k in _tox_wl},
    )


_EPS0_L2 = Decimal("8.854214871e-12")


def _extract_l2(comp: Component, params: dict) -> MOSParams:
    """The Level 2 parameter set (``Model = "L2"``; ngspice MOS2 DC subset).

    Required: polarity, Kp (per square), Vto, Lambda, Phi, Gamma, W, Le, Tox.
    Ngspice defaults applied and documented: Uexp 0, Ucrit 1e4 V/cm
    (1e6 V/m), Vmax 0, Delta 0, Xj 0, Neff 1; U0 derived from Kp and Cox
    (Kp = U0*1e-4*Cox in ngspice units) when not given. Phi must be > 0
    (ngspice refuses Phi <= 0)."""
    if set(params) - L2_OPTIONAL != L2_REQUIRED or not L2_REQUIRED <= set(params):
        raise InvalidCircuitError(
            f"{comp.ref}: L2 MOSFET needs parameters {sorted(L2_REQUIRED)} "
            f"(plus optional {sorted(L2_OPTIONAL)}), got {sorted(params)}")
    raw_pol = params[PARAM_POLARITY]
    if not isinstance(raw_pol, str) or raw_pol.upper() not in ("NMOS", "PMOS"):
        raise InvalidCircuitError(
            f"{comp.ref}: polarity must be 'NMOS' or 'PMOS', got {raw_pol!r}")
    from academic_core.domain.circuits.units import LENGTH
    dims = {PARAM_KP: KP_DIM, PARAM_VTO: VOLTAGE, PARAM_LAMBDA: LAMBDA_DIM,
            PARAM_PHI: VOLTAGE, PARAM_GAMMA: DIMENSIONLESS, PARAM_W: LENGTH,
            PARAM_LE: LENGTH, PARAM_TOX: LENGTH, PARAM_UEXP: DIMENSIONLESS,
            PARAM_UCRIT: FIELD_DIM, PARAM_VMAX: VELOCITY_DIM,
            PARAM_DELTA: DIMENSIONLESS, PARAM_XJ: LENGTH, PARAM_XD: LENGTH,
            PARAM_NEFF: DIMENSIONLESS, PARAM_U0: MOBILITY_DIM,
            PARAM_CGSO: CAP_PER_WIDTH_DIM, PARAM_CGDO: CAP_PER_WIDTH_DIM,
            PARAM_CGBO: CAP_PER_WIDTH_DIM, PARAM_CBD: CAP_PER_AREA_DIM,
            PARAM_CBS: CAP_PER_AREA_DIM, PARAM_AD: AREA_DIM,
            PARAM_AS: AREA_DIM, PARAM_PB: VOLTAGE, PARAM_MJ: DIMENSIONLESS,
            PARAM_FC: DIMENSIONLESS, PARAM_ISBD: CURRENT,
            PARAM_ISBS: CURRENT, PARAM_VT: VOLTAGE,
            PARAM_NFS: NFS_DIM, PARAM_CJBD: CAPACITANCE, PARAM_CJBS: CAPACITANCE}
    base: dict[str, Decimal] = {}
    for key, dim in dims.items():
        if key not in params:
            continue
        raw = params[key]
        if not isinstance(raw, Quantity):
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} must be a Quantity, got {type(raw).__name__}")
        if raw.dimension != dim:
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} has wrong dimension "
                f"(got {raw.format()}, need dimension {dim})")
        v = raw.to_base()
        if not v.is_finite():
            raise InvalidCircuitError(f"{comp.ref}: MOSFET parameter {key!r} is not finite")
        base[key] = v
    if base[PARAM_KP] <= 0 or base[PARAM_PHI] <= 0 or base[PARAM_W] <= 0 \
            or base[PARAM_LE] <= 0 or base[PARAM_TOX] <= 0:
        raise InvalidCircuitError(f"{comp.ref}: L2 needs Kp, Phi, W, Le, Tox > 0")
    if base[PARAM_LAMBDA] < 0 or base[PARAM_GAMMA] < 0:
        raise InvalidCircuitError(f"{comp.ref}: L2 needs Lambda, Gamma >= 0")
    for k in (PARAM_UEXP, PARAM_DELTA, PARAM_XJ):
        if base.get(k, Decimal(0)) < 0:
            raise InvalidCircuitError(f"{comp.ref}: L2 parameter {k!r} must be >= 0")
    if PARAM_UCRIT in base and base[PARAM_UCRIT] <= 0:
        raise InvalidCircuitError(f"{comp.ref}: L2 parameter 'Ucrit' must be > 0")
    if PARAM_VMAX in base and base[PARAM_VMAX] < 0:
        raise InvalidCircuitError(f"{comp.ref}: L2 parameter 'Vmax' must be >= 0")
    if PARAM_XD in base and base[PARAM_XD] <= 0:
        raise InvalidCircuitError(f"{comp.ref}: L2 parameter 'Xd' must be > 0")
    if PARAM_NEFF in base and base[PARAM_NEFF] <= 0:
        raise InvalidCircuitError(f"{comp.ref}: L2 parameter 'Neff' must be > 0")
    if base.get(PARAM_ISBD, Decimal(0)) < 0 or base.get(PARAM_ISBS, Decimal(0)) < 0:
        raise InvalidCircuitError("L2 substrate currents Isbd/Isbs must be >= 0")
    if base.get(PARAM_NFS, Decimal(0)) < 0:
        raise InvalidCircuitError("L2 parameter 'Nfs' must be >= 0")
    if PARAM_VT in base and base[PARAM_VT] <= 0:
        raise InvalidCircuitError("L2 parameter 'Vt' must be > 0")
    if PARAM_U0 in base and base[PARAM_U0] <= 0:
        raise InvalidCircuitError(f"{comp.ref}: L2 parameter 'U0' must be > 0")
    for _area, _tot in ((PARAM_CBD, PARAM_CJBD), (PARAM_CBS, PARAM_CJBS)):
        if _area in base and _tot in base:
            raise InvalidCircuitError(f"{comp.ref}: give {_area!r} (per area) or {_tot!r} (total), not both")
        if base.get(_tot, Decimal(0)) < 0:
            raise InvalidCircuitError(f"{comp.ref}: L2 parameter {_tot!r} must be >= 0")
    # ngspice: U0 por defecto 600 cm^2/(V s) aunque KP venga dado (mos2temp.c)
    u0 = base.get(PARAM_U0, Decimal(600))
    return MOSParams(
        polarity=raw_pol.upper(), Kp=base[PARAM_KP], Vto=base[PARAM_VTO],
        Lambda=base[PARAM_LAMBDA], Phi=base[PARAM_PHI],
        Gamma=base[PARAM_GAMMA], model=MODEL_L2,
        W=base[PARAM_W], Le=base[PARAM_LE], Tox=base[PARAM_TOX],
        Uexp=base.get(PARAM_UEXP, Decimal(0)),
        Ucrit=base.get(PARAM_UCRIT, Decimal("1e6")),
        Vmax=base.get(PARAM_VMAX, Decimal(0)),
        Delta=base.get(PARAM_DELTA, Decimal(0)),
        Xj=base.get(PARAM_XJ, Decimal(0)),
        Xd=base.get(PARAM_XD),
        Neff=base.get(PARAM_NEFF, Decimal(1)),
        U0=u0,
        Cgso=base.get(PARAM_CGSO, Decimal(0)),
        Cgdo=base.get(PARAM_CGDO, Decimal(0)),
        Cgbo=base.get(PARAM_CGBO, Decimal(0)),
        Cbd=base.get(PARAM_CBD, Decimal(0)),
        Cbs=base.get(PARAM_CBS, Decimal(0)),
        Ad=base.get(PARAM_AD, Decimal(0)),
        As=base.get(PARAM_AS, Decimal(0)),
        Pb=base.get(PARAM_PB, Decimal("0.8")),
        Mj=base.get(PARAM_MJ, Decimal("0.5")),
        Fc=base.get(PARAM_FC, Decimal("0.5")),
        Isbd=base.get(PARAM_ISBD, Decimal(0)),
        Isbs=base.get(PARAM_ISBS, Decimal(0)),
        Vtsub=base.get(PARAM_VT, VT_SUB_DEFAULT),
        Nfs=base.get(PARAM_NFS, Decimal(0)),
        Cjbd=base.get(PARAM_CJBD, base.get(PARAM_CBD, Decimal(0)) * base.get(PARAM_AD, Decimal(0))),
        Cjbs=base.get(PARAM_CJBS, base.get(PARAM_CBS, Decimal(0)) * base.get(PARAM_AS, Decimal(0))))


def _extract_ekv(comp: Component, params: dict) -> MOSParams:
    """The EKV parameter set (``Model = "EKV"``), validated like Level 1."""
    model = params[PARAM_MODEL]
    if not isinstance(model, str) or model.upper() != MODEL_EKV:
        raise InvalidCircuitError(
            f"{comp.ref}: MOSFET Model must be 'EKV' (Level 1 has no Model "
            f"parameter), got {model!r}")
    if set(params) != EKV_PARAMS:
        raise InvalidCircuitError(
            f"{comp.ref}: EKV MOSFET needs exactly parameters "
            f"{sorted(EKV_PARAMS)}, got {sorted(params)}")
    raw_pol = params[PARAM_POLARITY]
    if not isinstance(raw_pol, str) or raw_pol.upper() not in ("NMOS", "PMOS"):
        raise InvalidCircuitError(
            f"{comp.ref}: polarity must be 'NMOS' or 'PMOS', got {raw_pol!r}")
    dims = {PARAM_KP: KP_DIM, PARAM_VTO: VOLTAGE, PARAM_N: DIMENSIONLESS, PARAM_UT: VOLTAGE}
    base: dict[str, Decimal] = {}
    for key, dim in dims.items():
        raw = params[key]
        if not isinstance(raw, Quantity):
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} must be a Quantity, got {type(raw).__name__}")
        if raw.unit.dimension != dim:
            raise InvalidCircuitError(
                f"{comp.ref}: MOSFET parameter {key!r} has wrong dimension "
                f"{raw.unit.dimension}, expected {dim}")
        v = raw.to_base()
        if not v.is_finite():
            raise InvalidCircuitError(f"{comp.ref}: MOSFET parameter {key!r} is not finite")
        base[key] = v
    if base[PARAM_KP] <= 0 or base[PARAM_UT] <= 0:
        raise InvalidCircuitError(f"{comp.ref}: EKV needs Kp > 0 and Ut > 0")
    if base[PARAM_N] < 1:
        raise InvalidCircuitError(f"{comp.ref}: EKV slope factor N must be >= 1, got {base[PARAM_N]}")
    return MOSParams(polarity=raw_pol.upper(), Kp=base[PARAM_KP], Vto=base[PARAM_VTO],
                     Lambda=Decimal(0), Phi=Decimal(0), Gamma=Decimal(0),
                     model=MODEL_EKV, N=base[PARAM_N], Ut=base[PARAM_UT])


def _ln1pexp(x: Decimal, ctx) -> Decimal:
    """``ln(1 + e^x)`` without cancellation: ``x + ln(1 + e^-x)`` for x > 0 and
    the series of ``ln(1 + u)`` when ``u = e^x`` is tiny (deep weak inversion,
    where ``1 + u`` would round to 1)."""
    if x > 0:
        return ctx.add(x, _ln1pexp(ctx.minus(x), ctx))
    u = ctx.exp(x)
    if u < Decimal("1e-4"):
        total, term = Decimal(0), Decimal(1)
        for k in range(1, 16):           # u^16/16 < 1e-64·u: below 50 digits
            term = ctx.multiply(term, u)
            total = ctx.add(total, ctx.divide(term, k) if k % 2 else ctx.minus(ctx.divide(term, k)))
        return total
    return ctx.ln(ctx.add(Decimal(1), u))


def _sigmoid(x: Decimal, ctx) -> Decimal:
    if x >= 0:
        return ctx.divide(Decimal(1), ctx.add(Decimal(1), ctx.exp(ctx.minus(x))))
    e = ctx.exp(x)
    return ctx.divide(e, ctx.add(Decimal(1), e))


def _ekv_operating_point(vgs, vds, vsb, p: MOSParams, ctx):
    """EKV in polarity-normalised source-referred coordinates: the same tuple
    as Level 1, ``(region, IDM, gm, gds, gmb_num, Vth, Vov)`` with
    ``gmb_num = dIDM/dVSB`` (VGS, VDS held)."""
    two_ut = ctx.multiply(Decimal(2), p.Ut)
    vgb = ctx.add(vgs, vsb)
    vdb = ctx.add(vds, vsb)
    vp = ctx.divide(ctx.subtract(vgb, p.Vto), p.N)
    xf = ctx.divide(ctx.subtract(vp, vsb), two_ut)
    xr = ctx.divide(ctx.subtract(vp, vdb), two_ut)
    lf, lr = _ln1pexp(xf, ctx), _ln1pexp(xr, ctx)
    i_s = ctx.multiply(ctx.multiply(ctx.multiply(Decimal(2), p.N), p.Kp),
                       ctx.multiply(p.Ut, p.Ut))
    idm = ctx.multiply(i_s, ctx.subtract(ctx.multiply(lf, lf), ctx.multiply(lr, lr)))
    # dF/dx = 2 ln(1+e^x) sigma(x)
    df = ctx.multiply(ctx.multiply(Decimal(2), lf), _sigmoid(xf, ctx))
    dr = ctx.multiply(ctx.multiply(Decimal(2), lr), _sigmoid(xr, ctx))
    gm = ctx.divide(ctx.multiply(i_s, ctx.subtract(df, dr)), ctx.multiply(two_ut, p.N))
    gds = ctx.divide(ctx.multiply(i_s, dr), two_ut)
    gmb_n = ctx.multiply(gm, ctx.subtract(Decimal(1), p.N))
    vth = ctx.add(p.Vto, ctx.multiply(ctx.subtract(p.N, Decimal(1)), vsb))
    vov = ctx.subtract(vgs, vth)
    if xf <= 0:
        region = REGION_WEAK
    elif xr <= 0:
        region = REGION_SATURATION
    else:
        region = REGION_TRIODE
    return (region, idm, gm, gds, gmb_n, vth, vov)


def _threshold(vsb: Decimal, p: MOSParams, ctx):
    """Return ``(Vth, dVth_dVSB)``; ``None`` entries on arithmetic failure."""
    try:
        if p.Gamma == 0:
            return p.Vto, Decimal(0)
        arg = ctx.add(p.Phi, vsb)
        if arg <= 0:
            return p.Vto, Decimal(0)
        root = ctx.sqrt(arg)
        root_phi = ctx.sqrt(p.Phi) if p.Phi > 0 else Decimal(0)
        vth = ctx.add(p.Vto, ctx.multiply(p.Gamma, ctx.subtract(root, root_phi)))
        dth = ctx.divide(p.Gamma, ctx.multiply(Decimal(2), root))
        return vth, dth
    except (Overflow, InvalidOperation):
        return None, None


def mos_operating_point(
    vd: Decimal, vg: Decimal, vs: Decimal, vb: Decimal,
    p: MOSParams, ctx, trace: list | None = None,
) -> tuple[str, Decimal, Decimal, Decimal, Decimal, Decimal, Decimal] | None:
    """Region, overdrive, Vth and small-signal trio at a bias point.

    Returns ``(region, IDM, gm_mag, gds_mag, gmb_num, Vth, Vov)`` where
    ``IDM`` is the unsigned channel current, ``gm_mag = dIDM/dVGS``,
    ``gds_mag = dIDM/dVDS`` and ``gmb_num = dIDM/dVth * dVth/dVSB`` is the
    (negative) body-path numerator such that ``dId/dvb = -gmb_num``.
    ``None`` if any term is non-finite.

    E0.4: when ``trace`` is a list, ``(VGS, VDS, VSB, result)`` exactly as
    computed here is appended to it (observation only; ``None`` = inert).
    """
    try:
        if p.model == MODEL_L2:
            from academic_core.domain.circuits.mna.mosfet_nivel2 import (
                mos2_operating_point,
            )
            return mos2_operating_point(vd, vg, vs, vb, p, ctx, trace)
        s = _sign(p.polarity)
        vgs = ctx.multiply(s, ctx.subtract(vg, vs))
        vds = ctx.multiply(s, ctx.subtract(vd, vs))
        vsb = ctx.multiply(s, ctx.subtract(vs, vb))
        if p.model == MODEL_EKV:
            out = _ekv_operating_point(vgs, vds, vsb, p, ctx)
            if not all(v.is_finite() for v in out[1:]):
                return None
            if trace is not None:
                trace.append((vgs, vds, vsb, out))
            return out
        if vds < 0:
            # Simetría drenador-fuente (como SPICE nivel 1): con VDS < 0 conduce al revés y
            # la «fuente» efectiva es el drenador. Se evalúa el dispositivo intercambiado y se
            # pasan las derivadas al marco real: IDM(vgs, vds, vsb) = −IDM'(vgs − vds, −vds,
            # vsb + vds). Antes se usaba la rama de tríodo con VDS < 0 tal cual: daba lo mismo
            # con λ = 0 en tríodo inverso, pero con λ > 0 la corriente se anulaba en
            # VDS = −1/λ (raíz espuria: un PMOS de subida llevaba la salida a 3·VDD) y con
            # VGD > Vth > VGS lo daba en corte (regresión: tests/test_circuits_mos_simetria.py).
            inv = mos_operating_point(vs, vg, vd, vb, p, ctx)
            if inv is None:
                return None
            region, idm_i, gm_i, gds_i, gmb_i, vth_i, vov_i = inv
            out = (region, ctx.minus(idm_i), ctx.minus(gm_i),
                   ctx.subtract(ctx.add(gm_i, gds_i), gmb_i), ctx.minus(gmb_i), vth_i, vov_i)
            if trace is not None:
                trace.append((vgs, vds, vsb, out))
            return out
        vth, dth = _threshold(vsb, p, ctx)
        if vth is None or dth is None:
            return None
        vov = ctx.subtract(vgs, vth)
        if vov <= 0:
            zero = Decimal(0)
            out = (REGION_CUTOFF, zero, zero, zero, zero, vth, vov)
            if trace is not None:
                trace.append((vgs, vds, vsb, out))
            return out
        lam_vds = ctx.multiply(p.Lambda, vds)
        grow = ctx.add(Decimal(1), lam_vds)
        if vds < vov:
            region = REGION_TRIODE
            core = ctx.subtract(ctx.multiply(vov, vds),
                                ctx.divide(ctx.multiply(vds, vds), Decimal(2)))
            idm = ctx.multiply(ctx.multiply(p.Kp, core), grow)
            gm_m = ctx.multiply(ctx.multiply(p.Kp, vds), grow)
            gds_m = ctx.add(
                ctx.multiply(ctx.multiply(p.Kp, ctx.subtract(vov, vds)), grow),
                ctx.multiply(ctx.multiply(p.Kp, core), p.Lambda))
        else:
            region = REGION_SATURATION
            vov2 = ctx.multiply(vov, vov)
            idm = ctx.multiply(
                ctx.multiply(ctx.divide(p.Kp, Decimal(2)), vov2), grow)
            gm_m = ctx.multiply(ctx.multiply(p.Kp, vov), grow)
            gds_m = ctx.multiply(
                ctx.multiply(ctx.divide(p.Kp, Decimal(2)), vov2), p.Lambda)
        gmb_n = ctx.multiply(ctx.minus(gm_m), dth)
        if not all(v.is_finite() for v in (idm, gm_m, gds_m, gmb_n, vth, vov)):
            return None
        out = (region, idm, gm_m, gds_m, gmb_n, vth, vov)
        if trace is not None:
            trace.append((vgs, vds, vsb, out))
        return out
    except (Overflow, InvalidOperation):
        return None


def _l2_substrate_diodes(vd, vg, vs, vb, p, ctx):
    """Corrientes/conductancias de los diodos de sustrato (L2) en el marco
    normalizado: ``(cbd_n, cbs_n, gbd, gbs)`` con ``cbd_n`` la corriente
    B->D (hacia el terminal en el sentido de la polaridad) evaluada en
    ``VBD_n = s*(VB-VD)``. Puerto de `mos2load.c` (next1): rama
    ``v <= -3*Vt`` -> ``-Isat`` (sin gmin, como el resto del motor), si no
    ``Isat*(exp(v/Vt)-1)`` con el argumento acotado a 80 como ngspice.
    ``None`` si no finito."""


    s = _sign(p.polarity)
    vt = p.Vtsub

    def _diode(vn, isat):
        if isat <= 0:
            return Decimal(0), Decimal(0)
        if vn <= ctx.multiply(Decimal(-3), vt):
            return ctx.minus(isat), Decimal(0)
        arg = ctx.divide(vn, vt)
        if arg > 80:
            arg = Decimal(80)
        e = ctx.exp(arg)
        return (ctx.multiply(isat, ctx.subtract(e, Decimal(1))),

                ctx.multiply(isat, ctx.divide(e, vt)))

    try:
        cbd, gbd = _diode(ctx.multiply(s, ctx.subtract(vb, vd)), p.Isbd)
        cbs, gbs = _diode(ctx.multiply(s, ctx.subtract(vb, vs)), p.Isbs)
        vals = (cbd, cbs, gbd, gbs)
        if not all(v.is_finite() for v in vals):
            return None
        return vals
    except (Overflow, InvalidOperation, ZeroDivisionError):
        return None


def mos_terminal_currents(
    vd: Decimal, vg: Decimal, vs: Decimal, vb: Decimal,
    p: MOSParams, ctx, trace: list | None = None,
) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Terminal currents entering the device ``(ID, IG, IS, IB)``.

    The gate draws no DC current. The bulk draws current only through the
    Level 2 substrate junction diodes (``Isbd``/``Isbs`` > 0). Non-finite
    evaluation yields ``Decimal('Infinity')`` entries (caller MUST check
    finiteness).
    """


    op = mos_operating_point(vd, vg, vs, vb, p, ctx, trace)
    if op is None:
        inf = Decimal("Infinity")
        return inf, inf, inf, inf
    _, idm, _, _, _, _, _ = op
    s = _sign(p.polarity)
    try:
        idc = ctx.multiply(s, idm)
        isc = ctx.minus(idc)
        ibc = Decimal(0)
        if (p.Isbd > 0 or p.Isbs > 0):
            sub = _l2_substrate_diodes(vd, vg, vs, vb, p, ctx)
            if sub is None:
                inf = Decimal("Infinity")
                return inf, inf, inf, inf
            cbd_n, cbs_n, _gbd, _gbs = sub
            idc = ctx.subtract(idc, ctx.multiply(s, cbd_n))
            isc = ctx.add(isc, ctx.minus(ctx.multiply(s, cbs_n)))
            ibc = ctx.multiply(s, ctx.add(cbs_n, cbd_n))
        return idc, Decimal(0), isc, ibc
    except (Overflow, InvalidOperation):
        inf = Decimal("Infinity")
        return inf, inf, inf, inf


def mos_conductances(
    vd: Decimal, vg: Decimal, vs: Decimal, vb: Decimal,
    p: MOSParams, ctx,
) -> tuple[Decimal, Decimal, Decimal] | None:
    """Small-signal trio ``(gm, gds, gmb)`` with actual-terminal meaning.

    ``gm = dID/dVG``, ``gds = dID/dVD``, ``gmb = dID/dVB`` (others held).
    ``None`` if non-finite.
    """
    op = mos_operating_point(vd, vg, vs, vb, p, ctx)
    if op is None:
        return None
    _, _, gm_m, gds_m, gmb_n, _, _ = op
    # s^2 = 1 folds the polarity out of gm/gds; gmb = -gmb_num.
    try:
        gmb = ctx.minus(gmb_n)
        if (p.Isbd > 0 or p.Isbs > 0):
            sub = _l2_substrate_diodes(vd, vg, vs, vb, p, ctx)
            if sub is None:
                return None
            _cbd_n, _cbs_n, gbd, _gbs = sub
            gds_m = ctx.add(gds_m, gbd)
            gmb = ctx.subtract(gmb, gbd)
        if not all(v.is_finite() for v in (gm_m, gds_m, gmb)):
            return None
        return gm_m, gds_m, gmb
    except (Overflow, InvalidOperation):
        return None


def mos_jacobian(
    vd: Decimal, vg: Decimal, vs: Decimal, vb: Decimal,
    p: MOSParams, ctx, trace: list | None = None,
) -> tuple[tuple[Decimal, Decimal, Decimal, Decimal], ...] | None:
    """Analytic 4x4 Jacobian for ``(ID, IG, IS, IB)`` w.r.t. ``(VD, VG, VS, VB)``.

    Row order (D, G, S, B); the gate row is identically zero. The bulk row
    is zero except for the Level 2 substrate junction diodes. ``None`` when
    non-finite.
    """
    op = mos_operating_point(vd, vg, vs, vb, p, ctx, trace)
    if op is None:
        return None
    try:
        _, _, gm_m, gds_m, gmb_n, _, _ = op
        s = _sign(p.polarity)
        # dIDM/dVS = -(gm + gds) - gmb_num ... via chain rule on
        # (vgs, vds, vsb): dvgs/dvs = dvds/dvs = -s, dvsb/dvs = +s.
        d_idm_dvs = ctx.add(
            ctx.multiply(ctx.add(ctx.minus(gm_m), ctx.minus(gds_m)), s),
            ctx.multiply(gmb_n, s))
        j_d = (gds_m, gm_m, ctx.multiply(s, d_idm_dvs),
               ctx.minus(gmb_n))
        j_s = tuple(ctx.minus(v) for v in j_d)
        zero4 = (Decimal(0), Decimal(0), Decimal(0), Decimal(0))
        j_b = zero4
        if (p.Isbd > 0 or p.Isbs > 0):
            sub = _l2_substrate_diodes(vd, vg, vs, vb, p, ctx)
            if sub is None:
                return None
            _cbd_n, _cbs_n, gbd, gbs = sub
            j_d = (ctx.add(j_d[0], gbd), j_d[1], j_d[2],
                   ctx.subtract(j_d[3], gbd))
            j_s = (j_s[0], j_s[1], ctx.add(j_s[2], gbs),
                   ctx.subtract(j_s[3], gbs))
            j_b = (ctx.minus(gbd), Decimal(0), ctx.minus(gbs),
                   ctx.add(gbd, gbs))
        for row in (j_d, j_s, j_b):
            for val in row:
                if not val.is_finite():
                    return None
        return (j_d, zero4, j_s, j_b)
    except (Overflow, InvalidOperation):
        return None


def mos_region(
    vd: Decimal, vg: Decimal, vs: Decimal, vb: Decimal,
    p: MOSParams, ctx,
) -> str | None:
    """Operating region name at a bias point (``None`` when non-finite)."""
    op = mos_operating_point(vd, vg, vs, vb, p, ctx)
    return None if op is None else op[0]


def mos_companion(
    vd: Decimal, vg: Decimal, vs: Decimal, vb: Decimal,
    p: MOSParams, ctx,
) -> tuple[
    tuple[Decimal, Decimal, Decimal, Decimal],
    tuple[tuple[Decimal, Decimal, Decimal, Decimal], ...] | None,
    tuple[Decimal, Decimal, Decimal, Decimal] | None,
]:
    """Linearized companion model at an operating point.

    ``I_k^(k+1) ~= sum_m (J_km * V_m^(k+1)) + I_k,eq`` with
    ``I_k,eq = I_k^(k) - sum_m (J_km * V_m^(k))``.
    """
    currents = mos_terminal_currents(vd, vg, vs, vb, p, ctx)
    jac = mos_jacobian(vd, vg, vs, vb, p, ctx)
    if not (all(i.is_finite() for i in currents) and jac is not None):
        return currents, None, None
    v_vec = (vd, vg, vs, vb)
    eq_list: list[Decimal] = []
    try:
        for row, i_curr in zip(jac, currents):
            lin = Decimal(0)
            for j_val, v_val in zip(row, v_vec):
                lin = ctx.add(lin, ctx.multiply(j_val, v_val))
            eq_list.append(ctx.subtract(i_curr, lin))
        return currents, jac, (eq_list[0], eq_list[1], eq_list[2], eq_list[3])
    except (Overflow, InvalidOperation):
        return currents, jac, None
