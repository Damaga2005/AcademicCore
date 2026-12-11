# SPDX-License-Identifier: MIT
"""Validación oficial GATE 2021 (EC/AE): casos corridos por el motor.

Fuentes primarias oficiales (archivo en el portal GATE 2026 de IIT Guwahati:
``gate2026.iitg.ac.in/doc/download/2021/`` y ``.../Answer_keys2021/``),
descargadas el 2026-12-11; papers escaneados leídos por OCR (RapidOCR) y
claves cruzadas (EC por OCR de su PDF escaneado, AE por capa de texto con
reconstrucción geométrica de filas). SHA256 y detalle en
``docs/labs/AEROSPACE_VALIDACION_OFICIAL_GATE2021.md``. Regla 11: el test
transcribe el enunciado y contrasta con la clave; el motor produce la
cantidad preguntada."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.rocket import propellant_mass_burned
from academic_core.domain.circuits.satcom.antennas import (
    electric_field_amplitude_from_directive_gain,
)


def test_gate2021_ec_q55_campo_antena():
    # EC Q55: directriz 6 dB, potencia total 16 kW, distancia 8 km.
    # Amplitud del campo E en la dirección de máxima ganancia (V/m).
    # Clave oficial: rango 0.224 a 0.264 (amplitud pico).
    e_pk = electric_field_amplitude_from_directive_gain(
        total_power_w=D(16000), directive_gain_db=D(6), distance_m=D(8000))
    assert 0.224 <= float(e_pk) <= 0.264


def test_gate2021_ae_q8_propelente_quemado():
    # AE Q8: 25 MN durante 150 s, Isp 2980 N·s/kg (= Ve en m/s).
    # Propelente quemado; opciones separadas por órdenes de magnitud.
    # Clave oficial: C (1.26e6 kg).
    m_prop = propellant_mass_burned(thrust_n=D(25000000),
                                    exhaust_velocity_m_s=D(2980),
                                    burn_time_s=D(150))
    assert 1.25e6 < float(m_prop) < 1.27e6


def test_gate2021_ae_q25_velocidad_circular():
    # AE Q25: velocidad para órbita circular a 250 km de altitud
    # (mu = 398600.4 km³/s², R = 6378.14 km). Clave: 7.75 a 7.77 km/s.
    oc = P.orbita_circular(mu="398600.4 km^3/s^2", altitude="250 km",
                           body_radius="6378.14 km")
    assert 7.75 <= float(oc.v_km_s) <= 7.77


def test_gate2021_ae_q44_isp_tobera():
    # AE Q44: pc 14 MPa, T 2100 K, gamma 1.32, At 0.1 m², M 22, expansión
    # ideal a 0.1 MPa; Isp con gravedad (s). Clave: rango 216 a 220.
    tn = P.tobera_garganta(chamber_pressure="14 MPa", chamber_temperature="2100 K",
                           k="1.32", throat_area="0.1 m^2", molar_mass="22",
                           exit_pressure="0.1 MPa", ambient_pressure="0.1 MPa")
    assert 216.0 <= float(tn.isp_s) <= 220.0


def test_gate2021_dominio():
    with pytest.raises(ControlError):  # velocidad de escape nula
        propellant_mass_burned(thrust_n=D(1000), exhaust_velocity_m_s=D(0),
                               burn_time_s=D(10))
    with pytest.raises(ControlError):  # distancia nula
        electric_field_amplitude_from_directive_gain(
            total_power_w=D(1000), directive_gain_db=D(6), distance_m=D(0))