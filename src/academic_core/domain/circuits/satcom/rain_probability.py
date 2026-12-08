"""Probabilidad de atenuación por lluvia no nula en un trayecto oblicuo (``ae-rain-probability/1``).

Rec. ITU-R P.618-14 §2.2.1.2, ecs. (9)-(14):

    α = Q⁻¹(P0/100),  d = L_S·cos θ,  ρ = 0,59·e^(−|d|/31) + 0,41·e^(−|d|/800),
    c_B = P(X > α, Y > α; ρ)  (normal bivariante de cola superior),
    P(A > 0) = 100·[1 − (1 − p)·((c_B − p²)/(p(1 − p)))^p] %,  p = P0/100;

y si θ = 90°, P(A > 0) = P0.

Entradas como en un enunciado: P0 anual (P.837, o medida local), elevación θ y longitud
oblicua L_S hasta la altura de lluvia (ec. 2). El motor no lee mapas.

Extremos (supuesto declarado, no en el texto): P0 = 0 → 0 y P0 = 100 → 100, los límites
de (14); con 0 < P0 < 100 se aplica la fórmula.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, make_context
from academic_core.domain.circuits.satcom.propagation import inverse_q
from academic_core.domain.circuits.satcom.site_diversity import bivariate_normal_upper

ENGINE_VERSION = "ae-rain-probability/1"

_D = Decimal


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


@dataclass(frozen=True)
class RainAttenuationProbability:
    alpha: Decimal | None
    horizontal_distance_km: Decimal
    rho: Decimal | None
    c_b: Decimal | None
    probability_percent: Decimal


def rain_attenuation_probability(*, rain_probability_percent: object, elevation_deg: object,
                                 slant_path_km: object) -> RainAttenuationProbability:
    """P.618-14 §2.2.1.2: P(A > 0) en %, con α, d, ρ y c_B (None donde no se calculan)."""
    p0 = _dec(rain_probability_percent, "P0")
    th = _dec(elevation_deg, "θ")
    ls = _dec(slant_path_km, "L_S")
    if not (0 <= p0 <= 100):
        raise _fail(ControlStatus.INVALID, "0 ≤ P0 ≤ 100 %")
    if not (0 < th <= 90):
        raise _fail(ControlStatus.INVALID, "0° < θ ≤ 90°")
    if ls < 0:
        raise _fail(ControlStatus.INVALID, "L_S ≥ 0 km")
    ctx = make_context()
    d = ctx.multiply(ls, decimal_cos(ctx.divide(ctx.multiply(th, decimal_pi()), 180)))
    if th == 90:
        return RainAttenuationProbability(None, _D(0), None, None, p0)
    if p0 == 0 or p0 == 100:
        return RainAttenuationProbability(None, d, None, None, p0)
    p = ctx.divide(p0, 100)
    alpha = inverse_q(p)
    rho = ctx.add(ctx.multiply(_D("0.59"), ctx.exp(ctx.minus(ctx.divide(d.copy_abs(), 31)))),
                  ctx.multiply(_D("0.41"), ctx.exp(ctx.minus(ctx.divide(d.copy_abs(), 800)))))
    cb = bivariate_normal_upper(alpha, alpha, rho)
    ratio = ctx.divide(ctx.subtract(cb, ctx.multiply(p, p)), ctx.multiply(p, ctx.subtract(1, p)))
    if ratio <= 0:
        raise _fail(ControlStatus.INCONSISTENT, "c_B ≤ p²: correlación no positiva, (14) no aplica")
    term = ctx.multiply(ctx.subtract(1, p), ctx.power(ratio, p))
    return RainAttenuationProbability(alpha, d, rho, cb, ctx.multiply(100, ctx.subtract(1, term)))
