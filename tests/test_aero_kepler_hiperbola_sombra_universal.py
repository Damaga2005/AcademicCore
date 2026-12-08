# SPDX-License-Identifier: MIT
"""AE Kepler: propagación hiperbólica, cónica desde (r, v, ν), sombra con ápsides al Sol.

Oráculos independientes del motor: scipy (brentq sobre Kepler hiperbólico, cuadratura de
dt = r²/h dν), muestreo denso en float de |r sin ν| = R, la fracción de eclipse circular
de ``ground.eclipse_fraction`` y la propagación universal de ``propagate_state``. Además:
dominio, límites, singularidades y una prueba de fallo cerrado. Estos tests validan los
casos nombrados; no prueban corrección general.
"""

from __future__ import annotations

import dataclasses
import decimal
import math
from decimal import Decimal as D

import pytest
from scipy.integrate import quad
from scipy.optimize import brentq

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import ground, orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import state_vector as SV
from academic_core.domain.circuits.orbital import statement as S

MU = D("3.986004418E14")
RAD = D(math.pi) / 180


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def _status(exc):
    return exc.value.status


# -- propagación hiperbólica -------------------------------------------------------------

def _hyp_float_nu(a, e, nu0, dt, mu):
    f0 = 2 * math.atanh(math.sqrt((e - 1) / (e + 1)) * math.tan(nu0 / 2))
    mh = e * math.sinh(f0) - f0 + math.sqrt(mu / (-a) ** 3) * dt
    f = brentq(lambda x: e * math.sinh(x) - x - mh, -50, 50, xtol=1e-15)
    return 2 * math.atan(math.sqrt((e + 1) / (e - 1)) * math.tanh(f / 2))


@pytest.mark.parametrize("a,e,nu0_deg,dt", [
    (-2.0e7, 1.5, 0, 3600), (-2.0e7, 1.5, -60, 7200), (-8.0e6, 3.0, 40, -1800),
    (-1.0e8, 1.05, 10, 86400), (-3.0e6, 10.0, 0, 600),
])
def test_hyperbolic_propagation_vs_scipy(a, e, nu0_deg, dt):
    res = OS.propagate_hyperbolic_anomaly(D(a), D(str(e)), D(nu0_deg) * RAD, D(dt), MU)
    assert res.verified
    ref = _hyp_float_nu(a, e, math.radians(nu0_deg), dt, float(MU))
    assert abs(float(res.true_rad) - ref) < 1e-9


def test_hyperbolic_propagation_dt_zero_returns_start():
    res = OS.propagate_hyperbolic_anomaly(D("-2E7"), D("1.7"), D("0.5"), D(0), MU)
    assert abs(res.true_rad - D("0.5")) < D("1E-35")


def test_hyperbolic_propagation_vs_universal_state():
    a, e, nu0, dt = D("-2E7"), D("1.6"), D("0.3"), D(5000)
    res = OS.propagate_hyperbolic_anomaly(a, e, nu0, dt, MU)
    st = OS.state_at_true_anomaly(a, e, nu0, MU)
    r0 = (st.r_m, D(0), D(0))
    v0 = (st.v_m_s * OS.decimal_sin(st.flight_path_angle_rad),
          st.v_m_s * OS.decimal_cos(st.flight_path_angle_rad), D(0))
    uni = SV.propagate_state(r0, v0, dt, MU)
    swept = math.atan2(float(uni.r_vec[1]), float(uni.r_vec[0]))
    assert abs(float(res.true_rad - nu0) - swept) < 1e-12
    assert abs(float(res.r_m) - float(uni.r_m)) / float(uni.r_m) < 1e-15
    assert abs(float(res.v_m_s) - float(uni.v_m_s)) / float(uni.v_m_s) < 1e-15


@pytest.mark.parametrize("a,e,nu0", [("2E7", "1.5", "0"), ("-2E7", "1", "0"), ("-2E7", "0.5", "0"),
                                     ("-2E7", "1.5", "2.5")])
