# SPDX-License-Identifier: MIT
"""AE orbital — validación con exámenes oficiales resueltos de TU Delft (regla 11).

Fuente: TU Delft OpenCourseWare, AE2104 *Flight and Orbital Mechanics*
(R. Noomen, parte espacial). Enunciados y soluciones oficiales, descargados el
2026-12-07 de https://ocw.tudelft.nl/ (curso AE2104) y pasados a texto con
``pdftotext``:

- «Exam_AE2104_October_2010.pdf» y «Solutions_AE2104_October_2010.pdf»;
- «Exam_AE2104_January_2011.pdf» y «Solutions_AE2104_January_2011.pdf»;
- «Exam_AE2104_November_2012.pdf» y «Solutions_AE2104_November_2012.pdf»;

y, descargados el 2026-12-08 del mismo sitio:

- «Exam_AE2104_November_2011.pdf» y «Solutions_AE2104_November_2011.pdf»;
- «Exam_AE2104_February_2012.pdf» (resit del 2 de febrero de 2012; su solución
  numera las preguntas orbitales «Space-1..3», que son las 5-7 del enunciado)
  y «Solutions_AE2104_February_2012.pdf»;
- «Exam_AE2104_January_2013.pdf» y «Solutions_AE2104_January_2013.pdf» (la
  solución numera dos veces «8e»; la segunda es la pregunta 8f del enunciado).

Solo la **parte orbital** (preguntas 4-7 de 2010, 3-6 de 2011, 3-5 de 2012;
5-7 de noviembre de 2011 y de febrero de 2012, 6-8 de enero de 2013);
las preguntas de mecánica de vuelo de aviones quedan excluidas (otro dominio).

Reglas que cumple este fichero (AGENTS.md, regla 11):

- el test **solo transcribe** el enunciado (datos con sus unidades, como
  texto «valor unidad») y la cifra oficial impresa; el motor
  (``orbital.problems``) hace todas las cuentas, incluidas las conversiones
  de unidad del enunciado y de la respuesta;
- la cifra esperada sale del PDF oficial, nunca del motor;
- tolerancia: **una unidad del último dígito impreso** de la cifra oficial
  (la misma regla que ``test_aero_validacion_oficial_tudelft.py``);
- dos datos que el enunciado da por su definición y no como número: la
  distancia Tierra-Sol de 1 AU (2011, P4, y febrero de 2012, P5: la UA es esa
  distancia) y δ = 0 de un satélite geoestacionario (2011 P3d, 2012 P4d). Se
  transcriben así y se dice aquí;
- lo que no es numérico (derivaciones, bocetos, discusión) se cataloga como
  no soportado; las discrepancias, como ``xfail`` estricto con diagnóstico.

Lo que **no** demuestra: corrección general del motor; solo que estos
apartados nombrados coinciden (o discrepan, catalogados) con la solución
oficial.
"""

from __future__ import annotations

import decimal
import re
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

SOURCE = "TU Delft OCW AE2104 Flight and Orbital Mechanics, exámenes 2010-2013 (parte espacial)"

MU_E = "398600.4415 km^3/s^2"
RE = "6378.137 km"
MU_SUN = "1.3271E11 km^3/s^2"
AU = "149.6E6 km"


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


# -- octubre 2010 -----------------------------------------------------------------------------

def oct10_q4():
    """2010 P4c: a_NS de J2 a 500 km (μ, Re, J2 del enunciado)."""
    return P.perturbacion_j2_norte_sur(mu=MU_E, body_radius=RE, j2="1082E-6", altitude="500 km")


def oct10_q5():
    """2010 P5d-e: repetición (43, 3) y sol-síncrona; TE = 23h56m4s, TES = 365.25 days, e = 0."""
    return P.orbita_repeticion_sol_sincrona(mu=MU_E, body_radius=RE, j2="1082E-6",
                                            sidereal_day="23h56m4s", year="365.25 day",
                                            revolutions=43, days=3, e="0")


def oct10_q6():
    """2010 P6: de 185 km, i = 29.8° a la ISS (400 km, e = 0, i = 55.6°)."""
    return P.estrategias_cambio_de_plano(mu=MU_E, body_radius=RE, altitude_1="185 km",
                                         altitude_2="400 km", inclination_1="29.8 deg",
                                         inclination_2="55.6 deg")


def oct10_q7():
    """2010 P7b-d: Hohmann Tierra → Neptuno (30.1 AU); 1-1-2010 θE = 70°, θN = 240°."""
    return P.fechas_hohmann(mu_sun=MU_SUN, distance_1="1 AU", distance_2="30.1 AU",
                            theta_1="70 deg", theta_2="240 deg", au=AU)


# -- enero 2011 -------------------------------------------------------------------------------

def jan11_geo():
    """2011 P3a: radio geoestacionario con TE = 23h56m4s."""
    return P.orbita_circular(mu=MU_E, period="23h56m4s")


