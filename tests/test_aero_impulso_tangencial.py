# SPDX-License-Identifier: MIT
"""AE impulso tangencial (AM-08): dominio y oráculo independiente.

El oráculo es ``orbita_desde_apagado`` con un ángulo cenital de 90°: Braeunig 4.26-4.27, ecuación cuadrática de
ra y rp, otra formulación. Se cubren además el impulso en el apoapsis, la unidad SI, la órbita no elíptica, Δv
que anula la velocidad, el parser y el fallo cerrado.
"""

from __future__ import annotations

import dataclasses
import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


@pytest.mark.parametrize("pct", ["5 %", "20 %", "-10 %", "35 %"])
def test_frente_a_orbita_desde_apagado(pct):
    r = P.impulso_tangencial(mu="398600.4418 km^3/s^2", r="7000 km", percent_of_speed=pct)
    b = P.orbita_desde_apagado(mu="398600.4418 km^3/s^2", speed=f"{r.v_after} m/s", zenith_angle="90 deg",
                               r=f"{r.r} m")
    assert abs(b.ellipse.ra_m - r.r_apoapsis) / r.r_apoapsis < D("1E-25")
    assert abs(b.ellipse.rp_m - r.r_periapsis) / r.r_periapsis < D("1E-25")


def test_apoapsis_sube_periapsis():
    r = P.impulso_tangencial(mu="1 DU^3/TU^2", a="2 DU", e="0.5", at="apoapsis", delta_v="0.05 DU/TU")
    assert abs(r.r_apoapsis - 3) < D("1E-30") and r.r_periapsis > 1
    r2 = P.impulso_tangencial(mu="1 DU^3/TU^2", a="2 DU", e="0.5", at="apoapsis", delta_v="0 DU/TU")
    assert abs(r2.a - 2) < D("1E-30") and abs(r2.e - D("0.5")) < D("1E-30")


def test_circular_sin_impulso():
    r = P.impulso_tangencial(mu="1 DU^3/TU^2", r="1 DU", percent_of_speed="0 %")
    assert abs(r.e) < D("1E-20") and abs(r.a - 1) < D("1E-30")


def test_no_eliptica_y_velocidad_nula():
    with pytest.raises(ControlError) as e:
        P.impulso_tangencial(mu="1 DU^3/TU^2", r="1 DU", percent_of_speed="50 %")   # √2 > 1,5? no: 1,5 > √2
    assert e.value.status == ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as e:
        P.impulso_tangencial(mu="1 DU^3/TU^2", r="1 DU", percent_of_speed="-100 %")
    assert e.value.status == ControlStatus.INVALID


@pytest.mark.parametrize("kw", [dict(r="1 DU"), dict(r="1 DU", a="1 DU", delta_v="0.1 DU/TU"),
                                dict(a="1 DU", delta_v="0.1 DU/TU"), dict(a="1 DU", e="1", delta_v="0 DU/TU"),
                                dict(r="1 km", delta_v="0.1 DU/TU"), dict(r="1 DU", percent_of_speed="20"),
                                dict(a="1 DU", e="0.1", at="perigeo", delta_v="0 DU/TU")])
def test_entradas_invalidas(kw):
    with pytest.raises(ControlError):
        P.impulso_tangencial(mu="1 DU^3/TU^2", **kw)


def test_fallo_cerrado(monkeypatch):
    real = OS.tangential_impulse

    def broken(*a):
        r = real(*a)
        return dataclasses.replace(r, checks=(dataclasses.replace(r.checks[0], passed=False),) + r.checks[1:])
    monkeypatch.setattr(OS, "tangential_impulse", broken)
    with pytest.raises(ControlError) as e:
        P.impulso_tangencial(mu="1 DU^3/TU^2", r="1 DU", percent_of_speed="20 %")
    assert e.value.status == ControlStatus.INCONSISTENT
