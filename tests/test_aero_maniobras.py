# SPDX-License-Identifier: MIT
"""AE maniobras: pruebas de dominio (inventario en
``docs/labs/AEROSPACE_AE_MANIOBRAS_MATRIX.md``).

Cubre unidades nuevas del enunciado, órbita circular, cambio de plano,
maniobra combinada, ángulo entre planos, Hohmann con cambio de plano,
un impulso tangente, bielíptica, exceso hiperbólico, esfera de influencia,
empuje, impulso específico, ecuación del cohete y cohete por etapas.

Evidencia independiente usada (y su límite):

- **RK4** en float de las ecuaciones de dos cuerpos para el impulso
  tangente (no usa las fórmulas cerradas; comparte el modelo);
- vectores en float (``math``) para el cambio de plano y el ángulo entre
  planos, con otra parametrización de la normal;
- reducciones exactas conocidas: un impulso tangente con a = (rA+rB)/2 es
  una Hohmann; bielíptica con rb = r2 es una Hohmann;
- umbrales de la literatura para bielíptica frente a Hohmann
  (R ≈ 11,94 y R ≈ 15,58): se prueban lejos de la frontera;
- propiedades algebraicas exactas del logaritmo (aditividad del Δv) y de la
  potencia 2/5 (32^(2/5) = 4).

Lo que **no** demuestran: corrección general fuera de los casos
ejercitados; el modelo impulsivo de dos cuerpos no se contrasta con vuelos
reales.
"""

from __future__ import annotations

import ast
import decimal
import math
import random
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import maneuvers as M
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import rocket as R
from academic_core.domain.circuits.orbital import statement as S
from academic_core.domain.circuits.orbital import transfers as T

MU_E = D("398600441800000")


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def _rel(a, b) -> float:
    return abs(float(a) - float(b)) / max(abs(float(a)), abs(float(b)), 1e-300)


def _rk4(mu, r0, v0, t_end, steps):
    def acc(x, y):
        r3 = (x * x + y * y) ** 1.5
        return -mu * x / r3, -mu * y / r3
    x, y = r0
    vx, vy = v0
    h = t_end / steps
    for _ in range(steps):
        ax1, ay1 = acc(x, y)
        ax2, ay2 = acc(x + 0.5 * h * vx, y + 0.5 * h * vy)
        vx2, vy2 = vx + 0.5 * h * ax1, vy + 0.5 * h * ay1
        ax3, ay3 = acc(x + 0.5 * h * vx2, y + 0.5 * h * vy2)
        vx3, vy3 = vx + 0.5 * h * ax2, vy + 0.5 * h * ay2
        ax4, ay4 = acc(x + h * vx3, y + h * vy3)
        vx4, vy4 = vx + h * ax3, vy + h * ay3
        x += h / 6 * (vx + 2 * vx2 + 2 * vx3 + vx4)
        y += h / 6 * (vy + 2 * vy2 + 2 * vy3 + vy4)
        vx += h / 6 * (ax1 + 2 * ax2 + 2 * ax3 + ax4)
        vy += h / 6 * (ay1 + 2 * ay2 + 2 * ay3 + ay4)
    return (x, y), (vx, vy)


# -- unidades nuevas del enunciado --------------------------------------------------

@pytest.mark.parametrize("text,kind,expected", [
    ("1 min", "time", D(60)), ("2 h", "time", D(7200)),
    ("3 t", "mass", D(3000)), ("30 kg/s", "mass_flow", D(30)),
    ("1000 kN", "force", D(1000000)), ("2 MN", "force", D(2000000)),
    ("5 kPa", "pressure", D(5000)), ("1 MPa", "pressure", D(1000000)),
    ("7 N/m^2", "pressure", D(7)), ("0.7 m^2", "area", D("0.7")),
    ("2 rad/s", "angular_rate", D(2)),
])
def test_statement_new_units(text, kind, expected):
    assert S.parse(text, kind) == expected


def test_statement_angular_rate_degrees():
    w = S.parse("360 deg/day", "angular_rate")
    assert _rel(w, 2 * math.pi / 86400) < 1e-15
    assert _rel(S.parse("180 deg/s", "angular_rate"), math.pi) < 1e-15


