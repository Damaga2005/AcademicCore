# SPDX-License-Identifier: MIT
"""Porkchop lambertiano (Oleada 4, capa 62).

Oráculos: Lambert flotante por tiro directo contra `lambert_p_iteration`
del motor (Decimal) en geometría de 170° y propagación de llegada con el
propagador Kepler del motor; total óptimo contra el Δv analítico de
Hohmann en geometría circular coplanar alineada (vis-viva en el test).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import maneuvers as M
from academic_core.domain.circuits.orbital.lambert import lambert_p_iteration
from academic_core.domain.circuits.orbital.state_vector import propagate_state

MU = D("132712440018000000000")
MU_F = 132712440018000000000.0
AU = 149597870700.0
R1, R2 = AU, AU * 1.5237


def test_lambert_flotante_contra_motor():
    a = (R1 + R2) / 2.0
    tof = math.pi * math.sqrt(a ** 3 / MU_F)
    th = math.radians(170.0)
    p1 = (R1, 0.0, 0.0)
    p2 = (R2 * math.cos(th), R2 * math.sin(th), 0.0)
    sol = lambert_p_iteration(tuple(D(str(v)) for v in p1),
                              tuple(D(str(v)) for v in p2), D(str(tof)), MU)
    mf = M._lambert_float(p1, p2, tof, MU_F)
    assert mf is not None
    for got, exp in zip(mf[0], sol.v1_vec):
        assert abs(got - float(exp)) < 2.0
    for got, exp in zip(mf[1], sol.v2_vec):
        assert abs(got - float(exp)) < 2.0
    fin = propagate_state(tuple(D(str(v)) for v in p1),
                          tuple(D(str(v)) for v in mf[0]), D(str(tof)), MU)
    err_km = math.sqrt(sum((float(fin.r_vec[i]) - p2[i]) ** 2
                           for i in range(3))) / 1000.0
    assert err_km < 10.0


def test_porkchop_alineado_es_hohmann():
    a = (R1 + R2) / 2.0
    tof_h = math.pi * math.sqrt(a ** 3 / MU_F)
    n2 = math.sqrt(MU_F / R2 ** 3)
    vc1 = math.sqrt(MU_F / R1)
    vc2 = math.sqrt(MU_F / R2)
    v1p = math.sqrt(MU_F * (2.0 / R1 - 1.0 / a))
    v1a = math.sqrt(MU_F * (2.0 / R2 - 1.0 / a))
    hohmann = abs(v1p - vc1) + abs(vc2 - v1a)
    o = M.lambert_porkchop_search(
        mu_m3_s2=MU, r1_m=D(str(R1)), r2_m=D(str(R2)),
        theta1_0_rad=D(0), theta2_0_rad=D(str(math.pi - n2 * tof_h)),
        departure_start_s=D(-20 * 86400), departure_end_s=D(20 * 86400),
        tof_min_s=D(str(0.8 * tof_h)), tof_max_s=D(str(1.2 * tof_h)),
        grid_step_s=D(172800))
    assert abs(float(o.total_dv_m_s) / hohmann - 1) < 0.01
    assert abs(float(o.tof_s) / tof_h - 1) < 0.02
    assert abs(float(o.departure_time_s)) < 2 * 86400
    with pytest.raises(ControlError):
        M.lambert_porkchop_search(
            mu_m3_s2=MU, r1_m=D(str(R1)), r2_m=D(str(R2)),
            theta1_0_rad=D(0), theta2_0_rad=D(0),
            departure_start_s=D(0), departure_end_s=D(-1),
            tof_min_s=D(1), tof_max_s=D(2), grid_step_s=D(1))