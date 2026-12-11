# SPDX-License-Identifier: MIT
"""Filtro secuencial EKF de rangos (capa 40, ORACULO; AE-ORB-004 del spec maestro).

Oráculos: verdad analítica float de una órbita circular inclinada (51,6°) con
estaciones ecuatoriales fijas; comparación contra el OD batch del propio motor
(``batch_orbit_determination``) retropropagando el estado EKF al epoch 0;
efecto de Q discreta sobre la traza de la covarianza final.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO
from academic_core.domain.circuits.orbital.state_vector import propagate_state

MU_D = D("398600441800000")
MU_F = 398600441800000.0
RE = 6371000.0
A = RE + 500000.0
VC = math.sqrt(MU_F / A)
N = math.sqrt(MU_F / A ** 3)
TH0 = 0.3
INC = math.radians(51.6)


def _truth(t):
    th = TH0 + N * t
    xp, yp = A * math.cos(th), A * math.sin(th)
    vxp, vyp = -VC * math.sin(th), VC * math.cos(th)
    ci, si = math.cos(INC), math.sin(INC)
    return (np.array([xp, ci * yp, si * yp]),
            np.array([vxp, ci * vyp, si * vyp]))


def _dec_tuple(x):
    return tuple(D(str(v)) for v in x)


def _dec_mat(m):
    return tuple(tuple(D(str(v)) for v in row) for row in m)


def _dataset(noisy=True):
    stations_f = [np.array([RE, 0, 0.]), np.array([0, RE, 0.]),
                  np.array([-RE, 0, 0.]), np.array([0, -RE, 0.])]
    times = [400.0 * k for k in range(10)]
    rng = np.random.default_rng(7)
    stations, ranges = [], []
    for k, t in enumerate(times):
        r, _v = _truth(t)
        s = stations_f[k % 4]
        stations.append(s)
        noise = float(rng.normal(0, 5.0)) if noisy else 0.0
        ranges.append(float(np.linalg.norm(r - s) + noise))
    r0, v0 = _truth(0.0)
    guess_r = r0 + np.array([500., -300., 200.])
    guess_v = v0 + np.array([0.2, -0.1, 0.05])
    p0 = np.diag([1000.0 ** 2] * 3 + [0.5 ** 2] * 3)
    kw = dict(station_positions_m=tuple(_dec_tuple(s) for s in stations),
              measurement_times_s=tuple(D(str(t)) for t in times),
              measured_ranges_m=tuple(D(str(x)) for x in ranges),
              measurement_std_m=D(5),
              initial_r_m=_dec_tuple(guess_r), initial_v_m_s=_dec_tuple(guess_v),
              initial_covariance_6x6=_dec_mat(p0), mu_m3_s2=MU_D,
              initial_time_s=D(0))
    rf, vf = _truth(times[-1])
    return kw, r0, v0, rf, vf


def _norm(values):
    return float(np.linalg.norm(np.array([float(v) for v in values])))


def test_ekf_contra_verdad_inclinada_y_batch():
    kw, r0, _v0, rf, vf = _dataset(noisy=True)
    out = AO.sequential_range_orbit_determination(**kw)
    assert float(out.epoch_s) == 3600.0 and out.updates == 10
    assert _norm(np.array([float(x) for x in out.r_vec_m]) - rf) < 25.0
    assert _norm(np.array([float(x) for x in out.v_vec_m_s]) - vf) < 0.05
    assert abs(float(out.innovations_m[-1])) < 25.0
    st0 = propagate_state(out.r_vec_m, out.v_vec_m_s, D(-3600), MU_D)
    assert _norm(np.array([float(x) for x in st0.r_vec]) - r0) < 25.0
    bo = AO.batch_orbit_determination(
        station_positions_m=kw["station_positions_m"],
        measurement_times_s=kw["measurement_times_s"],
        measured_ranges_m=kw["measured_ranges_m"],
        initial_r_m=kw["initial_r_m"], initial_v_m_s=kw["initial_v_m_s"],
        mu_m3_s2=MU_D)
    assert float(bo.rms_residual_m) < 5.0
    # Mismo óptimo (linealizado): EKF retropropagado y batch coinciden a < 1 m.
    assert _norm(np.array([float(x) for x in st0.r_vec])
                 - np.array([float(x) for x in bo.r_vec_m])) < 1.0
    cov = out.covariance_6x6
    assert all(float(cov[i][i]) > 0 for i in range(6))
    for i in range(6):
        for j in range(6):
            assert abs(float(cov[i][j]) - float(cov[j][i])) < 1e-6 * max(
                1.0, abs(float(cov[i][j])))


def test_ekf_rangos_exactos():
    kw, _r0, _v0, rf, vf = _dataset(noisy=False)
    kw["measurement_std_m"] = D("0.001")
    out = AO.sequential_range_orbit_determination(**kw)
    assert _norm(np.array([float(x) for x in out.r_vec_m]) - rf) < 10.0
    assert _norm(np.array([float(x) for x in out.v_vec_m_s]) - vf) < 0.05


def test_ekf_q_discreta_infla_covarianza():
    kw, _r0, _v0, _rf, _vf = _dataset(noisy=True)
    base = AO.sequential_range_orbit_determination(**kw)
    q = np.diag([1.0] * 3 + [1e-6] * 3)
    out_q = AO.sequential_range_orbit_determination(
        process_noise_covariance_6x6=_dec_mat(q), **kw)
    trace = lambda c: sum(float(c[i][i]) for i in range(6))
    assert trace(out_q.covariance_6x6) > trace(base.covariance_6x6)


def test_ekf_dominio():
    kw, _r0, _v0, _rf, _vf = _dataset(noisy=True)
    asym = [list(row) for row in kw["initial_covariance_6x6"]]
    asym[0][1] = D(1)
    bad_cov = tuple(tuple(row) for row in asym)
    for mutated in (
            dict(kw, initial_covariance_6x6=bad_cov),
            dict(kw, measurement_std_m=D(-1)),
            dict(kw, measured_ranges_m=kw["measured_ranges_m"][:-1]),
            dict(kw, initial_time_s=D(400)),
            dict(kw, station_positions_m=(), measurement_times_s=(),
                 measured_ranges_m=())):
        with pytest.raises(ControlError):
            AO.sequential_range_orbit_determination(**mutated)