def jan11_q3_j22():
    """2011 P3d-e: a_EW de J2,2 en el geoestacionario (δ = 0)."""
    return P.perturbacion_j22_este_oeste(mu=MU_E, body_radius=RE, j22="1.816E-6",
                                         lambda22="-14.9 deg", latitude="0 deg",
                                         period="23h56m4s")


def jan11_q4():
    """2011 P4c: planeta X (5E25 kg, órbita de 3 AU) sobre un GEO de 42200 km de radio."""
    return P.perturbacion_tercer_cuerpo(body_orbit_radius="3 AU", earth_orbit_radius="1 AU",
                                        satellite_radius="42200 km", body_mass="5E25 kg",
                                        gravitational_constant="6.673E-20 km^3/kg/s^2", au=AU)


def jan11_q6_hohmann():
    """2011 P6a-b: Hohmann Tierra (1 AU) → Júpiter (5.2 AU), sin aparcamiento."""
    return P.salida_tangente(mu_sun=MU_SUN, distance_departure="1 AU", distance_target="5.2 AU",
                             au=AU)


def jan11_q6_fast():
    """2011 P6c-f: la misma salida con V∞ = 10.5 km/s paralela a la velocidad de la Tierra."""
    return P.salida_tangente(mu_sun=MU_SUN, distance_departure="1 AU", distance_target="5.2 AU",
                             v_inf="10.5 km/s", au=AU)


# -- noviembre 2012 ---------------------------------------------------------------------------

def nov12_ecl_800():
    """2012 P3c: eclipse 2D (Sol en el plano orbital), circular a 800 km."""
    return P.fraccion_eclipse(body_radius=RE, mu=MU_E, beta="0 deg", altitude="800 km")


def nov12_ecl_geo():
    """2012 P3c: idem para el geoestacionario, hGEO = 35786 km."""
    return P.fraccion_eclipse(body_radius=RE, mu=MU_E, beta="0 deg", altitude="35786 km")


def nov12_geo():
    """2012 P4c: radio geoestacionario con TE = 23h56m4s."""
    return P.orbita_circular(mu=MU_E, period="23h56m4s")


def nov12_q4_j22():
    """2012 P4d-e: a_EW de J2,2 en el geoestacionario (δ = 0)."""
    return P.perturbacion_j22_este_oeste(mu=MU_E, body_radius=RE, j22="1.816E-6",
                                         lambda22="-14.9 deg", latitude="0 deg",
                                         period="23h56m4s")


def nov12_q5():
    """2012 P5: Dragon e ISS a 400 km, la ISS 90° por delante, 15 revoluciones de fase."""
    return P.fase_coorbital(mu=MU_E, body_radius=RE, altitude="400 km", lead_angle="90 deg",
                            revolutions=15)


# -- noviembre 2011 ---------------------------------------------------------------------------

MU_E_11 = "398600.4415 km^3/s^2"


def nov11_q5():
    """Nov. 2011 P5e-f: término J3,1 a la altitud de GOCE (250 km, circular)."""
    return P.perturbacion_radial_armonico(mu=MU_E_11, body_radius=RE, degree=3, order=1,
                                          coefficient="-1.72E-6", lambda_nm="-1.0 deg",
                                          altitude="250 km")


def nov11_q6_trip():
    """Nov. 2011 P6a, d, f: ida y vuelta a un asteroide a 0.95 AU."""
    return P.ida_y_vuelta(mu_sun=MU_SUN, distance_home="1 AU", distance_target="0.95 AU", au=AU)


def nov11_q6_syn():
    """Nov. 2011 P6c: periodos de la Tierra (1 AU) y del asteroide (0.95 AU) y sinódico."""
    return P.periodo_sinodico(mu_sun=MU_SUN, distance_1="1 AU", distance_2="0.95 AU", au=AU)


def _nov11_q7(n):
    return P.etapas_identicas(isp="400 s", g0="9.81 m/s^2", payload_fraction="0.02",
                              structural_ratio="0.08", stages=n)


def nov11_q7_n1():
    """Nov. 2011 P7c: Isp = 400 s, p_tot = 0.02, σ = 0.08, N = 1."""
    return _nov11_q7(1)


def nov11_q7_n2():
    """Nov. 2011 P7c: idem, N = 2."""
    return _nov11_q7(2)


def nov11_q7_n3():
    """Nov. 2011 P7c: idem, N = 3."""
    return _nov11_q7(3)


def nov11_q7_n10():
    """Nov. 2011 P7d: la solución da también N = 10 («marginal gains»)."""
    return _nov11_q7(10)


# -- febrero 2012 (resit) -----------------------------------------------------------------------

def feb12_q5():
    """Feb. 2012 P5: SoI de la Tierra con el Sol de perturbador (masas del enunciado) y
    aceleraciones en su borde, en la recta Tierra-Sol."""
    return P.perturbacion_borde_esfera_influencia(distance="1 AU", main_mass="6.0E24 kg",
                                                  third_mass="2.0E30 kg", mu_main="398600 km^3/s^2",
                                                  mu_third=MU_SUN, au=AU)


