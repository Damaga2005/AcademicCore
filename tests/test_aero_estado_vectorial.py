# SPDX-License-Identifier: MIT
"""AE vector de estado: elementos → (r, v) y propagación de (r, v) (``state_vector``).

Evidencia independiente del motor (que trabaja en Decimal con variables universales):

* **RK4**: integración numérica float del problema de dos cuerpos (otro método: no usa
  Kepler ni Stumpff). Casos fijos (elipse, hipérbola, casi parabólica, hacia atrás) y una
  batería aleatoria con semilla fija (propiedad: motor ≈ RK4).
* **Ida y vuelta** con ``elements_from_state`` (algoritmo BMW, código distinto) y con la
  anomalía de ``propagate_true_anomaly`` (Kepler por anomalía excéntrica, otro camino).
* **Geometría**: r ⟂ h, ecuatorial ⇒ z = 0, circular ⇒ |r| constante, nodo en u = 0.

Nada de esto es una validación oficial (regla 11): no se ha encontrado una fuente que
imprima un enunciado completo de elementos → estado o de propagación (ver la matriz).
Una batería aleatoria que pasa es evidencia para esos casos, no prueba universal.
"""

from __future__ import annotations

import decimal
import math
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import lambert as LB
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import state_vector as SV

MU = D("398600.4418E9")
MUF = float(MU)


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def rad(deg):
    return D(repr(math.radians(deg)))


def _acc(r, mu):
    n = math.sqrt(r[0] ** 2 + r[1] ** 2 + r[2] ** 2)
    return [-mu * x / n ** 3 for x in r]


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


def _rel(a, b):
    na = math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))
    return na / math.sqrt(sum(x * x for x in b))


def _f(vec):
    return [float(x) for x in vec]


# -- elementos → estado ---------------------------------------------------------------------

def test_state_from_elements_roundtrip_with_bmw_elements():
    for a_km, e, i, raan, w, nu in ((8000, 0.1, 30, 40, 60, 10), (26600, 0.74, 63.4, 270, 270, 200),
                                     (12000, 0.3, 120, 300, 15, 359), (7000, 0.01, 98, 10, 200, 90)):
        sv = SV.state_from_elements(MU, D(str(e)), rad(i), rad(raan), rad(w), rad(nu),
                                    a_m=D(a_km * 1000))
        assert sv.verified
        el = LB.elements_from_state(sv.r_vec, sv.v_vec, MU)
        assert float(el.a_m) == pytest.approx(a_km * 1000, rel=1e-12)
        assert float(el.e) == pytest.approx(e, rel=1e-12)
        for got, want in ((el.inclination_rad, i), (el.raan_rad, raan), (el.arg_perigee_rad, w),
                          (el.true_anomaly_rad, nu)):
            assert math.remainder(float(got) - math.radians(want), 2 * math.pi) == pytest.approx(0, abs=1e-12)


def test_state_from_elements_hyperbola_roundtrip_and_energy():
    sv = SV.state_from_elements(MU, D("1.5"), rad(40), rad(10), rad(80), rad(60), a_m=D("-20000000"))
    el = LB.elements_from_state(sv.r_vec, sv.v_vec, MU)
    assert float(el.a_m) == pytest.approx(-2e7, rel=1e-12) and float(el.e) == pytest.approx(1.5, rel=1e-12)
    v2 = sum(x * x for x in _f(sv.v_vec))
    assert v2 / 2 - MUF / float(sv.r_m) == pytest.approx(MUF / 4e7, rel=1e-12)
    with pytest.raises(ControlError):  # ν fuera de las asíntotas (cos ν < −1/e)
        SV.state_from_elements(MU, D("1.5"), rad(40), rad(10), rad(80), rad(140), a_m=D("-20000000"))


def test_state_from_elements_geometry_r_perpendicular_to_h():
    sv = SV.state_from_elements(MU, D("0.2"), rad(55), rad(123), rad(321), rad(77), p_m=D("9000000"))
    r, v = _f(sv.r_vec), _f(sv.v_vec)
    h = [r[1] * v[2] - r[2] * v[1], r[2] * v[0] - r[0] * v[2], r[0] * v[1] - r[1] * v[0]]
    assert sum(r[k] * h[k] for k in range(3)) == pytest.approx(0, abs=1e-6 * float(sv.r_m) * math.hypot(*h))
    assert math.hypot(*h) == pytest.approx(math.sqrt(MUF * 9e6), rel=1e-12)


