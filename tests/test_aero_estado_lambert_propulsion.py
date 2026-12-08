# SPDX-License-Identifier: MIT
"""AE estado orbital, Lambert y propulsión: tests de dominio con oráculos independientes.

Cubre ``orbit_state``, ``lambert`` y las funciones de tobera, cámara, sólidos, atmósfera y
Barrowman de ``rocket``. Oráculos (ninguno usa la misma ruta que el motor):

* integración numérica RK4 en coma flotante del problema de dos cuerpos (Kepler, apagado,
  hipérbola, Lambert);
* reconstrucción del estado desde elementos en coma flotante (elementos ← estado);
* ejemplos publicados de Meeus (*Astronomical Algorithms*, ej. 7.a y 12.a/12.b) para la
  fecha juliana y el tiempo sidéreo, y valores tabulados de la US Standard Atmosphere 1976;
* identidades: vis-viva, momento angular, relación área–Mach, relación presión–Mach,
  conservación de |V∞| en el sobrevuelo, aditividad del tiempo de vuelo, homotecia de
  Barrowman, inclinación crítica de J2.

Limitaciones: RK4 y la coma flotante tienen su propio error (se fijan tolerancias relativas
de 1e-6 a 1e-9 según el caso); los valores de Meeus y de la atmósfera se transcriben con
los dígitos publicados. Nada de esto prueba corrección general (AGENTS.md, reglas 1-2).
"""

from __future__ import annotations

import ast
import decimal
import math
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import lambert as LB
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import rocket as R
from academic_core.domain.circuits.math import decimal_sin
from academic_core.domain.circuits.orbital import transfers as T

MU_E = 3.986005e14
RAD = math.pi / 180


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def d(x) -> D:
    return D(repr(float(x))) if not isinstance(x, (int, D)) else D(x)


def rel(a, b) -> float:
    return math.fabs(float(a) - float(b)) / max(math.fabs(float(b)), 1e-300)


# -- oráculo: RK4 de dos cuerpos en coma flotante ----------------------------------------------

def _acc(r, mu):
    n = math.sqrt(r[0] ** 2 + r[1] ** 2 + r[2] ** 2)
    k = -mu / n ** 3
    return [k * r[0], k * r[1], k * r[2]]


def rk4(r, v, mu, t, steps):
    h = t / steps
    r, v = list(r), list(v)
    for _ in range(steps):
        a1 = _acc(r, mu)
        r2 = [r[i] + 0.5 * h * v[i] for i in range(3)]
        v2 = [v[i] + 0.5 * h * a1[i] for i in range(3)]
        a2 = _acc(r2, mu)
        r3 = [r[i] + 0.5 * h * v2[i] for i in range(3)]
        v3 = [v[i] + 0.5 * h * a2[i] for i in range(3)]
        a3 = _acc(r3, mu)
        r4 = [r[i] + h * v3[i] for i in range(3)]
        v4 = [v[i] + h * a3[i] for i in range(3)]
        a4 = _acc(r4, mu)
        r = [r[i] + h / 6 * (v[i] + 2 * v2[i] + 2 * v3[i] + v4[i]) for i in range(3)]
        v = [v[i] + h / 6 * (a1[i] + 2 * a2[i] + 2 * a3[i] + a4[i]) for i in range(3)]
    return r, v


def perifocal_state(a, e, nu, mu):
    p = a * (1 - e * e)
    r = p / (1 + e * math.cos(nu))
    k = math.sqrt(mu / p)
    return [r * math.cos(nu), r * math.sin(nu), 0.0], [-k * math.sin(nu), k * (e + math.cos(nu)), 0.0]


# -- elipse y apagado -----------------------------------------------------------------------------

def test_ellipse_identities_float():
    rp, ra = 6.6e6, 9.1e6
    el = OS.ellipse_from_apsides(D("6.6E6"), D("9.1E6"), d(MU_E))
    a = (rp + ra) / 2
    assert rel(el.vp_m_s, math.sqrt(MU_E * (2 / rp - 1 / a))) < 1e-12
    assert rel(el.va_m_s, math.sqrt(MU_E * (2 / ra - 1 / a))) < 1e-12
    assert rel(el.vp_m_s * el.rp_m, el.va_m_s * el.ra_m) < 1e-30  # momento angular
    assert rel(el.period_s, 2 * math.pi * math.sqrt(a ** 3 / MU_E)) < 1e-12
    assert el.verified


def test_ellipse_perigee_and_elements_roundtrip():
    el = OS.ellipse_from_perigee(D("6.6E6"), D("8000"), d(MU_E))
    back = OS.ellipse_from_elements(el.a_m, el.e, d(MU_E))
    assert rel(back.rp_m, el.rp_m) < 1e-40 and rel(back.ra_m, el.ra_m) < 1e-40
    assert rel(back.vp_m_s, D(8000)) < 1e-40


