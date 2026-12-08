# SPDX-License-Identifier: MIT
"""Dominio de las ampliaciones usadas por los exámenes AE1102: ascenso vertical por T/W, Isp, Δv ideal y velocidad de
apagado; duración del paso más largo; distancia mínima estación-órbita; maniobra combinada; «h min» sin segundos.

Oráculos independientes: integración RK4 en coma flotante del ascenso, barrido por fuerza bruta de la órbita inclinada
(posiciones 3D) para la distancia mínima, construcción vectorial para la maniobra combinada."""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import statement as S


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def _rk4(m0, mp, c, q, g, n=20000):
    tb = mp / q
    h = tb / n
    v = z = 0.0

    def acc(t):
        return q * c / (m0 - q * t) - g

    for i in range(n):
        t = i * h
        k1v, k1z = acc(t), v
        k2v, k2z = acc(t + h / 2), v + h / 2 * k1v
        k3v, k3z = acc(t + h / 2), v + h / 2 * k2v
        k4v, k4z = acc(t + h), v + h * k3v
        v += h / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        z += h / 6 * (k1z + 2 * k2z + 2 * k3z + k4z)
    return tb, v, z


@pytest.mark.parametrize("n,g,isp,g0,dv", [("1.5", "3.70", "300", "9.81", "3.5"), ("2.2", "9.80665", "250", "9.80665",
                                                                                  "2.0"), ("1.05", "1.62", "420", "9.81", "4.1")])
def test_tw_isp_dv_contra_rk4(n, g, isp, g0, dv):
    x = P.ascenso_vertical(initial_mass="1000 kg", g=f"{g} m/s^2", thrust_to_weight=n, isp=f"{isp} s", g0=f"{g0} m/s^2",
                           ideal_delta_v=f"{dv} km/s")
    assert x.verified
    c = float(isp) * float(g0)
    m0 = 1000.0
    mf = m0 * math.exp(-float(dv) * 1000 / c)
    q = float(n) * m0 * float(g) / c
    tb, v, z = _rk4(m0, m0 - mf, c, q, float(g))
    assert float(x.thrust_n) == pytest.approx(float(n) * m0 * float(g), rel=1e-12)
    assert float(x.final_mass_kg) == pytest.approx(mf, rel=1e-12)
    assert float(x.ideal_delta_v_m_s) == pytest.approx(float(dv) * 1000, rel=1e-12)
    assert float(x.burn_time_s) == pytest.approx(tb, rel=1e-12)
    assert float(x.burnout_speed_m_s) == pytest.approx(v, rel=1e-8)
    assert float(x.burnout_height_m) == pytest.approx(z, rel=1e-7)
    assert x.gravity_loss_m_s == x.g_m_s2 * x.burn_time_s
    assert float(x.liftoff_acceleration_m_s2) == pytest.approx((float(n) - 1) * float(g), rel=1e-12)
    assert float(x.burnout_acceleration_m_s2) == pytest.approx(q * c / mf - float(g), rel=1e-12)
    assert float(x.coast_time_s) == pytest.approx(v / float(g), rel=1e-8)
    # caída libre desde el apogeo: energía
    assert float(x.impact_speed_m_s) ** 2 == pytest.approx(2 * float(g) * float(x.apex_height_m), rel=1e-12)


def test_velocidad_apagado_ida_y_vuelta():
    x = P.ascenso_vertical(dry_mass="800 kg", burnout_speed="3 km/s", isp="300 s", g0="9.81 m/s^2", g="9.81 m/s^2",
                           burn_time="90 s")
    assert x.verified
    tb, v, _ = _rk4(float(x.initial_mass_kg), float(x.propellant_mass_kg), 2943.0, float(x.mass_flow_kg_s), 9.81)
    assert v == pytest.approx(3000.0, rel=1e-8) and tb == pytest.approx(90.0, rel=1e-12)
    assert x.final_mass_kg == D(800)
    # el mismo cohete dado por masa en seco + propulsante + tiempo reproduce la velocidad
    y = P.ascenso_vertical(dry_mass="800 kg", propellant_mass=f"{x.propellant_mass_kg} kg", isp="300 s",
                           g0="9.81 m/s^2", g="9.81 m/s^2", burn_time="90 s")
    assert abs(y.burnout_speed_m_s - 3000) < D("1E-30")


