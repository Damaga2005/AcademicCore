# SPDX-License-Identifier: MIT
"""AE: armónico radial Jn,m, etapas idénticas, SoI con perturbación y repetición con J2.

Oráculos independientes del motor (no reutilizan su código):

- ``scipy.special.lpmv`` (con la fase de Condon-Shortley (−1)^m, que se quita
  aquí para comparar con la convención del enunciado);
- ``numpy.polynomial.legendre`` para los ceros de dᵐPn/dxᵐ;
- resultados conocidos: con J2 la gravedad radial aumenta en el ecuador,
  a_r = −(3/2)μJ2R²/r⁴ en δ = 0; ceros de P3,1 en sin²δ = 1/5; con σ = 0 el Δv de
  etapas idénticas no depende de N; límite N → ∞: −Isp·g0·ln(p_tot)/(1 + σ);
- fórmulas en coma flotante reescritas en el test.
"""

from __future__ import annotations

import math
from decimal import Decimal as D
from decimal import localcontext

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.orbit_design import earth_repeat_inclination
from academic_core.domain.circuits.orbital.perturbations import (
    radial_harmonic,
    soi_perturbation,
)
from academic_core.domain.circuits.orbital.rocket import identical_stages

MU, RE = D("398600.4415E9"), D("6378137")


@pytest.fixture(autouse=True)
def _prec():
    with localcontext() as ctx:
        ctx.prec = 50
        yield


def _rad(deg):
    return D(str(math.radians(deg)))


# -- armónico radial --------------------------------------------------------------------------

