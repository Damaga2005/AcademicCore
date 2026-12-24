"""Ruido de cielo por la atenuación de la atmósfera, Rec. ITU-R P.618-14 §3 (``ae-sky-noise/1``).

T_sky = T_mr·(1 − 10^(−A/10)) + 2,7·10^(−A/10) (ec. 69), con A la atenuación total sin el centelleo.
T_mr = 37,34 + 0,81·T_s con cielo despejado o nublado (ec. 70); sin dato local, 275 K, también con lluvia.
No incluye el Sol, la Luna, la galaxia ni el suelo que ve la antena (P.372).
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.itu_grid import _dec

ENGINE_VERSION = "ae-sky-noise/1"
DEFAULT_MEAN_RADIATING_K = Decimal(275)
COSMIC_K = Decimal("2.7")


def mean_radiating_temperature_k(surface_temperature_k: object) -> Decimal:
    """Ec. (70): solo con cielo despejado o nublado."""
    ts = _dec(surface_temperature_k, "temperatura en superficie")
    if ts <= 0:
        raise ControlError(ControlStatus.INVALID, "la temperatura en superficie debe ser positiva")
    ctx = make_context()
    return ctx.add(Decimal("37.34"), ctx.multiply(Decimal("0.81"), ts))


def sky_noise_temperature_k(attenuation_db: object, mean_radiating_k: object = DEFAULT_MEAN_RADIATING_K) -> Decimal:
    """Ec. (69)."""
    a, tmr = _dec(attenuation_db, "atenuación"), _dec(mean_radiating_k, "temperatura radiante media")
    if a < 0 or tmr <= 0:
        raise ControlError(ControlStatus.INVALID, "la atenuación no puede ser negativa ni T_mr nula o negativa")
    ctx = make_context()
    through = ctx.power(Decimal(10), ctx.divide(-a, 10))
    return ctx.add(ctx.multiply(tmr, ctx.subtract(1, through)), ctx.multiply(COSMIC_K, through))
