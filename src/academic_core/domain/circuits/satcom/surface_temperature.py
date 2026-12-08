"""Temperatura media en superficie, Rec. ITU-R P.1510-1 (``ae-surface-temperature/1``).

Mapas de la Recomendación (anual y doce mensuales, K, a 2 m): rejilla de 0,75°, latitud de
−90° a 90° (fila 0 = 90° S) y longitud de −180° a 180°; valor en un punto por bilineal
(P.1144 Anexo 1 §1b) con ``itu_grid``. Dominio puro: el texto de los mapas llega de fuera
(``infrastructure.itu_maps``).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid

ENGINE_VERSION = "ae-surface-temperature/1"

_KELVIN = Decimal("273.15")


def p1510_grid(text: str, name: str) -> ItuGrid:
    return ItuGrid(text=text, lat_first=-90, lat_step=Decimal("0.75"), lon_first=-180, lon_step=Decimal("0.75"),
                   rows=241, columns=481, name=name)


@dataclass(frozen=True)
class SurfaceTemperature:
    annual_k: Decimal
    monthly_k: tuple
    monthly_c: tuple


def surface_temperature(*, annual: ItuGrid, monthly: tuple, latitude_deg: object,
                        longitude_deg: object) -> SurfaceTemperature:
    """P.1510-1: T anual y T_ii mensuales (K, y °C = K − 273,15) en (lat, lon)."""
    if not isinstance(annual, ItuGrid) or not isinstance(monthly, tuple) or len(monthly) != 12 \
            or not all(isinstance(g, ItuGrid) for g in monthly):
        raise ControlError(ControlStatus.INVALID, "P.1510: un mapa anual y doce mensuales")
    ctx = make_context()
    ta = annual.interpolate(latitude_deg, longitude_deg)
    tm = tuple(g.interpolate(latitude_deg, longitude_deg) for g in monthly)
    return SurfaceTemperature(ta, tm, tuple(ctx.subtract(t, _KELVIN) for t in tm))
