"""AE-A03: topografía y ondulación del geoide, Rec. ITU-R P.1511-3, desde los mapas oficiales.

Regla 11, hoja «P.1511 TOPO» de «Validation examples for Study Group 3», v8.3.0 (15 casos de
h_s y 15 de h_EGM2008). Aquí solo se transcriben lat/lon y el valor oficial; el motor lee los
mapas (``TOPO.dat`` y ``EGM2008.txt``, descargados y verificados por ``infrastructure.itu_maps``)
e interpola (bicúbica de 16 nodos). Tolerancia relativa 1E-12 (la hoja da unos 15 dígitos,
calculados en coma flotante doble); con oficial 0 se exige 0 exacto.

El núcleo bicúbico (P.1144-13 Anexo §2, a = −0,5) está contrastado con el texto; esta hoja valida
estos 30 valores. Las pruebas sintéticas del final (sin mapas) fijan propiedades
del núcleo: reproduce los nodos y los polinomios de grado ≤ 2 (propiedad conocida de Keys con
a = −0,5), y el desplazamiento de longitud ±360°.

Mapas: caché (``ACADEMIC_CORE_ITU_MAPS`` o ``<user_data_dir>/itu_maps``); solo se descargan con
``ACADEMIC_CORE_ITU_MAPS_DOWNLOAD=1``. Sin mapas, los casos oficiales se saltan como NO VERIFICADO.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid
from academic_core.domain.circuits.satcom.topography import (
    geoid_undulation_m,
    height_above_ellipsoid_m,
    height_above_geoid_m,
    topographic_height_m,
)

TOL = D("1E-12")

HS = [   # (lat °N, lon °E, h_s m), columnas C-E de «P.1511 TOPO»
    (0, 0, 0), (0, -179.5, 0), (0, 179.5, 0), (89.5, -179.5, 0), (89.5, 179.5, 0),
    (-89.5, -179.5, 2924.93359375), (-89.5, 179.5, 2927.1171875), (51, 10, 334.367187500004),
    (-51, -10, 0), (51.5, -0.14, 31.382983999999), (41.9, 12.49, 46.1229880100015), (33.94, 18.43, 0),
    (3.133, 101.7, 51.2514559528945), (28.717, 77.3, 209.383698952704), (9.05, 38.7, 2539.8618775),
]
EGM = [  # (lat °N, lon °E, h_EGM2008 m), columnas G-I
    (0, 0, 17.2), (0, -179.5, 21), (0, 179.5, 21.7), (89.5, -179.5, 13.7), (89.5, 179.5, 13.7),
    (-89.5, -179.5, -30.3), (-89.5, 179.5, -30.3), (51, 10, 47), (-51, -10, 26.9), (51.5, -0.14, 46.068),
    (41.9, 12.49, 48.387729408), (33.94, 18.43, 27.480010706944), (3.133, 101.7, -3.00050768412155),
    (28.717, 77.3, -52.5176511895552), (9.05, 38.7, -6.85034880000006),
]


def _d(x):
    return D(repr(x))


def _rel(got, official):
    o = _d(official)
    if o == 0:
        return D(0) if got == 0 else D("Infinity")
    return abs(got - o) / abs(o)


@pytest.fixture(scope="module")
def maps():
    from academic_core.infrastructure.itu_maps import ItuMapsUnavailable, load_p1511
    try:
        return load_p1511(download=os.environ.get("ACADEMIC_CORE_ITU_MAPS_DOWNLOAD") == "1")
    except ItuMapsUnavailable as exc:
        pytest.skip(f"NO VERIFICADO: mapas de P.1511-3 no disponibles ({exc})")


@pytest.mark.parametrize("lat, lon, hs", HS, ids=[f"{c[0]},{c[1]}" for c in HS])
def test_altura_topografica_oficial(maps, lat, lon, hs):
    topo, _ = maps
    assert _rel(topographic_height_m(topo_grid=topo, latitude_deg=_d(lat), longitude_deg=_d(lon)), hs) <= TOL


@pytest.mark.parametrize("lat, lon, h", EGM, ids=[f"{c[0]},{c[1]}" for c in EGM])
def test_ondulacion_del_geoide_oficial(maps, lat, lon, h):
    _, egm = maps
    assert _rel(geoid_undulation_m(egm_grid=egm, latitude_deg=_d(lat), longitude_deg=_d(lon)), h) <= TOL


def test_conversion_de_alturas_ec_3_y_4(maps):
    """Sin caso oficial: (3) y (4) son inversas y usan h_EGM2008 del motor."""
    _, egm = maps
    lat, lon = D("51.5"), D("-0.14")
    n = geoid_undulation_m(egm_grid=egm, latitude_deg=lat, longitude_deg=lon)
    hg = height_above_geoid_m(egm_grid=egm, height_above_ellipsoid_m=D(100), latitude_deg=lat, longitude_deg=lon)
    assert hg == D(100) - n
    assert height_above_ellipsoid_m(egm_grid=egm, height_above_geoid_m=hg, latitude_deg=lat,
                                    longitude_deg=lon) == D(100)


def test_rejilla_equivocada(maps):
    topo, egm = maps
    with pytest.raises(ControlError):
        topographic_height_m(topo_grid=egm, latitude_deg=0, longitude_deg=0)
    with pytest.raises(ControlError):
        geoid_undulation_m(egm_grid=topo, latitude_deg=0, longitude_deg=0)


# --- núcleo bicúbico en rejillas sintéticas (sin mapas) -----------------------------------

def _grid(f, rows=8, cols=10, lat_first=10, lat_step=-1, lon_first=-180, lon_step=1):
    text = "\n".join(" ".join(str(f(lat_first + i * lat_step, lon_first + j * lon_step)) for j in range(cols))
                     for i in range(rows))
    return ItuGrid(text=text, lat_first=lat_first, lat_step=lat_step, lon_first=lon_first, lon_step=lon_step,
                   rows=rows, columns=cols, name="sintética")


def test_bicubica_reproduce_nodos_y_cuadraticas():
    g = _grid(lambda la, lo: 3 * la * la - 2 * la * lo + 5 * lo * lo - 7 * la + lo + 11)
    for la, lo in [(D(8), D(-178)), (D("7.3"), D("-176.6")), (D("5.05"), D("-174.95")), (D(5), D("-177.5"))]:
        want = 3 * la * la - 2 * la * lo + 5 * lo * lo - 7 * la + lo + 11
        assert abs(g.interpolate_bicubic(la, lo) - want) <= D("1E-40")


def test_bicubica_no_reproduce_cubicas():
    """Keys a = −0,5 reproduce hasta grado 2; una cúbica no (en el punto medio sí, por simetría)."""
    g = _grid(lambda la, lo: lo ** 3)
    assert g.interpolate_bicubic(D(6), D("-176.5")) == D("-176.5") ** 3
    # Catmull-Rom (Keys a = −0,5) sobre x³ con paso 1: error p(t) − x³ = t(1 − t)(1 − 2t), t = parte fraccionaria
    for lo, t in ((D("-176.25"), D("0.75")), (D("-176.75"), D("0.25"))):
        assert g.interpolate_bicubic(D(6), lo) - lo ** 3 == t * (1 - t) * (1 - 2 * t)


def test_bicubica_rango_util_y_longitud():
    """8 filas (lat 10…3) y 10 columnas (lon 170…179): útil r, c ∈ [1, n − 2] → lat 9…4, lon 171…178."""
    g = _grid(lambda la, lo: la + 2 * lo, cols=10, lon_first=170, lon_step=1)
    assert g.interpolate_bicubic(D(9), D(171)) == D(9) + 2 * D(171)            # primer nodo útil
    assert g.interpolate_bicubic(D(4), D(178)) == D(4) + 2 * D(178)            # último nodo útil
    assert g.interpolate_bicubic(D("4.5"), D("177.5")) == D("4.5") + 2 * D("177.5")   # tramo final
    assert g.interpolate_bicubic(D(5), D(-183)) == D(5) + 2 * D(177)           # −183 ≡ 177
    assert g.interpolate_bicubic(D(5), D(532)) == D(5) + 2 * D(172)            # 532 ≡ 172
    for la, lo in [(D("9.5"), D(175)), (D(10), D(175)), (D("3.5"), D(175)), (D(5), D("170.5")),
                   (D(5), D("178.5"))]:
        with pytest.raises(ControlError):
            g.interpolate_bicubic(la, lo)
