"""AE-A03: P.837-7 Anexo 1 desde lat/lon con los mapas oficiales (P.837-7 MT_ii y R0,01; P.1510-1 T_ii).

Regla 11, hoja «P.837-7 Rp» (40 casos) y columna R0,01 de «P.618-14 A_Rain», de «Validation
examples for Study Group 3», v8.3.0. Aquí solo se transcriben lat/lon, p y los oficiales: el
motor lee los mapas (descargados y verificados por ``infrastructure.itu_maps``) e interpola.

1. MT_ii (12 por emplazamiento) frente a la columna de entrada de la hoja: 1E-12.
2. T_ii de P.1510-1 en °C frente a la columna intermedia (en °C pese al rótulo): 1E-12.
3. R_p desde lat/lon: r_ii y P0_anual a 1E-12; R_p a 2E-5 (la hoja para su bisección con
   |P/p − 1| < 1E-5; ver ``test_aero_propagacion_intensidad_lluvia``).
4. Mapa precalculado de R0,01 (Nota 1) frente al R0,01 de «A_Rain», que la hoja obtiene por el
   método completo: **no es una comparación exacta**, solo se exige la cota de la Nota 1
   (|Δ| < 0,3 mm/h en > 99,9 % de la superficie). Se registra la diferencia medida.

Mapas: caché (``ACADEMIC_CORE_ITU_MAPS`` o ``<user_data_dir>/itu_maps``); solo se descargan con
``ACADEMIC_CORE_ITU_MAPS_DOWNLOAD=1``. Sin mapas, se saltan como NO VERIFICADO.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.satcom.rain_rate import (
    monthly_total_rainfall_mm,
    rain_rate_at_location,
    rain_rate_r001_map_mm_h,
)
from academic_core.domain.circuits.satcom.surface_temperature import surface_temperature

from test_aero_propagacion_intensidad_lluvia import SITES, TOL, TOL_RP

A_RAIN_R001 = {   # columna «R0,01» de «P.618-14 A_Rain», filas distintas
    (51.5, -0.14): 26.48052, (41.9, 12.49): 33.936232, (33.94, 18.43): 27.13586832,
    (22.9, -43.23): 50.639304, (25.78, -80.22): 78.2994993, (28.717, 77.3): 63.61888808,
    (3.133, 101.7): 99.15117186, (9.05, 38.7): 42.91007183,
}
NOTE1_BOUND = D("0.3")


@pytest.fixture(scope="module")
def maps():
    from academic_core.infrastructure.itu_maps import ItuMapsUnavailable, load_p837, load_p1510
    download = os.environ.get("ACADEMIC_CORE_ITU_MAPS_DOWNLOAD") == "1"
    try:
        mt, r001 = load_p837(download=download)
        annual, monthly = load_p1510(download=download)
    except ItuMapsUnavailable as exc:
        pytest.skip(f"NO VERIFICADO: mapas de P.837-7/P.1510-1 no disponibles ({exc})")
    return mt, r001, annual, monthly


def _d(x):
    return D(repr(x))


def _rel(got, official):
    """Error relativo; con oficial 0 (lluvias mensuales nulas en 23° N 30° E) se exige 0 exacto."""
    o = _d(official)
    if o == 0:
        return D(0) if got == 0 else D("Infinity")
    return abs(got - o) / abs(o)


@pytest.mark.parametrize("site", list(SITES), ids=[f"{k[0]},{k[1]}" for k in SITES])
def test_mt_y_t_desde_los_mapas(maps, site):
    mt_grids, _, annual, monthly = maps
    s = SITES[site]
    mt = monthly_total_rainfall_mm(mt_grids=mt_grids, latitude_deg=_d(site[0]), longitude_deg=_d(site[1]))
    assert max(_rel(g, o) for g, o in zip(mt, s["mt"])) <= TOL
    t = surface_temperature(annual=annual, monthly=monthly, latitude_deg=_d(site[0]), longitude_deg=_d(site[1]))
    assert max(abs(g - _d(o)) / abs(_d(o)) for g, o in zip(t.monthly_c, s["t_c"])) <= TOL


CASES = [(site, p, rp) for site, s in SITES.items() for p, rp, _ in s["cases"]]


@pytest.mark.parametrize("site, p, rp", CASES, ids=[f"{c[0][0]},{c[0][1]}-p{c[1]}" for c in CASES])
def test_rp_desde_lat_lon(maps, site, p, rp):
    mt_grids, _, _, monthly = maps
    s = SITES[site]
    res = rain_rate_at_location(probability_percent=_d(p), latitude_deg=_d(site[0]), longitude_deg=_d(site[1]),
                                mt_grids=mt_grids, temperature_monthly_grids=monthly)
    assert max(_rel(g, o) for g, o in zip(res.parameters.r_mm_h, s["r"])) <= TOL
    assert _rel(res.parameters.p0_annual_percent, s["p0_annual"]) <= TOL
    if rp == 0:
        assert res.rain_rate_mm_h == 0
    else:
        assert _rel(res.rain_rate_mm_h, rp) <= TOL_RP


@pytest.mark.parametrize("site", list(A_RAIN_R001), ids=[f"{k[0]},{k[1]}" for k in A_RAIN_R001])
def test_mapa_r001_dentro_de_la_cota_de_la_nota_1(maps, site):
    _, r001, _, _ = maps
    m = rain_rate_r001_map_mm_h(r001_grid=r001, latitude_deg=_d(site[0]), longitude_deg=_d(site[1]))
    assert abs(m - _d(A_RAIN_R001[site])) < NOTE1_BOUND
