# SPDX-License-Identifier: MIT
"""Ascenso con arrastre: Max-Q, Mach y cargas (Oleada 4, capa 60; AE-LCH-002).

Oráculo independiente: integración DOP853 (scipy) de las mismas ecuaciones
declaradas (empuje constante hasta consumir el propelente, atmósfera
exponencial como datos, gravedad μ/(R+h)²) con raíz de apogeo por brentq;
sin arrastre la velocidad al burnout debe quedar el déficit gravitatorio
por debajo del Δv ideal de Tsiolkovsky.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    launch_ascent_maxq,
)

MU = 398600441800000.0
RE = 6371000.0
KW = dict(initial_mass_kg=D(10000), propellant_mass_kg=D(8000),
          thrust_n=D(392270), mass_flow_kg_s=D(160), cd_area_m2=D(1),
          step_s=D("0.5"))


def _rhs(t, y):
    h, v, m = y
    rho = 1.225 * math.exp(-h / 8500.0)
    drag = 0.5 * rho * v * abs(v) * 1.0
    burning = t < 50.0
    thrust = 392270.0 if burning else 0.0
    mdot = 160.0 if burning else 0.0
    g = MU / (RE + h) ** 2
    return [v, (thrust - drag) / m - g, -mdot]


def test_ascenso_contra_oraculo_scipy():
    r = launch_ascent_maxq(**KW)
    assert r.liftoff and r.burn_time_s == 50.0
    sol = solve_ivp(_rhs, (0, 400), [0.0, 0.0, 10000.0], method="DOP853",
                    rtol=1e-11, atol=1e-9, dense_output=True)
    y_burn = sol.sol(50.0)
    assert abs(r.burnout_speed_m_s / y_burn[1] - 1) < 0.01
    assert abs(r.burnout_altitude_m / y_burn[0] - 1) < 0.01
    ts = np.linspace(0, 50, 5001)
    hs = sol.sol(ts)[0]
    vs = sol.sol(ts)[1]
    qs = 0.5 * 1.225 * np.exp(-hs / 8500.0) * vs ** 2
    assert abs(r.max_q_pa / float(qs.max()) - 1) < 0.02
    t_ap = brentq(lambda t: sol.sol(t)[1], 50.0, 400.0)
    h_ap = float(sol.sol(t_ap)[0])
    assert abs(r.apogee_m / h_ap - 1) < 0.02
    assert abs(r.time_to_apogee_s / t_ap - 1) < 0.02


def test_sin_arrastre_y_sin_despegue():
    r = launch_ascent_maxq(**{**KW, "cd_area_m2": D(0)})
    ve = 392270.0 / 160.0
    ideal = ve * math.log(10000.0 / 2000.0)
    # Déficit = pérdida gravitatoria (~9,6 m/s² × 50 s): entre 350 y 550 m/s.
    assert 350.0 < ideal - r.burnout_speed_m_s < 550.0
    flojo = launch_ascent_maxq(
        **{**KW, "thrust_n": D(50000), "cd_area_m2": D(1)})
    assert not flojo.liftoff and flojo.apogee_m == 0.0 and flojo.max_q_pa == 0.0
    with pytest.raises(ControlError):
        launch_ascent_maxq(**{**KW, "propellant_mass_kg": D(20000)})
    with pytest.raises(ControlError):
        launch_ascent_maxq(**{**KW, "cd_area_m2": D(-1)})


def test_launch_atmosphere_us76_vs_exponential():
    exp = launch_ascent_maxq(**KW)
    us = launch_ascent_maxq(atmosphere_model="us76", **KW)
    assert exp.atmosphere_model == "exponential"
    assert us.atmosphere_model == "us76"
    assert us.max_q_pa != exp.max_q_pa
    kw0 = dict(KW)
    kw0["cd_area_m2"] = D(0)
    a = launch_ascent_maxq(**kw0)
    b = launch_ascent_maxq(atmosphere_model="us76", **kw0)
    assert a.burnout_speed_m_s == b.burnout_speed_m_s  # sin arrastre, misma trayectoria (oráculo)
    assert a.apogee_m == b.apogee_m
    with pytest.raises(ControlError):
        launch_ascent_maxq(atmosphere_model="bad", **KW)
