"""AE-A03: temperatura media en superficie, Rec. ITU-R P.1510-1, con los mapas oficiales.

Regla 11, hoja «P.1510 Surf_temp» de «Validation examples for Study Group 3», v8.3.0 (SHA-256
en ``docs/labs/AEROSPACE_VALIDACION_OFICIAL_ITU.md``): 15 puntos × (T anual + 12 mensuales).
Solo se transcriben lat/lon y los oficiales; los mapas los entrega ``infrastructure.itu_maps``
(descarga de itu.int con SHA-256 del ZIP y de cada fichero) y el motor interpola.

Mapas: se buscan en la caché (``ACADEMIC_CORE_ITU_MAPS`` o ``<user_data_dir>/itu_maps``). Solo se
descargan si ``ACADEMIC_CORE_ITU_MAPS_DOWNLOAD=1``. Si no están, los tests de la hoja se
**saltan** con el motivo: eso es «no verificado en esta máquina», nunca «pasa».

Tolerancia 1E-12 relativa, fijada antes de ejecutar.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid
from academic_core.domain.circuits.satcom.surface_temperature import surface_temperature

CASES = (
    ((0, 0), 298.974, (299.656, 300.424, 300.825, 300.771, 300.056, 298.216, 296.996, 296.97, 297.56, 298.271, 298.89, 299.172)),
    ((0, -179.5), 300.773333333333, (300.497333333333, 300.352666666667, 300.449, 300.669666666667, 300.949, 301.013333333333, 300.906333333333, 300.885333333333, 300.986, 300.878, 300.905333333333, 300.767)),
    ((0, 179.5), 300.83, (300.561333333333, 300.438, 300.505, 300.721, 301.001, 301.06, 300.946333333333, 300.941333333333, 301.040666666667, 300.938666666667, 300.978, 300.813)),
    ((89.5, -179.5), 257.910777777778, (245.733333333333, 245.072333333333, 245.865888888889, 252.520111111111, 264.018333333333, 272.677888888889, 273.966, 272.487888888889, 266.086111111111, 257.754, 250.518777777778, 247.420333333333)),
    ((89.5, 179.5), 257.913, (245.736, 245.075444444444, 245.869444444444, 252.522777777778, 264.018333333333, 272.678333333333, 273.966444444445, 272.488777777778, 266.087888888889, 257.757111111111, 250.523222222222, 247.423444444444)),
    ((-89.5, -179.5), 226.979777777778, (247.495666666667, 235.959888888889, 223.343444444444, 219.107333333333, 218.387444444444, 217.857888888889, 216.534111111111, 216.562555555556, 217.365111111111, 225.009555555556, 238.672333333333, 247.778555555556)),
    ((-89.5, 179.5), 226.973555555556, (247.492111111111, 235.954555555556, 223.337666666667, 219.099777777778, 218.378555555556, 217.850777777778, 216.526111111111, 216.555444444444, 217.356222222222, 225.004666666667, 238.668777777778, 247.775444444444)),
    ((51, 10), 281.656333333333, (272.994, 273.498333333333, 277.107, 281.128666666667, 285.640666666667, 288.498, 290.564, 290.222666666667, 286.306333333333, 281.906, 277.216666666667, 274.282666666667)),
    ((-51, -10), 275.224, (276.662333333333, 276.983, 277.009666666667, 276.474666666667, 275.267, 274.524, 273.826666666667, 273.476333333333, 273.383, 274.241, 275.051333333333, 275.895666666667)),
    ((51.5, -0.14), 283.610875555556, (277.912075555556, 277.877777777778, 279.784648888889, 281.946315555556, 285.125173333333, 288.095902222222, 290.320946666667, 290.145097777778, 287.741097777778, 284.522106666667, 280.897697777778, 278.588266666667)),
    ((41.9, 12.49), 288.089736888889, (280.021208888889, 280.411540444445, 282.914352888889, 285.710719111111, 290.218525333333, 294.290858666667, 297.191244444444, 297.272725333333, 293.379524444444, 289.454942222222, 284.601914666667, 281.110337777778)),
    ((33.94, 18.43), 293.369679466667, (288.191807288889, 287.776375466667, 288.560847466667, 290.130621866667, 292.735700622222, 296.231199288889, 298.957835377778, 299.865403911111, 298.540888177778, 296.259857066667, 293.010499733333, 289.822970133333)),
    ((3.133, 101.7), 299.605407466667, (299.108278133333, 299.625406933333, 299.943256, 300.123494133333, 300.273524, 300.127765333333, 299.651645333333, 299.5138464, 299.4231144, 299.3796664, 299.1575176, 298.953972)),
    ((28.717, 77.3), 298.058498933333, (287.147826044444, 290.499452533333, 295.9251272, 302.317935911111, 305.996729422222, 306.442140977778, 303.593809777778, 302.639957422222, 301.754205066667, 298.490886844444, 293.133142311111, 288.454792)),
    ((9.05, 38.7), 290.210093333333, (289.637226666667, 290.956813333333, 291.9904, 291.950586666667, 292.24688, 290.559466666667, 288.981626666667, 288.901333333333, 289.362573333333, 289.641213333333, 289.352733333333, 289.017266666667)),
)
TOL = D("1E-12")


@pytest.fixture(scope="module")
def maps():
    from academic_core.infrastructure.itu_maps import ItuMapsUnavailable, load_p1510
    try:
        return load_p1510(download=os.environ.get("ACADEMIC_CORE_ITU_MAPS_DOWNLOAD") == "1")
    except ItuMapsUnavailable as exc:
        pytest.skip(f"NO VERIFICADO: mapas de P.1510-1 no disponibles ({exc})")


def _rel(got, official):
    o = D(repr(official))
    return abs(got - o) / abs(o)


@pytest.mark.parametrize("site, t_year, t_month", CASES, ids=[f"{c[0][0]},{c[0][1]}" for c in CASES])
def test_p1510_hoja_oficial(maps, site, t_year, t_month):
    annual, monthly = maps
    r = surface_temperature(annual=annual, monthly=monthly, latitude_deg=D(repr(site[0])),
                            longitude_deg=D(repr(site[1])))
    assert _rel(r.annual_k, t_year) <= TOL
    errs = [_rel(g, o) for g, o in zip(r.monthly_k, t_month)]
    assert max(errs) <= TOL, errs


# ---------------- Rejilla genérica: propiedades sin mapas reales ----------------

def _toy(values_by_row, lat_first=-1, lat_step=1, lon_first=-180, lon_step=180):
    text = "\n".join(" ".join(str(v) for v in row) for row in values_by_row)
    return ItuGrid(text=text, lat_first=lat_first, lat_step=lat_step, lon_first=lon_first, lon_step=lon_step,
                   rows=len(values_by_row), columns=len(values_by_row[0]))


def test_rejilla_nodos_centro_y_borde():
    g = _toy([[0, 10, 20], [30, 40, 50], [60, 70, 80]])   # lat −1, 0, 1; lon −180, 0, 180
    assert g.interpolate(0, 0) == 40
    assert g.interpolate(1, 180) == 80
    assert g.interpolate(D("-0.5"), -90) == (0 + 10 + 30 + 40) / D(4)
    assert g.interpolate(0, 90) == 45


def test_rejilla_paso_negativo_y_longitud_desplazada():
    g = _toy([[60, 70, 80], [30, 40, 50], [0, 10, 20]], lat_first=1, lat_step=-1)
    assert g.interpolate(1, -180) == 60 and g.interpolate(-1, 180) == 20
    h = _toy([[1, 2, 3], [4, 5, 6], [7, 8, 9]], lon_first=0, lon_step=180)   # 0…360
    assert h.interpolate(0, -90) == h.interpolate(0, 270)
    g = _toy([[0, 10, 20], [30, 40, 50], [60, 70, 80]])                      # −180…180
    assert g.interpolate(0, 270) == g.interpolate(0, -90) == 35


@pytest.mark.parametrize("bad", [
    dict(text="1 2\n3 4", rows=3, columns=2),
    dict(text="1 2\n3", rows=2, columns=2),
    dict(text="1 x\n3 4", rows=2, columns=2),
])
def test_rejilla_forma_mala_falla_cerrado(bad):
    with pytest.raises(ControlError):
        ItuGrid(lat_first=0, lat_step=1, lon_first=0, lon_step=1, **bad)


def test_rejilla_fuera_de_rango():
    g = _toy([[0, 10, 20], [30, 40, 50], [60, 70, 80]])
    with pytest.raises(ControlError):
        g.interpolate(2, 0)
    with pytest.raises(ControlError):
        g.interpolate(D("0.5"), 0.0)
