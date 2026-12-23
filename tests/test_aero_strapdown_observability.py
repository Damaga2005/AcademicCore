# SPDX-License-Identifier: MIT
"""Diagnóstico de observabilidad strapdown (capa 105, AE-GNSS-001).

Oráculos: en estático sin excitación la varianza de actitud crece
exactamente por la integración del sesgo de gyro inicial,
Var(θ)=Pθ0+Pbg0·T² (sin fixes que la observen); rotando con fixes,
σθ x/y caen bajo la inicial y la bandera `attitude_observable`
coincide con el criterio declarado recomputado desde el resultado.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    strapdown_observability,
)

ROT = dict(initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
           initial_quaternion_wxyz=(1, 0, 0, 0),
           gyro_true_rad_s=(0, 0, D("0.5")),
           accel_true_body_m_s2=(D(2), 0, 0),
           bias_gyro_true_rad_s=(D("0.001"), D("-0.002"), D("0.0005")),
           bias_accel_true_m_s2=(D("0.05"), D("-0.03"), D("0.02")),
           gyro_noise_std_rad_s=D("0.001"),
           accel_noise_std_m_s2=D("0.02"), gnss_std_m=D("0.5"),
           gnss_every_steps=10, duration_s=D(60), step_s=D("0.1"))


def test_estatico_integracion_sesgo_gyro():
    r = strapdown_observability(
        initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
        initial_quaternion_wxyz=(1, 0, 0, 0),
        gyro_true_rad_s=(0, 0, 0), accel_true_body_m_s2=(0, 0, 0),
        gnss_std_m=D("0.5"), gnss_every_steps=10,
        duration_s=D(60), step_s=D("0.1"))
    expected = math.sqrt(0.0025 + 2.5e-05 * 60.0**2)
    for value in r.final_std_theta_rad:
        assert value == pytest.approx(expected, rel=1e-9)
    assert r.attitude_observable is False
    assert r.updates == 60


def test_rotando_reduce_y_sin_fixes_no():
    r = strapdown_observability(**ROT)
    assert r.initial_std_theta_rad == pytest.approx(0.05, rel=1e-12)
    assert r.final_std_theta_rad[0] < r.initial_std_theta_rad
    assert r.final_std_theta_rad[1] < r.initial_std_theta_rad
    norm = math.sqrt(sum(v * v for v in r.final_std_theta_rad))
    initial_norm = math.sqrt(3.0) * r.initial_std_theta_rad
    assert r.attitude_observable == (norm < 0.5 * initial_norm)
    no_fix = strapdown_observability(
        **{**ROT, "gnss_every_steps": 1000000000})
    assert no_fix.updates == 0
    assert no_fix.final_std_theta_rad[0] > r.final_std_theta_rad[0]
    assert no_fix.final_std_theta_rad[0] > no_fix.initial_std_theta_rad


def test_dominio_observabilidad():
    with pytest.raises(ControlError):
        strapdown_observability(**{**ROT, "gnss_std_m": D(0)})
    with pytest.raises(ControlError):
        strapdown_observability(
            **{**ROT, "initial_cov_theta_rad2": D(0)})
    with pytest.raises(ControlError):
        strapdown_observability(**{**ROT, "gnss_every_steps": 0})


def test_rango_observabilidad_sin_excitacion_y_rotando():
    from decimal import Decimal as DD

    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.orbital.gnss_ins_navigation import (
        strapdown_observability_rank,
    )

    base = dict(initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
                initial_quaternion_wxyz=(1, 0, 0, 0), gnss_every_steps=10,
                duration_s=DD(100), step_s=DD(1))
    st = strapdown_observability_rank(
        gyro_true_rad_s=(0, 0, 0), accel_true_body_m_s2=(0, 0, DD("-9.81")), **base)
    assert st.rank == 11 and st.nullity == 4 and not st.observable
    assert st.col_norms[8] == 0.0  # guiñada (δθz) sin acoplo con aceleración vertical constante
    assert st.fixes == 10
    rt = strapdown_observability_rank(
        gyro_true_rad_s=(0.1, 0.2, 0.3), accel_true_body_m_s2=(0, 0, DD("-9.81")), **base)
    assert rt.rank == 12 and rt.rank > st.rank
    assert rt.col_norms[8] > 0.0
    assert not rt.observable
    z = strapdown_observability_rank(
        gyro_true_rad_s=(0, 0, 0), accel_true_body_m_s2=(0, 0, DD("-9.81")),
        **{**base, "duration_s": DD(0)})
    assert z.rank == 0 and z.fixes == 0 and all(c == 0.0 for c in z.col_norms)
    with pytest.raises(ControlError):
        strapdown_observability_rank(
            gyro_true_rad_s=(0, 0, 0), accel_true_body_m_s2=(0, 0, DD("-9.81")),
            gnss_every_steps=0, duration_s=DD(10), step_s=DD(1),
            initial_position_m=(0, 0, 0), initial_velocity_m_s=(0, 0, 0),
            initial_quaternion_wxyz=(1, 0, 0, 0))
