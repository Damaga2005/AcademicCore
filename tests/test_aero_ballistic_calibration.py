# SPDX-License-Identifier: MIT
"""Calibración del coeficiente balístico (Oleada 6, capa 67).

Recuperación sintética: verdad generada con el RK4 del motor y Bc=50,
observaciones de altitud cada 600 s con ruido gaussiano σ=2 m (semilla
fija); el ajuste desde Bc=80 debe recuperar el valor inyectado a <5 % con
RMS de residuo al nivel del ruido. Limitación declarada: mismo modelo
directo en generación y ajuste (crimen inverso parcial), la evidencia es
de identificabilidad/optimizador con ruido, no de física independiente.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO

MU = D(398600441800000)
RE = D(6371000)
R0 = (RE + D(400000), D(0), D(0))
VC = float((MU / (RE + D(400000))).sqrt())
V0 = (D(0), D(str(VC)), D(0))
DENS = dict(density_reference_kg_m3=D("5E-12"),
            density_reference_altitude_m=D(400000),
            density_scale_height_m=D(50000), body_radius_m=RE)


def _observaciones(bc_true=50.0, sigma=2.0, seed=3):
    accel = AO.PerturbedAcceleration(
        mu_m3_s2=MU, ballistic_coefficient_kg_m2=D(str(bc_true)), **DENS)
    r, v = R0, V0
    prev = D(0)
    rng = random.Random(seed)
    obs = []
    for t in range(600, 10801, 600):
        seg = AO.rk4_propagate(accel, r, v, D(t) - prev, D(10), prev)
        r, v = seg.r_vec_m, seg.v_vec_m_s
        prev = D(t)
        alt = float((sum(x * x for x in r)).sqrt() - RE)
        obs.append((D(t), D(str(alt + rng.gauss(0, sigma)))))
    return tuple(obs)


def test_recupera_bc_inyectado():
    obs = _observaciones()
    fit = AO.fit_ballistic_coefficient(
        r0_m=R0, v0_m_s=V0, mu_m3_s2=MU, observations=obs,
        initial_guess_kg_m2=D(80), step_s=D(10), **DENS)
    assert fit.converged and fit.observations_used == 18
    assert abs(float(fit.ballistic_coefficient_kg_m2) / 50.0 - 1) < 0.05
    assert float(fit.rms_residual_m) < 5.0


def test_dominio_calibracion():
    obs = _observaciones()
    with pytest.raises(ControlError):
        AO.fit_ballistic_coefficient(
            r0_m=R0, v0_m_s=V0, mu_m3_s2=MU, observations=obs[:2],
            initial_guess_kg_m2=D(80), step_s=D(10), **DENS)
    desorden = (obs[1], obs[0]) + obs[2:]
    with pytest.raises(ControlError):
        AO.fit_ballistic_coefficient(
            r0_m=R0, v0_m_s=V0, mu_m3_s2=MU, observations=desorden,
            initial_guess_kg_m2=D(80), step_s=D(10), **DENS)