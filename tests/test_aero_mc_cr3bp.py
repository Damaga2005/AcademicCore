# SPDX-License-Identifier: MIT
"""Monte Carlo orbital y CR3BP (capa ORACULO, float declarado).

Oráculos: MC con covarianza cero contra la propagación Kepler Decimal del
motor (``propagar_estado``), reproducibilidad por semilla, escala de la
dispersión con la covarianza; CR3BP contra residuos de la ecuación colineal
recomputados en float, conservación de Jacobi y equilibrio en L1."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.advanced_orbit import (
    cr3bp_collinear_points,
    cr3bp_propagate,
    monte_carlo_orbital_propagation,
)

MU = D("398600441800000")
R0 = (D(7000000), D(0), D(0))
V0 = (D(0), D(7546), D(0))
ZERO6 = tuple(tuple(D(0) for _ in range(6)) for _ in range(6))


def test_mc_covarianza_cero_contra_kepler_decimal():
    r = monte_carlo_orbital_propagation(
        nominal_r_m=R0, nominal_v_m_s=V0, covariance_6x6=ZERO6,
        mu_m3_s2=MU, dt_s=D(3600), num_samples=20, seed=7)
    assert [float(x) for x in r.position_std_m] == [0.0, 0.0, 0.0]
    st = P.propagar_estado(mu="398600441800000 m^3/s^2",
                           r=["7000000 m", "0 m", "0 m"],
                           v=["0 m/s", "7546 m/s", "0 m/s"], time="3600 s")
    for a in range(3):
        assert abs(float(r.position_mean_m[a]) - float(st.r_vec[a])) < 50.0


def test_mc_semilla_determinista_y_escala():
    def diag(scale):
        return tuple(tuple(D(10000) * scale if (i == j and i < 3)
                           else (D("0.0001") * scale if i == j else D(0))
                           for j in range(6)) for i in range(6))

    kw = dict(nominal_r_m=R0, nominal_v_m_s=V0, mu_m3_s2=MU, dt_s=D(3600),
              num_samples=200, seed=7)
    a = monte_carlo_orbital_propagation(covariance_6x6=diag(D(1)), **kw)
    b = monte_carlo_orbital_propagation(covariance_6x6=diag(D(1)), **kw)
    assert a == b  # misma semilla: idéntico resultado
    c = monte_carlo_orbital_propagation(covariance_6x6=diag(D(4)), **kw)
    ratio = float(c.radius_std_m) / float(a.radius_std_m)
    assert 1.7 < ratio < 2.3  # sigma x2 -> dispersión ~x2 (régimen lineal)


def test_mc_no_psd_y_dominio():
    bad = tuple(tuple(D(-1) if (i == j == 0) else D(0) for j in range(6))
                for i in range(6))
    with pytest.raises(ControlError):
        monte_carlo_orbital_propagation(
            nominal_r_m=R0, nominal_v_m_s=V0, covariance_6x6=bad,
            mu_m3_s2=MU, dt_s=D(60), num_samples=10, seed=1)
    with pytest.raises(ControlError):
        monte_carlo_orbital_propagation(
            nominal_r_m=R0, nominal_v_m_s=V0, covariance_6x6=ZERO6,
            mu_m3_s2=MU, dt_s=D(60), num_samples=0, seed=1)


def test_cr3bp_puntos_colineales_tierra_luna():
    mu = 0.01215
    pts = cr3bp_collinear_points(mu=D("0.01215"))
    fx = [float(x) for x in pts]
    assert -1.01 < fx[0] < -1.0 and 0.83 < fx[1] < 0.84 and 1.15 < fx[2] < 1.16
    for x in fx:
        residuo = (x - (1 - mu) * (x + mu) / abs(x + mu) ** 3
                   - mu * (x - 1 + mu) / abs(x - 1 + mu) ** 3)
        assert abs(residuo) < 1e-9


def test_cr3bp_jacobi_y_equilibrio():
    r = cr3bp_propagate(state0=(D("0.5"), D("0.5"), D(0), D("0.3")),
                        mu=D("0.01215"), duration_tu=D(2), step_tu=D("0.005"))
    assert abs(float(r.jacobi_final - r.jacobi_initial)) < 1e-5
    l1 = cr3bp_collinear_points(mu=D("0.01215"))[1]
    eq = cr3bp_propagate(state0=(l1, D(0), D(0), D(0)), mu=D("0.01215"),
                         duration_tu=D(1), step_tu=D("0.01"))
    assert abs(float(eq.final_state[0]) - float(l1)) < 1e-6
    assert abs(float(eq.final_state[1])) < 1e-9
    with pytest.raises(ControlError):
        cr3bp_collinear_points(mu=D("0.6"))