@pytest.mark.parametrize("call", [
    lambda: OS.ellipse_from_apsides(D(9), D(8)),                      # apogeo < perigeo
    lambda: OS.ellipse_from_apsides(D(-1), D(8)),
    lambda: OS.ellipse_from_elements(D(7e6), D(1)),                   # e = 1
    lambda: OS.ellipse_from_elements(D(7e6), D("-0.1")),
    lambda: OS.ellipse_from_perigee(D("6.6E6"), D("11000"), d(MU_E)),  # ≥ escape
    lambda: OS.ellipse_from_perigee(D("6.6E6"), D("7000"), d(MU_E)),   # < circular: no es perigeo
    lambda: OS.burnout_orbit(D("6.6E6"), D("7900"), D(0), d(MU_E)),    # cenital 0
    lambda: OS.burnout_orbit(D("6.6E6"), D("12000"), D(1), d(MU_E)),   # escape
])
def test_ellipse_and_burnout_invalid(call):
    with pytest.raises(ControlError):
        call()


def test_burnout_circular_limit_fails_closed():
    """Regresión: el estado exactamente circular daba DivisionUndefined (0/0) en ν."""
    r = D("7.0E6")
    vc = (d(MU_E) / r).sqrt()
    with pytest.raises(ControlError) as exc:
        OS.burnout_orbit(r, vc, T.decimal_pi() / 2, d(MU_E))
    assert exc.value.status == ControlStatus.UNSUPPORTED


def test_burnout_rk4_apsides_and_true_anomaly():
    r0, v0, zen = 6.62814e6, 7900.0, 89 * RAD
    res = OS.burnout_orbit(d(r0), d(v0), d(zen), d(MU_E))
    # estado en el plano: radial hacia x, velocidad a ζ de la vertical (subiendo)
    r = [r0, 0.0, 0.0]
    v = [v0 * math.cos(zen), v0 * math.sin(zen), 0.0]
    period = float(res.ellipse.period_s)
    steps, h = 6000, period / 6000
    rmin, rmax = r0, r0
    for _ in range(steps):
        r, v = rk4(r, v, MU_E, h, 1)
        n = math.hypot(r[0], r[1])
        rmin, rmax = min(rmin, n), max(rmax, n)
    assert rel(res.ellipse.rp_m, rmin) < 1e-6
    assert rel(res.ellipse.ra_m, rmax) < 1e-6
    # ν en el apagado: ángulo entre el vector excentricidad y r (oráculo vectorial float)
    h_z = r0 * v0 * math.sin(zen)
    ex = (v0 * math.sin(zen) * h_z) / MU_E - 1.0
    ey = -(v0 * math.cos(zen) * h_z) / MU_E
    nu = -math.atan2(ey, ex) % (2 * math.pi)
    assert math.fabs(float(res.true_anomaly_rad) - nu) < 1e-12


# -- fecha juliana, tiempo sidéreo, orientación ----------------------------------------------

def test_julian_date_published_examples():
    assert OS.julian_date(2000, 1, 1, 12) == D("2451545.0")
    # Meeus ej. 7.a: 1957 octubre 4,81 → JD 2436116,31 (0,81 d = 19 h 26 min 24 s)
    assert OS.julian_date(1957, 10, 4, 19, 26, D(24)) - D("2436116.31") == 0
    # Meeus ej. 7.b ajustado a gregoriano: 1987 enero 27,0 → 2446822,5
    assert OS.julian_date(1987, 1, 27) == D("2446822.5")


def test_gmst_published_examples():
    # Meeus ej. 12.a: 1987-04-10 0h UT → 13h10m46,3668s = 197,693195°
    g = OS.gmst_deg(OS.julian_date(1987, 4, 10))
    assert (g - D("197.693195")).copy_abs() < D("5E-7")
    # Meeus ej. 12.b: 1987-04-10 19h21m00s UT → 8h34m57,0896s = 128,7378734°
    g = OS.gmst_deg(OS.julian_date(1987, 4, 10, 19, 21))
    assert (g - D("128.7378734")).copy_abs() < D("5E-7")


@pytest.mark.parametrize("args", [(2000, 13, 1), (2000, 1, 1, 24), (1500, 1, 1), (2000.0, 1, 1)])
def test_julian_date_invalid(args):
    with pytest.raises(ControlError):
        OS.julian_date(*args)


def test_launch_orientation_float_vectors():
    lat, lon, az, nu = 32 * RAD, -60 * RAD, 86 * RAD, 25.794 * RAD
    res = OS.launch_orientation(d(lat), d(lon), d(az), d(nu))
    # oráculo: normal orbital = r × dirección de vuelo (ECEF sin rotación)
    r = [math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)]
    east = [-math.sin(lon), math.cos(lon), 0.0]
    north = [-math.sin(lat) * math.cos(lon), -math.sin(lat) * math.sin(lon), math.cos(lat)]
    t = [math.sin(az) * east[i] + math.cos(az) * north[i] for i in range(3)]
    h = [r[1] * t[2] - r[2] * t[1], r[2] * t[0] - r[0] * t[2], r[0] * t[1] - r[1] * t[0]]
    inc = math.acos(h[2])
    node_lon = math.atan2(h[0], -h[1])
    assert math.fabs(float(res.inclination_rad) - inc) < 1e-12
    assert math.fabs((float(res.node_longitude_rad) - node_lon + math.pi) % (2 * math.pi) - math.pi) < 1e-12