@pytest.mark.parametrize("n,m", [(2, 0), (3, 1), (4, 2), (5, 5), (8, 3), (12, 7)])
def test_legendre_against_scipy(n, m):
    special = pytest.importorskip("scipy.special")
    res = radial_harmonic(MU, RE, n, m, D("1E-6"), D("7E6"), D(0))
    for lat in (-80.0, -33.0, 0.0, 12.5, 61.0):
        x = math.sin(math.radians(lat))
        expected = (-1) ** m * float(special.lpmv(m, n, x))
        engine = float(res.acceleration_m_s2(_rad(lat), D(0)) / res.coefficient_m_s2)
        assert engine == pytest.approx(expected, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("n,m", [(3, 1), (6, 2), (9, 4), (15, 0)])
def test_zeros_against_numpy(n, m):
    leg = pytest.importorskip("numpy.polynomial.legendre")
    coeffs = [0] * n + [1]
    roots = sorted(r.real for r in leg.legroots(leg.legder(coeffs, m)) if abs(r.imag) < 1e-12)
    res = radial_harmonic(MU, RE, n, m, D("1E-6"), D("7E6"), D(0))
    engine = [math.sin(math.radians(float(z))) for z in res.zero_latitudes_deg]
    assert len(engine) == n - m
    assert engine == pytest.approx(roots, abs=1e-10)
    assert res.zero_at_poles == (m >= 1)


def test_j31_zeros_known():
    res = radial_harmonic(MU, RE, 3, 1, D("-1.72E-6"), D("6628137"), _rad(-1.0))
    expected = math.degrees(math.asin(math.sqrt(0.2)))
    assert [float(z) for z in res.zero_latitudes_deg] == pytest.approx([-expected, expected], abs=1e-12)


def test_zonal_j2_equator_known_result():
    """Con el signo del enunciado, J2 aumenta la atracción en el ecuador:
    a_r(δ = 0) = −(3/2)·μ·J2·R²/r⁴ (hacia dentro)."""
    r, j2 = 7.0e6, 1.0826e-3
    res = radial_harmonic(MU, RE, 2, 0, D("1.0826E-3"), D("7E6"))
    expected = -1.5 * float(MU) * j2 * float(RE) ** 2 / r ** 4
    assert float(res.acceleration_m_s2(D(0))) == pytest.approx(expected, rel=1e-12)


def test_tesseral_coefficient_float_oracle():
    r = 6378137.0 + 250e3
    expected = -4 * float(MU) * (-1.72e-6) * float(RE) ** 3 / r ** 5
    res = radial_harmonic(MU, RE, 3, 1, D("-1.72E-6"), D(str(r)), _rad(-1.0))
    assert float(res.coefficient_m_s2) == pytest.approx(expected, rel=1e-12)
    assert float(res.coefficient_km_s2) == pytest.approx(expected / 1000, rel=1e-12)


def test_longitude_factor():
    res = radial_harmonic(MU, RE, 3, 1, D("-1.72E-6"), D("6628137"), _rad(-1.0))
    lat = _rad(40.0)
    full = float(res.acceleration_m_s2(lat, _rad(-1.0)))
    assert float(res.acceleration_m_s2(lat, _rad(89.0))) == pytest.approx(0.0, abs=1e-15)
    assert float(res.acceleration_m_s2(lat, _rad(179.0))) == pytest.approx(-full, rel=1e-12)


@pytest.mark.parametrize("kw,status", [
    (dict(degree=1, order=0), ControlStatus.INVALID),
    (dict(degree=3, order=4), ControlStatus.INVALID),
    (dict(degree=3, order=-1), ControlStatus.INVALID),
    (dict(degree=3.0, order=1), ControlStatus.INVALID),
    (dict(degree=True, order=0), ControlStatus.INVALID),
    (dict(degree=61, order=0), ControlStatus.UNSUPPORTED),
    (dict(degree=3, order=1, coefficient=D(0)), ControlStatus.INVALID),
    (dict(degree=3, order=1, r_m=RE), ControlStatus.INVALID),
    (dict(degree=3, order=1, coefficient=D("NaN")), ControlStatus.INVALID),
])
def test_radial_domain(kw, status):
    args = dict(mu_m3_s2=MU, body_radius_m=RE, coefficient=D("1E-6"), r_m=D("7E6"))
    args.update(kw)
    with pytest.raises(ControlError) as e:
        radial_harmonic(**args)
    assert e.value.status == status


def test_radial_acceleration_latitude_domain():
    res = radial_harmonic(MU, RE, 3, 1, D("1E-6"), D("7E6"), D(0))
    with pytest.raises(ControlError):
        res.acceleration_m_s2(D(2))


def test_radial_wrapper_lambda_rules():
    base = dict(mu="398600 km^3/s^2", body_radius="6378 km", coefficient="1E-6", altitude="500 km")
    with pytest.raises(ControlError):
        P.perturbacion_radial_armonico(degree=3, order=1, **base)
    with pytest.raises(ControlError):
        P.perturbacion_radial_armonico(degree=3, order=0, lambda_nm="5 deg", **base)
    assert P.perturbacion_radial_armonico(degree=3, order=0, **base).verified


def test_radial_second_path_detects_wrong_coefficient(monkeypatch):
    """Fallo cerrado: si la derivada numérica no cuadra con la fórmula cerrada, INCONSISTENT."""
    from academic_core.domain.circuits.orbital import perturbations as PT
    real = PT._u_nm
    monkeypatch.setattr(PT, "_u_nm", lambda *a: real(*a) * D("1.001"))
    with pytest.raises(ControlError) as e:
        P.perturbacion_radial_armonico(mu="398600 km^3/s^2", body_radius="6378 km", degree=3, order=1,
                                       coefficient="1E-6", lambda_nm="0 deg", altitude="500 km")
    assert e.value.status == ControlStatus.INCONSISTENT


# -- etapas idénticas ---------------------------------------------------------------------------

@pytest.mark.parametrize("n", [1, 2, 3, 7])
def test_identical_stages_float_oracle(n):
    isp, g0, p, s = 350.0, 9.80665, 0.03, 0.1
    expected = isp * g0 * n * (math.log(1 + s) - math.log(s + p ** (1 / n)))
    res = identical_stages(D(350), D("9.80665"), D("0.03"), D("0.1"), n)
    assert float(res.delta_v_m_s) == pytest.approx(expected, rel=1e-12)
    assert res.verified


def test_identical_stages_single_is_tsiolkovsky():
    res = identical_stages(D(400), D("9.81"), D("0.02"), D("0.08"), 1)
    expected = 400 * 9.81 * math.log(1.08 / 0.10)
    assert float(res.delta_v_m_s) == pytest.approx(expected, rel=1e-12)


def test_identical_stages_sigma_zero_independent_of_n():
    vals = [identical_stages(D(300), D("9.81"), D("0.05"), D(0), n).delta_v_m_s for n in (1, 2, 5)]
    assert max(vals) - min(vals) < D("1E-40")


def test_identical_stages_limit_and_monotone():
    vals = [identical_stages(D(400), D("9.81"), D("0.02"), D("0.08"), n).delta_v_m_s for n in (1, 2, 3, 10, 100)]
    assert all(a < b for a, b in zip(vals, vals[1:]))
    limit = -400 * 9.81 * math.log(0.02) / 1.08
    big = float(identical_stages(D(400), D("9.81"), D("0.02"), D("0.08"), 1000).delta_v_m_s)
    assert big < limit and big == pytest.approx(limit, rel=1e-3)


@pytest.mark.parametrize("args,status", [
    ((D(400), D("9.81"), D(1), D("0.1"), 2), ControlStatus.INVALID),
    ((D(400), D("9.81"), D(0), D("0.1"), 2), ControlStatus.INVALID),
    ((D(400), D("9.81"), D("0.1"), D("-0.1"), 2), ControlStatus.INVALID),
    ((D(400), D("9.81"), D("0.1"), D("0.1"), 0), ControlStatus.INVALID),
    ((D(400), D("9.81"), D("0.1"), D("0.1"), True), ControlStatus.INVALID),
    ((D(0), D("9.81"), D("0.1"), D("0.1"), 2), ControlStatus.INVALID),
    ((D(400), D("9.81"), D("0.1"), D("0.1"), 1001), ControlStatus.UNSUPPORTED),
])
def test_identical_stages_domain(args, status):
    with pytest.raises(ControlError) as e:
        identical_stages(*args)
    assert e.value.status == status


def test_acceleration_unit_parsing():
    from academic_core.domain.circuits.orbital.statement import parse
    assert parse("9.81 m/s^2", "acceleration") == D("9.81")
    assert parse("0.00981 km/s^2", "acceleration") == D("9.81000")
    with pytest.raises(ControlError):
        parse("9.81 m/s", "acceleration")


# -- borde de la esfera de influencia -----------------------------------------------------------

def test_soi_perturbation_float_oracle():
    mu_e, mu_s, me, ms, d = 3.986e14, 1.3271e20, 6e24, 2e30, 149.6e9
    r = d * (me / ms) ** 0.4
    main = mu_e / r ** 2
    eff = mu_s / (d - r) ** 2 - mu_s / d ** 2
    res = soi_perturbation(D("3.986E14"), D("1.3271E20"), D("6E24"), D("2E30"), D("149.6E9"))
    assert float(res.soi_radius_m) == pytest.approx(r, rel=1e-12)
    assert float(res.main_acceleration_m_s2) == pytest.approx(main, rel=1e-12)
    assert float(res.effective_acceleration_m_s2) == pytest.approx(eff, rel=1e-9)
    assert float(res.relative_perturbation_percent) == pytest.approx(100 * eff / main, rel=1e-9)


def test_soi_perturbation_domain():
    with pytest.raises(ControlError):
        soi_perturbation(D("3.986E14"), D("1.3271E20"), D("2E30"), D("6E24"), D("149.6E9"))
    with pytest.raises(ControlError):
        soi_perturbation(D("3.986E14"), D(0), D("6E24"), D("2E30"), D("149.6E9"))


# -- repetición con J2 --------------------------------------------------------------------------

def _repeat_float(a, j, k, te, mu, re, j2):
    t = 2 * math.pi * math.sqrt(a ** 3 / mu)
    c = 3 * math.pi * j2 * re ** 2 / a ** 2
    out = []
    for target in (-2 * math.pi * k / j, 2 * math.pi * k / j):
        cos_i = (-2 * math.pi * t / te - target) / c
        if abs(cos_i) <= 1:
            out.append(math.degrees(math.acos(cos_i)))
    return t, sorted(out)


@pytest.mark.parametrize("a,j,k", [(7300e3, 478, 35), (7300e3, 493, 35), (7000e3, 15, 1), (6900e3, 31, 2)])
def test_repeat_float_oracle(a, j, k):
    t, incs = _repeat_float(a, j, k, 86164.0, float(MU), float(RE), 1.082e-3)
    try:
        res = earth_repeat_inclination(j, k, D(86164), D(str(a)), MU, RE, D("1.082E-3"))
    except ControlError as e:
        assert not incs and e.status == ControlStatus.INVALID
        return
    assert [float(i) for i in res.inclinations_deg] == pytest.approx(incs, abs=1e-8)
    assert float(res.period_s) == pytest.approx(t, rel=1e-12)
    assert float(res.repeat_period_s) == pytest.approx(j * t, rel=1e-12)


def test_repeat_no_solution_invalid():
    with pytest.raises(ControlError) as e:
        earth_repeat_inclination(13, 1, D(86164), D("7300E3"), MU, RE, D("1.082E-3"))
    assert e.value.status == ControlStatus.INVALID


def test_repeat_two_solutions_need_explicit_choice():
    """Con un J2 artificialmente grande caben las dos ramas; ``inclination_deg``
    se niega a elegir (fallo cerrado) e ``inclinations_deg`` da ambas."""
    res = earth_repeat_inclination(478, 35, D(86164), D("7300E3"), MU, RE, D("0.2"))
    assert len(res.inclinations_deg) == 2 and res.verified
    with pytest.raises(ControlError):
        res.inclination_deg


@pytest.mark.parametrize("args", [
    (0, 1, D(86164), D("7300E3"), MU, RE, D("1E-3")),
    (5, True, D(86164), D("7300E3"), MU, RE, D("1E-3")),
    (5, 1, D(86164), D("6000E3"), MU, RE, D("1E-3")),
    (5, 1, D(86164), D("7300E3"), MU, RE, D("1E-3"), D(1)),
    (5, 1, D(86164), D("7300E3"), MU, RE, D("1E-3"), D("-0.1")),
])
def test_repeat_domain(args):
    with pytest.raises(ControlError) as e:
        earth_repeat_inclination(*args)
    assert e.value.status == ControlStatus.INVALID


def test_repeat_rejects_a_inside_body_with_its_own_message():
    with pytest.raises(ControlError) as e:
        earth_repeat_inclination(5, 1, D(86164), D("6000E3"), MU, RE, D("1E-3"))
    assert "radio del cuerpo" in str(e.value)