@pytest.mark.parametrize("text,kind", [
    ("5 kg", "force"), ("1 N", "mass"), ("1 m", "area"), ("3 kg/h", "mass_flow"),
    ("2 deg/h", "angular_rate"), ("1 psi", "pressure"), ("1 yr", "time"),
])
def test_statement_new_units_rejections(text, kind):
    with pytest.raises(ControlError) as exc:
        S.parse(text, kind)
    assert exc.value.status == ControlStatus.INVALID


# -- órbita circular -------------------------------------------------------------------

def test_circular_orbit_period_roundtrip_and_escape():
    o = M.circular_orbit(D(7000000), MU_E)
    assert o.verified
    back = M.circular_orbit_from_period(o.period_s, MU_E)
    assert _rel(back.r_m, 7000000) < 1e-40
    assert _rel(o.v_escape_m_s / o.v_m_s, math.sqrt(2)) < 1e-15


@pytest.mark.parametrize("r,mu", [(D(0), MU_E), (D(-1), MU_E), (D(7e6), D(0)),
                                  (D("Infinity"), MU_E), (7000000.0, MU_E)])
def test_circular_orbit_invalid(r, mu):
    with pytest.raises(ControlError):
        M.circular_orbit(r, mu)


def test_orbit_given_two_ways_rejected():
    with pytest.raises(ControlError):
        P.orbita_circular(mu="3.986E14 m^3/s^2", r="7000 km", period="6000 s")
    with pytest.raises(ControlError):
        P.orbita_circular(mu="3.986E14 m^3/s^2", altitude="500 km")  # sin radio del cuerpo


# -- cambio de plano y maniobra combinada ------------------------------------------

def test_plane_change_limits_and_sign():
    v = D(7500)
    assert M.plane_change(v, D(0)).dv_m_s == 0
    assert _rel(M.plane_change(v, T.acos(D(-1))).dv_m_s, 15000) < 1e-30
    assert M.plane_change(v, D("0.2")).dv_m_s == M.plane_change(v, D("-0.2")).dv_m_s
    with pytest.raises(ControlError):
        M.plane_change(v, D(4))


def test_plane_change_float_vectors():
    rng = random.Random(7)
    for _ in range(20):
        v = rng.uniform(1000, 9000)
        d = rng.uniform(0, math.pi)
        a = (v, 0.0, 0.0)
        b = (v * math.cos(d), v * math.sin(d), 0.0)
        ref = math.dist(a, b)
        assert _rel(M.plane_change(D(repr(v)), D(repr(d))).dv_m_s, ref) < 1e-12


def test_combined_burn_limits():
    assert _rel(M.combined_burn(D(3000), D(1600), D(0)).dv_m_s, 1400) < 1e-30
    pi = T.acos(D(-1))
    assert _rel(M.combined_burn(D(3000), D(1600), pi).dv_m_s, 4600) < 1e-30
    assert M.combined_burn(D(0), D(0), D(1)).dv_m_s == 0
    with pytest.raises(ControlError):
        M.combined_burn(D(-1), D(1), D(0))


def test_plane_angle_special_cases_and_float_oracle():
    deg = lambda x: D(x) * T.acos(D(-1)) / 180  # noqa: E731
    same = M.plane_change_angle(deg(30), deg(75), deg(30), deg(75))
    assert abs(same.angle_rad) < D("1E-24")
    only_i = M.plane_change_angle(deg(28), deg(40), deg(20), deg(40))
    assert abs(only_i.angle_deg - 8) < D("1E-24")
    equatorial = M.plane_change_angle(D(0), deg(10), D(0), deg(200))
    assert abs(equatorial.angle_rad) < D("1E-24")
    rng = random.Random(11)
    for _ in range(20):
        i1, i2 = rng.uniform(0, math.pi), rng.uniform(0, math.pi)
        o1, o2 = rng.uniform(0, 2 * math.pi), rng.uniform(0, 2 * math.pi)
        # Otra parametrización de la normal (h ∝ R3(-Ω)R1(-i) ẑ), en float.
        n1 = (math.sin(i1) * math.sin(o1), -math.sin(i1) * math.cos(o1), math.cos(i1))
        n2 = (math.sin(i2) * math.sin(o2), -math.sin(i2) * math.cos(o2), math.cos(i2))
        ref = math.atan2(math.hypot(*[n1[1] * n2[2] - n1[2] * n2[1],
                                      n1[2] * n2[0] - n1[0] * n2[2],
                                      n1[0] * n2[1] - n1[1] * n2[0]]),
                         sum(a * b for a, b in zip(n1, n2)))
        got = M.plane_change_angle(D(repr(i1)), D(repr(o1)), D(repr(i2)), D(repr(o2)))
        assert got.verified
        assert abs(float(got.angle_rad) - ref) < 1e-12
    with pytest.raises(ControlError):
        M.plane_change_angle(D(-1), D(0), D(0), D(0))


