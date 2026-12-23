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


def test_optimizer_tof_por_candidato_y_seleccion_por_cota():
    import math
    from decimal import Decimal as DD

    from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
    from academic_core.domain.circuits.orbital.maneuvers import trajectory_transfer_optimize

    kw = dict(r1_m=DD(7000000), r2_m=DD(42164000), mu_m3_s2=DD(398600441800000),
              initial_mass_kg=DD(1000), isp_s=DD(320))
    r = trajectory_transfer_optimize(**kw)
    by = {c.name: c for c in r.candidates}
    a_h = (7000000.0 + 42164000.0) / 2.0
    tof_h = math.pi * math.sqrt(a_h ** 3 / 398600441800000.0)
    assert float(by["hohmann_optimal_split"].tof_s) == pytest.approx(tof_h, rel=1e-9)
    assert float(by["bielliptic_plane_apogee"].tof_s) > tof_h
    assert by["edelbaum_low_thrust"].tof_s is None
    assert by["edelbaum_low_thrust"].gravity_loss_m_s is None
    assert by["hohmann_optimal_split"].gravity_loss_m_s is None
    r2 = trajectory_transfer_optimize(max_tof_s=DD(36000), **kw)
    assert r2.best_name == "hohmann_optimal_split"
    assert r2.max_tof_s == DD(36000)
    with pytest.raises(ControlError) as exc:
        trajectory_transfer_optimize(max_tof_s=DD(3600), **kw)
    assert exc.value.status is ControlStatus.UNSUPPORTED


def test_optimizer_perdidas_quemado_finito_con_empuje():
    from decimal import Decimal as DD

    from academic_core.domain.circuits.orbital.maneuvers import trajectory_transfer_optimize

    kw = dict(r1_m=DD(7000000), r2_m=DD(42164000), mu_m3_s2=DD(398600441800000),
              initial_mass_kg=DD(1000), isp_s=DD(320))
    r = trajectory_transfer_optimize(thrust_n=DD(10000), **kw)
    by = {c.name: c for c in r.candidates}
    loss_h = by["hohmann_optimal_split"].gravity_loss_m_s
    assert loss_h is not None and 0 < float(loss_h) < 100.0
    assert by["edelbaum_low_thrust"].gravity_loss_m_s == DD(0)
    assert float(by["edelbaum_low_thrust"].tof_s) == pytest.approx(
        float(by["edelbaum_low_thrust"].dv_m_s) / 10.0, rel=1e-12)
    assert r.thrust_n == DD(10000)


def test_transferencia_optimizada_desde_enunciado():
    from academic_core.domain.circuits.orbital import problems as P

    r = P.transferencia_optimizada(
        r1="7000 km", r2="42164 km", mu="398600.4418 km^3/s^2",
        initial_mass="1000 kg", isp="320 s", max_tof="10 h", thrust="10 kN")
    assert r.best_name == "hohmann_optimal_split"
    assert 3700.0 < float(r.best_dv_m_s) < 3850.0
    assert r.max_tof_s is not None and float(r.max_tof_s) == 36000.0


def test_optimizer_dv_corregido_quemado_finito():
    from decimal import Decimal as DD

    from academic_core.domain.circuits.orbital.maneuvers import trajectory_transfer_optimize

    kw = dict(r1_m=DD(7000000), r2_m=DD(42164000), mu_m3_s2=DD(398600441800000),
              initial_mass_kg=DD(1000), isp_s=DD(320))
    r0 = trajectory_transfer_optimize(**kw)
    assert all(c.corrected_dv_m_s is None for c in r0.candidates)
    assert r0.best_corrected_dv_m_s is None
    r = trajectory_transfer_optimize(thrust_n=DD(10000), **kw)
    by = {c.name: c for c in r.candidates}
    h = by["hohmann_optimal_split"]
    assert h.corrected_dv_m_s is not None and h.corrected_dv_m_s > h.dv_m_s
    assert float(h.corrected_dv_m_s - h.dv_m_s) == pytest.approx(
        float(h.gravity_loss_m_s), rel=1e-9)
    assert by["edelbaum_low_thrust"].corrected_dv_m_s == by["edelbaum_low_thrust"].dv_m_s
    assert r.best_corrected_dv_m_s is not None
    assert float(r.best_corrected_dv_m_s) >= float(r.best_dv_m_s)
