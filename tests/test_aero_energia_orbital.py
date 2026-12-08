# SPDX-License-Identifier: MIT
"""Dominio de ``energy_state`` / ``problems.energia_orbital`` (AS-32).

Oráculos independientes:
- vis-viva con la elipse del apagado (``burnout_orbit``): la velocidad en el apoapsis por energía coincide con
  h/r_a del otro motor;
- el escape coincide con ``hyperbolic_excess`` (AM-10);
- en vertical, r_max = −μ/En es el apoapsis del límite e → 1 de ``burnout_orbit`` con γ → 0.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


MU = "3.986004418E5 km^3/s^2"


def test_vis_viva_igual_que_apoapsis_del_apagado():
    b = P.orbita_desde_apagado(mu=MU, r="6678 km", speed="8 km/s", flight_path_angle="10 deg")
    e = P.energia_orbital(mu=MU, speed="8 km/s", r="6678 km", r_target=f"{b.ellipse.ra_km} km")
    assert (e.v_at_r - b.ellipse.va_m_s).copy_abs() < D("1E-30")


def test_escape_igual_que_exceso_hiperbolico():
    e = P.energia_orbital(mu=MU, speed="12 km/s", r="7000 km")
    h = P.exceso_hiperbolico(mu=MU, burnout_speed="12 km/s", r="7000 km")
    assert (e.v_inf - h.v_inf_m_s).copy_abs() < D("1E-30") and (e.v_escape_r0 - h.v_escape_m_s).copy_abs() < D("1E-30")


def test_vertical_es_limite_del_apagado():
    e = P.energia_orbital(mu=MU, speed="3 km/s", r="6378 km")
    b = P.orbita_desde_apagado(mu=MU, r="6378 km", speed="3 km/s", zenith_angle="1E-4 deg")
    assert (e.r_max_vertical - b.ellipse.ra_m).copy_abs() < D("1E-2")


def test_no_alcanza_el_radio():
    with pytest.raises(ControlError) as ei:
        P.energia_orbital(mu=MU, speed="3 km/s", r="6378 km", r_target="8000 km")
    assert ei.value.status == ControlStatus.INVALID


def test_propiedades_fuera_de_dominio():
    hyp = P.energia_orbital(mu=MU, speed="15 km/s", r="6378 km")
    ell = P.energia_orbital(mu=MU, speed="3 km/s", r="6378 km")
    with pytest.raises(ControlError):
        _ = hyp.r_max_vertical_km
    with pytest.raises(ControlError):
        _ = ell.v_inf_km_s
    with pytest.raises(ControlError):
        _ = ell.v_at_r_km_s
    with pytest.raises(ControlError):
        _ = ell.max_altitude_vertical_km     # sin radio del cuerpo


def test_energia_nula_exacta():
    import math  # noqa: F401
    e = P.energia_orbital(mu="2 m^3/s^2", speed="1 m/s", r="4 m")      # v² = 2μ/r ⇒ En = 0
    assert e.energy == 0 and e.v_inf is None and e.r_max_vertical is None


@pytest.mark.parametrize("kw", [dict(speed="-1 km/s"), dict(r="0 km"), dict(mu="0 km^3/s^2")])
def test_invalidos(kw):
    base = dict(mu=MU, speed="3 km/s", r="6378 km")
    base.update(kw)
    with pytest.raises(ControlError):
        P.energia_orbital(**base)


def test_borde_justo_por_encima_de_rmax():
    """r un poco mayor que r_max: v² < 0 por poco (≈ −1E-4 m²/s²); el motor no lo redondea a 0."""
    e = P.energia_orbital(mu=MU, speed="3 km/s", r="6378 km")
    r = e.r_max_vertical * (1 + D("1E-12"))
    with pytest.raises(ControlError):
        P.energia_orbital(mu=MU, speed="3 km/s", r="6378 km", r_target=f"{r} m")
    ok = P.energia_orbital(mu=MU, speed="3 km/s", r="6378 km", r_target=f"{e.r_max_vertical} m")
    assert ok.v_at_r < D("1E-10")
