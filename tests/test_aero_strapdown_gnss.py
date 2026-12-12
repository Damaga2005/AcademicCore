# SPDX-License-Identifier: MIT
"""Fusión strapdown+GNSS EKF 9D (capa 103, AE-GNSS-001).

Oráculos: la fusión debe batir a la strapdown sola (misma secuencia
de ruido) por un factor amplio en el caso rotando con sesgo de
acelerómetro y en órbita circular con gravedad; sin sesgos ni ruido
la nominal es exacta y los fixes apenas perturban.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    strapdown_gnss_ekf,
)

ROT = dict(initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
           initial_quaternion_wxyz=(1, 0, 0, 0),
           gyro_true_rad_s=(0, 0, D("0.5")),
           accel_true_body_m_s2=(D(2), 0, 0),
           bias_accel_true_m_s2=(D("0.05"), D("-0.03"), D("0.02")),
           gyro_noise_std_rad_s=D("0.001"),
           accel_noise_std_m_s2=D("0.02"), gnss_std_m=D("0.5"),
           gnss_every_steps=10, duration_s=D(60), step_s=D("0.1"),
           seed=7)


def test_fusion_rotando_supera_ins_sola():
    r = strapdown_gnss_ekf(**ROT)
    assert r.steps == 600 and r.updates == 60
    assert r.final_position_error_m < r.ins_only_final_error_m / 10.0
    assert r.rms_position_error_m < 2.0
    assert r.final_bias_error_m_s2 < 0.05


def test_orbita_con_gravedad():
    mu = 398600441800000.0
    rad = 6771000.0
    vc = math.sqrt(mu / rad)
    r = strapdown_gnss_ekf(
        initial_position_m=(rad, 0, 0), initial_velocity_m_s=(0, vc, 0),
        initial_quaternion_wxyz=(1, 0, 0, 0),
        gyro_true_rad_s=(0, 0, 0), accel_true_body_m_s2=(0, 0, 0),
        bias_accel_true_m_s2=(D("0.001"), 0, 0),
        gnss_std_m=D("0.5"), gnss_every_steps=20,
        duration_s=D(600), step_s=D("0.5"), mu_m3_s2=D(repr(mu)), seed=3)
    assert r.final_position_error_m < r.ins_only_final_error_m / 20.0
    assert r.steps == 1200


def test_sin_sesgos_ni_ruido_casi_exacto():
    r = strapdown_gnss_ekf(
        initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
        initial_quaternion_wxyz=(1, 0, 0, 0),
        gyro_true_rad_s=(0, 0, 0), accel_true_body_m_s2=(1, 2, 3),
        gnss_std_m=D("0.000001"), gnss_every_steps=10,
        duration_s=D(10), step_s=D("0.1"), seed=1)
    assert r.final_position_error_m < 1e-3
    assert r.ins_only_final_error_m < 1e-6


def test_dominio_fusion():
    with pytest.raises(ControlError):
        strapdown_gnss_ekf(**{**ROT, "gnss_std_m": D(0)})
    with pytest.raises(ControlError):
        strapdown_gnss_ekf(**{**ROT, "gnss_every_steps": 0})
    with pytest.raises(ControlError):
        strapdown_gnss_ekf(**{**ROT, "seed": True})