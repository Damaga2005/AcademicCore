# SPDX-License-Identifier: MIT
"""Canal de Loo (modelo declarado) y flujo solar RJ: oráculos float independientes.

Loo: la esperanza sobre el shadowing lognormal (quad en float) de la BER Rice evaluada por
integración de Craig en float — camino numérico distinto del Simpson Decimal del motor.
Con desviación de shadowing 0 el modelo se reduce exactamente a Rice (identidad comprobada
contra rice_average_ber_bpsk). Sin caso oficial: EN-15 sigue PARCIAL (Loo declarado sin
fuente con solución impresa; Rice/Rayleigh ya validados aparte).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest
from scipy.integrate import quad

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def _rice_float(gbar: float, k_rice: float) -> float:
    def integrand(phi: float) -> float:
        if phi == 0.0:
            return 0.0
        u = gbar / (math.sin(phi) ** 2)
        return (1 + k_rice) / (1 + k_rice + u) * math.exp(-k_rice * u / (1 + k_rice + u))

    value, _ = quad(integrand, 0, math.pi / 2, epsabs=1e-13, epsrel=1e-11, limit=200)
    return value / math.pi


def _loo_float(ebno_db: float, mean_db: float, std_db: float) -> float:
    gbar = 10 ** (ebno_db / 10)
    conv = math.log(10) / 10
    m, s = mean_db * conv, std_db * conv
    mean_direct = math.exp(m + s * s / 2)

    def integrand(v: float) -> float:
        pdf = math.exp(-((v - m) ** 2) / (2 * s * s)) / (s * math.sqrt(2 * math.pi))
        k_rice = math.exp(v)
        g_cond = gbar * (k_rice + 1) / (mean_direct + 1)
        return pdf * _rice_float(g_cond, k_rice)

    value, _ = quad(integrand, m - 8 * s, m + 8 * s, epsabs=1e-12, epsrel=1e-9, limit=200)
    return value


def test_loo_cero_sombreamiento_es_rice():
    got = LP.loo_average_ber_bpsk(average_ebno_db=10, direct_mean_power_db=10, shadowing_std_db=0)
    expected = LP.rice_average_ber_bpsk(average_ebno_db=10, rice_k=10)
    assert abs(got - expected) <= D("1E-25")


@pytest.mark.parametrize("ebno_db,mean_db,std_db", [(10, 0, 3), (15, 10, 6)])
def test_loo_contra_integracion_float(ebno_db, mean_db, std_db):
    got = float(LP.loo_average_ber_bpsk(average_ebno_db=ebno_db, direct_mean_power_db=mean_db,
                                       shadowing_std_db=std_db))
    expected = _loo_float(float(ebno_db), float(mean_db), float(std_db))
    assert abs(got - expected) <= 2e-3 * expected, (got, expected)


def test_flujo_solar_rj_y_cadena_antena():
    got = LP.solar_flux_density_w_m2_hz(brightness_temperature_k=10000, frequency_ghz=10)
    lam = 299792458 / 10e9
    omega = math.pi * (6.957e8 / 149597870700) ** 2
    expected = (2 * 1.380649e-23 * 10000 / lam ** 2) * omega
    assert abs(float(got) - expected) <= 1e-12 * expected
    # Cadena: Tb -> S -> temperatura de antena (identidad algebraica con el modelo declarado).
    t_ant = LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=got, effective_area_m2=1)
    expected_t = 10000 * omega / lam ** 2
    assert abs(float(t_ant) - expected_t) <= 1e-9 * expected_t


@pytest.mark.parametrize("call", [
    lambda: LP.loo_average_ber_bpsk(average_ebno_db=10, direct_mean_power_db=0, shadowing_std_db=D("-3")),
    lambda: LP.loo_average_ber_bpsk(average_ebno_db=10.0, direct_mean_power_db=0, shadowing_std_db=3),
    lambda: LP.solar_flux_density_w_m2_hz(brightness_temperature_k=0, frequency_ghz=10),
    lambda: LP.solar_flux_density_w_m2_hz(brightness_temperature_k=10000, frequency_ghz=0),
    lambda: LP.solar_flux_density_w_m2_hz(brightness_temperature_k=10000, frequency_ghz=-10),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()