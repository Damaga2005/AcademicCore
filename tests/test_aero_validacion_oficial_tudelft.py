# SPDX-License-Identifier: MIT
"""AE transfers — validación con problemas resueltos oficiales (regla 11).

Fuente: TU Delft OpenCourseWare, AE2104 *Flight and Orbital Mechanics*,
lecture hours 21-24 «Interplanetary flight», R. Noomen, 25-10-2012:

- enunciados y ejemplos: «AE2104-Orbital-Mechanics-Slides_11_12.pdf»
  (https://ocw.tudelft.nl/wp-content/uploads/AE2104-Orbital-Mechanics-Slides_11_12.pdf);
- respuestas oficiales de las preguntas: «Answers questions from footnotes»
  (https://ocw.tudelft.nl/wp-content/uploads/Answers-questions-from-footnotes.pdf).

Ambos se descargaron el 2026-12-06 y el texto se extrajo con ``pdftotext``.
Las diapositivas citan la página (``Slide N``) del PDF de respuestas, que
corresponde al número impreso en la diapositiva del enunciado + 1 en
algunos casos; se cita el número de pregunta, que es inequívoco.

Reglas que cumple este fichero (AGENTS.md, regla 11):

- el test **solo transcribe** el enunciado (datos con sus unidades, como
  texto «valor unidad») y la cifra oficial impresa; el motor
  (``orbital.problems``) hace todas las cuentas, incluidas las
  conversiones de unidad del enunciado y de la respuesta;
- la cifra esperada sale del PDF oficial, nunca del motor;
- tolerancia: **una unidad del último dígito impreso** de la cifra
  oficial (media unidad por el redondeo de la cifra impresa y otra media
  por los redondeos intermedios de la solución, que no se conocen). Es
  una tolerancia por cifra, no global;
- convención de «yr»: el mazo no la define; el motor expresa años
  julianos (365,25 d). Con ella, el periodo de la Tierra sale 1,000 yr
  (pregunta 3a), como la cifra oficial;
- lo que no es numérico (derivaciones, discusión cualitativa) se
  cataloga como no soportado, no se omite;
- fechas de calendario («about October 28, 2009»): el motor las da a
  partir de la fecha de ``t0`` que transcribe el enunciado; tolerancia
  **un día** (una unidad del último campo impreso, el día; la solución
  escribe «about»);
- los ejemplos de las diapositivas cuyo enunciado no trae todos los
  datos se catalogan **parciales** (el dato lo pone el test desde otra
  diapositiva del mismo mazo) y no cuentan como resueltos; si discrepan,
  la discrepancia se mide como ``xfail`` estricto contra la cifra
  impresa.

Lo que **no** demuestra: corrección general del motor; solo que estos
apartados nombrados coinciden con la solución oficial.
"""

from __future__ import annotations

import datetime
import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

SOURCE = ("TU Delft OCW AE2104 Flight and Orbital Mechanics, R. Noomen (2012), "
          "lecture hours 21-24 «Interplanetary flight»")

MU_SUN = "1.3271E11 km^3/s^2"
AU = "149.6E6 km"


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


# -- los enunciados, tal como están impresos -------------------------------------

def q1():
    """Pregunta 1: Hohmann Tierra → Mercurio, aparcamiento a 500 km en ambos."""
    return P.hohmann_interplanetario(
        mu_sun=MU_SUN, au=AU,
        departure={"mu": "398600 km^3/s^2", "radius": "6378 km", "distance": "1 AU",
                   "parking_altitude": "500 km"},
        target={"mu": "22034 km^3/s^2", "radius": "2440 km", "distance": "0.387 AU",
                "parking_altitude": "500 km"})


def q2():
    """Pregunta 2: Hohmann Marte → Júpiter, aparcamiento a 500 km y 50 000 km."""
    return P.hohmann_interplanetario(
        mu_sun=MU_SUN, au=AU,
        departure={"mu": "42832 km^3/s^2", "radius": "3397 km", "distance": "1.52 AU",
                   "parking_altitude": "500 km"},
        target={"mu": "1.267E8 km^3/s^2", "radius": "71492 km", "distance": "5.20 AU",
                "parking_altitude": "50000 km"})


def q3_saturn():
    """Pregunta 3 (a, b, d): Tierra (1 AU) y Saturno (9.54 AU)."""
    return P.periodo_sinodico(mu_sun=MU_SUN, distance_1="1 AU", distance_2="9.54 AU", au=AU)


