# SPDX-License-Identifier: MIT
"""Vistas de presentación añadidas para la validación UCSD: energías, Δi en grados, adelanto y fase.

Se contrastan por un camino distinto: energía por vis-viva con las velocidades del propio resultado
(v²/2 − μ/r), y la condición de llegada por propagación de posiciones."""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


MU = "3.986E5 km^3/s^2"


@pytest.mark.parametrize("r1,r2", [("6570 km", "42160 km"), ("7000 km", "9000 km"), ("42160 km", "6570 km")])
def test_energias_por_vis_viva(r1, r2):
    h = P.hohmann_alrededor(mu=MU, r1=r1, r2=r2)
    mu = h.mu_m3_s2
    vv = lambda v, r: (v * v / 2 - mu / r) / D(10) ** 6
    assert abs(h.transfer_energy_km2_s2 - vv(h.v_transfer_1_m_s, h.r1_m)) < D("1E-30")
    assert abs(h.transfer_energy_km2_s2 - vv(h.v_transfer_2_m_s, h.r2_m)) < D("1E-30")
    assert abs(h.energy_1_km2_s2 - vv(h.v_circ_1_m_s, h.r1_m)) < D("1E-30")
    assert abs(h.energy_2_km2_s2 - vv(h.v_circ_2_m_s, h.r2_m)) < D("1E-30")


def test_energia_orbita_circular():
    o = P.orbita_circular(mu=MU, r="6628 km")
    assert abs(o.energy_km2_s2 - (-(o.v_km_s ** 2) / 2)) < D("1E-30")


@pytest.mark.parametrize("i1,i2,deg", [("28 deg", "57 deg", "29"), ("57 deg", "28 deg", "29"), ("0 deg", "90 deg", "90")])
def test_delta_i_deg_en_valor_absoluto(i1, i2, deg):
    p = P.cambio_de_plano(mu=MU, inclination_1=i1, inclination_2=i2, r="7000 km")
    assert abs(p.delta_i_deg - D(deg)) < D("1E-40") and p.v_km_s * 1000 == p.v_m_s


def test_adelanto_fase_y_minutos():
    f = P.fechas_hohmann(mu_sun=MU, distance_1="6570 km", distance_2="42160 km", theta_1="0 deg", theta_2="180 deg")
    assert abs(f.lead_angle_rad + f.phase_at_departure_rad - decimal_pi()) < D("1E-40")
    assert abs(f.lead_angle_rad - f.n2_rad_s * f.transfer_time_s) < D("1E-40")
    assert abs(f.departure_min * 60 - f.departure_s) < D("1E-40")
    # al salir, la fase objetivo − interceptor propagada desde t0 es la fase de salida
    pi = decimal_pi()
    fase = pi + (f.n2_rad_s - f.n1_rad_s) * f.departure_s
    assert abs(fase - f.phase_at_departure_rad) < D("1E-35")
