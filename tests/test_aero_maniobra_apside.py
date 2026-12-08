# SPDX-License-Identifier: MIT
"""AE maniobra en un ápside común, un impulso tangente por Δv de salida y vistas nuevas: dominio y rechazos.

Evidencia independiente: Δv por la construcción vectorial (combined_burn), v = h/r en cada órbita, Hohmann (otra
función) para los casos coplanarios de circular a elipse y cambio de plano simple para circular → circular.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.maneuvers import apsis_maneuver

MU, R = "398600.44 km^3/s^2", "6378.137 km"


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def ap(**k):
    return P.maniobra_en_apside(mu=MU, body_radius=R, **k)


def test_coplanaria_es_primer_impulso_de_hohmann():
    x = ap(altitude_1="185 km", perigee_altitude_2="185 km", apogee_altitude_2="35822 km")
    h = P.hohmann_alrededor(mu=MU, body_radius=R, altitude_1="185 km", altitude_2="35822 km")
    assert abs(x.dv_m_s - h.dv1_m_s) < D("1E-35")
    assert (x.apsis_1, x.apsis_2) == ("circular", "pericentro")


def test_apocentro_es_segundo_impulso_de_hohmann():
    x = ap(perigee_altitude_1="185 km", apogee_altitude_1="35822 km", altitude_2="35822 km")
    h = P.hohmann_alrededor(mu=MU, body_radius=R, altitude_1="185 km", altitude_2="35822 km")
    assert abs(x.dv_m_s - h.dv2_m_s) < D("1E-35")
    assert (x.apsis_1, x.apsis_2) == ("apocentro", "circular")


def test_circular_a_circular_es_cambio_de_plano():
    x = ap(altitude_1="500 km", altitude_2="500 km", inclination_1="28.5 deg", inclination_2="51.6 deg")
    c = P.cambio_de_plano(mu=MU, body_radius=R, altitude="500 km", inclination_1="28.5 deg",
                          inclination_2="51.6 deg")
    assert abs(x.dv_m_s - c.dv_m_s) < D("1E-35")


def test_ley_de_cosenos_y_signo_de_di():
    a = ap(altitude_1="185 km", inclination_1="29.8 deg", perigee_altitude_2="185 km", apogee_altitude_2="35822 km")
    b = ap(altitude_1="185 km", inclination_2="29.8 deg", perigee_altitude_2="185 km", apogee_altitude_2="35822 km")
    v1, v2, th = float(a.v1_m_s), float(a.v2_m_s), math.radians(29.8)
    assert abs(float(a.dv_m_s) - math.sqrt(v1 * v1 + v2 * v2 - 2 * v1 * v2 * math.cos(th))) < 1e-6
    assert a.dv_m_s == b.dv_m_s and abs(a.delta_i_rad - D(th)) < D("1E-15")


def test_radios_igual_que_altitudes():
    a = ap(altitude_1="185 km", perigee_altitude_2="185 km", apogee_altitude_2="1000 km")
    b = P.maniobra_en_apside(mu=MU, r_1="6563.137 km", r_perigee_2="6563.137 km", r_apogee_2="7378.137 km")
    assert a.dv_m_s == b.dv_m_s and a.r_burn_m == b.r_burn_m


def test_vistas_km():
    x = ap(altitude_1="185 km", perigee_altitude_2="185 km", apogee_altitude_2="1000 km")
    assert x.v1_km_s * 1000 == x.v1_m_s and x.v2_km_s * 1000 == x.v2_m_s and x.dv_km_s * 1000 == x.dv_m_s


@pytest.mark.parametrize("kw,status", [
    (dict(altitude_1="185 km", perigee_altitude_2="300 km", apogee_altitude_2="1000 km"), ControlStatus.UNSUPPORTED),
    (dict(perigee_altitude_1="185 km", apogee_altitude_1="1000 km", perigee_altitude_2="185 km",
          apogee_altitude_2="1000 km", inclination_1="10 deg"), ControlStatus.UNSUPPORTED),
    (dict(altitude_1="185 km", altitude_2="185 km"), ControlStatus.INVALID),
    (dict(perigee_altitude_1="1000 km", apogee_altitude_1="185 km", altitude_2="185 km"), ControlStatus.INVALID),
    (dict(altitude_1="185 km", perigee_altitude_2="1000 km", apogee_altitude_2="185 km"), ControlStatus.INVALID),
    (dict(altitude_1="185 km", r_1="7000 km", altitude_2="300 km"), ControlStatus.INVALID),
    (dict(perigee_altitude_1="185 km", altitude_2="300 km"), ControlStatus.INVALID),
    (dict(altitude_1="185 km"), ControlStatus.INVALID),
    (dict(altitude_1="185 km", altitude_2="185 km", inclination_1="181 deg"), ControlStatus.INVALID),
    (dict(altitude_1="185 km", periapsis_2="185 km"), ControlStatus.INVALID),
])
def test_rechazos(kw, status):
    with pytest.raises(ControlError) as e:
        ap(**kw)
    assert e.value.status is status


def test_altitud_sin_radio():
    with pytest.raises(ControlError) as e:
        P.maniobra_en_apside(mu=MU, altitude_1="185 km", altitude_2="300 km")
    assert e.value.status is ControlStatus.INVALID


def test_nucleo_invalido():
    for args in ((D(0), D(1), D(1), D(2), D(1), D(0)), (D(1), D(1), D(1), D(2), D(1), D("NaN")),
                 (D(1), D(1), D(1), D(2), D(-1), D(0)), (True, D(1), D(1), D(2), D(1), D(0))):
        with pytest.raises(ControlError) as e:
            apsis_maneuver(*args)
        assert e.value.status is ControlStatus.INVALID


# -- un impulso tangente por Δv de salida ---------------------------------------------------

SUN = dict(mu="1.3271E11 km^3/s^2", au="149.6E6 km")


def test_departure_dv_equivale_a_a_transfer():
    x = P.un_impulso_tangente(departure_dv="11 km/s", r1="1 AU", r2="5.2 AU", **SUN)
    y = P.un_impulso_tangente(a_transfer=f"{x.a_m} m", r1="1 AU", r2="5.2 AU", **SUN)
    assert abs(x.time_of_flight_s - y.time_of_flight_s) < D("1E-20")
    assert abs(x.dv_a_m_s - D(11000)) < D("1E-30")
    assert x.a_au == x.a_m / D("149.6E9") and x.a_km == x.a_m / 1000
    assert x.v_initial_km_s == x.v_initial_m_s / 1000 and x.v_transfer_a_km_s == x.v_transfer_a_m_s / 1000
    assert x.time_of_flight_years == x.time_of_flight_s / D("31557600")


def test_departure_dv_hacia_dentro_resta():
    x = P.un_impulso_tangente(departure_dv="3 km/s", r1="1 AU", r2="0.723 AU", **SUN)
    assert x.v_transfer_a_m_s < x.v_initial_m_s and abs(x.dv_a_m_s - D(3000)) < D("1E-30")
    assert abs(x.departure_true_anomaly_rad - D(math.pi)) < D("1E-15")  # sale en el apocentro


def test_departure_dv_rechazos():
    cases = [
        (dict(departure_dv="50 km/s", r1="1 AU", r2="5.2 AU", **SUN), ControlStatus.UNSUPPORTED),  # escape
        (dict(departure_dv="40 km/s", r1="1 AU", r2="0.7 AU", **SUN), ControlStatus.INVALID),     # v < 0
        (dict(departure_dv="1 km/s", r1="1 AU", r2="5.2 AU", **SUN), ControlStatus.INVALID),      # no llega
        (dict(departure_dv="11 km/s", a_transfer="4 AU", r1="1 AU", r2="5.2 AU", **SUN), ControlStatus.INVALID),
        (dict(r1="1 AU", r2="5.2 AU", **SUN), ControlStatus.INVALID),
    ]
    for kw, st in cases:
        with pytest.raises(ControlError) as e:
            P.un_impulso_tangente(**kw)
        assert e.value.status is st, kw


def test_a_au_sin_au():
    x = P.un_impulso_tangente(mu="398600 km^3/s^2", r1="7000 km", r2="42164 km", a_transfer="30000 km")
    with pytest.raises(ControlError) as e:
        x.a_au
    assert e.value.status is ControlStatus.INVALID
    h = P.hohmann_alrededor(mu="398600 km^3/s^2", r1="7000 km", r2="42164 km")
    with pytest.raises(ControlError) as e:
        h.a_au
    assert e.value.status is ControlStatus.INVALID
    assert h.r1_km == 7000


def test_escape_desde_circular():
    c = P.orbita_circular(mu=MU, body_radius=R, altitude="185 km")
    assert c.v_escape_km_s * 1000 == c.v_escape_m_s
    assert abs(c.dv_to_escape_km_s - (D(2).sqrt() - 1) * c.v_km_s) < D("1E-40")