def test_hyperbolic_propagation_domain(a, e, nu0):
    with pytest.raises(ControlError) as exc:
        OS.propagate_hyperbolic_anomaly(D(a), D(e), D(nu0), D(100), MU)
    assert _status(exc) == ControlStatus.INVALID


def test_hyperbolic_kepler_newton_budget_fails_closed():
    with pytest.raises(ControlError) as exc:
        OS._solve_hyperbolic_kepler(D(50), D("1.2"), max_iter=1)
    assert _status(exc) == ControlStatus.INCONSISTENT


def test_hyperbolic_propagation_check_failure_is_reported(monkeypatch):
    real = OS.hyperbolic_time

    def wrong(*args):
        res = real(*args)
        return dataclasses.replace(res, dt_s=res.dt_s * D("1.001"))

    monkeypatch.setattr(OS, "hyperbolic_time", wrong)
    res = OS.propagate_hyperbolic_anomaly(D("-2E7"), D("1.5"), D(0), D(3600), MU)
    assert not res.verified
    with pytest.raises(ControlError) as exc:
        P.anomalia_tras_hiperbola(mu="3.986004418E14 m^3/s^2", a="-2E7 m", e="1.5",
                                  true_anomaly_0="0 deg", elapsed="3600 s")
    assert _status(exc) == ControlStatus.INCONSISTENT


# -- cónica desde (r, v, ν) y anomalía universal -------------------------------------------

def test_from_r_v_nu_ellipse_matches_kepler_propagation():
    # Elipse a = 1E7 m, e = 0.3: el estado en ν0 = 50° da r, v; luego Δt de 1,5 vueltas.
    a, e, nu0 = D("1E7"), D("0.3"), 50 * RAD
    st = OS.state_at_true_anomaly(a, e, nu0, MU)
    period = 2 * D(math.pi) * (a ** 3 / MU).sqrt()
    dt = period * D("1.5")
    res = OS.propagate_from_radius_speed_anomaly(st.r_m, st.v_m_s, nu0, dt, MU)
    assert res.verified
    assert abs(res.a_m - a) < D("1E-30") * a and abs(res.e - e) < D("1E-30")
    ref = OS.propagate_true_anomaly(a, e, nu0, dt, MU)
    assert abs(res.true_rad - ref.true_rad) < D("1E-30")
    # χ = √a·ΔE crece con las vueltas (no se reduce módulo 2π): más de una vuelta.
    assert res.chi > 2 * D(math.pi) * a.sqrt()


def test_from_r_v_nu_radial_velocity_sign_follows_sin_nu():
    a, e = D("1E7"), D("0.3")
    st = OS.state_at_true_anomaly(a, e, -40 * RAD, MU)
    res = OS.propagate_from_radius_speed_anomaly(st.r_m, st.v_m_s, -40 * RAD, D(60), MU)
    assert res.radial_velocity_0_m_s < 0


def test_from_r_v_nu_ambiguous_ellipse_is_unsupported():
    # r = 1,2a y cos ν = −0,9: e² − 1,08e + 0,2 = 0 ⇒ e ≈ 0,8427 y 0,2373, ambas elipses
    # válidas (1 + e cos ν > 0) con el mismo a: el enunciado no fija la cónica.
    a = D("1E7")
    r = D("1.2") * a
    v = (MU * (2 / r - 1 / a)).sqrt()
    nu = D(math.acos(-0.9))
    with pytest.raises(ControlError) as exc:
        OS.propagate_from_radius_speed_anomaly(r, v, nu, D(60), MU)
    assert _status(exc) == ControlStatus.UNSUPPORTED


def test_from_r_v_nu_ambiguity_detected_on_two_valid_roots():
    # r = a, ν = 90°: a·e² + 0·e + 0 = 0 ⇒ e = 0 (doble) ⇒ circular: no hay ν definida.
    a = D("1E7")
    v = (MU / a).sqrt()
    with pytest.raises(ControlError) as exc:
        OS.propagate_from_radius_speed_anomaly(a, v, 90 * RAD, D(60), MU)
    assert _status(exc) == ControlStatus.UNSUPPORTED


