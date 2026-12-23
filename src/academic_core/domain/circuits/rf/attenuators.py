"""Symmetric matched resistive attenuators (T and π pads), Decimal (2026-12-20).

Closed-form design for a pad matched to a real reference Z0 with attenuation A
(dB).  With k = 10^(−A/20):

* T pad: R1 = Z0·(1 − k)/(1 + k) (each series arm), R3 = Z0·2k/(1 − k²) (shunt).
* π pad: R1 = Z0·(1 + k)/(1 − k) (each shunt arm), R3 = Z0·(1 − k²)/(2k) (series).

The 0 dB limit is exact and tagged, never a huge number.  For a T pad the
arms are shorts (R1 = 0) and the shunt is open (R3 = None).  For a π pad the
shunts are open (R1 = None) and the series element is a short (R3 = 0).

``pad_abcd`` builds the pad as a cascade of series and shunt elements with
``rf.networks``.  Through ``rf.sparams.abcd_to_s`` that gives an independent
check of the closed form: S11 = 0 and S21 = k.  This module is the single
pad design of the repository; SignalsLab ``s_parameters.design_t_attenuator``
and ``design_pi_attenuator`` delegate to it (SIG-GAP-07).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.comms.metrics import from_db10
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import DecimalComplex, decimal_sqrt, make_context
from academic_core.domain.circuits.rf.networks import TwoPort, cascade_abcd, make_abcd

TOPOLOGIES = ("T", "pi")
MAX_ATTENUATION_DB = Decimal(200)


@dataclass(frozen=True)
class PadDesign:
    """r1: series arms (T) or shunt arms (π); r3: shunt (T) or series (π).

    ``None`` is an open circuit (only the 0 dB limit)."""

    topology: str
    attenuation_db: Decimal
    z0: Decimal
    r1: Decimal | None
    r3: Decimal | None


def _decimal(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} must be a finite Decimal")
    return value


def resistive_pad(topology: str, attenuation_db: Decimal, z0: Decimal) -> PadDesign:
    """Matched symmetric T or π pad for attenuation A >= 0 dB and real Z0 > 0."""
    if topology not in TOPOLOGIES:
        raise ControlError(ControlStatus.INVALID, "pad topology must be 'T' or 'pi'")
    a = _decimal(attenuation_db, "attenuation")
    r0 = _decimal(z0, "Z0")
    if a < 0 or a > MAX_ATTENUATION_DB:
        raise ControlError(ControlStatus.INVALID, "attenuation must lie in [0, 200] dB")
    if r0 <= 0:
        raise ControlError(ControlStatus.INVALID, "Z0 must be > 0")
    if a == 0:
        if topology == "T":
            return PadDesign("T", a, r0, Decimal(0), None)
        return PadDesign("pi", a, r0, None, Decimal(0))
    ctx = make_context()
    k = decimal_sqrt(from_db10(-a), ctx)
    one = Decimal(1)
    if topology == "T":
        r1 = ctx.divide(ctx.multiply(r0, ctx.subtract(one, k)), ctx.add(one, k))
        r3 = ctx.divide(ctx.multiply(r0, ctx.multiply(2, k)), ctx.subtract(one, ctx.multiply(k, k)))
    else:
        r1 = ctx.divide(ctx.multiply(r0, ctx.add(one, k)), ctx.subtract(one, k))
        r3 = ctx.divide(ctx.multiply(r0, ctx.subtract(one, ctx.multiply(k, k))), ctx.multiply(2, k))
    return PadDesign(topology, a, r0, r1, r3)


def _series(r: Decimal) -> TwoPort:
    one, zero = DecimalComplex.one(), DecimalComplex(Decimal(0), Decimal(0))
    return make_abcd(one, DecimalComplex(r, Decimal(0)), zero, one)


def _shunt(r: Decimal | None) -> TwoPort:
    one, zero = DecimalComplex.one(), DecimalComplex(Decimal(0), Decimal(0))
    y = zero if r is None else DecimalComplex(make_context().divide(Decimal(1), r), Decimal(0))
    return make_abcd(one, zero, y, one)


def pad_abcd(design: PadDesign) -> TwoPort:
    """ABCD of the pad as a cascade of its elements (rf.networks)."""
    if not isinstance(design, PadDesign):
        raise ControlError(ControlStatus.INVALID, "pad_abcd needs a PadDesign")
    if design.topology == "T":
        blocks = (_series(design.r1), _shunt(design.r3), _series(design.r1))
    else:
        blocks = (_shunt(design.r1), _series(design.r3), _shunt(design.r1))
    return cascade_abcd(blocks)


__all__ = ["PadDesign", "TOPOLOGIES", "pad_abcd", "resistive_pad"]