# -- Kepler: tiempo y propagación --------------------------------------------------------------

def test_kepler_propagation_rk4():
    a, e, nu0, dt = 7.5e6, 0.1, 90 * RAD, 1200.0
    res = OS.propagate_true_anomaly(d(a), d(e), d(nu0), d(dt), d(MU_E))
    r, v = perifocal_state(a, e, nu0, MU_E)
    r, v = rk4(r, v, MU_E, dt, 4000)
    nu = math.atan2(r[1], r[0]) % (2 * math.pi)
    assert math.fabs(float(res.true_rad) - nu) < 1e-9


def test_kepler_roundtrip_circular_and_additivity():
    a, e, mu = D("7.5E6"), D("0.2"), d(MU_E)
    t = OS.time_between_true_anomalies(a, e, D("0.3"), D("2.5"), mu)
    back = OS.propagate_true_anomaly(a, e, D("0.3"), t.dt_s, mu)
    assert (back.true_rad - D("2.5")).copy_abs() < D("1E-35")
    t1 = OS.time_between_true_anomalies(a, e, D("0.3"), D("1.1"), mu).dt_s
    t2 = OS.time_between_true_anomalies(a, e, D("1.1"), D("2.5"), mu).dt_s
    assert (t1 + t2 - t.dt_s).copy_abs() < D("1E-30")
    circ = OS.time_between_true_anomalies(a, D(0), D(0), D(1), mu)
    assert rel(circ.dt_s, 1 / math.sqrt(MU_E / 7.5e6 ** 3)) < 1e-12


def test_true_anomaly_series_is_low_accuracy_only():
    m = D("2.53755")
    exact = OS.propagate_true_anomaly(D("7.5E6"), D("0.1"), D(0), D(0), d(MU_E))
    assert exact.true_rad == 0
    s = OS.true_anomaly_series(m, D("0.1"))
    # serie: error O(e³) — cerca de la exacta, pero no igual
    assert D("1E-6") < (s - D("2.640344")).copy_abs() < D("1E-2")


@pytest.mark.parametrize("e", ["1", "1.5", "-0.1"])
def test_kepler_rejects_non_ellipse(e):
    with pytest.raises(ControlError):
        OS.time_between_true_anomalies(D("7.5E6"), D(e), D(0), D(1), d(MU_E))


def test_state_at_true_anomaly_identities():
    a, e, nu = 7.5e6, 0.1, 225 * RAD
    st = OS.state_at_true_anomaly(d(a), d(e), d(nu), d(MU_E))
    r, v = perifocal_state(a, e, nu, MU_E)
    assert rel(st.r_m, math.hypot(r[0], r[1])) < 1e-12
    assert rel(st.v_m_s, math.hypot(v[0], v[1])) < 1e-12
    gamma = math.asin((r[0] * v[0] + r[1] * v[1]) / (math.hypot(*r[:2]) * math.hypot(*v[:2])))
    assert math.fabs(float(st.flight_path_angle_rad) - gamma) < 1e-12


# -- hipérbola ----------------------------------------------------------------------------------

MU_MARS = 4.282831e13


def test_hyperbola_from_state_float_energy():
    r, v, phi = 1e8, 5140.0, -85.3 * RAD
    hy = OS.hyperbola_from_state(d(r), d(v), d(phi), d(MU_MARS))
    eps = v * v / 2 - MU_MARS / r
    h = r * v * math.cos(phi)
    assert rel(hy.a_m, -MU_MARS / (2 * eps)) < 1e-12
    assert rel(hy.e, math.sqrt(1 + 2 * eps * h * h / MU_MARS ** 2)) < 1e-12
    assert rel(hy.impact_parameter_m, h / math.sqrt(2 * eps)) < 1e-12  # b = h / V∞
    assert rel(hy.periapsis_m, float(hy.a_m) * (1 - float(hy.e))) < 1e-12
    assert float(hy.true_anomaly_rad) < 0  # se acerca (φ < 0)


def test_hyperbolic_time_rk4_and_additivity():
    a, e = -3.6e7, 1.1823
    res = OS.hyperbolic_time(d(a), d(e), d(15 * RAD), d(120 * RAD), d(MU_E))
    r, v = perifocal_state(a, e, 15 * RAD, MU_E)
    r, v = rk4(r, v, MU_E, float(res.dt_s), 20000)
    nu = math.atan2(r[1], r[0])
    assert math.fabs(nu - 120 * RAD) < 1e-8
    t1 = OS.hyperbolic_time(d(a), d(e), d(15 * RAD), d(60 * RAD), d(MU_E)).dt_s
    t2 = OS.hyperbolic_time(d(a), d(e), d(60 * RAD), d(120 * RAD), d(MU_E)).dt_s
    assert (t1 + t2 - res.dt_s).copy_abs() < D("1E-25")


