# SPDX-License-Identifier: MIT
"""Bloque orbital avanzado: fuerzas+RK4, bajo empuje, CW, colisión, OD, Walker, TLE-secular,
actitud, EPS/térmica y decaimiento. Oráculos float/scipy independientes (nunca el propio
motor). Sin caso oficial: no cambia ninguna puerta de certificación."""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest
from scipy.integrate import quad, solve_ivp

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO

MU = D("398600441800000")
MU_F = 398600441800000.0
RE = D(6371000)
J2 = D("0.00108263")


def test_rk4_circular_periodo():
    r0 = RE + D(500000)
    vc = math.sqrt(MU_F / float(r0))
    period = 2 * math.pi * float(r0) / vc
    model = AO.PerturbedAcceleration(mu_m3_s2=MU)
    out = AO.rk4_propagate(model, (r0, D(0), D(0)), (D(0), D(str(vc)), D(0)),
                           D(str(period)), D(10))
    rf = np.array([float(x) for x in out.r_vec_m])
    assert abs(np.linalg.norm(rf) - float(r0)) < 2.0  # radio conservado a ~m tras una vuelta con h=10 s
    assert abs(rf[0] - float(r0)) < 50.0


def test_j2_y_perturbaciones_contra_float():
    r = (7000000.0, 1000000.0, 2000000.0)
    rn = np.linalg.norm(r)
    coef = -1.5 * 0.00108263 * MU_F * 6371000.0 ** 2 / rn ** 5
    fxy = 1 - 5 * (r[2] / rn) ** 2
    fz = 3 - 5 * (r[2] / rn) ** 2
    exp = np.array([coef * r[0] * fxy, coef * r[1] * fxy, coef * r[2] * fz])
    got = AO.j2_acceleration_m_s2(tuple(D(str(x)) for x in r), mu_m3_s2=MU, j2=J2,
                                  body_radius_m=RE)
    for g, e in zip(got, exp):
        assert abs(float(g) - e) < 1e-12 * abs(e)
    # Arrastre y SRP: identidad vectorial float.
    vrel = np.array([100.0, -7500.0, 50.0])
    got_d = AO.drag_acceleration_m_s2(
        velocity_rel_atmosphere_m_s=tuple(D(str(x)) for x in vrel),
        density_kg_m3=D("1E-12"), ballistic_coefficient_kg_m2=D(120))
    exp_d = -(1e-12 / (2 * 120)) * np.linalg.norm(vrel) * vrel
    for g, e in zip(got_d, exp_d):
        assert abs(float(g) - e) < 1e-15
    got_s = AO.srp_acceleration_m_s2(sun_direction_unit=(D(1), D(0), D(0)),
                                     solar_pressure_1au_pa=D("4.54E-6"),
                                     cr_area_to_mass_m2_kg=D("0.01"))
    assert abs(float(got_s[0]) + 4.54e-8) < 1e-18 and got_s[1] == got_s[2] == 0
    # Tercer cuerpo: directo menos indirecto, float.
    rb = np.array([1.5e8 * 1000.0, 0.0, 0.0])
    mu_b = 1.32712440018e20
    d = rb - np.array(r)
    exp_t = mu_b * (d / np.linalg.norm(d) ** 3 - rb / np.linalg.norm(rb) ** 3)
    got_t = AO.third_body_acceleration_m_s2(tuple(D(str(x)) for x in r),
                                            body_position_m=tuple(D(str(x)) for x in rb),
                                            body_mu_m3_s2=D(str(mu_b)))
    for g, e in zip(got_t, exp_t):
        assert abs(float(g) - e) < 1e-9 * abs(e)