def q3_neo():
    """Pregunta 3 (e, f): NEO en órbita circular de 1.05 AU frente a la Tierra."""
    return P.periodo_sinodico(mu_sun=MU_SUN, distance_1="1 AU", distance_2="1.05 AU", au=AU)


def q4():
    """Pregunta 4 (b-d): Hohmann Tierra → Neptuno (30.1 AU); el 1-1-2010
    θ_Tierra = 70° y θ_Neptuno = 120°."""
    return P.fechas_hohmann(mu_sun=MU_SUN, distance_1="1 AU", distance_2="30.1 AU",
                            theta_1="70 deg", theta_2="120 deg", au=AU,
                            epoch="January 1, 2010")


def q6():
    """Pregunta 6: ida y vuelta a Saturno (9.537 AU)."""
    return P.ida_y_vuelta(mu_sun=MU_SUN, distance_home="1.0 AU",
                          distance_target="9.537 AU", au=AU)


def q7():
    """Pregunta 7: ida y vuelta a Mercurio (0.387 AU)."""
    return P.ida_y_vuelta(mu_sun=MU_SUN, distance_home="1.0 AU",
                          distance_target="0.387 AU", au=AU)


def q8():
    """Pregunta 8: asistencia gravitatoria en Júpiter, V∞ = 10 km/s,
    máxima aproximación 200 000 km del centro."""
    return P.asistencia_gravitatoria(mu_sun=MU_SUN, mu_planet="1.267E8 km^3/s^2",
                                     distance="5.20 AU", v_inf="10 km/s",
                                     pericenter="200000 km", au=AU)


def ej_ga_marte():
    """Ejemplo de la diapositiva 56: asistencia en Marte, V∞ = 4 km/s,
    pericentro 1.1 · R_Marte (datos completos en la propia diapositiva)."""
    return P.asistencia_gravitatoria(mu_sun=MU_SUN, mu_planet="42832 km^3/s^2",
                                     distance="1.52 AU", v_inf="4 km/s",
                                     pericenter_in_radii="1.1", planet_radius="3397 km",
                                     au=AU)


# -- catálogo: (id, problema, atributo del motor, cifra oficial impresa, unidad) ----

