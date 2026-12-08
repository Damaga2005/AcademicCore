"""Atenuación por lluvia en trayecto oblicuo desde lat/lon, P.618-14 §2.2.1.1 (``ae-rain-location/3``).

Encadena los motores ya validados por separado: h_s de P.1511-3 (mapa TOPO, m → km), h_R de
P.839-4 (h0 + 0,36 km) y R0,01 de P.837-7 Anexo 1 completo (MT_ii de P.837-7 y T_ii de P.1510-1,
p = 0,01 %), y llama a ``propagation.slant_path_rain_attenuation``. f, τ y p son datos del enunciado;
θ es dato o (versión 3) se calcula para un GSO en ``satellite_longitude_deg`` con P.1511-3 §3
(``look_angles.gso_look_angles``, estación a h_s sobre el elipsoide).
h_s puede darse como dato local (``station_height_km``); entonces no se usa el mapa TOPO.
Dominio puro: los mapas llegan como ``ItuGrid`` desde ``infrastructure.itu_maps``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.itu_grid import _dec
from academic_core.domain.circuits.satcom.look_angles import elevation_from_statement
from academic_core.domain.circuits.satcom.propagation import SlantRainAttenuation, slant_path_rain_attenuation
from academic_core.domain.circuits.satcom.rain_height import rain_height
from academic_core.domain.circuits.satcom.rain_rate import rain_rate_at_location
from academic_core.domain.circuits.satcom.topography import topographic_height_m

ENGINE_VERSION = "ae-rain-location/3"


@dataclass(frozen=True)
class RainAttenuationAtLocation:
    station_height_km: Decimal      # h_s (P.1511-3 o dato local)
    rain_height_km: Decimal         # h_R (P.839-4)
    r001_mm_h: Decimal              # R0,01 (P.837-7, Anexo 1 completo)
    attenuation: SlantRainAttenuation
    elevation_deg: Decimal | None = None    # θ usado (dato o calculado)


def rain_attenuation_at_location(*, latitude_deg: object, longitude_deg: object, frequency_ghz: object,
                                 tilt_deg: object, percentage: object,
                                 mt_grids: tuple, temperature_monthly_grids: tuple,
                                 elevation_deg: object = None, satellite_longitude_deg: object = None,
                                 topo_grid=None, station_height_km: object = None) -> RainAttenuationAtLocation:
    """A_p desde (lat, lon) con los mapas oficiales de P.837-7, P.1510-1, P.839-4 y P.1511-3
    (h_s de ``station_height_km`` si es dato local; si no, del mapa TOPO de P.1511-3)."""
    if station_height_km is not None:
        hs = _dec(station_height_km, "altura de la estación")
    elif topo_grid is None:
        raise ControlError(ControlStatus.INVALID, "se necesita h_s local o el mapa TOPO de P.1511")
    else:
        hs_m = topographic_height_m(topo_grid=topo_grid, latitude_deg=latitude_deg, longitude_deg=longitude_deg)
        hs = make_context().divide(hs_m, 1000)
    theta = elevation_from_statement(elevation_deg=elevation_deg, satellite_longitude_deg=satellite_longitude_deg,
                                     latitude_deg=latitude_deg, longitude_deg=longitude_deg, height_km=hs)
    hr = rain_height(latitude_deg=latitude_deg, longitude_deg=longitude_deg).rain_height_km
    r001 = rain_rate_at_location(probability_percent=Decimal("0.01"), latitude_deg=latitude_deg,
                                 longitude_deg=longitude_deg, mt_grids=mt_grids,
                                 temperature_monthly_grids=temperature_monthly_grids).rain_rate_mm_h
    att = slant_path_rain_attenuation(latitude_deg=latitude_deg, station_height_km=hs, frequency_ghz=frequency_ghz,
                                      elevation_deg=theta, tilt_deg=tilt_deg, percentage=percentage,
                                      rain_height_km=hr, r001_mm_h=r001)
    return RainAttenuationAtLocation(hs, hr, r001, att, theta)