def test_hyperbola_rejects_bound_state_and_out_of_asymptote():
    with pytest.raises(ControlError):
        OS.hyperbola_from_state(D("1E8"), D("100"), D(0), d(MU_MARS))
    with pytest.raises(ControlError):  # |ν| más allá de la asíntota
        OS.hyperbolic_time(D("-3.6E7"), D("1.1823"), D(0), D("2.8"), d(MU_E))


# -- nodos, J2, lunisolares, arrastre -------------------------------------------------------------

def test_intersection_nodes_on_both_planes_and_antipodal():
    i1, o1, i2, o2 = 30 * RAD, 75 * RAD, 32 * RAD, 80 * RAD
    res = OS.intersection_nodes(d(i1), d(o1), d(i2), d(o2))

    def n(i, o):
        return [math.sin(o) * math.sin(i), -math.cos(o) * math.sin(i), math.cos(i)]

    for lat, lon in ((res.latitude_1_rad, res.longitude_1_rad), (res.latitude_2_rad, res.longitude_2_rad)):
        p = [math.cos(float(lat)) * math.cos(float(lon)), math.cos(float(lat)) * math.sin(float(lon)),
             math.sin(float(lat))]
        for nn in (n(i1, o1), n(i2, o2)):
            assert math.fabs(sum(p[k] * nn[k] for k in range(3))) < 1e-12
    assert (res.latitude_1_rad + res.latitude_2_rad).copy_abs() < D("1E-40")


def test_intersection_nodes_coplanar_rejected():
    with pytest.raises(ControlError):
        OS.intersection_nodes(D("0.5"), D("1"), D("0.5"), D("1"))


def test_j2_polar_and_critical_inclination():
    a, e, mu, re, j2 = d(7.5e6), D("0.1"), d(MU_E), D("6378140"), D("0.00108263")
    polar = OS.j2_rates(a, e, T.decimal_pi() / 2, mu, re, j2)
    assert polar.raan_rate_deg_day.copy_abs() < D("1E-40")
    crit = T.asin((D(4) / D(5)).sqrt())  # sin² i = 4/5
    assert OS.j2_rates(a, e, crit, mu, re, j2).perigee_rate_deg_day.copy_abs() < D("1E-40")
    # Vallado: dΩ/dt = -1,5 n J2 (R/p)² cos i
    i = 28.5 * RAD
    n = math.sqrt(MU_E / 7.5e6 ** 3)
    p = 7.5e6 * (1 - 0.01)
    om = -1.5 * n * 0.00108263 * (6378140 / p) ** 2 * math.cos(i) * 86400 / RAD
    assert rel(OS.j2_rates(a, e, d(i), mu, re, j2).raan_rate_deg_day, om) < 1e-12


def test_lunisolar_polar_and_sign():
    res = OS.lunisolar_rates(T.decimal_pi() / 2, D(5556))
    assert res.raan_moon_deg_day.copy_abs() < D("1E-40")
    assert res.perigee_moon_deg_day < 0  # 4 - 5 sin² i < 0 en órbita polar
    assert OS.lunisolar_rates(D(0), D(5556)).perigee_moon_deg_day > 0
    crit = T.asin((D(4) / D(5)).sqrt())
    assert OS.lunisolar_rates(crit, D(5556)).perigee_sun_deg_day.copy_abs() < D("1E-40")
    with pytest.raises(ControlError):
        OS.lunisolar_rates(D("0.5"), D(0))


def test_drag_decay_scaling_and_lifetime():
    base = dict(a_m=D(6778140), mu_m3_s2=d(MU_E), area_m2=D(8), mass_kg=D(1000), cd=D("2.67"),
                density_kg_m3=D("2.62E-12"), scale_height_m=D(58200))
    r1 = OS.drag_decay(**base)
    r2 = OS.drag_decay(**{**base, "density_kg_m3": D("5.24E-12")})
    assert rel(r2.da_per_rev_m, 2 * float(r1.da_per_rev_m)) < 1e-40
    assert rel(r1.lifetime_rev, -58200 / float(r1.da_per_rev_m)) < 1e-12
    assert r1.da_per_rev_m < 0 < r1.dv_per_rev_m_s and r1.dp_per_rev_s < 0
    # float: Δa por vuelta = -2π C_D A ρ a² / m
    assert rel(r1.da_per_rev_m, -2 * math.pi * 2.67 * 8 * 2.62e-12 * 6778140 ** 2 / 1000) < 1e-12


# -- Lambert y vectores --------------------------------------------------------------------------

MU_SUN = 1.327124e20
AU = 149.597870e9


def test_lambert_rk4_reaches_target():
    r1 = (D("0.473265") * d(AU), D("-0.899215") * d(AU), D(0))
    r2 = (D("0.066842") * d(AU), D("1.561256") * d(AU), D("0.030948") * d(AU))
    tof = D(207 * 86400)
    sol = LB.lambert_p_iteration(r1, r2, tof, d(MU_SUN))
    assert sol.verified
    r, _ = rk4([float(x) for x in r1], [float(x) for x in sol.v1_vec], MU_SUN, float(tof), 20000)
    for k in range(3):
        assert math.fabs(r[k] - float(r2[k])) / float(LB.norm(r2)) < 1e-9


