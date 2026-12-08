# SPDX-License-Identifier: MIT
"""AE parábola (AS-29): ecuación de Barker directa e inversa (Cardano).

Oráculos independientes del motor:
- cuadratura scipy de dt = r²/h dν;
- raíz scipy (brentq) de Barker en float;
- límite e → 1⁺ de ``hyperbolic_time`` con r_p fijo.

También se cubren el dominio, la simetría, el caso R grande (cancelación) y una prueba de
fallo cerrado. Validan los casos nombrados; no prueban corrección general.
"""

from __future__ import annotations

import dataclasses
import decimal
import math
from decimal import Decimal as D

import pytest
from scipy.integrate import quad
from scipy.optimize import brentq

from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P

MU = D("3.986004418E14")
RAD = D(math.pi) / 180


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


@pytest.mark.parametrize("rp,nu_deg", [(7.0e6, 30), (7.0e6, 120), (6.6e6, 179), (4.2e7, -90), (7.0e6, 0)])
def test_time_vs_quadrature(rp, nu_deg):
    res = OS.parabolic_time(D(rp), D(nu_deg) * RAD, MU)
    assert all(c.passed for c in res.checks)
    p, mu = 2 * rp, float(MU)
    h = math.sqrt(mu * p)
    ref, _ = quad(lambda n: (p / (1 + math.cos(n))) ** 2 / h, 0, math.radians(nu_deg),
                  epsabs=0, epsrel=1e-13, limit=200)
    assert math.isclose(float(res.dt), ref, rel_tol=1e-9, abs_tol=1e-9)


@pytest.mark.parametrize("rp,dt", [(7.0e6, 600), (7.0e6, 86400), (7.0e6, -3000), (1.0e6, 1.0e9), (7.0e6, 0)])
def test_inverse_vs_brentq(rp, dt):
    res = OS.parabolic_anomaly_after(D(rp), D(dt), MU)
    assert all(c.passed for c in res.checks)
    k = 0.5 * math.sqrt((2 * rp) ** 3 / float(MU))
    d = brentq(lambda x: k * (x + x ** 3 / 3) - dt, -1e6, 1e6, xtol=1e-14, rtol=1e-15)
    assert abs(float(res.true_rad) - 2 * math.atan(d)) < 1e-10


def test_limit_of_hyperbola():
    rp, nu = D("7.0E6"), D(100) * RAD
    par = OS.parabolic_time(rp, nu, MU).dt
    prev = None
    for k in (4, 6, 8):
        e = 1 + D(10) ** -k
        hyp = OS.hyperbolic_time(rp / (1 - e), e, D(0), nu, MU).dt_s
        err = abs(hyp - par)
        if prev is not None:
            assert err < prev / 50       # converge linealmente en e − 1
        prev = err
    assert prev / par < D("1E-6")


def test_state_and_symmetry():
    RAD = decimal_pi() / 180
    a = OS.parabolic_time(D(1), D(60) * RAD, D(1))
    b = OS.parabolic_time(D(1), -D(60) * RAD, D(1))
    assert b.dt == -a.dt
    assert abs(a.flight_path_rad - D(30) * RAD) < D("1E-40")
    assert abs(a.r - D(4) / 3) < D("1E-40")          # p/(1+cos60°) = 2/1.5
    assert abs(a.v ** 2 - 2 / a.r) < D("1E-40")
    assert a.p == 2


def test_large_R_no_cancellation():
    res = OS.parabolic_anomaly_after(D(1), D("1E30"), D(1))
    assert all(c.passed for c in res.checks)
    assert D(179) * RAD < res.true_rad < D(180) * RAD


@pytest.mark.parametrize("args", [(D(0), D(1), D(1)), (D(1), D(1), D(-1)), (D("NaN"), D(1), D(1))])
def test_domain(args):
    with pytest.raises(ControlError) as e:
        OS.parabolic_anomaly_after(*args)
    assert e.value.status == ControlStatus.INVALID


def test_nu_domain():
    with pytest.raises(ControlError):
        OS.parabolic_time(D(1), D(180) * RAD + D("1E-10"), D(1))


def test_problems_si_and_errors():
    res = P.tiempo_parabolico(mu="398600.4418 km^3/s^2", r_perigee="7000 km", true_anomaly="90 deg")
    assert res.units == "SI" and res.dt > 0
    alt = P.tiempo_parabolico(mu="398600.4418 km^3/s^2", altitude_perigee="622 km",
                              body_radius="6378 km", true_anomaly="90 deg")
    assert alt.dt == res.dt
    with pytest.raises(ControlError):
        P.tiempo_parabolico(mu="1 AU^3/TU^2", r_perigee="1 km", radius="2 AU")   # mezcla
    with pytest.raises(ControlError):
        P.tiempo_parabolico(mu="1 AU^3/TU^2", r_perigee="1 AU")                  # falta ν o r
    with pytest.raises(ControlError):
        P.tiempo_parabolico(mu="1 AU^3/TU^2", r_perigee="1 AU", radius="0.5 AU")  # r < r_p
    with pytest.raises(ControlError):
        P.anomalia_tras_parabola(mu="1 AU^3/TU^2", r_perigee="1 AU", elapsed="2 s")


def test_fail_closed(monkeypatch):
    real = OS._parabolic_state

    def broken(*a):
        res = real(*a)
        return dataclasses.replace(res, checks=res.checks[:1] + (dataclasses.replace(res.checks[1], passed=False),))
    monkeypatch.setattr(OS, "_parabolic_state", broken)
    with pytest.raises(ControlError) as e:
        P.anomalia_tras_parabola(mu="1 AU^3/TU^2", r_perigee="1 AU", elapsed="1 TU")
    assert e.value.status == ControlStatus.INCONSISTENT
