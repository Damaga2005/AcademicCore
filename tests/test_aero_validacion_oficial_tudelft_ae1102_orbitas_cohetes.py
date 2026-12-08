# SPDX-License-Identifier: MIT
"""AE órbitas y cohetes: preguntas resueltas de TU Delft AE1102, diapositivas 5-6 y 9-10 (regla 11).

**Fuente.** TU Delft OpenCourseWare, AE1102 *Introduction to Aerospace Engineering*, «Lecture slides» de los temas
5-6 (órbitas) y 9-10 (cohetes). Descargadas el 2026-12-08 de
<https://ocw.tudelft.nl/wp-content/uploads/AE1102_Space_Slides-5-6.pdf> y
<https://ocw.tudelft.nl/wp-content/uploads/AE1102_Space_Slides-9-10.pdf>. Respuestas oficiales: las notas al pie
(«Answers (DID YOU TRY?)»). Los enunciados de 9-10 están en imágenes, leídas renderizadas (p. 22, 26, 27, 45, 46).

**Constantes.** Cada pregunta usa los datos de su enunciado. Donde la pregunta no los imprime (aceleración
radial, elipse de 800 km, V∞, cementerio GEO), se usan las de la nota de la diap. 57 de la misma serie:
Re = 6378.137 km, μ = 398 600.4415 km³/s². El ejemplo 1 de la diap. 30 escribe «rp = Rearth + hp = 6678 km», es
decir R = 6378 km (tabla de la diap. 13). En 9-10, g0 = 9.81 m/s² (dato de las preguntas 1-2 y nota de la
diap. 20); los ejemplos 1-2 no lo repiten.

**Casos y motor:**
- **5-6/14** aceleración radial a 0, 800, 20 200 y 35 800 km: ``orbita_circular`` (vista nueva
  ``gravity_acceleration_m_s2``).
- **5-6/15** punto de equilibrio Tierra-Sol: ``punto_equilibrio_gravitatorio`` (nuevo).
- **5-6/30** elipse 300 × 10 000 km: ``elipse_por_apsides``.
- **5-6/35** cementerio 300 km sobre la GEO (T = 23h56m4s): ``orbita_circular(raise_by=…)`` (T) y
  ``elipse_por_apsides(period_perigee=…, apogee_above_perigee=…)`` (e). Ambos nuevos.
- **5-6/43-45** Kepler elíptico (a = 7000 km, e = .1, μ = 398 600): ``tiempo_entre_anomalias`` y ``anomalia_tras``.
- **5-6/52-54** Kepler hiperbólico (a = −7000 km, e = 2.1): ``tiempo_hiperbolico`` y ``anomalia_tras_hiperbola``
  (vistas nuevas M y n).
- **5-6/57-58** 800 km con v ⊥ r de 8 y 10 km/s: ``elipse_desde_perigeo``; v_esc con ``orbita_circular``.
- **5-6/59** V∞ con v = v_esc + 0.2 … 1.0 km/s: ``exceso_hiperbolico(speed_above_escape=…)`` (nuevo).
- **9-10/21, 25, 26** cohete ideal: ``cohete_ideal`` (nuevo).
- **9-10/44-45** módulo suspendido sobre la Luna y Marte: ``propulsante_suspension`` (nuevo).

**Excluidos** (4): 5-6/15-2 y 9-10 preguntas 1-2 y 2-2 (razonamiento o ecuación simbólica, sin número) y 5-6/59-7
(conclusión cualitativa).

**Discrepancias** (``xfail`` estricto):
- **5-6/57-3 y -4 (ra = 9766 km, hmax = 3388 km) y 5-6/58-3 y -4 (64 910 km, 58 532 km):** las respuestas usan e
  redondeada (8470 × 1.153 = 9765.9; 36 041 × 1.801 = 64 909.8). Con los datos del enunciado, ra = 2a − rp =
  9762.11 y 64 904.24 km.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

MU, RE = "398600.4415 km^3/s^2", "6378.137 km"
MU0 = "398600 km^3/s^2"
G0 = "9.81 m/s^2"


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def acc(h):
    return lambda: P.orbita_circular(mu=MU, body_radius=RE, altitude=h)


eq = lambda: P.punto_equilibrio_gravitatorio(mu_1=MU, mu_2="1.327178E11 km^3/s^2", distance="149.6E6 km")  # noqa
ex1 = lambda: P.elipse_por_apsides(mu=MU, body_radius="6378 km", altitude_perigee="300 km",  # noqa: E731
                                   altitude_apogee="10000 km")
grave = lambda: P.orbita_circular(mu=MU, period="23h56m4s", raise_by="300 km")  # noqa: E731
grave_e = lambda: P.elipse_por_apsides(mu=MU, period_perigee="23h56m4s", apogee_above_perigee="300 km")  # noqa
kt = lambda: P.tiempo_entre_anomalias(mu=MU0, a="7000 km", e="0.1", true_anomaly_0="0 deg",  # noqa: E731
                                      true_anomaly="35 deg")
kp = lambda: P.anomalia_tras(mu=MU0, a="7000 km", e="0.1", true_anomaly_0="0 deg", elapsed="900 s")  # noqa
ht = lambda: P.tiempo_hiperbolico(mu=MU0, a="-7000 km", e="2.1", true_anomaly_0="0 deg",  # noqa: E731
                                  true_anomaly="35 deg")
hp = lambda: P.anomalia_tras_hiperbola(mu=MU0, a="-7000 km", e="2.1", true_anomaly_0="0 deg",  # noqa: E731
                                       elapsed="900 s")


def per(v):
    return lambda: P.elipse_desde_perigeo(mu=MU, v_perigee=v, body_radius=RE, altitude_perigee="800 km")


vesc = lambda: P.orbita_circular(mu=MU, body_radius=RE, altitude="800 km")  # noqa: E731


def vinf(d):
    return lambda: P.exceso_hiperbolico(mu=MU, altitude="800 km", body_radius=RE, speed_above_escape=d)


r1 = lambda: P.cohete_ideal(dry_mass="1000 kg", propellant_mass="4000 kg", isp="300 s", g0=G0,  # noqa: E731
                            mass_flow="50 kg/s")


def r2(t):
    return lambda: P.cohete_ideal(dry_mass="1000 kg", delta_v="11.2 km/s", isp="300 s", g0=G0, burn_time=t)


def hov(mu, r, t):
    return lambda: P.propulsante_suspension(mu=mu, body_radius=r, height="10 m", dry_mass="500 kg", isp="300 s",
                                            time=t, g0=G0)


MOON, MARS = ("4906E9 m^3/s^2", "1738E3 m"), ("42810E9 m^3/s^2", "3402E3 m")


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


ER = "la respuesta usa e redondeada; ra = 2a − rp con los datos del enunciado"
CASES = [
    ("14-1", acc("0 km"), lambda x: x.gravity_acceleration_m_s2, "9.80"),
    ("14-2", acc("800 km"), lambda x: x.gravity_acceleration_m_s2, "7.74"),
    ("14-3", acc("20200 km"), lambda x: x.gravity_acceleration_m_s2, "0.56"),
    ("14-4", acc("35800 km"), lambda x: x.gravity_acceleration_m_s2, "0.22"),
    ("15-1", eq, lambda x: x.x_from_1_km, "258811"),
    ("30-rp", ex1, lambda x: x.rp_km, "6678"),
    ("30-ra", ex1, lambda x: x.ra_km, "16378"),
    ("30-a", ex1, lambda x: x.a_km, "11528"),
    ("30-e", ex1, lambda x: x.e, "0.421"),
    ("30-Vp", ex1, lambda x: x.vp_km_s, "9.209"),
    ("30-Va", ex1, lambda x: x.va_km_s, "3.755"),
    ("30-T-s", ex1, lambda x: x.period_s, "12318.0"),
    ("30-T-min", ex1, lambda x: x.period_min, "205.3"),
    ("35-1", grave, lambda x: x.period_s, "87085.3"),  # 24 h 11 min 25.3 s
    ("35-2", grave_e, lambda x: x.e, "0.00354"),
    ("43-n", kt, lambda x: x.mean_motion_rad_s, "1.078007E-3"),
    ("43-th", kt, lambda x: x.true_rad, "0.61087"),
    ("43-E", kt, lambda x: x.eccentric_rad, "0.55565"),
    ("43-M", kt, lambda x: x.mean_rad, "0.50290"),
    ("43-t", kt, lambda x: x.dt_s, "466.5"),
    ("45-n", kp, lambda x: x.mean_motion_rad_s, "1.078007E-3"),
    ("45-M", kp, lambda x: x.mean_rad, "0.9702"),
    ("45-E", kp, lambda x: x.eccentric_rad, "1.0573"),
    ("45-th", kp, lambda x: x.true_rad, "1.1468"),
    ("52-n", ht, lambda x: x.mean_motion_rad_s, "1.078007E-3"),
    ("52-F", ht, lambda x: x.f1, "0.38"),
    ("52-M", ht, lambda x: x.mean_rad, "0.4375"),
    ("52-t", ht, lambda x: x.dt_s, "405.87"),
    ("54-n", hp, lambda x: x.mean_motion_rad_s, "1.078007E-3"),
    ("54-M", hp, lambda x: x.mean_rad, "0.9702"),
    ("54-F", hp, lambda x: x.f1, "0.7461"),
    ("54-th-rad", hp, lambda x: x.true_rad, "1.0790"),
    ("54-th-deg", hp, lambda x: x.true_deg, "61.8220"),
    ("57-1", per("8 km/s"), lambda x: x.a_km, "8470"),
    ("57-2", per("8 km/s"), lambda x: x.e, "0.153"),
    _x(ER, "57-3", per("8 km/s"), lambda x: x.ra_km, "9766"),
    _x(ER, "57-4", per("8 km/s"), lambda x: x.apogee_altitude_km, "3388"),
    ("58-1", per("10 km/s"), lambda x: x.a_km, "36041"),
    ("58-2", per("10 km/s"), lambda x: x.e, "0.801"),
    _x(ER, "58-3", per("10 km/s"), lambda x: x.ra_km, "64910"),
    _x(ER, "58-4", per("10 km/s"), lambda x: x.apogee_altitude_km, "58532"),
    ("58-5", vesc, lambda x: x.v_escape_km_s, "10.538"),
    ("59-1", vesc, lambda x: x.v_escape_km_s, "10.538"),
    ("59-2", vinf("0.2 km/s"), lambda x: x.v_inf_km_s, "2.063"),
    ("59-3", vinf("0.4 km/s"), lambda x: x.v_inf_km_s, "2.931"),
    ("59-4", vinf("0.6 km/s"), lambda x: x.v_inf_km_s, "3.606"),
    ("59-5", vinf("0.8 km/s"), lambda x: x.v_inf_km_s, "4.183"),
    ("59-6", vinf("1.0 km/s"), lambda x: x.v_inf_km_s, "4.699"),
    ("R21-1", r1, lambda x: x.thrust_n, "147150"),
    ("R21-2", r1, lambda x: x.delta_v_m_s, "4736.6"),
    ("R25-1", r1, lambda x: x.thrust_n, "147150"),
    ("R25-2", r1, lambda x: x.acceleration_begin_m_s2, "29.43"),
    ("R25-2g", r1, lambda x: x.acceleration_begin_g0, "3"),
    ("R25-3", r1, lambda x: x.acceleration_end_m_s2, "147.15"),
    ("R25-3g", r1, lambda x: x.acceleration_end_g0, "15"),
    ("R25-4", r1, lambda x: x.delta_v_m_s, "4736.6"),
    ("R26-1", r2("2 min"), lambda x: x.propellant_mass_kg, "43954"),
    ("R26-1f", r2("2 min"), lambda x: x.propellant_fraction, "0.978"),  # 97.8 %
    ("R26-2T", r2("2 min"), lambda x: x.thrust_n, "1077973"),
    ("R26-2ab", r2("2 min"), lambda x: x.acceleration_end_m_s2, "1078"),
    ("R26-2abg", r2("2 min"), lambda x: x.acceleration_end_g0, "110"),
    ("R26-2ai", r2("2 min"), lambda x: x.acceleration_begin_m_s2, "24"),
    ("R26-2aig", r2("2 min"), lambda x: x.acceleration_begin_g0, "2.4"),
    ("R26-3T", r2("8 min"), lambda x: x.thrust_n, "269493"),
    ("R26-3ab", r2("8 min"), lambda x: x.acceleration_end_m_s2, "269.5"),
    ("R26-3abg", r2("8 min"), lambda x: x.acceleration_end_g0, "27"),
    ("R26-3ai", r2("8 min"), lambda x: x.acceleration_begin_m_s2, "6"),
    ("R26-3aig", r2("8 min"), lambda x: x.acceleration_begin_g0, "0.6"),
    ("Q1-1", hov(*MOON, "1 s"), lambda x: x.gravity_m_s2, "1.624"),
    ("Q1-3", hov(*MOON, "1 s"), lambda x: x.propellant_mass_kg, "0.28"),
    ("Q1-4", hov(*MOON, "1 min"), lambda x: x.propellant_mass_kg, "16.8"),
    ("Q1-5", hov(*MOON, "10 min"), lambda x: x.propellant_mass_kg, "196.2"),
    ("Q2-1", hov(*MARS, "1 s"), lambda x: x.gravity_m_s2, "3.699"),
    ("Q2-3", hov(*MARS, "1 s"), lambda x: x.propellant_mass_kg, "0.63"),
    ("Q2-4", hov(*MARS, "1 min"), lambda x: x.propellant_mass_kg, "39.2"),
    ("Q2-5", hov(*MARS, "10 min"), lambda x: x.propellant_mass_kg, "562.9"),
]
EXCLUDED = ["5-6/15-2: razonamiento (por qué el Sol no arranca la Luna)",
            "5-6/59-7: conclusión cualitativa",
            "9-10 Q1-2 y Q2-2: ecuación simbólica de la masa de propulsante"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_tudelft_ae1102_orbitas_cohetes(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_diagnostico_e_redondeada():
    assert abs(8470 * 1.153 - 9766) < 0.2 and abs(36041 * 1.801 - 64910) < 0.3


def test_discrepancias_acotadas():
    bounds = {"57-3": D("4"), "57-4": D("4.1"), "58-3": D("6"), "58-4": D("6")}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(EXCLUDED)) == (76, 4, 3)


def test_suspension_oraculo_integrado():
    """Oráculo independiente: dm/dt = −m·g/c integrado con RK4 en float (hacia atrás desde m_seco)."""
    g, c, m, n, t = 4906e9 / (1738e3 + 10) ** 2, 300 * 9.81, 500.0, 6000, 600.0
    h = t / n
    f = lambda mm: mm * g / c  # noqa: E731  (hacia atrás en el tiempo la masa crece)
    for _ in range(n):
        k1 = f(m); k2 = f(m + h * k1 / 2); k3 = f(m + h * k2 / 2); k4 = f(m + h * k3)  # noqa: E702
        m += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    assert math.isclose(m - 500, float(hov(*MOON, "10 min")().propellant_mass_kg), rel_tol=1e-9)
