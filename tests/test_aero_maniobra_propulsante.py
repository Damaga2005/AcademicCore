# SPDX-License-Identifier: MIT
"""Dominio de ``maniobra_con_propulsante``, ``hohmann_alrededor(raise_2=…)`` y vistas nuevas (minutos, Δv total km/s).

Oráculos independientes: Tsiolkovsky escrito aparte en float (m_p = m0·(1 − e^(−Δv/(g0·Isp)))), la Hohmann con
r2 explícito (debe dar lo mismo que con la subida) y T/60.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P

MU, R = "398600.4415 km^3/s^2", "6378.137 km"


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def _apside(**k):
    base = dict(maneuver="apside", initial_mass="1000 kg", mu=MU, body_radius=R, altitude_1="1500 km",
                perigee_altitude_2="800 km", apogee_altitude_2="1500 km")
    base.update(k)
    return P.maniobra_con_propulsante(**base)


def test_tsiolkovsky_independiente():
    m = _apside(isp="300 s")
    assert m.verified
    dv = float(m.dv_m_s)
    assert abs(float(m.propellant_kg) - 1000 * (1 - math.exp(-dv / (9.80665 * 300)))) < 1e-9
    assert m.dv_m_s == m.maneuver.dv_m_s


def test_c_dada_equivale_a_isp():
    a = _apside(isp="300 s")
    b = _apside(exhaust_velocity="2941.995 m/s")
    assert abs(a.propellant_kg - b.propellant_kg) < D("1E-30")


@pytest.mark.parametrize("kw", [{}, {"isp": "300 s", "exhaust_velocity": "3000 m/s"}])
def test_isp_o_c_exactamente_uno(kw):
    with pytest.raises(ControlError) as e:
        _apside(**kw)
    assert e.value.status is ControlStatus.INVALID


def test_maniobra_desconocida():
    with pytest.raises(ControlError) as e:
        P.maniobra_con_propulsante(maneuver="bieliptica", initial_mass="1000 kg", isp="300 s", mu=MU)
    assert e.value.status is ControlStatus.INVALID


def test_hohmann_con_propulsante_suma_ambos():
    m = P.maniobra_con_propulsante(maneuver="hohmann", initial_mass="500 kg", isp="250 s", mu=MU, body_radius=R,
                                   altitude_1="400 km", altitude_2="800 km")
    assert m.dv_m_s == m.maneuver.dv1_m_s + m.maneuver.dv2_m_s


@pytest.mark.parametrize("up,exp", [("250 km", "+"), ("-250 km", "-")])
def test_raise_2_igual_a_r2_explicito(up, exp):
    a = P.hohmann_alrededor(mu=MU, r1="7000 km", raise_2=up)
    b = P.hohmann_alrededor(mu=MU, r1="7000 km", r2=("7250 km" if exp == "+" else "6750 km"))
    assert a.dv_total_m_s == b.dv_total_m_s and a.r2_m == b.r2_m


@pytest.mark.parametrize("kw", [{"r2": "8000 km"}, {"altitude_2": "800 km", "body_radius": R},
                                {"period_2": "2 h"}])
def test_raise_2_excluye_otra_orbita_2(kw):
    with pytest.raises(ControlError) as e:
        P.hohmann_alrededor(mu=MU, r1="7000 km", raise_2="100 km", **kw)
    assert e.value.status is ControlStatus.INVALID


@pytest.mark.parametrize("up", ["-7000 km", "-8000 km"])
def test_raise_2_radio_no_positivo(up):
    with pytest.raises(ControlError) as e:
        P.hohmann_alrededor(mu=MU, r1="7000 km", raise_2=up)
    assert e.value.status is ControlStatus.INVALID


def test_raise_2_cero_es_misma_orbita():
    with pytest.raises(ControlError):
        P.hohmann_alrededor(mu=MU, r1="7000 km", raise_2="0 km")


def test_transfer_time_min():
    h = P.hohmann_alrededor(mu=MU, r1="7000 km", r2="9000 km")
    assert h.transfer_time_min * 60 == pytest.approx(h.transfer_time_s, rel=D("1E-40"))


def test_hohmann_plano_dv_total_km_s():
    h = P.hohmann_con_cambio_de_plano(mu=MU, body_radius=R, altitude_1="185 km", altitude_2="400 km",
                                      inclination_1="28.5 deg", inclination_2="55.6 deg")
    assert h.dv_total_km_s * 1000 == pytest.approx(h.dv_total_m_s, rel=D("1E-40"))
    assert h.dv_total_m_s == pytest.approx(h.dv1_m_s + h.dv2_m_s, rel=D("1E-40"))