def test_lambert_hohmann_limit_is_rejected_and_bad_inputs():
    with pytest.raises(ControlError):  # Δν = 180°: plano indefinido
        LB.lambert_p_iteration((D(1e11), D(0), D(0)), (D(-2e11), D(0), D(0)), D(1e7), d(MU_SUN))
    with pytest.raises(ControlError):
        LB.lambert_p_iteration((D(1e11), D(0), D(0)), (D(1e11), D(1), D(0)), D(-1), d(MU_SUN))
    with pytest.raises(ControlError):
        LB.lambert_p_iteration((D(1e11), D(0)), (D(1e11), D(1), D(0)), D(1e7), d(MU_SUN))


def _state_from_elements(a, e, i, raan, w, nu, mu):
    rp, vp = perifocal_state(a, e, nu, mu)
    cO, sO, ci, si, cw, sw = math.cos(raan), math.sin(raan), math.cos(i), math.sin(i), math.cos(w), math.sin(w)
    m = [[cO * cw - sO * sw * ci, -cO * sw - sO * cw * ci, sO * si],
         [sO * cw + cO * sw * ci, -sO * sw + cO * cw * ci, -cO * si],
         [sw * si, cw * si, ci]]

    def rot(x):
        return [sum(m[r][c] * x[c] for c in range(3)) for r in range(3)]
    return rot(rp), rot(vp)


@pytest.mark.parametrize("els", [
    (1.98e11, 0.23, 2.25, 297.76, 359.77 - 360 + 40, 30.0),
    (7.5e6, 0.1, 51.6, 10.0, 200.0, 300.0),
    (2.6e7, 0.7, 63.4, 250.0, 270.0, 150.0),
])
def test_elements_from_state_roundtrip(els):
    a, e, i, raan, w, nu = els
    mu = MU_SUN if a > 1e9 else MU_E
    r, v = _state_from_elements(a, e, i * RAD, raan * RAD, w * RAD, nu * RAD, mu)
    res = LB.elements_from_state(tuple(d(x) for x in r), tuple(d(x) for x in v), d(mu))
    assert rel(res.a_m, a) < 1e-9 and math.fabs(float(res.e) - e) < 1e-9
    for got, want in ((res.inclination_deg, i), (res.raan_deg, raan), (res.arg_perigee_deg, w % 360),
                      (res.true_anomaly_deg, nu)):
        assert math.fabs((float(got) - want + 180) % 360 - 180) < 1e-7
    assert res.verified


def test_elements_from_state_rejects_degenerate():
    with pytest.raises(ControlError):  # radial: h = 0
        LB.elements_from_state((D(7e6), D(0), D(0)), (D(1000), D(0), D(0)), d(MU_E))


def test_hyperbolic_departure_energy():
    res = LB.hyperbolic_departure((D(30000), D(15000), D(1000)), (D(26000), D(14000), D(0)),
                                  (D(1e11), D(-1e11), D(0)), d(MU_E), D(6578140))
    vinf = math.sqrt(4000 ** 2 + 1000 ** 2 + 1000 ** 2)
    assert rel(res.v_inf_m_s, vinf) < 1e-12
    assert rel(res.v_injection_m_s, math.sqrt(vinf ** 2 + 2 * MU_E / 6578140)) < 1e-12
    assert rel(res.dv_m_s, float(res.v_injection_m_s) - math.sqrt(MU_E / 6578140)) < 1e-12


def test_miss_distance_approach_identities():
    res = LB.miss_distance_approach((D(-21147), D("3994.5"), D("-663.3")),
                                    (D("-23307.8"), D("3112.0"), D("41.8")),
                                    (D(1e10), D("2.3E11"), D(4e9)), D("1.85E7"), d(MU_MARS))
    assert rel(res.a_m, -MU_MARS / float(res.v_inf_m_s) ** 2) < 1e-12
    assert rel(res.e, math.sqrt(1 + float(res.impact_parameter_m) ** 2 / float(res.a_m) ** 2)) < 1e-12
    assert rel(res.impact_parameter_m, 1.85e7 * math.sin(float(res.theta_rad))) < 1e-12


@pytest.mark.parametrize("miss", ["-2.5E9", "2.5E9"])
def test_planar_flyby_conserves_vinf_and_turning(miss):
    vp, gp, vs, gs = 12740.0, 2.4 * RAD, 9470.0, 39.2 * RAD
    res = LB.planar_flyby(d(vp), d(gp), d(vs), d(gs), D(miss), D("1.26686E17"))
    vin = (vs * math.cos(gs) - vp * math.cos(gp), vs * math.sin(gs) - vp * math.sin(gp))
    vout = (float(res.v_out_vec[0]) - vp * math.cos(gp), float(res.v_out_vec[1]) - vp * math.sin(gp))
    assert rel(math.hypot(*vout), math.hypot(*vin)) < 1e-12
    turn = math.atan2(vin[0] * vout[1] - vin[1] * vout[0], vin[0] * vout[0] + vin[1] * vout[1])
    assert math.fabs(turn - float(res.turning_angle_rad)) < 1e-12
    assert math.fabs(math.sin(math.fabs(turn) / 2) - 1 / float(res.e)) < 1e-12
    assert (turn < 0) == (D(miss) < 0)  # signo de δ = signo de d


