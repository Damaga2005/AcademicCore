"""Centelleo a θ < 5° desde el emplazamiento, P.618-14 §2.4.2 y §2.4.3 (``ae-scint-site/1``).

Cierra lo que ``scintillation_deep_fade`` y ``scintillation_shallow_fade`` toman como dato:
- la altitud h sale del mapa TOPO de P.1511;
- θ (aparente) sale de θ0 en espacio libre por P.834 §4;
- θ2 es el ángulo aparente de 5° (§2.4.3, paso 5, P.834 ec. 12/13);
- A2 es A_s(p) de §2.4.1 a 5° en espacio libre (§2.4.3, paso 3), con Nwet mediano anual de los
  mapas de P.453 §2.2 (p = 50 %).

pL y C0 siguen siendo datos: pL es la columna de entrada de la hoja oficial y C0 viene de la
Tabla 3, según el tipo de trayecto.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.orbital.transfers import require_verified
from academic_core.domain.circuits.satcom.propagation import (
    DeepScintillation,
    ShallowScintillation,
    scintillation_deep_fade,
    scintillation_fade_depth,
    scintillation_shallow_fade,
)
from academic_core.domain.circuits.satcom.refraction import ApparentElevation, apparent_elevation
from academic_core.domain.circuits.satcom.refractivity_maps import wet_refractivity_exceeded
from academic_core.domain.circuits.satcom.topography import topographic_height_m

ENGINE_VERSION = "ae-scint-site/1"


def _site_height_km(topo_grid, lat, lon) -> Decimal:
    h_m = topographic_height_m(topo_grid=topo_grid, latitude_deg=lat, longitude_deg=lon)
    return max(Decimal(0), h_m / 1000)   # P.834 §4: 0 ≤ h; bajo el nivel del mar se toma 0


def _apparent(topo_grid, lat, lon, theta0) -> ApparentElevation:
    res = apparent_elevation(station_height_km=_site_height_km(topo_grid, lat, lon),
                             free_space_elevation_deg=theta0)
    require_verified(res.checks, "P.834 ángulo aparente")
    return res


@dataclass(frozen=True)
class SiteDeepScintillation:
    apparent: ApparentElevation
    deep: DeepScintillation


def scintillation_deep_fade_at_site(*, latitude_deg: object, longitude_deg: object, p_l_percent: object,
                                    c0: object, frequency_ghz: object, free_space_elevation_deg: object,
                                    percentage: object, topo_grid, worst_month: bool = False) -> SiteDeepScintillation:
    """§2.4.2 con el paso 1 hecho por el motor (P.834 §4 y altitud de P.1511)."""
    app = _apparent(topo_grid, latitude_deg, longitude_deg, free_space_elevation_deg)
    deep = scintillation_deep_fade(latitude_deg=latitude_deg, p_l_percent=p_l_percent, c0=c0,
                                   frequency_ghz=frequency_ghz, apparent_elevation_deg=app.apparent_elevation_deg,
                                   percentage=percentage, worst_month=worst_month)
    return SiteDeepScintillation(app, deep)


@dataclass(frozen=True)
class SiteShallowScintillation:
    apparent: ApparentElevation
    apparent_5deg: ApparentElevation
    n_wet: Decimal
    a2_db: Decimal
    shallow: ShallowScintillation


def scintillation_shallow_fade_at_site(*, latitude_deg: object, longitude_deg: object, p_l_percent: object,
                                       c0: object, frequency_ghz: object, free_space_elevation_deg: object,
                                       percentage: object, antenna_diameter_m: object, antenna_efficiency: object,
                                       topo_grid, nwet_grids, worst_month: bool = False) -> SiteShallowScintillation:
    """§2.4.3 completo: A2 (paso 3) y θ2 (paso 5) los calcula el motor."""
    app = _apparent(topo_grid, latitude_deg, longitude_deg, free_space_elevation_deg)
    app5 = _apparent(topo_grid, latitude_deg, longitude_deg, Decimal(5))
    nw = wet_refractivity_exceeded(probability_grids=nwet_grids, probability_percent=50,
                                   latitude_deg=latitude_deg, longitude_deg=longitude_deg)
    a2 = scintillation_fade_depth(frequency_ghz=frequency_ghz, elevation_deg=5, antenna_diameter_m=antenna_diameter_m,
                                  antenna_efficiency=antenna_efficiency, percentage=percentage,
                                  n_wet=nw).fade_depth_db
    sh = scintillation_shallow_fade(latitude_deg=latitude_deg, p_l_percent=p_l_percent, c0=c0,
                                    frequency_ghz=frequency_ghz, apparent_elevation_deg=app.apparent_elevation_deg,
                                    percentage=percentage, antenna_diameter_m=antenna_diameter_m,
                                    antenna_efficiency=antenna_efficiency, a2_db=a2,
                                    theta2_mrad=app5.apparent_elevation_mrad, worst_month=worst_month)
    return SiteShallowScintillation(app, app5, nw, a2, sh)
