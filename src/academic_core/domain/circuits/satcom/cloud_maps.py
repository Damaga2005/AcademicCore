"""Contenido integrado de agua líquida de nubes L desde los mapas de P.840-9 §4 (``ae-cloud-maps/1``).

Mapas de la Recomendación (kg/m² = mm): rejilla de 0,25°, fila 0 = 90° S, columna 0 = 180° O,
721 × 1441 (Readme de los mapas de P.840-9, tabla 1).

- §4.2.1, L(p) anual o mensual: bilineal (P.1144) en cada uno de los dos mapas de probabilidad
  que rodean p, y luego interpolación lineal en L frente a log10 p. Fuera del rango de los mapas
  (anual 0,01-100 %; mensual 0,1-100 %) → UNSUPPORTED.
- §4.2.2, L̄, σL, mL, sL y PL: bilineal en el mapa correspondiente.

Dominio puro: los mapas llegan como ``ItuGrid`` desde ``infrastructure.itu_maps``.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid, interpolate_exceedance

ENGINE_VERSION = "ae-cloud-maps/1"

_D = Decimal

# Probabilidades de los mapas (%) y sufijo del fichero «L_<sufijo>.TXT» (§4.2.1 a; Readme, tabla 2)
ANNUAL_PROBABILITIES = (
    ("0.01", "001"), ("0.02", "002"), ("0.03", "003"), ("0.05", "005"), ("0.1", "01"), ("0.2", "02"),
    ("0.3", "03"), ("0.5", "05"), ("1", "1"), ("2", "2"), ("3", "3"), ("5", "5"), ("10", "10"), ("20", "20"),
    ("30", "30"), ("50", "50"), ("60", "60"), ("70", "70"), ("80", "80"), ("90", "90"), ("95", "95"),
    ("99", "99"), ("100", "100"),
)
MONTHLY_PROBABILITIES = ANNUAL_PROBABILITIES[4:]


def p840_grid(text: str, name: str) -> ItuGrid:
    return ItuGrid(text=text, lat_first=-90, lat_step=_D("0.25"), lon_first=-180, lon_step=_D("0.25"),
                   rows=721, columns=1441, name=name)


def cloud_liquid_water_exceeded(*, probability_grids: dict, probability_percent: object, latitude_deg: object,
                                longitude_deg: object) -> Decimal:
    """§4.2.1: L(p) (kg/m²) con ``probability_grids`` = {p (Decimal, %) → ItuGrid del mapa L(p)}.

    Vale para las estadísticas anuales y las mensuales: el rango lo fijan los mapas recibidos."""
    return interpolate_exceedance(probability_grids, probability_percent, latitude_deg, longitude_deg,
                                  label="P.840 §4.2.1")


def cloud_map_value(*, grid: ItuGrid, latitude_deg: object, longitude_deg: object) -> Decimal:
    """§4.2.2: L̄, σL, mL, sL o PL por bilineal en su mapa."""
    if not isinstance(grid, ItuGrid):
        raise ControlError(ControlStatus.INVALID, "P.840: se espera un ItuGrid")
    return grid.interpolate(latitude_deg, longitude_deg)