def test_hohmann_with_plane_change_reduces_and_grows():
    r1, r2 = D(6578140), D(42164170)
    h = T.hohmann_transfer(r1, r2, MU_E)
    z = M.hohmann_with_plane_change(r1, r2, MU_E, D(0))
    assert _rel(z.dv_total_m_s, h.dv_total_m_s) < 1e-30
    prev = z.dv_total_m_s
    for k in range(1, 10):
        cur = M.hohmann_with_plane_change(r1, r2, MU_E, D(k) / 10).dv_total_m_s
        assert cur > prev
        prev = cur
    # Combinar en r2 cuesta menos que circularizar y luego girar el plano.
    d = D("0.5")
    sep = h.dv_total_m_s + M.plane_change(h.v_circ_2_m_s, d).dv_m_s
    assert M.hohmann_with_plane_change(r1, r2, MU_E, d).dv_total_m_s < sep


# -- un impulso tangente --------------------------------------------------------------

def test_one_tangent_reduces_to_hohmann():
    r1, r2 = D(7000000), D(30000000)
    h = T.hohmann_transfer(r1, r2, MU_E)
    t = M.one_tangent_burn(r1, r2, (r1 + r2) / 2, MU_E)
    assert t.verified
    assert abs(t.flight_path_angle_rad) < D("1E-20")
    assert _rel(t.dv_total_m_s, h.dv_total_m_s) < 1e-20
    assert _rel(t.time_of_flight_s, h.transfer_time_s) < 1e-20


def test_one_tangent_rk4_oracle():
    mu = float(MU_E)
    ra, rb, a = 6.6e6, 4.2e7, 3.0e7
    t = M.one_tangent_burn(D(repr(ra)), D(repr(rb)), D(repr(a)), MU_E)
    (x, y), (vx, vy) = _rk4(mu, (ra, 0.0), (0.0, float(t.v_transfer_a_m_s)),
                            float(t.time_of_flight_s), 40000)
    r = math.hypot(x, y)
    assert abs(r - rb) / rb < 1e-7
    assert abs(math.atan2(y, x) - float(t.true_anomaly_rad)) < 1e-7
    gamma = math.asin((x * vx + y * vy) / (r * math.hypot(vx, vy)))
    assert abs(gamma - float(t.flight_path_angle_rad)) < 1e-7
    assert abs(math.hypot(vx, vy) - float(t.v_transfer_b_m_s)) / float(t.v_transfer_b_m_s) < 1e-7


def test_one_tangent_domain():
    with pytest.raises(ControlError):
        M.one_tangent_burn(D(8e6), D(7e6), D(9e6), MU_E)  # hacia dentro con a > rA
    with pytest.raises(ControlError):
        M.one_tangent_burn(D(4e7), D(7e6), D(2e7) - 1, MU_E)  # a <= rA/2: no es elipse
    with pytest.raises(ControlError):
        M.one_tangent_burn(D(4e7), D(7e6), D(3.8e7), MU_E)  # pericentro 3,6e7 > rB: no baja
    with pytest.raises(ControlError):
        M.one_tangent_burn(D(7e6), D(7e6), D(9e6), MU_E)
    with pytest.raises(ControlError):
        M.one_tangent_burn(D(7e6), D(4e7), D(1e7), MU_E)  # no llega a rB
    with pytest.raises(ControlError):
        M.one_tangent_burn(D(7e6), D(4e7), D(7e6), MU_E)  # a = rA


