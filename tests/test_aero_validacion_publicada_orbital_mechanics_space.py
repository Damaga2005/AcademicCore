# SPDX-License-Identifier: MIT
"""AE estado, Kepler y propagación: ejemplos resueltos publicados (regla 11).

Fuente: B. W. Weber, *Orbital Mechanics Notes* (UConn, CC-BY-4.0),
<https://orbital-mechanics.space>, consultada el 2026-12-08. Páginas:

* ``classical-orbital-elements/orbital-elements-and-the-state-vector/`` (E0);
* ``time-since-periapsis-and-keplers-equation/elliptical-orbit-example/`` (E1);
* ``…/elliptical-orbit-time-in-shadow/`` (E2);
* ``…/hyperbolic-trajectory-example/`` (E3);
* ``…/universal-variables-example/`` (E4);
* ``…/universal-lagrange-coefficients-example/`` (E5).

Son apuntes de curso con ejemplos resueltos publicados, **no exámenes oficiales**; se
catalogan aparte (``docs/labs/AEROSPACE_VALIDACION_OFICIAL_ORBITAL_MECHANICS_SPACE.md``).
En todas las páginas μ (y el radio terrestre de E2 y E3) **solo aparece en los bloques de
código** del propio ejemplo; se transcribe de ahí (Python: μ = 3.986004418E5 km³/s²; E0
usa 3.986e5 km³/s²).

Cada caso solo transcribe el enunciado (datos con su unidad) y la cifra impresa; el motor
hace las cuentas. Tolerancia: una unidad del último dígito impreso (en notación
científica, del último dígito de la mantisa). Las discrepancias quedan como ``xfail``
estricto con su diagnóstico; no se ajusta la tolerancia.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

MU = "3.986004418E5 km^3/s^2"  # bloques de código de E1–E5
MU_E0 = "3.986e5 km^3/s^2"  # bloque de código de E0


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


# -- problemas: solo transcripción del enunciado -----------------------------------------

def e0_rv():
    return P.elementos_desde_estado(mu=MU_E0, r=["1000 km", "5000 km", "7000 km"],
                                    v=["3.0 km/s", "4.0 km/s", "5.0 km/s"])


def e0_coe():
    """Vuelta a (r, v) con los elementos tal como se imprimen en la página."""
    return P.estado_desde_elementos(mu=MU_E0, h="19646.883 km^2/s", e="0.948",
                                    inclination="124.05 deg", raan="190.62 deg",
                                    arg_perigee="303.09 deg", true_anomaly="159.61 deg")


_E1 = dict(mu=MU, r_perigee="9600 km", r_apogee="21000 km")


def e1_ellipse():
    return P.elipse_por_apsides(**_E1)


def e1_t1():
    return P.tiempo_entre_anomalias(true_anomaly_0="0 deg", true_anomaly="120 deg", **_E1)


def e1_nu2():
    return P.anomalia_tras(true_anomaly_0="0 deg", elapsed="3 hr", **_E1)


def e2_shadow():
    return P.sombra_linea_apsides(mu=MU, body_radius="6378 km", altitude_perigee="500 km",
                                  altitude_apogee="5000 km")


_E3 = dict(mu=MU, v_perigee="15 km/s", altitude_perigee="300 km", body_radius="6378.1 km")


def e3_hyperbola():
    return P.hiperbola_desde_estado(mu=MU, speed="15 km/s", flight_path_angle="0 deg",
                                    altitude="300 km", body_radius="6378.1 km")


def e3_t1():
    return P.tiempo_hiperbolico(true_anomaly_0="0 deg", true_anomaly="100 deg", **_E3)


def e3_after():
    return P.anomalia_tras_hiperbola(true_anomaly_0="100 deg", elapsed="3 hr", **_E3)


def e4():
    return P.anomalia_tras_desde_r_v(mu=MU, r="10000 km", speed="10 km/s",
                                     true_anomaly_0="30 deg", elapsed="1 hr")


def e5():
    return P.propagar_estado(mu=MU, r=["7000.0 km", "-12124 km", "0 km"],
                             v=["2.6679 km/s", "4.6210 km/s", "0 km/s"], time="60 min")


def comp(method: str, k: int):
    return lambda res: getattr(res, method)(k)


# (id, problema, magnitud del motor, oficial impreso, unidad)
CASES = [
    ("E0-r", e0_rv, "r_km", "8660.254", "km"),
    ("E0-v", e0_rv, "v_km_s", "7.071", "km/s"),
    ("E0-vr", e0_rv, "radial_velocity_km_s", "6.697", "km/s"),
    ("E0-vr-b", e0_rv, "radial_velocity_km_s", "6.6973", "km/s"),
    ("E0-vperp", e0_rv, "transverse_velocity_km_s", "2.269", "km/s"),
    ("E0-hX", e0_rv, comp("h_vec_km2_s", 0), "-3000", "km^2/s"),
    ("E0-hY", e0_rv, comp("h_vec_km2_s", 1), "16000", "km^2/s"),
    ("E0-hZ", e0_rv, comp("h_vec_km2_s", 2), "-11000", "km^2/s"),
    ("E0-h", e0_rv, "h_km2_s", "19646.883", "km^2/s"),
    ("E0-i", e0_rv, "inclination_deg", "124.05", "deg"),
    ("E0-NY", e0_rv, comp("node_vec_km2_s", 1), "-3000", "km^2/s"),
    ("E0-raan", e0_rv, "raan_deg", "190.62", "deg"),
    ("E0-e", e0_rv, "e", "0.948", "-"),
    ("E0-eZ", e0_rv, comp("e_vec_component", 2), "-0.6578", "-"),
    ("E0-argp", e0_rv, "arg_perigee_deg", "303.09", "deg"),
    ("E0-nu", e0_rv, "true_anomaly_deg", "159.61", "deg"),
    ("E0-back-vX", e0_coe, comp("v_km_s", 0), "3", "km/s"),
    ("E0-back-vY", e0_coe, comp("v_km_s", 1), "4", "km/s"),
    ("E0-back-vZ", e0_coe, comp("v_km_s", 2), "5", "km/s"),
    ("E1-e", e1_ellipse, "e", "0.3725", "-"),
    ("E1-a", e1_ellipse, "a_km", "15300.00", "km"),
    ("E1-T", e1_ellipse, "period_h", "5.23", "h"),
    ("E1-E1", e1_t1, "eccentric_rad", "1.73", "rad"),
    ("E1-M1", e1_t1, "mean_rad", "1.36", "rad"),
    ("E1-t1", e1_t1, "dt_h", "1.13", "h"),
    ("E1-M2", e1_nu2, "mean_rad", "3.60", "rad"),
    ("E1-E2", e1_nu2, "eccentric_rad", "3.48", "rad"),
    ("E1-nu2", e1_nu2, "true_deg", "193.16", "deg"),
    ("E2-e", e2_shadow, "e", "0.2465", "-"),
    ("E2-a", e2_shadow, "a_km", "9128", "km"),
    ("E2-T", e2_shadow, "period_h", "2.41", "h"),
    ("E2-nub", e2_shadow, "nu_b_deg", "57.42", "deg"),
    ("E2-nuc", e2_shadow, "nu_c_deg", "143.36", "deg"),
    ("E2-tb", e2_shadow, "t_b_min", "14.45", "min"),
    ("E2-sombra-apogeo-al-Sol", e2_shadow, "shadow_sun_at_apogee_min", "28.9", "min"),
    ("E2-sombra-perigeo-al-Sol", e2_shadow, "shadow_sun_at_perigee_min", "45.3", "min"),
    ("E3-e", e3_hyperbola, "e", "2.7696", "-"),
    ("E3-nuinf", e3_hyperbola, "asymptote_angle_deg", "111.17", "deg"),
    ("E3-t1", e3_t1, "dt_h", "1.15", "h"),
    ("E3-nu2", e3_after, "true_deg", "107.78", "deg"),
    ("E3-r2", e3_after, "r_km", "1.6318E+05", "km"),
    ("E3-v2", e3_after, "v_km_s", "10.51", "km/s"),
    ("E4-a", e4, "a_km", "-19654.94", "km"),
    ("E4-e", e4, "e", "1.46823", "-"),
    ("E4-vr0", e4, "radial_velocity_0_km_s", "3.075", "km/s"),
    ("E4-chi", e4, "chi_sqrt_km", "128.511", "km^0.5"),
    ("E4-F0", e4, "anomaly_0", "0.234", "-"),
    ("E4-nu", e4, "true_deg", "100.04", "deg"),
    ("E5-r0", e5, "r0_km", "13999.692", "km"),
    ("E5-vr0", e5, "radial_velocity_0_km_s", "-2.668", "km/s"),
    ("E5-chi", e5, "chi_sqrt_km", "253.535", "km^0.5"),
    ("E5-rI", e5, comp("r_km", 0), "-3297.797", "km"),
    ("E5-rJ", e5, comp("r_km", 1), "7413.38", "km"),
    ("E5-r", e5, "r_magnitude_km", "8113.795", "km"),
    ("E5-vI", e5, comp("v_km_s", 0), "-8.298", "km/s"),
    ("E5-vJ", e5, comp("v_km_s", 1), "-0.964", "km/s"),
    ("E5-v", e5, "v_magnitude_km_s", "8.353", "km/s"),
    ("E5-rp", e5, "periapsis_km", "6999.744", "km"),
]

# Discrepancias con diagnóstico (ver catálogo): xfail estricto, no se cuentan como resueltas.
MISMATCH = [
    # La página pasa a (r, v) con los elementos SIN redondear de su propio código; con los
    # redondeados que imprime (e = 0,948 con 3 cifras) la 4.ª-5.ª cifra cambia.
    ("E0-back-rp", e0_coe, comp("r_perifocal_km", 0), "-8117.7120", "km"),
    ("E0-back-rq", e0_coe, comp("r_perifocal_km", 1), "3017.0767", "km"),
    ("E0-back-vp", e0_coe, comp("v_perifocal_km_s", 0), "-7.0680", "km/s"),
    ("E0-back-vq", e0_coe, comp("v_perifocal_km_s", 1), "0.2067", "km/s"),
    ("E0-back-rX", e0_coe, comp("r_km", 0), "1000", "km"),
    ("E0-back-rY", e0_coe, comp("r_km", 1), "5000", "km"),
    ("E0-back-rZ", e0_coe, comp("r_km", 2), "7000", "km"),
    # 16 cifras de un float64: el motor (50 dígitos) da 7.1432037315746372741E-5; la
    # diferencia, 1.27E-20, es ~1 ulp del double en 7.1E-5 (1.36E-20).
    ("E5-alpha", e5, "alpha_1_km", "7.143203731574636E-5", "1/km"),
]

# Fuera de alcance, con motivo (no se cuentan).
EXCLUDED = [
    ("E5-altitud", "«~622 km»: valor aproximado («~») y el ejemplo no da el radio terrestre"),
]


def _tol(official: str) -> D:
    return D(1).scaleb(D(official).as_tuple().exponent)


def _value(res, attr):
    return attr(res) if callable(attr) else getattr(res, attr)


def _check(cid, problem, attr, official, unit):
    res = problem()
    assert res.verified, cid
    engine = D(_value(res, attr))
    tol = _tol(official)
    assert (engine - D(official)).copy_abs() <= tol, (
        f"{cid}: motor {engine} {unit}, oficial {official} {unit}, tolerancia {tol}")


@pytest.mark.parametrize("cid,problem,attr,official,unit", CASES, ids=[c[0] for c in CASES])
def test_published_case(cid, problem, attr, official, unit):
    _check(cid, problem, attr, official, unit)


@pytest.mark.parametrize("cid,problem,attr,official,unit", MISMATCH, ids=[c[0] for c in MISMATCH])
@pytest.mark.xfail(strict=True, reason="discrepancia diagnosticada en el catálogo")
def test_published_mismatch(cid, problem, attr, official, unit):
    _check(cid, problem, attr, official, unit)


def test_counts():
    ids = [c[0] for c in CASES + MISMATCH] + [c[0] for c in EXCLUDED]
    assert len(ids) == len(set(ids))
    assert (len(CASES), len(MISMATCH), len(EXCLUDED)) == (58, 8, 1)


def test_tolerance_reading():
    assert _tol("1.6318E+05") == D(10)
    assert _tol("15300.00") == D("0.01")
    assert _tol("-3000") == D(1)
    assert _tol("7.143203731574636E-5") == D("1E-20")
