# SPDX-License-Identifier: MIT
"""AE espacial: exámenes oficiales resueltos de TU Delft AE1102 *Introduction to Aerospace Engineering II* (regla 11).

**Fuentes** (TU Delft OpenCourseWare, curso «Introduction to Aerospace Engineering II», pestaña *exams*), descargadas el
2026-12-08 y leídas con ``pdftotext -layout``:

- **Ene-2011**: enunciado ``Exam_AE1102_Jan2011.pdf`` y respuestas ``Answers_AE1102_Jan2011.pdf``, en
  <https://ocw.tudelft.nl/wp-content/uploads/>. Pregunta 3 (ISS a 350 km, Re = 6378 km, μ = 398600.44 km³/s²) y
  pregunta 4 (cohete vertical, masa en seco 800 kg, 3 km/s, Isp = 300 s, tb = 1.5 min, g0 = 9.81 m/s² constante).
- **Ene-2012** (31-ene-2012): ``Exam_AE1102_Jan2012_incl_answers.pdf`` (tipo test, respuesta oficial marcada con ●).
  Constantes de la hoja del examen: μ = 398601.3 km³/s², Re = 6378 km, g0 = 9.81 m/s². «Space» pregunta C (circular a
  519 km, i = 30°; C7-C8 se resuelven también desde las órbitas con ``hohmann_con_cambio_de_plano``: 519 km,
  GEO por el periodo 23 h 56 min del enunciado, Δi = 30° en el apogeo) y pregunta D (lanzamiento vertical desde Marte: 1000 kg, g = 3.70 m/s², T/W = 1.5, Isp = 300 s).

**Transcripción.** El test solo copia los datos del enunciado con sus unidades y la respuesta oficial. «Máximo tiempo de
visibilidad/contacto» se transcribe como elevación mínima 0° y Tierra sin rotar (lo dice el enunciado de C2; en 3c la
respuesta oficial usa el ángulo hasta el horizonte). El periodo oficial de C5, «1 hour 35 minutes», se pasa por el
analizador de unidades del motor («1 h 35 min») con tolerancia de 1 min (último dígito impreso).

**Tolerancia:** una unidad del último dígito impreso en la respuesta oficial.

**Discrepancias** (``xfail`` estricto, con cota en ``test_discrepancias_acotadas``):

- D3 (tb = 368.7 s): la propia hoja anota «(These answers were wrong)». El motor da 368.83 s.
- D6 (520.2 km): la respuesta marcada omite el término −g·tb²/2 de la altura de apagado (c·tb·(1 − ln R/(R − 1)) sin
  la gravedad da 520 km; con ella, 268.8 km, véase ``test_diagnostico_d6``).
- D7 (1136 km) y D8 (2900 m/s) heredan ese error (1136 = 520.2 + v²/2g; 2900 ≈ √(2·g·1136 km)).

**No soportado:** C9 (tasa de datos con 64 W a 3 GHz, antena de 1 m a 40 000 km): el enunciado no fija la ganancia de la
antena transmisora, la temperatura de ruido ni el Eb/N0 requerido; la respuesta (10 kbit/s) depende de supuestos del
curso que no están en el examen.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import statement as S


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


MU11, MU12, RE = "398600.44 km^3/s^2", "398601.3 km^3/s^2", "6378 km"

# -- enero 2011, pregunta 3 (ISS a 350 km) -------------------------------------------------------
q3_orb = lambda: P.orbita_circular(mu=MU11, altitude="350 km", body_radius=RE)  # noqa: E731
q3_vis = lambda: P.cobertura(altitude="350 km", min_elevation="0 deg", body_radius=RE, mu=MU11)  # noqa: E731
q3_ell = lambda: P.elipse_por_apsides(mu=MU11, body_radius=RE, altitude_perigee="0 km",  # noqa: E731
                                      altitude_apogee="350 km")
q3_dv = lambda: P.maniobra_en_apside(mu=MU11, body_radius=RE, altitude_1="350 km",  # noqa: E731
                                     perigee_altitude_2="0 km", apogee_altitude_2="350 km")
# -- enero 2011, pregunta 4 (cohete vertical) ----------------------------------------------------
q4 = lambda: P.ascenso_vertical(dry_mass="800 kg", burnout_speed="3 km/s", isp="300 s", g0="9.81 m/s^2",  # noqa: E731
                                g="9.81 m/s^2", burn_time="1.5 min")
# -- enero 2012, pregunta C (519 km, i = 30°) ----------------------------------------------------
c1 = lambda: P.fraccion_eclipse(body_radius=RE, mu=MU12, altitude="519 km")  # noqa: E731
c2 = lambda: P.cobertura(altitude="519 km", min_elevation="0 deg", body_radius=RE)  # noqa: E731
c3 = lambda: P.cobertura(altitude="519 km", min_elevation="20 deg", body_radius=RE)  # noqa: E731
c4 = lambda: P.distancia_minima_estacion(altitude="519 km", inclination="30 deg", latitude="35 deg",  # noqa: E731
                                         body_radius=RE)
c5 = lambda: P.orbita_circular(mu=MU12, altitude="519 km", body_radius=RE)  # noqa: E731
c6 = lambda: P.orbita_circular(mu=MU12, period="23 h 56 min", body_radius=RE)  # noqa: E731
c7 = lambda: P.hohmann_alrededor(mu=MU12, altitude_1="519 km", period_2="23 h 56 min", body_radius=RE)  # noqa: E731
c78 = lambda: P.hohmann_con_cambio_de_plano(mu=MU12, inclination_1="30 deg", inclination_2="0 deg",  # noqa: E731
                                            altitude_1="519 km", period_2="23 h 56 min", body_radius=RE)
c8 = lambda: P.maniobra_combinada(speed_1="1.630 km/s", speed_2="3.075 km/s", angle="30 deg")  # noqa: E731
# -- enero 2012, pregunta D (Marte) --------------------------------------------------------------
dm = lambda: P.ascenso_vertical(initial_mass="1000 kg", g="3.70 m/s^2", thrust_to_weight="1.5",  # noqa: E731
                                isp="300 s", g0="9.81 m/s^2", ideal_delta_v="3.5 km/s")


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


D3X = "la hoja oficial anota «These answers were wrong»: el motor da tb = 368.83 s"
D6X = "la respuesta marcada omite −g·tb²/2 en la altura de apagado (D7 y D8 heredan el error)"
CASES = [
    ("J11-3a-Vc-km/s", q3_orb, lambda x: x.v_km_s, "7.697"),
    ("J11-3b-T-s", q3_orb, lambda x: x.period_s, "5492"),
    ("J11-3c-Tvis-s", q3_vis, lambda x: x.max_pass_time_s, "566"),
    ("J11-3d-a-km", q3_ell, lambda x: x.a_km, "6553"),
    ("J11-3e-e", q3_ell, lambda x: x.e, "0.0267"),
    ("J11-3f-dV-km/s", q3_dv, lambda x: x.speed_change_km_s, "-0.10347"),
    ("J11-3g-Vesc-km/s", q3_orb, lambda x: x.v_escape_km_s, "10.885"),
    ("J11-3g-Vincr-km/s", q3_orb, lambda x: x.dv_to_escape_km_s, "3.19"),
    ("J11-4a-Mprop-kg", q4, lambda x: x.propellant_mass_kg, "2193"),
    ("J11-4b-T-kN", q4, lambda x: x.thrust_kn, "71.7"),
    ("J11-4c-a0-m/s2", q4, lambda x: x.liftoff_acceleration_m_s2, "14.15"),
    ("J11-4c-abo-m/s2", q4, lambda x: x.burnout_acceleration_m_s2, "79.82"),
    ("J11-4d-tculm-s", q4, lambda x: x.coast_time_s, "305.8"),
    ("J11-4e-Hgain-km", q4, lambda x: x.coast_height_km, "458.7"),
    ("J12-C1-eclipse-%", c1, lambda x: x.percent, "37.6"),
    ("J12-C2-contacto-%", c2, lambda x: x.max_pass_percent, "12.4"),
    ("J12-C3-contacto20-%", c3, lambda x: x.max_pass_percent, "5.4"),
    ("J12-C4-dmin-km", c4, lambda x: x.range_km, "777"),
    ("J12-C6-hGEO-km", c6, lambda x: x.altitude_km, "35785"),
    ("J12-C7-dV-km/s", c7, lambda x: x.dv1_km_s, "2.36"),
    ("J12-C8-dV-km/s", c8, lambda x: x.dv_km_s, "1.852"),
    ("J12-C7-dV1-orbitas-km/s", c78, lambda x: x.dv1_km_s, "2.36"),
    ("J12-C8-dV2-orbitas-km/s", c78, lambda x: x.dv2_km_s, "1.852"),
    ("J12-D1-F-kN", dm, lambda x: x.thrust_kn, "5.5"),
    ("J12-D2-mf-kg", dm, lambda x: x.final_mass_kg, "304.4"),
    _x(D3X, "J12-D3-tb-s", dm, lambda x: x.burn_time_s, "368.7"),
    ("J12-D4-gloss-m/s", dm, lambda x: x.gravity_loss_m_s, "1365"),
    ("J12-D5-vbo-m/s", dm, lambda x: x.burnout_speed_m_s, "2135"),
    _x(D6X, "J12-D6-hbo-km", dm, lambda x: x.burnout_height_km, "520.2"),
    _x(D6X, "J12-D7-hmax-km", dm, lambda x: x.apex_height_km, "1136"),
    _x(D6X, "J12-D8-vimp-m/s", dm, lambda x: x.impact_speed_m_s, "2900"),
]
UNSUPPORTED = ["J12-C9: tasa de datos del enlace (faltan ganancia de emisión, temperatura de ruido y Eb/N0)"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_tudelft_ae1102(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_c5_periodo():
    # Respuesta oficial «1 hour 35 minutes»: pasada por el analizador de unidades; tolerancia 1 min.
    x = c5()
    assert x.verified
    assert (x.period_s - S.parse("1 h 35 min", "time")).copy_abs() <= 60


def test_discrepancias_acotadas():
    bounds = {"J12-D3-tb-s": D("0.2"), "J12-D6-hbo-km": D("252"), "J12-D7-hmax-km": D("252"),
              "J12-D8-vimp-m/s": D("342")}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_diagnostico_d6():
    # Diagnóstico (no validación): sin el término de gravedad g·tb²/2 la altura de apagado es la marcada (520 km).
    x = dm()
    sin_gravedad = x.burnout_height_m + x.g_m_s2 * x.burn_time_s ** 2 / 2
    assert abs(sin_gravedad / 1000 - D("520.2")) < D("0.5")


def test_recuento():
    assert (len(CASES) + 1, sum(_is_param(c) for c in CASES), len(UNSUPPORTED)) == (32, 4, 1)
