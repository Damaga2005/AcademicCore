# SPDX-License-Identifier: MIT
"""Segunda capa orbital: LVDT numérico, OD multimedida con estaciones rotantes, Pc con
covarianza propagada, estructuras básicas y Prandtl-Meyer. Oráculos float/scipy."""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest
from scipy.integrate import quad, solve_ivp

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO
from academic_core.domain.circuits.orbital.orbit_state import gmst_deg

MU = D("398600441800000")
MU_F = 398600441800000.0
RE = D(6371000)


def _two_body_rhs(t, y):
    r = y[:3]
    rn = np.linalg.norm(r)
    return np.concatenate([y[3:], -MU_F * r / rn ** 3])


def _prop_float(r0, v0, dt):
    sol = solve_ivp(_two_body_rhs, (0, dt), np.concatenate([r0, v0]),
                    rtol=1e-12, atol=1e-9, method="DOP853")
    return sol.y[:3, -1], sol.y[3:, -1]


def _lvlh_float(r_c, v_c):
    x = r_c / np.linalg.norm(r_c)
    z = np.cross(r_c, v_c)
    z = z / np.linalg.norm(z)
    y = np.cross(z, x)
    return np.column_stack([x, y, z])


def test_lvdt_circular_reproduce_cw():
    a = float(RE + D(500000))
    vc = math.sqrt(MU_F / a)
    n = D(str(math.sqrt(MU_F / a ** 3)))
    rel_r0 = (D(100), D(-50), D(30))
    rel_v0 = (D("0.2"), D("-0.1"), D("0.05"))
    r_lin, v_lin = AO.lvdt_propagate((D(str(a)), D(0), D(0)), (D(0), D(str(vc)), D(0)),
                                     rel_r0, rel_v0, dt_s=D(900), mu_m3_s2=MU,
                                     step_s=D(15), linearized=True)
    r_cw, v_cw = AO.clohessy_wiltshire_state(rel_r0, rel_v0, dt_s=D(900),
                                             mean_motion_rad_s=n)
    scale = max(abs(float(x)) for x in r_cw)
    for got, exp in zip(r_lin, r_cw):
        assert abs(float(got) - float(exp)) < 2e-3 * scale


def test_lvdt_exacto_eliptico_contra_float():
    a, e = 7000000.0, 0.2
    rp = a * (1 - e)
    vp = math.sqrt(MU_F * (1 + e) / (a * (1 - e)))
    r_ref, v_ref = np.array([rp, 0.0, 0.0]), np.array([0.0, vp, 0.0])
    q0 = _lvlh_float(r_ref, v_ref)
    rel_r0 = np.array([500.0, 200.0, -100.0])
    rel_v0 = np.array([0.3, -0.2, 0.1])
    r_dep0 = r_ref + q0 @ rel_r0
    # rel_v0 es d/dt de los componentes LVLH (marco rotante): la velocidad inercial
    # relativa es Q·(rel_v0 + Ω×rel_r0), con Ω = h/r^2 en el eje z al perigeo.
    omega0 = np.linalg.norm(np.cross(r_ref, v_ref)) / np.linalg.norm(r_ref) ** 2
    v_dep0 = v_ref + q0 @ (rel_v0 + np.cross([0.0, 0.0, omega0], rel_r0))
    r_ref_t, v_ref_t = _prop_float(r_ref, v_ref, 1800.0)
    r_dep_t, _ = _prop_float(r_dep0, v_dep0, 1800.0)
    q_t = _lvlh_float(r_ref_t, v_ref_t)
    rel_expected = q_t.T @ (r_dep_t - r_ref_t)
    r_eng, _v_eng = AO.lvdt_propagate(
        tuple(D(str(x)) for x in r_ref), tuple(D(str(x)) for x in v_ref),
        tuple(D(str(x)) for x in rel_r0), tuple(D(str(x)) for x in rel_v0),
        dt_s=D(1800), mu_m3_s2=MU, step_s=D(10), linearized=False)
    got = np.array([float(x) for x in r_eng])
    assert np.linalg.norm(got - rel_expected) < 0.02 * np.linalg.norm(rel_expected) + 0.5


