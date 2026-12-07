"""AE-A03: N_wet de P.453-14 §2.2 desde los mapas oficiales (anual).

Regla 11, hoja «P.453-14 Nwet» de «Validation examples for Study Group 3», v8.3.0: 8 puntos con
p = 50 %. Solo se transcriben lat, lon y el oficial; el motor
(``refractivity_maps.wet_refractivity_exceeded``) lee los mapas e interpola. Tolerancia 1E-12 relativa.

Mapas: caché (``ACADEMIC_CORE_ITU_MAPS``); sin ellos los casos se saltan como NO VERIFICADO.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.refractivity_maps import wet_refractivity_exceeded

TOL = D("1E-12")

NWET_50 = [   # (lat °N, lon °E, N_wet p = 50 %), columnas C, D y F
    (3.133, 101.7, 128.140800266667), (22.9, -43.23, 104.358474666667), (23, 30, 36.4716666666667),
    (25.78, -80.22, 113.2738672), (28.717, 77.3, 75.6601354666667), (33.94, 18.43, 80.1401596444444),
    (41.9, 12.49, 61.2189004444445), (51.5, -0.14, 50.3892622222222),
]


def _d(x):
    return D(repr(x))


@pytest.fixture(scope="module")
def nwet():
    from academic_core.infrastructure.itu_maps import ItuMapsUnavailable, load_p453_annual
    try:
        return load_p453_annual(download=os.environ.get("ACADEMIC_CORE_ITU_MAPS_DOWNLOAD") == "1")
    except ItuMapsUnavailable as exc:
        pytest.skip(f"NO VERIFICADO: mapas de P.453-14 no disponibles ({exc})")


@pytest.mark.parametrize("lat, lon, official", NWET_50, ids=[f"{c[0]},{c[1]}" for c in NWET_50])
def test_nwet_mediano(nwet, lat, lon, official):
    got = wet_refractivity_exceeded(probability_grids=nwet, probability_percent=D(50), latitude_deg=_d(lat),
                                    longitude_deg=_d(lon))
    assert abs(got - _d(official)) / _d(official) <= TOL


def test_fuera_del_rango(nwet):
    for p in (D("0.09"), D("99.5")):
        with pytest.raises(ControlError) as e:
            wet_refractivity_exceeded(probability_grids=nwet, probability_percent=p, latitude_deg=0, longitude_deg=0)
        assert e.value.status is ControlStatus.UNSUPPORTED


def test_monotonia_en_p(nwet):
    """Sin caso oficial: N_wet excedido decrece (no crece) al aumentar p en un mismo punto."""
    vals = [wet_refractivity_exceeded(probability_grids=nwet, probability_percent=D(p), latitude_deg=D("41.9"),
                                      longitude_deg=D("12.49")) for p in ("0.1", "0.15", "1", "7", "50", "75", "99")]
    assert all(a >= b for a, b in zip(vals, vals[1:]))