def test_one_tangent_inward_reduces_to_hohmann_and_rk4():
    r1, r2 = D(42164170), D(6578140)
    h = T.hohmann_transfer(r1, r2, MU_E)
    t = M.one_tangent_burn(r1, r2, (r1 + r2) / 2, MU_E)
    assert t.verified
    assert abs(t.delta_true_anomaly_deg - 180) < D("1E-20")
    assert _rel(t.dv_total_m_s, h.dv_total_m_s) < 1e-20
    assert _rel(t.time_of_flight_s, h.transfer_time_s) < 1e-20
    ra, rb, a = 4.2e7, 6.6e6, 2.3e7
    t = M.one_tangent_burn(D(repr(ra)), D(repr(rb)), D(repr(a)), MU_E)
    assert t.verified and t.flight_path_angle_rad < 0
    assert 0 < t.delta_true_anomaly_rad < T.acos(D(-1))
    (x, y), (vx, vy) = _rk4(float(MU_E), (-ra, 0.0), (0.0, -float(t.v_transfer_a_m_s)),
                            float(t.time_of_flight_s), 40000)
    r = math.hypot(x, y)
    assert abs(r - rb) / rb < 1e-7
    gamma = math.asin((x * vx + y * vy) / (r * math.hypot(vx, vy)))
    assert abs(gamma - float(t.flight_path_angle_rad)) < 1e-7
    swept = math.atan2(y, x) % (2 * math.pi) - math.pi
    assert abs(swept - float(t.delta_true_anomaly_rad)) < 1e-7


def test_optimal_plane_split_properties():
    r1, r2 = D(6578140), D(42164170)
    deg = T.acos(D(-1)) / 180
    x = M.hohmann_optimal_plane_split(r1, r2, MU_E, 28 * deg)
    assert x.verified
    assert 0 < x.delta_i_1_rad < 28 * deg
    assert x.dv_total_m_s < M.hohmann_with_plane_change(r1, r2, MU_E, 28 * deg).dv_total_m_s
    # Oráculo en float: barrido fino del reparto.
    h = T.hohmann_transfer(r1, r2, MU_E)
    v1, vt1, vt2, v2 = (float(h.v_circ_1_m_s), float(h.v_transfer_1_m_s),
                        float(h.v_transfer_2_m_s), float(h.v_circ_2_m_s))
    d = math.radians(28)

    def cost(s):
        return (math.sqrt(v1 ** 2 + vt1 ** 2 - 2 * v1 * vt1 * math.cos(s))
                + math.sqrt(vt2 ** 2 + v2 ** 2 - 2 * vt2 * v2 * math.cos(d - s)))
    best = min((cost(d * k / 200000), d * k / 200000) for k in range(200001))
    assert abs(best[0] - float(x.dv_total_m_s)) < 1e-6
    assert abs(best[1] - float(x.delta_i_1_rad)) < 1e-4
    zero = M.hohmann_optimal_plane_split(r1, r2, MU_E, D(0))
    assert zero.delta_i_1_rad == 0 and _rel(zero.dv_total_m_s, h.dv_total_m_s) < 1e-30


def test_launch_budget():
    deg = T.acos(D(-1)) / 180
    east = M.launch_budget(D(6578140), MU_E, D(6378140), D("86164.1"), 28 * deg, 90 * deg)
    west = M.launch_budget(D(6578140), MU_E, D(6378140), D("86164.1"), 28 * deg, 270 * deg)
    assert east.verified
    assert abs(east.inclination_deg - 28) < D("1E-20")
    assert abs(west.inclination_deg - 152) < D("1E-20")
    assert _rel(east.dv_ideal_m_s, east.orbit_velocity_m_s - east.site_velocity_m_s) < 1e-30
    assert _rel(west.dv_ideal_m_s, west.orbit_velocity_m_s + west.site_velocity_m_s) < 1e-30
    lossy = M.launch_budget(D(6578140), MU_E, D(6378140), D("86164.1"), 28 * deg, 90 * deg,
                            D(1500), D(100), D(50))
    assert lossy.dv_total_m_s == east.dv_ideal_m_s + 1650
    pole = M.launch_budget(D(6578140), MU_E, D(6378140), D("86164.1"), 90 * deg, 90 * deg)
    assert pole.site_velocity_m_s < D("1E-40")
    with pytest.raises(ControlError):
        M.launch_budget(D(6578140), MU_E, D(6378140), D("86164.1"), 91 * deg, 0 * deg)


