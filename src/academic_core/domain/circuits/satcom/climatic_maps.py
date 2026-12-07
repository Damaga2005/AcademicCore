"""Mapas climáticos de superficie de la Rec. ITU-R P.2145-0 (08/2022) (``ae-climatic-maps/1``).

Presión total en superficie Ps (hPa), temperatura Ts (K), densidad de vapor de agua ρws (g/m³) y
contenido integrado de vapor Vs (kg/m²) en cualquier punto, con los mapas de la Recomendación
(Tabla 1: 721 filas × 1 441 columnas, fila 0 = −90° N, columna 0 = −180° E, paso 0,25°).

§2.1 (valor excedido el p %): para pbelow y pabove de los mapas, en cada uno de los cuatro nodos
X'_i se lleva a la altura del punto con la altura de escala del nodo y Z_ground del nodo (km):
  Ps: X_i = X'_i·exp(−(alt − alt_i)/psch_i)
  Ts: X_i = X'_i + tsch_i·(alt − alt_i)
  ρws, Vs: X_i = X'_i·exp(−(alt − alt_i)/vsch_i)
luego bilineal (P.1144 §1b) y lineal en X frente a log10 p.
§2.2 (media y desviación típica; parámetros de Weibull de Vs): mismo escalado salvo σ_Ts y k_Vs,
que no se escalan; λ_Vs se escala con vsch; bilineal.

La altura del punto alt (km) es dato local o, como dice la Recomendación, la de P.1511
(``topography.topographic_height_m``; m → km). Rango de p: el de los mapas recibidos (anual
0,01-99 %, mensual 0,1-99 %); fuera → UNSUPPORTED. Dominio puro: recibe rejillas ya leídas.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid, _dec, log_probability_interpolation
from academic_core.domain.circuits.satcom.topography import topographic_height_m

ENGINE_VERSION = "ae-climatic-maps/1"

_D = Decimal

ANNUAL_PROBABILITIES = (
    ("0.01", "001"), ("0.02", "002"), ("0.03", "003"), ("0.05", "005"),
    ("0.1", "01"), ("0.2", "02"), ("0.3", "03"), ("0.5", "05"), ("1", "1"), ("2", "2"), ("3", "3"),
    ("5", "5"), ("10", "10"), ("20", "20"), ("30", "30"), ("50", "50"), ("60", "60"), ("70", "70"),
    ("80", "80"), ("90", "90"), ("95", "95"), ("99", "99"),
)
MONTHLY_PROBABILITIES = ANNUAL_PROBABILITIES[4:]

QUANTITIES = ("P", "T", "RHO", "V")
# escalado de cada magnitud y estadístico (§2.1 f y §2.2 e): "exp" con su altura de escala,
# "linear" (Ts con tsch) o "none"
_SCALING = {
    ("P", "exceeded"): "exp", ("P", "mean"): "exp", ("P", "std"): "exp",
    ("T", "exceeded"): "linear", ("T", "mean"): "linear", ("T", "std"): "none",
    ("RHO", "exceeded"): "exp", ("RHO", "mean"): "exp", ("RHO", "std"): "exp",
    ("V", "exceeded"): "exp", ("V", "mean"): "exp", ("V", "std"): "exp",
    ("V", "weibull_lambda"): "exp", ("V", "weibull_k"): "none",
}


def p2145_grid(text: str, name: str) -> ItuGrid:
    """Mapas de P.2145 (Tabla 1): 721 × 1 441, fila 0 = −90° N, columna 0 = −180° E, paso 0,25°."""
    return ItuGrid(text=text, lat_first=-90, lat_step=_D("0.25"), lon_first=-180, lon_step=_D("0.25"),
                   rows=721, columns=1441, name=name)


def _check_grid(g: object, label: str) -> ItuGrid:
    if not isinstance(g, ItuGrid):
        raise ControlError(ControlStatus.INVALID, f"P.2145: {label} no es un ItuGrid")
    return g


def _altitude_km(altitude_km, topo_grid, lat, lon) -> Decimal:
    if altitude_km is not None:
        return _dec(altitude_km, "altitud")
    if topo_grid is None:
        raise ControlError(ControlStatus.INVALID, "P.2145: se necesita la altitud del punto o el mapa de P.1511")
    return make_context().divide(topographic_height_m(topo_grid=topo_grid, latitude_deg=lat, longitude_deg=lon), 1000)


def _value_at(values: ItuGrid, scaling: str, scale: ItuGrid | None, z_ground: ItuGrid,
              lat: Decimal, lon: Decimal, alt: Decimal) -> Decimal:
    """Escalado de los cuatro nodos a la altura alt y bilineal (§2.1 c-g, §2.2 b-f)."""
    ctx = make_context()
    total = _D(0)
    for i, j, w in values.bilinear_nodes(lat, lon):
        x = values.node(i, j)
        if scaling != "none":
            dz = ctx.subtract(alt, z_ground.node(i, j))
            h = scale.node(i, j)
            if scaling == "linear":
                x = ctx.add(x, ctx.multiply(h, dz))
            else:
                if h <= 0:
                    raise ControlError(ControlStatus.INCONSISTENT,
                                       f"P.2145: altura de escala no positiva en el nodo ({i}, {j})")
                x = ctx.multiply(x, ctx.exp(ctx.minus(ctx.divide(dz, h))))
        total = ctx.add(total, ctx.multiply(w, x))
    return total


def _prepare(quantity, statistic, scale_height_grid, z_ground_grid, latitude_deg, longitude_deg,
             altitude_km, topo_grid):
    scaling = _SCALING.get((quantity, statistic))
    if scaling is None:
        raise ControlError(ControlStatus.INVALID, f"P.2145: magnitud/estadístico no válidos: {quantity}/{statistic}")
    lat = _dec(latitude_deg, "latitud")
    lon = _dec(longitude_deg, "longitud")
    z = _check_grid(z_ground_grid, "Z_ground")
    scale = _check_grid(scale_height_grid, "altura de escala") if scaling != "none" else None
    alt = _altitude_km(altitude_km, topo_grid, lat, lon)
    return scaling, scale, z, lat, lon, alt


def surface_statistic(*, quantity: str, statistic: str, grid: ItuGrid, z_ground_grid: ItuGrid,
                      latitude_deg: object, longitude_deg: object, scale_height_grid: ItuGrid | None = None,
                      altitude_km: object = None, topo_grid: ItuGrid | None = None) -> Decimal:
    """§2.2: media (``statistic="mean"``) o desviación típica (``"std"``) de ``quantity`` (P, T, RHO, V),
    o parámetros de Weibull de Vs (``"weibull_lambda"``, ``"weibull_k"``), en (lat, lon).
    ``scale_height_grid``: PSCH, TSCH o VSCH según la magnitud (no se usa con σ_Ts ni k_Vs)."""
    scaling, scale, z, lat, lon, alt = _prepare(quantity, statistic, scale_height_grid, z_ground_grid,
                                                latitude_deg, longitude_deg, altitude_km, topo_grid)
    return _value_at(_check_grid(grid, "mapa"), scaling, scale, z, lat, lon, alt)


def surface_exceeded(*, quantity: str, probability_grids: Mapping, scale_height_grid: ItuGrid,
                     z_ground_grid: ItuGrid, probability_percent: object, latitude_deg: object,
                     longitude_deg: object, altitude_km: object = None, topo_grid: ItuGrid | None = None) -> Decimal:
    """§2.1: Ps(p), Ts(p), ρws(p) o Vs(p) excedido el p % en (lat, lon). ``probability_grids``:
    {p (Decimal, %) → ItuGrid}; se leen solo los dos mapas que rodean p."""
    if not isinstance(probability_grids, Mapping) or len(probability_grids) < 2 \
            or not all(isinstance(k, Decimal) for k in probability_grids):
        raise ControlError(ControlStatus.INVALID, "P.2145: se esperan mapas {p (Decimal) → ItuGrid}")
    scaling, scale, z, lat, lon, alt = _prepare(quantity, "exceeded", scale_height_grid, z_ground_grid,
                                                latitude_deg, longitude_deg, altitude_km, topo_grid)
    p = _dec(probability_percent, "probabilidad")
    ps = sorted(probability_grids)
    if not (ps[0] <= p <= ps[-1]):
        raise ControlError(ControlStatus.UNSUPPORTED, f"P.2145: p fuera del rango de los mapas [{ps[0]}, {ps[-1]}] %")

    def at(k: Decimal) -> Decimal:
        return _value_at(_check_grid(probability_grids[k], f"mapa de p = {k} %"), scaling, scale, z, lat, lon, alt)

    if p in probability_grids:
        return at(p)
    below = max(k for k in ps if k < p)
    above = min(k for k in ps if k > p)
    return log_probability_interpolation(p, below, above, at(below), at(above))