def test_rk4_j2_regresion_nodal_secular():
    # Nodo tras 1 día con RK4+J2 vs tasa secular float de primer orden (tol. 2%: quedan
    # los cortoperiódicos en la numérica, que es lo esperado físicamente).
    a = 6871000.0
    inc = math.radians(51.6)
    vc = math.sqrt(MU_F / a)
    r0 = (D(str(a)), D(0), D(0))
    v0 = (D(0), D(str(vc * math.cos(inc))), D(str(vc * math.sin(inc))))
    model = AO.PerturbedAcceleration(mu_m3_s2=MU, j2=J2, body_radius_m=RE)
    out = AO.rk4_propagate(model, r0, v0, D(86400), D(20))
    h0 = np.cross(np.array([a, 0, 0.0]), [0, vc * math.cos(inc), vc * math.sin(inc)])
    rf = np.array([float(x) for x in out.r_vec_m])
    vf = np.array([float(x) for x in out.v_vec_m_s])
    hf = np.cross(rf, vf)
    node0 = np.array([-h0[1], h0[0], 0.0])
    nodef = np.array([-hf[1], hf[0], 0.0])
    cosang = np.dot(node0, nodef) / (np.linalg.norm(node0) * np.linalg.norm(nodef))
    # El nodo retrocede: el ángulo con signo (z) debe ser negativo.
    sinang = np.dot(np.cross(node0, nodef), [0, 0, 1.0]) / (
        np.linalg.norm(node0) * np.linalg.norm(nodef))
    dang = math.degrees(math.atan2(sinang, cosang))
    n = math.sqrt(MU_F / a ** 3)
    p = a
    total_deg = -1.5 * math.degrees(n) * 86400 * 0.00108263 * (6371000.0 / p) ** 2 * math.cos(inc)
    assert total_deg < 0
    assert abs(dang - total_deg) < 0.02 * abs(total_deg)


def test_edelbaum_y_espiral():
    r1, r2 = RE + D(500000), RE + D(800000)
    dv = AO.edelbaum_delta_v(r1_m=r1, r2_m=r2, delta_inclination_rad=0, mu_m3_s2=MU)
    v1, v2 = math.sqrt(MU_F / float(r1)), math.sqrt(MU_F / float(r2))
    assert abs(float(dv) - abs(v2 - v1)) < 1e-9
    dv_i = AO.edelbaum_delta_v(r1_m=r1, r2_m=r1, delta_inclination_rad=D(str(math.radians(10))),
                               mu_m3_s2=MU)
    assert abs(float(dv_i) - v1 * math.sqrt(2 - 2 * math.cos(math.pi / 2 * math.radians(10)))) < 1e-6
    # Espiral con aceleración tangencial muy pequeña (0.001 m/s², ~14 vueltas): régimen
    # cuasi-circular, Δv numérico frente al límite de Edelbaum coplanar (tol. 3%).
    spiral = AO.low_thrust_spiral(r1_m=r1, r2_m=r1 + D(150000), mu_m3_s2=MU, thrust_n=D(1),
                                  mass_kg=D(1000), step_s=D(25), max_duration_s=D(300000))
    v_mid = math.sqrt(MU_F / float(r1 + D(150000)))
    assert abs(float(spiral.delta_v_m_s) / abs(v_mid - v1) - 1) < 0.03
    assert abs(float(spiral.final_radius_m) - float(r1 + D(150000))) < 3000.0


def _cw_float(r0, v0, dt, n):
    th = n * dt
    c, s = math.cos(th), math.sin(th)
    phi_rr = np.array([[4 - 3 * c, 0, 0], [6 * (s - th), 1, 0], [0, 0, c]])
    phi_rv = np.array([[s / n, 2 * (1 - c) / n, 0],
                       [2 * (c - 1) / n, (4 * s - 3 * th) / n, 0], [0, 0, s / n]])
    phi_vr = np.array([[3 * n * s, 0, 0], [6 * n * (c - 1), 0, 0], [0, 0, -n * s]])
    phi_vv = np.array([[c, 2 * s, 0], [-2 * s, 4 * c - 3, 0], [0, 0, c]])
    return phi_rr @ r0 + phi_rv @ v0, phi_vr @ r0 + phi_vv @ v0


def test_cw_periodo_y_rendezvous():
    a = RE + D(500000)
    n_f = math.sqrt(MU_F / float(a) ** 3)
    period = 2 * math.pi / n_f
    r, v = AO.clohessy_wiltshire_state((D(1000), D(0), D(0)), (D(0), D(0), D(0)),
                                       dt_s=D(str(period)), mean_motion_rad_s=D(str(n_f)))
    # Tras un período: x vuelve a 1000 y la deriva a lo largo es -6·2π·1000 (firma CW).
    assert abs(float(r[0]) - 1000) < 1e-3
    assert abs(float(r[1]) + 6 * 2 * math.pi * 1000) < 1e-2
    # Rendezvous: el objetivo se genera con el STM float; el motor debe recuperar Δv1.
    r0 = np.array([1000.0, -2000.0, 500.0])
    v0 = np.array([0.5, -1.0, 0.2])
    v0_req_true = np.array([2.0, 1.0, -0.5])
    rf, vf = _cw_float(r0, v0_req_true, 1000.0, n_f)
    out = AO.cw_rendezvous(tuple(D(str(x)) for x in r0), tuple(D(str(x)) for x in v0),
                           tuple(D(str(x)) for x in rf), tuple(D(str(x)) for x in vf),
                           dt_s=D(1000), mean_motion_rad_s=D(str(n_f)))
    assert abs(float(out.dv1_m_s) - np.linalg.norm(v0_req_true - v0)) < 1e-6
    assert float(out.dv2_m_s) < 1e-6


