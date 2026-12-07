"""Atenuación total P.618-14 §2.5 desde (lat, lon) con los mapas oficiales (``ae-total-location/3``).

Cadena (todo lo calcula el motor a partir de la posición y del enlace):
- hs: dato local (``station_height_km``) o, si no lo hay, P.1511-3 (TOPO, bicúbica; m → km); el mismo
  hs se usa para escalar P.2145 y para la lluvia.
- AG(p): P.676-13 Anexo 2 §2.2 (``gases.slant_gas_attenuation_statistical``) con las medias de Ps, Ts
  y ρws y los valores Ps, Ts, ρws, Vs excedidos el p % de P.2145-0 a la altura hs; ec. (68):
  AG(p) = AG(5 %) para p < 5 %.
- AC(p): P.840-9 ec. (13) con L(p) de los mapas anuales; ec. (67): AC(p) = AC(5 %) para p < 5 %.
- AR(p): P.618-14 §2.2.1.1 con R0,01 de P.837-7, hR de P.839-4 y hs de P.1511-3
  (``rain_location.rain_attenuation_at_location``); solo entra para p ≤ 5 % (ec. 65).
- AS(p): P.618-14 §2.4.1 con N_wet mediano (50 %) de P.453-14; como §2.5 pide A_S(p) «por la ec. (49)»
  de 50 % a 0,001 %, la ec. (48) se aplica también por debajo de 0,01 % (versión 2; la 1 fallaba cerrado ahí).
- AT(p): ecs. (65)-(66) (``propagation.total_attenuation``).
- θ: dato o (versión 3) calculado para un GSO en ``satellite_longitude_deg`` (P.1511-3 §3,
  ``look_angles.gso_look_angles``, estación a hs sobre el elipsoide).

Dominio: el de cada pieza (p de 0,001 % a 50 %; el centelleo exige θ ≥ 5° y 4-55 GHz;
fuera de eso falla cerrado con el error de la pieza). Dominio puro: recibe rejillas ya leídas.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.climatic_maps import surface_exceeded, surface_statistic
from academic_core.domain.circuits.satcom.cloud_maps import cloud_liquid_water_exceeded
from academic_core.domain.circuits.satcom.gases import SlantGasStatistical, slant_gas_attenuation_statistical
from academic_core.domain.circuits.satcom.itu_grid import _dec
from academic_core.domain.circuits.satcom.look_angles import elevation_from_statement
from academic_core.domain.circuits.satcom.propagation import (
    cloud_attenuation, scintillation_fade_depth, total_attenuation,
)
from academic_core.domain.circuits.satcom.rain_location import rain_attenuation_at_location
from academic_core.domain.circuits.satcom.refractivity_maps import wet_refractivity_exceeded
from academic_core.domain.circuits.satcom.topography import topographic_height_m

ENGINE_VERSION = "ae-total-location/3"

_D = Decimal
_FIVE = _D(5)


@dataclass(frozen=True)
class TotalAttenuationAtLocation:
    station_height_km: Decimal          # hs (local o P.1511)
    gas: SlantGasStatistical            # AG con p_g = máx(p, 5 %)
    liquid_water_kg_m2: Decimal         # L(máx(p, 5 %))
    cloud_db: Decimal                   # AC
    rain_db: Decimal | None             # AR (None si p > 5 %: no entra)
    n_wet: Decimal                      # N_wet mediano
    scintillation_db: Decimal           # AS
    total_db: Decimal                   # AT
    elevation_deg: Decimal | None = None    # θ usado (dato o calculado)


def _p2145_gas_inputs(p2145: Mapping, p_gas: Decimal, lat: Decimal, lon: Decimal, hs: Decimal) -> dict:
    try:
        fields = p2145["fields"]
        exceeded = p2145["exceeded"]
        z = fields["z_ground"]
    except (KeyError, TypeError):
        raise ControlError(ControlStatus.INVALID, "P.2145: se esperan {'fields', 'exceeded'} de los mapas anuales")
    common = dict(z_ground_grid=z, latitude_deg=lat, longitude_deg=lon, altitude_km=hs)
    mean = {q: surface_statistic(quantity=q, statistic="mean", grid=fields[(q, "mean")],
                                 scale_height_grid=fields[(q, "scale_height")], **common) for q in ("P", "T", "RHO")}
    at_p = {q: surface_exceeded(quantity=q, probability_grids=exceeded[q],
                                scale_height_grid=fields[(q, "scale_height")], probability_percent=p_gas, **common)
            for q in ("P", "T", "RHO", "V")}
    return dict(mean_pressure_hpa=mean["P"], mean_temperature_k=mean["T"], mean_vapour_density_g_m3=mean["RHO"],
                pressure_p_hpa=at_p["P"], temperature_p_k=at_p["T"], vapour_density_p_g_m3=at_p["RHO"],
                integrated_vapour_p_kg_m2=at_p["V"])


def total_attenuation_at_location(*, latitude_deg: object, longitude_deg: object, frequency_ghz: object,
                                  tilt_deg: object, percentage: object,
                                  antenna_diameter_m: object, antenna_efficiency: object,
                                  elevation_deg: object = None, satellite_longitude_deg: object = None,
                                  topo_grid=None, station_height_km: object = None,
                                  mt_grids: tuple, temperature_monthly_grids: tuple,
                                  p2145_annual: Mapping, cloud_l_grids: Mapping,
                                  nwet_grids: Mapping) -> TotalAttenuationAtLocation:
    """AT(p) y sus componentes en (lat, lon). Mapas: ``topo_grid`` (P.1511 TOPO), ``mt_grids`` (P.837 MT),
    ``temperature_monthly_grids`` (P.1510), ``p2145_annual`` (``load_p2145_annual``), ``cloud_l_grids``
    (P.840 L anual, {p → ItuGrid}) y ``nwet_grids`` (P.453 N_wet anual, {p → ItuGrid})."""
    lat = _dec(latitude_deg, "latitud")
    lon = _dec(longitude_deg, "longitud")
    p = _dec(percentage, "porcentaje")
    if p < _D("0.001") or p > 50:
        raise ControlError(ControlStatus.UNSUPPORTED, "P.618-14 §2.5 solo vale para 0,001 % ≤ p ≤ 50 %")
    ctx = make_context()
    if station_height_km is not None:
        hs = _dec(station_height_km, "altura de la estación")
    elif topo_grid is None:
        raise ControlError(ControlStatus.INVALID, "se necesita hs local o el mapa TOPO de P.1511")
    else:
        hs = ctx.divide(topographic_height_m(topo_grid=topo_grid, latitude_deg=lat, longitude_deg=lon), 1000)
    elevation_deg = elevation_from_statement(elevation_deg=elevation_deg,
                                             satellite_longitude_deg=satellite_longitude_deg,
                                             latitude_deg=lat, longitude_deg=lon, height_km=hs)
    p_low = max(p, _FIVE)                                       # ecs. (67)-(68)
    gas = slant_gas_attenuation_statistical(frequency_ghz=frequency_ghz, elevation_deg=elevation_deg,
                                            **_p2145_gas_inputs(p2145_annual, p_low, lat, lon, hs))
    lw = cloud_liquid_water_exceeded(probability_grids=cloud_l_grids, probability_percent=p_low,
                                     latitude_deg=lat, longitude_deg=lon)
    ac = cloud_attenuation(frequency_ghz, elevation_deg, lw)
    rain = None
    if p <= _FIVE:
        rain = rain_attenuation_at_location(latitude_deg=lat, longitude_deg=lon, frequency_ghz=frequency_ghz,
                                            elevation_deg=elevation_deg, tilt_deg=tilt_deg, percentage=p,
                                            mt_grids=mt_grids, temperature_monthly_grids=temperature_monthly_grids,
                                            station_height_km=hs).attenuation.attenuation_db
    nwet = wet_refractivity_exceeded(probability_grids=nwet_grids, probability_percent=_D(50),
                                     latitude_deg=lat, longitude_deg=lon)
    scint = scintillation_fade_depth(frequency_ghz=frequency_ghz, elevation_deg=elevation_deg,
                                     antenna_diameter_m=antenna_diameter_m, antenna_efficiency=antenna_efficiency,
                                     percentage=p, n_wet=nwet, total_attenuation_range=True).fade_depth_db
    at = total_attenuation(percentage=p, gas_db=gas.total_db, cloud_db=ac,
                           rain_db=rain if rain is not None else _D(0), scintillation_db=scint)
    return TotalAttenuationAtLocation(hs, gas, lw, ac, rain, nwet, scint, at, elevation_deg)
