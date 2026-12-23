# SPDX-License-Identifier: MIT
"""Secuencia de eventos de staging/guiado (capa 78, AE-LCH-001).

Oráculos: Tsiolkovsky a mano (float) por etapa con la secuencia de
masas del integrador (quemar propelente, soltar la seca salvo la
última) y consistencia con el Δv ideal de `multistage_ascent` en el
mismo escenario con pérdidas.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import ascent as A

G0 = 9.80665
ST = (A.AscentStage(D("1.8E6"), D(280), D(80000), D(8000)),
      A.AscentStage(D("3E5"), D(320), D(20000), D(2000)))
GUIDE = A.LinearTangentGuidance(2, D("0.5"), D(0))


def test_eventos_contra_tsiolkovsky_manual():
    r = A.ascent_event_sequence(ST, D(3000), D(10), guidance=GUIDE)
    mdot1 = 1.8e6 / (280.0 * G0)
    burn1 = 80000.0 / mdot1
    burn2 = 20000.0 / (3.0e5 / (320.0 * G0))
    dv1 = 280.0 * G0 * math.log(113000.0 / 33000.0)
    dv2 = 320.0 * G0 * math.log(25000.0 / 5000.0)
    assert float(r.stage_burn_times_s[0]) == pytest.approx(burn1, rel=1e-12)
    assert float(r.stage_burn_times_s[1]) == pytest.approx(burn2, rel=1e-12)
    assert float(r.stage_ideal_dv_m_s[0]) == pytest.approx(dv1, rel=1e-12)
    assert float(r.stage_ideal_dv_m_s[1]) == pytest.approx(dv2, rel=1e-12)
    assert float(r.total_ideal_dv_m_s) == pytest.approx(dv1 + dv2, rel=1e-12)
    assert float(r.final_mass_kg) == 5000.0
    kinds = [e.kind for e in r.events]
    assert kinds == ["ignition", "pitch_kick", "burnout",
                     "staging_jettison", "guidance_switch", "ignition",
                     "burnout", "final"]
    times = [float(e.time_s) for e in r.events]
    assert times == sorted(times)
    pitch = r.events[1]
    assert float(pitch.mass_after_kg) == pytest.approx(
        113000.0 - mdot1 * 10.0, rel=1e-12)
    assert float(pitch.cumulative_ideal_dv_m_s) == pytest.approx(
        280.0 * G0 * math.log(113000.0 / (113000.0 - mdot1 * 10.0)),
        rel=1e-12)
    staging = r.events[3]
    assert float(staging.mass_after_kg) == 25000.0


def test_total_ideal_iguala_al_integrador():
    r = A.ascent_event_sequence(ST, D(3000), D(10), guidance=GUIDE)
    full = A.multistage_ascent(
        ST, D(3000), D("0.3"), D(10), D(10), D("0.03"),
        D(398600441800000), D(6371000), guidance=GUIDE)
    assert float(r.total_ideal_dv_m_s) == pytest.approx(
        float(full.ideal_dv_m_s), rel=1e-9)


def test_acepta_tuplas_y_falla_cerrado():
    as_tuples = (("1.8E6", "280", "80000", "8000"),
                 ("300000", "320", "20000", "2000"))
    r = A.ascent_event_sequence(as_tuples, D(3000), D(10))
    assert [e.kind for e in r.events] == [
        "ignition", "pitch_kick", "burnout", "staging_jettison",
        "ignition", "burnout", "final"]
    for bad_pitch in (D(0), D(200)):
        with pytest.raises(ControlError):
            A.ascent_event_sequence(ST, D(3000), bad_pitch)
    with pytest.raises(ControlError):
        A.ascent_event_sequence(ST, D(3000), D(10),
                                guidance=A.LinearTangentGuidance(1, D("0.5"), D(0)))
    with pytest.raises(ControlError):
        A.ascent_event_sequence((), D(3000), D(10))
    with pytest.raises(ControlError):
        A.ascent_event_sequence((("1", "2", "3"),), D(3000), D(10))


def _full(wind=None):
    kw = {} if wind is None else {"wind_m_s": wind}
    return A.multistage_ascent(
        ST, D(3000), D("0.3"), D(10), D(10), D("0.03"),
        D(398600441800000), D(6371000), **kw)


def test_viento_cero_reproduce_el_base():
    base = _full()
    zero = _full((D(0), D(0)))
    assert zero.burnout_speed_m_s == base.burnout_speed_m_s
    assert zero.burnout_altitude_m == base.burnout_altitude_m
    assert zero.downrange_m == base.downrange_m
    assert zero.gravity_loss_m_s == base.gravity_loss_m_s
    assert zero.drag_loss_m_s == base.drag_loss_m_s
    assert zero.steering_loss_m_s == base.steering_loss_m_s
    assert zero.ideal_dv_m_s == base.ideal_dv_m_s
    assert zero.final_mass_kg == base.final_mass_kg


def test_viento_signos_y_presupuesto():
    base = _full()
    head = _full((D(0), D(-1)))
    tail = _full((D(0), D(5)))
    assert head.drag_loss_m_s > base.drag_loss_m_s
    assert tail.drag_loss_m_s > base.drag_loss_m_s
    assert head.burnout_altitude_m < base.burnout_altitude_m
    assert tail.burnout_altitude_m < base.burnout_altitude_m
    assert head.ideal_dv_m_s == base.ideal_dv_m_s
    assert tail.ideal_dv_m_s == base.ideal_dv_m_s
    assert head.final_mass_kg == base.final_mass_kg
    assert head.verified and tail.verified


def test_viento_invalido_cerrado():
    for bad in ((D(1),), (D(0), D(0), D(0)), (True, D(0)), ("a", D(0)), 5):
        with pytest.raises(ControlError):
            _full(bad)


def test_perfil_viento_constante_equivale_y_rampa():
    base = A.multistage_ascent(
        ST, D(3000), D("0.3"), D(10), D(10), D("0.03"), D(398600441800000),
        D(6371000), wind_m_s=(D(0), D(-1)))
    prof = A.multistage_ascent(
        ST, D(3000), D("0.3"), D(10), D(10), D("0.03"), D(398600441800000),
        D(6371000), wind_profile=((D(0), D(0), D(-1)), (D(100000), D(0), D(-1))))
    assert prof.burnout_speed_m_s == base.burnout_speed_m_s
    assert prof.burnout_altitude_m == base.burnout_altitude_m
    assert prof.drag_loss_m_s == base.drag_loss_m_s
    ramp = A.multistage_ascent(
        ST, D(3000), D("0.3"), D(10), D(10), D("0.03"), D(398600441800000),
        D(6371000), wind_profile=((D(0), D(0), D(-1)), (D(100000), D(0), D(1))))
    assert ramp.burnout_speed_m_s != base.burnout_speed_m_s
    with pytest.raises(ControlError):
        A.multistage_ascent(
            ST, D(3000), D("0.3"), D(10), D(10), D("0.03"), D(398600441800000),
            D(6371000), wind_profile=((D(100000), D(0), D(0)), (D(0), D(0), D(0))))
    with pytest.raises(ControlError):
        A.multistage_ascent(
            ST, D(3000), D("0.3"), D(10), D(10), D("0.03"), D(398600441800000),
            D(6371000), wind_profile=())