def test_state_from_elements_special_cases():
    # circular inclinada: u = 0 → en la línea de nodos (z = 0), u = 90° → altura máxima z = r sin i
    sv0 = SV.state_from_elements(MU, D(0), rad(45), rad(30), None, None, a_m=D("7000000"),
                                 arg_latitude_rad=D(0))
    assert float(sv0.r_vec[2]) == pytest.approx(0, abs=1e-20)
    assert math.atan2(float(sv0.r_vec[1]), float(sv0.r_vec[0])) == pytest.approx(math.radians(30), abs=1e-14)
    sv90 = SV.state_from_elements(MU, D(0), rad(45), rad(30), None, None, a_m=D("7000000"),
                                  arg_latitude_rad=rad(90))
    assert float(sv90.r_vec[2]) == pytest.approx(7e6 * math.sin(math.radians(45)), rel=1e-12)
    # elíptica ecuatorial: z = vz = 0; el perigeo en ϖ
    sve = SV.state_from_elements(MU, D("0.3"), D(0), None, None, D(0), a_m=D("9000000"),
                                 true_longitude_of_perigee_rad=rad(50))
    assert sve.r_vec[2] == 0 and sve.v_vec[2] == 0
    assert math.atan2(float(sve.r_vec[1]), float(sve.r_vec[0])) == pytest.approx(math.radians(50), abs=1e-14)
    # circular ecuatorial: posición en λ y |v| = sqrt(mu/r)
    svc = SV.state_from_elements(MU, D(0), D(0), None, None, None, a_m=D("42164000"),
                                 true_longitude_rad=rad(75))
    assert math.atan2(float(svc.r_vec[1]), float(svc.r_vec[0])) == pytest.approx(math.radians(75), abs=1e-14)
    assert float(svc.v_m_s) == pytest.approx(math.sqrt(MUF / 42164000), rel=1e-14)
    # retrógrada ecuatorial (i = 180°): h hacia −Z
    svr = SV.state_from_elements(MU, D("0.1"), SV.decimal_pi(), None, None, D(0), a_m=D("9000000"),
                                 true_longitude_of_perigee_rad=D(0))
    r, v = _f(svr.r_vec), _f(svr.v_vec)
    assert r[0] * v[1] - r[1] * v[0] < 0


def test_state_from_elements_invalid_inputs():
    base = dict(mu_m3_s2=MU, e=D("0.1"), inclination_rad=rad(30), raan_rad=D(0), arg_perigee_rad=D(0),
                true_anomaly_rad=D(0))
    for bad in (dict(), dict(p_m=D(7e6), a_m=D(7e6))):  # ni p ni a / ambos
        with pytest.raises(ControlError):
            SV.state_from_elements(**base, **bad)
    with pytest.raises(ControlError):
        SV.state_from_elements(**{**base, "e": D("-0.1")}, a_m=D(7e6))
    with pytest.raises(ControlError):
        SV.state_from_elements(**{**base, "e": D("1.2")}, a_m=D(7e6))  # hipérbola con a > 0
    with pytest.raises(ControlError):
        SV.state_from_elements(**{**base, "e": D(1)}, a_m=D(7e6))  # parábola con a
    with pytest.raises(ControlError):  # circular sin u
        SV.state_from_elements(**{**base, "e": D(0)}, a_m=D(7e6))
    with pytest.raises(ControlError):
        SV.state_from_elements(**{**base, "inclination_rad": 0.5}, a_m=D(7e6))  # float, no Decimal
    parab = SV.state_from_elements(**{**base, "e": D(1)}, p_m=D(1e7))  # parábola con p: energía 0
    assert parab.verified
    assert float(parab.v_m_s) == pytest.approx(math.sqrt(2 * MUF / float(parab.r_m)), rel=1e-14)


# -- propagación ----------------------------------------------------------------------------

