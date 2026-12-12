# SPDX-License-Identifier: MIT
"""Lazo PD cerrado Decimal (capa 91, AE-GNC-001/002).

Oráculo: el kernel float existente `attitude_closed_loop_simulation`
(misma ley PD, saturación de rueda y secuencia de ruido) como segunda
vía independiente; el Decimal debe reproducirla a tolerancia de
redondeo y reducir el error de apuntado inicial (10°) en >100×.
"""

from __future__ import annotations

import pytest
from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    attitude_closed_loop_decimal,
    attitude_closed_loop_simulation,
)

KW = dict(initial_quaternion_wxyz=(1, 0, 0, 0),
          initial_angular_velocity_rad_s=(0, 0, 0),
          target_quaternion_wxyz=(0.9961946980917455, 0.08715574274765817,
                                   0, 0),
          principal_moments_kg_m2=(10, 12, 14),
          duration_s=D(60), step_s=D("0.5"), kp_n_m_rad=D(2),
          kd_n_m_s_rad=D(3), wheel_torque_max_n_m=D("0.5"),
          wheel_momentum_capacity_nms=D(20))


def test_acuerdo_con_float_sin_ruido():
    f = attitude_closed_loop_simulation(**KW)
    d = attitude_closed_loop_decimal(**KW)
    for i in range(4):
        assert abs(float(d.final_quaternion_wxyz[i])
                   - f.final_quaternion_wxyz[i]) < 1e-12
    for i in range(3):
        assert abs(float(d.final_angular_velocity_rad_s[i])
                   - f.final_angular_velocity_rad_s[i]) < 1e-12
        assert abs(float(d.final_wheel_momentum_nms[i])
                   - f.final_wheel_momentum_nms[i]) < 1e-12
    assert float(d.initial_pointing_error_rad) == pytest.approx(
        0.17453292519943295, rel=1e-12)
    assert float(d.final_pointing_error_rad) < float(
        d.initial_pointing_error_rad) / 100.0
    assert float(d.max_applied_torque_n_m) == pytest.approx(
        f.max_applied_torque_n_m, rel=1e-12)
    assert d.saturated_steps == f.saturated_steps and d.steps == f.steps == 120


def test_acuerdo_con_sesgo_ruido_y_saturacion():
    kw2 = {**KW, "gyro_bias_rad_s": (D("0.001"), D("-0.002"), D("0.0005")),
           "gyro_noise_std_rad_s": D("0.001"), "seed": 7,
           "external_torque_n_m": (0, 0, D("0.01"))}
    f = attitude_closed_loop_simulation(**kw2)
    d = attitude_closed_loop_decimal(**kw2)
    assert max(abs(float(d.final_quaternion_wxyz[i])
                   - f.final_quaternion_wxyz[i]) for i in range(4)) < 1e-3
    assert d.saturated_steps == f.saturated_steps
    sat = attitude_closed_loop_decimal(
        **{**KW, "kp_n_m_rad": D(20), "wheel_torque_max_n_m": D("0.05")})
    assert sat.saturated_steps > 0


def test_dominio_pd_decimal():
    with pytest.raises(ControlError):
        attitude_closed_loop_decimal(**{**KW, "kp_n_m_rad": D(-1)})
    with pytest.raises(ControlError):
        attitude_closed_loop_decimal(
            **{**KW, "wheel_torque_max_n_m": D(0)})
    with pytest.raises(ControlError):
        attitude_closed_loop_decimal(
            **{**KW, "initial_quaternion_wxyz": (0, 0, 0, 0)})