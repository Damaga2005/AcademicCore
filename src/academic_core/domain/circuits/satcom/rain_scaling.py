"""Escalado en frecuencia de la atenuación por lluvia (``ae-rain-scaling/1``).

Rec. ITU-R P.618-14 §2.2.1.3:

- §2.2.1.3.1: distribución condicionada de A2 dado A1 = a1. Ajuste log-normal
  por mínimos cuadrados de ln Aᵢ frente a Q⁻¹(Pᵢ/P_rain) en cada frecuencia
  (pasos 2-5), ξ (ec. 19), μ2/1 y σ2/1 (ecs. 20-21), P(A2 > a2 | A1 = a1)
  (ec. 22) y a2 para un riesgo P (ec. 23).
- §2.2.1.3.2: escalado equiprobable a largo plazo (ecs. 24-26), 7-55 GHz.

P_rain (P.837) y las distribuciones de A en f1 y f2 son datos de entrada: el
motor no consulta mapas. Q y Q⁻¹ salen de ``comms.metrics.q_function`` y de
``propagation.inverse_q``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.comms.metrics import q_function
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.propagation import inverse_q

ENGINE_VERSION = "ae-rain-scaling/1"

_D = Decimal
_F_MAX_GHZ = _D(55)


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
class LognormalFit:
    """Pasos 3-5: ln A = σ·Q⁻¹(P/P_rain) + μ por mínimos cuadrados."""

    mu: Decimal
    sigma: Decimal
    q_inverse: tuple[Decimal, ...]   # Q⁻¹(Pᵢ/P_rain), en el orden de entrada


def lognormal_fit(*, percentages: tuple, attenuations_db: tuple, rain_probability: object) -> LognormalFit:
    """Ajuste log-normal de una distribución de atenuación por lluvia.

    Exige Pᵢ ≤ P_rain (paso 2), Aᵢ > 0, al menos dos Q⁻¹ distintas y σ > 0.
    Con Pᵢ = P_rain, Q⁻¹(1) no es finito: INVALID (el texto pide 0 < p < 1).
    """
    prain = _dec(rain_probability, "P_rain")
    if not (0 < prain <= 100):
        raise _fail(ControlStatus.INVALID, "P_rain debe estar en (0, 100] %")
    if len(percentages) != len(attenuations_db) or len(percentages) < 2:
        raise _fail(ControlStatus.INVALID, "se necesitan al menos dos pares (Pᵢ, Aᵢ) del mismo tamaño")
    ctx = make_context()
    xs, ys = [], []
    for p_raw, a_raw in zip(percentages, attenuations_db):
        p = _dec(p_raw, "Pᵢ")
        a = _dec(a_raw, "Aᵢ")
        if not (0 < p < prain):
            raise _fail(ControlStatus.INVALID, "cada Pᵢ debe cumplir 0 < Pᵢ < P_rain")
        if a <= 0:
            raise _fail(ControlStatus.INVALID, "cada Aᵢ debe ser > 0 (se toma ln A)")
        xs.append(inverse_q(ctx.divide(p, prain)))
        ys.append(ctx.ln(a))
    if len(set(xs)) < 2:
        raise _fail(ControlStatus.INVALID, "todas las Pᵢ son iguales: el ajuste no está determinado")
    n = len(xs)
    sx = sum(xs, _D(0))
    sy = sum(ys, _D(0))
    mx = ctx.divide(sx, n)
    my = ctx.divide(sy, n)
    sxx = sum((ctx.multiply(ctx.subtract(x, mx), ctx.subtract(x, mx)) for x in xs), _D(0))
    sxy = sum((ctx.multiply(ctx.subtract(x, mx), ctx.subtract(y, my)) for x, y in zip(xs, ys)), _D(0))
    sigma = ctx.divide(sxy, sxx)
    if sigma <= 0:
        raise _fail(ControlStatus.INCONSISTENT, "σ ≤ 0: la atenuación no crece al bajar P")
    mu = ctx.subtract(my, ctx.multiply(sigma, mx))
    return LognormalFit(mu, sigma, tuple(xs))


def frequency_dependency_factor(f1_ghz: object, f2_ghz: object) -> Decimal:
    """ξ = 0,19·(f2/f1 − 1)^0,57 (ec. 19), con 0 < f1 < f2 ≤ 55 GHz."""
    f1 = _dec(f1_ghz, "f1")
    f2 = _dec(f2_ghz, "f2")
    if not (0 < f1 < f2):
        raise _fail(ControlStatus.INVALID, "se exige 0 < f1 < f2")
    if f2 > _F_MAX_GHZ:
        raise _fail(ControlStatus.UNSUPPORTED, "§2.2.1.3.1 se recomienda hasta 55 GHz")
    ctx = make_context()
    return ctx.multiply(_D("0.19"), ctx.power(ctx.subtract(ctx.divide(f2, f1), 1), _D("0.57")))


@dataclass(frozen=True)
class ConditionalScaling:
    """Pasos 6-7 para un a1 dado."""

    xi: Decimal
    mu_conditional: Decimal      # μ2/1
    sigma_conditional: Decimal   # σ2/1


def conditional_parameters(*, fit1: LognormalFit, fit2: LognormalFit, f1_ghz: object, f2_ghz: object,
                           a1_db: object) -> ConditionalScaling:
    """μ2/1 (ec. 20) y σ2/1 = σ2·ξ (ec. 21)."""
    a1 = _dec(a1_db, "a1")
    if a1 <= 0:
        raise _fail(ControlStatus.INVALID, "a1 debe ser > 0")
    xi = frequency_dependency_factor(f1_ghz, f2_ghz)
    ctx = make_context()
    root = ctx.sqrt(ctx.subtract(1, ctx.multiply(xi, xi)))
    ratio = ctx.divide(fit2.sigma, fit1.sigma)
    mu = ctx.add(ctx.multiply(ctx.multiply(ratio, root), ctx.ln(a1)),
                 ctx.subtract(fit2.mu, ctx.multiply(ctx.multiply(ratio, fit1.mu), root)))
    return ConditionalScaling(xi, mu, ctx.multiply(fit2.sigma, xi))


def conditional_exceedance(params: ConditionalScaling, a2_db: object) -> Decimal:
    """P(A2 > a2 | A1 = a1) = Q((ln a2 − μ2/1)/σ2/1) (ec. 22)."""
    a2 = _dec(a2_db, "a2")
    if a2 <= 0:
        raise _fail(ControlStatus.INVALID, "a2 debe ser > 0")
    ctx = make_context()
    return q_function(ctx.divide(ctx.subtract(ctx.ln(a2), params.mu_conditional), params.sigma_conditional))


def conditional_attenuation(params: ConditionalScaling, risk: object) -> Decimal:
    """a2 = exp(σ2/1·Q⁻¹(P) + μ2/1) para un riesgo 0 < P < 1 (ec. 23)."""
    p = _dec(risk, "P")
    if not (0 < p < 1):
        raise _fail(ControlStatus.INVALID, "el riesgo P debe estar en (0, 1)")
    ctx = make_context()
    return ctx.exp(ctx.add(ctx.multiply(params.sigma_conditional, inverse_q(p)), params.mu_conditional))


def long_term_scaling(*, a1_db: object, f1_ghz: object, f2_ghz: object) -> Decimal:
    """A2 = A1·(φ2/φ1)^(1 − H) (ecs. 24-26), 7 ≤ f1, f2 ≤ 55 GHz.

    φ(f) = f²/(1 + 10⁻⁴f²); H = 1,12·10⁻³·(φ2/φ1)^0,5·(φ1·A1)^0,55.
    """
    a1 = _dec(a1_db, "A1")
    f1 = _dec(f1_ghz, "f1")
    f2 = _dec(f2_ghz, "f2")
    if a1 < 0:
        raise _fail(ControlStatus.INVALID, "A1 debe ser ≥ 0")
    for f in (f1, f2):
        if not (7 <= f <= _F_MAX_GHZ):
            raise _fail(ControlStatus.UNSUPPORTED, "§2.2.1.3.2 vale de 7 a 55 GHz")
    if a1 == 0:
        return _D(0)
    ctx = make_context()

    def phi(f: Decimal) -> Decimal:
        f2_ = ctx.multiply(f, f)
        return ctx.divide(f2_, ctx.add(1, ctx.multiply(_D("1E-4"), f2_)))

    p1, p2 = phi(f1), phi(f2)
    r = ctx.divide(p2, p1)
    h = ctx.multiply(ctx.multiply(_D("1.12E-3"), ctx.sqrt(r)), ctx.power(ctx.multiply(p1, a1), _D("0.55")))
    return ctx.multiply(a1, ctx.power(r, ctx.subtract(1, h)))