@pytest.mark.parametrize("label, a, e, nu, dt, steps", [
    ("elipse 1/3 de vuelta", 8.0e6, 0.2, 20.0, 2400.0, 6000),
    ("elipse excéntrica, más de una vuelta", 2.66e7, 0.7, 180.0, 50000.0, 60000),
    ("hipérbola", -2.0e7, 1.4, -60.0, 20000.0, 40000),
    ("hacia atrás", 9.0e6, 0.1, 100.0, -3000.0, 6000),
])
def test_propagate_matches_rk4(label, a, e, nu, dt, steps):
    sv = SV.state_from_elements(MU, D(repr(e)), rad(35), rad(15), rad(25), rad(nu), a_m=D(repr(a)))
    res = SV.propagate_state(sv.r_vec, sv.v_vec, D(repr(dt)), MU)
    assert res.verified, label
    r_rk, v_rk = rk4(_f(sv.r_vec), _f(sv.v_vec), MUF, dt, steps)
    assert _rel(_f(res.r_vec), r_rk) < 1e-7, label
    assert _rel(_f(res.v_vec), v_rk) < 1e-7, label


def test_propagate_near_parabolic_uses_series_branch():
    r0 = (D(7000000), D(0), D(0))
    v_esc = (2 * MU / D(7000000)).sqrt()
    v0 = (D(0), v_esc * D("1.0000001"), D(0))  # z = αχ² ≈ 0: rama de la serie de Stumpff
    res = SV.propagate_state(r0, v0, D(3000), MU)
    assert res.verified and res.alpha.copy_abs() < D("1E-12")
    r_rk, v_rk = rk4(_f(r0), _f(v0), MUF, 3000.0, 30000)
    assert _rel(_f(res.r_vec), r_rk) < 1e-8 and _rel(_f(res.v_vec), v_rk) < 1e-8


def test_propagate_agrees_with_kepler_true_anomaly_path():
    a, e, nu0, dt = D("12000000"), D("0.35"), rad(40), D("5000")
    sv = SV.state_from_elements(MU, e, rad(70), rad(200), rad(110), nu0, a_m=a)
    res = SV.propagate_state(sv.r_vec, sv.v_vec, dt, MU)
    kt = OS.propagate_true_anomaly(a, e, nu0, dt, MU)
    el = LB.elements_from_state(res.r_vec, res.v_vec, MU)
    two_pi = 2 * SV.decimal_pi()
    diff = (el.true_anomaly_rad - kt.true_rad) % two_pi
    assert min(diff, two_pi - diff) < D("1E-25")  # dos caminos en Decimal: 25 cifras


def test_propagate_period_returns_to_start_and_forward_backward():
    a = D("10000000")
    sv = SV.state_from_elements(MU, D("0.4"), rad(20), rad(5), rad(5), rad(5), a_m=a)
    period = 2 * SV.decimal_pi() * (a ** 3 / MU).sqrt()
    back = SV.propagate_state(sv.r_vec, sv.v_vec, period, MU)
    assert max((back.r_vec[k] - sv.r_vec[k]).copy_abs() for k in range(3)) < D("1E-20")
    fwd = SV.propagate_state(sv.r_vec, sv.v_vec, D(1234), MU)
    ret = SV.propagate_state(fwd.r_vec, fwd.v_vec, D(-1234), MU)
    assert max((ret.r_vec[k] - sv.r_vec[k]).copy_abs() for k in range(3)) < D("1E-20")
    zero = SV.propagate_state(sv.r_vec, sv.v_vec, D(0), MU)
    assert zero.r_vec == sv.r_vec or max((zero.r_vec[k] - sv.r_vec[k]).copy_abs() for k in range(3)) < D("1E-30")


def test_propagate_random_battery_against_rk4():
    """Propiedad: motor ≈ RK4 en 25 órbitas aleatorias (semilla fija 20261206)."""
    rng = random.Random(20261206)
    for n in range(25):
        hyper = n % 5 == 4
        e = rng.uniform(1.05, 2.5) if hyper else rng.uniform(0.0, 0.6)
        a = -rng.uniform(1.0e7, 5.0e7) if hyper else rng.uniform(6.8e6, 3.0e7)
        nu = rng.uniform(-60, 60) if hyper else rng.uniform(0, 360)
        period = 2 * math.pi * math.sqrt(abs(a) ** 3 / MUF)
        dt = rng.uniform(-0.4, 1.2) * period * (0.3 if hyper else 1)
        sv = SV.state_from_elements(MU, D(repr(e)), rad(rng.uniform(1, 179)), rad(rng.uniform(0, 360)),
                                    rad(rng.uniform(0, 360)), rad(nu), a_m=D(repr(a)))
        res = SV.propagate_state(sv.r_vec, sv.v_vec, D(repr(dt)), MU)
        assert res.verified, n
        r_rk, v_rk = rk4(_f(sv.r_vec), _f(sv.v_vec), MUF, dt, 8000)
        assert _rel(_f(res.r_vec), r_rk) < 2e-6, (n, e, a, dt)
        assert _rel(_f(res.v_vec), v_rk) < 2e-6, (n, e, a, dt)