def feb12_geo():
    """Feb. 2012 P7a: radio GEO con T = 23h56m4s y μ = 398600 km^3/s^2."""
    return P.orbita_circular(mu="398600 km^3/s^2", period="23h56m4s")


def feb12_q7():
    """Feb. 2012 P7b-h: de 185 km, i = 5° (Kourou) a GEO (T = 23h56m4s, i = 0°)."""
    return P.estrategias_cambio_de_plano(mu="398600 km^3/s^2", body_radius=RE, altitude_1="185 km",
                                         period_2="23h56m4s", inclination_1="5 deg",
                                         inclination_2="0 deg")


# -- enero 2013 ---------------------------------------------------------------------------------

def _jan13_q6(j):
    return P.orbita_repeticion_j2(mu=MU_E_11, body_radius=RE, j2="1082E-6", sidereal_day="23h56m4s",
                                  a="7300 km", revolutions=j, days=35)


def jan13_q6a():
    """Ene. 2013 P6a, c, d: a = 7300 km, j = 478, k = 35, circular."""
    return _jan13_q6(478)


def jan13_q6b():
    """Ene. 2013 P6b, d: a = 7300 km, j = 493, k = 35, circular."""
    return _jan13_q6(493)


def jan13_q8():
    """Ene. 2013 P8: Hohmann Tierra → Mercurio con aparcamiento a 500 km en ambos."""
    return P.hohmann_interplanetario(
        mu_sun=MU_SUN, au=AU,
        departure={"distance": "1 AU", "mu": "398600 km^3/s^2", "radius": "6378.137 km",
                   "parking_altitude": "500 km"},
        target={"distance": "0.387 AU", "mu": "22034 km^3/s^2", "radius": "2440 km",
                "parking_altitude": "500 km"})


# -- catálogo: (id, problema, atributo del motor, cifra oficial impresa, unidad) ----------------

