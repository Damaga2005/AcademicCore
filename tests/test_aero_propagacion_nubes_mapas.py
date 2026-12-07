"""AE-A03: L(p) de P.840-9 §4.2.1 desde los mapas oficiales (anual y mensual).

Regla 11, hoja «P840_9_L» de «Validation examples for Study Group 3», v8.3.0: caso 1 (anual,
32 filas distintas; las filas 55-58 repiten las 43-46 y se cuentan una vez) y caso 2 (mensual:
febrero, mayo, agosto y noviembre; 32 filas × 4). Solo se transcriben lat, lon, p y el oficial;
el motor (``cloud_maps.cloud_liquid_water_exceeded``) lee los mapas e interpola (bilineal y lineal
en log10 p). Con oficial 0 se exige 0 exacto.

- Anual: 1E-12 relativo.
- Mensual: **1E-7 relativo, no 1E-12.** Medido: entre 2E-10 y 5,4E-8 en todos los valores no nulos,
  incluso en nodos de la rejilla. Los mapas mensuales traen 3 decimales; si se redondean sus valores
  a coma flotante simple (float32) antes de interpolar, el error baja a ≤ 3,8E-9, lo que apunta a que
  la hoja usó los mapas en precisión simple, pero no lo explica del todo. Tolerancia fijada **después**
  de ver la discrepancia (no es ciega), a unas dos unidades de float32 (ε ≈ 6E-8); en valor absoluto
  es ≤ 5E-8 kg/m², muy por debajo de la resolución de los mapas (0,001 kg/m²). Se registra como
  «coincide a 1E-7, no a 1E-12» y se cuenta aparte; ``test_mensual_no_coincide_a_1e12`` lo deja fijado.

Mapas: caché (``ACADEMIC_CORE_ITU_MAPS``); sin ellos los casos se saltan como NO VERIFICADO.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.cloud_maps import cloud_liquid_water_exceeded, cloud_map_value
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid

TOL = D("1E-12")
TOL_MONTHLY = D("1E-7")

ANNUAL = [   # (lat, lon, p %, L(p) kg/m²), columnas C-G
    (0, 0, 0.015, 0.82359246235649), (0, 0, 1.5, 0.221336837464663), (0, 0, 15.5, 0.0877674171040156),
    (0, 0, 65, 0.0278460017036198), (45, 0, 0.015, 1.34086314993942), (45, 0, 1.5, 0.618180437395432),
    (45, 0, 15.5, 0.152463592389544), (45, 0, 65, 0), (87.5, 0, 0.015, 0.591827062460336),
    (87.5, 0, 1.5, 0.202902249956731), (87.5, 0, 15.5, 0.0733996853195151), (87.5, 0, 65, 0),
    (-45, 0, 0.015, 0.8335819499625), (-45, 0, 1.5, 0.502562399953846), (-45, 0, 15.5, 0.209082764510553),
    (-45, 0, 65, 0.0267305029813346), (-87.5, 0, 0.015, 0), (-87.5, 0, 1.5, 0), (-87.5, 0, 15.5, 0),
    (-87.5, 0, 65, 0), (45, -90, 0.015, 1.33344811244014), (45, -90, 1.5, 0.630840587392548),
    (45, -90, 15.5, 0.122037714881048), (45, -90, 65, 0), (-45, -90, 0.015, 0.79152631247476),
    (-45, -90, 1.5, 0.470392474952404), (-45, -90, 15.5, 0.174244105588051), (-45, -90, 65, 0.0312882523424772),
    (45, 90, 0.015, 0.506242099959615), (45, 90, 1.5, 0.122091724966827), (45, 90, 15.5, 0.00772236747451023),
    (45, 90, 65, 0),
]
MONTHS = (2, 5, 8, 11)
MONTHLY = [  # (lat, lon, p %, (L feb, L may, L ago, L nov)), columnas L-S
    (0, 0, 0.15, (0.450317296334389, 0.349846606001703, 0.275621047963804, 0.547258645051672)),
    (0, 0, 1.5, (0.228412021142417, 0.193186465424859, 0.154451130122291, 0.288317294546185)),
    (0, 0, 15, (0.0922812026974943, 0.0806210501561115, 0.0655458650035693, 0.11777142410425)),
    (0, 0, 75, (0.0228999258001692, 0.0193832471481085, 0.0134166051463987, 0.0378665683768384)),
    (45, 0, 0.15, (1.10342858683852, 0.989409029538037, 0.843052633976205, 1.18386014942853)),
    (45, 0, 1.5, (0.69542555402275, 0.544010516411972, 0.427199990585273, 0.717425568804702)),
    (45, 0, 15, (0.17146464947954, 0.147787966038219, 0.122977437298063, 0.197634572269517)),
    (45, 0, 75, (0, 0, 0, 0)),
    (87.5, 0, 0.15, (0.142225564265467, 0.194130827791796, 0.535166911733288, 0.159055634895199)),
    (87.5, 0, 1.5, (0.072206012683588, 0.126300748969161, 0.359732319043941, 0.0933007491479752)),
    (87.5, 0, 15, (0.00581052516925549, 0.0611308260075418, 0.138506761447719, 0.0240556387950539)),
    (87.5, 0, 75, (0, 0, 0.0386997771708043, 0)),
    (-45, 0, 0.15, (0.742147369272125, 0.641866178770711, 0.632526295024909, 0.692392491495963)),
    (-45, 0, 1.5, (0.527712771794851, 0.485657142138353, 0.466072175934434, 0.501657139696798)),
    (-45, 0, 15, (0.223239089432356, 0.214918778761096, 0.201673675408135, 0.218899239351135)),
    (-45, 0, 75, (0.0217998523541118, 0.0091830979823018, 0.00724981426762685, 0.01731653065726)),
    (-87.5, 0, 0.15, (0, 0, 0, 0)), (-87.5, 0, 1.5, (0, 0, 0, 0)), (-87.5, 0, 15, (0, 0, 0, 0)),
    (-87.5, 0, 75, (0, 0, 0, 0)),
    (45, -90, 0.15, (0.811578954273484, 1.15752332839069, 0.89655937318851, 1.07235335734467)),
    (45, -90, 1.5, (0.375199986980309, 0.761595461577687, 0.564069169689388, 0.709010520436403)),
    (45, -90, 15, (0.0581669125442476, 0.175765393985525, 0.14427818827944, 0.127239088597891)),
    (45, -90, 75, (0, 0, 0, 0)),
    (-45, -90, 0.15, (0.677581963460945, 0.662487231502886, 0.608091714187529, 0.639601510747849)),
    (-45, -90, 1.5, (0.492297755584375, 0.471467668174787, 0.447487214289153, 0.47890224713156)),
    (-45, -90, 15, (0.197088712332343, 0.175239081564543, 0.160748863190453, 0.182409012379633)),
    (-45, -90, 75, (0.0267998513110305, 0.0218332104356232, 0.0153832464924574, 0.0218332104356232)),
    (45, 90, 0.15, (0.112225561807334, 0.29173233158248, 0.350431578383007, 0.189696240250012)),
    (45, 90, 1.5, (0.0395458618314148, 0.130261653326386, 0.184317283683797, 0.0814511237445939)),
    (45, 90, 15, (0, 0.0107909752038934, 0.032281199223731, 0.00456541246732912)),
    (45, 90, 75, (0, 0, 0, 0)),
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
    from academic_core.infrastructure.itu_maps import ItuMapsUnavailable, load_p840_annual, load_p840_monthly
    download = os.environ.get("ACADEMIC_CORE_ITU_MAPS_DOWNLOAD") == "1"
    try:
        annual = load_p840_annual(download=download)
        monthly = {m: load_p840_monthly(m, download=download) for m in MONTHS}
    except ItuMapsUnavailable as exc:
        pytest.skip(f"NO VERIFICADO: mapas de P.840-9 no disponibles ({exc})")
    return annual, monthly


def test_recuento():
    assert len(ANNUAL) == 32 and len(set((a, b, c) for a, b, c, _ in ANNUAL)) == 32
    assert len(MONTHLY) == 32


@pytest.mark.parametrize("lat, lon, p, official", ANNUAL, ids=[f"{c[0]},{c[1]}-p{c[2]}" for c in ANNUAL])
def test_l_anual(maps, lat, lon, p, official):
    annual, _ = maps
    got = cloud_liquid_water_exceeded(probability_grids=annual["L"], probability_percent=_d(p),
                                      latitude_deg=_d(lat), longitude_deg=_d(lon))
    assert _rel(got, official) <= TOL


@pytest.mark.parametrize("lat, lon, p, officials", MONTHLY, ids=[f"{c[0]},{c[1]}-p{c[2]}" for c in MONTHLY])
def test_l_mensual(maps, lat, lon, p, officials):
    _, monthly = maps
    for m, official in zip(MONTHS, officials):
        got = cloud_liquid_water_exceeded(probability_grids=monthly[m]["L"], probability_percent=_d(p),
                                          latitude_deg=_d(lat), longitude_deg=_d(lon))
        assert _rel(got, official) <= TOL_MONTHLY, m


def test_mensual_no_coincide_a_1e12(maps):
    """Deja fijada la discrepancia: si algún día casa a 1E-12, hay que revisar la documentación."""
    _, monthly = maps
    lat, lon, p, officials = MONTHLY[0]
    got = cloud_liquid_water_exceeded(probability_grids=monthly[2]["L"], probability_percent=_d(p),
                                      latitude_deg=_d(lat), longitude_deg=_d(lon))
    assert TOL < _rel(got, officials[0]) <= TOL_MONTHLY


def test_fuera_del_rango_de_los_mapas(maps):
    annual, monthly = maps
    for grids, p in ((annual["L"], D("0.009")), (monthly[2]["L"], D("0.05")), (annual["L"], D("100.1"))):
        with pytest.raises(ControlError) as e:
            cloud_liquid_water_exceeded(probability_grids=grids, probability_percent=p, latitude_deg=0, longitude_deg=0)
        assert e.value.status is ControlStatus.UNSUPPORTED


# --- interpolación en p y §4.2.2 sobre rejillas sintéticas (sin mapas) --------------------

def _const(v):
    text = "\n".join(" ".join([str(v)] * 3) for _ in range(3))
    return ItuGrid(text=text, lat_first=-1, lat_step=1, lon_first=-1, lon_step=1, rows=3, columns=3, name="c")


def test_lineal_en_log10_p():
    g = {D(1): _const(4), D(10): _const(2)}
    # log10 p = 0,5 → punto medio; p = 2 → w = log10 2
    got = cloud_liquid_water_exceeded(probability_grids=g, probability_percent=D(10).sqrt(),
                                      latitude_deg=0, longitude_deg=0)
    assert abs(got - 3) <= D("1E-26")       # √10 de la prueba se redondea a 28 cifras
    got = cloud_liquid_water_exceeded(probability_grids=g, probability_percent=D(2), latitude_deg=0, longitude_deg=0)
    assert abs(got - (4 - 2 * D(2).log10())) <= D("1E-26")   # log10 de la prueba a 28 cifras
    assert cloud_liquid_water_exceeded(probability_grids=g, probability_percent=D(10),
                                       latitude_deg=0, longitude_deg=0) == D(2)


def test_valor_de_mapa_y_entradas_invalidas():
    assert cloud_map_value(grid=_const(7), latitude_deg=D("0.3"), longitude_deg=D("-0.2")) == D(7)
    with pytest.raises(ControlError):
        cloud_map_value(grid="no", latitude_deg=0, longitude_deg=0)
    with pytest.raises(ControlError):
        cloud_liquid_water_exceeded(probability_grids={1: _const(1)}, probability_percent=1, latitude_deg=0,
                                    longitude_deg=0)