def test_phase_angle_identity():
    t = M.one_tangent_burn(D(7000000), D(30000000), D(25000000), MU_E)
    w = D("0.0001")
    assert t.departure_phase_angle_rad(w) == t.true_anomaly_rad - w * t.time_of_flight_s


# -- bielíptica --------------------------------------------------------------------------

def test_bielliptic_rb_equal_r2_is_hohmann():
    r1, r2 = D(7000000), D(50000000)
    b = M.bielliptic_transfer(r1, r2, r2, MU_E)
    h = T.hohmann_transfer(r1, r2, MU_E)
    assert b.verified
    assert b.dv3_m_s < D("1E-40")
    assert _rel(b.dv_total_m_s, h.dv_total_m_s) < 1e-30
    # La segunda «semielipse» degenera en media vuelta de la circunferencia r2.
    half_circle = M.circular_orbit(r2, MU_E).period_s / 2
    assert _rel(b.transfer_time_s, h.transfer_time_s + half_circle) < 1e-30


@pytest.mark.parametrize("ratio,rb_ratios,bielliptic_wins", [
    (D("11.5"), (D(12), D(100), D(10000), D(1000000)), False),
    (D(16), (D("16.5"), D(48), D(1600), D(1000000)), True),
])
def test_bielliptic_literature_thresholds(ratio, rb_ratios, bielliptic_wins):
    r1 = D(7000000)
    h = T.hohmann_transfer(r1, r1 * ratio, MU_E).dv_total_m_s
    for k in rb_ratios:
        b = M.bielliptic_transfer(r1, r1 * ratio, r1 * k, MU_E).dv_total_m_s
        assert (b < h) is bielliptic_wins


def test_bielliptic_invalid():
    with pytest.raises(ControlError):
        M.bielliptic_transfer(D(7e6), D(4e7), D(3e7), MU_E)
    with pytest.raises(ControlError):
        M.bielliptic_transfer(D(7e6), D(7e6), D(8e7), MU_E)


# -- escape y esfera de influencia -------------------------------------------------------

def test_hyperbolic_excess_domain_and_energy():
    r = D(6578140)
    v_esc = M.circular_orbit(r, MU_E).v_escape_m_s
    with pytest.raises(ControlError):
        M.hyperbolic_excess(v_esc - D(1), r, MU_E)
    x = M.hyperbolic_excess(v_esc + D(1000), r, MU_E)
    assert x.verified
    assert x.v_inf_m_s < D(1000) + v_esc


def test_sphere_of_influence_exact_scalings():
    base = M.sphere_of_influence(D(10) ** 11, D(10) ** 24, D(10) ** 30)
    twice = M.sphere_of_influence(2 * D(10) ** 11, D(10) ** 24, D(10) ** 30)
    heavier = M.sphere_of_influence(D(10) ** 11, 32 * D(10) ** 24, D(10) ** 30)
    assert _rel(twice.radius_m, 2 * base.radius_m) < 1e-40
    assert _rel(heavier.radius_m, 4 * base.radius_m) < 1e-40
    assert _rel(base.radius_m, 1e11 * 1e-6 ** 0.4) < 1e-14
    with pytest.raises(ControlError):
        M.sphere_of_influence(D(1), D(2), D(1))


# -- propulsión ----------------------------------------------------------------------------

def test_thrust_and_isp():
    f = R.thrust(D(30), D(3100), D(5000), D(5000), D("0.7"))
    assert f.thrust_n == 93000 and f.pressure_thrust_n == 0
    under = R.thrust(D(30), D(3100), D(1000), D(5000), D("0.7"))
    assert under.thrust_n < 93000
    i = R.specific_impulse(D(1000000), D(400))
    assert _rel(i.isp_s * R.G0_STANDARD * 400, 1000000) < 1e-40
    with pytest.raises(ControlError):
        R.thrust(D(0), D(3100), D(1), D(0), D(1))


