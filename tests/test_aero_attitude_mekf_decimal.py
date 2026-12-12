# SPDX-License-Identifier: MIT
"""MEKF en Decimal (capa 92, AE-GNC-002).

Oráculo: el MEKF float existente `attitude_ekf_closed_loop_simulation`
con la misma semilla y secuencia de sorteos (gyro por paso, medida por
instante); el Decimal debe reproducir errores de estimación, RMS y
sesgo a tolerancia de amplificación caótica del redondeo, y sin
medidas la estimación debe derivar más que con medidas.
"""

from __future__ import annotations

import pytest
from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    attitude_ekf_closed_loop_simulation,
    attitude_ekf_decimal,
)

KW = dict(initial_quaternion_wxyz=(1, 0, 0, 0),
          initial_angular_velocity_rad_s=(0, 0, 0),
          target_quaternion_wxyz=(0.9961946980917455, 0.08715574274765817,
                                   0, 0),
          principal_moments_kg_m2=(10, 12, 14),
          duration_s=D(60), step_s=D("0.5"), kp_n_m_rad=D("0.5"),
          kd_n_m_s_rad=D(3), wheel_torque_max_n_m=D("0.2"),
          wheel_momentum_capacity_nms=D(50),
          gyro_bias_true_rad_s=(D("0.01"), D("-0.005"), D("0.008")),
          gyro_noise_std_rad_s=D("0.001"), attitude_meas_std_rad=D("0.001"),
          attitude_meas_interval_s=D(1), seed=7)


def test_acuerdo_con_float():
    f = attitude_ekf_closed_loop_simulation(**KW)
    d = attitude_ekf_decimal(**KW)
    assert d.steps == f.steps == 120
    assert d.saturated_steps == f.saturated_steps
    assert abs(float(d.final_estimation_error_rad)
               - f.final_estimation_error_rad) < 2e-5
    assert abs(float(d.rms_estimation_error_rad)
               - f.rms_estimation_error_rad) < 1e-5
    assert abs(float(d.final_bias_error_rad_s)
               - f.final_bias_error_rad_s) < 5e-6
    assert max(abs(float(d.final_quaternion_true_wxyz[i])
                   - f.final_quaternion_true_wxyz[i])
               for i in range(4)) < 1e-3
    assert max(abs(float(d.final_quaternion_est_wxyz[i])
                   - f.final_quaternion_est_wxyz[i])
               for i in range(4)) < 1e-3
    assert float(d.final_estimation_error_rad) < 0.01


def test_sin_medidas_deriva_mas():
    con = attitude_ekf_decimal(**KW)
    sin = attitude_ekf_decimal(
        **{**KW, "attitude_meas_interval_s": None})
    assert float(sin.final_estimation_error_rad) \
        > float(con.final_estimation_error_rad)


def test_dominio_mekf_decimal():
    with pytest.raises(ControlError):
        attitude_ekf_decimal(**{**KW, "attitude_meas_std_rad": D(0)})
    with pytest.raises(ControlError):
        attitude_ekf_decimal(**{**KW, "attitude_meas_interval_s": D(0)})
    with pytest.raises(ControlError):
        attitude_ekf_decimal(**{**KW, "wheel_torque_max_n_m": D(0)})