# SPDX-License-Identifier: MIT
"""Lluvia, gases y ruido de cielo de un enlace con una estación en tierra, con los métodos de la UIT-R.

Junta los del motor: altura de lluvia (P.839), lluvia en trayecto oblicuo (P.618 §2.2.1.1), gases con los datos de
superficie (P.676, anexo 2) y ruido de cielo (P.618 §3). Aquí la intensidad de lluvia R0,01 es un dato, y no hay nubes ni
centelleo; con los mapas de la UIT, ``aero_maps``."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.satcom.gases import slant_gas_attenuation_instantaneous
from academic_core.domain.circuits.satcom.propagation import slant_path_rain_attenuation
from academic_core.domain.circuits.satcom.rain_height import rain_height
from academic_core.domain.circuits.satcom.sky_noise import mean_radiating_temperature_k, sky_noise_temperature_k

#: inclinación del campo eléctrico respecto a la horizontal; en circular, 45° (P.838)
TILTS = {"horizontal": Decimal(0), "vertical": Decimal(90), "circular": Decimal(45)}
ZERO_CELSIUS = Decimal("273.15")


@dataclass(frozen=True)
class Site:
    """La estación y su atmósfera."""

    latitude_deg: Decimal
    longitude_deg: Decimal
    height_km: Decimal
    r001_mm_h: Decimal
    elevation_deg: Decimal
    polarization: str
    availability_percent: Decimal
    pressure_hpa: Decimal = Decimal("1013.25")
    temperature_c: Decimal = Decimal(15)
    vapour_g_m3: Decimal = Decimal("7.5")


@dataclass(frozen=True)
class PathLoss:
    frequency_ghz: Decimal
    rain_height_km: Decimal
    specific_rain_db_km: Decimal
    effective_length_km: Decimal
    rain_001_db: Decimal              # la superada el 0,01 % del año
    rain_db: Decimal
    gas_db: Decimal
    sky_clear_k: Decimal
    sky_rain_k: Decimal
    note: str

    @property
    def total_db(self) -> Decimal:
        return self.rain_db + self.gas_db


def path_loss(site: Site, frequency_ghz: Decimal) -> PathLoss:
    """Lo que se pierde a esa frecuencia con el tiempo que hace el ``100 − disponibilidad`` % del año."""
    if site.polarization not in TILTS:
        raise ValueError(f"Polarización desconocida: {site.polarization}")
    if not 95 <= site.availability_percent <= Decimal("99.999"):
        raise ValueError("La disponibilidad tiene que estar entre 95 % y 99,999 %: fuera de ahí el método de la UIT no vale")
    height = rain_height(latitude_deg=site.latitude_deg, longitude_deg=site.longitude_deg).rain_height_km
    rain = slant_path_rain_attenuation(
        latitude_deg=site.latitude_deg, station_height_km=site.height_km, frequency_ghz=frequency_ghz,
        elevation_deg=site.elevation_deg, tilt_deg=TILTS[site.polarization],
        percentage=100 - site.availability_percent, rain_height_km=height, r001_mm_h=site.r001_mm_h)
    kelvin = site.temperature_c + ZERO_CELSIUS
    gas = slant_gas_attenuation_instantaneous(
        frequency_ghz=frequency_ghz, total_pressure_hpa=site.pressure_hpa, temperature_k=kelvin,
        vapour_density_g_m3=site.vapour_g_m3, elevation_deg=site.elevation_deg).total_db
    return PathLoss(
        frequency_ghz=frequency_ghz, rain_height_km=height,
        specific_rain_db_km=rain.specific.gamma_db_km if rain.specific else Decimal(0),
        effective_length_km=rain.effective_length_km, rain_001_db=rain.a001_db, rain_db=rain.attenuation_db, gas_db=gas,
        sky_clear_k=sky_noise_temperature_k(gas, mean_radiating_temperature_k(kelvin)),
        sky_rain_k=sky_noise_temperature_k(gas + rain.attenuation_db), note=rain.zero_reason)
