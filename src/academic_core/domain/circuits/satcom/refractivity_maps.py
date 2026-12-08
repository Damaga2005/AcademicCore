"""Término húmedo de la refractividad en superficie, Rec. ITU-R P.453-14 §2.2 (``ae-refractivity-maps/1``).

Mapas anuales de la Recomendación (N_wet, ppm, excedido el p % de un año medio): rejilla de 0,75°,
fila 0 = 90° S y columna 0 = 180° O, 241 × 481 (comprobado con LAT_N.TXT y LON_N.TXT del propio
ZIP). Valor en un punto: bilineal en los dos mapas que rodean p y lineal en N_wet frente a log p
(§2.2 a-d, ``itu_grid.interpolate_exceedance``). Los mapas mensuales no están conectados.
Dominio puro: los mapas llegan de ``infrastructure.itu_maps``.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.satcom.itu_grid import ItuGrid, interpolate_exceedance

ENGINE_VERSION = "ae-refractivity-maps/1"

# §2.2 a): probabilidades (%) y sufijo de «NWET_Annual_<sufijo>.TXT» (Readme del ZIP)
ANNUAL_PROBABILITIES = (
    ("0.1", "01"), ("0.2", "02"), ("0.3", "03"), ("0.5", "05"), ("1", "1"), ("2", "2"), ("3", "3"), ("5", "5"),
    ("10", "10"), ("20", "20"), ("30", "30"), ("50", "50"), ("60", "60"), ("70", "70"), ("80", "80"),
    ("90", "90"), ("95", "95"), ("99", "99"),
)


def p453_grid(text: str, name: str) -> ItuGrid:
    return ItuGrid(text=text, lat_first=-90, lat_step=Decimal("0.75"), lon_first=-180, lon_step=Decimal("0.75"),
                   rows=241, columns=481, name=name)


def wet_refractivity_exceeded(*, probability_grids, probability_percent: object, latitude_deg: object,
                              longitude_deg: object) -> Decimal:
    """N_wet (ppm) excedido el p % en (lat, lon); 0,1 % ≤ p ≤ 99 % (fuera → UNSUPPORTED)."""
    return interpolate_exceedance(probability_grids, probability_percent, latitude_deg, longitude_deg,
                                  label="P.453 §2.2")