def test_stumpff_continuous_across_series_threshold():
    for z in (D("0.1"), D("-0.1")):
        below = SV._stumpff(z * D("0.9999999999"))
        above = SV._stumpff(z * D("1.0000000001"))
        assert (below[0] - above[0]).copy_abs() < D("1E-11") and (below[1] - above[1]).copy_abs() < D("1E-11")
    c0, s0 = SV._stumpff(D(0))
    assert c0 == D(1) / 2 and s0 == D(1) / 6
    c, s = SV._stumpff(D(4))  # sqrt z = 2
    assert float(c) == pytest.approx((1 - math.cos(2)) / 4, rel=1e-15)
    assert float(s) == pytest.approx((2 - math.sin(2)) / 8, rel=1e-15)


def test_propagate_invalid_and_budget():
    r, v = (D(7e6), D(0), D(0)), (D(0), D(7500), D(0))
    with pytest.raises(ControlError):
        SV.propagate_state((D(0), D(0), D(0)), v, D(10), MU)
    with pytest.raises(ControlError) as exc:
        SV.propagate_state(r, (D(10), D(0), D(0)), D(10), MU)  # rectilínea
    assert exc.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as exc:
        SV.propagate_state(r, v, D(5000), MU, max_iter=1)
    assert exc.value.status is ControlStatus.MAX_ITERATIONS
    with pytest.raises(ControlError):
        SV.propagate_state(r[:2], v, D(10), MU)
    with pytest.raises(ControlError):
        SV.propagate_state(r, v, D("NaN"), MU)


# -- entradas de enunciado y fallo cerrado ----------------------------------------------------

def test_statement_entries_units_and_engine_identity():
    sv = P.estado_desde_elementos(mu="398600.4418 km^3/s^2", e="0.1", inclination="30 deg",
                                  raan="40 deg", arg_perigee="60 deg", true_anomaly="10 deg", a="8000 km")
    direct = SV.state_from_elements(MU, D("0.1"), rad(30), rad(40), rad(60), rad(10), a_m=D(8000000))
    assert _rel(_f(sv.r_vec), _f(direct.r_vec)) < 1e-14
    ps = P.propagar_estado(mu="398600.4418 km^3/s^2", r=[f"{x} m" for x in sv.r_vec],
                           v=[f"{x} m/s" for x in sv.v_vec], time="-30 min")
    assert ps.verified and ps.dt_s == D(-1800)
    circ = P.estado_desde_elementos(mu="398600.4418 km^3/s^2", e="0", inclination="0 deg", a="42164 km",
                                    true_longitude="90 deg")
    assert float(circ.r_vec[1]) == pytest.approx(42164000, rel=1e-14)
    with pytest.raises(ControlError):
        P.propagar_estado(mu="398600.4418 km^3/s^2", r=["7000 km", "0 km"], v=["0 m/s"] * 3, time="1 s")


def test_fail_closed_when_check_fails(monkeypatch):
    from academic_core.domain.circuits.orbital import transfers as T

    def broken(name, value, reference, tol=T.CHECK_REL_TOL):
        return T.Check(name, False, D(1), tol)

    monkeypatch.setattr(SV, "compare", broken)
    with pytest.raises(ControlError) as exc:
        P.estado_desde_elementos(mu="398600.4418 km^3/s^2", e="0.1", inclination="30 deg", raan="40 deg",
                                 arg_perigee="60 deg", true_anomaly="10 deg", a="8000 km")
    assert exc.value.status is ControlStatus.INCONSISTENT
    with pytest.raises(ControlError) as exc:
        P.propagar_estado(mu="398600.4418 km^3/s^2", r=["7000 km", "0 km", "0 km"],
                          v=["0 m/s", "7500 m/s", "0 m/s"], time="100 s")
    assert exc.value.status is ControlStatus.INCONSISTENT