def test_colision_contra_integracion_float():
    cov = tuple(tuple(D(1000000) if i == j else D(0) for j in range(3)) for i in range(3))
    rel_r = (D(0), D(3000), D(100000))
    rel_v = (D(0), D(0), D(-10000))
    cp = AO.collision_probability(relative_position_m=rel_r, relative_velocity_m_s=rel_v,
                                  covariance_primary_m2=cov, covariance_secondary_m2=cov,
                                  hard_body_radius_m=D(10))
    # Oráculo float: integral polar de la gaussiana 2D con quad anidado (Σ = 2e6·I, media (0,3000)).
    sig2 = 2e6
    norm = 1 / (2 * math.pi * sig2)

    def inner(theta):
        def f(rho):
            x, y = rho * math.cos(theta), rho * math.sin(theta)
            return norm * math.exp(-((x ** 2 + (y - 3000.0) ** 2) / (2 * sig2))) * rho
        val, _ = quad(f, 0, 10, epsabs=1e-16, epsrel=1e-10, limit=100)
        return val

    expected, _ = quad(inner, 0, 2 * math.pi, epsabs=1e-12, epsrel=1e-9, limit=100)
    assert abs(float(cp.probability) / expected - 1) < 1e-3
    assert abs(float(cp.miss_distance_m) - 3000.0) < 1e-6
    # Cabeza contra cabeza (miss 0) da más que con miss de 50 km.
    cp0 = AO.collision_probability(relative_position_m=(D(0), D(0), D(100000)),
                                   relative_velocity_m_s=rel_v, covariance_primary_m2=cov,
                                   covariance_secondary_m2=cov, hard_body_radius_m=D(10))
    cp50 = AO.collision_probability(relative_position_m=(D(0), D(50000), D(100000)),
                                    relative_velocity_m_s=rel_v, covariance_primary_m2=cov,
                                    covariance_secondary_m2=cov, hard_body_radius_m=D(10))
    assert float(cp0.probability) > float(cp.probability) > float(cp50.probability)
    # Aproximación de objeto pequeño (Foster): Pc ≈ área/(2πσ²)·exp(−miss²/2σ²).
    approx = math.pi * 100 / (2 * math.pi * sig2) * math.exp(-3000.0 ** 2 / (2 * sig2))
    assert abs(float(cp.probability) / approx - 1) < 0.02


def test_od_rangos_sinteticos():
    # Verdad float: circular ecuatorial; el OD usa Kepler universal del motor (camino distinto).
    a = float(RE + D(500000))
    vc = math.sqrt(MU_F / a)
    n = math.sqrt(MU_F / a ** 3)
    rng = np.random.default_rng(7)
    stations, times = [], []
    for k in range(10):
        t = 400.0 * k
        times.append(t)
        # Estaciones fijas inerciales repartidas sobre la esfera (declarado en el motor).
        lat = math.radians(-50 + 11 * k)
        lon = math.radians(35 * k)
        stations.append(np.array([6371000 * math.cos(lat) * math.cos(lon),
                                  6371000 * math.cos(lat) * math.sin(lon),
                                  6371000 * math.sin(lat)]))
    measured = []
    for s, t in zip(stations, times):
        r_t = np.array([a * math.cos(n * t), a * math.sin(n * t), 0.0])
        measured.append(float(np.linalg.norm(r_t - s)))
    guess_r = tuple(D(str(a + 150.0)) for _ in range(1)) + (D(120), D(-80))
    guess_r = (D(str(a + 150.0)), D(120), D(-80))
    guess_v = (D("0.12"), D(str(vc - 0.08)), D("0.05"))
    out = AO.batch_orbit_determination(
        station_positions_m=tuple(tuple(D(str(x)) for x in s) for s in stations),
        measurement_times_s=tuple(D(str(t)) for t in times),
        measured_ranges_m=tuple(D(str(x)) for x in measured),
        initial_r_m=guess_r, initial_v_m_s=guess_v, mu_m3_s2=MU)
    r_true = np.array([a, 0.0, 0.0])
    v_true = np.array([0.0, vc, 0.0])
    assert np.linalg.norm(np.array([float(x) for x in out.r_vec_m]) - r_true) < 1.0
    assert np.linalg.norm(np.array([float(x) for x in out.v_vec_m_s]) - v_true) < 1e-3
    assert float(out.rms_residual_m) < 1e-3
    assert all(float(out.covariance[i][i]) > 0 for i in range(6))


