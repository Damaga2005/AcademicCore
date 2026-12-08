# SPDX-License-Identifier: MIT
"""Dominio: coordenadas topocéntricas (EPSG 9836/9837), geográficas ↔ geocéntricas con 1/f, rechazos.

Oráculo independiente: en float, la base local (este, norte, arriba) se construye como gradientes numéricos de la
posición sobre el elipsoide respecto de λ y φ y como la normal geodésica, sin usar la matriz del motor."""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P

A, INVF = 6378137.0, 298.257223563
W = dict(equatorial_radius="6378137 m", inverse_flattening="298.257223563")


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def _xyz(lat, lon, h):
    f = 1 / INVF
    e2 = 2 * f - f * f
    n = A / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    return ((n + h) * math.cos(lat) * math.cos(lon), (n + h) * math.cos(lat) * math.sin(lon),
            (n * (1 - e2) + h) * math.sin(lat))


def _unit(v):
    m = math.sqrt(sum(c * c for c in v))
    return tuple(c / m for c in v)


def _oracle(lat0, lon0, h0, pt):
    o = _xyz(lat0, lon0, h0)
    d = 1e-6
    east = _unit([b - a for a, b in zip(_xyz(lat0, lon0 - d, h0), _xyz(lat0, lon0 + d, h0))])
    north = _unit([b - a for a, b in zip(_xyz(lat0 - d, lon0, h0), _xyz(lat0 + d, lon0, h0))])
    up = _unit([b - a for a, b in zip(_xyz(lat0, lon0, h0 - 1), _xyz(lat0, lon0, h0 + 1))])
    diff = [p - q for p, q in zip(pt, o)]
    return tuple(sum(a * b for a, b in zip(axis, diff)) for axis in (east, north, up))


@pytest.mark.parametrize("lat0,lon0,h0,lat,lon,h", [
    (55, 5, 200, 53.8, 2.1, 73), (-33.9, 151.2, 50, -34.5, 150.0, 900), (0, 179.9, 0, 0.5, -179.8, 10000),
    (89.5, -45, 3000, 88.0, 135, 0), (40, -3.7, 650, 40.5, -3.0, 36000e3)])
def test_contra_base_local_float(lat0, lon0, h0, lat, lon, h):
    r = math.radians
    x = P.topocentricas(origin=dict(latitude=f"{lat0} deg", longitude=f"{lon0} deg", height=f"{h0} m"),
                        point=dict(latitude=f"{lat} deg", longitude=f"{lon} deg", height=f"{h} m"), **W)
    assert x.verified
    ref = _oracle(r(lat0), r(lon0), h0, _xyz(r(lat), r(lon), h))
    scale = max(1.0, math.dist(ref, (0, 0, 0)))
    for got, exp in zip((x.east_m, x.north_m, x.up_m), ref):
        assert abs(float(got) - exp) <= 1e-6 * scale


def test_ida_y_vuelta_y_origen_mismo_punto():
    org = dict(latitude="10 deg", longitude="20 deg", height="5 m")
    x = P.topocentricas(origin=org, point=org, **W)
    assert max(abs(x.east_m), abs(x.north_m), abs(x.up_m)) < D("1E-30")
    t, g = P.desde_topocentricas(east="1000 m", north="-2000 m", up="300 m", origin=org, **W)
    assert t.verified and g.verified
    y = P.topocentricas(origin=org, point=dict(x=f"{t.point_ecef[0]} m", y=f"{t.point_ecef[1]} m",
                                               z=f"{t.point_ecef[2]} m"), **W)
    assert abs(y.east_m - 1000) < D("1E-30") and abs(y.north_m + 2000) < D("1E-30") and abs(y.up_m - 300) < D("1E-30")


def test_un_metro_hacia_arriba_es_w():
    o = P.geocentricas(latitude="45 deg", longitude="30 deg", height="0 m", **W)
    p = P.geocentricas(latitude="45 deg", longitude="30 deg", height="1 m", **W)
    assert o.verified and p.verified
    x = P.topocentricas(origin=dict(x=f"{o.ecef[0]} m", y=f"{o.ecef[1]} m", z=f"{o.ecef[2]} m"),
                        point=dict(x=f"{p.ecef[0]} m", y=f"{p.ecef[1]} m", z=f"{p.ecef[2]} m"), **W)
    assert abs(x.up_m - 1) < D("1E-30") and abs(x.east_m) < D("1E-30") and abs(x.north_m) < D("1E-30")


def test_achatamiento_directo_equivale():
    a = P.geocentricas(latitude="45 deg", longitude="30 deg", height="0 m", equatorial_radius="6378137 m",
                       inverse_flattening="298.257223563")
    b = P.geocentricas(latitude="45 deg", longitude="30 deg", height="0 m", equatorial_radius="6378137 m",
                       flattening=str(D(1) / D("298.257223563")))
    assert max(abs(u - v) for u, v in zip(a.ecef, b.ecef)) < D("1E-30")


@pytest.mark.parametrize("kw", [
    dict(equatorial_radius="6378137 m"),
    dict(equatorial_radius="6378137 m", flattening="0.003", inverse_flattening="298"),
    dict(equatorial_radius="6378137 m", inverse_flattening="1"),
    dict(equatorial_radius="6378137 m", inverse_flattening="-298"),
])
def test_rechazos_achatamiento(kw):
    with pytest.raises(ControlError):
        P.geocentricas(latitude="10 deg", longitude="0 deg", height="0 m", **kw)


@pytest.mark.parametrize("origin", [dict(x="1 m", y="2 m"), dict(latitude="10 deg", longitude="0 deg"),
                                    dict(x="1 m", y="2 m", z="3 m", height="0 m")])
def test_rechazos_origen(origin):
    with pytest.raises(ControlError):
        P.topocentricas(origin=origin, point=dict(x="7000000 m", y="0 m", z="0 m"), **W)