CASES = [
    ("2010-Q4c-aNS_J2", oct10_q4, "coefficient_m_s2", "-0.0235", "m/s^2 (× sin δ cos δ)"),
    ("2010-Q5d-T", oct10_q5, "period_s", "6027.9", "s"),
    ("2010-Q5d-a", oct10_q5, "a_km", "7158.74", "km"),
    ("2010-Q5e-i", oct10_q5, "inclination_deg", "98.53", "deg"),
    ("2010-Q6c-Vc1", oct10_q6, "hohmann.v_circ_1_km_s", "7.793", "km/s"),
    ("2010-Q6c-Vc2", oct10_q6, "hohmann.v_circ_2_km_s", "7.669", "km/s"),
    ("2010-Q6d-dV1", oct10_q6, "hohmann.dv1_km_s", "0.063", "km/s"),
    ("2010-Q6d-dV2", oct10_q6, "hohmann.dv2_km_s", "0.062", "km/s"),
    ("2010-Q6d-dVtot", oct10_q6, "hohmann.dv_total_km_s", "0.125", "km/s"),
    ("2010-Q6e-dV_plano_185", oct10_q6, "plane_at_r1.dv_km_s", "3.480", "km/s"),
    ("2010-Q6f-dV_plano_y_Hohmann", oct10_q6, "total_plane_first_km_s", "3.604", "km/s"),
    ("2010-Q6g-dV_Hohmann_y_plano", oct10_q6, "total_plane_last_km_s", "3.549", "km/s"),
    ("2010-Q7b-TH_s", oct10_q7, "transfer_time_s", "9.676E8", "s"),
    ("2010-Q7b-TH_yr", oct10_q7, "transfer_time_julian_years", "30.66", "yr"),
    ("2010-Q7c-t1_d", oct10_q7, "departure_days", "58.02", "días desde 1-1-2010"),
    ("2010-Q7d-t2_d", oct10_q7, "arrival_days", "11256.9", "días desde 1-1-2010"),
    ("2010-Q7d-t2_yr", oct10_q7, "arrival_julian_years", "30.820", "yr desde 1-1-2010"),
    ("2011-Q3a-aGEO", jan11_geo, "r_km", "42164.14", "km"),
    ("2011-Q3d-aEW_J22", jan11_q3_j22, "coefficient_m_s2", "-5.59E-8", "m/s^2 (× sin 2(λ−λ22))"),
    ("2011-Q3e-equilibrio_mod90", jan11_q3_j22, "equilibrium_longitude_mod90_deg", "-14.9", "deg"),
    ("2011-Q3e-periodo_90", jan11_q3_j22, "equilibrium_spacing_deg", "90", "deg"),
    ("2011-Q4c-acc_max", jan11_q4, "max_acceleration_m_s2", "1.0516E-11", "m/s^2"),
    ("2011-Q6a-a", jan11_q6_hohmann, "a_au", "3.1", "AU"),
    ("2011-Q6a-e", jan11_q6_hohmann, "e", "0.6774", "-"),
    ("2011-Q6a-TH_s", jan11_q6_hohmann, "time_of_flight_s", "86E6", "s"),
    ("2011-Q6a-TH_d", jan11_q6_hohmann, "time_of_flight_days", "996.84", "días"),
    ("2011-Q6a-TH_yr", jan11_q6_hohmann, "time_of_flight_julian_years", "2.73", "yr"),
    ("2011-Q6b-Vsat", jan11_q6_hohmann, "v_helio_km_s", "38.575", "km/s"),
    ("2011-Q6b-VTierra", jan11_q6_hohmann, "v_planet_km_s", "29.784", "km/s"),
    ("2011-Q6b-Vinf", jan11_q6_hohmann, "v_inf_km_s", "8.791", "km/s"),
    ("2011-Q6c-Vhelio", jan11_q6_fast, "v_helio_km_s", "40.284", "km/s"),
    ("2011-Q6d-e", jan11_q6_fast, "e", "0.8293", "-"),
    ("2011-Q6e-theta", jan11_q6_fast, "theta_arrival_deg", "141.40", "deg"),
    ("2011-Q6f-dt_s", jan11_q6_fast, "time_of_flight_s", "0.436E8", "s"),
    ("2011-Q6f-dt_yr", jan11_q6_fast, "time_of_flight_julian_years", "1.38", "yr"),
    ("2012-Q3c-eclipse_800", nov12_ecl_800, "percent", "34.8", "%"),
    ("2012-Q3c-eclipse_GEO", nov12_ecl_geo, "percent", "4.8", "%"),
    ("2012-Q4c-aGEO", nov12_geo, "r_km", "42164.140", "km"),
    ("2012-Q4d-aEW_J22", nov12_q4_j22, "coefficient_km_s2", "-5.59E-11", "km/s^2 (× sin 2(λ−λ22))"),
    ("2012-Q4e-lambda_1", nov12_q4_j22, "equilibrium_longitudes_deg[0]", "75.1", "deg"),
    ("2012-Q4e-lambda_2", nov12_q4_j22, "equilibrium_longitudes_deg[1]", "165.1", "deg"),
    ("2012-Q4e-lambda_3", nov12_q4_j22, "equilibrium_longitudes_deg[2]", "255.1", "deg"),
    ("2012-Q4e-lambda_4", nov12_q4_j22, "equilibrium_longitudes_deg[3]", "345.1", "deg"),
    ("2012-Q5b-T_s", nov12_q5, "period_s", "5553.6", "s"),
    ("2012-Q5b-T_min", nov12_q5, "period_min", "92.56", "min"),
    ("2012-Q5c-Vcirc", nov12_q5, "v_circ_km_s", "7.669", "km/s"),
    ("2012-Q5d-shift", nov12_q5, "shift_per_rev_deg", "6", "deg/rev"),
    ("2012-Q5e-Tt_s", nov12_q5, "transfer_period_s", "5461.1", "s"),
    ("2012-Q5e-Tt_min", nov12_q5, "transfer_period_min", "91.02", "min"),
    ("2012-Q5g-Vapo", nov12_q5, "v_transfer_km_s", "7.625", "km/s"),
    # noviembre 2011
    ("2011N-Q5e-ar_J31", nov11_q5, "coefficient_m_s2", "5.562E-5",
     "m/s^2 (× cos δ((15/2)sin²δ − 3/2) cos(λ + 1.0°))"),
    ("2011N-Q5f-delta_1", nov11_q5, "zero_latitudes_deg[0]", "-26.6", "deg"),
    ("2011N-Q5f-delta_2", nov11_q5, "zero_latitudes_deg[1]", "26.6", "deg"),
    ("2011N-Q6a-TH_s", nov11_q6_trip, "transfer_time_s", "15191560", "s"),
    ("2011N-Q6a-TH_d", nov11_q6_trip, "transfer_time_days", "175.83", "días"),
    ("2011N-Q6c-TE_s", nov11_q6_syn, "period_1_s", "31559160", "s"),
    ("2011N-Q6c-TE_d", nov11_q6_syn, "period_1_days", "365.27", "días"),
    ("2011N-Q6c-Tast_s", nov11_q6_syn, "period_2_s", "29222061", "s"),
    ("2011N-Q6c-Tast_d", nov11_q6_syn, "period_2_days", "338.22", "días"),
    ("2011N-Q6c-Tsyn_s", nov11_q6_syn, "synodic_s", "3.946E8", "s"),
    ("2011N-Q6c-Tsyn_d", nov11_q6_syn, "synodic_days", "4567.15", "días"),
    ("2011N-Q6c-Tsyn_yr", nov11_q6_syn, "synodic_julian_years", "12.504", "yr"),
    ("2011N-Q6d-wE", nov11_q6_trip, "n_home_rad_s", "1.9909E-7", "rad/s"),
    ("2011N-Q6d-wast", nov11_q6_trip, "n_target_rad_s", "2.1502E-7", "rad/s"),
    ("2011N-Q6f-N", nov11_q6_trip, "n_min", "-1", "-"),
    ("2011N-Q7c-dV_N1", nov11_q7_n1, "delta_v_m_s", "9337", "m/s"),
    ("2011N-Q7c-dV_N2", nov11_q7_n2, "delta_v_m_s", "12436", "m/s"),
    ("2011N-Q7c-dV_N3", nov11_q7_n3, "delta_v_m_s", "13216", "m/s"),
    ("2011N-Q7d-dV_N10", nov11_q7_n10, "delta_v_m_s", "13983", "m/s"),
    # febrero 2012
    ("2012F-Q5a-rSoI", feb12_q5, "soi_radius_km", "924230", "km"),
    ("2012F-Q5b-acc_km", feb12_q5, "main_acceleration_km_s2", "4.666E-7", "km/s^2"),
    ("2012F-Q5b-acc_m", feb12_q5, "main_acceleration_m_s2", "4.666E-4", "m/s^2"),
    ("2012F-Q5c-acc_directa", feb12_q5, "direct_acceleration_km_s2", "6.00376E-6", "km/s^2"),
    ("2012F-Q5c-acc_Tierra", feb12_q5, "main_body_acceleration_km_s2", "5.92981E-6", "km/s^2"),
    ("2012F-Q5c-acc_efectiva_km", feb12_q5, "effective_acceleration_km_s2", "7.4E-8", "km/s^2"),
    ("2012F-Q5c-acc_efectiva_m", feb12_q5, "effective_acceleration_m_s2", "7.4E-5", "m/s^2"),
    ("2012F-Q5d-relativa", feb12_q5, "relative_perturbation_percent", "15.8", "%"),
    ("2012F-Q7b-Vc185", feb12_q7, "hohmann.v_circ_1_km_s", "7.793", "km/s"),
    ("2012F-Q7b-VcGEO", feb12_q7, "hohmann.v_circ_2_km_s", "3.075", "km/s"),
    ("2012F-Q7c-aH", feb12_q7, "hohmann.a_km", "24363.64", "km"),
    ("2012F-Q7c-VHper", feb12_q7, "hohmann.v_transfer_1_km_s", "10.252", "km/s"),
    ("2012F-Q7c-VHapo", feb12_q7, "hohmann.v_transfer_2_km_s", "1.596", "km/s"),
    ("2012F-Q7d-dV1", feb12_q7, "hohmann.dv1_km_s", "2.459", "km/s"),
    ("2012F-Q7d-dV2", feb12_q7, "hohmann.dv2_km_s", "1.479", "km/s"),
    ("2012F-Q7d-dVH", feb12_q7, "hohmann.dv_total_km_s", "3.938", "km/s"),
    ("2012F-Q7e-dV_plano_185", feb12_q7, "plane_at_r1.dv_km_s", "0.680", "km/s"),
    ("2012F-Q7f-dV_plano_y_Hohmann", feb12_q7, "total_plane_first_km_s", "4.618", "km/s"),
    ("2012F-Q7g-dV_plano_GEO", feb12_q7, "plane_at_r2.dv_km_s", "0.268", "km/s"),
    ("2012F-Q7g-dV_Hohmann_y_plano", feb12_q7, "total_plane_last_km_s", "4.206", "km/s"),
    ("2012F-Q7h-dV1", feb12_q7, "combined.dv1_km_s", "2.459", "km/s"),
    ("2012F-Q7h-dV2", feb12_q7, "combined.dv2_km_s", "1.492", "km/s"),
    ("2012F-Q7h-dVtot", feb12_q7, "combined_total_km_s", "3.951", "km/s"),
    # enero 2013
    ("2013-Q6a-i", jan13_q6a, "inclination_deg", "17.4", "deg"),
    ("2013-Q6b-i", jan13_q6b, "inclination_deg", "147.5", "deg"),
    ("2013-Q6c-T_s", jan13_q6a, "period_s", "6207", "s"),
    ("2013-Q6c-T_min", jan13_q6a, "period_min", "103.45", "min"),
    ("2013-Q6d-Trep_a_min", jan13_q6a, "repeat_period_min", "49450.6", "min"),
    ("2013-Q6d-Trep_a_h", jan13_q6a, "repeat_period_h", "824.18", "h"),
    ("2013-Q6d-Trep_a_d", jan13_q6a, "repeat_period_days", "34.34", "días"),
    ("2013-Q6d-Trep_b_min", jan13_q6b, "repeat_period_min", "51002.4", "min"),
    ("2013-Q6d-Trep_b_h", jan13_q6b, "repeat_period_h", "850.04", "h"),
    ("2013-Q6d-Trep_b_d", jan13_q6b, "repeat_period_days", "35.42", "días"),
    ("2013-Q8a-a_AU", jan13_q8, "a_au", "0.6935", "AU"),
    ("2013-Q8a-a_km", jan13_q8, "a_km", "103.7E6", "km"),
    ("2013-Q8a-e", jan13_q8, "e", "0.442", "-"),
    ("2013-Q8b-TH_s", jan13_q8, "transfer_time_s", "9.11E6", "s"),
    ("2013-Q8b-TH_yr", jan13_q8, "transfer_time_julian_years", "0.289", "yr"),
    ("2013-Q8c-VTierra", jan13_q8, "v_dep_planet_km_s", "29.784", "km/s"),
    ("2013-Q8c-VMercurio", jan13_q8, "v_tar_planet_km_s", "47.877", "km/s"),
    ("2013-Q8d-Vhelio_Tierra", jan13_q8, "v_helio_dep_km_s", "22.249", "km/s"),
    ("2013-Q8d-Vhelio_Mercurio", jan13_q8, "v_helio_tar_km_s", "57.492", "km/s"),
    ("2013-Q8d-Vinf_Tierra", jan13_q8, "v_inf_dep_km_s", "7.535", "km/s"),
    ("2013-Q8d-Vinf_Mercurio", jan13_q8, "v_inf_tar_km_s", "9.615", "km/s"),
    ("2013-Q8e-Vc_Tierra", jan13_q8, "v_circ_park_dep_km_s", "7.613", "km/s"),
    ("2013-Q8e-Vc_Mercurio", jan13_q8, "v_circ_park_tar_km_s", "2.738", "km/s"),
    ("2013-Q8f-Vper_Tierra", jan13_q8, "v_hyp_dep_km_s", "13.141", "km/s"),
    ("2013-Q8f-Vper_Mercurio", jan13_q8, "v_hyp_tar_km_s", "10.365", "km/s"),
    ("2013-Q8f-dV_Tierra", jan13_q8, "dv_dep_km_s", "5.528", "km/s"),
    ("2013-Q8f-dV_Mercurio", jan13_q8, "dv_tar_km_s", "7.627", "km/s"),
    ("2013-Q8f-dVtot", jan13_q8, "dv_total_km_s", "13.155", "km/s"),
]

