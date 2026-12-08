"""Topografía y ondulación del geoide, Rec. ITU-R P.1511-3 (``ae-topography/1``).

Mapas de la Recomendación (``TOPO.dat``: altura sobre el nivel medio del mar, m; ``EGM2008.txt``:
ondulación del geoide EGM2008 respecto del elipsoide WGS84, m), rejilla de 1/12°, con dos filas y
dos columnas de envoltura a cada lado. Según el «Readme» de cada mapa, la esquina superior
izquierda equivale a una latitud/longitud «virtual» de (+90,125°, −180,125°) en TOPO y
(+90,1667°, −180,1667°) en EGM2008, con la latitud decreciendo por filas. El valor en un punto
se obtiene por interpolación bicúbica de 16 nodos (``ItuGrid.interpolate_bicubic``; ver allí la
incertidumbre sobre el núcleo de P.1144). Dominio puro: el texto llega de
``infrastructure.itu_maps``.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid, _dec

ENGINE_VERSION = "ae-topography/1"


def _step() -> Decimal:
    return make_context().divide(1, 12)


def p1511_topo_grid(text: str) -> ItuGrid:
    """``TOPO.dat``: 2164 × 4324, fila 0 ↔ +90,125°, columna 0 ↔ −180,125°."""
    s = _step()
    return ItuGrid(text=text, lat_first=Decimal("90.125"), lat_step=make_context().minus(s), lon_first=Decimal("-180.125"),
                   lon_step=s, rows=2164, columns=4324, name="P.1511 TOPO")


def p1511_egm_grid(text: str) -> ItuGrid:
    """``EGM2008.txt``: 2165 × 4325, fila 0 ↔ 90 + 2/12°, columna 0 ↔ −180 − 2/12°."""
    ctx = make_context()
    s = _step()
    two = ctx.multiply(2, s)
    return ItuGrid(text=text, lat_first=ctx.add(90, two), lat_step=ctx.minus(s),
                   lon_first=ctx.subtract(-180, two), lon_step=s, rows=2165, columns=4325,
                   name="P.1511 EGM2008")


def _check(grid: ItuGrid, name: str) -> None:
    if not isinstance(grid, ItuGrid) or grid.name != name:
        raise ControlError(ControlStatus.INVALID, f"P.1511: se espera la rejilla «{name}»")


def topographic_height_m(*, topo_grid: ItuGrid, latitude_deg: object, longitude_deg: object) -> Decimal:
    """h_s (m sobre el nivel medio del mar) en (lat, lon), P.1511-3 Anexo 1 §1.1."""
    _check(topo_grid, "P.1511 TOPO")
    return topo_grid.interpolate_bicubic(latitude_deg, longitude_deg)


def geoid_undulation_m(*, egm_grid: ItuGrid, latitude_deg: object, longitude_deg: object) -> Decimal:
    """h_EGM2008 (m del geoide WGS 84 sobre el elipsoide) en (lat, lon), P.1511-3 Anexo 1 §2.2."""
    _check(egm_grid, "P.1511 EGM2008")
    return egm_grid.interpolate_bicubic(latitude_deg, longitude_deg)


def height_above_geoid_m(*, egm_grid: ItuGrid, height_above_ellipsoid_m: object, latitude_deg: object,
                         longitude_deg: object) -> Decimal:
    """Ec. (4): h_geoide = h_elipsoide − h_EGM2008(lat, lon). Sin caso oficial en la hoja."""
    h = _dec(height_above_ellipsoid_m, "altura sobre el elipsoide")
    return make_context().subtract(h, geoid_undulation_m(egm_grid=egm_grid, latitude_deg=latitude_deg,
                                                         longitude_deg=longitude_deg))


def height_above_ellipsoid_m(*, egm_grid: ItuGrid, height_above_geoid_m: object, latitude_deg: object,
                             longitude_deg: object) -> Decimal:
    """Ec. (3): h_elipsoide = h_EGM2008(lat, lon) + h_geoide. Sin caso oficial en la hoja."""
    h = _dec(height_above_geoid_m, "altura sobre el geoide")
    return make_context().add(geoid_undulation_m(egm_grid=egm_grid, latitude_deg=latitude_deg,
                                                 longitude_deg=longitude_deg), h)