def test_lvdt_lineal_cerca_de_exacto():
    a = float(RE + D(400000))
    vc = math.sqrt(MU_F / a)
    args = ((D(str(a)), D(0), D(0)), (D(0), D(str(vc)), D(0)),
            (D(10), D(-5), D(3)), (D("0.01"), D("-0.005"), D("0.002")))
    r_lin, _ = AO.lvdt_propagate(*args, dt_s=D(600), mu_m3_s2=MU, step_s=D(15),
                                 linearized=True)
    r_exa, _ = AO.lvdt_propagate(*args, dt_s=D(600), mu_m3_s2=MU, step_s=D(15),
                                 linearized=False)
    scale = max(1.0, max(abs(float(x)) for x in r_exa))
    for gl, ge in zip(r_lin, r_exa):
        assert abs(float(gl) - float(ge)) < 0.01 * scale + 0.05


def test_od_general_multimedida():
    # Verdad float: circular ecuatorial. La rotación de estación usa gmst_deg (ya validado
    # contra SOFA en otro ítem); las fórmulas de medida se generan aquí en float.
    a = float(RE + D(500000))
    vc = math.sqrt(MU_F / a)
    n = math.sqrt(MU_F / a ** 3)
    epoch_jd = D("2460311.0")
    stations_ecef = []
    for lat_deg, lon_deg in ((0.0, 0.0), (35.0, 120.0), (-25.0, -100.0)):
        lat, lon = math.radians(lat_deg), math.radians(lon_deg)
        stations_ecef.append(np.array([6371000 * math.cos(lat) * math.cos(lon),
                                       6371000 * math.cos(lat) * math.sin(lon),
                                       6371000 * math.sin(lat)]))
    meas = []
    kinds = ["range", "range", "range_rate", "azimuth", "elevation", "range",
             "range_rate", "azimuth", "elevation", "range", "range_rate", "azimuth"]
    for k, kind in enumerate(kinds):
        t = 500.0 * k
        s_ecef = stations_ecef[k % 3]
        gmst = math.radians(float(gmst_deg(epoch_jd + D(str(t)) / D(86400))))
        rot = np.array([[math.cos(gmst), -math.sin(gmst), 0],
                        [math.sin(gmst), math.cos(gmst), 0], [0, 0, 1.0]])
        s_eci = rot @ s_ecef
        r_t = np.array([a * math.cos(n * t), a * math.sin(n * t), 0.0])
        v_t = np.array([-a * n * math.sin(n * t), a * n * math.cos(n * t), 0.0])
        rel = r_t - s_eci
        rng = np.linalg.norm(rel)
        if kind == "range":
            val = rng
        elif kind == "range_rate":
            val = float(rel @ v_t / rng)
        else:
            rel_ecef = rot.T @ rel
            lat = math.atan2(s_ecef[2], math.hypot(s_ecef[0], s_ecef[1]))
            lon = math.atan2(s_ecef[1], s_ecef[0])
            east = np.array([-math.sin(lon), math.cos(lon), 0.0])
            north = np.array([-math.sin(lat) * math.cos(lon), -math.sin(lat) * math.sin(lon),
                              math.cos(lat)])
            up = np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon),
                           math.sin(lat)])
            if kind == "azimuth":
                val = math.atan2(rel_ecef @ east, rel_ecef @ north) % (2 * math.pi)
            else:
                val = math.asin(rel_ecef @ up / rng)
        meas.append((kind, tuple(D(str(x)) for x in s_ecef), D(str(t)), D(str(val))))
    out = AO.batch_od_general(
        measurements=tuple(meas),
        initial_r_m=(D(str(a + 200.0)), D(150), D(-100)),
        initial_v_m_s=(D("0.15"), D(str(vc - 0.1)), D("0.06")),
        epoch_jd=epoch_jd, mu_m3_s2=MU)
    r_true = np.array([a, 0.0, 0.0])
    v_true = np.array([0.0, vc, 0.0])
    assert np.linalg.norm(np.array([float(x) for x in out.r_vec_m]) - r_true) < 2.0
    assert np.linalg.norm(np.array([float(x) for x in out.v_vec_m_s]) - v_true) < 2e-3


def _stm_float(r0, v0, dt):
    phi = np.zeros((6, 6))
    base_r, base_v = _prop_float(r0, v0, dt)
    steps = [1.0, 1.0, 1.0, 1e-3, 1e-3, 1e-3]
    state0 = np.concatenate([r0, v0])
    for k in range(6):
        pert = state0.copy()
        pert[k] += steps[k]
        rp, vp = _prop_float(pert[:3], pert[3:], dt)
        phi[:, k] = (np.concatenate([rp, vp]) - np.concatenate([base_r, base_v])) / steps[k]
    return phi, base_r, base_v