# Respuestas no numéricas que sí se comparan literalmente.
TEXT_CASES = [
    ("2012-Q5a-sentido", nov12_q5, "direction", "lower",
     "«Dragon has to catch up, so has to have a smaller orbital period → lower its orbit»"),
    ("2011N-Q5f-polos", nov11_q5, "zero_at_poles", True,
     "«zero values for δ=-90° and +90° -> do not play a role»"),
]

# Discrepancias medidas contra la cifra IMPRESA (xfail estricto: si el motor pasara a
# coincidir, la prueba falla y obliga a revisar el catálogo).
MISMATCH = [
    ("2010-Q7c-t1_s", oct10_q7, "departure_s", "5013056.3", "s",
     "motor 5012952.6 s (58.0203 d); la cifra oficial son 58.0214 d. Los días impresos "
     "(58.02) coinciden; la cifra en segundos no se reproduce (diagnóstico no demostrado: "
     "redondeos intermedios de la solución)"),
    ("2011-Q6d-a_km", jan11_q6_fast, "a_km", "8.7657E8", "km",
     "motor 8.76664E8 km con V = 40.284206 km/s; con V redondeada a 40.284 km/s la "
     "vis-viva da 8.76568E8 km = 5.8594 AU, la cifra oficial: redondeo intermedio"),
    ("2011-Q6d-a_AU", jan11_q6_fast, "a_au", "5.859", "AU",
     "motor 5.86006 AU; idem (V redondeada a 40.284 km/s)"),
    ("2011-Q6f-dt_d", jan11_q6_fast, "time_of_flight_days", "504.86", "días",
     "motor 505.44 d (4.36700E7 s); 504.86 d son 4.3620E7 s. La cifra en segundos (0.436E8) "
     "y en años (1.38) coinciden con su tolerancia; diagnóstico no demostrado: compatible "
     "con a y e redondeados"),
    ("2012-Q5f-a", nov12_q5, "a_transfer_km", "6702.602", "km",
     "motor 6702.614 km con T_t = 5461.064 s; 6702.602 km corresponde a T_t ≈ 5461.05 s, "
     "que la solución no imprime (ni con su 5461.1 s: daría 6702.643 km). No reproducido"),
    ("2012-Q5h-dV", nov12_q5, "dv_total_km_s", "0.088", "km/s",
     "motor 0.0867 km/s; la propia solución escribe 2(7.669 − 7.626), que son 0.086, no "
     "0.088: error aritmético de la solución impresa"),
    ("2011N-Q6f-tstay_s", nov11_q6_trip, "stay_min_s", "3.7901E8", "s",
     'la fórmula del propio enunciado (N = −1: t_stay = 2ω_E·T_H/(ω_ast − ω_E)) da 3.79897E8 s con valores exactos (el motor) y 3.79722E8 s con los ω y T_H impresos; 3.7901E8 s exigiría ω_ast − ω_E = 1.5960E-8 rad/s, que no sale de los datos. No reproducido; T = t_stay + 2T_H sí es coherente con su t_stay, así que es una sola discrepancia propagada'),
    ("2011N-Q6f-tstay_d", nov11_q6_trip, "stay_min_days", "4386.68", "días",
     'la fórmula del propio enunciado (N = −1: t_stay = 2ω_E·T_H/(ω_ast − ω_E)) da 3.79897E8 s con valores exactos (el motor) y 3.79722E8 s con los ω y T_H impresos; 3.7901E8 s exigiría ω_ast − ω_E = 1.5960E-8 rad/s, que no sale de los datos. No reproducido; T = t_stay + 2T_H sí es coherente con su t_stay, así que es una sola discrepancia propagada'),
    ("2011N-Q6f-tstay_yr", nov11_q6_trip, "stay_min_julian_years", "12.01", "yr",
     'la fórmula del propio enunciado (N = −1: t_stay = 2ω_E·T_H/(ω_ast − ω_E)) da 3.79897E8 s con valores exactos (el motor) y 3.79722E8 s con los ω y T_H impresos; 3.7901E8 s exigiría ω_ast − ω_E = 1.5960E-8 rad/s, que no sale de los datos. No reproducido; T = t_stay + 2T_H sí es coherente con su t_stay, así que es una sola discrepancia propagada'),
    ("2011N-Q6f-T_s", nov11_q6_trip, "total_min_s", "4.0939E8", "s",
     'la fórmula del propio enunciado (N = −1: t_stay = 2ω_E·T_H/(ω_ast − ω_E)) da 3.79897E8 s con valores exactos (el motor) y 3.79722E8 s con los ω y T_H impresos; 3.7901E8 s exigiría ω_ast − ω_E = 1.5960E-8 rad/s, que no sale de los datos. No reproducido; T = t_stay + 2T_H sí es coherente con su t_stay, así que es una sola discrepancia propagada'),
    ("2011N-Q6f-T_d", nov11_q6_trip, "total_min_days", "4738.33", "días",
     'la fórmula del propio enunciado (N = −1: t_stay = 2ω_E·T_H/(ω_ast − ω_E)) da 3.79897E8 s con valores exactos (el motor) y 3.79722E8 s con los ω y T_H impresos; 3.7901E8 s exigiría ω_ast − ω_E = 1.5960E-8 rad/s, que no sale de los datos. No reproducido; T = t_stay + 2T_H sí es coherente con su t_stay, así que es una sola discrepancia propagada'),
    ("2011N-Q6f-T_yr", nov11_q6_trip, "total_min_julian_years", "12.97", "yr",
     'la fórmula del propio enunciado (N = −1: t_stay = 2ω_E·T_H/(ω_ast − ω_E)) da 3.79897E8 s con valores exactos (el motor) y 3.79722E8 s con los ω y T_H impresos; 3.7901E8 s exigiría ω_ast − ω_E = 1.5960E-8 rad/s, que no sale de los datos. No reproducido; T = t_stay + 2T_H sí es coherente con su t_stay, así que es una sola discrepancia propagada'),
    ("2012F-Q7a-rGEO", feb12_geo, "r_km", "42164.14", "km",
     'motor 42164.1245 km con el μ = 398600 km^3/s^2 del enunciado; 42164.140 km es lo que da μ = 398600.4415 km^3/s^2 (el de otros exámenes; comprobado en coma flotante fuera del motor): la solución usó otro μ. Las cifras de P7b-h derivadas de r_GEO coinciden con su tolerancia'),
]