def test_from_r_v_nu_parabola_unsupported():
    r = D("1E7")
    v = (2 * MU / r).sqrt()
    with pytest.raises(ControlError) as exc:
        OS.propagate_from_radius_speed_anomaly(r, v, D("0.2"), D(60), MU)
    assert _status(exc) == ControlStatus.UNSUPPORTED


def test_from_r_v_nu_no_conic_invalid():
    # Elipse con r = 1,5a en ν = 90°: allí r = p = a(1 − e²) <= a, imposible.
    a = D("1E7")
    r = D("1.5") * a
    v = (MU * (2 / r - 1 / a)).sqrt()
    with pytest.raises(ControlError) as exc:
        OS.propagate_from_radius_speed_anomaly(r, v, 90 * RAD, D(60), MU)
    assert _status(exc) == ControlStatus.INVALID


# -- sombra con la línea de ápsides al Sol --------------------------------------------------

def _float_shadow(rp, ra, rb, mu):
    a = (rp + ra) / 2
    e = (ra - rp) / (ra + rp)
    p = a * (1 - e * e)
    h = math.sqrt(mu * p)

    def g(v):
        return p / (1 + e * math.cos(v)) * math.sin(v) - rb

    grid = [k * math.pi / 20000 for k in range(20001)]
    roots = [brentq(g, grid[k], grid[k + 1], xtol=1e-15)
             for k in range(20000) if g(grid[k]) * g(grid[k + 1]) < 0]

    def dt(v1, v2):
        return quad(lambda v: (p / (1 + e * math.cos(v))) ** 2 / h, v1, v2, epsabs=1e-12)[0]

    return roots, 2 * dt(0, roots[0]), dt(roots[1], 2 * math.pi - roots[1])


@pytest.mark.parametrize("rp,ra", [(6878e3, 11378e3), (7000e3, 7000e3), (6700e3, 42164e3),
                                   (8000e3, 9000e3)])
def test_shadow_vs_float_sampling_and_quadrature(rp, ra):
    rb = 6378e3
    res = OS.apse_line_shadow(D(rp), D(ra), D(rb), MU)
    assert res.verified
    roots, s_apo, s_peri = _float_shadow(rp, ra, rb, float(MU))
    assert len(roots) == 2
    assert abs(float(res.nu_b_rad) - roots[0]) < 1e-9
    assert abs(float(res.nu_c_rad) - roots[1]) < 1e-9
    assert abs(float(res.shadow_sun_at_apogee_s) - s_apo) < 1e-6
    assert abs(float(res.shadow_sun_at_perigee_s) - s_peri) < 1e-6


def test_shadow_circular_matches_eclipse_fraction():
    r, rb = D("7000E3"), D("6378E3")
    res = OS.apse_line_shadow(r, r, rb, MU)
    ecl = ground.eclipse_fraction(r - rb, D(0), rb, MU)
    assert abs(res.shadow_sun_at_apogee_s - ecl.duration_s) < D("1E-25") * ecl.duration_s
    assert abs(res.shadow_sun_at_perigee_s - ecl.duration_s) < D("1E-25") * ecl.duration_s


@pytest.mark.parametrize("rp,ra", [("6378E3", "8000E3"), ("6000E3", "8000E3"), ("9000E3", "8000E3")])
def test_shadow_domain(rp, ra):
    with pytest.raises(ControlError) as exc:
        OS.apse_line_shadow(D(rp), D(ra), D("6378E3"), MU)
    assert _status(exc) == ControlStatus.INVALID


def test_shadow_perigee_side_longer_than_apogee_side():
    res = OS.apse_line_shadow(D("6878E3"), D("11378E3"), D("6378E3"), MU)
    assert res.shadow_sun_at_perigee_s > res.shadow_sun_at_apogee_s


# -- extensiones de estado y elementos -----------------------------------------------------

