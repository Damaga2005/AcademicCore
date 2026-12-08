# SPDX-License-Identifier: MIT
"""AE bielíptica en modo canónico: equivalencia con SI, vistas y rechazos."""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P

DU, TU = D("6378140"), D("806.8")


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def can(**kw):
    base = dict(mu="1 DU^3/TU^2", body_radius="6378.14 km", altitude_1="191 km", altitude_2="376310 km",
                rb="80 DU", time_unit="806.8 s")
    base.update(kw)
    return P.transferencia_bieliptica(**base)


def test_equivale_a_si_escalado():
    c = can()
    mu_si = DU ** 3 / TU ** 2
    s = P.transferencia_bieliptica(mu=f"{mu_si} m^3/s^2", body_radius="6378.14 km", altitude_1="191 km",
                                   altitude_2="376310 km", rb=f"{80 * DU} m")
    v = DU / TU
    for a, b in ((c.dv1_m_s, s.dv1_m_s), (c.dv2_m_s, s.dv2_m_s), (c.dv3_m_s, s.dv3_m_s),
                 (c.v1_rb, s.v1_rb), (c.v2_r2, s.v2_r2)):
        assert abs(a * v - b) <= D("1E-35") * b
    assert abs(c.a1_m * DU - s.a1_m) <= D("1E-35") * s.a1_m
    assert abs(c.transfer_time_s * TU - s.transfer_time_s) <= D("1E-35") * s.transfer_time_s
    assert abs(c.transfer_time_h - s.transfer_time_h) <= D("1E-35") * s.transfer_time_h
    assert abs(c.dv_total_canonical_km_s * 1000 - s.dv_total_m_s) <= D("1E-35") * s.dv_total_m_s
    assert (c.units, s.units) == ("canonical", "SI")


def test_radios_en_du_igual_que_altitudes():
    a = can()
    b = can(altitude_1=None, altitude_2=None, r1=f"{1 + D(191) / D('6378.14')} DU",
            r2=f"{1 + D(376310) / D('6378.14')} DU")
    assert abs(a.dv_total_m_s - b.dv_total_m_s) < D("1E-40")


def test_signo_dv3():
    x = can()
    assert x.dv3_signed < 0 and x.dv3_signed == -x.dv3_m_s
    # hacia dentro con rb = r1: la última maniobra frena también, Δv3 = vc2 − v2(r2)
    y = can(altitude_1="376310 km", altitude_2="191 km", rb="61 DU")
    assert y.dv3_signed == y.v_circ_2 - y.v2_r2 and y.dv3_signed < 0


def test_suma_de_maniobras():
    x = can()
    assert x.dv_total_m_s == x.dv1_m_s + x.dv2_m_s + x.dv3_m_s
    assert x.dv1_m_s == x.v1_r1 - x.v_circ_1 and x.dv2_m_s == x.v2_rb - x.v1_rb


def test_vistas_cerradas():
    s = P.transferencia_bieliptica(mu="398600 km^3/s^2", r1="7000 km", r2="105000 km", rb="200000 km")
    with pytest.raises(ControlError) as e:
        s.dv_total_canonical_km_s
    assert e.value.status is ControlStatus.INVALID
    assert s.transfer_time_h == s.transfer_time_s / 3600
    sin_tu = can(time_unit=None)
    for get in (lambda x: x.dv_total_canonical_km_s, lambda x: x.transfer_time_h, lambda x: x.transfer_time_days):
        with pytest.raises(ControlError) as e:
            get(sin_tu)
        assert e.value.status is ControlStatus.INVALID


@pytest.mark.parametrize("kw", [
    {"body_radius": None},
    {"r1": "1.03 DU"},                       # r1 y altitude_1 a la vez
    {"altitude_1": None},                    # ninguno
    {"rb": "80 km"},                         # rb no canónico
    {"altitude_1": None, "r1": "7000 km"},   # r1 no canónico
    {"period_1": "90 min"},                  # periodo no admitido en canónicas
    {"time_unit": "0 s"},
    {"rb": "30 DU"},                         # rb < r2
])
def test_rechazos_canonicos(kw):
    with pytest.raises(ControlError) as e:
        can(**kw)
    assert e.value.status is ControlStatus.INVALID


def test_time_unit_solo_canonico():
    with pytest.raises(ControlError) as e:
        P.transferencia_bieliptica(mu="398600 km^3/s^2", r1="7000 km", r2="105000 km", rb="200000 km",
                                   time_unit="806.8 s")
    assert e.value.status is ControlStatus.INVALID