def test_pc_encuentro_con_covarianza_propagada():
    # Encuentro construido hacia atrás: en t=600 ambos están a 150 m en el plano de
    # encuentro con velocidad relativa de ~5 m/s; se propagan a t=0 en float y el motor
    # debe llevarlos de vuelta y dar la misma Pc que la integral float en el encuentro.
    a = float(RE + D(500000))
    vc = math.sqrt(MU_F / a)
    th_e = math.radians(40.0)
    r_enc = np.array([a * math.cos(th_e), a * math.sin(th_e), 0.0])
    v_enc = np.array([-vc * math.sin(th_e), vc * math.cos(th_e), 0.0])
    r2_enc = r_enc + np.array([150.0 * math.cos(th_e), 150.0 * math.sin(th_e), 0.0])
    v2_enc = v_enc + np.array([3.0, -4.0, 2.0])
    r1_0, v1_0 = _prop_float(r_enc, v_enc, -600.0)
    r2_0, v2_0 = _prop_float(r2_enc, v2_enc, -600.0)
    cov6 = tuple(tuple(D(10000) if (i == j and i < 3) else (D("0.0001") if (i == j and i >= 3) else D(0))
                       for j in range(6)) for i in range(6))
    out = AO.collision_probability_at_encounter(
        state_primary=(tuple(D(str(x)) for x in r1_0), tuple(D(str(x)) for x in v1_0)),
        covariance_primary_6x6=cov6,
        state_secondary=(tuple(D(str(x)) for x in r2_0), tuple(D(str(x)) for x in v2_0)),
        covariance_secondary_6x6=cov6,
        dt_s=D(600), mu_m3_s2=MU, hard_body_radius_m=D(10))
    phi1, rp1, vp1 = _stm_float(r1_0, v1_0, 600.0)
    phi2, rp2, vp2 = _stm_float(r2_0, v2_0, 600.0)
    cov_np = np.diag([10000.0] * 3 + [0.0001] * 3)
    cp1 = phi1[:3] @ cov_np @ phi1[:3].T
    cp2 = phi2[:3] @ cov_np @ phi2[:3].T
    rel_r = rp1 - rp2
    rel_v = vp1 - vp2
    vhat = rel_v / np.linalg.norm(rel_v)
    seed = np.array([1.0, 0, 0]) if abs(vhat[0]) < 0.9 else np.array([0.0, 1, 0])
    e1 = seed - (seed @ vhat) * vhat; e1 /= np.linalg.norm(e1)
    e2 = np.cross(vhat, e1)
    proj = np.vstack([e1, e2])
    cov2d = proj @ (cp1 + cp2) @ proj.T
    b = proj @ rel_r
    inv = np.linalg.inv(cov2d)
    norm = 1 / (2 * math.pi * math.sqrt(np.linalg.det(cov2d)))

    def inner(theta):
        def f(rho):
            x = rho * np.array([math.cos(theta), math.sin(theta)]) - b
            return norm * math.exp(-0.5 * x @ inv @ x) * rho
        val, _ = quad(f, 0, 10, epsabs=1e-18, epsrel=1e-9, limit=100)
        return val

    expected, _ = quad(inner, 0, 2 * math.pi, epsabs=1e-14, epsrel=1e-8, limit=100)
    got = float(out.probability.probability)
    assert expected > 1e-6
    assert abs(got / expected - 1) < 0.05