CASES = [
    ("Q1a-a_AU", q1, "a_au", "0.6935", "AU"),
    ("Q1a-a_km", q1, "a_km", "103.7E6", "km"),
    ("Q1a-e", q1, "e", "0.442", "-"),
    ("Q1b-T_s", q1, "transfer_time_s", "9.11E6", "s"),
    ("Q1b-T_yr", q1, "transfer_time_julian_years", "0.289", "yr"),
    ("Q1c-Vinf_Tierra", q1, "v_inf_dep_km_s", "7.535", "km/s"),
    ("Q1c-Vinf_Mercurio", q1, "v_inf_tar_km_s", "9.615", "km/s"),
    ("Q1d-Vc_Tierra", q1, "v_circ_park_dep_km_s", "7.613", "km/s"),
    ("Q1d-Vc_Mercurio", q1, "v_circ_park_tar_km_s", "2.738", "km/s"),
    ("Q1e-dV_Tierra", q1, "dv_dep_km_s", "5.528", "km/s"),
    ("Q1e-dV_Mercurio", q1, "dv_tar_km_s", "7.627", "km/s"),
    ("Q1e-dV_total", q1, "dv_total_km_s", "13.155", "km/s"),
    ("Q2a-a_AU", q2, "a_au", "3.360", "AU"),
    ("Q2a-a_km", q2, "a_km", "502.7E6", "km"),
    ("Q2a-e", q2, "e", "0.548", "-"),
    ("Q2b-T_s", q2, "transfer_time_s", "9.72E7", "s"),
    ("Q2b-T_yr", q2, "transfer_time_julian_years", "3.080", "yr"),
    ("Q2c-Vinf_Marte", q2, "v_inf_dep_km_s", "5.895", "km/s"),
    ("Q2c-Vinf_Jupiter", q2, "v_inf_tar_km_s", "4.276", "km/s"),
    ("Q2d-Vc_Marte", q2, "v_circ_park_dep_km_s", "3.315", "km/s"),
    ("Q2d-Vc_Jupiter", q2, "v_circ_park_tar_km_s", "32.293", "km/s"),
    ("Q2e-dV_Marte", q2, "dv_dep_km_s", "4.217", "km/s"),
    ("Q2e-dV_Jupiter", q2, "dv_tar_km_s", "13.576", "km/s"),
    ("Q2e-dV_total", q2, "dv_total_km_s", "17.793", "km/s"),
    ("Q3a-TE_s", q3_saturn, "period_1_s", "3.16E7", "s"),
    ("Q3a-TE_yr", q3_saturn, "period_1_julian_years", "1.000", "yr"),
    ("Q3b-TS_s", q3_saturn, "period_2_s", "9.30E8", "s"),
    ("Q3b-TS_yr", q3_saturn, "period_2_julian_years", "29.468", "yr"),
    ("Q3d-Tsyn", q3_saturn, "synodic_julian_years", "1.035", "yr"),
    ("Q3e-TNEO_s", q3_neo, "period_2_s", "3.40E7", "s"),
    ("Q3e-TNEO_yr", q3_neo, "period_2_julian_years", "1.076", "yr"),
    ("Q3f-Tsyn_NEO", q3_neo, "synodic_julian_years", "14.171", "yr"),
    ("Q4b-TH_s", q4, "transfer_time_s", "9.68E8", "s"),
    ("Q4b-TH_yr", q4, "transfer_time_julian_years", "30.661", "yr"),
    ("Q4c-t1", q4, "departure_days", "-64.5", "días desde t0"),
    ("Q4d-t2", q4, "arrival_days", "11134.5", "días desde t0"),
    ("Q6a-TH_s", q6, "transfer_time_s", "1.908E8", "s"),
    ("Q6a-TH_yr", q6, "transfer_time_julian_years", "6.047", "yr"),
    ("Q6d-Tstay_s", q6, "stay_min_s", "2.963E7", "s"),
    ("Q6d-Tstay_yr", q6, "stay_min_julian_years", "0.939", "yr"),
    ("Q6d-N", q6, "n_min", "12", "-"),
    ("Q7a-TH_s", q7, "transfer_time_s", "9.113E6", "s"),
    ("Q7a-TH_yr", q7, "transfer_time_julian_years", "0.289", "yr"),
    ("Q7d-Tstay_s", q7, "stay_min_s", "5.779E6", "s"),
    ("Q7d-Tstay_yr", q7, "stay_min_julian_years", "0.183", "yr"),
    ("Q7d-N", q7, "n_min", "-1", "-"),
    ("Q8a-a", q8, "a_km", "-1267000", "km"),
    ("Q8a-e", q8, "e", "1.158", "-"),
    ("Q8b-VJupiter", q8, "v_planet_km_s", "13.061", "km/s"),
    ("Q8e-Vsat1", q8, "v_before_km_s", "6.707", "km/s"),
    ("Q8e-Vsat2", q8, "v_after_km_s", "22.276", "km/s"),
    ("Q8f-dE", q8, "delta_energy_km2_s2", "225.611", "km^2/s^2"),
    ("EjGA-a", ej_ga_marte, "a_km", "-2677.0", "km"),
    ("EjGA-e", ej_ga_marte, "e", "2.396", "-"),
    ("EjGA-theta_lim", ej_ga_marte, "theta_lim_deg", "114.67", "deg"),
    ("EjGA-bending", ej_ga_marte, "bending_deg", "49.34", "deg"),
    ("EjGA-VMars", ej_ga_marte, "v_planet_km_s", "24.158", "km/s"),
    ("EjGA-Vsat1", ej_ga_marte, "v_before_km_s", "22.780", "km/s"),
    ("EjGA-Vsat2", ej_ga_marte, "v_after_km_s", "26.082", "km/s"),
    ("EjGA-dE", ej_ga_marte, "delta_energy_km2_s2", "80.667", "km^2/s^2"),
]

# Fechas de calendario: (id, problema, atributo, fecha oficial, cita). La
# fecha oficial se transcribe del PDF; el motor la calcula desde la fecha de
# t0 del enunciado. Tolerancia: un día (la solución escribe «about»).
DATE_CASES = [
    ("Q4c-fecha", q4, "departure_calendar", datetime.date(2009, 10, 28),
     "t1 = -64.5 days, i.e., about October 28, 2009"),
    ("Q4d-fecha", q4, "arrival_calendar", datetime.date(2040, 6, 26),
     "t2 = 11,134.5 days, ..., i.e., about June 26, 2040"),
]
DATE_TOLERANCE_DAYS = 1

