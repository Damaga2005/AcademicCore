# SPDX-License-Identifier: MIT
"""AE maniobras: validación con problemas resueltos publicados (regla 11).

Fuente: R. A. Braeunig, *Rocket & Space Technology*, «Example Problems»
(<http://www.braeunig.us/space/problem.htm>, descargada el 2026-12-06), con
las constantes que citan sus soluciones («From Basics Constants»): radio de
la Tierra 6 378,14 km, GM de la Tierra 3,986005E14 m³/s², etc. Catálogo y
recuento en ``docs/labs/AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md``.

Cada caso **solo transcribe** el enunciado (datos con su unidad) y la cifra
impresa en la solución; el motor hace todas las cuentas. Si un enunciado
remite a otro («the satellite in problem 4.1»), se transcriben los datos de
ese otro enunciado. Tolerancia: una unidad del último dígito impreso; los
ceros finales de un entero se toman como significativos (lectura estricta:
no se adivina cuántas cifras quiso dar el autor).

Las discrepancias se dejan como ``xfail`` estricto con su diagnóstico en el
catálogo; no se ajustan tolerancias para que pasen.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

# Constantes que citan las soluciones de Braeunig.
GM_E = "3.986005E14 m^3/s^2"
R_E = "6378.14 km"
GEO_T = "86164.1 s"  # enunciado 4.3: periodo de rotación de la Tierra
GM_SUN_51 = "1.327124E20 m^3/s^2"  # citado en la solución de 5.1
AU_51 = "149.597870E9 m"  # 1 AU en la solución de 5.1
GM_MARS = "4.282831E13 m^3/s^2"  # «From Basics Constants» (4.26, 5.7)
GM_JUP = "1.26686E17 m^3/s^2"  # citado en la solución de 5.8
J2_E = "0.00108263"  # página de constantes de Braeunig (4.17)


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


# -- enunciados (solo transcripción) -----------------------------------------------

def p1_1():
    return P.empuje(mass_flow="30 kg/s", exhaust_velocity="3100 m/s", exit_pressure="5 kPa",
                    exit_area="0.7 m^2", vacuum=True)


def p1_2():  # «the spacecraft in problem 1.1 has an initial mass of 30,000 kg … one minute»
    return P.delta_v_encendido(initial_mass="30000 kg", mass_flow="30 kg/s",
                               exhaust_velocity="3100 m/s", burn_time="1 min")


def p1_3():
    return P.propulsante_necesario(dry_mass="75000 kg", exhaust_velocity="3100 m/s",
                                   delta_v="700 m/s")


def p1_4():
    return P.duracion_encendido(initial_mass="5000 kg", mass_flow="10 kg/s",
                                exhaust_velocity="3000 m/s", v_initial="7790 m/s",
                                v_final="12000 m/s")


def p1_6():
    return P.impulso_especifico(thrust="1000 kN", mass_flow="400 kg/s")


def p1_12():
    return P.cohete_multietapa(stages=[
        {"propellant": "120000 kg", "dry": "9000 kg", "isp": "260 s"},
        {"propellant": "30000 kg", "dry": "3000 kg", "isp": "320 s"},
    ], payload="3000 kg")


def p4_1():  # 4.2 y 4.25 remiten a esta misma órbita de 200 km
    return P.orbita_circular(mu=GM_E, body_radius=R_E, altitude="200 km")


def p4_3():
    return P.orbita_circular(mu=GM_E, period=GEO_T)


def p4_19():
    return P.hohmann_alrededor(mu=GM_E, body_radius=R_E, altitude_1="200 km", period_2=GEO_T)


def p4_20():
    return P.un_impulso_tangente(mu=GM_E, body_radius=R_E, altitude_1="200 km", period_2=GEO_T,
                                 a_transfer="30000 km")


def p4_21():
    return P.cambio_de_plano(mu=GM_E, body_radius=R_E, altitude="600 km",
                             inclination_1="28 deg", inclination_2="20 deg")


def p4_22():
    return P.hohmann_con_cambio_de_plano(mu=GM_E, body_radius=R_E, altitude_1="200 km",
                                         period_2=GEO_T, inclination_1="28 deg",
                                         inclination_2="0 deg")


def p4_23():
    return P.angulo_cambio_de_plano(inclination_1="30 deg", raan_1="75 deg",
                                    inclination_2="32 deg", raan_2="80 deg")


def p4_29():
    return P.exceso_hiperbolico(mu=GM_E, body_radius=R_E, altitude="200 km",
                                burnout_speed="11500 m/s")


def p4_30():
    return P.esfera_de_influencia(distance="149597870 km", planet_mass="5.9737E24 kg",
                                  sun_mass="1.9891E30 kg")


_T51 = dict(mu=GM_SUN_51, au=AU_51, r1="1.000 AU", r2="1.524 AU", a_transfer="1.300 AU")


def p5_1():
    return P.un_impulso_tangente(**_T51)


class _Phase52:
    def __init__(self):
        self.gamma_deg = P.fase_salida_un_impulso(target_angular_velocity="0.5240 deg/day",
                                                  **_T51)
        self.verified = p5_1().verified


def p5_2():
    return _Phase52()


# -- capítulo 1 (resto) y 3 ------------------------------------------------------------
# 1.5, 1.7, 1.8, 1.9: Tc, M y k salen de las gráficas LOX/queroseno que cita la solución
# (no están en el enunciado) → casos PARCIALES. 1.9 añade L* elegido por el autor y Lc de
# una figura; 1.11 toma las densidades de una tabla.
_LOX_RP1 = dict(chamber_pressure="50 atm", chamber_temperature="3470 K", k="1.221",
                molar_mass="21.40")


def p1_5():  # «expanded to operate at sea level»
    return P.velocidad_salida_tobera(k="1.221", molar_mass="21.40", chamber_temperature="3470 K",
                                     chamber_pressure="50 atm", adapted_altitude="0 m")


def p1_7():
    return P.condiciones_garganta(mass_flow="500 kg/s", **_LOX_RP1)


def p1_8():  # «optimized to operate at an elevation of 2000 meters»
    return P.salida_tobera(mass_flow="500 kg/s", adapted_altitude="2000 m", **_LOX_RP1)


def p1_9():
    return P.camara_combustion(mass_flow="500 kg/s", l_star="110 cm", half_angle="20 deg",
                               chamber_length="66 cm", **_LOX_RP1)


def p1_10():
    return P.combustion_solido(coefficient="0.1", exponent="0.3", chamber_pressure="5.0 MPa",
                               density="1.70 g/ml", channel_length="10 m", channel_diameter="1 m")


def p1_11():
    return P.densidad_propulsante(components=[
        {"fraction": "0.68", "density": "1.95 g/ml"},
        {"fraction": "0.18", "density": "2.70 g/ml"},
        {"fraction": "0.14", "density": "0.93 g/ml"},
    ])


def p3_1():  # dimensiones de la figura del enunciado; ojiva ojival
    return P.centro_de_presiones(
        nose="ojival", fins=3, l_nose="400 mm", d="200 mm", d_front="200 mm", d_rear="160 mm",
        l_transition="120 mm", x_transition="900 mm", c_root="240 mm", c_tip="120 mm",
        span="240 mm", l_mid_chord="247 mm", r_body="80 mm", x_r="120 mm", x_b="1760 mm")


# -- capítulo 4 (resto) -----------------------------------------------------------------

def p4_4():
    return P.elipse_por_apsides(mu=GM_E, body_radius=R_E, altitude_perigee="250 km",
                                altitude_apogee="500 km")


def p4_5():  # 4.6 remite a esta misma órbita
    return P.elipse_desde_perigeo(mu=GM_E, body_radius=R_E, altitude_perigee="200 km",
                                  v_perigee="7850 m/s")


def p4_7():
    return P.elipse_desde_elementos(a="6700 km", e="0.01", body_radius=R_E)


def p4_8():  # 4.9, 4.10 y 4.11 remiten a esta misma órbita
    return P.orbita_desde_apagado(mu=GM_E, body_radius=R_E, altitude="250 km", speed="7900 m/s",
                                  zenith_angle="89 deg")


def p4_12():
    return P.orientacion_lanzamiento(mu=GM_E, body_radius=R_E, altitude="250 km",
                                     speed="7900 m/s", zenith_angle="89 deg", latitude="32 deg",
                                     longitude="-60 deg", azimuth="86 deg",
                                     epoch="2000-10-20 15:00 UT")


def p4_13():
    return P.tiempo_entre_anomalias(mu=GM_E, a="7500 km", e="0.1", true_anomaly_0="30 deg",
                                    true_anomaly="90 deg")


def p4_14():
    return P.anomalia_tras(mu=GM_E, a="7500 km", e="0.1", true_anomaly_0="90 deg",
                           elapsed="20 min")


def p4_15():
    return P.estado_en_anomalia(mu=GM_E, a="7500 km", e="0.1", true_anomaly="225 deg")


def p4_16():
    return P.perturbaciones_lunisolares(inclination="51.6 deg", period="92.6 min")


def p4_17():
    return P.perturbaciones_j2(mu=GM_E, body_radius=R_E, j2=J2_E, a="7500 km", e="0.1",
                               inclination="28.5 deg")


def p4_18():  # desde el enunciado: atmósfera 1976 del motor (ρ/H) y área 2 m × 4 m del motor.
    # La tabla de la fuente da ρ = 2.62E-12, H = 58.2 km; US76-1976 del motor da 2.80E-12 y
    # H ≈ 56.5 km, así que da/dP/dV/vida discrepan por modelo (ver MISMATCH).
    return P.arrastre_desde_altitud(mu=GM_E, body_radius=R_E, altitude="400 km",
                                    frontal_width="2 m", frontal_height="4 m",
                                    mass="1000 kg", drag_coefficient="2.67")


def p4_24():
    return P.nodos_interseccion(inclination_1="30 deg", raan_1="75 deg",
                                inclination_2="32 deg", raan_2="80 deg")


_P426 = dict(mu=GM_MARS, r="100000 km", speed="5140.0 m/s", flight_path_angle="-85.300 deg")


def p4_26():
    return P.hiperbola_desde_estado(**_P426)


def p4_27():
    return P.estado_en_hiperbola(true_anomaly="75 deg", **_P426)


def p4_28():
    return P.tiempo_hiperbolico(mu=GM_E, a="-36000 km", e="1.1823", true_anomaly_0="15 deg",
                                true_anomaly="120 deg")


# -- capítulo 5 (resto): Lambert y sobrevuelos --------------------------------------------
_L53 = dict(mu=GM_SUN_51, au=AU_51, time_of_flight="207 days",
            r1=["0.473265 AU", "-0.899215 AU", "0 AU"],
            r2=["0.066842 AU", "1.561256 AU", "0.030948 AU"])


def p5_3():  # 5.4 remite a esta misma transferencia
    return P.lambert(**_L53)


def p5_5():
    return P.elementos_transferencia_lambert(**_L53)


def p5_6():
    return P.salida_hiperbolica_lambert(v_planet=["25876.6 m/s", "13759.5 m/s", "0 m/s"],
                                        mu_planet=GM_E, body_radius=R_E,
                                        parking_altitude="200 km", **_L53)


def p5_7():
    return P.aproximacion_lambert(v_planet=["-23307.8 m/s", "3112.0 m/s", "41.8 m/s"],
                                  mu_planet=GM_MARS, miss_distance="18500 km", **_L53)


def p5_8():
    return P.sobrevuelo_plano(v_planet="12740 m/s", gamma_planet="2.40 deg",
                              v_spacecraft="9470 m/s", gamma_spacecraft="39.2 deg",
                              miss_distance="-2500000 km", mu_planet=GM_JUP)


def _stage(i, attr):
    def get():
        class _S:
            pass
        out = _S()
        res = p1_12()
        setattr(out, attr, getattr(res.results[i], attr))
        out.verified = res.verified
        return out
    return get


# (id, problema, atributo del motor, cifra oficial impresa, unidad)
CASES = [
    ("1.1-F", p1_1, "thrust_n", "96500", "N"),
    ("1.2-dv", p1_2, "delta_v_m_s", "192", "m/s"),
    ("1.3-M0", p1_3, "initial_mass_kg", "94000", "kg"),
    ("1.3-Mp", p1_3, "propellant_mass_kg", "19000", "kg"),
    ("1.4-t", p1_4, "burn_time_s", "377", "s"),
    ("1.6-Isp", p1_6, "isp_s", "255", "s"),
    ("1.12-C1", _stage(0, "exhaust_velocity_m_s"), "exhaust_velocity_m_s", "2550", "m/s"),
    ("1.12-C2", _stage(1, "exhaust_velocity_m_s"), "exhaust_velocity_m_s", "3138", "m/s"),
    ("1.12-dv1", _stage(0, "delta_v_m_s"), "delta_v_m_s", "3313", "m/s"),
    ("1.12-dv2", _stage(1, "delta_v_m_s"), "delta_v_m_s", "5623", "m/s"),
    ("1.12-dvT", p1_12, "delta_v_total_m_s", "8936", "m/s"),
    ("4.1-v", p4_1, "v_m_s", "7784", "m/s"),
    ("4.2-P", p4_1, "period_s", "5310", "s"),
    ("4.19-ViA", p4_19, "v_circ_1_m_s", "7784", "m/s"),
    ("4.19-VfB", p4_19, "v_circ_2_m_s", "3075", "m/s"),
    ("4.19-VtxA", p4_19, "v_transfer_1_m_s", "10239", "m/s"),
    ("4.19-VtxB", p4_19, "v_transfer_2_m_s", "1597", "m/s"),
    ("4.19-dvA", p4_19, "dv1_m_s", "2455", "m/s"),
    ("4.19-dvB", p4_19, "dv2_m_s", "1478", "m/s"),
    ("4.20-e", p4_20, "e", "0.780729", ""),
    ("4.20-nu", p4_20, "true_anomaly_deg", "157.670", "deg"),
    ("4.20-phi", p4_20, "flight_path_angle_deg", "46.876", "deg"),
    ("4.20-ViA", p4_20, "v_initial_m_s", "7784", "m/s"),
    ("4.20-VfB", p4_20, "v_final_m_s", "3075", "m/s"),
    ("4.20-VtxA", p4_20, "v_transfer_a_m_s", "10388", "m/s"),
    ("4.20-VtxB", p4_20, "v_transfer_b_m_s", "2371", "m/s"),
    ("4.20-dvA", p4_20, "dv_a_m_s", "2604", "m/s"),
    ("4.20-dvB", p4_20, "dv_b_m_s", "2260", "m/s"),
    ("4.20-dvT", p4_20, "dv_total_m_s", "4864", "m/s"),
    ("4.20-E", p4_20, "eccentric_anomaly_rad", "2.11688", "rad"),
    ("4.20-TOF_s", p4_20, "time_of_flight_s", "11931", "s"),
    ("4.20-TOF_h", p4_20, "time_of_flight_h", "3.314", "h"),
    ("4.21-Vi", p4_21, "v_m_s", "7558", "m/s"),
    ("4.21-dv", p4_21, "dv_m_s", "1054", "m/s"),
    ("4.22-dvA", p4_22, "dv1_m_s", "2455", "m/s"),
    ("4.22-dvB", p4_22, "dv2_m_s", "1826", "m/s"),
    ("4.23-theta", p4_23, "angle_deg", "3.259", "deg"),
    ("4.25-vesc", p4_1, "v_escape_m_s", "11009", "m/s"),
    ("4.29-vinf", p4_29, "v_inf_m_s", "3325", "m/s"),
    ("5.1-e", p5_1, "e", "0.230769", ""),
    ("5.1-nu", p5_1, "true_anomaly_deg", "146.488", "deg"),
    ("5.1-E", p5_1, "eccentric_anomaly_rad", "2.41383", "rad"),
    ("5.1-TOF_d", p5_1, "time_of_flight_days", "194.77", "días"),
    ("5.2-gamma", p5_2, "gamma_deg", "44.43", "deg"),
    # capítulo 1 (sólidos) y 3
    ("1.10-r", p1_10, "burn_rate_mm_s", "10.23", "mm/s"),
    ("1.10-q", p1_10, "mass_flow_kg_s", "546", "kg/s"),
    ("3.1-XN", p3_1, "x_nose_mm", "186", "mm"),
    ("3.1-CNT", p3_1, "cn_transition", "-0.72", ""),
    ("3.1-XT", p3_1, "x_transition_mm", "958", "mm"),
    ("3.1-CNF", p3_1, "cn_fins", "8.01", ""),
    ("3.1-XF", p3_1, "x_fins_mm", "1860", "mm"),
    ("3.1-CNR", p3_1, "cn_total", "9.29", ""),
    ("3.1-X", p3_1, "x_cp_mm", "1570", "mm"),
    # capítulo 4: elipses y apagado
    ("4.4-Vp", p4_4, "vp_m_s", "7826", "m/s"),
    ("4.4-Va", p4_4, "va_m_s", "7542", "m/s"),
    ("4.5-hA", p4_5, "apogee_altitude_km", "427.0", "km"),
    ("4.6-e", p4_5, "e", "0.01696", ""),
    ("4.7-Rp", p4_7, "rp_km", "6633", "km"),
    ("4.7-hp", p4_7, "perigee_altitude_km", "254.9", "km"),
    ("4.7-Ra", p4_7, "ra_km", "6767", "km"),
    ("4.7-ha", p4_7, "apogee_altitude_km", "388.9", "km"),
    ("4.8-C", p4_8, "c", "1.927179", ""),
    ("4.8-q1", p4_8, "rp_over_r", "0.996019", ""),
    ("4.8-q2", p4_8, "ra_over_r", "1.082521", ""),
    ("4.8-hp", p4_8, "ellipse.perigee_altitude_km", "223.6", "km"),
    ("4.8-ha", p4_8, "ellipse.apogee_altitude_km", "797.0", "km"),
    ("4.9-e", p4_8, "ellipse.e", "0.0416170", ""),
    ("4.10-nu", p4_8, "true_anomaly_deg", "25.794", "deg"),
    ("4.11-a", p4_8, "ellipse.a_m", "6888430", "m"),
    ("4.12-i", p4_12, "inclination_deg", "32.223", "deg"),
    ("4.12-u", p4_12, "arg_latitude_deg", "83.630", "deg"),
    ("4.12-w", p4_12, "arg_perigee_deg", "57.836", "deg"),
    ("4.12-dlam", p4_12, "delta_longitude_deg", "82.483", "deg"),
    ("4.12-lam1", p4_12, "node_longitude_deg", "-142.483", "deg"),
    # capítulo 4: Kepler, estado, perturbaciones, nodos
    ("4.13-E0", p4_13, "eccentric_0_rad", "0.47557", "rad"),
    ("4.13-E", p4_13, "eccentric_rad", "1.47063", "rad"),
    ("4.13-M0", p4_13, "mean_0_rad", "0.42978", "rad"),
    ("4.13-M", p4_13, "mean_rad", "1.37113", "rad"),
    ("4.13-n", p4_13, "mean_motion_rad_s", "0.00097202", "rad/s"),
    ("4.13-t", p4_13, "dt_s", "968.4", "s"),
    ("4.14-M", p4_14, "mean_rad", "2.53755", "rad"),
    ("4.14-nu_serie", p4_14, "true_series_rad", "2.63946", "rad"),
    ("4.14-nu_serie_deg", p4_14, "true_series_deg", "151.2", "deg"),
    ("4.14-E", p4_14, "eccentric_rad", "2.58996", "rad"),
    ("4.14-nu", p4_14, "true_rad", "2.64034", "rad"),
    ("4.14-nu_deg", p4_14, "true_deg", "151.3", "deg"),
    ("4.15-r", p4_15, "r_m", "7989977", "m"),
    ("4.15-phi", p4_15, "flight_path_angle_deg", "-4.351", "deg"),
    ("4.15-v", p4_15, "v_m_s", "6828", "m/s"),
    ("4.16-n", p4_16, "n_rev_day", "15.5", "rev/día"),
    ("4.16-OmMoon", p4_16, "raan_moon_deg_day", "-0.000135", "deg/día"),
    ("4.16-wMoon", p4_16, "perigee_moon_deg_day", "0.000101", "deg/día"),
    ("4.16-wSun", p4_16, "perigee_sun_deg_day", "0.000046", "deg/día"),
    ("4.17-Om", p4_17, "raan_rate_deg_day", "-5.067", "deg/día"),
    ("4.17-w", p4_17, "perigee_rate_deg_day", "8.250", "deg/día"),
    ("4.24-lat1", p4_24, "latitude_1_deg", "23.965", "deg"),
    ("4.24-lon1", p4_24, "longitude_1_deg", "125.346", "deg"),
    ("4.24-lat2", p4_24, "latitude_2_deg", "-23.965", "deg"),
    ("4.24-lon2", p4_24, "longitude_2_deg", "305.346", "deg"),
    # capítulo 4: hipérbolas
    ("4.26-e", p4_26, "e", "5.0715", ""),
    ("4.26-a", p4_26, "a_m", "-1675400", "m"),
    ("4.26-delta", p4_26, "turning_angle_deg", "22.744", "deg"),
    ("4.26-eta", p4_26, "asymptote_angle_deg", "101.37", "deg"),
    ("4.26-nu", p4_26, "true_anomaly_deg", "-96.633", "deg"),
    ("4.26-b", p4_26, "impact_parameter_km", "8330.0", "km"),
    ("4.26-r0", p4_26, "periapsis_km", "6821.4", "km"),
    ("4.26-p", p4_26, "p_km", "41416", "km"),
    ("4.27-phi", p4_27, "flight_path_angle_deg", "64.729", "deg"),
    ("4.27-v", p4_27, "v_m_s", "5508.7", "m/s"),
    ("4.28-F0", p4_28, "f0", "0.07614", ""),
    ("4.28-F", p4_28, "f1", "1.10023", ""),
    ("4.28-t", p4_28, "dt_s", "5035", "s"),
    ("4.28-t_h", p4_28, "dt_h", "1.399", "h"),
    # capítulo 5: Lambert
    ("5.3-r1", p5_3, "r1_au", "1.016153", "AU"),
    ("5.3-r2", p5_3, "r2_au", "1.562993", "AU"),
    ("5.3-k", p5_3, "k_au2", "2.960511", "AU²"),
    ("5.3-l", p5_3, "l_au", "2.579146", "AU"),
    ("5.3-m", p5_3, "m_au2", "0.215969", "AU²"),
    ("5.3-p_i", p5_3, "p_i_au", "0.914764", "AU"),
    ("5.3-p_ii", p5_3, "p_ii_au", "1.540388", "AU"),
    ("5.3-p", p5_3, "p_au", "1.250633", "AU"),
    ("5.3-a", p5_3, "a_au", "1.320971", "AU"),
    ("5.4-f", p5_3, "f", "-1.329580", ""),
    ("5.4-g", p5_3, "g_s", "3591258", "s"),
    ("5.4-v1x", p5_3, "v1_vec[0]", "28996.2", "m/s"),
    ("5.4-v1y", p5_3, "v1_vec[1]", "15232.7", "m/s"),
    ("5.4-v1z", p5_3, "v1_vec[2]", "1289.2", "m/s"),
    ("5.4-v2x", p5_3, "v2_vec[0]", "-21147.0", "m/s"),
    ("5.4-v2y", p5_3, "v2_vec[1]", "3994.5", "m/s"),
    ("5.4-v2z", p5_3, "v2_vec[2]", "-663.3", "m/s"),
    ("5.5-v", p5_5, "v_m_s", "32779.2", "m/s"),
    ("5.5-a", p5_5, "a_m", "1.97614E11", "m"),
    ("5.5-Om", p5_5, "raan_deg", "297.76", "deg"),
    ("5.5-w", p5_5, "arg_perigee_deg", "359.77", "deg"),
    ("5.5-u0", p5_5, "arg_latitude_deg", "0", "deg"),
    ("5.5-Pi", p5_5, "longitude_of_perigee_deg", "297.53", "deg"),
    ("5.5-L0", p5_5, "true_longitude_deg", "297.76", "deg"),
    ("5.6-vinf", p5_6, "v_inf_m_s", "3683.0", "m/s"),
    ("5.6-V0", p5_6, "v_injection_m_s", "11608.4", "m/s"),
    ("5.6-dv", p5_6, "dv_m_s", "3824.1", "m/s"),
    ("5.6-zenith", p5_6, "zenith_asymptote_deg", "87.677", "deg"),
    ("5.7-vinf", p5_7, "v_inf_m_s", "2438.2", "m/s"),
    ("5.7-e", p5_7, "e", "1.6136", ""),
    ("5.8-vinf", p5_8, "v_inf_m_s", "7667", "m/s"),
    ("5.8-theta_i", p5_8, "theta_in_deg", "134.67", "deg"),
    ("5.8-e", p5_8, "e", "1.2963", ""),
    ("5.8-delta", p5_8, "turning_angle_deg", "-100.96", "deg"),
    ("5.8-theta_f", p5_8, "theta_out_deg", "33.71", "deg"),
    ("5.8-Vf", p5_8, "v_out_m_s", "19698", "m/s"),
    ("5.8-gamma_f", p5_8, "gamma_out_deg", "14.07", "deg"),
    ("4.18-V", p4_18, "v_m_s", "7669", "m/s"),
]

# Discrepancias con la lectura estricta (xfail estricto; diagnóstico en el catálogo).
MISMATCH = [
    ("4.3-r", p4_3, "r_m", "42164170", "m"),
    ("4.19-atx", p4_19, "a_m", "24371155", "m"),
    ("4.19-dvT", p4_19, "dv_total_m_s", "3933", "m/s"),
    ("4.22-dvT", p4_22, "dv_total_m_s", "4281", "m/s"),
    ("4.30-R", p4_30, "radius_km", "925000", "km"),
    ("5.1-TOF_s", p5_1, "time_of_flight_s", "16827800", "s"),
    ("4.5-Ra", p4_5, "ra_m", "6805140", "m"),
    ("4.8-Rp", p4_8, "ellipse.rp_m", "6601750", "m"),
    ("4.8-Ra", p4_8, "ellipse.ra_m", "7175100", "m"),
    ("4.12-Om", p4_12, "raan_deg", "111.892", "deg"),
    ("4.16-OmSun", p4_16, "raan_sun_deg_day", "-0.0000617", "deg/día"),
    ("4.27-r", p4_27, "r_m", "17909000", "m"),
    ("5.3-dnu", p5_3, "delta_nu_deg", "149.770967", "deg"),
    ("5.4-gdot", p5_3, "gdot", "-0.514536", ""),
    ("5.5-e", p5_5, "e", "0.230751", ""),
    ("5.5-i", p5_5, "inclination_deg", "2.255", "deg"),
    ("5.5-nu0", p5_5, "true_anomaly_deg", "0.226", "deg"),
    ("5.7-theta", p5_7, "theta_deg", "150.451", "deg"),
    ("5.7-b", p5_7, "impact_parameter_km", "9123.6", "km"),
    ("5.7-a", p5_7, "a_km", "-7204.3", "km"),
    ("5.8-b", p5_8, "impact_parameter_km", "-1777900", "km"),
    ("5.8-a", p5_8, "a_km", "-2155200", "km"),
    # 4.18 desde el enunciado con la atmósfera 1976 del motor: difiere de la tabla de la fuente.
    ("4.18-da", p4_18, "da_per_rev_m", "-16.2", "m"),
    ("4.18-dP", p4_18, "dp_per_rev_s", "-0.0199", "s"),
    ("4.18-dV", p4_18, "dv_per_rev_m_s", "0.00914", "m/s"),
    ("4.18-L", p4_18, "lifetime_rev", "3600", "rev"),
]

# PARCIALES: el test aporta datos que no están en el enunciado (gráficas, tablas, elección
# del autor o un área calculada a partir de las dimensiones). Se comparan, pero no cuentan
# como resueltos por el motor.
PARTIAL_REASON = {
    "1.5": "Tc, M y k leídos de las gráficas LOX/queroseno",
    "1.7": "Tc, M y k leídos de las gráficas LOX/queroseno (vía 1.5)",
    "1.8": "Tc, M y k leídos de las gráficas LOX/queroseno (vía 1.7)",
    "1.9": "Tc, M, k de gráficas; L* = 110 cm elegido por el autor; Lc = 66 cm de la figura 1.7",
    "1.11": "densidades de los componentes de la tabla de propiedades",
}
PARTIAL = [
    ("1.5-Ve", p1_5, "ve_m_s", "2749", "m/s"),
    ("1.7-Pt", p1_7, "throat_pressure_mpa", "2.839", "MPa"),
    ("1.7-Tt", p1_7, "throat_temperature_k", "3125", "K"),
    ("1.7-At", p1_7, "throat_area_m2", "0.1756", "m^2"),
    ("1.8-Nm2", p1_8, "exit_mach_squared", "10.15", ""),
    ("1.8-Nm", p1_8, "exit_mach", "3.185", ""),
    ("1.8-ratio", p1_8, "area_ratio", "8.12", ""),
    ("1.9-Dt", p1_9, "throat_diameter_cm", "47.3", "cm"),
    ("1.9-Vc", p1_9, "chamber_volume_cm3", "193160", "cm^3"),
    ("1.9-Dc", p1_9, "chamber_diameter_cm", "56.6", "cm"),
    ("1.11-rho", p1_11, "density_g_ml", "1.767", "g/ml"),
]
PARTIAL_MISMATCH = [
    ("1.8-Ae", p1_8, "exit_area_m2", "1.426", "m^2"),
]

# Apartados con cifra impresa que el motor no resuelve desde el enunciado: ninguno en
# este corte (todos los problemas 1.x, 3.1, 4.x y 5.x con cifra impresa están arriba).
UNSUPPORTED: dict = {}

def _tolerance(official: str) -> D:
    """Una unidad del último dígito impreso (ceros finales incluidos)."""
    mant, _, exp = official.upper().partition("E")
    decimals = len(mant.split(".")[1]) if "." in mant else 0
    return D(1).scaleb(-decimals + (int(exp) if exp else 0))


def _get(obj, attr):
    """Atributo del resultado del motor: ``a.b`` y ``v[i]`` (solo lectura, sin cuentas)."""
    for part in attr.split("."):
        name, _, idx = part.partition("[")
        obj = getattr(obj, name)
        if idx:
            obj = obj[int(idx.rstrip("]"))]
    return obj


def _check(cid, problem, attr, official, unit):
    engine = _get(problem(), attr)
    tol = _tolerance(official)
    assert abs(D(engine) - D(official)) <= tol, (
        f"{cid}: motor {engine} {unit}, oficial {official} {unit}, tolerancia {tol}")


@pytest.mark.parametrize("cid,problem,attr,official,unit", CASES, ids=[c[0] for c in CASES])
def test_official_case(cid, problem, attr, official, unit):
    _check(cid, problem, attr, official, unit)


@pytest.mark.xfail(strict=True, reason="discrepancia con la cifra impresa; ver catálogo")
@pytest.mark.parametrize("cid,problem,attr,official,unit", MISMATCH, ids=[c[0] for c in MISMATCH])
def test_official_mismatch(cid, problem, attr, official, unit):
    _check(cid, problem, attr, official, unit)


@pytest.mark.parametrize("cid,problem,attr,official,unit", PARTIAL, ids=[c[0] for c in PARTIAL])
def test_partial_case(cid, problem, attr, official, unit):
    _check(cid, problem, attr, official, unit)


@pytest.mark.xfail(strict=True, reason="parcial y discrepante con la cifra impresa; ver catálogo")
@pytest.mark.parametrize("cid,problem,attr,official,unit", PARTIAL_MISMATCH,
                         ids=[c[0] for c in PARTIAL_MISMATCH])
def test_partial_mismatch(cid, problem, attr, official, unit):
    _check(cid, problem, attr, official, unit)


def test_every_problem_verified_by_second_path():
    probs = {c[1] for c in CASES + MISMATCH + PARTIAL + PARTIAL_MISMATCH}
    for prob in probs:
        assert prob().verified, prob.__name__


def test_partial_items_never_counted_as_solved():
    solved = {c[0].split("-")[0] for c in CASES + MISMATCH}
    partial = {c[0].split("-")[0] for c in PARTIAL + PARTIAL_MISMATCH}
    assert partial == set(PARTIAL_REASON)
    assert not solved & partial


def test_catalogue_counts():
    ids = [c[0] for c in CASES + MISMATCH + PARTIAL + PARTIAL_MISMATCH]
    assert len(ids) == len(set(ids))
    assert (len(CASES), len(MISMATCH), len(PARTIAL), len(PARTIAL_MISMATCH),
            len(UNSUPPORTED)) == (151, 26, 11, 1, 0)
