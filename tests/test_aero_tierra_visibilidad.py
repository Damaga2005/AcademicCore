# SPDX-License-Identifier: MIT
"""AE tierra–satélite (``ground``): Sol, sitio, huella, ángulos de observación, Doppler,
ventanas de visibilidad, cobertura y eclipses.

Evidencia:
* **Publicada** (regla 11, fuente secundaria): Meeus, *Astronomical Algorithms*, 2.ª ed.,
  ejemplo 25.a (24.a en la 1.ª): Sol aparente el 1992-10-13.0 TD. Cifras tal como las
  transcribe la documentación del paquete R ``oce`` (CRAN, ``sunDeclinationRightAscension``):
  δ = −7,78507°, α = −161,61919°. No se ha consultado el libro.
* **Oráculos independientes** (float, escritos aquí): ángulos de observación por una matriz
  ENU, cobertura y sombra por barrido numérico, ventanas por una órbita circular analítica,
  ida y vuelta geodésica, diferencias finitas para ρ̇.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import ground as G
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P


def _disk_overlap_oracle(a, b, c, n=1500):
    """Fracción visible del disco solar (radio a) tapado por el disco (radio b) a distancia c:
    integración por bandas en float, sin la fórmula de los dos círculos."""
    vis = 0.0
    tot = 0.0
    for i in range(n):
        x = -a + (i + 0.5) * 2 * a / n
        half = math.sqrt(max(0.0, a * a - x * x))
        tot += 2 * half
        # intervalo y ocultado por el círculo del cuerpo centrado en (c, 0)
        dx = x - c
        if b * b > dx * dx:
            hb = math.sqrt(b * b - dx * dx)
            lo, hi = max(-half, -hb), min(half, hb)
            vis += 2 * half - max(0.0, hi - lo)
        else:
            vis += 2 * half
    return vis / tot


def test_conical_shadow_regions_and_penumbra_against_strip_integration():
    re_, au = D("6378137"), D("149597870700")
    sun = (au, D(0), D(0))
    r_orbit = D("7000000")
    seen = set()
    # Satélite en el plano de la eclíptica, del lado nocturno, a distintas alturas sobre el eje.
    # La penumbra ocupa una franja de ~27 km alrededor de y ≈ 6 378 km a esta altura.
    for y_km in ("0", "3000", "6300", "6360", "6367", "6372", "6378", "6384", "6389", "6400",
                 "6500", "6900"):
        y = D(y_km) * 1000
        x = -(r_orbit * r_orbit - y * y).sqrt()
        res = G.conical_shadow((x, y, D(0)), sun, re_)
        assert res.verified, y_km
        seen.add(res.region)
        oracle = _disk_overlap_oracle(float(res.sun_angular_radius_rad),
                                      float(res.body_angular_radius_rad), float(res.separation_rad))
        assert abs(float(res.illuminated_fraction) - oracle) < 2e-4, (y_km, res.region)
    assert {"umbra", "penumbra", "sol"} <= seen
    # Lado diurno: sol pleno; muy lejos (más allá del vértice de la umbra): anular.
    assert G.conical_shadow((D("7000000"), D(0), D(0)), sun, re_).region == "sol"
    far = G.conical_shadow((D("-3000000000"), D(0), D(0)), sun, re_)
    assert far.region == "anular" and far.verified
    a, b = float(far.sun_angular_radius_rad), float(far.body_angular_radius_rad)
    assert abs(float(far.illuminated_fraction) - (1 - b * b / (a * a))) < 1e-12
    # Coherencia con la sombra cilíndrica en el eje: umbra.
    assert G.eclipse_state((-r_orbit, D(0), D(0)), (D(1), D(0), D(0)), re_)
    with pytest.raises(ControlError):
        G.conical_shadow((D(1000), D(0), D(0)), sun, re_)


A_WGS, F_WGS = D("6378137"), D(1) / D("298.257223563")
MU = D("3.986004418E14")


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def rad(x):
    return D(repr(math.radians(x)))


# -- Sol: caso publicado ------------------------------------------------------------------------

MEEUS_JDE = "2448908.5"  # 1992 octubre 13,0 TD


def test_official_meeus_25a_declination():
    res = P.posicion_sol(jde=MEEUS_JDE)
    assert (res.declination_deg - D("-7.78507")).copy_abs() <= D("0.00001")


@pytest.mark.xfail(strict=True, reason="α del motor −161,619175° frente a −161,61919° transcrito por oce "
                                       "(1,5E-5°); ver catálogo")
def test_official_meeus_25a_right_ascension():
    res = P.posicion_sol(jde=MEEUS_JDE)
    assert (res.right_ascension_signed_deg - D("-161.61919")).copy_abs() <= D("0.00001")


def test_sun_properties():
    s = G.sun_position(D(MEEUS_JDE))
    assert s.verified and 0.98 < float(s.distance_au) < 1.02
    # equinoccio de marzo de 2000 (20 mar, 07:35 UT aprox.): δ ≈ 0 y α ≈ 0 a la precisión del método
    eq = G.sun_position(OS.julian_date(2000, 3, 20, 7, 35))
    assert math.fabs(float(eq.declination_deg)) < 0.02
    assert min(float(eq.right_ascension_deg), 360 - float(eq.right_ascension_deg)) < 0.05
    # solsticio de junio: δ ≈ ε
    sol = G.sun_position(OS.julian_date(2000, 6, 21, 1, 48))
    assert float(sol.declination_deg) == pytest.approx(float(sol.obliquity_deg), abs=0.01)


# -- sitio y geodesia ---------------------------------------------------------------------------

def test_site_position_reference_points():
    eq = G.site_position(D(0), D(0), D(0), A_WGS, F_WGS)
    assert eq.ecef == (A_WGS, D(0), D(0))
    pole = G.site_position(G.decimal_pi() / 2, D(0), D(0), A_WGS, F_WGS)
    assert float(pole.ecef[2]) == pytest.approx(float(A_WGS * (1 - F_WGS)), rel=1e-15)
    sph = G.site_position(rad(40), rad(-3.7), D(650), A_WGS, D(0))
    r = 6378137 + 650
    assert float(sph.ecef[2]) == pytest.approx(r * math.sin(math.radians(40)), rel=1e-14)


@pytest.mark.parametrize("lat, lon, h", [(40.4, -3.7, 650), (-33.9, 151.2, 50), (89.9, 10, 0),
                                         (0, 180, 400000), (-60, -70, 35786000)])
def test_geodetic_roundtrip(lat, lon, h):
    site = G.site_position(rad(lat), rad(lon), D(h), A_WGS, F_WGS)
    g = G.geodetic_from_ecef(site.ecef, A_WGS, F_WGS)
    assert g.verified
    assert float(g.latitude_deg) == pytest.approx(lat, abs=1e-12)
    assert math.remainder(float(g.longitude_deg) - lon, 360) == pytest.approx(0, abs=1e-12)
    assert float(g.height_m) == pytest.approx(h, abs=1e-6)


def test_ground_track_rotates_by_gmst():
    jd = OS.julian_date(1987, 4, 10)  # GMST = 197,693195° (Meeus 12.a)
    g = G.ground_track((D(7000000), D(0), D(0)), jd, A_WGS, F_WGS)
    assert math.remainder(float(g.longitude_deg) + 197.693195, 360) == pytest.approx(0, abs=1e-5)
    assert float(g.latitude_deg) == pytest.approx(0, abs=1e-20)
    north = G.ground_track((D(0), D(0), D(7000000)), jd, A_WGS, F_WGS)
    assert float(north.latitude_deg) == pytest.approx(90, abs=1e-12)


# -- ángulos de observación -------------------------------------------------------------------

def enu_oracle(r_ecef, lat, lon, h):
    """Float: estación esférica/elipsoidal y matriz ENU (otra forma de escribirlo)."""
    a, f = 6378137.0, 1 / 298.257223563
    e2 = 2 * f - f * f
    n = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    s = [(n + h) * math.cos(lat) * math.cos(lon), (n + h) * math.cos(lat) * math.sin(lon),
         (n * (1 - e2) + h) * math.sin(lat)]
    d = [r_ecef[i] - s[i] for i in range(3)]
    e = -math.sin(lon) * d[0] + math.cos(lon) * d[1]
    nn = (-math.sin(lat) * math.cos(lon) * d[0] - math.sin(lat) * math.sin(lon) * d[1]
          + math.cos(lat) * d[2])
    u = math.cos(lat) * math.cos(lon) * d[0] + math.cos(lat) * math.sin(lon) * d[1] + math.sin(lat) * d[2]
    rng = math.sqrt(e * e + nn * nn + u * u)
    return rng, math.degrees(math.atan2(e, nn)) % 360, math.degrees(math.asin(u / rng))


def test_look_angles_against_enu_oracle():
    jd = OS.julian_date(2026, 12, 7, 12)
    theta = math.radians(float(OS.gmst_deg(jd)))
    site = G.site_position(rad(40.4), rad(-3.7), D(650), A_WGS, F_WGS)
    for r_eci in ((D(4000000), D(-3000000), D(5500000)), (D(-2000000), D(6500000), D(1000000)),
                  (D(20000000), D(10000000), D(-5000000))):
        la = G.look_angles(r_eci, jd, site)
        assert la.verified
        x, y, z = (float(v) for v in r_eci)
        r_e = [math.cos(theta) * x + math.sin(theta) * y, -math.sin(theta) * x + math.cos(theta) * y, z]
        rng, az, el = enu_oracle(r_e, math.radians(40.4), math.radians(-3.7), 650.0)
        assert float(la.range_m) == pytest.approx(rng, rel=1e-12)
        assert float(la.elevation_deg) == pytest.approx(el, abs=1e-9)
        assert math.remainder(float(la.azimuth_deg) - az, 360) == pytest.approx(0, abs=1e-9)


def test_look_angles_zenith_and_cardinal_points():
    jd = OS.julian_date(1987, 4, 10)
    theta = math.radians(float(OS.gmst_deg(jd)))
    site = G.site_position(D(0), D(0), D(0), A_WGS, D(0))
    # satélite justo encima: elevación 90°, alcance = altura
    over = (D(repr(7000000 * math.cos(theta))), D(repr(7000000 * math.sin(theta))), D(0))
    la = G.look_angles(over, jd, site)
    assert float(la.elevation_deg) == pytest.approx(90, abs=1e-6)
    assert float(la.range_m) == pytest.approx(7000000 - 6378137, rel=1e-12)
    # al norte (z > 0, sobre el meridiano): acimut 0
    north = (D(repr(6378137 * math.cos(theta))), D(repr(6378137 * math.sin(theta))), D(1000000))
    assert math.remainder(float(G.look_angles(north, jd, site).azimuth_deg), 360) == pytest.approx(0, abs=1e-9)


def test_range_rate_matches_finite_difference_and_doppler():
    from academic_core.domain.circuits.orbital import state_vector as SV
    site = G.site_position(rad(40.4), rad(-3.7), D(650), A_WGS, F_WGS)
    w = D("7.2921150E-5")
    jd0 = OS.julian_date(2026, 12, 7, 12)
    sv = SV.state_from_elements(MU, D("0.001"), rad(51.6), rad(30), rad(0), rad(10), a_m=D(6778000))
    la = G.look_angles(sv.r_vec, jd0, site, sv.v_vec, w)
    dt = D("0.01")
    ahead = SV.propagate_state(sv.r_vec, sv.v_vec, dt, MU)
    behind = SV.propagate_state(sv.r_vec, sv.v_vec, -dt, MU)
    r1 = G.look_angles(ahead.r_vec, jd0 + dt / 86400, site).range_m
    r0 = G.look_angles(behind.r_vec, jd0 - dt / 86400, site).range_m
    # la diferencia finita usa el GMST (velocidad de giro implícita 360,9856°/día), la ρ̇ usa ω
    assert float(la.range_rate_m_s) == pytest.approx(float((r1 - r0) / (2 * dt)), abs=2e-3)
    df = G.doppler_shift(D("2.2E9"), la.range_rate_m_s)
    assert (df < 0) == (la.range_rate_m_s > 0)
    assert float(df) == pytest.approx(-2.2e9 * float(la.range_rate_m_s) / 299792458, rel=1e-14)


# -- ventanas de visibilidad ------------------------------------------------------------------

def test_visibility_windows_against_analytic_circular_orbit():
    from academic_core.domain.circuits.orbital import state_vector as SV
    a, inc = 7000000.0, math.radians(60)
    jd0 = OS.julian_date(2026, 12, 7, 0)
    sv = SV.state_from_elements(MU, D(0), D(repr(inc)), D(0), None, None, a_m=D(repr(a)), arg_latitude_rad=D(0))
    site = G.site_position(rad(45), rad(20), D(0), A_WGS, F_WGS)
    mask = 10.0
    vis = G.visibility_windows(sv.r_vec, sv.v_vec, jd0, site, D(43200), D(60), rad(mask), MU)
    assert vis.verified
    # oráculo: órbita circular analítica y barrido fino en float (0,5 s)
    n = math.sqrt(float(MU) / a ** 3)
    th0 = math.radians(float(OS.gmst_deg(jd0)))
    w_e = math.radians(360.98564736629) / 86400

    def elev(t):
        u = n * t
        x, y, z = a * math.cos(u), a * math.sin(u) * math.cos(inc), a * math.sin(u) * math.sin(inc)
        th = th0 + w_e * t
        r_e = [math.cos(th) * x + math.sin(th) * y, -math.sin(th) * x + math.cos(th) * y, z]
        return enu_oracle(r_e, math.radians(45), math.radians(20), 0.0)[2] - mask

    events, prev, t = [], elev(0.0), 0.0
    while t < 43200:
        t2 = t + 0.5
        cur = elev(t2)
        if (prev >= 0) != (cur >= 0):
            events.append(t + 0.5 * prev / (prev - cur))
        prev, t = cur, t2
    engine = [x for p in vis.passes for x in (p.rise_s, p.set_s) if x is not None]
    assert len(engine) == len(events) > 0
    for e_, o in zip(engine, events):
        assert float(e_) == pytest.approx(o, abs=0.05)


def test_visibility_invalid():
    site = G.site_position(D(0), D(0), D(0), A_WGS, F_WGS)
    r, v = (D(7000000), D(0), D(0)), (D(0), D(7500), D(0))
    with pytest.raises(ControlError):
        G.visibility_windows(r, v, D(2451545), site, D(10 ** 7), D(1), D(0), MU)
    with pytest.raises(ControlError):
        G.visibility_windows(r, v, D(2451545), "Madrid", D(100), D(10), D(0), MU)


# -- cobertura y eclipses ---------------------------------------------------------------------

@pytest.mark.parametrize("h_km, eps", [(400, 0), (800, 10), (20200, 5), (35786, 0), (35786, 5)])
def test_coverage_float_oracle(h_km, eps):
    res = P.cobertura(altitude=f"{h_km} km", min_elevation=f"{eps} deg", body_radius="6378.137 km")
    R, rs = 6378137.0, 6378137.0 + h_km * 1000
    eta = math.asin(R * math.cos(math.radians(eps)) / rs)
    lam = math.pi / 2 - math.radians(eps) - eta
    assert float(res.central_angle_rad) == pytest.approx(lam, rel=1e-13)
    # alcance por geometría: posición de la estación en el borde y distancia directa
    d = math.dist((rs, 0.0), (R * math.cos(lam), R * math.sin(lam)))
    assert float(res.max_range_m) == pytest.approx(d, rel=1e-12)
    if eps == 0:
        assert float(res.max_range_m) == pytest.approx(math.sqrt(rs * rs - R * R), rel=1e-12)


@pytest.mark.parametrize("h_km, beta", [(400, 0), (400, 30), (800, 50), (800, 70), (35786, 5)])
def test_eclipse_fraction_against_numeric_scan(h_km, beta):
    res = P.fraccion_eclipse(altitude=f"{h_km} km", beta=f"{beta} deg", body_radius="6378.137 km",
                             mu="3.986004418E14 m^3/s^2")
    assert res.verified
    R, rs, b = 6378137.0, 6378137.0 + h_km * 1000, math.radians(beta)
    sun = (math.cos(b), 0.0, math.sin(b))  # plano orbital z = 0, Sol a β del plano
    n, inside = 200000, 0
    for k in range(n):
        th = 2 * math.pi * (k + 0.5) / n
        r = (rs * math.cos(th), rs * math.sin(th), 0.0)
        along = sum(r[i] * sun[i] for i in range(3))
        perp = math.sqrt(sum((r[i] - along * sun[i]) ** 2 for i in range(3)))
        inside += along < 0 and perp < R
    assert float(res.fraction) == pytest.approx(inside / n, abs=2e-5)
    period = 2 * math.pi * math.sqrt(rs ** 3 / float(MU))
    assert float(res.duration_s) == pytest.approx(float(res.fraction) * period, rel=1e-12)
    # eclipse_state del motor en un punto de sombra y otro de día
    mid = (D(repr(-rs)), D(0), D(0))
    assert G.eclipse_state(mid, tuple(D(repr(x)) for x in sun), D(6378137)) == (res.fraction > 0)
    assert not G.eclipse_state((D(repr(rs)), D(0), D(0)), tuple(D(repr(x)) for x in sun), D(6378137))


def test_statement_entries_and_fail_closed(monkeypatch):
    la = P.angulos_observacion(r=["4000 km", "-3000 km", "5500 km"], jd_ut="2461382.0",
                               latitude="40.4 deg", longitude="-3.7 deg", height="650 m",
                               equatorial_radius="6378.137 km", flattening="0.0033528106647474805")
    assert la.verified and 0 <= float(la.azimuth_deg) < 360
    tr = P.traza_en_tierra(r=["7000 km", "0 km", "0 km"], jd_ut="2446895.5", equatorial_radius="6378.137 km")
    assert tr.verified
    from academic_core.domain.circuits.orbital import transfers as T

    def broken(name, value, reference, tol=T.CHECK_REL_TOL):
        return T.Check(name, False, D(1), tol)

    monkeypatch.setattr(G, "compare", broken)
    for call in (lambda: P.posicion_sol(jde=MEEUS_JDE),
                 lambda: P.cobertura(altitude="800 km", min_elevation="10 deg", body_radius="6378.137 km"),
                 lambda: P.angulos_observacion(r=["4000 km", "-3000 km", "5500 km"], jd_ut="2461382.0",
                                               latitude="40.4 deg", longitude="-3.7 deg", height="650 m",
                                               equatorial_radius="6378.137 km")):
        with pytest.raises(ControlError) as exc:
            call()
        assert exc.value.status is ControlStatus.INCONSISTENT


# -- J2 secular (séptimo corte) -----------------------------------------------------------------

J2_EARTH = D("0.00108263")


def _kepler_float(m, e):
    ea = m
    for _ in range(60):
        ea -= (ea - e * math.sin(ea) - m) / (1 - e * math.cos(ea))
    return ea


def test_j2_secular_against_float_element_propagation():
    """Oráculo con otra formulación: elementos clásicos en float con Ω, ω y M lineales en t,
    Kepler por Newton y rotación 3-1-3; el motor gira el vector de dos cuerpos."""
    from academic_core.domain.circuits.orbital import state_vector as SV
    a, e, inc, raan, argp, nu0 = 7200000.0, 0.05, math.radians(63.0), 0.4, 1.1, 0.3
    sv = SV.state_from_elements(MU, D(repr(e)), D(repr(inc)), D(repr(raan)), D(repr(argp)), D(repr(nu0)),
                                a_m=D(repr(a)))
    mu, re, j2 = float(MU), float(A_WGS), float(J2_EARTH)
    n = math.sqrt(mu / a ** 3)
    p = a * (1 - e * e)
    k = n * j2 * (re / p) ** 2
    ci = math.cos(inc)
    e0 = 2 * math.atan(math.sqrt((1 - e) / (1 + e)) * math.tan(nu0 / 2))
    m0 = e0 - e * math.sin(e0)
    for t in (600.0, 7200.0, 86400.0, 172800.0):
        om = raan - 1.5 * k * ci * t
        w = argp + 0.75 * k * (5 * ci * ci - 1) * t
        m = m0 + (n + 0.75 * k * math.sqrt(1 - e * e) * (3 * ci * ci - 1)) * t
        ea = _kepler_float(m, e)
        nu = 2 * math.atan2(math.sqrt(1 + e) * math.sin(ea / 2), math.sqrt(1 - e) * math.cos(ea / 2))
        r = a * (1 - e * math.cos(ea))
        u = w + nu
        x = r * (math.cos(om) * math.cos(u) - math.sin(om) * math.sin(u) * ci)
        y = r * (math.sin(om) * math.cos(u) + math.cos(om) * math.sin(u) * ci)
        z = r * math.sin(u) * math.sin(inc)
        st = G.propagate_j2_secular(sv.r_vec, sv.v_vec, D(repr(t)), MU, A_WGS, J2_EARTH, initial="mean")
        assert st.verified
        got = [float(c) for c in st.r_vec]
        assert math.dist(got, (x, y, z)) < 0.05, (t, math.dist(got, (x, y, z)))


def test_j2_secular_node_drift_against_numerical_full_j2():
    """scipy DOP853 con la aceleración J2 completa: la deriva del nodo a 1 día coincide al 0,1 % y el
    plano queda mucho más cerca que con dos cuerpos. Tomando el estado osculador como medio, la
    posición deriva ~840 km/día; quitando el periodo corto de a (por defecto) queda en decenas de km."""
    from scipy.integrate import solve_ivp

    from academic_core.domain.circuits.orbital import state_vector as SV
    sv = SV.state_from_elements(MU, D("0.01"), D(repr(math.radians(51.6))), D("0.3"), D("1.0"), D("0.5"),
                                a_m=D("6778137"))
    r0, v0 = [float(x) for x in sv.r_vec], [float(x) for x in sv.v_vec]
    mu, re, j2 = float(MU), float(A_WGS), float(J2_EARTH)

    def f(_t, y):
        x, yy, z = y[:3]
        r = math.sqrt(x * x + yy * yy + z * z)
        kk = 1.5 * j2 * mu * re ** 2 / r ** 5
        zz = 5 * z * z / r ** 2
        return [*y[3:], -mu * x / r ** 3 + kk * x * (zz - 1), -mu * yy / r ** 3 + kk * yy * (zz - 1),
                -mu * z / r ** 3 + kk * z * (zz - 3)]

    sol = solve_ivp(f, (0, 86400), r0 + v0, method="DOP853", rtol=1e-12, atol=1e-6, dense_output=True)

    def h_hat(r, v):
        h = [r[1] * v[2] - r[2] * v[1], r[2] * v[0] - r[0] * v[2], r[0] * v[1] - r[1] * v[0]]
        nh = math.sqrt(sum(c * c for c in h))
        return [c / nh for c in h]
    y = sol.sol(86400)
    st = G.propagate_j2_secular(sv.r_vec, sv.v_vec, D(86400), MU, A_WGS, J2_EARTH)
    node = lambda h: math.atan2(h[0], -h[1])  # noqa: E731
    d_num = node(h_hat(y[:3], y[3:])) - node(h_hat(r0, v0))
    assert float(st.raan_drift_rad) == pytest.approx(d_num, rel=1e-3)
    # El plano del motor (r(t) ⟂ ĥ girado) frente al numérico, y frente a dos cuerpos (plano fijo).
    st_b = G.propagate_j2_secular(sv.r_vec, sv.v_vec, D(86340), MU, A_WGS, J2_EARTH)
    pts = [[float(c) for c in st.r_vec], [float(c) for c in st_b.r_vec]]
    n_eng = h_hat(pts[1], [pts[0][i] - pts[1][i] for i in range(3)])
    n_num = h_hat(y[:3], y[3:])
    ang = lambda u, v: math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(u, v)))))  # noqa: E731
    assert ang(n_eng, n_num) < 0.2 * ang(h_hat(r0, v0), n_num)
    # Con initial="mean" la deriva a lo largo de la traza es de cientos de km (comportamiento antiguo).
    as_mean = G.propagate_j2_secular(sv.r_vec, sv.v_vec, D(86400), MU, A_WGS, J2_EARTH, initial="mean")
    assert math.dist([float(c) for c in as_mean.r_vec], y[:3]) > 100e3


ORBITS_J2 = [  # (e, i en grados, ν, Ω)
    (0.01, 51.6, 0.5, 0.3), (0.001, 98.0, 2.0, 0.3), (0.1, 30.0, 1.0, 0.3), (0.05, 63.4, 3.0, 1.0),
]


@pytest.mark.parametrize("orbit", ORBITS_J2)
def test_j2_secular_position_against_numerical_full_j2(orbit):
    """Quitar el periodo corto de a deja el error frente al J2 completo (scipy) por debajo de 25 km
    a 6 h y a 1 día (lo que queda es el periodo corto, de amplitud ~J2·a ≈ 7 km, y su efecto en e, i)."""
    from scipy.integrate import solve_ivp

    from academic_core.domain.circuits.orbital import state_vector as SV
    e, inc, nu, raan = orbit
    sv = SV.state_from_elements(MU, D(repr(e)), D(repr(math.radians(inc))), D(repr(raan)), D("1.0"), D(repr(nu)),
                                a_m=D("6978137"))
    r0, v0 = [float(x) for x in sv.r_vec], [float(x) for x in sv.v_vec]
    mu, re, j2 = float(MU), float(A_WGS), float(J2_EARTH)

    def f(_t, y):
        x, yy, z = y[:3]
        r = math.sqrt(x * x + yy * yy + z * z)
        kk = 1.5 * j2 * mu * re ** 2 / r ** 5
        zz = 5 * z * z / r ** 2
        return [*y[3:], -mu * x / r ** 3 + kk * x * (zz - 1), -mu * yy / r ** 3 + kk * yy * (zz - 1),
                -mu * z / r ** 3 + kk * z * (zz - 3)]

    sol = solve_ivp(f, (0, 86400), r0 + v0, method="DOP853", rtol=1e-12, atol=1e-6, dense_output=True)
    for t in (21600, 86400):
        st = G.propagate_j2_secular(sv.r_vec, sv.v_vec, D(t), MU, A_WGS, J2_EARTH)
        assert st.verified
        assert math.dist([float(c) for c in st.r_vec], sol.sol(t)[:3]) < 25e3


def test_visibility_windows_with_j2_against_analytic_circular_orbit():
    """Órbita circular con J2 secular: u(t) = (n + ω̇ + Ṁ_J2)·t y Ω(t) = Ω̇·t en float, barrido fino."""
    from academic_core.domain.circuits.orbital import state_vector as SV
    a, inc = 7000000.0, math.radians(60)
    jd0 = OS.julian_date(2026, 12, 7, 0)
    sv = SV.state_from_elements(MU, D(0), D(repr(inc)), D(0), None, None, a_m=D(repr(a)), arg_latitude_rad=D(0))
    site = G.site_position(rad(45), rad(20), D(0), A_WGS, F_WGS)
    mask = 10.0
    vis = G.visibility_windows(sv.r_vec, sv.v_vec, jd0, site, D(43200), D(60), rad(mask), MU,
                               body_radius_m=A_WGS, j2=J2_EARTH, j2_initial="mean")
    assert vis.verified
    mu, re, j2 = float(MU), float(A_WGS), float(J2_EARTH)
    n = math.sqrt(mu / a ** 3)
    k = n * j2 * (re / a) ** 2
    ci = math.cos(inc)
    du = n + 0.75 * k * (5 * ci * ci - 1) + 0.75 * k * (3 * ci * ci - 1)
    dom = -1.5 * k * ci
    th0 = math.radians(float(OS.gmst_deg(jd0)))
    w_e = math.radians(360.98564736629) / 86400

    def elev(t):
        u, om = du * t, dom * t
        x0, y0, z = a * math.cos(u), a * math.sin(u) * ci, a * math.sin(u) * math.sin(inc)
        x, y = math.cos(om) * x0 - math.sin(om) * y0, math.sin(om) * x0 + math.cos(om) * y0
        th = th0 + w_e * t
        r_e = [math.cos(th) * x + math.sin(th) * y, -math.sin(th) * x + math.cos(th) * y, z]
        return enu_oracle(r_e, math.radians(45), math.radians(20), 0.0)[2] - mask

    events, prev, t = [], elev(0.0), 0.0
    while t < 43200:
        cur = elev(t + 0.5)
        if (prev >= 0) != (cur >= 0):
            events.append(t + 0.5 * prev / (prev - cur))
        prev, t = cur, t + 0.5
    engine = [x for p in vis.passes for x in (p.rise_s, p.set_s) if x is not None]
    assert len(engine) == len(events) > 0
    for e_, o in zip(engine, events):
        assert float(e_) == pytest.approx(o, abs=0.05)
    # J2 = 0 reproduce exactamente los dos cuerpos.
    two = G.visibility_windows(sv.r_vec, sv.v_vec, jd0, site, D(7200), D(60), rad(mask), MU)
    zero = G.visibility_windows(sv.r_vec, sv.v_vec, jd0, site, D(7200), D(60), rad(mask), MU,
                                body_radius_m=A_WGS, j2=D(0), j2_initial="mean")
    assert [(p.rise_s, p.set_s) for p in two.passes] == [(p.rise_s, p.set_s) for p in zero.passes]


def test_j2_secular_fails_closed():
    r, v = (D(7000000), D(0), D(0)), (D(0), D(11000), D(0))
    with pytest.raises(ControlError) as e:
        G.propagate_j2_secular(r, v, D(10), MU, A_WGS, J2_EARTH)
    assert e.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError):
        G.propagate_j2_secular(r, (D(0), D(7500), D(0)), D(10), MU, A_WGS, D(-1))
    site = G.site_position(D(0), D(0), D(0), A_WGS, F_WGS)
    with pytest.raises(ControlError):
        G.visibility_windows(r, (D(0), D(7500), D(0)), D(2451545), site, D(100), D(10), D(0), MU, j2=J2_EARTH)


def test_visibility_statement_entry_with_and_without_j2():
    kw = dict(mu="3.986004418E14 m^3/s^2", r=["7000 km", "0 km", "0 km"], v=["0 m/s", "3773.6 m/s", "6535.9 m/s"],
              jd_ut="2461381.5", latitude="45 deg", longitude="20 deg", height="0 m",
              equatorial_radius="6378.137 km", duration="21600 s", step="60 s", min_elevation="10 deg",
              flattening="0.0033528106647474805")
    two = P.ventanas_visibilidad(**kw)
    j2 = P.ventanas_visibilidad(**kw, j2="0.00108263")
    site = G.site_position(rad(45), rad(20), D(0), A_WGS, F_WGS)
    direct = G.visibility_windows((D(7000000), D(0), D(0)), (D(0), D("3773.6"), D("6535.9")), D("2461381.5"),
                                  site, D(21600), D(60), rad(10), MU, body_radius_m=A_WGS, j2=J2_EARTH)
    assert two.verified and j2.verified
    assert [(p.rise_s, p.set_s) for p in j2.passes] == [(p.rise_s, p.set_s) for p in direct.passes]
    assert [(p.rise_s, p.set_s) for p in j2.passes] != [(p.rise_s, p.set_s) for p in two.passes]


# -- caso de curso con solución: ángulos de observación (regla 11) -------------------------------

VT_AOE4134_LOOK_ANGLE = {
    "source": "Virginia Tech AOE 4134 (Lutze), apuntes «Satellite Look Angle», ejemplo (geosíncrono "
              "visto desde Blacksburg), archive.aoe.vt.edu/lutze/AOE4134/12SatelliteLookAngle.pdf",
    # Enunciado: ascensión recta del sitio 90°, latitud 37° 12,8′, r = (4,6669; 4,6669; 0) DU, R⊕ = 1 DU.
    # DU se transcribe como «m» con radio 1 m: solo fija la escala; los ángulos no dependen de ella.
    "statement": dict(r=["4.6669 m", "4.6669 m", "0 m"], latitude="37 deg 12.8 min", height="0 m",
                      equatorial_radius="1 m", local_sidereal="90 deg"),
    "azimuth_deg": D("238.83"), "elevation_deg": D("26.48"),
    # Media unidad de la última cifra (0,005°) más la propagación del redondeo a 4 decimales de la
    # componente intermedia x_NED = −2,8225 que usa la solución (≤ 4,5E-4° en el acimut).
    "tol_deg": D("0.0055"),
}


def test_vt_aoe4134_look_angle_example_through_the_engine():
    """Nota: la solución imprime ρ_x = −0,8225 (errata), pero calcula con −2,8225 = r_x − 0, que es lo
    correcto (R_e = (0, 0, −1) en NED); sus 238,83° y 26,48° salen de ese valor."""
    case = VT_AOE4134_LOOK_ANGLE
    res = P.angulos_observacion(**case["statement"])
    assert res.verified
    assert (res.azimuth_deg - case["azimuth_deg"]).copy_abs() <= case["tol_deg"], res.azimuth_deg
    assert (res.elevation_deg - case["elevation_deg"]).copy_abs() <= case["tol_deg"], res.elevation_deg


def test_look_angles_time_source_and_deg_min_parsing():
    site = G.site_position(rad(40), rad(-3), D(0), A_WGS, F_WGS)
    r = (D(4000000), D(-3000000), D(5500000))
    jd = D("2461382.0")
    by_jd = G.look_angles(r, jd, site)
    theta_l = OS.gmst_deg(jd) * D(math.pi) / 180 + site.longitude_rad
    by_lst = G.look_angles(r, None, site, local_sidereal_rad=theta_l)
    assert (by_jd.azimuth_rad - by_lst.azimuth_rad).copy_abs() < D("1E-12")
    with pytest.raises(ControlError):
        G.look_angles(r, jd, site, local_sidereal_rad=theta_l)
    with pytest.raises(ControlError):
        G.look_angles(r, None, site)
    from academic_core.domain.circuits.orbital import statement as S
    assert S.parse("-37 deg 30 min", "angle") == S.parse("-37.5 deg", "angle")
    with pytest.raises(ControlError):
        S.parse("37 deg 60 min", "angle")


def test_visibility_windows_with_j2_against_numerical_full_j2():
    """Cruces de la máscara de 10° en 12 h: J2 secular (osculador → medio) frente a scipy con J2
    completo y la misma geometría de estación escrita aquí. Medido: < 10 s por cruce; dos cuerpos
    se desvía más."""
    from scipy.integrate import solve_ivp

    from academic_core.domain.circuits.orbital import state_vector as SV
    jd0 = OS.julian_date(2026, 12, 7, 0)
    sv = SV.state_from_elements(MU, D("0.001"), D(repr(math.radians(60))), D("0.3"), D("1.0"), D("0.5"),
                                a_m=D("7000000"))
    site = G.site_position(rad(45), rad(20), D(0), A_WGS, F_WGS)
    vis = G.visibility_windows(sv.r_vec, sv.v_vec, jd0, site, D(43200), D(60), rad(10), MU,
                               body_radius_m=A_WGS, j2=J2_EARTH)
    two = G.visibility_windows(sv.r_vec, sv.v_vec, jd0, site, D(43200), D(60), rad(10), MU)
    mu, re, j2 = float(MU), float(A_WGS), float(J2_EARTH)

    def f(_t, y):
        x, yy, z = y[:3]
        r = math.sqrt(x * x + yy * yy + z * z)
        kk = 1.5 * j2 * mu * re ** 2 / r ** 5
        zz = 5 * z * z / r ** 2
        return [*y[3:], -mu * x / r ** 3 + kk * x * (zz - 1), -mu * yy / r ** 3 + kk * yy * (zz - 1),
                -mu * z / r ** 3 + kk * z * (zz - 3)]

    sol = solve_ivp(f, (0, 43200), [float(x) for x in sv.r_vec] + [float(x) for x in sv.v_vec],
                    method="DOP853", rtol=1e-12, atol=1e-6, dense_output=True)
    th0 = math.radians(float(OS.gmst_deg(jd0)))
    w_e = math.radians(360.98564736629) / 86400
    lat_g = 45.0

    def elev(t):
        x, y, z = sol.sol(t)[:3]
        th = th0 + w_e * t
        r_e = [math.cos(th) * x + math.sin(th) * y, -math.sin(th) * x + math.cos(th) * y, z]
        return enu_oracle(r_e, math.radians(lat_g), math.radians(20), 0.0)[2] - 10.0

    events, prev, t = [], elev(0.0), 0.0
    while t < 43200:
        cur = elev(t + 1.0)
        if (prev >= 0) != (cur >= 0):
            events.append(t + prev / (prev - cur))
        prev, t = cur, t + 1.0
    eng = [float(x) for p in vis.passes for x in (p.rise_s, p.set_s) if x is not None]
    eng2 = [float(x) for p in two.passes for x in (p.rise_s, p.set_s) if x is not None]
    assert len(eng) == len(events) > 0
    err = max(abs(a - b) for a, b in zip(eng, events))
    assert err < 10.0, err
    if len(eng2) == len(events):
        assert max(abs(a - b) for a, b in zip(eng2, events)) > err


def test_unverified_inner_steps_fail_closed(monkeypatch):
    """Si la propagación J2 o el paso a verdadero de la fecha no verifican, las ventanas y los ángulos
    fallan cerrados con INCONSISTENT (no se usan resultados sin verificar)."""
    from academic_core.domain.circuits.orbital import astrometry as AS
    site = G.site_position(rad(45), rad(20), D(0), A_WGS, F_WGS)
    r, v = (D(7000000), D(0), D(0)), (D(0), D("3773.6"), D("6535.9"))
    real = G.propagate_j2_secular

    def bad_j2(*a, **k):
        st = real(*a, **k)
        return G.J2SecularState(st.r_vec, st.raan_drift_rad, st.perigee_drift_rad, st.mean_anomaly_drift_rad,
                                (G.Check("forzado", False, D(1), D(0)),), st.mean_semi_major_axis_m)
    monkeypatch.setattr(G, "propagate_j2_secular", bad_j2)
    with pytest.raises(ControlError) as e:
        G.visibility_windows(r, v, D("2461381.5"), site, D(600), D(60), rad(10), MU, body_radius_m=A_WGS,
                             j2=J2_EARTH)
    assert e.value.status is ControlStatus.INCONSISTENT
    real_tod = AS.mean_j2000_to_true_of_date

    def bad_tod(*a, **k):
        t = real_tod(*a, **k)
        return AS.TrueOfDate(t.r_vec, t.equation_of_equinoxes_rad, t.nutation, t.precession_angles_arcsec,
                             (G.Check("forzado", False, D(1), D(0)),))
    monkeypatch.setattr(AS, "mean_j2000_to_true_of_date", bad_tod)
    with pytest.raises(ControlError) as e:
        G.look_angles(r, D("2461381.5"), site, apparent=True, delta_t_s=D(69))
    assert e.value.status is ControlStatus.INCONSISTENT


# -- Regla 11: TU Delft AE2104 «Flight and Orbital Mechanics», slides 10 (Eclipse) -----------
# Fuente: https://ocw.tudelft.nl/wp-content/uploads/AE2104-Orbital-Mechanics-Slides_10.pdf
# Pregunta 1 (diapositiva 8) y pregunta 4 (diapositiva 22), «2-dimensional situation» (β = 0).
# El test solo transcribe los datos del enunciado y la respuesta impresa; la tolerancia es
# media unidad de la última cifra impresa en el solucionario.
TUD_MU = "398600.4415 km^3/s^2"
TUD_ECLIPSE = [
    # (id, entrada, kwargs, atributo, factor de unidad, respuesta oficial, tolerancia)
    ("Q1a", "orbita_circular", dict(altitude="800 km", body_radius="6378.137 km"),
     "period_s", 1, 6052.4, 0.05),
    ("Q1b", "fraccion_eclipse", dict(altitude="800 km", body_radius="6378.137 km"),
     "duration_s", 60, 35.1, 0.05),
    ("Q1c", "orbita_circular", dict(period="23h56m4s"), "r_m", 1000, 42164.14, 0.005),
    ("Q1d", "fraccion_eclipse", dict(period="23h56m4s", body_radius="6378.137 km"),
     "duration_s", 60, 69.4, 0.05),
    ("Q4a", "orbita_circular", dict(r="7178.137 km"), "period_s", 1, 6052.4, 0.05),
    ("Q4b", "fraccion_eclipse", dict(r="7178.137 km", body_radius="6356.753 km"),
     "duration_s", 60, 34.93, 0.005),
    ("Q4c", "fraccion_eclipse", dict(r="7178.137 km", body_radius="6378.137 km"),
     "duration_s", 60, 35.13, 0.005),
]


@pytest.mark.parametrize("case", TUD_ECLIPSE, ids=[c[0] for c in TUD_ECLIPSE])
def test_tudelft_ae2104_eclipse_official(case):
    _id, entry, kwargs, attr, unit, official, tol = case
    res = getattr(P, entry)(mu=TUD_MU, **kwargs)
    engine = float(getattr(res, attr)) / unit
    assert engine == pytest.approx(official, abs=tol), (_id, engine, official)
    # Q4d («difference in eclipse length», 0.20 min): la resuelve ahora el motor con
    # `comparar_eclipse`, en tests/test_aero_validacion_oficial_tudelft_ae2104_eclipse.py.


def test_comparar_eclipse_dominio():
    """Antisimetría, β ≠ 0 frente a dos `fraccion_eclipse`, radios iguales y rechazos."""
    a = P.comparar_eclipse(r="7178.137 km", body_radius_1="6356.753 km", body_radius_2="6378.137 km", mu=TUD_MU)
    b = P.comparar_eclipse(r="7178.137 km", body_radius_1="6378.137 km", body_radius_2="6356.753 km", mu=TUD_MU)
    assert a.verified and b.verified and a.difference_s == -b.difference_s and a.difference_s > 0
    same = P.comparar_eclipse(r="7178.137 km", body_radius_1="6378 km", body_radius_2="6378 km", mu=TUD_MU)
    assert same.difference_s == 0
    c = P.comparar_eclipse(r="7178.137 km", body_radius_1="6356.753 km", body_radius_2="6378.137 km",
                           mu=TUD_MU, beta="20 deg")
    e1 = P.fraccion_eclipse(r="7178.137 km", body_radius="6356.753 km", mu=TUD_MU, beta="20 deg")
    e2 = P.fraccion_eclipse(r="7178.137 km", body_radius="6378.137 km", mu=TUD_MU, beta="20 deg")
    assert c.verified and c.difference_s == e2.duration_s - e1.duration_s
    rr, b20 = 7178.137e3, math.radians(20)

    def f(R):
        return math.acos(math.sqrt(rr * rr - R * R) / (rr * math.cos(b20))) / math.pi

    T20 = 2 * math.pi * math.sqrt(rr ** 3 / 398600.4415e9)
    assert abs(float(c.difference_s) - (f(6378.137e3) - f(6356.753e3)) * T20) < 1e-8
    # en β = 0 el segundo camino es asin(R/r)/π·T; contraste en float
    r, mu = 7178.137e3, 398600.4415e9
    T = 2 * math.pi * math.sqrt(r ** 3 / mu)
    ref = (math.asin(6378.137e3 / r) - math.asin(6356.753e3 / r)) / math.pi * T
    assert abs(float(a.difference_s) - ref) < 1e-9
    with pytest.raises(ControlError):
        P.comparar_eclipse(r="6370 km", body_radius_1="6356.753 km", body_radius_2="6378.137 km", mu=TUD_MU)
    with pytest.raises(ControlError):
        P.comparar_eclipse(r="7178 km", period="100 min", body_radius_1="6356 km", body_radius_2="6378 km", mu=TUD_MU)


def test_time_hms_and_eclipse_orbit_inputs():
    from academic_core.domain.circuits.orbital import statement as S
    assert S.parse("23h56m4s", "time") == D(86164)
    assert S.parse("1 h 2 min 3.5 s", "time") == D("3723.5")
    with pytest.raises(ControlError):
        S.parse("1h60m0s", "time")
    with pytest.raises(ControlError):  # dos formas de dar la órbita a la vez
        P.fraccion_eclipse(mu=TUD_MU, r="7000 km", altitude="600 km", body_radius="6378 km")
    with pytest.raises(ControlError):  # órbita dentro del cuerpo
        P.fraccion_eclipse(mu=TUD_MU, r="6000 km", body_radius="6378 km")


# -- J2 numérico en el motor (Cowell + RK4, Richardson) ---------------------------------------

def _scipy_j2(r0, v0, t_end):
    from scipy.integrate import solve_ivp
    mu, re, j2 = float(MU), float(A_WGS), float(J2_EARTH)

    def f(_t, y):
        x, yy, z = y[:3]
        r = math.sqrt(x * x + yy * yy + z * z)
        kk = 1.5 * j2 * mu * re ** 2 / r ** 5
        zz = 5 * z * z / r ** 2
        return [*y[3:], -mu * x / r ** 3 + kk * x * (zz - 1), -mu * yy / r ** 3 + kk * yy * (zz - 1),
                -mu * z / r ** 3 + kk * z * (zz - 3)]

    return solve_ivp(f, (0, t_end), [float(x) for x in r0] + [float(x) for x in v0],
                     method="DOP853", rtol=1e-13, atol=1e-7, dense_output=True)


@pytest.mark.parametrize("e, inc, a_km", [(0.001, 51.6, 7000), (0.1, 63.4, 8000), (0.0005, 98.0, 7078),
                                          (0.02, 28.5, 6900)])
def test_j2_numeric_against_scipy_full_j2(e, inc, a_km):
    """El motor integra el mismo campo que scipy (DOP853, rtol 1E-13): < 1 m a 1 día, y la
    estimación de Richardson del motor no queda por debajo del error real."""
    from academic_core.domain.circuits.orbital import j2_numeric as JN
    from academic_core.domain.circuits.orbital import state_vector as SV
    sv = SV.state_from_elements(MU, D(repr(e)), D(repr(math.radians(inc))), D("0.4"), D("1.1"), D("0.3"),
                                a_m=D(a_km * 1000))
    eph = JN.j2_numeric_ephemeris(sv.r_vec, sv.v_vec, D(86400), MU, A_WGS, J2_EARTH)
    assert eph.verified
    sol = _scipy_j2(sv.r_vec, sv.v_vec, 86400)
    worst = 0.0
    for t in (0, 1234.5, 21600, 50000.25, 86400):
        d = math.dist([float(c) for c in eph.position(D(repr(t)))], sol.sol(t)[:3])
        worst = max(worst, d)
    assert worst < 1.0, worst
    assert float(eph.error_estimate_m) >= 0.5 * worst  # estimación del orden del error real


def test_j2_numeric_equatorial_circular_exact_solution():
    """Órbita circular ecuatorial con J2: solución exacta r constante y ω² = μ/r³·(1 + 3/2·J2·(R/r)²)
    (la fuerza es central en el ecuador)."""
    from academic_core.domain.circuits.orbital import j2_numeric as JN
    mu, re, j2, r = float(MU), float(A_WGS), float(J2_EARTH), 7200000.0
    w = math.sqrt(mu / r ** 3 * (1 + 1.5 * j2 * (re / r) ** 2))
    v = (D(0), D(repr(w * r)), D(0))
    st = JN.propagate_j2_numeric((D(repr(r)), D(0), D(0)), v, D(43200), MU, A_WGS, J2_EARTH)
    assert st.verified
    ang = w * 43200
    assert math.dist([float(c) for c in st.r_vec], [r * math.cos(ang), r * math.sin(ang), 0.0]) < 0.5
    # con la velocidad kepleriana (sin J2) la órbita se aparta: el término J2 está en la ecuación
    st2 = JN.propagate_j2_numeric((D(repr(r)), D(0), D(0)), (D(0), D(repr(math.sqrt(mu / r))), D(0)), D(43200),
                                  MU, A_WGS, J2_EARTH)
    assert math.dist([float(c) for c in st2.r_vec], [r * math.cos(ang), r * math.sin(ang), 0.0]) > 1e4


def test_j2_numeric_with_zero_j2_matches_kepler():
    from academic_core.domain.circuits.orbital import j2_numeric as JN
    from academic_core.domain.circuits.orbital import state_vector as SV
    sv = SV.state_from_elements(MU, D("0.05"), D("1.0"), D("0.2"), D("0.7"), D("0.1"), a_m=D("7500000"))
    st = JN.propagate_j2_numeric(sv.r_vec, sv.v_vec, D(20000), MU, A_WGS, D(0), step_s=D(10))
    kep = SV.propagate_state(sv.r_vec, sv.v_vec, D(20000), MU)
    assert st.verified
    assert math.dist([float(c) for c in st.r_vec], [float(c) for c in kep.r_vec]) < 0.05


def test_visibility_windows_numeric_j2_against_scipy():
    """Con el modelo numérico los cruces coinciden con scipy (J2 completo) a < 0,05 s, frente a los
    < 10 s del modelo secular en el mismo caso."""
    from academic_core.domain.circuits.orbital import state_vector as SV
    jd0 = OS.julian_date(2026, 12, 7, 0)
    sv = SV.state_from_elements(MU, D("0.001"), D(repr(math.radians(60))), D("0.3"), D("1.0"), D("0.5"),
                                a_m=D("7000000"))
    site = G.site_position(rad(45), rad(20), D(0), A_WGS, F_WGS)
    vis = G.visibility_windows(sv.r_vec, sv.v_vec, jd0, site, D(43200), D(60), rad(10), MU,
                               body_radius_m=A_WGS, j2=J2_EARTH, j2_model="numeric")
    assert vis.verified
    sol = _scipy_j2(sv.r_vec, sv.v_vec, 43200)
    th0 = math.radians(float(OS.gmst_deg(jd0)))
    w_e = math.radians(360.98564736629) / 86400

    def elev(t):
        x, y, z = sol.sol(t)[:3]
        th = th0 + w_e * t
        r_e = [math.cos(th) * x + math.sin(th) * y, -math.sin(th) * x + math.cos(th) * y, z]
        return enu_oracle(r_e, math.radians(45), math.radians(20), 0.0)[2] - 10.0

    from scipy.optimize import brentq
    events, t = [], 0.0
    while t < 43200:
        if (elev(t) >= 0) != (elev(t + 10) >= 0):
            events.append(brentq(elev, t, t + 10, xtol=1e-6))
        t += 10
    eng = [float(x) for p in vis.passes for x in (p.rise_s, p.set_s) if x is not None]
    assert len(eng) == len(events) > 0
    assert max(abs(a - b) for a, b in zip(eng, events)) < 0.05


def test_j2_numeric_fail_closed_and_entry():
    from academic_core.domain.circuits.orbital import j2_numeric as JN
    r, v = (D(7000000), D(0), D(0)), (D(0), D("3773.6"), D("6535.9"))
    loose = JN.propagate_j2_numeric(r, v, D(86400), MU, A_WGS, J2_EARTH, step_s=D(120), tol_m=D(1))
    assert not loose.verified  # paso grosero: Richardson supera la tolerancia
    with pytest.raises(ControlError) as ei:
        P.propagar_estado_j2(mu="3.986004418E14 m^3/s^2", r=["7000 km", "0 km", "0 km"],
                             v=["0 km/s", "3.7736 km/s", "6.5359 km/s"], time="1 day",
                             body_radius="6378.137 km", j2="0.00108263", step="120 s")
    assert ei.value.status is ControlStatus.INCONSISTENT
    ok = P.propagar_estado_j2(mu="3.986004418E14 m^3/s^2", r=["7000 km", "0 km", "0 km"],
                              v=["0 km/s", "3.7736 km/s", "6.5359 km/s"], time="6 h",
                              body_radius="6378.137 km", j2="0.00108263")
    sec = P.propagar_estado_j2(mu="3.986004418E14 m^3/s^2", r=["7000 km", "0 km", "0 km"],
                               v=["0 km/s", "3.7736 km/s", "6.5359 km/s"], time="6 h",
                               body_radius="6378.137 km", j2="0.00108263", model="secular")
    gap = math.dist([float(c) for c in ok.r_vec], [float(c) for c in sec.r_vec])
    assert 10 < gap < 25e3  # el secular se aparta por el periodo corto, como mide TV-15
    for bad in (dict(model="brouwer"),):
        with pytest.raises(ControlError):
            P.propagar_estado_j2(mu="3.986004418E14 m^3/s^2", r=["7000 km", "0 km", "0 km"],
                                 v=["0 km/s", "3.7736 km/s", "6.5359 km/s"], time="6 h",
                                 body_radius="6378.137 km", j2="0.00108263", **bad)
    with pytest.raises(ControlError):
        JN.propagate_j2_numeric((D(6000000), D(0), D(0)), v, D(100), MU, A_WGS, J2_EARTH)
    with pytest.raises(ControlError):
        JN.propagate_j2_numeric(r, v, D(100), MU, A_WGS, D(-1))
    with pytest.raises(ControlError):
        G.visibility_windows(r, v, D("2461000.5"), G.site_position(rad(45), rad(20), D(0), A_WGS, F_WGS),
                             D(600), D(60), rad(10), MU, body_radius_m=A_WGS, j2=J2_EARTH, j2_model="x")


def test_visibility_numeric_j2_unverified_ephemeris_fails_closed(monkeypatch):
    from academic_core.domain.circuits.orbital import j2_numeric as JN
    from academic_core.domain.circuits.orbital.transfers import Check
    real = JN.j2_numeric_ephemeris

    def bad(*a, **k):
        e = real(*a, **k)
        return JN.J2NumericEphemeris(e.times, e.states, e.step_s, e.error_estimate_m,
                                     (Check("forzado", False, D(1), D(0)),), e.mu, e.body_radius_m, e.j2)

    monkeypatch.setattr(JN, "j2_numeric_ephemeris", bad)
    with pytest.raises(ControlError) as ei:
        G.visibility_windows((D(7000000), D(0), D(0)), (D(0), D("3773.6"), D("6535.9")), D("2461000.5"),
                             G.site_position(rad(45), rad(20), D(0), A_WGS, F_WGS), D(600), D(60), rad(10), MU,
                             body_radius_m=A_WGS, j2=J2_EARTH, j2_model="numeric")
    assert ei.value.status is ControlStatus.INCONSISTENT


def test_coverage_published_example_us10951305():
    """Ejemplo publicado: patente US 10,951,305 B2 (texto en Google Patents), ec. 1
    λ = acos(R_e cos ε_min/(R_e + h)) − ε_min: «For R_e = 6370 km, ε_min = 40 degrees, and h = 500 km,
    the Earth central angle is around 4.74 degrees». Tolerancia: media unidad de la última cifra (0,005°).
    El área «around 872,700 km²» queda parcial: el motor da la fracción de esfera y pasarla a km² sería
    aritmética del test (y la patente parece usar el círculo plano π(R·λ)²)."""
    c = P.cobertura(altitude="500 km", min_elevation="40 deg", body_radius="6370 km")
    assert c.verified
    assert float(c.central_angle_deg) == pytest.approx(4.74, abs=0.005)