# Apartados del mazo que no son una cifra comprobable: no soportados (no se
# omiten). Motivo en cada uno.
UNSUPPORTED = {
    "Q3c": "derivación de la fórmula del periodo sinódico (no numérica)",
    "Q3g": "discusión cualitativa",
    "Q4a": "derivación de las fórmulas de t1 y t2 (no numérica)",
    "Q4e": "respuesta cualitativa",
    "Q6b": "derivación (no numérica)",
    "Q6c": "derivación (no numérica)",
    "Q7b": "derivación (no numérica)",
    "Q7c": "derivación (no numérica)",
    "Q8c": "derivación de cos θ_lim = -1/e (no numérica)",
    "Q8d": "derivación de ΔΨ = 2θ_lim - π (no numérica)",
}

# Ejemplos de las diapositivas con datos repartidos por el mazo: excluidos
# del recuento de resueltos (no ejecutables sin elegir datos que el ejemplo
# no da). Motivo en cada uno.
EXCLUDED = {
    "Receta (diap. 27-28) Tierra(185)→Marte(500)": (
        "el ejemplo no da la distancia de Marte, ni mu ni radios ni la UA; con los datos "
        "de otras diapositivas (Marte a 1.52 AU de la pregunta 2, o 1.524 AU de la tabla "
        "de la diapositiva 6) no coincide; las cifras impresas son compatibles con ~1.5237 AU, "
        "que el mazo no da. No se elige un dato para que cuadre"),
    "Tabla de destinos (diap. 29)": "sin datos de entrada en la diapositiva (altitudes, mu, distancias)",
}


def _tolerance(official: str) -> D:
    """Una unidad del último dígito impreso de la cifra oficial."""
    mant, _, exp = official.upper().partition("E")
    decimals = len(mant.split(".")[1]) if "." in mant else 0
    return D(1).scaleb(-decimals + (int(exp) if exp else 0))


@pytest.mark.parametrize("cid,problem,attr,official,unit", CASES,
                         ids=[c[0] for c in CASES])
def test_official_case(cid, problem, attr, official, unit):
    engine = getattr(problem(), attr)
    expected = D(official)
    if isinstance(engine, int):
        assert engine == int(expected), f"{cid}: motor {engine}, oficial {official}"
        return
    tol = _tolerance(official)
    assert abs(D(engine) - expected) <= tol, (
        f"{cid}: motor {engine} {unit}, oficial {official} {unit}, tolerancia {tol}")


@pytest.mark.parametrize("cid,problem,attr,official,quote", DATE_CASES,
                         ids=[c[0] for c in DATE_CASES])
def test_official_date_case(cid, problem, attr, official, quote):
    cal = getattr(problem(), attr)
    assert cal.verified, cid
    gap = abs((cal.date - official).days)
    assert gap <= DATE_TOLERANCE_DAYS, f"{cid}: motor {cal.iso}, oficial {official} ({quote})"


def test_every_problem_verified_by_second_path():
    for prob in (q1, q2, q3_saturn, q3_neo, q4, q6, q7, q8, ej_ga_marte):
        assert prob().verified, prob.__name__


# -- parciales: datos de otra diapositiva del mismo mazo ------------------------------

def ej_fechas_tierra_marte():
    """Ejemplo de la diapositiva 40 (Tierra → Marte): t0 = 1-1-2000 12h,
    θ_Tierra = 100.46°, θ_Marte = 355.45°, a_Marte = 1.52 AU. **Parcial**:
    el ejemplo no da la UA; el test la toma de las preguntas del mismo mazo
    (149.6E6 km), igual que mu del Sol, que sí da."""
    return P.fechas_hohmann(mu_sun=MU_SUN, distance_1="1 AU", distance_2="1.52 AU",
                            theta_1="100.46 deg", theta_2="355.45 deg", au=AU,
                            epoch="January 1, 2000, 12h")


def ej_tiempo_tierra_marte():
    """Ejemplo de la diapositiva 38: Tierra → Marte, a = (1 + 1.52)/2 AU, T_H.
    **Parcial**: ni mu del Sol ni la UA están en la diapositiva (el test las
    toma de las preguntas del mismo mazo)."""
    return P.hohmann_alrededor(mu=MU_SUN, r1="1 AU", r2="1.52 AU", au=AU)


