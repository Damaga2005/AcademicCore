"""Atenuación por lluvia en trayecto oblicuo desde lat/lon, P.618-14 §2.2.1.1 (``ae-rain-location/1``).

Encadena los motores ya validados por separado: h_s de P.1511-3 (mapa TOPO, m → km), h_R de
P.839-4 (h0 + 0,36 km) y R0,01 de P.837-7 Anexo 1 completo (MT_ii de P.837-7 y T_ii de P.1510-1,
p = 0,01 %), y llama a ``propagation.slant_path_rain_attenuation``. f, θ, τ y p siguen siendo
datos del enunciado (θ no se calcula: ver la documentación de validación).
Dominio puro: los mapas llegan como ``ItuGrid`` desde ``infrastructure.itu_maps``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.propagation import SlantRainAttenuation, slant_path_rain_attenuation
from academic_core.domain.circuits.satcom.rain_height import rain_height
from academic_core.domain.circuits.satcom.rain_rate import rain_rate_at_location
from academic_core.domain.circuits.satcom.topography import topographic_height_m

ENGINE_VERSION = "ae-rain-location/1"


@dataclass(frozen=True)
class RainAttenuationAtLocation:
    station_height_km: Decimal      # h_s (P.1511-3)
    rain_height_km: Decimal         # h_R (P.839-4)
    r001_mm_h: Decimal              # R0,01 (P.837-7, Anexo 1 completo)
    attenuation: SlantRainAttenuation


def rain_attenuation_at_location(*, latitude_deg: object, longitude_deg: object, frequency_ghz: object,
                                 elevation_deg: object, tilt_deg: object, percentage: object,
                                 mt_grids: tuple, temperature_monthly_grids: tuple,
                                 topo_grid) -> RainAttenuationAtLocation:
    """A_p desde (lat, lon) con los mapas oficiales de P.837-7, P.1510-1, P.839-4 y P.1511-3."""
    hs_m = topographic_height_m(topo_grid=topo_grid, latitude_deg=latitude_deg, longitude_deg=longitude_deg)
    hs = make_context().divide(hs_m, 1000)
    hr = rain_height(latitude_deg=latitude_deg, longitude_deg=longitude_deg).rain_height_km
    r001 = rain_rate_at_location(probability_percent=Decimal("0.01"), latitude_deg=latitude_deg,
                                 longitude_deg=longitude_deg, mt_grids=mt_grids,
                                 temperature_monthly_grids=temperature_monthly_grids).rain_rate_mm_h
    att = slant_path_rain_attenuation(latitude_deg=latitude_deg, station_height_km=hs, frequency_ghz=frequency_ghz,
                                      elevation_deg=elevation_deg, tilt_deg=tilt_deg, percentage=percentage,
                                      rain_height_km=hr, r001_mm_h=r001)
    return RainAttenuationAtLocation(hs, hr, r001, att)