def test_state_from_elements_h_equals_p_route():
    p = D("8E6")
    h = (MU * p).sqrt()
    kw = dict(inclination_rad=D("0.7"), raan_rad=D("1.1"), arg_perigee_rad=D("0.4"),
              true_anomaly_rad=D("2.0"))
    s1 = SV.state_from_elements(MU, D("0.2"), p_m=p, **kw)
    s2 = SV.state_from_elements(MU, D("0.2"), h_m2_s=h, **kw)
    assert all(abs(x - y) < D("1E-30") * D("1E7") for x, y in zip(s1.r_vec, s2.r_vec))
    assert abs(s2.h_km2_s * 10 ** 6 - h) < D("1E-30") * h
    # El perifocal tiene |r| = p/(1 + e cos ν) y z nula.
    rpf = (s2.r_perifocal[0] ** 2 + s2.r_perifocal[1] ** 2).sqrt()
    assert abs(rpf - s2.r_m) < D("1E-30") * s2.r_m


@pytest.mark.parametrize("extra", [dict(p_m=D("8E6"), h_m2_s=D("5E10")),
                                   dict(a_m=D("8E6"), h_m2_s=D("5E10")), dict()])
def test_state_from_elements_needs_exactly_one_size(extra):
    with pytest.raises(ControlError) as exc:
        SV.state_from_elements(MU, D("0.2"), D("0.7"), D("1.1"), D("0.4"), D("2.0"), **extra)
    assert _status(exc) == ControlStatus.INVALID


def test_elements_radial_velocity_and_periapsis():
    st = SV.state_from_elements(MU, D("0.4"), D("0.5"), D("0.3"), D("0.2"), D(0), a_m=D("1.2E7"))
    el = P.LB.elements_from_state(st.r_vec, st.v_vec, MU)
    assert el.verified
    assert abs(el.radial_velocity_km_s) < D("1E-30")  # en el perigeo
    assert abs(el.periapsis_km - D("1.2E7") * D("0.6") / 1000) < D("1E-30") * D(10 ** 4)
    st2 = SV.state_from_elements(MU, D("0.4"), D("0.5"), D("0.3"), D("0.2"), D("-1"),
                                 a_m=D("1.2E7"))
    assert P.LB.elements_from_state(st2.r_vec, st2.v_vec, MU).radial_velocity_km_s < 0


def test_radial_velocity_unavailable_fails_closed():
    st = SV.state_from_elements(MU, D("0.4"), D("0.5"), D("0.3"), D("0.2"), D(1), a_m=D("1.2E7"))
    el = P.LB.elements_from_state(st.r_vec, st.v_vec, MU)
    with pytest.raises(ControlError):
        dataclasses.replace(el, radial_velocity_m_s=None).radial_velocity_km_s


def test_propagated_state_unit_views_and_periapsis():
    r0 = (D("7E6"), D("1E6"), D("2E5"))
    v0 = (D("-500"), D("7600"), D("900"))
    res = SV.propagate_state(r0, v0, D(2000), MU)
    assert abs(res.chi_sqrt_km * D(1000).sqrt() - res.chi) < D("1E-40")
    assert res.alpha_1_km == res.alpha * 1000
    el = P.LB.elements_from_state(r0, v0, MU)
    assert abs(res.periapsis_km - el.periapsis_km) < D("1E-30") * el.periapsis_km
    assert abs(res.radial_velocity_0_km_s - el.radial_velocity_km_s) < D("1E-35")


# -- parser y wrappers ----------------------------------------------------------------------

def test_parser_hr_and_angular_momentum():
    assert S.parse("3 hr", "time") == S.parse("3 h", "time") == D(10800)
    assert S.parse("19646.883 km^2/s", "specific_angular_momentum") == D("19646883000")
    with pytest.raises(ControlError):
        S.parse("5 km/s", "specific_angular_momentum")


_MU = "3.986004418E5 km^3/s^2"