def test_walker_generacion_y_cobertura():
    inc = D(str(math.radians(53)))
    sats = AO.walker_constellation(total_satellites=24, num_planes=6,
                                   altitude_m=D(550000), inclination_rad=inc,
                                   pattern="delta", phasing=1, body_radius_m=RE)
    assert len(sats) == 24
    draan = [float(sats[p * 4].raan_rad) for p in range(6)]
    assert abs(draan[1] - math.radians(60)) < 1e-12
    # M0 plano 1, slot 0 = F·2π/T = 2π/24.
    assert abs(float(sats[4].mean_anomaly_rad) - 2 * math.pi / 24) < 1e-12
    star = AO.walker_constellation(total_satellites=12, num_planes=6,
                                   altitude_m=D(550000), inclination_rad=D(str(math.pi / 2)),
                                   pattern="star", phasing=0, body_radius_m=RE)
    assert abs(float(star[2].raan_rad) - math.radians(30)) < 1e-12  # π/P = 30° entre planos (S=2)
    # Cobertura muestreada: oráculo float con la misma rejilla declarada.
    cov1 = AO.walker_coverage_fraction(sats[:1], altitude_m=D(550000), body_radius_m=RE,
                                       min_elevation_rad=D(0), latitude_step_deg=D(5),
                                       longitude_step_deg=D(5))
    lam = math.acos(6371000 / (6371000 + 550000))
    cnt = tot = 0
    for ilat in range(33):
        lat = math.radians(-80 + 5 * ilat)
        for ilon in range(72):
            lon = math.radians(5 * ilon)
            tot += 1
            cosang = math.cos(lat) * math.cos(lon)  # satélite en (0°,0°)
            if cosang >= math.cos(lam):
                cnt += 1
    assert abs(float(cov1) - cnt / tot) < 1e-12
    cov_all = AO.walker_coverage_fraction(sats, altitude_m=D(550000), body_radius_m=RE,
                                          min_elevation_rad=D(0), latitude_step_deg=D(10),
                                          longitude_step_deg=D(10))
    assert float(cov_all) > float(cov1)


def _tle_lines():
    line1 = ("1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9000")
    # Columnas estándar TLE línea 2 (índices 0-based): incl [8:16], RAAN [17:25],
    # e [26:33], argp [34:42], M [43:51], movimiento medio [52:63].
    chars = list(" " * 69)
    def put(start, text):
        for i, ch in enumerate(text):
            chars[start + i] = ch
    put(0, "2 25544")
    put(8, f"{51.6416:8.4f}")
    put(17, f"{247.4627:8.4f}")
    put(26, "0006703")
    put(34, f"{69.9862:8.4f}")
    put(43, f"{25.2906:8.4f}")
    put(52, f"{15.49560530:11.8f}")
    return line1, "".join(chars)


def test_tle_parseo_y_secular():
    line1, line2 = _tle_lines()
    tle = AO.parse_tle(line1, line2)
    assert tle.epoch_year == 2024
    # 2024-01-01 12:00 = JD 2451545.0 (2000-01-01 12:00) + 8766 días = 2460311.0.
    assert tle.epoch_julian_date == D("2460311.0")
    assert tle.eccentricity == D("0.0006703")
    assert abs(float(tle.mean_motion_rev_day) - 15.49560530) < 1e-10
    assert abs(math.degrees(float(tle.inclination_rad)) - 51.6416) < 1e-9
    assert abs(float(tle.bstar_1_per_earth_radius) - 0.10270e-3) < 1e-15
    el = AO.tle_secular_propagate(tle, dt_s=D(86400), mu_m3_s2=MU, j2=J2, body_radius_m=RE)
    n = 2 * math.pi * 15.49560530 / 86400
    a_exp = (MU_F / n ** 2) ** (1 / 3)
    assert abs(float(el.a_m) / a_exp - 1) < 1e-9
    p = a_exp * (1 - 0.0006703 ** 2)
    raan_rate = -1.5 * math.degrees(n) * 86400 * 0.00108263 * (6371000.0 / p) ** 2 * math.cos(math.radians(51.6416))
    exp_raan = math.radians(247.4627) + math.radians(raan_rate)
    got = float(el.raan_rad)
    exp_wrapped = exp_raan % (2 * math.pi)
    assert abs(got - exp_wrapped) < 1e-6
    assert 0 <= got < 2 * math.pi