def test_tsiolkovsky_additivity_and_inverses():
    c = D(3100)
    whole = R.tsiolkovsky(D(30000), D(20000), c).delta_v_m_s
    part = R.tsiolkovsky(D(30000), D(25000), c).delta_v_m_s + \
        R.tsiolkovsky(D(25000), D(20000), c).delta_v_m_s
    assert _rel(whole, part) < 1e-40
    p = R.propellant_for_delta_v(D(20000), c, whole)
    assert _rel(p.initial_mass_kg, 30000) < 1e-40
    b = R.burn_for_time(D(30000), D(30), c, D(200))
    t = R.burn_time_for_delta_v(D(30000), D(30), c, b.delta_v_m_s)
    assert _rel(t.burn_time_s, 200) < 1e-40
    assert R.tsiolkovsky(D(5), D(5), c).delta_v_m_s == 0


def test_rocket_invalid():
    with pytest.raises(ControlError):
        R.tsiolkovsky(D(1), D(2), D(3000))
    with pytest.raises(ControlError):
        R.burn_for_time(D(1000), D(10), D(3000), D(100))  # agota la masa
    with pytest.raises(ControlError):
        R.multistage((), D(1))
    with pytest.raises(ControlError):
        P.duracion_encendido(initial_mass="1 kg", mass_flow="1 kg/s", exhaust_velocity="1 m/s")


def test_multistage_single_stage_equals_tsiolkovsky():
    m = R.multistage((R.Stage(D(900), D(50), D(300)),), D(50))
    single = R.tsiolkovsky(D(1000), D(100), D(300) * R.G0_STANDARD)
    assert m.verified
    assert _rel(m.delta_v_total_m_s, single.delta_v_m_s) < 1e-40


# -- fallo cerrado, arquitectura, determinismo ----------------------------------------------

def test_fail_closed_when_a_check_does_not_hold(monkeypatch):
    def broken_compare(name, value, reference, tol=T.CHECK_REL_TOL):
        return T.Check(name, False, D(1), tol)

    monkeypatch.setattr(M, "compare", broken_compare)
    monkeypatch.setattr(R, "compare", broken_compare)
    calls = [
        lambda: P.orbita_circular(mu="3.986E14 m^3/s^2", r="7000 km"),
        lambda: P.un_impulso_tangente(mu="3.986E14 m^3/s^2", r1="7000 km", r2="30000 km",
                                      a_transfer="25000 km"),
        lambda: P.transferencia_bieliptica(mu="3.986E14 m^3/s^2", r1="7000 km", r2="30000 km",
                                           rb="60000 km"),
        lambda: P.exceso_hiperbolico(mu="3.986E14 m^3/s^2", r="7000 km", burnout_speed="12 km/s"),
        lambda: P.esfera_de_influencia(distance="1E8 km", planet_mass="1E24 kg",
                                       sun_mass="2E30 kg"),
        lambda: P.delta_v_cohete(initial_mass="2 t", final_mass="1 t", exhaust_velocity="3 km/s"),
        lambda: P.impulso_especifico(thrust="1 kN", mass_flow="1 kg/s"),
    ]
    for call in calls:
        with pytest.raises(ControlError) as exc:
            call()
        assert exc.value.status == ControlStatus.INCONSISTENT


def test_new_modules_no_dangerous_or_ui_imports():
    root = Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "circuits" / "orbital"
    forbidden = {"pickle", "marshal", "shelve", "subprocess", "socket", "urllib", "http",
                 "requests", "PySide6", "ctypes", "os", "threading", "pathlib", "sqlite3"}
    bad = []
    for name in ("maneuvers.py", "rocket.py"):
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


def test_determinism():
    k = dict(mu="3.986005E14 m^3/s^2", body_radius="6378.14 km", altitude_1="200 km",
             period_2="86164.1 s", a_transfer="30000 km")
    assert P.un_impulso_tangente(**k) == P.un_impulso_tangente(**k)
