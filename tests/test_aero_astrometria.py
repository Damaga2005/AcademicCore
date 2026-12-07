# SPDX-License-Identifier: MIT
"""AE astrometría (`orbital/astrometry.py`): nutación IAU 1980, precesión IAU 1976, refracción.

Evidencia:

* **Caso publicado (regla 11)**: Meeus, *Astronomical Algorithms* (2.ª ed., 1998), ejemplo 22.a,
  nutación el 1987-04-10 a 0 h TD: Δψ = −3,788″, Δε = +9,443″. Cifras tomadas de una fuente
  secundaria (cabecera de ``nutate.pro``, IDL Astronomy Library, NASA GSFC, que cita el ejemplo);
  el libro no se ha consultado. Tolerancia: media unidad de la última cifra impresa (0,0005″).
* Precesión: sin caso oficial localizado. Oráculos independientes de la forma A, B, C del motor:
  la precesión general en longitud de Lieske (p_A = 5029,0966″t + 1,11113″t², otra expresión del
  mismo modelo IAU 1976), matrices de rotación en coma flotante, ida y vuelta e invariancia del
  ángulo entre dos estrellas (la precesión es una rotación).
* Refracción: sin caso oficial. Oráculo: la refracción media clásica R ≈ 58,294″·tan z − 0,0668″·tan³ z
  (fórmula distinta de la de Bennett), dentro de 0,07′ para h ≥ 15°; escalado P/T exacto;
  coherencia Bennett/Sæmundsson; dominio.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import astrometry as A
from academic_core.domain.circuits.orbital import problems as P

J2000 = D("2451545.0")

# -- caso publicado ----------------------------------------------------------------------------

MEEUS_22A = {"source": "Meeus 1998, ej. 22.a (vía nutate.pro, IDL Astronomy Library)",
             "statement": dict(date="1987-04-10 00:00 TD"),
             "dpsi_arcsec": D("-3.788"), "deps_arcsec": D("9.443"), "tol": D("0.0005")}


def test_meeus_22a_nutation_through_the_statement_entry():
    case = MEEUS_22A
    res = P.nutacion(**case["statement"])
    assert res.verified
    assert (res.nutation_longitude_arcsec - case["dpsi_arcsec"]).copy_abs() <= case["tol"], \
        res.nutation_longitude_arcsec
    assert (res.nutation_obliquity_arcsec - case["deps_arcsec"]).copy_abs() <= case["tol"], \
        res.nutation_obliquity_arcsec


# -- nutación: propiedades ---------------------------------------------------------------------

def test_nutation_dominant_term_and_short_formula_over_a_century():
    """Barrido 1950–2050: la serie queda dentro de la precisión de la fórmula corta y la amplitud
    de Δψ y Δε no supera la suma de los valores absolutos de los coeficientes."""
    bound_psi = sum(abs(r[5]) + abs(r[6]) for r in A._NUTATION_1980) * 1e-4
    bound_eps = sum(abs(r[7]) + abs(r[8]) for r in A._NUTATION_1980) * 1e-4
    for k in range(41):
        jd = D("2433282.5") + D(k) * D("913.1")
        n = A.nutation(jd)
        assert n.verified
        assert abs(float(n.nutation_longitude_arcsec)) <= bound_psi
        assert abs(float(n.nutation_obliquity_arcsec)) <= bound_eps
        assert abs(float(n.true_obliquity_deg - n.mean_obliquity_deg) * 3600
                   - float(n.nutation_obliquity_arcsec)) < 1e-9


def test_nutation_period_is_dominated_by_the_lunar_node():
    """Δψ(t) ≈ Δψ(t + 18,6 a) (periodo de Ω) mucho mejor que medio periodo después."""
    jd = D("2451545.0")
    period = D("6798.38")  # días, periodo nodal medio de la Luna (360°/1934,136°/siglo)
    a = A.nutation(jd).nutation_longitude_arcsec
    b = A.nutation(jd + period).nutation_longitude_arcsec
    c = A.nutation(jd + period / 2).nutation_longitude_arcsec
    assert abs(a - b) < D("3")  # quedan los términos de 2L (182 d) y 2L′
    assert abs(a - c) > D("20")


def test_mean_obliquity_j2000_is_the_iau_1976_constant():
    assert A.mean_obliquity(J2000) * 3600 == D("84381.448")


# -- precesión ---------------------------------------------------------------------------------

def _ecl_to_eq(lam, beta, eps):
    sl, cl = math.sin(lam), math.cos(lam)
    a = math.atan2(sl * math.cos(eps) - math.tan(beta) * math.sin(eps), cl)
    d = math.asin(math.sin(beta) * math.cos(eps) + math.cos(beta) * math.sin(eps) * sl)
    return math.degrees(a) % 360, math.degrees(d)


def _eq_to_ecl(a, d, eps):
    a, d = math.radians(a), math.radians(d)
    lam = math.atan2(math.sin(a) * math.cos(eps) + math.tan(d) * math.sin(eps), math.cos(a))
    beta = math.asin(math.sin(d) * math.cos(eps) - math.cos(d) * math.sin(eps) * math.sin(a))
    return math.degrees(lam), math.degrees(beta)


@pytest.mark.parametrize("years", [25, 100, -100])
@pytest.mark.parametrize("lam0", [0, 60, 135, 250])
def test_precession_in_longitude_matches_lieske_p_a(lam0, years):
    """Estrella en la eclíptica J2000: tras t siglos su longitud (eclíptica media de la fecha)
    avanza p_A = 5029,0966″t + 1,11113″t² (Lieske 1977). La eclíptica también se mueve
    (π_A ≈ 47″/siglo), lo que añade ~β·… < 0,005″ en estas pruebas."""
    t = years / 100
    jd1 = J2000 + D(years) * D("365.25")
    e0 = math.radians(float(A.mean_obliquity(J2000)))
    e1 = math.radians(float(A.mean_obliquity(jd1)))
    a, d = _ecl_to_eq(math.radians(lam0), 0.0, e0)
    p = A.precess_equatorial(D(repr(a)), D(repr(d)), J2000, jd1)
    assert p.verified
    lam, beta = _eq_to_ecl(float(p.right_ascension_deg), float(p.declination_deg), e1)
    dlam = ((lam - lam0 + 180) % 360 - 180) * 3600
    p_a = 5029.0966 * t + 1.11113 * t * t
    assert dlam == pytest.approx(p_a, abs=0.005)
    assert abs(beta) * 3600 < 47.1 * abs(t) + 0.1  # π_A·t acota el cambio de latitud


def _rot(axis, ang):
    c, s = math.cos(ang), math.sin(ang)
    if axis == "z":
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    return np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])


def test_precession_against_float_rotation_matrices():
    a0, d0, j0, j1 = 41.054063, 49.227750, J2000, D("2462088.69")
    p = A.precess_equatorial(D("41.054063"), D("49.227750"), j0, j1)
    asec = math.pi / 180 / 3600
    zeta, z, theta = (float(x) * asec for x in (p.zeta_arcsec, p.z_arcsec, p.theta_arcsec))
    m = _rot("z", z) @ _rot("y", theta) @ _rot("z", zeta)
    u0 = np.array([math.cos(math.radians(d0)) * math.cos(math.radians(a0)),
                   math.cos(math.radians(d0)) * math.sin(math.radians(a0)), math.sin(math.radians(d0))])
    u = m @ u0
    assert math.degrees(math.atan2(u[1], u[0])) % 360 == pytest.approx(float(p.right_ascension_deg), abs=1e-10)
    assert math.degrees(math.asin(u[2])) == pytest.approx(float(p.declination_deg), abs=1e-10)
    # Ángulos ζ, z, θ por la expresión de Meeus en coma flotante (t en siglos desde J2000).
    t = (float(j1) - 2451545.0) / 36525
    assert float(p.zeta_arcsec) == pytest.approx(2306.2181 * t + 0.30188 * t**2 + 0.017998 * t**3, abs=1e-9)
    assert float(p.theta_arcsec) == pytest.approx(2004.3109 * t - 0.42665 * t**2 - 0.041833 * t**3, abs=1e-9)


def test_precession_round_trip_and_angle_invariance():
    stars = [(D("10.684708"), D("41.268750")), (D("279.234735"), D("38.783689")),
             (D("37.954561"), D("89.264109")), (D("201.298247"), D("-11.161319"))]
    j1 = D("2469807.5")
    out = [A.precess_equatorial(a, d, J2000, j1) for a, d in stars]
    for (a, d), p in zip(stars, out):
        back = A.precess_equatorial(p.right_ascension_deg, p.declination_deg, j1, J2000)
        assert abs(((back.right_ascension_deg - a + 180) % 360) - 180) * D(3600) < D("1E-9")
        assert abs(back.declination_deg - d) * D(3600) < D("1E-9")

    def unit(a, d):
        a, d = math.radians(float(a)), math.radians(float(d))
        return np.array([math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d)])
    for i in range(len(stars)):
        for k in range(i + 1, len(stars)):
            before = math.acos(np.clip(unit(*stars[i]) @ unit(*stars[k]), -1, 1))
            after = math.acos(np.clip(unit(out[i].right_ascension_deg, out[i].declination_deg)
                                      @ unit(out[k].right_ascension_deg, out[k].declination_deg), -1, 1))
            assert after == pytest.approx(before, abs=1e-12)


def test_precession_domain_fails_closed():
    with pytest.raises(ControlError) as e:
        A.precess_equatorial(D(0), D(0), J2000, J2000 + D(36525) * 6)
    assert e.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError):
        A.precess_equatorial(D(0), D("90.1"), J2000, J2000)
    with pytest.raises(ControlError):
        A.precess_equatorial(0.0, D(0), J2000, J2000)
    same = A.precess_equatorial(D("123.4"), D("-45.6"), J2000, J2000)
    assert same.right_ascension_deg == pytest.approx(D("123.4"), abs=D("1E-40"))


# -- refracción --------------------------------------------------------------------------------

@pytest.mark.parametrize("h", [15, 20, 30, 45, 60, 75, 85, 89])
def test_bennett_against_classical_mean_refraction(h):
    r = float(A.refraction_from_apparent(D(h)).refraction_arcmin) * 60
    z = math.radians(90 - h)
    assert r == pytest.approx(58.294 * math.tan(z) - 0.0668 * math.tan(z) ** 3, abs=0.07 * 60)


def test_refraction_monotonic_scaling_and_consistency():
    prev = None
    for k in range(-10, 901, 7):
        h = D(k) / 10
        a = A.refraction_from_apparent(h)
        t = A.refraction_from_true(h)
        assert a.verified and t.verified
        if prev is not None:
            assert a.refraction_arcmin < prev  # decrece con la altura
        prev = a.refraction_arcmin
    base = A.refraction_from_apparent(D(5)).refraction_arcmin
    scaled = A.refraction_from_apparent(D(5), D(505), D(283)).refraction_arcmin
    assert scaled * 2 == pytest.approx(base, rel=D("1E-25"))
    cold = A.refraction_from_apparent(D(5), D(1010), D("141.5")).refraction_arcmin
    assert cold == pytest.approx(base * 2, rel=D("1E-25"))
    # En el cénit la fórmula de Bennett deja −0,00135′ (no se corrige; documentado).
    assert A.refraction_from_apparent(D(90)).refraction_arcmin == pytest.approx(D("-0.0013515"), abs=D("1E-6"))


def test_refraction_statement_entry_and_domain():
    r = P.refraccion(apparent_altitude="0.5 deg", pressure="1010 hPa", temperature="283 K")
    assert r.formula == "Bennett" and r.true_altitude_deg < D("0.5")
    r2 = P.refraccion(true_altitude="10 deg")
    assert r2.formula == "Sæmundsson" and r2.apparent_altitude_deg > D(10)
    for bad in (dict(), dict(apparent_altitude="1 deg", true_altitude="1 deg")):
        with pytest.raises(ControlError):
            P.refraccion(**bad)
    with pytest.raises(ControlError) as e:
        A.refraction_from_apparent(D("-1.5"))
    assert e.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError):
        A.refraction_from_apparent(D(5), D(1010), D(0))
    with pytest.raises(ControlError):
        P.nutacion(jde="2446895.5", date="1987-04-10 00:00 TD")
    with pytest.raises(ControlError):
        P.nutacion(date="1987-04-10 00:00 UT")


# -- cadena J2000 → verdadero de la fecha y ángulos aparentes --------------------------------------

def _unit(a_deg, d_deg):
    a, d = math.radians(a_deg), math.radians(d_deg)
    return tuple(D(repr(x)) for x in (math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d)))


@pytest.mark.parametrize("star", [(41.054063, 49.227750), (279.234735, 38.783689), (101.287155, -16.716116),
                                  (213.915300, 19.182409), (10.684708, 41.268750)])
@pytest.mark.parametrize("jde", ["2433282.5", "2462088.69", "2488070.0"])
def test_true_of_date_against_meeus_23_1_first_order(star, jde):
    """Oráculo con otra formulación: precesión en (α, δ) y después la nutación en α y δ de primer orden
    (Meeus ec. 23.1): Δα = (cos ε + sin ε sin α tan δ)Δψ − cos α tan δ Δε, Δδ = sin ε cos α Δψ + sin α Δε.
    El resto de segundo orden es < 0,002″ (fuera del polo)."""
    jd = D(jde)
    tod = A.mean_j2000_to_true_of_date(_unit(*star), jd)
    assert tod.verified
    x, y, z = (float(c) for c in tod.r_vec)
    a, d = math.degrees(math.atan2(y, x)) % 360, math.degrees(math.asin(z))
    p = A.precess_equatorial(D(repr(star[0])), D(repr(star[1])), J2000, jd)
    n = A.nutation(jd)
    e = math.radians(float(n.true_obliquity_deg))
    dpsi, deps = float(n.nutation_longitude_arcsec), float(n.nutation_obliquity_arcsec)
    ap, dp = math.radians(float(p.right_ascension_deg)), math.radians(float(p.declination_deg))
    da = (math.cos(e) + math.sin(e) * math.sin(ap) * math.tan(dp)) * dpsi - math.cos(ap) * math.tan(dp) * deps
    dd = math.sin(e) * math.cos(ap) * dpsi + math.sin(ap) * deps
    got_da = ((a - float(p.right_ascension_deg) + 180) % 360 - 180) * 3600
    assert got_da * math.cos(dp) == pytest.approx(da * math.cos(dp), abs=0.002)
    assert (d - float(p.declination_deg)) * 3600 == pytest.approx(dd, abs=0.002)
    assert float(tod.equation_of_equinoxes_rad) == pytest.approx(math.radians(dpsi / 3600) * math.cos(e), rel=1e-12)


def test_apparent_look_angles_compose_and_refraction():
    from academic_core.domain.circuits.orbital import ground as G
    from academic_core.domain.circuits.orbital import orbit_state as OS
    a_wgs, f_wgs = D("6378137"), D(1) / D("298.257223563")
    site = G.site_position(D("0.9"), D("0.8"), D(650), a_wgs, f_wgs)  # el ≈ 25°: visible
    r = (D(4000000), D(-3000000), D(5500000))
    jd, dt = D("2461382.0"), D("69.2")
    app = G.look_angles(r, jd, site, apparent=True, delta_t_s=dt)
    assert app.verified
    # Composición: el mismo resultado girando r aquí y dando GAST como ángulo sidéreo local.
    tod = A.mean_j2000_to_true_of_date(r, jd + dt / 86400)
    gast = A._rad(OS.gmst_deg(jd)) + tod.equation_of_equinoxes_rad
    comp = G.look_angles(tod.r_vec, None, site, local_sidereal_rad=gast + site.longitude_rad)
    assert (app.azimuth_rad - comp.azimuth_rad).copy_abs() < D("1E-25")
    assert (app.elevation_rad - comp.elevation_rad).copy_abs() < D("1E-25")
    # Magnitud: 26 años de precesión (~0,36°) mueven la dirección de forma medible pero acotada.
    mean = G.look_angles(r, jd, site)
    sep = math.degrees(math.acos(min(1.0, sum(float(a) * float(b) for a, b in zip(
        G.look_angles(r, jd, site).sez, app.sez)) / float(mean.range_m) / float(app.range_m))))
    assert 0.05 < sep < 1.0
    # Refracción: elevación aparente = geométrica + R de Sæmundsson.
    ref = G.look_angles(r, jd, site, apparent=True, delta_t_s=dt, refraction=(D(1010), D(283)))
    r_s = A.refraction_from_true(A._deg(app.elevation_rad)).refraction_arcmin
    assert ref.refraction_arcmin == r_s
    assert (A._deg(ref.elevation_rad) - A._deg(app.elevation_rad) - r_s / 60).copy_abs() < D("1E-30")
    assert ref.geometric_elevation_rad == app.elevation_rad
    low = G.look_angles(r, jd, G.site_position(D("0.7051"), D("-0.0646"), D(650), a_wgs, f_wgs),
                        refraction=(D(1010), D(283)))  # el ≈ −15°: fuera de la fórmula, sin refractar
    assert low.refraction_arcmin is None and low.elevation_rad == low.geometric_elevation_rad
    with pytest.raises(ControlError):
        G.look_angles(r, jd, site, apparent=True)
    with pytest.raises(ControlError):
        G.look_angles(r, jd, site, delta_t_s=dt)


def test_look_angles_statement_entry_apparent_and_refraction():
    kw = dict(r=["4000 km", "-3000 km", "5500 km"], jd_ut="2461382.0", latitude="0.9 rad", longitude="0.8 rad",
              height="650 m", equatorial_radius="6378.137 km", flattening="0.0033528106647474805")
    base = P.angulos_observacion(**kw)
    app = P.angulos_observacion(**kw, delta_t="69.2 s", pressure="1010 hPa", temperature="283 K")
    assert app.verified and app.refraction_arcmin is not None
    assert app.elevation_rad != base.elevation_rad
    with pytest.raises(ControlError):
        P.angulos_observacion(**kw, pressure="1010 hPa")


# -- Regla 11: Meeus 23.a (lugar aparente de θ Persei) ----------------------------------------
# Fuente: J. Meeus, «Astronomical Algorithms», 2.ª ed. (1998), ejemplos 21.b (datos J2000 y
# movimiento propio) y 23.a (lugar aparente), transcritos en el test t/star.t (líneas 21–49) del módulo
# Perl Astro-satpass 0.135 (Astro::Coord::ECI::Star). Respuesta: α = 2h46m14,390s, δ = +49°21′07,45″.
# Tolerancia: media unidad de la última cifra impresa (0,0005 s y 0,005″).
MEEUS_23A = {"source": "Meeus 1998, ej. 23.a (vía Astro-satpass t/star.t)",
             "ra_s": 2 * 3600 + 46 * 60 + 14.390, "dec_arcsec": 49 * 3600 + 21 * 60 + 7.45}


def test_meeus_23a_apparent_place_through_the_statement_entry():
    r = P.lugar_aparente(right_ascension="2h44m11.986s", declination="49 deg 13 min 42.48 s",
                         date="2028-11-13.19 TD", proper_motion_ra="0.03425", proper_motion_dec="-0.0895")
    assert r.verified
    ra_s = float(r.right_ascension_deg) / 15 * 3600
    dec_as = float(r.declination_deg) * 3600
    assert ra_s == pytest.approx(MEEUS_23A["ra_s"], abs=0.0005), (ra_s, MEEUS_23A)
    assert dec_as == pytest.approx(MEEUS_23A["dec_arcsec"], abs=0.005), (dec_as, MEEUS_23A)


@pytest.mark.parametrize("jde_offset", [0, 91.3, 182.6, 273.9])
def test_aberration_at_ecliptic_pole_is_a_circle_of_radius_kappa(jde_offset):
    """Oráculo clásico: una estrella en el polo de la eclíptica describe un círculo de radio κ ≈ 20,5″
    (± e·κ ≈ 0,34″ por la excentricidad)."""
    jde = D("2461000.5") + D(repr(jde_offset))
    eps = float(A.nutation(jde).true_obliquity_deg)
    ra, dec = D(270), D(repr(90 - eps))
    ab = A.annual_aberration(ra, dec, jde)
    assert ab.verified
    shift = math.hypot(float(ab.delta_ra_arcsec) * math.cos(math.radians(90 - eps)), float(ab.delta_dec_arcsec))
    assert 20.49552 * (1 - 0.0168) - 0.01 < shift < 20.49552 * (1 + 0.0168) + 0.01


def test_apparent_place_parsing_and_validation():
    from academic_core.domain.circuits.orbital import statement as S
    assert float(S.parse("2h00m00s", "angle")) == pytest.approx(math.radians(30), rel=1e-30)
    assert float(S.parse("49 deg 13 min 42.48 s", "angle")) == pytest.approx(
        math.radians(49 + 13 / 60 + 42.48 / 3600), rel=1e-15)
    for bad in ("2h60m0s", "49 deg 13.5 min 2 s", "49 deg 13 min 60 s"):
        with pytest.raises(ControlError):
            S.parse(bad, "angle")
    j = P._jde_from(None, "2028-11-13.19 TD")
    assert j == D("2462088.69")  # 2028-11-13 0h TD = 2462088.5
    with pytest.raises(ControlError):
        A.apparent_place(D(10), D("89.99999"), D("2462088.69"), proper_motion_dec_arcsec_per_year=D(100000))
