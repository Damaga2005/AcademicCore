# SPDX-License-Identifier: MIT
"""Calculadoras rápidas exactas de diseño electrónico (DC-DC ideal, MOSFET cuadrático, ADC unipolar y reflexión RF)."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from decimal import Decimal

from academic_core.errors import ValidationError


def _dec(val: object, name: str) -> Decimal:
    try:
        d = Decimal(str(val).strip().replace(",", "."))
    except Exception as exc:
        raise ValidationError(f"INVALID_INPUT: {name} no es un número válido: {val!r}") from exc
    if not d.is_finite():
        raise ValidationError(f"INVALID_INPUT: {name} debe ser finito")
    return d


@dataclass(frozen=True)
class CicloTrabajoResult:
    topologia: str
    vin: Decimal
    vout: Decimal
    duty: Decimal
    duty_pct: Decimal


def ciclo_trabajo_convertidor(topologia: str, vin: object, vout: object) -> CicloTrabajoResult:
    """Ciclo de trabajo ideal en modo continuo (CCM) para ``buck``, ``boost`` o ``buck-boost``."""
    topo = topologia.strip().lower()
    vi = _dec(vin, "Vin")
    vo = _dec(vout, "Vout")
    if vi <= 0:
        raise ValidationError("INVALID_INPUT: Vin debe ser > 0")
    if topo == "buck":
        if not (0 < vo < vi):
            raise ValidationError("INVALID_INPUT: en un buck ideal debe cumplirse 0 < Vout < Vin")
        d = vo / vi
    elif topo == "boost":
        if vo <= vi:
            raise ValidationError("INVALID_INPUT: en un boost ideal debe cumplirse Vout > Vin")
        d = Decimal(1) - vi / vo
    elif topo == "buck-boost":
        vo_abs = abs(vo)
        if vo_abs <= 0:
            raise ValidationError("INVALID_INPUT: en un buck-boost ideal |Vout| debe ser > 0")
        d = vo_abs / (vi + vo_abs)
    else:
        raise ValidationError(f"INVALID_INPUT: topología no soportada: {topologia!r}")
    return CicloTrabajoResult(topologia=topo, vin=vi, vout=vo, duty=d, duty_pct=d * Decimal(100))


@dataclass(frozen=True)
class MosfetCuadraticoResult:
    region: str
    id_a: Decimal
    vov_v: Decimal


def corriente_mosfet_cuadratico(k_a_v2: object, vgs: object, vth: object, vds: object | None = None) -> MosfetCuadraticoResult:
    """Modelo cuadrático de Shichman–Hodges para NMOS: corte, triodo (óhmica) o saturación."""
    k = _dec(k_a_v2, "K")
    vg = _dec(vgs, "Vgs")
    vt = _dec(vth, "Vth")
    if k <= 0:
        raise ValidationError("INVALID_INPUT: K debe ser > 0")
    vov = vg - vt
    if vov <= 0:
        return MosfetCuadraticoResult(region="corte", id_a=Decimal(0), vov_v=vov)
    if vds is None:
        id_sat = (k * vov * vov) / Decimal(2)
        return MosfetCuadraticoResult(region="saturacion", id_a=id_sat, vov_v=vov)
    vd = _dec(vds, "Vds")
    if vd < 0:
        raise ValidationError("INVALID_INPUT: Vds debe ser >= 0")
    if vd < vov:
        id_lin = k * (vov * vd - (vd * vd) / Decimal(2))
        return MosfetCuadraticoResult(region="triodo", id_a=id_lin, vov_v=vov)
    id_sat = (k * vov * vov) / Decimal(2)
    return MosfetCuadraticoResult(region="saturacion", id_a=id_sat, vov_v=vov)


@dataclass(frozen=True)
class CodigoAdcResult:
    codigo: int
    binario: str
    hexadecimal: str
    lsb_v: Decimal
    tension_cuantizada_v: Decimal
    error_v: Decimal


def codigo_adc_unipolar(vin: object, vref: object, n_bits: int) -> CodigoAdcResult:
    """Código digital de un ADC unipolar ideal de ``n_bits`` con referencia ``vref``."""
    if not isinstance(n_bits, int) or isinstance(n_bits, bool) or not (1 <= n_bits <= 32):
        raise ValidationError("INVALID_INPUT: n_bits debe ser un entero entre 1 y 32")
    vi = _dec(vin, "Vin")
    vr = _dec(vref, "Vref")
    if vr <= 0:
        raise ValidationError("INVALID_INPUT: Vref debe ser > 0")
    if vi < 0 or vi > vr:
        raise ValidationError("INVALID_INPUT: Vin fuera del rango unipolar [0, Vref]")
    levels = 1 << n_bits
    lsb = vr / Decimal(levels)
    raw = int(vi / lsb)
    code = min(levels - 1, max(0, raw))
    vq = Decimal(code) * lsb
    hex_digits = (n_bits + 3) // 4
    return CodigoAdcResult(
        codigo=code,
        binario=format(code, f"0{n_bits}b"),
        hexadecimal=f"0x{code:0{hex_digits}X}",
        lsb_v=lsb,
        tension_cuantizada_v=vq,
        error_v=vi - vq,
    )


@dataclass(frozen=True)
class ReflexionResult:
    gamma: complex
    gamma_mag: float
    gamma_deg: float
    roe: float
    perdida_retorno_db: float


def reflexion_y_roe(zl: complex | float | int, z0: float | int = 50.0) -> ReflexionResult:
    """Coeficiente de reflexión ``Γ = (ZL − Z0)/(ZL + Z0)``, ROE (VSWR) y pérdidas de retorno (dB)."""
    z0_f = float(z0)
    if not (math.isfinite(z0_f) and z0_f > 0):
        raise ValidationError("INVALID_INPUT: Z0 debe ser real positivo y finito")
    zl_c = complex(zl)
    if not (math.isfinite(zl_c.real) and math.isfinite(zl_c.imag)):
        raise ValidationError("INVALID_INPUT: ZL debe ser finito")
    denom = zl_c + z0_f
    if abs(denom) == 0:
        raise ValidationError("INVALID_INPUT: ZL + Z0 = 0 (singularidad)")
    gamma = (zl_c - z0_f) / denom
    mag = abs(gamma)
    deg = math.degrees(cmath.phase(gamma))
    roe = math.inf if mag >= 1.0 - 1e-15 else (1.0 + mag) / (1.0 - mag)
    rl_db = math.inf if mag <= 1e-15 else -20.0 * math.log10(mag)
    return ReflexionResult(gamma=gamma, gamma_mag=mag, gamma_deg=deg, roe=roe, perdida_retorno_db=rl_db)


__all__ = [
    "CicloTrabajoResult",
    "CodigoAdcResult",
    "MosfetCuadraticoResult",
    "ReflexionResult",
    "ciclo_trabajo_convertidor",
    "codigo_adc_unipolar",
    "corriente_mosfet_cuadratico",
    "reflexion_y_roe",
]
