"""AE-A03: P.618-14 §2.2.1.1 «A_Rain» con h_s, h_R y R0,01 calculados por el motor desde lat/lon.

Regla 11, hoja «P.618-14 A_Rain» (64 filas) de «Validation examples for Study Group 3», v8.3.0.
Del enunciado solo se transcriben lat, lon, la longitud del satélite GSO, f, τ, p y los valores
oficiales; el motor (``rain_location.rain_attenuation_at_location``) obtiene h_s del mapa de P.1511-3,
θ de P.1511-3 §3 (GSO a 42 164,2 km del centro, estación a h_s sobre el elipsoide; ver la salvedad
sobre ese radio en ``look_angles``), h_R de P.839-4 y R0,01 de P.837-7 Anexo 1 (mapas de P.837-7 y
P.1510-1). θ se compara con la columna «Elevation angle» a 1E-12°.

Tolerancias:
- h_s y h_R: 1E-12 relativo (0 exacto con oficial 0).
- R0,01: 2E-5. La hoja dice (fila 16) que obtiene R_p por bisección con 1E-3 % de error relativo en
  P, así que su R0,01 solo vale a ese nivel; mismo criterio que en «P.837-7 Rp».
- A_p: 2E-5, por la misma razón (A_p depende de R0,01 con sensibilidad medida < 1). Fijada tras leer
  el criterio de la hoja y tras una primera medida (no es ciega): R0,01 ≤ 4,7E-6, A_p ≤ 3,7E-6.
  Con el R0,01 de la hoja, A_p coincide a 1E-12 (``test_aero_propagacion_lluvia``), que es la
  comprobación b) que pide la nota de la hoja.

Mapas: caché (``ACADEMIC_CORE_ITU_MAPS``); sin ellos los casos se saltan como NO VERIFICADO.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.satcom.rain_location import rain_attenuation_at_location

from test_aero_propagacion_lluvia import P618_A_RAIN

TOL = D("1E-12")
TOL_SHEET_BISECTION = D("2E-5")
LON = {   # columna «Lon» de «A_Rain» para cada latitud (las ocho latitudes son distintas)
    51.5: -0.14, 41.9: 12.49, 33.94: 18.43, 22.9: -43.23, 25.78: -80.22, 28.717: 77.3, 3.133: 101.7, 9.05: 38.7,
}
SAT_LON = {   # columna «Sat.lon.» de «A_Rain» para cada latitud
    51.5: 1, 41.9: 1, 33.94: 1, 22.9: -100, 25.78: -100, 28.717: 100, 3.133: 100, 9.05: 100,
}
TOL_THETA_DEG = D("1E-12")      # θ calculado (P.1511-3 §3, GSO) frente a la columna «Elevation angle»


def _d(x):
    return D(repr(x))


def _rel(got, official):
    o = _d(official)
    if o == 0:
        return D(0) if got == 0 else D("Infinity")
    return abs(got - o) / abs(o)


@pytest.fixture(scope="module")
def maps():
    from academic_core.infrastructure.itu_maps import ItuMapsUnavailable, load_p837, load_p1510, load_p1511
    download = os.environ.get("ACADEMIC_CORE_ITU_MAPS_DOWNLOAD") == "1"
    try:
        mt, _ = load_p837(download=download)
        _, monthly = load_p1510(download=download)
        topo, _ = load_p1511(download=download)
    except ItuMapsUnavailable as exc:
        pytest.skip(f"NO VERIFICADO: mapas de P.837-7/P.1510-1/P.1511-3 no disponibles ({exc})")
    return mt, monthly, topo


def test_cada_latitud_tiene_longitud():
    assert {row[1] for row in P618_A_RAIN} == set(LON) == set(SAT_LON)


@pytest.mark.parametrize("row", P618_A_RAIN, ids=lambda r: f"fila{r[0]}")
def test_a_rain_desde_lat_lon(maps, row):
    mt, monthly, topo = maps
    _, lat, hs, f, th, tau, p, hr, r001, ap = row
    res = rain_attenuation_at_location(
        latitude_deg=_d(lat), longitude_deg=_d(LON[lat]), frequency_ghz=_d(f), satellite_longitude_deg=_d(SAT_LON[lat]),
        tilt_deg=_d(tau), percentage=_d(p), mt_grids=mt, temperature_monthly_grids=monthly, topo_grid=topo)
    assert abs(res.elevation_deg - _d(th)) <= TOL_THETA_DEG
    assert _rel(res.station_height_km, hs) <= TOL
    assert _rel(res.rain_height_km, hr) <= TOL
    assert _rel(res.r001_mm_h, r001) <= TOL_SHEET_BISECTION
    assert _rel(res.attenuation.attenuation_db, ap) <= TOL_SHEET_BISECTION
