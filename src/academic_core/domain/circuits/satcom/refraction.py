"""Ángulo aparente de elevación por refracción, Rec. ITU-R P.834-9 §4 (``ae-refraction/1``).

- Ec. (9): corrección τ(h, θ) en grados.
- Ecs. (8) y (10): ángulo rasante θm, con n(x) = 1 + a·exp(−b·x), a = 0,000315, b = 0,1361 y r = 6370 km.
- Ec. (11): visibilidad, θ0 ≥ θm − τ(h, θm).
- Ecs. (13)-(14): θ = θ0 + τs(h, θ0).

Segundo camino: la ec. (12), θ − τ(h, θ) = θ0, resuelta por bisección con la ec. (9). Las
ecs. (13)-(14) son una aproximación numérica de esa solución. La diferencia medida en la
rejilla h ∈ [0, 3] km, θ0 ∈ [−1, 90]° es ≤ 0,0128°, así que la comprobación admite 0,02°.
Dominio de la Recomendación: 0 ≤ h ≤ 3 km (fuera: UNSUPPORTED).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.math.trig import decimal_acos, decimal_pi
from academic_core.domain.circuits.orbital.transfers import Check, compare_abs

ENGINE_VERSION = "ae-refraction/1"

_A = Decimal("0.000315")
_B = Decimal("0.1361")
_R_KM = Decimal(6370)
EQ12_TOL_DEG = Decimal("0.02")


def _dec(v: object, label: str) -> Decimal:
    try:
        d = v if isinstance(v, Decimal) else Decimal(str(v))
    except Exception as exc:  # noqa: BLE001
        raise ControlError(ControlStatus.INVALID, f"{label}: no es un número") from exc
    if not d.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label}: debe ser finito")
    return d


def _height(h_km: object) -> Decimal:
    h = _dec(h_km, "altitud de la estación")
    if h < 0 or h > 3:
        raise ControlError(ControlStatus.UNSUPPORTED, "P.834 §4: fórmulas derivadas para 0 ≤ h ≤ 3 km")
    return h


def refraction_correction_deg(h_km: object, elevation_deg: object) -> Decimal:
    """τ(h, θ), ec. (9), en grados (θ: ángulo aparente)."""
    h, t = _height(h_km), _dec(elevation_deg, "elevación")
    c = make_context()
    den = (Decimal("1.314") + Decimal("0.6437") * t + Decimal("0.02869") * t * t
           + h * (Decimal("0.2305") + Decimal("0.09428") * t + Decimal("0.01096") * t * t)
           + Decimal("0.008583") * h * h)
    den = c.plus(den)
    if den <= 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "P.834 ec. (9): denominador ≤ 0 fuera de dominio")
    return c.divide(1, den)


def _tau_s(h: Decimal, t0: Decimal) -> Decimal:
    c = make_context()
    den = c.plus(Decimal("1.728") + Decimal("0.5411") * t0 + Decimal("0.03723") * t0 * t0
                 + h * (Decimal("0.1815") + Decimal("0.06272") * t0 + Decimal("0.01380") * t0 * t0)
                 + h * h * (Decimal("0.01727") + Decimal("0.008288") * t0))
    if den <= 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "P.834 ec. (14): denominador ≤ 0 fuera de dominio")
    return c.divide(1, den)


def grazing_angle_deg(h_km: object) -> Decimal:
    """θm, ec. (10): −arccos[r/(r+h) · n(0)/n(h)], en grados."""
    h = _height(h_km)
    c = make_context()
    n0 = 1 + _A
    nh = c.add(1, c.multiply(_A, c.exp(-_B * h)))
    x = c.multiply(c.divide(_R_KM, _R_KM + h), c.divide(n0, nh))
    if x > 1:
        x = Decimal(1)
    return -c.multiply(decimal_acos(x), c.divide(180, decimal_pi()))


@dataclass(frozen=True)
class ApparentElevation:
    station_height_km: Decimal
    free_space_elevation_deg: Decimal
    apparent_elevation_deg: Decimal
    refraction_deg: Decimal
    grazing_angle_deg: Decimal
    checks: tuple[Check, ...]

    @property
    def apparent_elevation_mrad(self) -> Decimal:
        c = make_context()
        return c.multiply(c.divide(c.multiply(self.apparent_elevation_deg, decimal_pi()), 180), 1000)

    @property
    def verified(self) -> bool:
        return all(ch.passed for ch in self.checks)


def _solve_eq12(h: Decimal, t0: Decimal) -> Decimal:
    lo, hi = t0, t0 + 3
    for _ in range(200):
        mid = (lo + hi) / 2
        if mid - refraction_correction_deg(h, mid) < t0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def apparent_elevation(*, station_height_km: object, free_space_elevation_deg: object) -> ApparentElevation:
    """Pasos 1-3 de §4.4: visibilidad (ec. 11) y θ = θ0 + τs(h, θ0) (ecs. 13-14)."""
    h = _height(station_height_km)
    t0 = _dec(free_space_elevation_deg, "elevación en espacio libre")
    if t0 > 90:
        raise ControlError(ControlStatus.INVALID, "elevación > 90°")
    tm = grazing_angle_deg(h)
    if t0 < tm - refraction_correction_deg(h, tm):
        raise ControlError(ControlStatus.UNSUPPORTED, "P.834 ec. (11): satélite no visible (bajo el horizonte)")
    ts = _tau_s(h, t0)
    th = t0 + ts
    checks = (compare_abs("ec. (12) resuelta frente a ecs. (13)-(14)", th, _solve_eq12(h, t0), EQ12_TOL_DEG),)
    return ApparentElevation(h, t0, th, ts, tm, checks)
