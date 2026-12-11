# SPDX-License-Identifier: MIT
"""Temperatura de cielo por atenuación Tm(1-10^(-A/10)): oráculo float (sin caso oficial).

El motor calcula en Decimal (``satcom.link_problems.sky_temperature_from_attenuation_k``);
aquí se comprueba contra la transcripción float, los límites A = 0 y A -> infinito, la
monotonía y la linealidad en Tm, y una cadena de enunciado (atenuación uniforme de lluvia ->
temperatura de cielo). No hay ejercicio oficial: RU-07 pasa de HUECO a PARCIAL (solo la
componente de cielo por absorción; suelo/spillover, cósmica y Sol siguen sin modelo).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def _sky_float(tm: float, a_db: float) -> float:
    return tm * (1 - 10 ** (-a_db / 10))


def test_valores_contra_oraculo_float():
    for tm, a in ((280, 3), (260, D("0.5")), (290, 10), (275, D("1.4"))):
        got = LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=tm, attenuation_db=a)
        assert abs(float(got) - _sky_float(float(tm), float(a))) <= 1e-12 * float(tm), (tm, a)


def test_limites_y_propiedades():
    # Sin atenuación no hay emisión de cielo; con atenuación enorme T tiende a Tm.
    assert LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=280, attenuation_db=0) == 0
    huge = LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=280, attenuation_db=1000)
    assert abs(huge - 280) < D("1E-40")
    # Monótona creciente en A y lineal en Tm.
    vals = [LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=270, attenuation_db=a)
            for a in (0, 1, 3, 10, 30)]
    assert vals == sorted(vals)
    t1 = LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=200, attenuation_db=3)
    t2 = LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=400, attenuation_db=3)
    assert abs(float(t2) - 2 * float(t1)) <= 1e-12 * float(t2)


def test_cadena_de_enunciado_lluvia_uniforme_y_cielo():
    # Datos de enunciado (los de NPTEL S4-P3): γ = 1,4 dB/km, lluvia hasta 3 km, elevación 35°.
    a_db = LP.rain_attenuation_uniform_db(specific_attenuation_db_km=D("1.4"), rain_height_km=3,
                                          elevation_deg=35, station_height_km=0)
    t_sky = LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=280, attenuation_db=a_db)
    a_float = 1.4 * 3 / math.sin(math.radians(35))
    expected = _sky_float(280.0, a_float)
    assert abs(float(t_sky) - expected) <= 1e-9 * expected


@pytest.mark.parametrize("call", [
    lambda: LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=0, attenuation_db=3),
    lambda: LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=D("-280"), attenuation_db=3),
    lambda: LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=280, attenuation_db=D("-1")),
    lambda: LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=280.0, attenuation_db=3),
    lambda: LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=280, attenuation_db=True),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()