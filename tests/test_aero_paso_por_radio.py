# SPDX-License-Identifier: MIT
"""Dominio de ``radius_crossing`` y de las vistas r, v de ``KeplerTime``.

Oráculo independiente: propagar en float la anomalía media t·n con Newton propio y recuperar r."""

from __future__ import annotations

import decimal
import math
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import radius_crossing as RC


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


MU = D("3.986004418E14")


def _r_float_ellipse(a, e, mu, t):
    m = math.sqrt(mu / a ** 3) * t
    E = m if e < 0.8 else math.pi
    for _ in range(60):
        E -= (E - e * math.sin(E) - m) / (1 - e * math.cos(E))
    return a * (1 - e * math.cos(E))


def _r_float_hyper(a, e, mu, t):
    m = math.sqrt(mu / (-a) ** 3) * t
    H = math.asinh(m / e)
    for _ in range(80):
        H -= (e * math.sinh(H) - H - m) / (e * math.cosh(H) - 1)
    return a * (1 - e * math.cosh(H))


def test_oraculo_elipse():
    rng = random.Random(11)
    for _ in range(25):
        a = rng.uniform(7e6, 4e7)
        e = rng.uniform(0.01, 0.95)
        r = rng.uniform(a * (1 - e) * 1.001, a * (1 + e) * 0.999)
        x = RC.radius_crossing(mu_m3_s2=MU, e=D(repr(e)), r_m=D(repr(r)), a_m=D(repr(a)))
        assert x.verified and x.elliptic
        for t in (float(x.t_s), float(x.t_inbound_s)):
            assert abs(_r_float_ellipse(a, e, float(MU), t) - r) < 1e-6 * r
        assert abs(x.t_s + x.t_inbound_s - x.period_s) < D("1E-30")
        assert abs(x.dt_through_apoapsis_s + x.dt_through_periapsis_s - x.period_s) < D("1E-30")


def test_oraculo_hiperbola():
    rng = random.Random(12)
    for _ in range(25):
        e = rng.uniform(1.01, 5)
        a = -rng.uniform(5e6, 5e8)
        rp = a * (1 - e)
        r = rp * rng.uniform(1.01, 20)
        x = RC.radius_crossing(mu_m3_s2=MU, e=D(repr(e)), r_m=D(repr(r)), a_m=D(repr(a)))
        assert x.verified and not x.elliptic
        assert abs(_r_float_hyper(a, e, float(MU), float(x.t_s)) - r) < 1e-6 * r
        assert x.t_inbound_s == -x.t_s and x.nu_inbound_deg == -x.nu_deg


def test_v_inf_equivale_a_a():
    vinf = D("10000")
    a = -(MU / vinf ** 2)
    x = RC.radius_crossing(mu_m3_s2=MU, e=D("1.07"), r_m=D("1E8"), v_inf_m_s=vinf)
    y = RC.radius_crossing(mu_m3_s2=MU, e=D("1.07"), r_m=D("1E8"), a_m=a)
    assert x.t_s == y.t_s and x.a_m == a
    assert abs(x.speed_m_s ** 2 - (vinf ** 2 + 2 * MU / D("1E8"))) < D("1E-20")


@pytest.mark.parametrize("kw,status", [
    (dict(e=D(".5"), r_m=D("1E7"), a_m=D("1E7")), ControlStatus.INVALID),        # r = a: válido (ν = 120°); se comprueba aparte abajo
    (dict(e=D(".5"), r_m=D("1.6E7"), a_m=D("1E7")), ControlStatus.INVALID),      # más allá del apoapsis
    (dict(e=D(".5"), r_m=D("4E6"), a_m=D("1E7")), ControlStatus.INVALID),        # dentro del periapsis
    (dict(e=D(".5"), r_m=D("1.5E7"), a_m=D("1E7")), ControlStatus.UNSUPPORTED),  # apoapsis exacto
    (dict(e=D(".5"), r_m=D("5E6"), a_m=D("1E7")), ControlStatus.UNSUPPORTED),    # periapsis exacto
    (dict(e=D(1), r_m=D("1E7"), a_m=D("1E7")), ControlStatus.UNSUPPORTED),
    (dict(e=D(0), r_m=D("1E7"), a_m=D("1E7")), ControlStatus.INVALID),
    (dict(e=D("1.5"), r_m=D("1E7"), a_m=D("1E7")), ControlStatus.INVALID),
    (dict(e=D(".5"), r_m=D("1E7"), a_m=D("-1E7")), ControlStatus.INVALID),
    (dict(e=D(".5"), r_m=D("1E7"), v_inf_m_s=D("1000")), ControlStatus.INVALID),
    (dict(e=D("1.5"), r_m=D("1E7"), a_m=D("-1E7"), v_inf_m_s=D("1000")), ControlStatus.INVALID),
    (dict(e=D("1.5"), r_m=D("1E7")), ControlStatus.INVALID),
    (dict(e=D(".5"), r_m=D("1E7"), a_m=D(0)), ControlStatus.INVALID),
])
def test_rechazos(kw, status):
    if kw.get("r_m") == D("1E7") and kw.get("a_m") == D("1E7") and kw["e"] == D(".5"):
        x = RC.radius_crossing(mu_m3_s2=MU, **kw)     # r = a: válido (ν = 120°)
        assert x.verified and abs(x.nu_deg - 120) < D("1E-30")
        return
    with pytest.raises(ControlError) as e:
        RC.radius_crossing(mu_m3_s2=MU, **kw)
    assert e.value.status is status


def test_hiperbola_sin_paso_por_apoapsis():
    x = RC.radius_crossing(mu_m3_s2=MU, e=D(2), r_m=D("2E7"), a_m=D("-1E7"))
    with pytest.raises(ControlError):
        _ = x.dt_through_apoapsis_s


def test_keplertime_r_v_frente_a_estado_en_anomalia():
    k = P.anomalia_tras(mu="3.986E5 km^3/s^2", true_anomaly_0="0 deg", elapsed="4 hr", a="25512 km", e=".625")
    s = P.estado_en_anomalia(mu="3.986E5 km^3/s^2", a="25512 km", e=".625", true_anomaly=f"{k.true_rad} rad")
    assert abs(k.r_m - s.r_m) < D("1E-20") * k.r_m
    assert abs(k.v_m_s - s.v_m_s) < D("1E-20") * k.v_m_s


def test_a_positiva_con_e_mayor_que_uno_rechazada():
    """Con e = 3 y a > 0, p < 0 y cos ν = −0.36 caería dentro de [−1, 1]: debe rechazarse por el signo."""
    with pytest.raises(ControlError) as e:
        RC.radius_crossing(mu_m3_s2=MU, e=D(3), r_m=D("1E9"), a_m=D("1E7"))
    assert e.value.status is ControlStatus.INVALID


def test_minutos():
    x = RC.radius_crossing(mu_m3_s2=MU, e=D(2), r_m=D("2E7"), a_m=D("-1E7"))
    assert abs(x.dt_through_periapsis_min * 60 - x.dt_through_periapsis_s) < D("1E-40")
