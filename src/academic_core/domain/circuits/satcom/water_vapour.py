"""Vapor de agua: densidad en superficie ρ y contenido total en columna V, Rec. ITU-R P.836-6
(``ae-water-vapour/1``).

Anexo 1 §1 (ρ) y Anexo 2 §1 (V), pasos a)-g), con los mapas de la Recomendación:
- ρ' o V' y la altura de escala vsch en la rejilla de 1,125° (fila 0 = 90° N, columna 0 = 0° E,
  161 × 321; ``LAT1dot125.txt`` y ``LON1dot125.txt`` del ZIP);
- altitud alt_i de cada uno de los cuatro nodos por bicúbica (P.1144 §2) en ``TOPO_0DOT5.txt``
  (fila 0 = 90,5° N, columna 0 = −0,5° E, paso 0,5°, km);
- escalado a la altitud del punto, X_i = X'_i·exp(−(alt − alt_i)/vsch_i) (ecs. 1 y 2), bilineal de
  los cuatro X_i y lineal en X frente a log p.
La altitud del punto alt (km) es dato local o, como dice la Recomendación, la de P.1511
(``topography.topographic_height_m``; m → km). Rango de p: el de los mapas recibidos (anual
0,1-99 %, mensual 1-99 %); fuera → UNSUPPORTED. Dominio puro.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid, _dec, log_probability_interpolation
from academic_core.domain.circuits.satcom.topography import topographic_height_m

ENGINE_VERSION = "ae-water-vapour/1"

_D = Decimal

ANNUAL_PROBABILITIES = (
    ("0.1", "01"), ("0.2", "02"), ("0.3", "03"), ("0.5", "05"), ("1", "1"), ("2", "2"), ("3", "3"), ("5", "5"),
    ("10", "10"), ("20", "20"), ("30", "30"), ("50", "50"), ("60", "60"), ("70", "70"), ("80", "80"),
    ("90", "90"), ("95", "95"), ("99", "99"),
)
MONTHLY_PROBABILITIES = ANNUAL_PROBABILITIES[4:]


def p836_grid(text: str, name: str) -> ItuGrid:
    """Mapas de ρ, V y vsch: 161 × 321, fila 0 = 90° N (paso −1,125°), columna 0 = 0° E (paso 1,125°)."""
    return ItuGrid(text=text, lat_first=90, lat_step=_D("-1.125"), lon_first=0, lon_step=_D("1.125"),
                   rows=161, columns=321, name=name)


def p836_topo_grid(text: str) -> ItuGrid:
    """``TOPO_0DOT5.txt``: 363 × 723, fila 0 = 90,5° N (paso −0,5°), columna 0 = −0,5° E (paso 0,5°), km."""
    return ItuGrid(text=text, lat_first=_D("90.5"), lat_step=_D("-0.5"), lon_first=_D("-0.5"), lon_step=_D("0.5"),
                   rows=363, columns=723, name="P.836 TOPO_0DOT5")


def _value_at(values: ItuGrid, vsch: ItuGrid, topo05: ItuGrid, lat: Decimal, lon: Decimal, alt_km: Decimal) -> Decimal:
    """Pasos b)-f) para una probabilidad: escalado de los cuatro nodos y bilineal."""
    ctx = make_context()
    total = _D(0)
    for i, j, w in values.bilinear_nodes(lat, lon):
        lat_i, lon_i = values.node_coordinates(i, j)
        alt_i = topo05.interpolate_bicubic(lat_i, lon_i)
        h = vsch.node(i, j)
        if h <= 0:
            raise ControlError(ControlStatus.INCONSISTENT, f"P.836: altura de escala no positiva en el nodo ({i}, {j})")
        x = ctx.multiply(values.node(i, j), ctx.exp(ctx.minus(ctx.divide(ctx.subtract(alt_km, alt_i), h))))
        total = ctx.add(total, ctx.multiply(w, x))
    return total


def _altitude_km(altitude_km, topo_grid, lat, lon) -> Decimal:
    if altitude_km is not None:
        return _dec(altitude_km, "altitud")
    if topo_grid is None:
        raise ControlError(ControlStatus.INVALID, "P.836: se necesita la altitud del punto o el mapa de P.1511")
    return make_context().divide(topographic_height_m(topo_grid=topo_grid, latitude_deg=lat, longitude_deg=lon), 1000)


def water_vapour_exceeded(*, value_grids: Mapping, vsch_grids: Mapping, topo05_grid: ItuGrid,
                          probability_percent: object, latitude_deg: object, longitude_deg: object,
                          altitude_km: object = None, topo_grid: ItuGrid | None = None) -> Decimal:
    """ρ (g/m³) o V (kg/m²) excedido el p % en (lat, lon): ``value_grids`` y ``vsch_grids`` son
    {p (Decimal, %) → ItuGrid} con las mismas probabilidades. Altitud: ``altitude_km`` o P.1511."""
    if not isinstance(value_grids, Mapping) or not isinstance(vsch_grids, Mapping) \
            or set(value_grids) != set(vsch_grids) or len(value_grids) < 2 \
            or not all(isinstance(k, Decimal) for k in value_grids):
        raise ControlError(ControlStatus.INVALID, "P.836: mapas de valor y de vsch con las mismas probabilidades")
    if not isinstance(topo05_grid, ItuGrid) or topo05_grid.name != "P.836 TOPO_0DOT5":
        raise ControlError(ControlStatus.INVALID, "P.836: se espera el mapa TOPO_0DOT5 de la Recomendación")
    lat = _dec(latitude_deg, "latitud")
    lon = _dec(longitude_deg, "longitud")
    p = _dec(probability_percent, "probabilidad")
    ps = sorted(value_grids)
    if not (ps[0] <= p <= ps[-1]):
        raise ControlError(ControlStatus.UNSUPPORTED, f"P.836: p fuera del rango de los mapas [{ps[0]}, {ps[-1]}] %")
    alt = _altitude_km(altitude_km, topo_grid, lat, lon)

    def at(k: Decimal) -> Decimal:
        g, h = value_grids[k], vsch_grids[k]
        if not (isinstance(g, ItuGrid) and isinstance(h, ItuGrid)):
            raise ControlError(ControlStatus.INVALID, f"P.836: mapa de p = {k} % no es un ItuGrid")
        return _value_at(g, h, topo05_grid, lat, lon, alt)

    if p in value_grids:
        return at(p)
    below = max(k for k in ps if k < p)
    above = min(k for k in ps if k > p)
    return log_probability_interpolation(p, below, above, at(below), at(above))
