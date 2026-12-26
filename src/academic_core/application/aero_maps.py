# SPDX-License-Identifier: MIT
"""La atmósfera de un sitio con los mapas oficiales de la UIT-R: gases, nubes, lluvia y centelleo (P.618 § 2.5).

Los mapas no vienen con la app: se descargan de itu.int al pedirlo, y se comprueba su huella. El cálculo es
``satcom.total_location``, el que se contrasta con los ejemplos oficiales en ``test_aero_propagacion_total_desde_lat_lon.py``."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from academic_core.application.aero_propagation import TILTS, Site
from academic_core.domain.circuits.satcom.climatic_maps import p2145_grid
from academic_core.domain.circuits.satcom.cloud_maps import p840_grid
from academic_core.domain.circuits.satcom.rain_location import rain_attenuation_at_location
from academic_core.domain.circuits.satcom.rain_rate import p837_mt_grid
from academic_core.domain.circuits.satcom.refractivity_maps import p453_grid
from academic_core.domain.circuits.satcom.sky_noise import sky_noise_temperature_k
from academic_core.domain.circuits.satcom.surface_temperature import p1510_grid
from academic_core.domain.circuits.satcom.total_location import total_attenuation_at_location
from academic_core.infrastructure import itu_maps as M

_MT = "R-REC-P.837-7-Maps.zip/P.837_MT_Maps.zip/MT_Month{:02d}.TXT"
_NWET = "P.453_NWET_Maps.zip/P.453_NWET_Maps_Annual.zip/NWET_Annual_50.TXT"
_SCALE = {"P": "PSCH", "T": "TSCH", "RHO": "VSCH", "V": "VSCH"}
#: con una disponibilidad del 95 % o más, gases y nubes se toman siempre al 5 % (ecs. 67 y 68): bastan esos mapas
NEEDS = {
    "p1510-1": tuple(f"T_Month{m:02d}.TXT" for m in range(1, 13)),
    "p840-9-annual": ("L_5.TXT",),
    "p2145-annual": (*(f"{q}_Annual.zip/{q}_{s}.TXT" for q in "PT" for s in ("5", "mean")), "RHO_Annual.zip/RHO_5.TXT", "RHO_Annual.zip/RHO_mean.TXT",
                     "V_Annual.zip/V_5.TXT", *(f"{q}_Annual.zip/{s}.TXT" for q, s in _SCALE.items()), "P_Annual.zip/Z_ground.TXT"),
    "p453-14": (_NWET,),
    "p837-7": tuple(_MT.format(m) for m in range(1, 13)),
}
#: lo que pesa cada descarga y lo que se queda en el disco, en MB (medido el 2026-12-24)
SIZES_MB = {"p1510-1": 3, "p840-9-annual": 17, "p2145-annual": 190, "p453-14": 249, "p837-7": 361}
DISK_MB = 195


class MapsMissing(ValueError):
    """Faltan los mapas, o no se han podido descargar."""


@dataclass(frozen=True)
class MapLoss:
    frequency_ghz: Decimal
    r001_mm_h: Decimal
    rain_height_km: Decimal
    gas_db: Decimal
    cloud_db: Decimal
    rain_db: Decimal
    scintillation_db: Decimal
    total_db: Decimal
    sky_rain_k: Decimal

    @property
    def weather_db(self) -> Decimal:
        """Lluvia, nubes y centelleo juntos: no se suman uno a uno (ec. 66)."""
        return self.total_db - self.gas_db


def ready() -> bool:
    return M.has(NEEDS)


def pending_mb() -> int:
    """Lo que falta por descargar."""
    return sum(size for name, size in SIZES_MB.items() if not M.has({name: NEEDS[name]}))


def fetch(progress=lambda _done: None, stopped=lambda: False) -> bool:
    """Descarga los que falten; falso si se ha parado. Los que ya estén enteros se conservan."""
    try:
        M.fetch(NEEDS, progress, stopped)
    except M.ItuMapsStopped:
        return False
    except M.ItuMapsUnavailable as exc:
        raise MapsMissing("No se han podido descargar los mapas de la UIT. Comprueba la conexión y vuelve a intentarlo: "
                          "se sigue por donde se quedó.") from exc
    except M.ItuMapsError as exc:
        raise MapsMissing("La UIT ha cambiado alguno de sus mapas y no coincide con el que se ha comprobado, así que no se "
                          "usa.") from exc
    return True


@lru_cache(maxsize=2)
def _grids(latitude_deg: Decimal, _root: str) -> dict:
    """Los mapas, solo con las filas cerca de esa latitud."""
    if not ready():
        raise MapsMissing("Faltan los mapas de la UIT: hay que descargarlos")

    def read(dataset: str, member: str, make, *more):
        return make(M.read_member_text(dataset, member, download=False), *more).keep_near(latitude_deg)

    def p2145(member: str):
        return read("p2145-annual", member, p2145_grid, member)

    def at(percent: int, grid) -> M.LazyGrids:
        """El motor pide mapas de varios porcentajes; solo está el que usa, y pedir otro es un error."""
        def other():
            raise MapsMissing("Ese mapa de la UIT no se ha descargado")
        return M.LazyGrids({Decimal(percent): lambda: grid, Decimal(99): other})
    fields = {(q, "mean"): p2145(f"{q}_Annual.zip/{q}_mean.TXT") for q in ("P", "T", "RHO")}
    fields |= {(q, "scale_height"): p2145(f"{q}_Annual.zip/{s}.TXT") for q, s in _SCALE.items()}
    fields["z_ground"] = p2145("P_Annual.zip/Z_ground.TXT")
    return {
        "mt_grids": tuple(read("p837-7", _MT.format(m), p837_mt_grid, m) for m in range(1, 13)),
        "temperature_monthly_grids": tuple(read("p1510-1", f"T_Month{m:02d}.TXT", p1510_grid, f"P.1510 mes {m}") for m in range(1, 13)),
        "p2145_annual": {"fields": fields, "exceeded": {q: at(5, p2145(f"{q}_Annual.zip/{q}_5.TXT")) for q in ("P", "T", "RHO", "V")}},
        "cloud_l_grids": at(5, read("p840-9-annual", "L_5.TXT", p840_grid, "P.840 L 5 %")),
        "nwet_grids": at(50, read("p453-14", _NWET, p453_grid, "P.453 N_wet 50 %")),
    }


def path_loss(site: Site, frequency_ghz: Decimal, diameter_m: Decimal, efficiency: Decimal) -> MapLoss:
    """Lo que se pierde el ``100 − disponibilidad`` % del año, con el clima de los mapas. ``site.r001_mm_h`` y su atmósfera
    no se usan."""
    if not 95 <= site.availability_percent <= Decimal("99.999"):
        raise ValueError("La disponibilidad tiene que estar entre 95 % y 99,999 %: fuera de ahí el método de la UIT no vale")
    if not -90 <= site.latitude_deg <= 90 or not -180 <= site.longitude_deg <= 180:
        raise ValueError("La latitud va de −90° a 90° y la longitud de −180° a 180°")
    if not 4 <= frequency_ghz <= 55:
        raise ValueError("Con los mapas, la frecuencia tiene que estar entre 4 y 55 GHz: fuera de ahí el centelleo de la UIT no vale")
    if not 5 <= site.elevation_deg <= 90:
        raise ValueError("Con los mapas, la elevación tiene que estar entre 5° y 90°")
    try:
        grids = _grids(site.latitude_deg, str(M.cache_root()))
    except M.ItuMapsError as exc:               # un fichero dañado: ya se ha borrado y se vuelve a pedir
        raise MapsMissing("Un mapa de la UIT estaba dañado. Vuelve a descargarlo.") from exc
    where = dict(latitude_deg=site.latitude_deg, longitude_deg=site.longitude_deg, frequency_ghz=frequency_ghz,
                 tilt_deg=TILTS[site.polarization], percentage=100 - site.availability_percent, elevation_deg=site.elevation_deg,
                 station_height_km=site.height_km)
    got = total_attenuation_at_location(**where, antenna_diameter_m=diameter_m, antenna_efficiency=efficiency, **grids)
    rain = rain_attenuation_at_location(**where, mt_grids=grids["mt_grids"], temperature_monthly_grids=grids["temperature_monthly_grids"])
    return MapLoss(frequency_ghz=frequency_ghz, r001_mm_h=rain.r001_mm_h, rain_height_km=rain.rain_height_km, gas_db=got.gas.total_db,
                   cloud_db=got.cloud_db, rain_db=got.rain_db, scintillation_db=got.scintillation_db, total_db=got.total_db,
                   sky_rain_k=sky_noise_temperature_k(got.gas.total_db + got.cloud_db + got.rain_db))     # § 3: sin el centelleo


__all__ = ["DISK_MB", "MapLoss", "MapsMissing", "NEEDS", "SIZES_MB", "fetch", "path_loss", "pending_mb", "ready"]
