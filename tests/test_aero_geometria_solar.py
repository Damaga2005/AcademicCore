# SPDX-License-Identifier: MIT
"""Geometría solar para RU-07: separación angular (definición) y Sol atenuado por el patrón.

Oráculos float de la ley de cosenos esférica y de la respuesta parabólica del lóbulo.
Sin caso oficial: RU-07 sigue PARCIAL (el flujo solar y la efeméride son datos; no hay
modelo de flujo ni de conjunción con Sol resuelto en el motor).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def _sep_float(az1, el1, az2, el2):
    a1, e1, a2, e2 = map(math.radians, (az1, el1, az2, el2))
    return math.degrees(math.acos(max(-1, min(1, math.sin(e1) * math.sin(e2)
                                             + math.cos(e1) * math.cos(e2) * math.cos(a1 - a2)))))


def test_separacion_definicion_y_oraculo():
    assert LP.angular_separation_deg(azimuth1_deg=10, elevation1_deg=30,
                                     azimuth2_deg=10, elevation2_deg=30) == 0
    assert abs(float(LP.angular_separation_deg(azimuth1_deg=0, elevation1_deg=0,
                                               azimuth2_deg=0, elevation2_deg=90)) - 90) < 1e-12
    for args in ((0, 0, 90, 0), (10, 20, 200, 30), (350, 45, 10, 45), (180, -10, 179, 80)):
        got = LP.angular_separation_deg(azimuth1_deg=args[0], elevation1_deg=args[1],
                                        azimuth2_deg=args[2], elevation2_deg=args[3])
        assert abs(float(got) - _sep_float(*args)) < 1e-9, args


def test_sol_atenuado_por_patron():
    on_axis = LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=1)
    at_boresight = LP.sun_antenna_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=1,
                                                separation_deg=0, beamwidth_3db_deg=2)
    assert at_boresight == on_axis
    half_bw = LP.sun_antenna_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=1,
                                           separation_deg=1, beamwidth_3db_deg=2)
    assert abs(float(half_bw) - float(on_axis) * 10 ** (-3 / 10)) <= 1e-12 * float(on_axis)
    far = LP.sun_antenna_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=1,
                                       separation_deg=10, beamwidth_3db_deg=2)
    assert far < half_bw < at_boresight


@pytest.mark.parametrize("call", [
    lambda: LP.angular_separation_deg(azimuth1_deg=0.0, elevation1_deg=0, azimuth2_deg=0, elevation2_deg=0),
    lambda: LP.sun_antenna_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=1,
                                         separation_deg=D("-1"), beamwidth_3db_deg=2),
    lambda: LP.sun_antenna_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=1,
                                         separation_deg=1, beamwidth_3db_deg=0),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()