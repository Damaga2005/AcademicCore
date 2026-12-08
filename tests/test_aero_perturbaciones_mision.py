# SPDX-License-Identifier: MIT
"""AE perturbaciones (J2, J2,2, tercer cuerpo), repetición sol-síncrona, estrategias de cambio
de plano, fase coorbital y salida tangente: dominio, bordes y oráculos independientes.

Los oráculos son código aparte en coma flotante (``math``), con tolerancias relativas de
1E-9 (doble precisión con unas pocas operaciones encadenadas). No prueban corrección
general: contrastan el motor Decimal con otra implementación en los puntos nombrados.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_pi
from academic_core.domain.circuits.orbital import mission as MS
from academic_core.domain.circuits.orbital import orbit_design as OD
from academic_core.domain.circuits.orbital import perturbations as PT
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import statement as S

MU = D("398600.4415E9")
RE = D("6378137")
J2 = D("1082E-6")
REL = 1e-9


def _rad(deg: float) -> D:
    return D(repr(math.radians(deg)))


def _close(a, b, rel=REL):
    return math.isclose(float(a), float(b), rel_tol=rel, abs_tol=0.0)


# -- J2 norte-sur ---------------------------------------------------------------------------

def test_j2_matches_float_derivative_of_potential():
    r = 7000e3
    res = PT.j2_north_south(MU, RE, J2, D(7000000))
    mu, re, j2 = float(MU), float(RE), float(J2)

    def u(lat):  # U2 = μ/r J2 (R/r)² (3 sin²δ − 1)/2, otra escritura
        s = math.sin(lat)
        return mu / r * j2 * (re / r) ** 2 * (1.5 * s * s - 0.5)

    for deg in (10.0, 45.0, -70.0):
        lat, h = math.radians(deg), 1e-6
        a_ns = -(u(lat + h) - u(lat - h)) / (2 * h) / r
        assert _close(res.acceleration_m_s2(_rad(deg)), a_ns, 1e-7)
    assert res.verified


def test_j2_zero_at_equator_and_poles_and_extreme_at_45():
    res = PT.j2_north_south(MU, RE, J2, D(7000000))
    for deg in (0, 90, -90):
        assert abs(res.acceleration_m_s2(_rad(deg))) < D("1E-15")
    assert _close(res.acceleration_m_s2(_rad(45)), res.coefficient_m_s2 / 2, 1e-12)
    assert res.acceleration_m_s2(_rad(30)) < 0 < res.acceleration_m_s2(_rad(-30))


@pytest.mark.parametrize("bad", [D(6378137), D(6000000)])
def test_j2_rejects_orbit_inside_body(bad):
    with pytest.raises(ControlError) as e:
        PT.j2_north_south(MU, RE, J2, bad)
    assert e.value.status == ControlStatus.INVALID


def test_j2_rejects_non_decimal_and_non_positive():
    for args in ((1.0, RE, J2, D(7E6)), (MU, RE, D(0), D(7E6)), (MU, RE, J2, D("NaN"))):
        with pytest.raises(ControlError):
            PT.j2_north_south(*args)


# -- J2,2 este-oeste --------------------------------------------------------------------------

def test_j22_equilibria_spacing_and_range():
    for lam in (D(0), _rad(-14.9), _rad(45), _rad(-90), _rad(359)):
        res = PT.j22_east_west(MU, RE, D("1.816E-6"), lam, D("42164E3"))
        eq = res.equilibrium_longitudes_deg
        assert len(eq) == 4 and list(eq) == sorted(eq)
        assert all(D(0) <= x < D(360) for x in eq)
        for a, b in zip(eq, eq[1:]):
            assert abs(b - a - 90) < D("1E-30")
        assert D(-45) <= res.equilibrium_longitude_mod90_deg < D(45)


def test_j22_latitude_scales_with_cos_and_pole_rejected():
    r = D("42164E3")
    eq = PT.j22_east_west(MU, RE, D("1.816E-6"), D(0), r, D(0))
    lat = PT.j22_east_west(MU, RE, D("1.816E-6"), D(0), r, _rad(60))
    assert _close(lat.coefficient_m_s2, eq.coefficient_m_s2 * D("0.5"), 1e-12)
    with pytest.raises(ControlError):
        PT.j22_east_west(MU, RE, D("1.816E-6"), D(0), r, decimal_pi() / 2)


def test_j22_matches_float_formula():
    r, j22, lam22 = 42164e3, 1.816e-6, math.radians(-14.9)
    res = PT.j22_east_west(MU, RE, D("1.816E-6"), _rad(-14.9), D("42164E3"))
    for deg in (0.0, 30.0, 200.0):
        lon = math.radians(deg)
        ref = -6 * float(MU) * j22 * float(RE) ** 2 / r ** 4 * math.sin(2 * (lon - lam22))
        assert _close(res.acceleration_m_s2(_rad(deg)), ref, 1e-9)


# -- tercer cuerpo ----------------------------------------------------------------------------

def test_third_body_float_oracle_outer_and_inner():
    mu = 3.3365e15
    for rb, re in ((3 * 149.6e9, 149.6e9), (0.723 * 149.6e9, 149.6e9)):
        res = PT.third_body_max_perturbation(D(repr(mu)), D(repr(rb)), D(repr(re)), D("42200E3"))
        d = abs(rb - re)
        ref = mu * (1 / (d - 42200e3) ** 2 - 1 / d ** 2)
        assert _close(res.max_acceleration_m_s2, ref, 1e-6)
        assert res.far_side_acceleration_m_s2 < res.max_acceleration_m_s2
        # La malla contiene la configuración alineada: su máximo es el cerrado.
        assert _close(res.grid_max_acceleration_m_s2, res.max_acceleration_m_s2, 1e-25)
        assert res.verified


def test_third_body_rejects_satellite_beyond_body():
    with pytest.raises(ControlError) as e:
        PT.third_body_max_perturbation(D(1E15), D(2E11), D("1.5E11"), D("5E10"))
    assert e.value.status == ControlStatus.INVALID


def test_tercer_cuerpo_mu_or_mass_exclusive():
    kw = dict(body_orbit_radius="3 AU", earth_orbit_radius="1 AU", satellite_radius="42200 km",
              au="149.6E6 km")
    with pytest.raises(ControlError):
        P.perturbacion_tercer_cuerpo(mu_body="3.3365E6 km^3/s^2", body_mass="5E25 kg", **kw)
    with pytest.raises(ControlError):
        P.perturbacion_tercer_cuerpo(body_mass="5E25 kg", **kw)
    a = P.perturbacion_tercer_cuerpo(mu_body="3.3365E6 km^3/s^2", **kw)
    b = P.perturbacion_tercer_cuerpo(body_mass="5E25 kg",
                                     gravitational_constant="6.673E-20 km^3/kg/s^2", **kw)
    assert a.max_acceleration_m_s2 == b.max_acceleration_m_s2


def test_gravitational_constant_units():
    assert S.parse("6.673E-20 km^3/kg/s^2", "gravitational_constant") == D("6.673E-11")
    assert S.parse("6.673E-11 m^3/kg/s^2", "gravitational_constant") == D("6.673E-11")
    with pytest.raises(ControlError):
        S.parse("6.673E-11 km^3/s^2", "gravitational_constant")


# -- repetición sol-síncrona ------------------------------------------------------------------

def test_repeat_sso_float_oracle():
    te, tes = 86164.0, 365.25 * 86400
    res = OD.repeat_sun_synchronous(14, 1, D(86164), D("31557600"), MU, RE, J2)
    t = 1 * te * tes / (14 * (tes - te))
    a = (float(MU) * (t / (2 * math.pi)) ** 2) ** (1 / 3)
    n = math.sqrt(float(MU) / a ** 3)
    cos_i = -(2 * math.pi / tes) / (1.5 * n * float(J2) * (float(RE) / a) ** 2)
    assert _close(res.period_s, t) and _close(res.a_m, a)
    assert _close(res.inclination_deg, math.degrees(math.acos(cos_i)))
    assert res.verified


def test_repeat_sso_unsupported_when_too_high():
    with pytest.raises(ControlError) as e:  # ~1 vuelta al día: geosíncrona, sin SSO posible
        OD.repeat_sun_synchronous(1, 1, D(86164), D("31557600"), MU, RE, J2)
    assert e.value.status == ControlStatus.UNSUPPORTED


@pytest.mark.parametrize("j,k", [(0, 1), (1, 0), (True, 1), (14.0, 1)])
def test_repeat_sso_rejects_bad_counts(j, k):
    with pytest.raises(ControlError):
        OD.repeat_sun_synchronous(j, k, D(86164), D("31557600"), MU, RE, J2)


def test_repeat_sso_rejects_year_not_longer_than_day():
    with pytest.raises(ControlError):
        OD.repeat_sun_synchronous(14, 1, D(86164), D(86164), MU, RE, J2)


# -- estrategias de cambio de plano -----------------------------------------------------------

def test_strategies_zero_plane_change_and_descending():
    r1, r2 = D(6563137), D(6778137)
    res = MS.plane_change_strategies(r1, r2, MU, D(0))
    assert res.total_plane_first_m_s == res.hohmann.dv_total_m_s == res.total_plane_last_m_s
    down = MS.plane_change_strategies(r2, r1, MU, _rad(10))
    assert down.plane_at_r1.dv_m_s < down.plane_at_r2.dv_m_s  # gira mejor arriba (r1 aquí)
    assert down.verified


def test_strategies_float_oracle():
    r1, r2, di = 6563137.0, 6778137.0, math.radians(25.8)
    res = MS.plane_change_strategies(D(6563137), D(6778137), MU, _rad(25.8))
    mu = float(MU)
    v1, v2 = math.sqrt(mu / r1), math.sqrt(mu / r2)
    a = (r1 + r2) / 2
    hoh = (math.sqrt(mu * (2 / r1 - 1 / a)) - v1) + (v2 - math.sqrt(mu * (2 / r2 - 1 / a)))
    assert _close(res.total_plane_first_m_s, 2 * v1 * math.sin(di / 2) + hoh)
    assert _close(res.total_plane_last_m_s, hoh + 2 * v2 * math.sin(di / 2))
    assert res.combined.dv_total_m_s <= res.total_plane_last_m_s


# -- fase coorbital ---------------------------------------------------------------------------

def test_phasing_float_oracle_and_raise_when_target_behind():
    r, n = 6778137.0, 15
    t = 2 * math.pi * math.sqrt(r ** 3 / float(MU))
    for lead, direction in ((90.0, "lower"), (-90.0, "raise")):
        res = MS.coorbital_phasing(D(6778137), MU, _rad(lead), n, RE)
        tt = t * (360 * n - lead) / (360 * n)
        a = (float(MU) * (tt / (2 * math.pi)) ** 2) ** (1 / 3)
        assert res.direction == direction
        assert _close(res.transfer_period_s, tt) and _close(res.a_transfer_m, a)
        assert _close(res.dv_total_m_s,
                      2 * abs(math.sqrt(float(MU) / r) - math.sqrt(float(MU) * (2 / r - 1 / a))), 1e-7)
        assert res.verified


def test_phasing_rejects_zero_lead_too_large_lead_and_crash():
    with pytest.raises(ControlError):
        MS.coorbital_phasing(D(6778137), MU, D(0), 3)
    with pytest.raises(ControlError):
        MS.coorbital_phasing(D(6778137), MU, _rad(360 * 2), 2)
    with pytest.raises(ControlError) as e:  # una sola vuelta para 300°: elipse dentro de la Tierra
        MS.coorbital_phasing(D(6778137), MU, _rad(300), 1, RE)
    assert e.value.status == ControlStatus.INVALID
    with pytest.raises(ControlError):
        MS.coorbital_phasing(D(6778137), MU, _rad(10), 0)


# -- salida tangente --------------------------------------------------------------------------

MU_SUN = D("1.3271E20")
AU_M = D("149.6E9")


def test_tangential_hohmann_matches_hohmann_alrededor():
    res = MS.tangential_departure(MU_SUN, AU_M, D("5.2") * AU_M)
    ref = P.hohmann_alrededor(mu="1.3271E11 km^3/s^2", r1="1 AU", r2="5.2 AU", au="149.6E6 km")
    assert abs(res.time_of_flight_s - ref.transfer_time_s) <= ref.transfer_time_s * D("1E-30")
    assert res.hohmann and res.theta_arrival_deg == 180


def test_tangential_float_oracle():
    mu, r1, r2, vinf = 1.3271e20, 149.6e9, 5.2 * 149.6e9, 10.5e3
    res = MS.tangential_departure(MU_SUN, AU_M, D("5.2") * AU_M, D(10500))
    v = math.sqrt(mu / r1) + vinf
    a = 1 / (2 / r1 - v * v / mu)
    e = 1 - r1 / a
    th = math.acos((a * (1 - e * e) / r2 - 1) / e)
    ea = 2 * math.atan(math.sqrt((1 - e) / (1 + e)) * math.tan(th / 2))
    tof = (ea - e * math.sin(ea)) / math.sqrt(mu / a ** 3)
    assert _close(res.a_m, a) and _close(res.e, e)
    assert _close(res.theta_arrival_rad, th) and _close(res.time_of_flight_s, tof, 1e-8)


def test_tangential_domain():
    with pytest.raises(ControlError) as e:  # hacia dentro: no soportado
        MS.tangential_departure(MU_SUN, AU_M, D("0.7") * AU_M)
    assert e.value.status == ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as e:  # V∞ corto: no llega
        MS.tangential_departure(MU_SUN, AU_M, D("5.2") * AU_M, D(5000))
    assert e.value.status == ControlStatus.INVALID
    with pytest.raises(ControlError) as e:  # hiperbólica respecto al Sol
        MS.tangential_departure(MU_SUN, AU_M, D("5.2") * AU_M, D(20000))
    assert e.value.status == ControlStatus.UNSUPPORTED
    res = MS.tangential_departure(MU_SUN, AU_M, D("5.2") * AU_M, D(10500))
    with pytest.raises(ControlError):
        res.a_au  # sin UA del enunciado


def test_j22_mod90_boundary_maps_45_to_minus_45():
    """[−45°, 45°): λ2,2 = 45° (o 135°, −135°) se representa como −45°."""
    for text in ("45 deg", "135 deg", "-135 deg"):
        res = PT.j22_east_west(MU, RE, D("1.816E-6"), S.parse(text, "angle"), D("42164E3"))
        assert res.equilibrium_longitude_mod90_deg == D(-45)


def test_phasing_rejects_ellipse_with_perigee_inside_body_but_positive():
    """N = 1, φ = 90°: 2a − r ≈ 4400 km > 0 pero < R⊕: la elipse corta la Tierra."""
    with pytest.raises(ControlError) as e:
        MS.coorbital_phasing(D(6778137), MU, _rad(90), 1, RE)
    assert e.value.status == ControlStatus.INVALID and "corta el cuerpo" in str(e.value)
    assert MS.coorbital_phasing(D(6778137), MU, _rad(90), 1).other_apsis_m > 0  # sin R: no se comprueba


def test_tangential_short_v_inf_reports_aphelion():
    with pytest.raises(ControlError) as e:
        MS.tangential_departure(MU_SUN, AU_M, D("5.2") * AU_M, D(5000))
    assert "afelio" in str(e.value)