# -- propulsión ----------------------------------------------------------------------------------

def test_exhaust_velocity_limits():
    args = (D("1.221"), D("21.40"), D(3470), D(5066250))
    vmax = R.exhaust_velocity(*args, D("1E-30")).ve_m_s
    k, M, Tc = 1.221, 21.40, 3470.0
    full = math.sqrt(2 * k / (k - 1) * 8314.46261815324 * Tc / M)
    assert rel(vmax, full * math.sqrt(1 - (1e-30 / 5066250) ** ((k - 1) / k))) < 1e-12
    assert vmax < full
    assert R.exhaust_velocity(*args, D(101325)).ve_m_s < vmax
    with pytest.raises(ControlError):
        R.exhaust_velocity(*args, D(5066250))  # Pe = Pc: sin expansión
    with pytest.raises(ControlError):
        R.exhaust_velocity(D(1), *args[1:], D(101325))  # k = 1


def test_throat_and_exit_isentropic_float():
    k, pc, pa = 1.221, 5066250.0, 79501.8
    th = R.throat_conditions(d(pc), D(3470), d(k), D("21.40"), D(500))
    assert rel(th.throat_pressure_pa, pc * (2 / (k + 1)) ** (k / (k - 1))) < 1e-12
    assert rel(th.throat_temperature_k, 3470 * 2 / (k + 1)) < 1e-12
    ex = R.nozzle_exit(d(pc), d(pa), d(k), th.throat_area_m2)
    m = float(ex.exit_mach)
    # relación presión–Mach y área–Mach (oráculos independientes de la ruta del motor)
    assert rel(pc / pa, (1 + (k - 1) / 2 * m * m) ** (k / (k - 1))) < 1e-12
    ratio = (1 / m) * ((2 / (k + 1)) * (1 + (k - 1) / 2 * m * m)) ** ((k + 1) / (2 * (k - 1)))
    assert rel(ex.area_ratio, ratio) < 1e-12
    with pytest.raises(ControlError):
        R.nozzle_exit(d(pa), d(pc), d(k), th.throat_area_m2)  # Pa > Pc


def test_combustion_chamber_volume_float():
    at, lstar, th, lc = 0.1756, 1.10, 20 * RAD, 0.66
    res = R.combustion_chamber(d(at), d(lstar), d(th), d(lc))
    dt, dc = float(res.throat_diameter_m), float(res.chamber_diameter_m)
    cone_len = (dc - dt) / (2 * math.tan(th))
    vol = math.pi / 4 * dc ** 2 * lc + math.pi / 12 * cone_len * (dc ** 2 + dc * dt + dt ** 2)
    assert rel(vol, at * lstar) < 1e-12
    assert rel(dt, math.sqrt(4 * at / math.pi)) < 1e-12


def test_solid_burn_and_mixture():
    sb = R.solid_burn(D("0.1"), D("0.3"), D(5000000), D(1700), D(10), D(1))
    assert rel(sb.burn_rate_mm_s, 0.1 * 5e6 ** 0.3) < 1e-12
    assert rel(sb.mass_flow_kg_s, 1700 * math.pi * 10 * float(sb.burn_rate_mm_s) / 1000) < 1e-12
    assert R.mixture_density((D(1),), (D(1950),)).density_kg_m3 == D(1950)
    with pytest.raises(ControlError):
        R.mixture_density((D("0.5"), D("0.4")), (D(1000), D(2000)))  # no suman 1
    with pytest.raises(ControlError):
        R.mixture_density((D(1),), (D(1), D(2)))


# US Standard Atmosphere 1976 (valores tabulados en las cotas geopotenciales de las capas)
_US76 = [(0, 288.15, 101325.0), (11000, 216.65, 22632.06), (20000, 216.65, 5474.889),
         (32000, 228.65, 868.0187), (47000, 270.65, 110.9063), (51000, 270.65, 66.93887),
         (71000, 214.65, 3.956420)]


@pytest.mark.parametrize("h_geop,temp,press", _US76)
def test_standard_atmosphere_tabulated(h_geop, temp, press):
    r0 = 6356766.0
    z = h_geop * r0 / (r0 - h_geop)  # cota geométrica de la cota geopotencial tabulada
    res = R.standard_atmosphere(d(z))
    assert rel(res.temperature_k, temp) < 1e-9
    assert rel(res.pressure_pa, press) < 2e-6
    assert res.verified


def test_standard_atmosphere_sea_level_density_and_range():
    assert math.fabs(float(R.standard_atmosphere(D(0)).density_kg_m3) - 1.225) < 5e-4
    for z in ("-1", "86001"):
        with pytest.raises(ControlError):
            R.standard_atmosphere(D(z))


def _bm(scale=D(1), nose="ojival", fins=3):
    vals = [D(x) * scale / 1000 for x in (400, 200, 200, 160, 120, 900, 240, 120, 240, 247, 80,
                                          120, 1760)]
    return R.barrowman(nose, *vals, fins)


