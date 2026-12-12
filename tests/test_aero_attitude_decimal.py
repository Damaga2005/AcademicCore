# SPDX-License-Identifier: MIT
"""Propagación Decimal del sólido rígido (capa 90, AE-GNC-001).

Oráculos: invariantes torque-free (|Iω| y energía cinética) y un
RK4 float independiente en el test (misma dinámica escrita desde
cero); giro sobre eje principal y par constante con soluciones
analíticas cerradas.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    attitude_propagate_decimal,
)

INERTIA = (10.0, 12.0, 20.0)


def _float_rk4(w0, duration=20.0, dt=0.1):
    def deriv(s):
        qq, ww = s[:4], s[4:]
        qd = [0.5 * (-qq[1] * ww[0] - qq[2] * ww[1] - qq[3] * ww[2]),
              0.5 * (qq[0] * ww[0] + qq[2] * ww[2] - qq[3] * ww[1]),
              0.5 * (qq[0] * ww[1] - qq[1] * ww[2] + qq[3] * ww[0]),
              0.5 * (qq[0] * ww[2] + qq[1] * ww[1] - qq[2] * ww[0])]
        iw = [INERTIA[i] * ww[i] for i in range(3)]
        cross = [ww[1] * iw[2] - ww[2] * iw[1],
                 ww[2] * iw[0] - ww[0] * iw[2],
                 ww[0] * iw[1] - ww[1] * iw[0]]
        return qd + [-cross[i] / INERTIA[i] for i in range(3)]

    s = [1.0, 0.0, 0.0, 0.0] + list(w0)
    for _ in range(round(duration / dt)):
        k1 = deriv(s)
        s2 = [s[i] + 0.5 * dt * k1[i] for i in range(7)]
        k2 = deriv(s2)
        s3 = [s[i] + 0.5 * dt * k2[i] for i in range(7)]
        k3 = deriv(s3)
        s4 = [s[i] + dt * k3[i] for i in range(7)]
        k4 = deriv(s4)
        s = [s[i] + dt * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
             for i in range(7)]
        n = math.sqrt(sum(v * v for v in s[:4]))
        s[:4] = [v / n for v in s[:4]]
    return s


def test_torque_free_invariantes_y_float():
    r = attitude_propagate_decimal(
        initial_quaternion_wxyz=(1, 0, 0, 0),
        initial_angular_velocity_rad_s=(D("0.3"), D("0.2"), D("0.1")),
        principal_moments_kg_m2=(10, 12, 20),
        duration_s=D(20), step_s=D("0.1"))
    expected = _float_rk4((0.3, 0.2, 0.1))
    for i in range(4):
        assert abs(float(r.final_quaternion_wxyz[i]) - expected[i]) < 1e-9
    for i in range(3):
        assert abs(float(r.final_angular_velocity_rad_s[i])
                   - expected[4 + i]) < 1e-9
    l0 = math.sqrt((10 * 0.3) ** 2 + (12 * 0.2) ** 2 + (20 * 0.1) ** 2)
    t0 = 0.5 * (10 * 0.09 + 12 * 0.04 + 20 * 0.01)
    assert abs(float(r.angular_momentum_magnitude_kg_m2_s) - l0) < 1e-9 * l0
    assert abs(float(r.kinetic_energy_j) - t0) < 1e-9 * t0
    assert r.steps == 200


def test_giro_principal_y_par_constante():
    spin = attitude_propagate_decimal(
        initial_quaternion_wxyz=(1, 0, 0, 0),
        initial_angular_velocity_rad_s=(0, 0, 1),
        principal_moments_kg_m2=(10, 10, 20),
        duration_s=D("1.5707963267948966"), step_s=D("0.05"))
    assert abs(float(spin.final_quaternion_wxyz[0])
               - math.cos(math.pi / 4)) < 1e-7
    assert abs(float(spin.final_quaternion_wxyz[3])
               - math.sin(math.pi / 4)) < 1e-7
    assert float(spin.final_angular_velocity_rad_s[2]) == pytest.approx(
        1.0, abs=1e-12)
    torqued = attitude_propagate_decimal(
        initial_quaternion_wxyz=(1, 0, 0, 0),
        initial_angular_velocity_rad_s=(0, 0, 0),
        principal_moments_kg_m2=(10, 10, 20), torque_n_m=(0, 0, 2),
        duration_s=D(10), step_s=D("0.1"))
    assert float(torqued.final_angular_velocity_rad_s[2]) == pytest.approx(
        1.0, abs=1e-12)
    assert abs(float(torqued.final_quaternion_wxyz[0])
               - math.cos(2.5)) < 1e-7


def test_dominio_decimal():
    base = dict(initial_quaternion_wxyz=(1, 0, 0, 0),
                initial_angular_velocity_rad_s=(0, 0, 1),
                principal_moments_kg_m2=(10, 12, 20),
                duration_s=D(1), step_s=D("0.1"))
    with pytest.raises(ControlError):
        attitude_propagate_decimal(
            **{**base, "principal_moments_kg_m2": (10, 0, 20)})
    with pytest.raises(ControlError):
        attitude_propagate_decimal(
            **{**base, "initial_quaternion_wxyz": (0, 0, 0, 0)})
    with pytest.raises(ControlError):
        attitude_propagate_decimal(**{**base, "duration_s": D(0)})