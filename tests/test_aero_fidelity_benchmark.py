# SPDX-License-Identifier: MIT
"""Benchmark de fidelidad de propagación (Oleada 6, capa 65).

Oráculos independientes (scipy DOP853, rhs escritos en el test):
propagación dos-cuerpos contra el Kepler analítico del motor y
propagación con J2 (fórmula estándar de aceleración escrita aquí) contra
el RK4 con pila de fuerzas; el caso sin fuerzas exige divergencia cero
exacta entre modelos RK4.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    propagation_fidelity_benchmark,
)
from academic_core.domain.circuits.orbital.state_vector import propagate_state

MU = D("398600441800000")
MU_F = 398600441800000.0
RE = 6371000.0
J2 = 0.00108262668
R0 = (D(7000000), D(0), D(0))
V0 = (D(0), D(7546), D(0))


def _rhs_2body(t, y):
    r = y[:3]
    rn = np.linalg.norm(r)
    return np.concatenate([y[3:], -MU_F * r / rn ** 3])


def _rhs_j2(t, y):
    x, yv, z = y[:3]
    r2 = x * x + yv * yv + z * z
    rn = math.sqrt(r2)
    common = -MU_F / rn ** 3
    fac_xy = 1.0 + 1.5 * J2 * (RE / rn) ** 2 * (1.0 - 5.0 * z * z / r2)
    fac_z = 1.0 + 1.5 * J2 * (RE / rn) ** 2 * (3.0 - 5.0 * z * z / r2)
    acc = np.array([common * fac_xy * x, common * fac_xy * yv,
                    common * fac_z * z])
    return np.concatenate([y[3:], acc])


def test_fidelidad_contra_scipy():
    b = propagation_fidelity_benchmark(
        r0_m=R0, v0_m_s=V0, mu_m3_s2=MU, duration_s=D(5000), step_s=D(5),
        j2=D("0.00108262668"), body_radius_m=D(6371000))
    y0 = np.array([7000000.0, 0.0, 0.0, 0.0, 7546.0, 0.0])
    sol2 = solve_ivp(_rhs_2body, (0, 5000), y0, method="DOP853",
                     rtol=1e-12, atol=1e-9)
    kep = propagate_state(R0, V0, D(5000), MU)
    err_kep_km = float(np.linalg.norm(
        np.array([float(v) for v in kep.r_vec]) - sol2.y[:3, -1])) / 1000.0
    assert err_kep_km < 0.01
    solj = solve_ivp(_rhs_j2, (0, 5000), y0, method="DOP853",
                     rtol=1e-12, atol=1e-9)
    err_full_km = float(np.linalg.norm(
        np.array([float(v) for v in b.rk4_full_final_r_m]) - solj.y[:3, -1])) / 1000.0
    assert err_full_km < 0.05
    assert float(b.div_kepler_rk42_final_km) < 0.001
    assert float(b.div_kepler_full_final_km) > 1000 * float(b.div_kepler_rk42_final_km)
    assert float(b.div_kepler_full_final_km) > 50.0


def test_sin_fuerzas_divergencia_cero():
    b = propagation_fidelity_benchmark(
        r0_m=R0, v0_m_s=V0, mu_m3_s2=MU, duration_s=D(5000), step_s=D(5))
    assert float(b.div_full_vs_2body_final_km) == 0.0
    with pytest.raises(ControlError):
        propagation_fidelity_benchmark(
            r0_m=R0, v0_m_s=V0, mu_m3_s2=MU, duration_s=D(5000),
            step_s=D(5), sample_every_steps=0)