def test_barrowman_scaling_and_nose_only():
    base, big = _bm(), _bm(D(3))
    assert rel(big.x_cp_m, 3 * float(base.x_cp_m)) < 1e-40
    assert big.cn_total == base.cn_total  # coeficientes adimensionales
    assert base.cn_nose == 2
    assert rel(base.x_nose_m, 0.466 * 0.4) < 1e-40
    with pytest.raises(ControlError):
        _bm(nose="esférica")
    with pytest.raises(ControlError):
        _bm(fins=5)



def test_barrowman_transicion_forma_original():
    """X_T con 1/(1+q) frente a la forma impresa de Barrowman (1-q)/(1-q²), en float, para q ≠ 1."""
    for df, dr in ((120, 200), (200, 120), (199, 200), (50, 300)):
        vals = [D(x) / 1000 for x in (400, 200, df, dr, 120, 900, 240, 120, 240, 247, 80, 120, 1760)]
        r = R.barrowman("ojival", *vals, 4)
        q = df / dr
        ref = 0.9 + 0.12 / 3 * (1 + (1 - q) / (1 - q * q))
        assert abs(float(r.x_transition_m) - ref) < 1e-12
        assert abs(float(r.cn_transition) - 2 * ((dr / 200) ** 2 - (df / 200) ** 2)) < 1e-12


def test_barrowman_sin_transicion_y_pulgadas():
    """q = 1 ya no divide por cero: C_N,T = 0 y el CP no depende de X_P; 1 in = 0,0254 m exacto."""
    from academic_core.domain.circuits.orbital import statement as S
    assert S.parse("1 in", "length", label="x") == D("0.0254")
    assert S.parse("1 ft", "length", label="x") == D("0.3048")
    a = R.barrowman("cónica", *[D(x) / 1000 for x in (400, 200, 200, 200, 0, 0, 240, 120, 240, 247, 80, 120, 1760)], 3)
    b = R.barrowman("cónica", *[D(x) / 1000 for x in (400, 200, 200, 200, 0, 700, 240, 120, 240, 247, 80, 120, 1760)], 3)
    assert a.cn_transition == 0 and a.x_cp_m == b.x_cp_m and a.verified
    assert a.fin_interference * a.cn_fins_isolated == a.cn_fins


def test_acimut_lanzamiento_dominio():
    """Ida y vuelta con el problema directo, hemisferio sur, i = |φ| (un solo acimut, 90°) y rechazos."""
    from academic_core.domain.circuits.orbital import problems as P
    for inc, lat in (("51.6 deg", "45.6 deg"), ("28.5 deg", "-28.4 deg"), ("80 deg", "0 deg")):
        r = P.acimut_lanzamiento(inclination=inc, latitude=lat)
        assert r.verified and r.local_sidereal_deg is None
        b1, b2 = r.azimuths_deg
        assert abs(b1 + b2 - 180) < D("1E-40") and 0 < b1 <= 90
        for b in (b1, b2):
            o = P.orientacion_lanzamiento(mu="398600.4418 km^3/s^2", speed="7.8 km/s", zenith_angle="90 deg",
                                          latitude=lat, longitude="0 deg", azimuth=f"{b} deg", r="6678 km")
            assert abs(o.inclination_deg - D(inc.split()[0])) < D("1E-30")
    edge = P.acimut_lanzamiento(inclination="30 deg", latitude="30 deg")
    assert abs(edge.azimuths_deg[0] - 90) < D("1E-20")
    th = P.acimut_lanzamiento(inclination="23.5 deg", latitude="5.2 deg", raan="350 deg").local_sidereal_deg
    assert 0 <= th[0] < 360 and abs(th[0] - D("2.0814547912347")) < D("1E-12")
    for inc, lat, st in (("20 deg", "28.5 deg", ControlStatus.INVALID), ("100 deg", "10 deg", ControlStatus.UNSUPPORTED),
                         ("0 deg", "0 deg", ControlStatus.UNSUPPORTED), ("30 deg", "90 deg", ControlStatus.INVALID)):
        with pytest.raises(ControlError) as e:
            P.acimut_lanzamiento(inclination=inc, latitude=lat)
        assert e.value.status is st

# -- entradas de enunciado ---------------------------------------------------------------------

def test_statement_entries_reject_bad_text():
    with pytest.raises(ControlError):
        P.orientacion_lanzamiento(mu="3.986E14 m^3/s^2", body_radius="6378 km", altitude="250 km",
                                  speed="7900 m/s", zenith_angle="89 deg", latitude="32 deg",
                                  longitude="-60 deg", azimuth="86 deg", epoch="20/10/2000")
    with pytest.raises(ControlError):
        P.condiciones_garganta(chamber_pressure="50 atm", chamber_temperature="3470 C", k="1.2",
                               molar_mass="21", mass_flow="500 kg/s")
    with pytest.raises(ControlError):
        P.velocidad_salida_tobera(k="1.2", molar_mass="21", chamber_temperature="3470 K",
                                  chamber_pressure="50 atm")  # ni Pe ni altitud
    with pytest.raises(ControlError):
        P.lambert(mu="1.3E20 m^3/s^2", r1=["1 AU", "0 AU"], r2=["0 AU", "1 AU", "0 AU"],
                  time_of_flight="100 days", au="149.597870E9 m")
    with pytest.raises(ControlError):
        P.lambert(mu="1.3E20 m^3/s^2", r1=["1 AU", "0 AU", "0 AU"], r2=["0 AU", "1 AU", "0 AU"],
                  time_of_flight="100 days")  # AU sin fijar


