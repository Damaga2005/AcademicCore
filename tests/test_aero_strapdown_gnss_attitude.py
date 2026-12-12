# SPDX-License-Identifier: MIT
"""EKF strapdown+GNSS con actitud 15D (capa 104, AE-GNSS-001).

Oráculos: la fusión con corrección de actitud debe batir a la INS
sola (misma secuencia de ruido) en posición y no empeorar la actitud
(con sesgo de gyro verdadero no nulo); sin sesgos ni ruido la nominal
es exacta y el error final queda en el nivel del ruido GNSS.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    strapdown_gnss_ekf_attitude,
)

ROT = dict(initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
           initial_quaternion_wxyz=(1, 0, 0, 0),
           gyro_true_rad_s=(0, 0, D("0.5")),
           accel_true_body_m_s2=(D(2), 0, 0),
           bias_gyro_true_rad_s=(D("0.001"), D("-0.002"), D("0.0005")),
           bias_accel_true_m_s2=(D("0.05"), D("-0.03"), D("0.02")),
           gyro_noise_std_rad_s=D("0.001"),
           accel_noise_std_m_s2=D("0.02"), gnss_std_m=D("0.5"),
           gnss_every_steps=10, duration_s=D(60), step_s=D("0.1"),
           seed=7)


def test_fusion_con_actitud_supera_ins_sola():
    r = strapdown_gnss_ekf_attitude(**ROT)
    assert r.steps == 600 and r.updates == 60
    assert r.final_position_error_m < r.ins_only_final_error_m / 10.0
    assert r.final_attitude_error_rad \
        <= r.ins_only_final_attitude_error_rad
    assert r.rms_attitude_error_rad < 0.04
    assert r.final_bias_accel_error_m_s2 < 0.05
    assert r.final_bias_gyro_error_rad_s < 0.01


def test_sin_sesgos_ni_ruido_casi_exacto():
    r = strapdown_gnss_ekf_attitude(
        initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
        initial_quaternion_wxyz=(1, 0, 0, 0),
        gyro_true_rad_s=(0, 0, 0), accel_true_body_m_s2=(1, 2, 3),
        gnss_std_m=D("0.000001"), gnss_every_steps=10,
        duration_s=D(10), step_s=D("0.1"), seed=1)
    assert r.final_position_error_m < 1e-3
    assert r.ins_only_final_error_m < 1e-6
    # Los fixes (σ=1e-6 m) mueven la actitud vía covarianzas cruzadas,
    # acotados por la prior Pθ=0,0025 (σθ=0,05 rad).
    assert r.final_attitude_error_rad < 0.01


def test_dominio_ekf_actitud():
    with pytest.raises(ControlError):
        strapdown_gnss_ekf_attitude(**{**ROT, "gnss_std_m": D(0)})
    with pytest.raises(ControlError):
        strapdown_gnss_ekf_attitude(
            **{**ROT, "initial_cov_theta_rad2": D(0)})
    with pytest.raises(ControlError):
        strapdown_gnss_ekf_attitude(**{**ROT, "seed": True})