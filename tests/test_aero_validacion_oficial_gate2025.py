# SPDX-License-Identifier: MIT
"""Validación oficial GATE 2025 (EC/AE): casos corridos por el motor.

Fuentes primarias oficiales (IIT Roorkee, gate2025.iitr.ac.in, página
question-papers.html), descargadas el 2026-12-11:
- EC.pdf SHA256 FE940ACE98711B8CB21505FA265044B23B382E649F427D2AEA933696A67932EF
- EC_Keys.pdf SHA256 F6E9DAB5223AC39B40EA829A0B036DAFE4D73D91B2020DE8F617E3104203EF04
- AE.pdf SHA256 1B7612D39AF768C3D1A950B7E59A80927E7879A80A8EC302CEA28DEBCD4B5533
- AE_Keys.pdf SHA256 72E49BDB2174D6EEE146821005DC4DAB2F20DFECF6E018A9C6CA86CD9AC734E6

Cada test transcribe solo el enunciado y contrasta con la clave (regla 11)."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.rocket import injector_thrust
from academic_core.domain.circuits.satcom.link_problems import (
    minimum_distance_from_generator_matrix,
)


def test_gate2025_ec_q33_dmin():
    # EC Q33: matriz generadora (6,3) del enunciado (filas leídas geométricamente
    # del PDF); dmin entera. Clave oficial: 3.
    dmin = minimum_distance_from_generator_matrix(("100101", "010011", "001110"))
    assert dmin == 3


def test_gate2025_ae_q53_excentricidad_dos_radios():
    # AE Q53: OF = 8000 km con θF = 0°, OG = 10000 km con θG = 60° (desde el
    # periapsis); excentricidad a 2 decimales. Clave: rango 0.66 a 0.67.
    el = P.orbita_desde_dos_radios(radius_1="8000 km", true_anomaly_1="0 deg",
                                  radius_2="10000 km", true_anomaly_2="60 deg")
    assert 0.66 <= float(el.e) <= 0.67


def test_gate2025_ae_q63_inyectores():
    # AE Q63: 800 inyectores de 4 mm, Cd = 0.65, ρ = 1000 kg/m³, Δp = 10 bar,
    # velocidad de escape 1500 m/s; empuje en kN a 1 decimal. Clave: 430 a 442.
    r = injector_thrust(injector_count=800, injector_diameter_m=D("0.004"),
                        discharge_coefficient=D("0.65"),
                        propellant_density_kg_m3=D(1000),
                        pressure_difference_pa=D(1000000),
                        exhaust_velocity_m_s=D(1500))
    assert 430.0 <= float(r.thrust_n) / 1000.0 <= 442.0


def test_gate2025_dominio():
    with pytest.raises(ControlError):  # filas de distinta longitud
        minimum_distance_from_generator_matrix(("101", "01"))
    with pytest.raises(ControlError):  # sin elipse determinada (mismo coseno)
        P.orbita_desde_dos_radios(radius_1="8000 km", true_anomaly_1="0 deg",
                                  radius_2="9000 km", true_anomaly_2="0 deg")
    with pytest.raises(ControlError):  # n.º de inyectores nulo
        injector_thrust(injector_count=0, injector_diameter_m=D("0.004"),
                        discharge_coefficient=D("0.65"),
                        propellant_density_kg_m3=D(1000),
                        pressure_difference_pa=D(1000000),
                        exhaust_velocity_m_s=D(1500))