def test_lambert_au_properties_require_au():
    sol = P.lambert(mu="1.327124E20 m^3/s^2", r1=["1.0E11 m", "0 m", "0 m"],
                    r2=["0 m", "1.5E11 m", "0 m"], time_of_flight="150 days")
    with pytest.raises(ControlError):
        _ = sol.p_au


# -- fallo cerrado y arquitectura ---------------------------------------------------------------

def test_fail_closed_when_a_check_does_not_hold(monkeypatch):
    def broken(name, value, reference, tol=T.CHECK_REL_TOL):
        return T.Check(name, False, D(1), tol)

    def broken_abs(name, value, reference, tol):
        return T.Check(name, False, D(1), tol)

    for mod in (OS, LB, R):
        monkeypatch.setattr(mod, "compare", broken)
        if hasattr(mod, "compare_abs"):
            monkeypatch.setattr(mod, "compare_abs", broken_abs)
    calls = [
        lambda: P.elipse_por_apsides(mu="3.986E14 m^3/s^2", r_perigee="7000 km", r_apogee="9000 km"),
        lambda: P.tiempo_entre_anomalias(mu="3.986E14 m^3/s^2", a="7500 km", e="0.1",
                                         true_anomaly_0="30 deg", true_anomaly="90 deg"),
        lambda: P.estado_en_anomalia(mu="3.986E14 m^3/s^2", a="7500 km", e="0.1",
                                     true_anomaly="225 deg"),
        lambda: P.lambert(mu="1.327124E20 m^3/s^2", r1=["1.0E11 m", "0 m", "0 m"],
                          r2=["0 m", "1.5E11 m", "0 m"], time_of_flight="150 days"),
        lambda: P.condiciones_garganta(chamber_pressure="50 atm", chamber_temperature="3470 K",
                                       k="1.221", molar_mass="21.40", mass_flow="500 kg/s"),
        lambda: P.combustion_solido(coefficient="0.1", exponent="0.3", chamber_pressure="5 MPa",
                                    density="1.7 g/ml", channel_length="10 m",
                                    channel_diameter="1 m"),
    ]
    for call in calls:
        with pytest.raises(ControlError) as exc:
            call()
        assert exc.value.status == ControlStatus.INCONSISTENT


def test_orbital_modules_no_bare_abs_or_dangerous_imports():
    """Incluye la regresión del cambio a ``copy_abs`` en ``orbits.py`` y ``kepler.py``."""
    root = Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "circuits" / "orbital"
    forbidden = {"pickle", "marshal", "shelve", "subprocess", "socket", "urllib", "http",
                 "requests", "PySide6", "ctypes", "os", "threading", "pathlib", "sqlite3"}
    bad = []
    for name in ("orbit_state.py", "lambert.py", "rocket.py", "orbits.py", "kepler.py",
                 "transfers.py", "maneuvers.py", "problems.py", "statement.py", "state_vector.py",
                 "orbit_design.py", "ascent.py", "ground.py", "us76_upper.py", "astrometry.py",
                 "j2_numeric.py", "satcom_geometry.py"):
        p = root / name
        tree = ast.parse(p.read_text(encoding="utf-8"), str(p))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) \
                    and n.func.id in ("eval", "exec", "compile", "__import__", "open", "abs"):
                bad.append(f"{name}:{n.lineno}:{n.func.id}")
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else (
                [n.module or ""] if isinstance(n, ast.ImportFrom) else [])
            for m in mods:
                if m.split(".")[0] in forbidden or ".ui" in m or ".application" in m:
                    bad.append(f"{name}:{m}")
    assert bad == []


def test_copy_abs_negative_paths_still_converge():
    """Regresión del cambio a ``copy_abs`` en los criterios de parada de ``orbits._cbrt`` y
    del Newton de Kepler: Newton desde arriba da pasos negativos y debe converger igual."""
    from academic_core.domain.circuits.orbital import kepler as K
    from academic_core.domain.circuits.orbital import orbits as O
    for x in (D(27), D("1E-12"), D("4.2E22")):
        root = O._cbrt(x)
        assert (root * root * root - x).copy_abs() <= x * D("1E-38")
    for m, e in ((D("0.01"), D("0.99")), (D("6.2"), D("0.9")), (D("3.0"), D("0.5"))):
        big_e = K.eccentric_from_mean_rad(m, e, D("1E-40"), 200)
        resid = big_e - e * decimal_sin(big_e) - m
        assert resid.copy_abs() < D("1E-38")
