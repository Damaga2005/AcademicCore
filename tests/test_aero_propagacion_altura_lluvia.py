"""AE-A03: altura de lluvia, Rec. ITU-R P.839-4 (mapa h0 + 0,36 km).

Regla 11, hoja «P.839-4 Rain_Height» de «Validation examples for Study Group 3», v8.3.0
(SHA-256 en ``docs/labs/AEROSPACE_VALIDACION_OFICIAL_ITU.md``). Se transcriben solo las
entradas (latitud, longitud) y los oficiales h0 y h_R; el mapa forma parte de la
Recomendación y va en el motor (``satcom.p839_h0``, cuyo SHA-256 se reconstruye aquí).

Tolerancia 1E-12 relativa (la de las demás hojas), fijada antes de ejecutar.
"""

from __future__ import annotations

import hashlib
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom.p839_h0 import H0_LINES
from academic_core.domain.circuits.satcom.rain_height import rain_height

CASES = (
    ("3.133", "101.7", 4.5979744, 4.9579744),
    ("22.9", "-43.23", 3.79877866666667, 4.15877866666667),
    ("23", "30", 4.168, 4.528),
    ("25.78", "-80.22", 4.20946133333333, 4.56946133333334),
    ("28.717", "77.3", 4.89820404444444, 5.25820404444445),
    ("33.94", "18.43", 2.20330275555556, 2.56330275555556),
    ("41.9", "12.49", 2.68749333333333, 3.04749333333333),
    ("51.5", "-0.14", 2.09273333333333, 2.45273333333333),
)
TOL = D("1E-12")


@pytest.mark.parametrize("lat, lon, h0, hr", CASES, ids=[f"{c[0]},{c[1]}" for c in CASES])
def test_p839_hoja_oficial(lat, lon, h0, hr):
    r = rain_height(latitude_deg=D(lat), longitude_deg=D(lon))
    assert abs(r.zero_isotherm_km - D(repr(h0))) / D(repr(h0)) <= TOL
    assert abs(r.rain_height_km - D(repr(hr))) / D(repr(hr)) <= TOL


def test_mapa_reconstruye_el_fichero_oficial():
    data = ("\r\n".join(H0_LINES) + "\r\n").encode("ascii")
    assert hashlib.sha256(data).hexdigest() == "a94d7369568786fdc6de57eeddadab59202878cb415c882428b9b8230813cac3"


# ---------------- Propiedades y dominio (no oficiales) ----------------

def _node(i, j):
    return D(H0_LINES[i].split()[j])


@pytest.mark.parametrize("i, j", [(0, 0), (40, 13), (60, 120), (75, 200), (120, 240), (119, 239)])
def test_en_los_nodos_devuelve_el_valor_del_mapa(i, j):
    r = rain_height(latitude_deg=90 - D("1.5") * i, longitude_deg=D("1.5") * j)
    assert r.zero_isotherm_km == _node(i, j)
    assert r.rain_height_km == _node(i, j) + D("0.36")


def test_bilineal_en_el_centro_de_una_celda_es_la_media():
    i, j = 30, 50
    r = rain_height(latitude_deg=90 - D("1.5") * i - D("0.75"), longitude_deg=D("1.5") * j + D("0.75"))
    mean = (_node(i, j) + _node(i, j + 1) + _node(i + 1, j) + _node(i + 1, j + 1)) / 4
    assert abs(r.zero_isotherm_km - mean) < D("1E-40")


def test_lineal_a_lo_largo_de_un_borde():
    # en una línea de latitud de la rejilla solo interpola en longitud
    i, j = 50, 10
    r = rain_height(latitude_deg=90 - D("1.5") * i, longitude_deg=D("1.5") * j + D("0.5"))
    expect = _node(i, j) + (_node(i, j + 1) - _node(i, j)) / 3   # el test calcula a 28 cifras
    assert abs(r.zero_isotherm_km - expect) < D("1E-26")


def test_longitud_negativa_equivale_a_sumar_360():
    a = rain_height(latitude_deg=D("40.4"), longitude_deg=D("-3.7"))
    b = rain_height(latitude_deg=D("40.4"), longitude_deg=D("356.3"))
    assert a == b


def test_continuidad_al_cruzar_un_nodo():
    lat = D("37.25")
    eps = D("1E-30")
    left = rain_height(latitude_deg=lat, longitude_deg=D(30) - eps).zero_isotherm_km
    right = rain_height(latitude_deg=lat, longitude_deg=D(30) + eps).zero_isotherm_km
    assert abs(left - right) < D("1E-25")


@pytest.mark.parametrize("kw", [dict(latitude_deg=91, longitude_deg=0), dict(latitude_deg=-91, longitude_deg=0),
                                dict(latitude_deg=0, longitude_deg=-181), dict(latitude_deg=0, longitude_deg=361),
                                dict(latitude_deg=0.5, longitude_deg=0)])
def test_dominio(kw):
    with pytest.raises(ControlError):
        rain_height(**kw)