PARTIAL_MATCH = [
    ("Ej38-TH_s", ej_tiempo_tierra_marte, "transfer_time_s", "22.3E6", "s"),
    ("Ej38-TH_d", ej_tiempo_tierra_marte, "transfer_time_days", "258.3", "días"),
    ("Ej40-TH_d", ej_fechas_tierra_marte, "transfer_time_days", "258", "días"),
    ("Ej40-nTierra", ej_fechas_tierra_marte, "n1_deg_day", "0.9856", "°/día"),
]

# Discrepancias medidas contra la cifra IMPRESA (xfail estricto: si el motor
# pasara a coincidir, la prueba falla y obliga a revisar el catálogo).
# Diagnóstico (no demostrado): las cifras impresas son compatibles con
# a_Marte ≈ 1.524 AU (tabla de la diapositiva 6) y no con el 1.52 AU que
# escribe el ejemplo; el motor usa el dato del enunciado y no se cambia.
PARTIAL_MISMATCH = [
    ("Ej40-TH_yr", ej_fechas_tierra_marte, "transfer_time_julian_years", "0.709", "yr",
     "motor 0.7072 yr; con año juliano, 258 d son 0.706 yr y 258.3 d, 0.707 yr: la "
     "cifra impresa no cuadra con su propio 258 d; sí con ~259 d (a_Marte ≈ 1.524 AU)"),
    ("Ej40-nMarte", ej_fechas_tierra_marte, "n2_deg_day", "0.5241", "°/día",
     "motor 0.52593 °/día con 1.52 AU"),
    ("Ej40-t1", ej_fechas_tierra_marte, "departure_days", "456", "días desde t0",
     "motor 458.7 d con 1.52 AU"),
    ("Ej40-t2", ej_fechas_tierra_marte, "arrival_days", "715", "días desde t0",
     "motor 717.0 d con 1.52 AU"),
]


@pytest.mark.parametrize("cid,problem,attr,official,unit", PARTIAL_MATCH,
                         ids=[c[0] for c in PARTIAL_MATCH])
def test_partial_cases_matching(cid, problem, attr, official, unit):
    engine = D(getattr(problem(), attr))
    assert abs(engine - D(official)) <= _tolerance(official), (cid, engine, official)


@pytest.mark.parametrize("cid,problem,attr,official,unit,why", PARTIAL_MISMATCH,
                         ids=[c[0] for c in PARTIAL_MISMATCH])
@pytest.mark.xfail(strict=True, reason="discrepancia con la cifra impresa (catalogada)")
def test_partial_cases_mismatch(cid, problem, attr, official, unit, why):
    engine = D(getattr(problem(), attr))
    assert abs(engine - D(official)) <= _tolerance(official), (cid, engine, official, why)


# Fechas impresas del mismo ejemplo (diapositiva 40), también parciales y
# discrepantes por la misma causa: el motor sale ~2-3 días más tarde.
PARTIAL_DATE_MISMATCH = [
    ("Ej40-t1-fecha", ej_fechas_tierra_marte, "departure_calendar", datetime.date(2001, 4, 1),
     "t1 = 456 days after t0 ≡ April 1, 2001; motor 458.7 d con 1.52 AU"),
    ("Ej40-t2-fecha", ej_fechas_tierra_marte, "arrival_calendar", datetime.date(2001, 12, 16),
     "t2 = 715 days after t0 ≡ Dec 16, 2001; motor 717.0 d con 1.52 AU"),
]


@pytest.mark.parametrize("cid,problem,attr,official,why", PARTIAL_DATE_MISMATCH,
                         ids=[c[0] for c in PARTIAL_DATE_MISMATCH])
@pytest.mark.xfail(strict=True, reason="discrepancia con la fecha impresa (catalogada)")
def test_partial_date_mismatch(cid, problem, attr, official, why):
    cal = getattr(problem(), attr)
    assert cal.verified, cid
    assert abs((cal.date - official).days) <= DATE_TOLERANCE_DAYS, (cid, cal.iso, official, why)


def test_catalogue_counts():
    """Recuento separado (regla 11): en alcance, coinciden, discrepan,
    no soportados, parciales y excluidos. Si cambia el catálogo, cambia
    esta prueba y el documento ``AEROSPACE_VALIDACION_OFICIAL.md``."""
    assert len(CASES) == 60
    assert len(DATE_CASES) == 2
    assert len(UNSUPPORTED) == 10
    assert len(PARTIAL_MATCH) == 4 and len(PARTIAL_MISMATCH) == 4
    assert len(PARTIAL_DATE_MISMATCH) == 2
    assert len(EXCLUDED) == 2
