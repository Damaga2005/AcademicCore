# SPDX-License-Identifier: MIT
"""AE maniobras y transferencias: preguntas resueltas de TU Delft AE1102, diapositivas 7-8 (regla 11).

**Fuente.** TU Delft OpenCourseWare, AE1102 *Introduction to Aerospace Engineering*, «Lecture slides» de los temas
7-8 (espacio). Descargadas el 2026-12-08 de <https://ocw.tudelft.nl/wp-content/uploads/AE1102_Space_Slides-7-8.pdf>.
Los enunciados están en las imágenes de las diapositivas, que se leyeron renderizadas (p. 11-15, 21-23, 30-32 del PDF).
Las respuestas oficiales están en las notas al pie («Answers (DID YOU TRY FIRST?)»). Constantes de las propias
diapositivas: μ_Tierra = 398 600.44 km³/s², R_Tierra = 6378.137 km, μ_Sol = 1.3271 × 10¹¹ km³/s² y
1 AU = 149.6 × 10⁶ km.

**Casos y motor:**
- **E1** (diap. 11), de circular a 185 km a velocidad parabólica: ``orbita_circular``, vistas v, v_esc y Δv.
- **E2** (diap. 12) y **Q2** (diap. 13): cambio de inclinación de 29.8° a 0° en circular (185 km y 35 822 km).
  ``cambio_de_plano``.
- **Q1, Q3** (diap. 13) y **Q4-Q7** (diap. 14): maniobra en el ápside común. ``maniobra_en_apside`` (nueva) da
  Q1 (coplanaria), Q3 (combinada con Δi = 29.8°) y Q4-Q7 (de elipse a elipse en el pericentro).
- **G** (diap. 21), «LEO a 185 km → GEO»: ``hohmann_alrededor``. r_final = 42 164.14 km es un dato de la
  diapositiva.
- **L1-L3 y L5** (diap. 22): Hohmann LEO con ``hohmann_alrededor``. L5, la retirada al final de vida de 780 km
  circular a 200 × 780 km, va con ``maniobra_en_apside`` (ápice común en el apocentro).
- **J** (diap. 30): Hohmann Tierra (1 AU) → Júpiter (5.2 AU) con ``hohmann_alrededor`` (μ del Sol, AU).
- **T** (diap. 31): salida tangente con ΔV = 11 km/s (no Hohmann). ``un_impulso_tangente`` con ``departure_dv``
  (nuevo).

**Excluidos** (2):
- **Q8 y L4:** comparaciones cualitativas («identical», «ΔV1 + ΔV2 = ΔV3»). Comprobarlas exige sumar salidas del
  motor en el test.

**Discrepancias** (``xfail`` estricto):
- **G, V_final,c = 3.324, ΔV_B = 1.728 y ΔV_total = 4.187 km/s:** la diapositiva dice «VERIFY NUMBERS!».
  √(μ/42 164.14) = 3.0747 km/s. 1.728 = 3.324 − 1.596 y 4.187 = 2.459 + 1.728 arrastran ese error. El motor da
  3.07466, 1.47885 y 3.93782.
- **J, T = 86 137 877 s:** el motor da 86 126 734 s con las constantes de la diapositiva (+0.013 %). Los
  redondeos impresos (997 días, 2.73 años) sí coinciden.
- **T, T = 40 618 428 s = 470.12 días:** el motor da 40 608 725 s = 470.008 días (+0.024 %). Con a y e
  redondeados (1.197 × 10⁹ km, .875) sale 40 611 623 s, que tampoco lo reproduce. 1.29 años sí coincide.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

MU, R = "398600.44 km^3/s^2", "6378.137 km"
SUN = dict(mu="1.3271E11 km^3/s^2", au="149.6E6 km", r1="1 AU", r2="5.2 AU")


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def apsis(**k):
    return lambda: P.maniobra_en_apside(mu=MU, body_radius=R, **k)


def hoh(a1, **k):
    return lambda: P.hohmann_alrededor(mu=MU, body_radius=R, altitude_1=a1, **k)


e1 = lambda: P.orbita_circular(mu=MU, body_radius=R, altitude="185 km")  # noqa: E731
e2 = lambda: P.cambio_de_plano(mu=MU, body_radius=R, altitude="185 km",  # noqa: E731
                               inclination_1="29.8 deg", inclination_2="0 deg")
q2 = lambda: P.cambio_de_plano(mu=MU, body_radius=R, altitude="35822 km",  # noqa: E731
                               inclination_1="29.8 deg", inclination_2="0 deg")
geo = hoh("185 km", r2="42164.14 km")
jup = lambda: P.hohmann_alrededor(**SUN)  # noqa: E731
tan = lambda: P.un_impulso_tangente(departure_dv="11 km/s", **SUN)  # noqa: E731


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


GX = "la diapositiva marca «VERIFY NUMBERS!»: V_final,c mal calculada"
CASES = [
    ("E1-v", e1, lambda x: x.v_km_s, "7.793"),
    ("E1-vpar", e1, lambda x: x.v_escape_km_s, "11.021"),
    ("E1-dv", e1, lambda x: x.dv_to_escape_km_s, "3.228"),
    ("E2-v", e2, lambda x: x.v_km_s, "7.793"),
    ("E2-dv", e2, lambda x: x.dv_km_s, "4.008"),
    ("Q1", apsis(altitude_1="185 km", perigee_altitude_2="185 km", apogee_altitude_2="35822 km"),
     lambda x: x.dv_km_s, "2.460"),
    ("Q2", q2, lambda x: x.dv_km_s, "1.581"),
    ("Q3", apsis(altitude_1="185 km", inclination_1="29.8 deg", perigee_altitude_2="185 km",
                 apogee_altitude_2="35822 km", inclination_2="0 deg"), lambda x: x.dv_km_s, "5.214"),
    ("Q4", apsis(altitude_1="185 km", perigee_altitude_2="185 km", apogee_altitude_2="35822 km"),
     lambda x: x.dv_km_s, "2.460"),
    ("Q5", apsis(altitude_1="185 km", perigee_altitude_2="185 km", apogee_altitude_2="1000 km"),
     lambda x: x.dv_km_s, "0.225"),
    ("Q6", apsis(perigee_altitude_1="185 km", apogee_altitude_1="1000 km", perigee_altitude_2="185 km",
                 apogee_altitude_2="20000 km"), lambda x: x.dv_km_s, "1.845"),
    ("Q7", apsis(perigee_altitude_1="185 km", apogee_altitude_1="20000 km", perigee_altitude_2="185 km",
                 apogee_altitude_2="35822 km"), lambda x: x.dv_km_s, "0.390"),
    ("G-rinit", geo, lambda x: x.r1_km, "6563.137"),
    ("G-vinit", geo, lambda x: x.v_circ_1_km_s, "7.793"),
    ("G-e", geo, lambda x: x.e, "0.7306"),
    ("G-a", geo, lambda x: x.a_km, "24363.639"),
    ("G-vp", geo, lambda x: x.v_transfer_1_km_s, "10.252"),
    ("G-va", geo, lambda x: x.v_transfer_2_km_s, "1.596"),
    _x(GX, "G-vfin", geo, lambda x: x.v_circ_2_km_s, "3.324"),
    ("G-dvA", geo, lambda x: x.dv1_km_s, "2.459"),
    _x(GX, "G-dvB", geo, lambda x: x.dv2_km_s, "1.728"),
    _x(GX, "G-dv", geo, lambda x: x.dv_total_km_s, "4.187"),
    ("L1", hoh("185 km", altitude_2="350 km"), lambda x: x.dv_total_km_s, "0.096"),
    ("L2", hoh("350 km", altitude_2="1300 km"), lambda x: x.dv_total_km_s, "0.491"),
    ("L3", hoh("185 km", altitude_2="1300 km"), lambda x: x.dv_total_km_s, "0.587"),
    ("L5", apsis(altitude_1="780 km", perigee_altitude_2="200 km", apogee_altitude_2="780 km"),
     lambda x: x.dv_km_s, "0.159"),
    ("J-a-au", jup, lambda x: x.a_au, "3.1"),
    ("J-a-km", jup, lambda x: x.a_km, "463.8E6"),
    ("J-e", jup, lambda x: x.e, "0.677"),
    ("J-vp", jup, lambda x: x.v_transfer_1_km_s, "38.575"),
    ("J-va", jup, lambda x: x.v_transfer_2_km_s, "7.418"),
    _x("no reproducido con las constantes de la diapositiva (+0.013 %)", "J-T", jup,
       lambda x: x.transfer_time_s, "86137877"),
    ("J-T-d", jup, lambda x: x.transfer_time_days, "997"),
    ("J-T-y", jup, lambda x: x.transfer_time_julian_years, "2.73"),
    ("T-vE", tan, lambda x: x.v_initial_km_s, "29.784"),
    ("T-a-km", tan, lambda x: x.a_km, "1.197E9"),
    ("T-a-au", tan, lambda x: x.a_au, "8.00"),
    ("T-e", tan, lambda x: x.e, "0.875"),
    ("T-th0", tan, lambda x: x.departure_true_anomaly_rad, "0"),
    ("T-th", tan, lambda x: x.true_anomaly_deg, "136.95"),
    _x("no reproducido con las constantes de la diapositiva (+0.024 %)", "T-T", tan,
       lambda x: x.time_of_flight_s, "40618428"),
    _x("no reproducido con las constantes de la diapositiva (+0.024 %)", "T-T-d", tan,
       lambda x: x.time_of_flight_days, "470.12"),
    ("T-T-y", tan, lambda x: x.time_of_flight_years, "1.29"),
]
EXCLUDED = ["Q8: «identical» (suma de Q5-Q7 frente a Q4)", "L4: «ΔV1 + ΔV2 = ΔV3» (suma de L1 y L2 frente a L3)"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_tudelft_ae1102(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_diagnosticos():
    assert abs(math.sqrt(398600.44 / 42164.14) - 3.0747) < 5e-5
    assert abs((3.324 - 1.596) - 1.728) < 1e-9 and abs((2.459 + 1.728) - 4.187) < 1e-9
    mu, r1 = 1.3271e11, 149.6e6
    r2, a, e = 5.2 * r1, 1.197e9, .875
    nu = math.acos((a * (1 - e * e) / r2 - 1) / e)
    big_e = 2 * math.atan(math.sqrt((1 - e) / (1 + e)) * math.tan(nu / 2))
    t = math.sqrt(a ** 3 / mu) * (big_e - e * math.sin(big_e))
    assert abs(t - 40611623) < 2


def test_discrepancias_acotadas():
    bounds = {"G-vfin": D("0.25"), "G-dvB": D("0.25"), "G-dv": D("0.25"), "J-T": D("12000"), "T-T": D("10000"),
              "T-T-d": D("0.12")}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(EXCLUDED)) == (43, 6, 2)