# Apartados no numéricos o sin cifra oficial: no soportados (no se omiten).
UNSUPPORTED = {
    "2010-Q4a": "expresión general a_NS = −(1/r)∂U/∂δ (simbólica)",
    "2010-Q4b": "derivación simbólica de a_NS de J2",
    "2010-Q4d": "boceto",
    "2010-Q5a": "respuesta cualitativa",
    "2010-Q5b": "respuesta cualitativa",
    "2010-Q5c": "derivación de T = k·TE·TES/[j(TES − TE)] (simbólica)",
    "2010-Q6a": "respuesta cualitativa",
    "2010-Q6b": "respuesta cualitativa",
    "2010-Q7a": "derivación de t1 y t2 (simbólica)",
    "2010-Q7e": "respuesta cualitativa",
    "2011-Q3b": "expresión general a_EW (simbólica)",
    "2011-Q3c": "derivación simbólica de a_EW de J2,2",
    "2011-Q4a": "boceto (la solución remite a una diapositiva)",
    "2011-Q4b": "boceto (idem)",
    "2011-Q5a": "definición",
    "2011-Q5b": "discusión cualitativa",
    "2011-Q5c": "condiciones y boceto (cualitativo)",
    "2011-Q5d": "discusión de la función de sombra (cualitativa)",
    "2011-Q6f-E_M": "la solución no imprime E ni M (solo Δt): sin cifra oficial que comparar",
    "2012-Q3a": "discusión cualitativa",
    "2012-Q3b": "condiciones y boceto",
    "2012-Q3d": "definición",
    "2012-Q3e": "discusión (el rango 101°-115° lo da la solución como orientativo, «no need to give these numbers»)",
    "2012-Q4a": "expresión general a_EW (simbólica)",
    "2012-Q4b": "derivación simbólica de a_EW de J2,2",
    "2012-Q5a-argumento": "argumento cualitativo (el sentido «lower» sí se compara)",
    "2011N-Q5a": "definición",
    "2011N-Q5b": "definición",
    "2011N-Q5c": "expresión general a_r = −∂U/∂r (simbólica)",
    "2011N-Q5d": "derivación simbólica de a_r de J3,1",
    "2011N-Q6b": "definición",
    "2011N-Q6e": "interpretación de las ecuaciones (cualitativa)",
    "2011N-Q6g": "respuesta cualitativa",
    "2011N-Q7a": "derivación (la solución remite a las diapositivas)",
    "2011N-Q7b": "derivación (idem)",
    "2011N-Q7d-discusion": "discusión cualitativa (la cifra N = 10 sí se compara)",
    "2012F-Q6a": "definición",
    "2012F-Q6b": "discusión cualitativa",
    "2012F-Q6c": "condiciones y boceto (la solución remite a las diapositivas)",
    "2012F-Q6d": "discusión de la función de sombra (cualitativa)",
    "2012F-Q7i": "discusión cualitativa",
    "2013-Q6d-explicacion": "explicación de la diferencia (cualitativa; las cifras sí se comparan)",
    "2013-Q7": "lectura cualitativa de dos gráficas de altitud (Mir y GFZ-1)",
}

