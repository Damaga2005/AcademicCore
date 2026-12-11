# SPDX-License-Identifier: MIT
"""Optimización de evitación de colisión (Oleada 4, capa 59; AE-ORB-005).

Oráculos: Pc verificada del optimizador contra la integral polar float
(scipy quad + STM por diferencias sobre propagación DOP853 independiente)
del estado maniobrado; monotonía con medio Δv vía el camino existente
`collision_probability_at_encounter`; quemado tardío más caro que temprano.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest
from scipy.integrate import quad, solve_ivp

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO

MU = D("398600441800000")
MU_F = 398600441800000.0
RE = D(6371000)


def _two_body_rhs(t, y):
    r = y[:3]
    rn = np.linalg.norm(r)
    return np.concatenate([y[3:], -MU_F * r / rn ** 3])


def _prop_float(r0, v0, dt):
    sol = solve_ivp(_two_body_rhs, (0, dt), np.concatenate([r0, v0]),
                    rtol=1e-12, atol=1e-9, method="DOP853")
    return sol.y[:3, -1], sol.y[3:, -1]


def _stm_float(r0, v0, dt):
    phi = np.zeros((6, 6))
    base_r, base_v = _prop_float(r0, v0, dt)
    steps = [1.0, 1.0, 1.0, 1e-3, 1e-3, 1e-3]
    state0 = np.concatenate([r0, v0])
    for k in range(6):
        pert = state0.copy()
        pert[k] += steps[k]
        rp, vp = _prop_float(pert[:3], pert[3:], dt)
        phi[:, k] = (np.concatenate([rp, vp])
                     - np.concatenate([base_r, base_v])) / steps[k]
    return phi, base_r, base_v


def _escenario():
    a = float(RE + D(500000))
    vc = math.sqrt(MU_F / a)
    th = math.radians(40.0)
    r_enc = np.array([a * math.cos(th), a * math.sin(th), 0.0])
    v_enc = np.array([-vc * math.sin(th), vc * math.cos(th), 0.0])
    r2_enc = r_enc + np.array([150.0 * math.cos(th), 150.0 * math.sin(th), 0.0])
    v2_enc = v_enc + np.array([3.0, -4.0, 2.0])
    r1_0, v1_0 = _prop_float(r_enc, v_enc, -600.0)
    r2_0, v2_0 = _prop_float(r2_enc, v2_enc, -600.0)
    cov6 = tuple(tuple(D(10000) if (i == j and i < 3)
                       else (D("0.0001") if (i == j and i >= 3) else D(0))
                       for j in range(6)) for i in range(6))
    dec = lambda x: tuple(D(str(v)) for v in x)
    return (r1_0, v1_0, r2_0, v2_0, cov6,
            (dec(r1_0), dec(v1_0)), (dec(r2_0), dec(v2_0)))


def _pc_float(r1, v1, r2, v2, dt):
    phi1, rp1, _vp1 = _stm_float(r1, v1, dt)
    phi2, rp2, vp2 = _stm_float(r2, v2, dt)
    _phi1, _rp1, vp1 = phi1, rp1, _vp1
    cov_np = np.diag([10000.0] * 3 + [0.0001] * 3)
    cp1 = phi1[:3] @ cov_np @ phi1[:3].T
    cp2 = phi2[:3] @ cov_np @ phi2[:3].T
    rel_r = rp1 - rp2
    rel_v = vp1 - vp2
    vhat = rel_v / np.linalg.norm(rel_v)
    seed = np.array([1.0, 0, 0]) if abs(vhat[0]) < 0.9 else np.array([0.0, 1, 0])
    e1 = seed - (seed @ vhat) * vhat
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(vhat, e1)
    proj = np.vstack([e1, e2])
    cov2d = proj @ (cp1 + cp2) @ proj.T
    b = proj @ rel_r
    inv = np.linalg.inv(cov2d)
    norm = 1 / (2 * math.pi * math.sqrt(np.linalg.det(cov2d)))

    def inner(theta):
        def f(rho):
            x = rho * np.array([math.cos(theta), math.sin(theta)]) - b
            return norm * math.exp(-0.5 * x @ inv @ x) * rho
        val, _ = quad(f, 0, 10, epsabs=1e-18, epsrel=1e-9, limit=100)
        return val

    val, _ = quad(inner, 0, 2 * math.pi, epsabs=1e-14, epsrel=1e-8, limit=100)
    return val


def test_avoidance_contra_oraculo_float():
    r1_0, v1_0, r2_0, v2_0, cov6, s1, s2 = _escenario()
    base = AO.collision_probability_at_encounter(
        state_primary=s1, covariance_primary_6x6=cov6,
        state_secondary=s2, covariance_secondary_6x6=cov6,
        dt_s=D(600), mu_m3_s2=MU, hard_body_radius_m=D(10))
    pc0 = float(base.probability.probability)
    assert pc0 > 1e-3
    target = base.probability.probability / 100
    res = AO.collision_avoidance_maneuver(
        state_primary=s1, covariance_primary_6x6=cov6,
        state_secondary=s2, covariance_secondary_6x6=cov6,
        dt_s=D(600), mu_m3_s2=MU, hard_body_radius_m=D(10),
        target_probability=target)
    assert float(res.verified_probability) <= float(target)
    assert float(res.verified_probability) < pc0 / 50
    assert abs(float(res.predicted_probability) / float(target) - 1) < 0.05
    assert float(res.miss_distance_after_m) > 400.0
    assert 0.1 < float(res.dv_magnitude_m_s) < 2.0
    dv_f = np.array([float(x) for x in res.dv_vector_m_s])
    pc_float = _pc_float(r1_0, v1_0 + dv_f, r2_0, v2_0, 600.0)
    ratio = float(res.verified_probability) / pc_float
    assert 0.5 < ratio < 2.0
    half = AO.collision_probability_at_encounter(
        state_primary=(s1[0], tuple(s1[1][i] + res.dv_vector_m_s[i] / 2
                                     for i in range(3))),
        covariance_primary_6x6=cov6, state_secondary=s2,
        covariance_secondary_6x6=cov6, dt_s=D(600), mu_m3_s2=MU,
        hard_body_radius_m=D(10))
    assert float(half.probability.probability) > 5 * float(res.verified_probability)
    tardia = AO.collision_avoidance_maneuver(
        state_primary=s1, covariance_primary_6x6=cov6,
        state_secondary=s2, covariance_secondary_6x6=cov6,
        dt_s=D(600), mu_m3_s2=MU, hard_body_radius_m=D(10),
        target_probability=target, burn_time_s=D(300))
    assert float(tardia.dv_magnitude_m_s) > float(res.dv_magnitude_m_s)
    ya = AO.collision_avoidance_maneuver(
        state_primary=s1, covariance_primary_6x6=cov6,
        state_secondary=s2, covariance_secondary_6x6=cov6,
        dt_s=D(600), mu_m3_s2=MU, hard_body_radius_m=D(10),
        target_probability=base.probability.probability)
    assert float(ya.dv_magnitude_m_s) == 0.0
    with pytest.raises(ControlError):
        AO.collision_avoidance_maneuver(
            state_primary=s1, covariance_primary_6x6=cov6,
            state_secondary=s2, covariance_secondary_6x6=cov6,
            dt_s=D(600), mu_m3_s2=MU, hard_body_radius_m=D(10),
            target_probability=target, burn_time_s=D(601))