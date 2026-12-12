# SPDX-License-Identifier: MIT
"""Optimización de estrategia de transferencia (capa 77, AE-PRO-002).

Oráculos: el mejor candidato nunca empeora a ninguno (mínimo exacto de
la tupla); con Δi=0 la bielíptica iguala al optimizador existente y
Hohmann a `hohmann_transfer`; con Δi grande la bielíptica con plano en
el apoapsis (rb en la cota de búsqueda, límite asintótico) bate al
split Hohmann; a igual radio el óptimo degenera al plano puro
2·vc·sin(Δi/2) calculado a mano; el propelente sigue Tsiolkovsky a
igual Isp.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    edelbaum_delta_v,
)
from academic_core.domain.circuits.orbital.maneuvers import (
    bielliptic_optimize_apogee,
    hohmann_transfer,
    trajectory_transfer_optimize,
)

MU = D(398600441800000)
KW = dict(initial_mass_kg=D(1000), isp_s=D(320))


def _cand(result, name):
    return {c.name: c for c in result.candidates}[name]


def test_siempre_el_minimo_y_propelente():
    r = trajectory_transfer_optimize(r1_m=D(7000000), r2_m=D(14000000),
                                     mu_m3_s2=MU,
                                     delta_inclination_rad=D("0.497"),
                                     **KW)
    assert {c.name for c in r.candidates} == {
        "hohmann_optimal_split", "bielliptic_plane_apogee",
        "edelbaum_low_thrust"}
    assert r.best_dv_m_s == min(c.dv_m_s for c in r.candidates)
    prop_hand = 1000.0 * (1.0 - math.exp(
        -float(r.best_dv_m_s) / (320.0 * 9.80665)))
    assert abs(float(r.best_propellant_kg) - prop_hand) < 1e-6 * prop_hand
    vc2 = math.sqrt(float(MU) / 14000000.0)
    bound = float(hohmann_transfer(D(7000000), D(14000000), MU).dv_total_m_s) \
        + 2.0 * vc2 * math.sin(0.497 / 2.0)
    assert float(r.best_dv_m_s) <= bound


def test_coplanar_contra_kernels():
    r = trajectory_transfer_optimize(r1_m=D(7000000), r2_m=D(14000000),
                                     mu_m3_s2=MU,
                                     delta_inclination_rad=D(0), **KW)
    bo = bielliptic_optimize_apogee(r1_m=D(7000000), r2_m=D(14000000),
                                    mu_m3_s2=MU)
    assert _cand(r, "bielliptic_plane_apogee").dv_m_s == bo.dv_total_m_s
    hoh = hohmann_transfer(D(7000000), D(14000000), MU)
    assert abs(float(_cand(r, "hohmann_optimal_split").dv_m_s)
               - float(hoh.dv_total_m_s)) < 1e-9
    ed = edelbaum_delta_v(r1_m=D(7000000), r2_m=D(14000000),
                          delta_inclination_rad=D(0), mu_m3_s2=MU)
    assert abs(float(_cand(r, "edelbaum_low_thrust").dv_m_s)
               - float(ed)) < 1e-9


def test_plano_grande_gana_bielliptica():
    r = trajectory_transfer_optimize(r1_m=D(7000000), r2_m=D(10500000),
                                     mu_m3_s2=MU,
                                     delta_inclination_rad=D("1.2"), **KW)
    assert r.best_name == "bielliptic_plane_apogee"
    assert float(r.best_dv_m_s) < float(
        _cand(r, "hohmann_optimal_split").dv_m_s)


def test_mismo_radio_plano_puro():
    r = trajectory_transfer_optimize(r1_m=D(7000000), r2_m=D(7000000),
                                     mu_m3_s2=MU,
                                     delta_inclination_rad=D("0.497"), **KW)
    vc = math.sqrt(float(MU) / 7000000.0)
    hand = 2.0 * vc * math.sin(0.497 / 2.0)
    assert abs(float(r.best_dv_m_s) - hand) < 1e-9 * hand
    rb_ratio = float(_cand(r, "bielliptic_plane_apogee").rb_optimal_m) / 7000000.0
    assert abs(rb_ratio - 1.0) < 1e-6


def test_dominio():
    for di in (D("-0.1"), D("3.2")):
        with pytest.raises(ControlError):
            trajectory_transfer_optimize(
                r1_m=D(7000000), r2_m=D(14000000), mu_m3_s2=MU,
                delta_inclination_rad=di, **KW)
    with pytest.raises(ControlError):
        trajectory_transfer_optimize(
            r1_m=D(7000000), r2_m=D(14000000), mu_m3_s2=MU,
            initial_mass_kg=D(1000), isp_s=D(0))