EXCLUDED = {
    "2010-Q1..Q3": "mecánica de vuelo de aviones (crucero, despegue): fuera del motor orbital",
    "2011-Q1..Q2": "idem",
    "2012-Q1..Q2": "idem",
    "2011N-Q1..Q4": "idem (noviembre 2011)",
    "2012F-Q1..Q4": "idem (febrero 2012)",
    "2013-Q1..Q5": "idem (enero 2013)",
}


def _tolerance(official: str) -> D:
    """Una unidad del último dígito impreso de la cifra oficial."""
    mant, _, exp = official.upper().partition("E")
    decimals = len(mant.split(".")[1]) if "." in mant else 0
    return D(1).scaleb(-decimals + (int(exp) if exp else 0))


_INDEX = re.compile(r"^(.*)\[(\d+)\]$")


def _read(result, attr: str):
    """Lee un atributo del resultado del motor («a.b» anidado, «a[i]» de una tupla)."""
    obj = result
    for part in attr.split("."):
        m = _INDEX.match(part)
        obj = getattr(obj, m.group(1))[int(m.group(2))] if m else getattr(obj, part)
    return obj


@pytest.mark.parametrize("cid,problem,attr,official,unit", CASES, ids=[c[0] for c in CASES])
def test_official_case(cid, problem, attr, official, unit):
    engine = D(_read(problem(), attr))
    tol = _tolerance(official)
    assert abs(engine - D(official)) <= tol, (
        f"{cid}: motor {engine} {unit}, oficial {official} {unit}, tolerancia {tol}")