def test_actitud_eps_termica_decay():
    # Cuaternión ωz constante: tras π/2 de giro, x̂ -> ŷ.
    q = AO.quaternion_propagate_constant_omega(
        (D(1), D(0), D(0), D(0)), (D(0), D(0), D("0.1")), D(str(5 * math.pi)))
    rotated = AO.quaternion_rotate_vector(q, (D(1), D(0), D(0)))
    assert abs(float(rotated[1]) - 1.0) < 1e-9 and abs(float(rotated[0])) < 1e-9
    # Campo dipolar ecuatorial y polar (m = +z): B_eq = -(μ0/4π)m/r^3 ẑ, B_pol = +2·ese x̂.
    m = (D(0), D(0), D("7.94E22"))
    r_eq = D(7000000)
    b_eq = AO.earth_dipole_field_tesla((r_eq, D(0), D(0)), m)
    exp_eq = -1e-7 * 7.94e22 / float(r_eq) ** 3
    assert abs(float(b_eq[2]) / exp_eq - 1) < 1e-12
    b_pol = AO.earth_dipole_field_tesla((D(0), D(0), r_eq), m)
    assert abs(float(b_pol[2]) / (-2 * exp_eq) - 1) < 1e-12
    tau = AO.magnetic_torque_n_m(m, tuple(D(str(x)) for x in (1e-5, 2e-5, 3e-5)))
    assert abs(float(tau[0]) - (-7.94e22 * 2e-5)) < 1e-6 * 7.94e17
    wheel = AO.reaction_wheel_sizing(disturbance_torque_n_m=D("0.02"),
                                     accumulation_time_s=D(3600), wheel_inertia_kg_m2=D("0.01"))
    assert abs(float(wheel.stored_momentum_n_m_s) - 72.0) < 1e-12
    assert abs(float(wheel.required_wheel_speed_rad_s) - 7200.0) < 1e-9
    # EPS / térmica: identidades float.
    cap = AO.battery_capacity_ah(load_w=D(200), eclipse_duration_s=D(2000),
                                 depth_of_discharge=D("0.3"), discharge_efficiency=D("0.95"),
                                 bus_voltage_v=D(28))
    assert abs(float(cap) - 200 * 2000 / (0.3 * 0.95 * 28 * 3600)) < 1e-12
    area = AO.solar_array_area_m2(required_power_w=D(1000), cell_efficiency=D("0.3"))
    assert abs(float(area) - 1000 / (1361 * 0.3)) < 1e-12
    temp = AO.flat_plate_temperature_k(absorptivity=D("0.9"), emissivity=D("0.85"),
                                       absorbed_flux_w_m2=D(1000))
    assert abs(float(temp) - (0.9 * 1000 / (0.85 * 5.670374419e-8 * 2)) ** 0.25) < 1e-9
    # Decaimiento vs solve_ivp con la misma ODE declarada (camino numérico distinto).
    def rhs(t, y):
        a = y[0]
        rho = 2.5e-12 * math.exp(-((a - 6371000.0 - 400000.0) / 50000.0))
        v = math.sqrt(MU_F / a)
        return [-rho * v ** 3 * a * a / (MU_F * 100.0)]

    sol = solve_ivp(rhs, (0, 86400 * 30), [6371000.0 + 400000.0], rtol=1e-11, atol=1e-6)
    out = AO.circular_orbit_decay(
        initial_altitude_m=D(400000), duration_s=D(86400 * 30),
        ballistic_coefficient_kg_m2=D(100), density_reference_kg_m3=D("2.5E-12"),
        density_reference_altitude_m=D(400000), density_scale_height_m=D(50000),
        mu_m3_s2=MU, body_radius_m=RE, step_s=D(3600))
    assert abs(float(out.final_semimajor_m) - sol.y[0, -1]) < 50.0
    with pytest.raises(ControlError):
        AO.flat_plate_temperature_k(absorptivity=D("1.5"), emissivity=D("0.85"),
                                    absorbed_flux_w_m2=D(1000))