def test_caudal_por_empuje_equivale():
    a = P.ascenso_vertical(initial_mass="500 kg", propellant_mass="300 kg", exhaust_velocity="2500 m/s",
                           thrust="10 kN")
    b = P.ascenso_vertical(initial_mass="500 kg", propellant_mass="300 kg", exhaust_velocity="2500 m/s",
                           mass_flow="4 kg/s")
    assert a.burnout_height_m == b.burnout_height_m and a.thrust_kn == D(10)


@pytest.mark.parametrize("kw", [
    dict(initial_mass="1000 kg", isp="300 s", ideal_delta_v="1 km/s"),  # sin caudal
    dict(initial_mass="1000 kg", isp="300 s", exhaust_velocity="2900 m/s", ideal_delta_v="1 km/s", burn_time="10 s"),
    dict(initial_mass="1000 kg", isp="300 s", ideal_delta_v="1 km/s", propellant_mass="10 kg", burn_time="10 s"),
    dict(initial_mass="1000 kg", isp="300 s", ideal_delta_v="1 km/s", thrust="20 kN", burn_time="10 s"),
    dict(initial_mass="1000 kg", isp="300 s", ideal_delta_v="1 km/s", thrust_to_weight="1"),  # empuje = peso
    dict(initial_mass="1000 kg", isp="300 s", ideal_delta_v="1 km/s", thrust_to_weight="-2"),
    dict(dry_mass="800 kg", burnout_speed="3 km/s", isp="300 s", burn_time="90 s", initial_mass="3000 kg"),
    dict(dry_mass="800 kg", burnout_speed="3 km/s", isp="300 s", mass_flow="20 kg/s"),
    dict(dry_mass="800 kg", burnout_speed="3 km/s", isp="300 s", burn_time="90 s", propellant_mass="2000 kg"),
    dict(dry_mass="800 kg", burnout_speed="3 km/s", isp="300 s", burn_time="90 s", ideal_delta_v="3 km/s"),
    dict(burnout_speed="3 km/s", isp="300 s", burn_time="90 s"),
    dict(dry_mass="800 kg", initial_mass="1000 kg", propellant_mass="200 kg", isp="300 s", burn_time="10 s"),
    dict(dry_mass="800 kg", isp="300 s", burn_time="10 s"),
])
def test_rechazos(kw):
    with pytest.raises(ControlError) as e:
        P.ascenso_vertical(**kw)
    assert e.value.status == ControlStatus.INVALID


def test_tobera_excluye_isp_y_caudal():
    nz = dict(chamber_pressure="5 bar", chamber_temperature="500 K", k="1.4", molar_mass="20", throat_area="0.1 m^2",
              exit_pressure="1 bar")
    for extra in (dict(isp="300 s"), dict(thrust="1 kN"), dict(burn_time="5 s")):
        with pytest.raises(ControlError):
            P.ascenso_vertical(initial_mass="1000 kg", propellant_mass="500 kg", nozzle=nz, **extra)


# -- paso más largo -----------------------------------------------------------------------------

@pytest.mark.parametrize("h,eps", [("350 km", "0 deg"), ("519 km", "20 deg"), ("20000 km", "10 deg")])
def test_paso_mas_largo(h, eps):
    x = P.cobertura(altitude=h, min_elevation=eps, body_radius="6378 km", mu="398600.44 km^3/s^2")
    assert x.verified
    r = 6378e3 + float(S.parse(h, "length"))
    e = float(S.parse(eps, "angle"))
    lam = math.pi / 2 - e - math.asin(6378e3 * math.cos(e) / r)
    period = 2 * math.pi * math.sqrt(r ** 3 / 398600.44e9)
    assert float(x.max_pass_time_s) == pytest.approx(lam / math.pi * period, rel=1e-12)
    assert float(x.max_pass_percent) == pytest.approx(100 * lam / math.pi, rel=1e-12)
    assert P.cobertura(altitude=h, min_elevation=eps, body_radius="6378 km").max_pass_time_s is None


# -- distancia mínima ---------------------------------------------------------------------------