@pytest.mark.parametrize("cid,problem,attr,official,quote", TEXT_CASES,
                         ids=[c[0] for c in TEXT_CASES])
def test_official_text_case(cid, problem, attr, official, quote):
    assert _read(problem(), attr) == official, (cid, quote)


@pytest.mark.parametrize("cid,problem,attr,official,unit,why", MISMATCH, ids=[c[0] for c in MISMATCH])
@pytest.mark.xfail(strict=True, reason="discrepancia con la cifra impresa (catalogada)")
def test_official_mismatch(cid, problem, attr, official, unit, why):
    engine = D(_read(problem(), attr))
    assert abs(engine - D(official)) <= _tolerance(official), (cid, engine, official, why)


def test_every_problem_verified_by_second_path():
    for prob in (oct10_q4, oct10_q5, oct10_q6, oct10_q7, jan11_geo, jan11_q3_j22, jan11_q4,
                 jan11_q6_hohmann, jan11_q6_fast, nov12_ecl_800, nov12_ecl_geo, nov12_geo,
                 nov12_q4_j22, nov12_q5, nov11_q5, nov11_q6_trip, nov11_q6_syn, nov11_q7_n1,
                 nov11_q7_n2, nov11_q7_n3, nov11_q7_n10, feb12_q5, feb12_geo, feb12_q7, jan13_q6a,
                 jan13_q6b, jan13_q8):
        assert prob().verified, prob.__name__


def test_catalogue_counts():
    """Recuento separado (regla 11). Si cambia, cambian esta prueba y
    ``docs/labs/AEROSPACE_VALIDACION_OFICIAL.md``."""
    # 2010-2012 (Oct. 2010, Ene. 2011, Nov. 2012): 50 + 1 texto, 6 discrepan, 26 no soportados, 3 excluidos.
    # Nov. 2011, Feb. 2012, Ene. 2013 (2026-12-08): 70 + 1 texto, 7 discrepan, 17 no soportados, 3 excluidos.
    assert len(CASES) == 120
    assert len(TEXT_CASES) == 2
    assert len(MISMATCH) == 13
    assert len(UNSUPPORTED) == 43
    assert len(EXCLUDED) == 6
    ids = [c[0] for c in CASES] + [c[0] for c in TEXT_CASES] + [c[0] for c in MISMATCH]
    assert len(ids) == len(set(ids))
