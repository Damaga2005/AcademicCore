# SPDX-License-Identifier: MIT
"""Modo canónico de ``estado_desde_elementos``: igual al SI escalado, vistas sin unidad y km cerradas."""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


DU, MU = D("6378137"), D("3.986004418E14")
ANG = dict(e=".832", true_anomaly="92.335 deg", inclination="87.87 deg", raan="227.9 deg", arg_perigee="53.39 deg")


@pytest.mark.parametrize("key", ["a", "p"])
def test_canonico_igual_a_si_escalado(key):
    val = D("5.64") if key == "a" else D("1.7")
    can = P.estado_desde_elementos(mu="1 DU^3/TU^2", **{key: f"{val} DU"}, **ANG)
    si = P.estado_desde_elementos(mu=f"{MU} m^3/s^2", **{key: f"{val * DU} m"}, **ANG)
    vs = (MU / DU).sqrt()
    for k in range(3):
        assert abs(si.r_vec[k] - can.r_component(k) * DU) < D("1E-30") * DU
        assert abs(si.v_vec[k] - can.v_component(k) * vs) < D("1E-30") * vs
    assert abs(si.h - can.h * DU * vs) < D("1E-25") * DU * vs
    assert can.units == "canonical" and si.units == "SI"
    assert abs(can.r - (sum(can.r_component(k) ** 2 for k in range(3))).sqrt()) < D("1E-40")


def test_km_cerrado_en_canonicas():
    can = P.estado_desde_elementos(mu="1 DU^3/TU^2", a="5.64 DU", **ANG)
    for f in (lambda: can.r_km(0), lambda: can.v_km_s(0), lambda: can.h_km2_s,
              lambda: can.r_perifocal_km(0), lambda: can.v_perifocal_km_s(0)):
        with pytest.raises(ControlError):
            f()


@pytest.mark.parametrize("kw", [dict(h="1.3 DU"), dict(h="1.3 DU", a="5.64 DU"), dict(a="5.64 km"), dict(p="1.7 m"), dict()])
def test_rechazos_canonico(kw):
    with pytest.raises(ControlError):
        P.estado_desde_elementos(mu="1 DU^3/TU^2", **kw, **ANG)
