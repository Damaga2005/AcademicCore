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
]

# Discrepancias con la lectura estricta (xfail estricto; diagnóstico en el catálogo).
MISMATCH = [
    ("4.3-r", p4_3, "r_m", "42164170", "m"),
    ("4.19-atx", p4_19, "a_m", "24371155", "m"),
    ("4.19-dvT", p4_19, "dv_total_m_s", "3933", "m/s"),
    ("4.22-dvT", p4_22, "dv_total_m_s", "4281", "m/s"),
    ("4.30-R", p4_30, "radius_km", "925000", "km"),
    ("5.1-TOF_s", p5_1, "time_of_flight_s", "16827800", "s"),
]

# Apartados con cifra impresa que el motor no resuelve desde el enunciado.
UNSUPPORTED = {
    "1.5": "velocidad de salida con datos de gráficas de combustión (Tc, M, k estimados)",
    "1.7": "área de garganta (flujo isentrópico en tobera)",
    "1.8": "área de salida y relación de áreas (tobera, atmósfera estándar)",
    "1.9": "dimensiones de la cámara de combustión (figura y tabla)",
    "1.10": "velocidad de combustión de propulsante sólido",
    "1.11": "densidad ideal de propulsante sólido",
    "3.1": "centro de presiones (Barrowman)",
    "4.4": "velocidades en perigeo y apogeo de una elipse (sin entrada de enunciado en este corte)",
    "4.5": "apogeo desde perigeo y velocidad",
    "4.6": "excentricidad desde perigeo y velocidad",
    "4.7": "altitudes de perigeo y apogeo desde a y e",
    "4.8": "perigeo y apogeo desde apagado con ángulo cenital",
    "4.9": "excentricidad desde apagado con ángulo cenital",
    "4.10": "ángulo del perigeo al punto de lanzamiento",
    "4.11": "semieje mayor desde apagado",
    "4.12": "inclinación, argumento del perigeo y nodo (incluye tiempo sidéreo)",
    "4.13": "tiempo de vuelo entre anomalías (ecuación de Kepler, sin entrada de enunciado)",
    "4.14": "propagación de la anomalía verdadera",
    "4.15": "radio, ángulo de trayectoria y velocidad en una anomalía",
    "4.16": "perturbaciones lunisolares",
    "4.17": "perturbaciones J2",
    "4.18": "arrastre atmosférico y vida orbital",
    "4.24": "latitud y longitud de los nodos de intersección entre órbitas",
    "4.26": "elementos de una hipérbola de sobrevuelo desde r, v y ángulo",
    "4.27": "posición en la hipérbola",
    "4.28": "tiempo de vuelo hiperbólico",
    "5.3": "problema de Lambert (parámetro y semieje)",
    "5.4": "vectores velocidad de salida y llegada (Lambert)",
    "5.5": "elementos orbitales desde r y v",
    "5.6": "V∞ de salida e inyección vectoriales",
    "5.7": "aproximación hiperbólica con distancia de paso",
    "5.8": "asistencia gravitatoria no simétrica (Júpiter)",
}


def _tolerance(official: str) -> D:
    """Una unidad del último dígito impreso (ceros finales incluidos)."""
    mant, _, exp = official.upper().partition("E")
    decimals = len(mant.split(".")[1]) if "." in mant else 0
    return D(1).scaleb(-decimals + (int(exp) if exp else 0))


def _check(cid, problem, attr, official, unit):
    engine = getattr(problem(), attr)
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


def test_every_problem_verified_by_second_path():
    for prob in (p1_1, p1_2, p1_3, p1_4, p1_6, p1_12, p4_1, p4_3, p4_19, p4_20, p4_21,
                 p4_22, p4_23, p4_29, p4_30, p5_1, p5_2):
        assert prob().verified, prob.__name__


def test_catalogue_counts():
    ids = [c[0] for c in CASES] + [c[0] for c in MISMATCH]
    assert len(ids) == len(set(ids))
    assert (len(CASES), len(MISMATCH), len(UNSUPPORTED)) == (44, 6, 32)
