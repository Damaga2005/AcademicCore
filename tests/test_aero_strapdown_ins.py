# SPDX-License-Identifier: MIT
"""Mecanización strapdown INS (capa 102, AE-GNSS-001).

Oráculos analíticos: cuerpo girando a ω constante sobre z con
aceleración constante en cuerpo x (posición inercial cerrada por
integración de la seniode), identidad sin giro (½at² exacto) y
órbita circular con gravedad puntual al cuarto de periodo.
"""

from __future__ import annotations

import pytest
from decimal import Decimal as D
import math

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    strapdown_ins_propagate,
)


def test_cuerpo_rotando_analitico():
    w, a, big_t = 0.5, 2.0, 10.0
    r = strapdown_ins_propagate(
        initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
        initial_quaternion_wxyz=(1, 0, 0, 0),
        gyro_rate_body_rad_s=(0, 0, w), accel_body_m_s2=(a, 0, 0),
        duration_s=D(10), step_s=D("0.01"))
    x_hand = (a / w**2) * (1.0 - math.cos(w * big_t))
    y_hand = (a / w) * (big_t - math.sin(w * big_t) / w)
    assert float(r.final_position_m[0]) == pytest.approx(x_hand, abs=1e-4)
    assert float(r.final_position_m[1]) == pytest.approx(y_hand, abs=1e-4)
    assert float(r.final_velocity_m_s[0]) == pytest.approx(
        a / w * math.sin(w * big_t), abs=1e-4)
    assert float(r.final_velocity_m_s[1]) == pytest.approx(
        a / w * (1.0 - math.cos(w * big_t)), abs=1e-4)


def test_identidad_y_orbita_circular():
    r = strapdown_ins_propagate(
        initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
        initial_quaternion_wxyz=(1, 0, 0, 0),
        gyro_rate_body_rad_s=(0, 0, 0), accel_body_m_s2=(1, 2, 3),
        duration_s=D(10), step_s=D("0.1"))
    assert [float(v) for v in r.final_position_m] == pytest.approx(
        [50.0, 100.0, 150.0], abs=1e-9)
    mu = 398600441800000.0
    rad = 6771000.0
    vc = math.sqrt(mu / rad)
    tq = math.pi / 2.0 * math.sqrt(rad**3 / mu)
    o = strapdown_ins_propagate(
        initial_position_m=(rad, 0, 0), initial_velocity_m_s=(0, vc, 0),
        initial_quaternion_wxyz=(1, 0, 0, 0),
        gyro_rate_body_rad_s=(0, 0, 0), accel_body_m_s2=(0, 0, 0),
        duration_s=D(repr(tq)), step_s=D(5), mu_m3_s2=D(repr(mu)))
    assert abs(float(o.final_position_m[0])) < 5.0
    assert float(o.final_position_m[1]) == pytest.approx(rad, abs=5.0)
    assert float(o.final_velocity_m_s[0]) == pytest.approx(-vc, abs=0.05)


def test_dominio_strapdown():
    base = dict(initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
                initial_quaternion_wxyz=(1, 0, 0, 0),
                gyro_rate_body_rad_s=(0, 0, 0), accel_body_m_s2=(0, 0, 0),
                duration_s=D(1), step_s=D("0.1"))
    with pytest.raises(ControlError):
        strapdown_ins_propagate(**{**base, "duration_s": D(-1)})
    with pytest.raises(ControlError):
        strapdown_ins_propagate(**{**base, "step_s": D(0)})
    with pytest.raises(ControlError):
        strapdown_ins_propagate(
            **{**base, "initial_quaternion_wxyz": (0, 0, 0, 0)})