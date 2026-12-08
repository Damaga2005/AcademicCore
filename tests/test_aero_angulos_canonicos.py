# SPDX-License-Identifier: MIT
"""Dominio del modo canónico (DU) de ``angulos_observacion`` y de la latitud en grados/minutos (TV-16).

Metamórfico: la geometría es homogénea en longitud. El mismo caso en km, con R = 6378 km y r escalado, debe dar
los mismos AZ/EL y un alcance escalado por R. Ese camino SI es el ya existente, que tiene sus propios tests.
"""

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


@pytest.mark.parametrize("lat,lst,r", [
    ("37 deg 12.8 arcmin", "90 deg", ("4.6669", "4.6669", "0")),
    ("12 deg 30 arcmin S", "200 deg", ("-3", "1.5", "2")),
    ("60 deg", "15 deg", ("1.2", "0.3", "0.9")),
])
def test_canonico_igual_que_si_escalado(lat, lst, r):
    R = D(6378)
    a = P.angulos_observacion(r=[f"{x} DU" for x in r], latitude=lat, height="0 DU",
                              equatorial_radius="1 DU", local_sidereal=lst)
    b = P.angulos_observacion(r=[f"{D(x) * R} km" for x in r], latitude=lat,
                              height="0 km", equatorial_radius=f"{R} km", local_sidereal=lst)
    assert (a.azimuth_rad - b.azimuth_rad).copy_abs() < D("1E-40")
    assert (a.elevation_rad - b.elevation_rad).copy_abs() < D("1E-40")
    assert (a.range * R * 1000 - b.range_m).copy_abs() < D("1E-35")
    assert a.units == "canónicas (DU)" and b.units == "SI"


def test_latitud_dms_y_signo():
    n = P.angulos_observacion(r=["0 DU", "3 DU", "1 DU"], latitude="30 deg 30 arcmin N", height="0 DU",
                              equatorial_radius="1 DU", local_sidereal="90 deg")
    d = P.angulos_observacion(r=["0 DU", "3 DU", "1 DU"], latitude="30.5 deg", height="0 DU",
                              equatorial_radius="1 DU", local_sidereal="90 deg")
    s = P.angulos_observacion(r=["0 DU", "3 DU", "-1 DU"], latitude="30 deg 30 arcmin S", height="0 DU",
                              equatorial_radius="1 DU", local_sidereal="90 deg")
    assert n.elevation_rad == d.elevation_rad
    assert (n.elevation_rad - s.elevation_rad).copy_abs() < D("1E-40")     # simetría N/S


def test_ned_es_sez_con_signos():
    x = P.angulos_observacion(r=["0 DU", "3 DU", "1 DU"], latitude="20 deg", height="0 DU",
                              equatorial_radius="1 DU", local_sidereal="70 deg")
    assert x.ned == (-x.sez[0], x.sez[1], -x.sez[2])


@pytest.mark.parametrize("kw", [
    dict(jd_ut="2451545.0"),                         # fecha: solo SI
    dict(local_sidereal=None),                       # falta θ
    dict(r=["1 km", "3 DU", "1 DU"]),                # mezcla de unidades
    dict(height="0 km"),                             # altura en SI con R en DU
    dict(latitude="30 deg 75 arcmin"),               # minutos ≥ 60
    dict(pressure="1013 hPa", temperature="288 K"),  # refracción: solo SI
    dict(equatorial_radius="0 DU"),
])
def test_invalidos(kw):
    base = dict(r=["0 DU", "3 DU", "1 DU"], latitude="20 deg", height="0 DU", equatorial_radius="1 DU",
                local_sidereal="70 deg")
    base.update(kw)
    with pytest.raises(ControlError):
        P.angulos_observacion(**base)
