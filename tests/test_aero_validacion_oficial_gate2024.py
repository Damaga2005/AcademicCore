# SPDX-License-Identifier: MIT
"""Validación oficial GATE 2024 (AE): casos corridos por el motor.

Fuentes primarias oficiales (IISc Bengaluru, organizador GATE 2024, portal
gate2024.iisc.ac.in; papers vía API de medios WP y claves finales),
descargadas el 2026-12-11:
- AE24S5.pdf SHA256 7BB1331972521A33CEB9DA2AFCB465AC7B70B9E24C34EBA62675EBDA3492B570
- AEFinalAnswerKey.pdf SHA256 ADF7A8F782216CD5251FCECFAF40B13FB94AE8246FA18C70A72A50DF171B0A70
- EC24S7.pdf SHA256 4F7F4B0AF084B3B6A1C2AA9A844515722DFA63AE61E02A583E90917933B2BDE8
- ECFinalAnswerKey.pdf SHA256 EA9DA050F1ECE5D8D640781A0E6E94758924D07D064E42A3499507C56A825C1A

EC 2024 (sesión 7) no tuvo enunciados de enlace/shannon/BER aprovechables
(solo hits de control de actitud); ver AEROSPACE_VALIDACION_OFICIAL_GATE2024.md."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.rocket import (
    mass_flow_from_thrust_and_specific_impulse,
)


def test_gate2024_ae_q57_gasto_desde_empuje():
    # AE Q57: empuje 5e6 N (expansión ideal, nivel del mar), Isp = 200 s,
    # g = 9.8 m/s²; gasto másico (kg/s, entero más cercano).
    # Clave oficial (final): rango 2500 a 2600.
    mdot = mass_flow_from_thrust_and_specific_impulse(
        thrust_n=D(5000000), specific_impulse_s=D(200), gravity_m_s2=D("9.8"))
    assert 2500.0 <= float(mdot) <= 2600.0
    assert abs(float(mdot) - 2551.02) < 0.01


def test_gate2024_ae_q60_razon_velocidades_luna():
    # AE Q60: órbita lunar elíptica, altitudes 25 km (perigeo) y 134 km
    # (apogeo), R_Luna = 1737 km; cociente vp/va a 2 decimales.
    # Clave oficial (final): rango 1.05 a 1.07.
    ratio = P.razon_velocidades_apsides(body_radius="1737 km",
                                       altitude_perigee="25 km",
                                       altitude_apogee="134 km")
    assert 1.05 <= float(ratio) <= 1.07


def test_gate2024_dominio():
    with pytest.raises(ControlError):  # Isp nulo
        mass_flow_from_thrust_and_specific_impulse(
            thrust_n=D(1000), specific_impulse_s=D(0))
    with pytest.raises(ControlError):  # perigeo sobre el apogeo
        P.razon_velocidades_apsides(body_radius="1737 km",
                                    altitude_perigee="200 km",
                                    altitude_apogee="100 km")