def test_estructuras_y_prandtl_meyer():
    e_mod, inertia = 200e9, 1e-6
    pcr = AO.euler_buckling_load_n(youngs_modulus_pa=D(str(e_mod)),
                                   second_moment_m4=D(str(inertia)), length_m=D(2))
    assert abs(float(pcr) - math.pi ** 2 * e_mod * inertia / 4.0) < 1e-6 * float(pcr)
    f1 = AO.cantilever_beam_frequency_hz(
        youngs_modulus_pa=D(str(e_mod)), second_moment_m4=D(str(inertia)),
        density_kg_m3=D(2700), area_m2=D("0.002"), length_m=D(1))
    exp_f = (1.8751040687 ** 2 / (2 * math.pi)) * math.sqrt(
        e_mod * inertia / (2700 * 0.002 * 1.0))
    assert abs(float(f1) / exp_f - 1) < 1e-12
    t_wall = AO.thin_wall_vessel_thickness_m(pressure_pa=D("2E6"), radius_m=D("0.5"),
                                             allowable_stress_pa=D("5E8"))
    assert abs(float(t_wall) - 2e6 * 0.5 / 5e8) < 1e-15
    vm = AO.von_mises_mpa(s1_mpa=D(100), s2_mpa=D(0), s3_mpa=D(0))
    assert abs(float(vm) - 100.0) < 1e-12
    nu2 = AO.prandtl_meyer_rad(mach=D(2), gamma=D("1.4"))
    g = 1.4
    exp_nu = math.sqrt((g + 1) / (g - 1)) * math.atan(math.sqrt((g - 1) / (g + 1) * 3)) - math.atan(math.sqrt(3))
    assert abs(float(nu2) - exp_nu) < 1e-12
    m_back = AO.mach_from_prandtl_meyer_rad(nu_rad=nu2, gamma=D("1.4"))
    assert abs(float(m_back) - 2.0) < 1e-9
    with pytest.raises(ControlError):
        AO.prandtl_meyer_rad(mach=D("0.5"), gamma=D("1.4"))


def test_estructuras_ampliacion():
    # Placa simplemente apoyada (1,1): identidad float.
    f = AO.simply_supported_plate_frequency_hz(
        length_a_m=D("0.6"), length_b_m=D("0.4"), thickness_m=D("0.005"),
        density_kg_m3=D(2700), youngs_modulus_pa=D("70E9"), poisson_ratio=D("0.33"))
    flex_d = 70e9 * 0.005 ** 3 / (12 * (1 - 0.33 ** 2))
    exp_f = (math.pi / 2) * math.sqrt(flex_d / (2700 * 0.005)) * (1 / 0.36 + 1 / 0.16)
    assert abs(float(f) / exp_f - 1) < 1e-12
    # Columna excéntrica (secante): identidad float y límite e->0 = P/A.
    sig = AO.eccentric_column_max_stress_pa(
        load_n=D(10000), eccentricity_m=D("0.01"), section_area_m2=D("0.001"),
        outer_fiber_m=D("0.025"), radius_of_gyration_m=D("0.02"),
        youngs_modulus_pa=D("200E9"), length_m=D(1))
    arg = (1.0 / (2 * 0.02)) * math.sqrt(10000 / (200e9 * 0.001))
    exp_s = (10000 / 0.001) * (1 + (0.01 * 0.025 / 0.02 ** 2) / math.cos(arg))
    assert abs(float(sig) / exp_s - 1) < 1e-12
    sig0 = AO.eccentric_column_max_stress_pa(
        load_n=D(10000), eccentricity_m=D(0), section_area_m2=D("0.001"),
        outer_fiber_m=D("0.025"), radius_of_gyration_m=D("0.02"),
        youngs_modulus_pa=D("200E9"), length_m=D(1))
    assert float(sig0) == 1e7
    # Márgenes y combinada.
    assert abs(float(AO.margin_of_safety(allowable=D(500), applied=D(200),
                                         safety_factor=D("1.25"))) - 1.0) < 1e-15
    comb = AO.combined_axial_bending_stress(axial_force_n=D(10000),
                                            section_area_m2=D("0.001"),
                                            bending_moment_n_m=D(500),
                                            section_modulus_m3=D("0.0001"))
    assert abs(float(comb.max_stress_pa) - (1e7 + 5e6)) < 1e-6
    assert abs(float(comb.min_stress_pa) - (1e7 - 5e6)) < 1e-6
    # Goodman y pandeo externo (identidades float).
    ga = AO.goodman_allowable_alternating_mpa(endurance_limit_mpa=D(200),
                                             ultimate_strength_mpa=D(600),
                                             mean_stress_mpa=D(150))
    assert abs(float(ga) - 150.0) < 1e-12
    pcr = AO.cylinder_external_buckling_pressure_pa(youngs_modulus_pa=D("200E9"),
                                                    diameter_m=D("0.5"),
                                                    thickness_m=D("0.005"),
                                                    length_m=D(1))
    exp_p = 2.6 * 200e9 * (0.005 / 0.5) ** 2.5 / 2.0
    assert abs(float(pcr) / exp_p - 1) < 1e-12
