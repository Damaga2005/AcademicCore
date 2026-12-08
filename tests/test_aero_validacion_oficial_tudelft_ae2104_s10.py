# SPDX-License-Identifier: MIT
"""AE maniobras: preguntas resueltas de TU Delft AE2104, diapositivas del tema 10 «Maneuvers» (regla 11).

**Fuente.** TU Delft OpenCourseWare, AE2104 *Flight and Orbital Mechanics*, «Slides 10». Descargadas el 2026-12-08 de
<https://ocw.tudelft.nl/wp-content/uploads/AE2104-Orbital-Mechanics-Slides_10.pdf>. Los enunciados están en las
imágenes de las diapositivas, leídas renderizadas. Las respuestas oficiales son las notas al pie
(«Answers (DID YOU TRY??)»). Constantes de cada enunciado: μ = 398 600.4415 km³/s²; R = 6378.137 km (Q6) y
R = 6367.137 km (Q7, tal como está impreso).

**Casos y motor:**
- **Q5** (diap. 42): GEO inclinada 5° → 0°, periodo 23h56m4s. ``orbita_circular(period=…)`` y
  ``cambio_de_plano(period=…)``.
- **Q6** (diap. sin número visible, p. 48 del PDF): Hohmann 185 → 800 km. ``hohmann_alrededor`` (vista nueva
  ``transfer_time_min``).
- **Q7** (diap. 49): 185 km, i = 28.5° → ISS 400 km, i = 55.6°. ``orbita_circular``, ``hohmann_alrededor``,
  ``cambio_de_plano`` y ``hohmann_con_cambio_de_plano`` (vista nueva ``dv_total_km_s``).
- **Q8** (diap. 58): de circular a 1500 km a pericentro de 800 km (y 500 km), Isp = 300 s, m0 = 1000 kg.
  ``maniobra_con_propulsante(maneuver="apside")`` (nueva). La diapositiva remite a «la hoja siguiente» para los
  datos; μ y R se toman de las de Q6 de la misma serie (supuesto declarado).
- **Q9** (diap. 60): GEO (23h56m4s) a cementerio 250 km / 500 km más alto, Isp = 300 s, m0 = 1000 kg.
  ``maniobra_con_propulsante(maneuver="hohmann", period_1=…, raise_2=…)`` (``raise_2`` nuevo).

**No soportado** (3): Q7d (la suma «dog-leg + Hohmann» es aritmética entre dos maniobras distintas; el motor no
tiene esa secuencia), Q8c/Q8d-vida (la solución elige una altitud representativa de arrastre a criterio: «Assume
here that 900 km is reasonable») y Q10 (reubicación GPS: modelo de fase no reproducible, 53.8 frente a 53.66).

**Discrepancias** (``xfail`` estricto):
- **Q5a, a = 42 164.125 km:** el motor da 42 164.140 km con μ y T del enunciado (+0.015 km).
- **Q6b, a = 6870.5 km:** (6563.137 + 7178.137)/2 = 6870.637 exacto; 6870.5 no es reproducible.
- **Q7a, Q7c y Q7e-ΔV2:** con R = 6367.137 km impreso, Vc = 7.800/7.675, dog-leg 3.655 y ΔV2 3.582 km/s; los
  oficiales (7.793, 7.669, 3.652, 3.579) corresponden a R = 6378.137 km. Se transcribe el enunciado tal cual.
- **Q7e-total = 3.579 km/s:** errata aritmética de la propia diapositiva (0.063 + 3.579 = 3.642); el motor da 3.645.
- **Q9a, a_GEO = 42 163 km:** el motor da 42 164.14 km.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

MU, R6, R7 = "398600.4415 km^3/s^2", "6378.137 km", "6367.137 km"
GEO_T = "23h56m4s"


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


q5a = lambda: P.orbita_circular(mu=MU, period=GEO_T)  # noqa: E731
q5c = lambda: P.cambio_de_plano(mu=MU, period=GEO_T, inclination_1="5 deg", inclination_2="0 deg")  # noqa: E731
q6 = lambda: P.hohmann_alrededor(mu=MU, body_radius=R6, altitude_1="185 km", altitude_2="800 km")  # noqa: E731
q7v1 = lambda: P.orbita_circular(mu=MU, body_radius=R7, altitude="185 km")  # noqa: E731
q7v2 = lambda: P.orbita_circular(mu=MU, body_radius=R7, altitude="400 km")  # noqa: E731
q7b = lambda: P.hohmann_alrededor(mu=MU, body_radius=R7, altitude_1="185 km", altitude_2="400 km")  # noqa: E731
q7c = lambda: P.cambio_de_plano(mu=MU, body_radius=R7, altitude="185 km",  # noqa: E731
                                inclination_1="28.5 deg", inclination_2="55.6 deg")
q7e = lambda: P.hohmann_con_cambio_de_plano(mu=MU, body_radius=R7, altitude_1="185 km",  # noqa: E731
                                            altitude_2="400 km", inclination_1="28.5 deg",
                                            inclination_2="55.6 deg")


def q8(peri):
    return lambda: P.maniobra_con_propulsante(maneuver="apside", initial_mass="1000 kg", isp="300 s", mu=MU,
                                              body_radius=R6, altitude_1="1500 km", perigee_altitude_2=peri,
                                              apogee_altitude_2="1500 km")


def q9(up):
    return lambda: P.maniobra_con_propulsante(maneuver="hohmann", initial_mass="1000 kg", isp="300 s", mu=MU,
                                              period_1=GEO_T, raise_2=up)


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


R7X = "R = 6367.137 km impreso en el enunciado; la respuesta usa 6378.137 km"
CASES = [
    _x("a = 42164.140 km con μ y T del enunciado", "Q5a", q5a, lambda x: x.r_km, "42164.125"),
    ("Q5b", q5a, lambda x: x.v_km_s, "3.075"),
    ("Q5c", q5c, lambda x: x.dv_km_s, "0.268"),
    ("Q6a-1", q6, lambda x: x.v_circ_1_km_s, "7.793"),
    ("Q6a-2", q6, lambda x: x.v_circ_2_km_s, "7.452"),
    _x("(r1 + r2)/2 = 6870.637 km exacto", "Q6b-a", q6, lambda x: x.a_km, "6870.5"),
    ("Q6b-e", q6, lambda x: x.e, "0.045"),
    ("Q6c-1", q6, lambda x: x.dv1_km_s, "0.173"),
    ("Q6c-2", q6, lambda x: x.dv2_km_s, "0.169"),
    ("Q6c-t", q6, lambda x: x.dv_total_km_s, "0.342"),
    ("Q6d-s", q6, lambda x: x.transfer_time_s, "2834"),
    ("Q6d-min", q6, lambda x: x.transfer_time_min, "47.2"),
    _x(R7X, "Q7a-1", q7v1, lambda x: x.v_km_s, "7.793"),
    _x(R7X, "Q7a-2", q7v2, lambda x: x.v_km_s, "7.669"),
    ("Q7b", q7b, lambda x: x.dv_total_km_s, "0.125"),
    _x(R7X, "Q7c", q7c, lambda x: x.dv_km_s, "3.652"),
    ("Q7e-1", q7e, lambda x: x.dv1_km_s, "0.063"),
    _x(R7X, "Q7e-2", q7e, lambda x: x.dv2_km_s, "3.579"),
    _x("errata de la diapositiva: 0.063 + 3.579 = 3.642, no 3.579", "Q7e-t", q7e,
       lambda x: x.dv_total_km_s, "3.579"),
    ("Q8a", q8("800 km"), lambda x: x.dv_m_s, "167.3"),
    ("Q8b", q8("800 km"), lambda x: x.propellant_kg, "55.3"),
    ("Q8d-dv", q8("500 km"), lambda x: x.dv_m_s, "245.2"),
    ("Q8d-m", q8("500 km"), lambda x: x.propellant_kg, "79.9"),
    _x("a = 42164.14 km con μ y T del enunciado", "Q9a", lambda: P.orbita_circular(mu=MU, period=GEO_T),
       lambda x: x.r_km, "42163"),
    ("Q9b-1", q9("250 km"), lambda x: x.maneuver.dv1_m_s, "4.54"),
    ("Q9b-2", q9("250 km"), lambda x: x.maneuver.dv2_m_s, "4.53"),
    ("Q9b-t", q9("250 km"), lambda x: x.dv_m_s, "9.07"),
    ("Q9c", q9("250 km"), lambda x: x.propellant_kg, "3.1"),
    ("Q9d-1", q9("500 km"), lambda x: x.maneuver.dv1_m_s, "9.04"),
    ("Q9d-2", q9("500 km"), lambda x: x.maneuver.dv2_m_s, "9.02"),
    ("Q9d-t", q9("500 km"), lambda x: x.dv_m_s, "18.06"),
    ("Q9d-m", q9("500 km"), lambda x: x.propellant_kg, "6.2"),
]
UNSUPPORTED = ["Q7d: suma dog-leg + Hohmann (secuencia de dos maniobras distintas)",
               "Q8c/Q8d: vida orbital con altitud representativa elegida a criterio",
               "Q10: reubicación GPS (modelo de fase no reproducible)"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_tudelft_ae2104_s10(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_discrepancias_acotadas():
    bounds = {"Q5a": D("0.02"), "Q6b-a": D("0.14"), "Q7a-1": D("0.007"), "Q7a-2": D("0.006"), "Q7c": D("0.003"),
              "Q7e-2": D("0.004"), "Q7e-t": D("0.07"), "Q9a": D("1.2")}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_errata_q7e():
    assert D("0.063") + D("3.579") == D("3.642")


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(UNSUPPORTED)) == (32, 8, 3)
