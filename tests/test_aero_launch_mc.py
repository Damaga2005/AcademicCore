# SPDX-License-Identifier: MIT
"""Dispersión Monte Carlo del ascenso (capa 74, AE-LCH-002).

Oráculos: con sigmas 0 cada muestra debe ser bit a bit el determinista
`launch_ascent_maxq` (media = min = max = p05 = p95, desviación 0);
misma semilla reproduce las estadísticas exactas y otra semilla cambia
la media; el cuartil superior del factor de empuje debe dar apogeo medio
mayor que el inferior (más empuje, más alto, sin pasar por el motor).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    launch_ascent_maxq,
    launch_ascent_monte_carlo,
)

KW = dict(initial_mass_kg=D(10000), propellant_mass_kg=D(8000),
          thrust_n=D(392270), mass_flow_kg_s=D(160), cd_area_m2=D(1),
          step_s=D(1))
SIG = dict(thrust_sigma_rel=D("0.03"), rho0_sigma_rel=D("0.10"),
           cd_area_sigma_rel=D("0.05"))


def test_sigma_cero_identico_al_determinista():
    det = launch_ascent_maxq(**KW)
    z = launch_ascent_monte_carlo(**KW, num_samples=12, seed=3,
                                  thrust_sigma_rel=0, rho0_sigma_rel=0,
                                  cd_area_sigma_rel=0)
    assert z.deterministic.apogee_m == det.apogee_m
    assert z.apogee_mean_m == det.apogee_m
    assert z.apogee_min_m == det.apogee_m == z.apogee_max_m
    assert z.apogee_p05_m == z.apogee_p95_m == det.apogee_m
    assert z.apogee_std_m == 0.0 and z.max_q_std_pa == 0.0
    assert z.max_q_mean_pa == det.max_q_pa
    assert all(s[0] == 1.0 and s[1] == 1.0 and s[2] == 1.0
               for s in z.samples)


def test_dispersion_reproducible_y_monotona():
    r = launch_ascent_monte_carlo(**KW, num_samples=120, seed=7, **SIG)
    again = launch_ascent_monte_carlo(**KW, num_samples=120, seed=7, **SIG)
    assert r.apogee_mean_m == again.apogee_mean_m
    assert r.liftoff_count == 120
    det = r.deterministic
    assert r.apogee_std_m > 0 and r.max_q_std_pa > 0
    assert r.apogee_min_m < det.apogee_m < r.apogee_max_m
    assert r.apogee_p05_m <= r.apogee_p95_m
    ordered = sorted(r.samples, key=lambda s: s[0])
    q = len(ordered) // 4
    bottom = sum(s[3] for s in ordered[:q]) / q
    top = sum(s[3] for s in ordered[-q:]) / q
    assert top > bottom
    other = launch_ascent_monte_carlo(**KW, num_samples=120, seed=8, **SIG)
    assert other.apogee_mean_m != r.apogee_mean_m


def test_dominio_mc():
    with pytest.raises(ControlError):
        launch_ascent_monte_carlo(**KW, num_samples=0, seed=7)
    with pytest.raises(ControlError):
        launch_ascent_monte_carlo(**KW, num_samples=10, seed=True)
    with pytest.raises(ControlError):
        launch_ascent_monte_carlo(**KW, num_samples=10, seed=7,
                                  thrust_sigma_rel=D("-0.1"))
    with pytest.raises(ControlError):
        launch_ascent_monte_carlo(**KW, num_samples=10, seed=7,
                                  rho0_sigma_rel=D("0.5"))


def test_viento_cero_bit_exact():
    base = launch_ascent_maxq(**KW)
    zero = launch_ascent_maxq(wind_vertical_m_s=D(0),
                                 wind_horizontal_m_s=D(0), **KW)
    assert zero.apogee_m == base.apogee_m
    assert zero.max_q_pa == base.max_q_pa
    assert zero.burnout_speed_m_s == base.burnout_speed_m_s


def test_viento_signos_determinista():
    base = launch_ascent_maxq(**KW)
    hw = launch_ascent_maxq(wind_horizontal_m_s=D(20), **KW)
    wv = launch_ascent_maxq(wind_vertical_m_s=D(10), **KW)
    assert hw.apogee_m < base.apogee_m
    assert wv.apogee_m > base.apogee_m


def test_mc_viento_fijo_y_dispersion_horizontal():
    mc = launch_ascent_monte_carlo(
        **KW, num_samples=20, seed=7, thrust_sigma_rel=0,
        rho0_sigma_rel=0, cd_area_sigma_rel=0,
        wind_horizontal_m_s=D(15))
    assert mc.apogee_mean_m == mc.deterministic.apogee_m
    assert mc.samples[0][9] == 0.0
    a = launch_ascent_monte_carlo(
        **KW, num_samples=20, seed=7, thrust_sigma_rel=0,
        rho0_sigma_rel=0, cd_area_sigma_rel=0,
        wind_horizontal_sigma_m_s=D(5))
    b = launch_ascent_monte_carlo(
        **KW, num_samples=20, seed=7, thrust_sigma_rel=0,
        rho0_sigma_rel=0, cd_area_sigma_rel=0,
        wind_horizontal_sigma_m_s=D(5))
    c = launch_ascent_monte_carlo(
        **KW, num_samples=20, seed=8, thrust_sigma_rel=0,
        rho0_sigma_rel=0, cd_area_sigma_rel=0,
        wind_horizontal_sigma_m_s=D(5))
    assert a.samples == b.samples
    assert a.samples != c.samples
    assert any(s[9] != 0.0 for s in a.samples)


def test_mc_viento_sigma_invalido():
    with pytest.raises(ControlError):
        launch_ascent_monte_carlo(**KW, num_samples=2, seed=1,
                                  wind_horizontal_sigma_m_s=D(-1))


def test_launch_mc_us76_sin_dispersion_es_determinista():
    from decimal import Decimal as DD

    from academic_core.domain.circuits.orbital.spacecraft_systems import (
        launch_ascent_maxq,
        launch_ascent_monte_carlo,
    )

    kw = dict(initial_mass_kg=DD(10000), propellant_mass_kg=DD(8000),
              thrust_n=DD(392270), mass_flow_kg_s=DD(160), cd_area_m2=DD(1),
              step_s=DD(1))
    det = launch_ascent_maxq(atmosphere_model="us76", **kw)
    mc = launch_ascent_monte_carlo(atmosphere_model="us76", num_samples=5, seed=3,
                                   thrust_sigma_rel=DD(0), rho0_sigma_rel=DD(0),
                                   cd_area_sigma_rel=DD(0), **kw)
    assert mc.deterministic.atmosphere_model == "us76"
    assert mc.apogee_mean_m == pytest.approx(det.apogee_m, rel=1e-12)
    assert mc.max_q_mean_pa == pytest.approx(det.max_q_pa, rel=1e-12)