@pytest.mark.parametrize("kw", [
    dict(a="15300 km"),
    dict(a="15300 km", e="0.37", r_perigee="9600 km", r_apogee="21000 km"),
    dict(),
])
def test_ellipse_wrapper_inputs(kw):
    with pytest.raises(ControlError) as exc:
        P.tiempo_entre_anomalias(mu=_MU, true_anomaly_0="0 deg", true_anomaly="120 deg", **kw)
    assert _status(exc) == ControlStatus.INVALID
    with pytest.raises(ControlError):
        P.anomalia_tras(mu=_MU, true_anomaly_0="0 deg", elapsed="1 h", **kw)


def test_ellipse_wrapper_apsides_equals_a_e():
    by_aps = P.tiempo_entre_anomalias(mu=_MU, r_perigee="9600 km", r_apogee="21000 km",
                                      true_anomaly_0="10 deg", true_anomaly="200 deg")
    by_ae = P.tiempo_entre_anomalias(mu=_MU, a="15300 km", e=str(D(11400) / D(30600)),
                                     true_anomaly_0="10 deg", true_anomaly="200 deg")
    assert abs(by_aps.dt_s - by_ae.dt_s) < D("1E-25")


@pytest.mark.parametrize("kw", [
    dict(a="-20000 km"),
    dict(a="-20000 km", e="1.5", v_perigee="15 km/s"),
    dict(v_perigee="15 km/s"),
    dict(altitude_perigee="300 km", body_radius="6378 km"),
])
def test_hyperbola_wrapper_inputs(kw):
    with pytest.raises(ControlError) as exc:
        P.tiempo_hiperbolico(mu=_MU, true_anomaly_0="0 deg", true_anomaly="50 deg", **kw)
    assert _status(exc) == ControlStatus.INVALID
    with pytest.raises(ControlError):
        P.anomalia_tras_hiperbola(mu=_MU, true_anomaly_0="0 deg", elapsed="1 h", **kw)


def test_hyperbola_wrapper_perigee_equals_a_e():
    hyp = P.hiperbola_desde_estado(mu=_MU, speed="15 km/s", flight_path_angle="0 deg",
                                   r="6678.1 km")
    t1 = P.tiempo_hiperbolico(mu=_MU, v_perigee="15 km/s", r_perigee="6678.1 km",
                              true_anomaly_0="0 deg", true_anomaly="100 deg")
    t2 = P.tiempo_hiperbolico(mu=_MU, a=f"{hyp.a_m} m", e=str(hyp.e),
                              true_anomaly_0="0 deg", true_anomaly="100 deg")
    assert abs(t1.dt_s - t2.dt_s) < D("1E-25")


def test_shadow_wrapper_radius_and_altitude_agree():
    a = P.sombra_linea_apsides(mu=_MU, body_radius="6378 km", altitude_perigee="500 km",
                               altitude_apogee="5000 km")
    b = P.sombra_linea_apsides(mu=_MU, body_radius="6378 km", r_perigee="6878 km",
                               r_apogee="11378 km")
    assert a.nu_b_rad == b.nu_b_rad and a.shadow_sun_at_perigee_s == b.shadow_sun_at_perigee_s


def test_e0_roundtrip_with_unrounded_elements_recovers_state():
    """El ida-y-vuelta de E0 (orbital-mechanics.space) con elementos sin redondear (no cuenta para la regla 11)."""
    mu = D("3.986E14")
    r = (D("1E6"), D("5E6"), D("7E6"))
    v = (D(3000), D(4000), D(5000))
    el = P.LB.elements_from_state(r, v, mu)
    st = SV.state_from_elements(mu, el.e, el.inclination_rad, el.raan_rad, el.arg_perigee_rad,
                                el.true_anomaly_rad, h_m2_s=el.h)
    assert all(abs(a - b) < D("1E-30") * D("1E7") for a, b in zip(st.r_vec, r))
    assert all(abs(a - b) < D("1E-30") * D("1E4") for a, b in zip(st.v_vec, v))
