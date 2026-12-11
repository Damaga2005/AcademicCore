# SPDX-License-Identifier: MIT
"""Ala finita y turbomaquinaria media (capa ORACULO; un caso oficial GATE 2025).

Oráculos: GATE 2025 AE Q56 (clave oficial 0,43–0,45) para el ala finita;
aritmética de Euler recomputada en float para turbomaquinaria (U2Vθ2−U1Vθ1)
y ΔT0 = w/cp."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    finite_wing_lift_coefficient,
    finite_wing_lift_slope_per_rad,
    turbomachinery_euler_specific_work_j_kg,
    turbomachinery_temperature_rise_k,
)


def test_ala_finita_gate2025_q56():
    # AE Q56 (GATE 2025): AR=10, e=0.95, a0=0.106/deg, alpha0=-1.5 deg,
    # alpha=3.5 deg. Clave oficial: 0.43 a 0.45.
    cl = finite_wing_lift_coefficient(
        section_lift_slope_per_deg=D("0.106"), aspect_ratio=D(10),
        oswald_efficiency=D("0.95"), angle_of_attack_deg=D("3.5"),
        zero_lift_angle_deg=D("-1.5"))
    assert 0.43 <= float(cl) <= 0.45


def test_ala_finita_pendiente_por_radian():
    a0 = 0.106 * 180 / math.pi
    slope = finite_wing_lift_slope_per_rad(
        section_lift_slope_per_rad=D(str(a0)), aspect_ratio=D(10),
        oswald_efficiency=D("0.95"))
    expected = a0 / (1 + a0 / (math.pi * 10 * 0.95))
    assert abs(float(slope) / expected - 1) < 1e-12
    big = finite_wing_lift_slope_per_rad(
        section_lift_slope_per_rad=D(str(a0)), aspect_ratio=D(100000),
        oswald_efficiency=D(1))
    assert abs(float(big) / a0 - 1) < 1e-3
    with pytest.raises(ControlError):
        finite_wing_lift_slope_per_rad(
            section_lift_slope_per_rad=D(str(a0)), aspect_ratio=D(0),
            oswald_efficiency=D(1))


def test_turbomaquinaria_euler():
    w = turbomachinery_euler_specific_work_j_kg(
        inlet_blade_speed_m_s=D(300), inlet_tangential_velocity_m_s=D(0),
        outlet_blade_speed_m_s=D(300), outlet_tangential_velocity_m_s=D(180))
    assert float(w) == 54000.0
    w_t = turbomachinery_euler_specific_work_j_kg(
        inlet_blade_speed_m_s=D(300), inlet_tangential_velocity_m_s=D(250),
        outlet_blade_speed_m_s=D(300), outlet_tangential_velocity_m_s=D(60))
    assert float(w_t) == 300 * 60 - 300 * 250
    dt = turbomachinery_temperature_rise_k(
        specific_work_j_kg=w, specific_heat_capacity_j_kg_k=D(1005))
    assert abs(float(dt) - 54000.0 / 1005.0) < 1e-9
    with pytest.raises(ControlError):
        turbomachinery_temperature_rise_k(specific_work_j_kg=D(1000),
                                          specific_heat_capacity_j_kg_k=D(0))