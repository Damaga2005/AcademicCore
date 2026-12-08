# SPDX-License-Identifier: MIT
"""Estación en el elipsoide y su inversa, y coordenadas topocéntricas: ejemplos resueltos oficiales de la Nota Guía 7-2
de EPSG/OGP (regla 11).

**Fuente.** OGP Surveying and Positioning Guidance Note number 7, part 2, *Coordinate Conversions and Transformations
including Formulas*, revisión de noviembre de 2009 (rev. 40), §2.2.1-§2.2.3, págs. 79-84. Es la documentación oficial de
fórmulas del conjunto de parámetros geodésicos EPSG (OGP, hoy IOGP). Copia descargada el 2026-12-08 del espejo de
distribución de pkgsrc (``epsg-docs-200911/G7-2.pdf``, título del PDF «GN07-2 Conversion and Transformation
Formulas_2009-11-25»), porque epsg.org solo sirve la versión vigente tras un formulario.

**Datos** (WGS 84 tal como los da la nota: a = 6378137.0 m, 1/f = 298.2572236):
- §2.2.1 (método 9602), inversa: X = 3771793.968, Y = 140253.342, Z = 5124304.349 m → φ = 0.939151101 rad
  = 53°48'33.820" N, λ = 2°07'46.380" E, h = 73.0 m.
- §2.2.2 (9836): origen XO = 3652755.3058, YO = 319574.6799, ZO = 5201547.3536 m → φO = 0.9599310885 rad,
  λO = 0.0872664625 rad; el punto anterior → U = −189013.869, V = −128642.040, W = −4220.171 m.
- §2.2.3 (9837): origen 55°N, 5°E, hO = 200 m; punto 53°48'33.82" N, 2°07'46.38" E, h = 73.0 m → mismos U, V, W
  y XO, YO, ZO = 3652755.306, 319574.680, 5201547.353 m. Inversa desde U, V, W: X, Y, Z del punto, φ = 0.9391511015
  rad, λ = 0.03716765908 rad, 53°48'33.820" N, 2°07'46.380" E, h = 73.0 m.

Las latitudes y longitudes oficiales en grados, minutos y segundos pasan por el analizador de ángulos del motor; la
tolerancia es una unidad del último dígito impreso (0.001"). El resto, una unidad del último dígito impreso.

**Discrepancias** (``xfail`` estricto, acotadas):
- 9836 λO = 0.0872664625 rad: la nota parece truncar; 5°E exactos son 0.08726646259971… rad (redondeo …626), y el
  motor da 0.08726646260198 desde los XO, YO, ZO impresos a 0.1 mm.
- 9837, λ de la inversa = 0.03716765908 rad: once decimales con U, V, W impresos al mm (1 mm a 6400 km ≈ 1.6E-10 rad);
  el motor da 0.037167659126 (4.6E-11 rad de diferencia, por debajo de la resolución de los datos impresos).
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import statement as S


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


WGS = dict(equatorial_radius="6378137.0 m", inverse_flattening="298.2572236")
PT_XYZ = dict(x="3771793.968 m", y="140253.342 m", z="5124304.349 m")
ORG_XYZ = dict(x="3652755.3058 m", y="319574.6799 m", z="5201547.3536 m")
ORG_GEO = dict(latitude="55 deg 0 min 0.000 s", longitude="5 deg 0 min 0.000 s", height="200 m")
PT_GEO = dict(latitude="53 deg 48 min 33.82 s", longitude="2 deg 7 min 46.38 s", height="73.0 m")

g9602 = lambda: P.geodesicas(**PT_XYZ, **WGS)  # noqa: E731
t9836 = lambda: P.topocentricas(origin=ORG_XYZ, point=PT_XYZ, **WGS)  # noqa: E731
o9837 = lambda: P.geocentricas(**ORG_GEO, **WGS)  # noqa: E731
t9837 = lambda: P.topocentricas(origin=ORG_GEO, point=PT_GEO, **WGS)  # noqa: E731
i9837 = lambda: P.desde_topocentricas(east="-189013.869 m", north="-128642.040 m", up="-4220.171 m",  # noqa: E731
                                      origin=ORG_GEO, **WGS)


def _ok(x):
    return x.verified if hasattr(x, "verified") else all(v.verified for v in x)


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


LAMO = "la nota trunca: 5° = 0.08726646259971… rad se redondea a 0.0872664626; el motor da 0.08726646260198"
LAMI = ("la nota da 11 decimales con U, V, W redondeados al mm (1 mm ≈ 1.6E-10 rad); el motor, con los U, V, W "
        "impresos, da 0.037167659126")
CASES = [
    ("9602-phi-rad", g9602, lambda x: x.latitude_rad, "0.939151101"),
    ("9602-h", g9602, lambda x: x.height_m, "73.0"),
    ("9836-phiO-rad", t9836, lambda x: x.origin.latitude_rad, "0.9599310885"),
    _x(LAMO, "9836-lamO-rad", t9836, lambda x: x.origin.longitude_rad, "0.0872664625"),
    ("9836-U", t9836, lambda x: x.east_m, "-189013.869"),
    ("9836-V", t9836, lambda x: x.north_m, "-128642.040"),
    ("9836-W", t9836, lambda x: x.up_m, "-4220.171"),
    ("9837-XO", o9837, lambda x: x.ecef[0], "3652755.306"),
    ("9837-YO", o9837, lambda x: x.ecef[1], "319574.680"),
    ("9837-ZO", o9837, lambda x: x.ecef[2], "5201547.353"),
    ("9837-U", t9837, lambda x: x.east_m, "-189013.869"),
    ("9837-V", t9837, lambda x: x.north_m, "-128642.040"),
    ("9837-W", t9837, lambda x: x.up_m, "-4220.171"),
    ("9837inv-X", i9837, lambda x: x[0].point_ecef[0], "3771793.968"),
    ("9837inv-Y", i9837, lambda x: x[0].point_ecef[1], "140253.342"),
    ("9837inv-Z", i9837, lambda x: x[0].point_ecef[2], "5124304.349"),
    ("9837inv-phi-rad", i9837, lambda x: x[1].latitude_rad, "0.9391511015"),
    _x(LAMI, "9837inv-lam-rad", i9837, lambda x: x[1].longitude_rad, "0.03716765908"),
    ("9837inv-h", i9837, lambda x: x[1].height_m, "73.0"),
]
DMS = [
    ("9602-lat", g9602, lambda x: x.latitude_rad, "53 deg 48 min 33.820 s"),
    ("9602-lon", g9602, lambda x: x.longitude_rad, "2 deg 7 min 46.380 s"),
    ("9837inv-lat", i9837, lambda x: x[1].latitude_rad, "53 deg 48 min 33.820 s"),
    ("9837inv-lon", i9837, lambda x: x[1].longitude_rad, "2 deg 7 min 46.380 s"),
]


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


def _is_param(c):
    return hasattr(c, "marks")


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_epsg_gn7_2(cid, f, get, official):
    x = f()
    assert _ok(x)
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


@pytest.mark.parametrize("cid,f,get,official", DMS, ids=[c[0] for c in DMS])
def test_epsg_gn7_2_dms(cid, f, get, official):
    x = f()
    assert _ok(x)
    assert (get(x) - S.parse(official, "angle")).copy_abs() <= S.parse("0.001 arcsec", "angle"), (cid, get(x))


def test_discrepancias_acotadas():
    bounds = {"9836-lamO-rad": D("1.1E-10"), "9837inv-lam-rad": D("1.6E-10")}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_recuento():
    assert (len(CASES) + len(DMS), sum(_is_param(c) for c in CASES)) == (23, 2)