def _brute(h, inc, lat, re=6378.0, n=3600):
    r = re + h
    i, f = math.radians(inc), math.radians(lat)
    st = (re * math.cos(f), 0.0, re * math.sin(f))

    def dist(u):  # todas las posiciones de la órbita y todos los nodos (por simetría, giro del nodo = longitud)
        z = r * math.sin(i) * math.sin(u)
        rho = math.sqrt(max(r * r - z * z, 0.0))
        return math.dist(st, (rho, 0.0, z))

    k = min(range(n), key=lambda j: dist(2 * math.pi * j / n))
    a, b = 2 * math.pi * (k - 1) / n, 2 * math.pi * (k + 1) / n
    for _ in range(200):  # refinamiento por sección áurea alrededor del mejor punto del barrido
        m1, m2 = a + (b - a) * 0.381966, b - (b - a) * 0.381966
        if dist(m1) < dist(m2):
            b = m2
        else:
            a = m1
    return dist((a + b) / 2)


@pytest.mark.parametrize("h,inc,lat", [(519, 30, 35), (519, 30, 20), (800, 98, 85), (800, 98, 60), (400, 51.6, -70),
                                       (35786, 0, 45), (500, 90, 89), (500, 150, 40)])
def test_distancia_minima_fuerza_bruta(h, inc, lat):
    x = P.distancia_minima_estacion(altitude=f"{h} km", inclination=f"{inc} deg", latitude=f"{lat} deg",
                                    body_radius="6378 km")
    assert x.verified
    assert float(x.range_km) == pytest.approx(_brute(h, inc, lat), rel=2e-6, abs=1e-3)


def test_distancia_minima_bajo_la_traza_es_la_altitud():
    x = P.distancia_minima_estacion(altitude="519 km", inclination="30 deg", latitude="-30 deg", body_radius="6378 km")
    assert x.central_angle_rad == 0 and abs(x.range_km - 519) < D("1E-40")


@pytest.mark.parametrize("kw", [dict(inclination="181 deg", latitude="10 deg"), dict(inclination="-1 deg",
                                                                                     latitude="10 deg"),
                                dict(inclination="30 deg", latitude="91 deg")])
def test_distancia_minima_rechazos(kw):
    with pytest.raises(ControlError):
        P.distancia_minima_estacion(altitude="500 km", body_radius="6378 km", **kw)


# -- maniobra combinada, ápside con signo, altitud por periodo, «h min» --------------------------

@pytest.mark.parametrize("v1,v2,a", [(1.63, 3.075, 30), (7.0, 7.0, 60), (3.0, 1.0, 180), (2.0, 5.0, 0)])
def test_maniobra_combinada_vectorial(v1, v2, a):
    x = P.maniobra_combinada(speed_1=f"{v1} km/s", speed_2=f"{v2} km/s", angle=f"{a} deg")
    t = math.radians(a)
    assert float(x.dv_km_s) == pytest.approx(math.hypot(v2 * math.cos(t) - v1, v2 * math.sin(t)), rel=1e-12, abs=1e-12)
    with pytest.raises(ControlError):
        P.maniobra_combinada(speed_1="1 km/s", speed_2="2 km/s", angle="181 deg")


def test_cambio_de_velocidad_con_signo():
    sube = P.maniobra_en_apside(mu="398600.44 km^3/s^2", body_radius="6378 km", altitude_1="350 km",
                                perigee_altitude_2="350 km", apogee_altitude_2="1000 km")
    baja = P.maniobra_en_apside(mu="398600.44 km^3/s^2", body_radius="6378 km", altitude_1="350 km",
                                perigee_altitude_2="0 km", apogee_altitude_2="350 km")
    assert sube.speed_change_km_s > 0 > baja.speed_change_km_s
    assert abs(sube.speed_change_km_s - sube.dv_km_s) < D("1E-40")
    assert abs(baja.speed_change_km_s + baja.dv_km_s) < D("1E-40")


def test_altitud_por_periodo():
    x = P.orbita_circular(mu="398600.44 km^3/s^2", period="23 h 56 min 4 s", body_radius="6378 km")
    assert x.altitude_km == x.r_km - 6378
    assert P.orbita_circular(mu="398600.44 km^3/s^2", period="23 h 56 min 4 s").altitude_km is None
    assert S.parse("23 h 56 min", "time") == 86160 and S.parse("1 h 35 min", "time") == 5700
    with pytest.raises(ControlError):
        S.parse("1 h 60 min", "time")
