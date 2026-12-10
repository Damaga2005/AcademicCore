# SPDX-License-Identifier: MIT
"""Temperatura de Sol S·Ae/(2k): oráculo float e identidad con la suma de componentes (sin caso oficial).

RU-07 sigue PARCIAL: cielo, spillover, cósmica y Sol son componentes con datos del enunciado;
no hay modelo de flujo solar ni de geometría de conjunción en el motor (la pregunta NPTEL
S1-P1 sigue excluida sin reconstruir su modelo).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP

K = 1.380649e-23


def test_sol_contra_oraculo_float():
    for s_w, ae in ((D("1E-20"), D("0.5")), (D("3E-21"), D("10")), (0, D("2"))):
        got = LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=s_w, effective_area_m2=ae)
        expected = float(s_w) * float(ae) / (2 * K)
        assert abs(float(got) - expected) <= 1e-12 * max(1.0, expected), (s_w, ae)
    # Sin flujo no hay temperatura solar; y es lineal en S y en Ae.
    a = LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=1)
    b = LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=D("2E-20"), effective_area_m2=1)
    assert abs(float(b) - 2 * float(a)) <= 1e-12 * float(b)


def test_suma_antena_con_sol():
    sun = LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=D("0.5"))
    total = LP.antenna_temperature_k(sky_temperature_k=100, spillover_k=D("5.8"),
                                     cosmic_temperature_k=D("2.7"), sun_temperature_k=sun)
    expected = 100 + 5.8 + 2.7 + 1e-20 * 0.5 / (2 * K)
    assert abs(float(total) - expected) <= 1e-12 * expected
    # Sin el argumento solar, la suma es la de antes (compatibilidad).
    assert LP.antenna_temperature_k(sky_temperature_k=100, spillover_k=D("5.8"),
                                    cosmic_temperature_k=D("2.7")) == D("108.5")


@pytest.mark.parametrize("call", [
    lambda: LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=D("-1E-20"), effective_area_m2=1),
    lambda: LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=D("1E-20"), effective_area_m2=0),
    lambda: LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=1e-20, effective_area_m2=1),
    lambda: LP.antenna_temperature_k(sky_temperature_k=1, spillover_k=1, cosmic_temperature_k=1,
                                     sun_temperature_k=D("-5")),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()