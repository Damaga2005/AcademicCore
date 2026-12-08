# SPDX-License-Identifier: MIT
"""Dominio de las entradas nuevas: cohete ideal, vuelo estacionario, equilibrio gravitatorio, órbita subida,
elipse con perigeo por periodo, V∞ desde el exceso sobre la de escape y vistas M/n hiperbólicas.

Oráculos independientes: simetría (μ1 = μ2 → d/2), ida y vuelta Δv ↔ propulsante, float con math, y la
identidad M = n·Δt en la hipérbola (con ν0 = 0).
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P

MU, RE = "398600.4415 km^3/s^2", "6378.137 km"


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def _invalid(f, **k):
    with pytest.raises(ControlError) as e:
        f(**k)
    assert e.value.status is ControlStatus.INVALID


# -- equilibrio gravitatorio
def test_equilibrio_simetrico():
    x = P.punto_equilibrio_gravitatorio(mu_1=MU, mu_2=MU, distance="1000 km")
    assert x.x_from_1_km == 500 and x.x_from_2_km == 500


def test_equilibrio_mas_cerca_del_menor():
    x = P.punto_equilibrio_gravitatorio(mu_1="1 km^3/s^2", mu_2="100 km^3/s^2", distance="11 km")
    assert x.x_from_1_km == 1 and x.verified


@pytest.mark.parametrize("k", [dict(mu_1="0 km^3/s^2", mu_2=MU, distance="1 km"),
                               dict(mu_1=MU, mu_2=MU, distance="0 km")])
def test_equilibrio_rechazos(k):
    _invalid(P.punto_equilibrio_gravitatorio, **k)


# -- aceleración y órbita subida
def test_aceleracion_igual_v2_sobre_r():
    o = P.orbita_circular(mu=MU, body_radius=RE, altitude="500 km")
    assert o.gravity_acceleration_m_s2 == pytest.approx(o.v_m_s ** 2 / o.r_m, rel=D("1E-40"))


def test_raise_by_igual_a_radio():
    a = P.orbita_circular(mu=MU, r="7000 km", raise_by="300 km")
    b = P.orbita_circular(mu=MU, r="7300 km")
    assert a.period_s == b.period_s


def test_raise_by_no_positivo():
    _invalid(P.orbita_circular, mu=MU, r="7000 km", raise_by="-7000 km")


# -- elipse con perigeo por periodo / apogeo por subida
def test_elipse_periodo_y_subida_igual_a_radios():
    g = P.orbita_circular(mu=MU, period="23h56m4s")
    a = P.elipse_por_apsides(mu=MU, period_perigee="23h56m4s", apogee_above_perigee="300 km")
    b = P.elipse_por_apsides(mu=MU, r_perigee=f"{g.r_m} m", r_apogee=f"{g.r_m + 300000} m")
    assert a.e == b.e


@pytest.mark.parametrize("k", [dict(mu=MU, period_perigee="1 h", r_perigee="7000 km", r_apogee="8000 km"),
                               dict(period_perigee="1 h", r_apogee="8000 km"),
                               dict(mu=MU, r_perigee="7000 km", apogee_above_perigee="1 km", r_apogee="8000 km")])
def test_elipse_rechazos(k):
    _invalid(P.elipse_por_apsides, **k)


def test_period_min():
    e = P.elipse_por_apsides(mu=MU, r_perigee="7000 km", r_apogee="9000 km")
    assert e.period_min * 60 == pytest.approx(e.period_s, rel=D("1E-40"))


# -- V∞ desde el exceso sobre la de escape
def test_vinf_exceso_equivale_a_apagado():
    a = P.exceso_hiperbolico(mu=MU, r="7000 km", speed_above_escape="1 km/s")
    b = P.exceso_hiperbolico(mu=MU, r="7000 km", burnout_speed=f"{a.v_escape_m_s + 1000} m/s")
    assert a.v_inf_m_s == pytest.approx(b.v_inf_m_s, rel=D("1E-40"))
    assert float(a.v_inf_km_s) == pytest.approx(math.sqrt(2 * float(a.v_escape_km_s) * 1 + 1), rel=1e-12)


@pytest.mark.parametrize("k", [dict(), dict(burnout_speed="11 km/s", speed_above_escape="1 km/s")])
def test_vinf_uno_de_dos(k):
    _invalid(P.exceso_hiperbolico, mu=MU, r="7000 km", **k)


# -- hipérbola: vistas M y n
def test_hiperbola_m_igual_n_t():
    h = P.tiempo_hiperbolico(mu=MU, a="-9000 km", e="1.7", true_anomaly_0="0 deg", true_anomaly="50 deg")
    assert h.mean_rad == pytest.approx(h.mean_motion_rad_s * h.dt_s, rel=D("1E-30"))
    assert h.mean_0_rad == 0
    p = P.anomalia_tras_hiperbola(mu=MU, a="-9000 km", e="1.7", true_anomaly_0="0 deg", elapsed="1000 s")
    assert p.mean_rad == pytest.approx(p.mean_motion_rad_s * 1000, rel=D("1E-30"))


# -- cohete ideal
def test_cohete_ida_y_vuelta():
    a = P.cohete_ideal(dry_mass="800 kg", isp="320 s", delta_v="3 km/s", mass_flow="10 kg/s")
    b = P.cohete_ideal(dry_mass="800 kg", isp="320 s", propellant_mass=f"{a.propellant_mass_kg} kg",
                       burn_time=f"{a.burn_time_s} s")
    assert b.delta_v_m_s == pytest.approx(D(3000), rel=D("1E-35"))
    assert b.thrust_n == pytest.approx(a.thrust_n, rel=D("1E-35"))
    assert a.thrust_n == pytest.approx(10 * D("9.80665") * 320, rel=D("1E-40"))


def test_cohete_float():
    r = P.cohete_ideal(dry_mass="1000 kg", propellant_mass="4000 kg", isp="300 s", mass_flow="50 kg/s")
    assert float(r.delta_v_m_s) == pytest.approx(300 * 9.80665 * math.log(5), rel=1e-14)
    assert float(r.burn_time_s) == 80.0


@pytest.mark.parametrize("k", [dict(mass_flow="1 kg/s"), dict(propellant_mass="1 kg"),
                               dict(propellant_mass="1 kg", delta_v="1 m/s", mass_flow="1 kg/s"),
                               dict(propellant_mass="1 kg", mass_flow="1 kg/s", burn_time="1 s")])
def test_cohete_uno_de_dos(k):
    _invalid(P.cohete_ideal, dry_mass="100 kg", isp="300 s", **k)


# -- vuelo estacionario
def test_suspension_cero_segundos():
    h = P.propulsante_suspension(mu=MU, body_radius=RE, height="0 m", dry_mass="10 kg", isp="300 s", time="0 s")
    assert h.propellant_mass_kg == 0 and h.verified


def test_suspension_crece_con_g():
    a = P.propulsante_suspension(mu="4906E9 m^3/s^2", body_radius="1738E3 m", height="10 m", dry_mass="500 kg",
                                 isp="300 s", time="60 s")
    b = P.propulsante_suspension(mu="42810E9 m^3/s^2", body_radius="3402E3 m", height="10 m", dry_mass="500 kg",
                                 isp="300 s", time="60 s")
    assert b.propellant_mass_kg > a.propellant_mass_kg


# -- elementos desde (r, v) en unidades canónicas (du con μ en SI)
def test_elementos_du_escala_con_si():
    r, v = ["7000 km", "1000 km", "200 km"], ["-1 km/s", "7.2 km/s", "1.1 km/s"]
    si = P.elementos_orbitales(mu=MU, r=r, v=v)
    ca = P.elementos_orbitales(mu=MU, r=r, v=v, du="6378.137 km")
    assert ca.a * D("6378137") == pytest.approx(si.a, rel=D("1E-35"))
    assert ca.e == pytest.approx(si.e, abs=D("1E-35"))
    assert ca.inclination_deg == pytest.approx(si.inclination_deg, abs=D("1E-30"))
    assert ca.p * D("6378137") == pytest.approx(si.p, rel=D("1E-35"))
    assert ca.mu == 1


@pytest.mark.parametrize("k", [dict(mu="1 DU^3/TU^2", du="6378 km"), dict(mu=MU, du="6378 km", au="1.5E8 km")])
def test_elementos_du_rechazos(k):
    _invalid(P.elementos_orbitales, r=["7000 km", "0 km", "0 km"], v=["0 km/s", "7.5 km/s", "0 km/s"], **k)
