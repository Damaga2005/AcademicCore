"""AE-A01/A02: geometría orbital de comunicaciones por satélite (regla 11).

Fuente: NPTEL noc17-ec14 «Satellite Communication», tarea de la semana 1 (2017),
con la «Accepted Answer» oficial (SHA-256 del PDF en
``docs/labs/AEROSPACE_VALIDACION_OFICIAL_NPTEL.md``). La instrucción ii de la
tarea fija «Tierra esférica de radio medio 6378 km»; donde el enunciado da otro
radio se usa el suyo.

Criterio (el mismo que ``test_aero_enlace_nptel``): la opción más cercana al
motor es la aceptada y la desviación relativa ≤ 5 %; para rangos, el valor del
motor cae dentro del rango aceptado y fuera de los demás.

Motor: ``orbital.satcom_geometry``. Excluidas: P1 (temperatura de ruido en
conjunción solar: no se reconstruye el modelo de la aceptada), P3 («veces que
pasa por encima en un día»: dos lecturas distintas dan 13, no se codifica una
regla). No soportada: P6 (apsides dados por suma y diferencia de altitudes: el
motor no tiene esa parametrización; el test tendría que resolver el sistema).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import satcom_geometry as G


def _check(value, options, accepted, rel_tol=0.05):
    v = float(value)
    nearest = min(options, key=lambda o: abs(v - o))
    assert nearest == accepted, (v, nearest, accepted)
    assert abs(v - accepted) / abs(accepted) <= rel_tol, (v, accepted)


R_E = 6378   # instrucción ii de la tarea


def test_s1_p2_relacion_de_velocidades_perigeo_apogeo():
    v = G.apsis_velocity_ratio(perigee_altitude_km=400, apogee_altitude_km=20000, body_radius_km=R_E)
    _check(v, (3.89, 7.07, 15.15, 2.56), 3.89)


def test_s1_p5_altura_con_periodo_de_un_dia_sidereo():
    v = G.circular_altitude_from_period_km(period_s=G.SIDEREAL_DAY_S, body_radius_km=R_E)
    _check(v, (42164, 36712, 42379, 35786), 35786)


def test_s1_p7_deriva_del_punto_subsatelite_con_24_h():
    v = G.subsatellite_drift_deg_per_solar_day(period_s=24 * 3600)
    # opciones con signo: este +, oeste −
    _check(v, (0.5, -0.5, -0.98, 0.98), -0.98)


def test_s1_p8_arco_de_visibilidad_desde_87_este():
    arc = G.geostationary_visibility_arc(satellite_longitude_deg=87, body_radius_km=R_E)
    options = {"A": (5.7, 168.3), "B": (87, 168.3), "C": (-163.3, -8.7)}
    got = (float(arc.west_longitude_deg), float(arc.east_longitude_deg))
    nearest = min(options, key=lambda k: sum(abs(g - o) for g, o in zip(got, options[k])))
    assert nearest == "A", got
    assert all(abs(g - o) <= 0.05 for g, o in zip(got, options["A"])), got


def test_s1_p9_apogeo_y_excentricidad_desde_a_y_perigeo():
    r = G.ellipse_from_semimajor_and_perigee(semimajor_km=24571, perigee_radius_km=6978, body_radius_km=R_E)
    options = {"A": (30000, 0.62), "B": (42164, 0.9), "C": (35786, 0.72), "D": (42164, 0.72)}
    got = (float(r.apogee_altitude_km), float(r.eccentricity))
    nearest = min(options, key=lambda k: sum(abs(g - o) / o for g, o in zip(got, options[k])))
    assert nearest == "C", got
    assert all(abs(g - o) / o <= 0.05 for g, o in zip(got, options["C"])), got


def test_s1_p10_angulos_de_apuntamiento_kharagpur_insat():
    r = G.geostationary_look_angles(station_latitude_deg=22, station_longitude_deg=87, satellite_longitude_deg=93,
                                    body_radius_km=6378, orbit_altitude_km=35786)
    options = {"A": (63.34, 164.33, 36367), "B": (31.34, 195.67, 42475), "C": (63.34, 165.67, 37164)}
    got = (float(r.elevation_deg), float(r.azimuth_deg), float(r.range_km))
    nearest = min(options, key=lambda k: sum(abs(g - o) / o for g, o in zip(got, options[k])))
    assert nearest == "A", got
    assert all(abs(g - o) / o <= 0.05 for g, o in zip(got, options["A"])), got


def test_s1_p11_doppler_al_salir_por_el_horizonte():
    v = float(G.max_doppler_at_horizon_hz(altitude_km=1000, frequency_ghz=D("2.65"), body_radius_km=R_E))
    ranges = {"A": (50e3, 55e3), "B": (-60e3, -50e3), "C": (55e3, 60e3), "D": (-65e3, -55e3)}
    inside = [k for k, (lo, hi) in ranges.items() if lo <= v <= hi]
    assert inside == ["C"], (v, inside)


def test_s1_p12_dv_de_inyeccion_en_el_apogeo_de_la_gto():
    r = G.gto_apogee_injection_delta_v(launch_latitude_deg=D("13.7"), launch_azimuth_deg=102,
                                       perigee_altitude_km=250, body_radius_km=R_E)
    _check(r.delta_v_km_s, (1.63, 2.64, 4.56), 1.63)


# ---------------- Oráculo independiente y propiedades (no oficiales) ----------------

@pytest.mark.parametrize("lat, lon, sat", [(22, 87, 93), (40, -3, 10), (-33, 151, 160), (60, 20, -5), (5, 0, 0)])
def test_angulos_geo_contra_look_angles_vectorial(lat, lon, sat):
    """Segundo camino: el motor vectorial ``orbital.ground.look_angles`` (ECEF, base local SEZ)
    con θ = 0 (ECI = ECEF), Tierra esférica y la misma órbita."""
    from academic_core.domain.circuits.orbital.ground import look_angles, site_position
    re_km, h_km = D(6378), D(35786)
    r = G.geostationary_look_angles(station_latitude_deg=lat, station_longitude_deg=lon, satellite_longitude_deg=sat,
                                    body_radius_km=re_km, orbit_altitude_km=h_km)
    rad = lambda x: G._rad(D(x))
    site = site_position(rad(lat), rad(lon), D(0), re_km * 1000, D(0))
    rs = (re_km + h_km) * 1000
    from academic_core.domain.circuits.math import decimal_cos, decimal_sin
    sat_vec = (rs * decimal_cos(rad(sat)), rs * decimal_sin(rad(sat)), D(0))
    la = look_angles(sat_vec, None, site, local_sidereal_rad=site.longitude_rad)
    assert abs(r.range_km * 1000 - la.range_m) < D("1E-15")
    assert abs(r.elevation_deg - G._deg(la.elevation_rad)) < D("1E-20")
    if lat != 5 or lon != sat:   # en (5, 0, 0) el acimut es 180° por ambos caminos igualmente
        assert abs(r.azimuth_deg - G._deg(la.azimuth_rad)) < D("1E-20")


def test_propiedades():
    # deriva nula con periodo sidéreo
    assert abs(G.subsatellite_drift_deg_per_solar_day(period_s=G.SIDEREAL_DAY_S)) < D("1E-40")
    # periodo sidéreo ⇔ radio geoestacionario
    assert abs(G.circular_altitude_from_period_km(period_s=G.SIDEREAL_DAY_S, body_radius_km=6378)
               - (G.geostationary_radius_km() - 6378)) < D("1E-20")
    # circular: relación de velocidades 1; e = 0 si r_p = a
    assert G.apsis_velocity_ratio(perigee_altitude_km=500, apogee_altitude_km=500, body_radius_km=6378) == 1
    assert G.ellipse_from_semimajor_and_perigee(semimajor_km=7000, perigee_radius_km=7000,
                                                body_radius_km=6378).eccentricity == 0
    # arco: con ε > 0 se estrecha; simétrico respecto al satélite
    a0 = G.geostationary_visibility_arc(satellite_longitude_deg=0, body_radius_km=6378)
    a5 = G.geostationary_visibility_arc(satellite_longitude_deg=0, body_radius_km=6378, min_elevation_deg=5)
    assert a5.half_angle_deg < a0.half_angle_deg
    assert abs(a0.west_longitude_deg + a0.east_longitude_deg) < D("1E-40")
    # arco que cruza el antimeridiano
    w = G.geostationary_visibility_arc(satellite_longitude_deg=170, body_radius_km=6378)
    assert w.east_longitude_deg < 0 < w.west_longitude_deg
    # estación en el mismo meridiano al norte: acimut 180° (mira al sur)
    s = G.geostationary_look_angles(station_latitude_deg=40, station_longitude_deg=10, satellite_longitude_deg=10,
                                    body_radius_km=6378, orbit_altitude_km=35786)
    assert abs(s.azimuth_deg - 180) < D("1E-30")
    # GTO desde el ecuador con acimut 90°: i = 0 y Δv = v_GEO − v_a
    g = G.gto_apogee_injection_delta_v(launch_latitude_deg=0, launch_azimuth_deg=90, perigee_altitude_km=250,
                                       body_radius_km=6378)
    assert abs(g.inclination_deg) < D("1E-20")
    assert abs(g.delta_v_km_s - (g.geo_speed_km_s - g.apogee_speed_km_s)) < D("1E-20")
    # Doppler ∝ f
    d1 = G.max_doppler_at_horizon_hz(altitude_km=1000, frequency_ghz=1, body_radius_km=6378)
    d2 = G.max_doppler_at_horizon_hz(altitude_km=1000, frequency_ghz=2, body_radius_km=6378)
    assert abs(d2 - 2 * d1) < D("1E-20")


@pytest.mark.parametrize("call", [
    lambda: G.apsis_velocity_ratio(perigee_altitude_km=500, apogee_altitude_km=400, body_radius_km=6378),
    lambda: G.circular_altitude_from_period_km(period_s=600, body_radius_km=6378),
    lambda: G.ellipse_from_semimajor_and_perigee(semimajor_km=7000, perigee_radius_km=7100, body_radius_km=6378),
    lambda: G.ellipse_from_semimajor_and_perigee(semimajor_km=7000, perigee_radius_km=6000, body_radius_km=6378),
    lambda: G.geostationary_visibility_arc(satellite_longitude_deg=0, body_radius_km=6378, min_elevation_deg=90),
    lambda: G.geostationary_look_angles(station_latitude_deg=85, station_longitude_deg=0, satellite_longitude_deg=0,
                                        body_radius_km=6378, orbit_altitude_km=35786),
    lambda: G.geostationary_look_angles(station_latitude_deg=0, station_longitude_deg=0, satellite_longitude_deg=0,
                                        body_radius_km=6378, orbit_altitude_km=35786),
    lambda: G.gto_apogee_injection_delta_v(launch_latitude_deg=10, launch_azimuth_deg=270, perigee_altitude_km=250,
                                           body_radius_km=6378),
    lambda: G.max_doppler_at_horizon_hz(altitude_km=0, frequency_ghz=1, body_radius_km=6378),
    lambda: G.subsatellite_drift_deg_per_solar_day(period_s=1.5),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()


def test_inclinacion_de_lanzamiento_segunda_transcripcion():
    # S1-P12 al 5 % no distingue cos i = cos φ·sin Az de i = φ (1,55 frente a 1,63 km/s).
    import math
    g = G.gto_apogee_injection_delta_v(launch_latitude_deg=D("13.7"), launch_azimuth_deg=102,
                                       perigee_altitude_km=250, body_radius_km=6378)
    i = math.degrees(math.acos(math.cos(math.radians(13.7)) * math.sin(math.radians(102))))
    assert abs(float(g.inclination_deg) - i) < 1e-10
    # acimut 90°: i = latitud
    g90 = G.gto_apogee_injection_delta_v(launch_latitude_deg=28, launch_azimuth_deg=90, perigee_altitude_km=250,
                                         body_radius_km=6378)
    assert abs(g90.inclination_deg - 28) < D("1E-20")
