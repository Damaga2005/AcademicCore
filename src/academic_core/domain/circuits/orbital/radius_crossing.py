# SPDX-License-Identifier: MIT
"""AE paso por un radio dado en una elipse o una hipérbola (NUEVO).

Dada la cónica (a, e) o, en la hipérbola, (V∞, e), y un radio r entre el periapsis y el apoapsis, el motor
calcula:
- las dos anomalías verdaderas con r = p/(1 + e cos ν): ν_salida ∈ (0, π) y ν_entrada = −ν_salida;
- la anomalía excéntrica E (o la hiperbólica H) de la salida, y tan(E/2) (o tanh(H/2));
- la anomalía media M y el movimiento medio n;
- los tiempos desde el periapsis.

En la elipse, los dos pasos ocurren en t y T − t en [0, T). El tiempo de la salida a la entrada (por el
apoapsis) es T − 2t y el de la entrada a la salida (por el periapsis) es 2t. En la hipérbola, los pasos ocurren en
±t, y el tiempo dentro de r es 2t.

Comprobaciones: t por ``orbit_state.time_between_true_anomalies`` o ``hyperbolic_time`` (otro código y otra
fórmula de E/H), ecuación de la órbita en ν y vis-viva en r.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.math.trig import decimal_atan, decimal_pi, decimal_sinh
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital.transfers import acos, compare

RADIUS_CROSSING_VERSION = "ae-radius-crossing/1"


def _pos(x: object, label: str) -> Decimal:
    if isinstance(x, bool) or not isinstance(x, Decimal) or not x.is_finite() or x <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito > 0")
    return x


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


@dataclass(frozen=True)
class RadiusCrossing:
    mu_m3_s2: Decimal
    a_m: Decimal
    e: Decimal
    p_m: Decimal
    r_m: Decimal
    cos_nu: Decimal
    nu_rad: Decimal            # salida, en (0, π)
    anomaly: Decimal           # E (elipse) o H (hipérbola) en la salida, > 0
    tan_half_anomaly: Decimal  # tan(E/2) o tanh(H/2), > 0
    mean_anomaly: Decimal      # M en la salida (rad)
    mean_motion_rad_s: Decimal
    t_s: Decimal               # desde el periapsis hasta la salida
    period_s: Decimal | None   # solo en la elipse
    speed_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "r entre el periapsis y el apoapsis (elipse) o r ≥ periapsis (hipérbola)",
                         "tiempos desde el paso por el periapsis")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    @property
    def elliptic(self) -> bool:
        return self.e < 1

    @property
    def nu_deg(self) -> Decimal:
        return _deg(self.nu_rad)

    @property
    def nu_inbound_deg(self) -> Decimal:
        """Segunda solución en [0°, 360°): 360° − ν (elipse) o −ν (hipérbola)."""
        return ctx_sub(Decimal(360), self.nu_deg) if self.elliptic else -self.nu_deg

    @property
    def anomaly_deg(self) -> Decimal:
        return _deg(self.anomaly)

    @property
    def mean_anomaly_inbound(self) -> Decimal:
        """M del otro paso: 2π − M (elipse) o −M (hipérbola)."""
        if self.elliptic:
            return ctx_sub(make_context().multiply(Decimal(2), decimal_pi()), self.mean_anomaly)
        return -self.mean_anomaly

    @property
    def t_inbound_s(self) -> Decimal:
        """Tiempo desde el periapsis del otro paso: T − t (elipse, en [0, T)) o −t (hipérbola)."""
        return ctx_sub(self.period_s, self.t_s) if self.elliptic else -self.t_s

    @property
    def dt_through_periapsis_s(self) -> Decimal:
        """Tiempo dentro de r: de la entrada a la salida pasando por el periapsis, 2t."""
        return make_context().multiply(Decimal(2), self.t_s)

    @property
    def dt_through_periapsis_min(self) -> Decimal:
        return make_context().divide(self.dt_through_periapsis_s, Decimal(60))

    @property
    def dt_through_apoapsis_s(self) -> Decimal:
        """Elipse: tiempo fuera de r, de la salida a la entrada por el apoapsis, T − 2t."""
        if not self.elliptic:
            raise ControlError(ControlStatus.INVALID, "la hipérbola no vuelve: no hay paso por el apoapsis")
        return ctx_sub(self.period_s, self.dt_through_periapsis_s)

    @property
    def a_km(self) -> Decimal:
        return make_context().divide(self.a_m, Decimal(1000))

    @property
    def p_km(self) -> Decimal:
        return make_context().divide(self.p_m, Decimal(1000))


def ctx_sub(x: Decimal, y: Decimal) -> Decimal:
    return make_context().subtract(x, y)


def radius_crossing(*, mu_m3_s2: Decimal, e: Decimal, r_m: Decimal, a_m: Decimal | None = None,
                    v_inf_m_s: Decimal | None = None) -> RadiusCrossing:
    """Paso por el radio r. Elipse: (a, e). Hipérbola: (a < 0, e) o (V∞, e)."""
    mu, r = _pos(mu_m3_s2, "mu"), _pos(r_m, "r")
    if isinstance(e, bool) or not isinstance(e, Decimal) or not e.is_finite() or e <= 0:
        raise ControlError(ControlStatus.INVALID, "e debe ser un Decimal finito > 0 (circular: r es constante)")
    if e == 1:
        raise ControlError(ControlStatus.UNSUPPORTED, "parábola: use las entradas de la parábola")
    if (a_m is None) == (v_inf_m_s is None):
        raise ControlError(ControlStatus.INVALID, "dé a o V∞ (uno)")
    ctx = make_context()
    one, two = Decimal(1), Decimal(2)
    if v_inf_m_s is not None:
        if e < 1:
            raise ControlError(ControlStatus.INVALID, "V∞ solo define una hipérbola (e > 1)")
        vinf = _pos(v_inf_m_s, "V∞")
        a = ctx.minus(ctx.divide(mu, ctx.multiply(vinf, vinf)))
    else:
        if not isinstance(a_m, Decimal) or not a_m.is_finite() or a_m == 0:
            raise ControlError(ControlStatus.INVALID, "a debe ser un Decimal finito ≠ 0")
        a = a_m
        if (e < 1) != (a > 0):
            raise ControlError(ControlStatus.INVALID, "elipse: a > 0 y e < 1; hipérbola: a < 0 y e > 1")
    p = ctx.multiply(a, ctx.subtract(one, ctx.multiply(e, e)))
    cos_nu = ctx.divide(ctx.subtract(ctx.divide(p, r), one), e)
    if cos_nu > one or cos_nu < ctx.minus(one):
        raise ControlError(ControlStatus.INVALID, "r fuera del intervalo [periapsis, apoapsis] de la cónica")
    nu = acos(cos_nu)
    if nu == 0 or nu == decimal_pi():
        raise ControlError(ControlStatus.UNSUPPORTED, "r es un ápside: un solo paso, sin dos soluciones")
    half = ctx.divide(nu, two)
    tan_half_nu = ctx.divide(decimal_sin(half), decimal_cos(half))
    if e < 1:
        k = decimal_sqrt(ctx.divide(ctx.subtract(one, e), ctx.add(one, e)))
        th = ctx.multiply(k, tan_half_nu)
        anomaly = ctx.multiply(two, decimal_atan(th))
        mean = ctx.subtract(anomaly, ctx.multiply(e, decimal_sin(anomaly)))
        n = decimal_sqrt(ctx.divide(mu, ctx.power(a, 3)))
        period = ctx.divide(ctx.multiply(two, decimal_pi()), n)
        alt = OS.time_between_true_anomalies(a, e, Decimal(0), nu, mu)
        t_alt, alt_checks = alt.dt_s, alt.checks
    else:
        k = decimal_sqrt(ctx.divide(ctx.subtract(e, one), ctx.add(e, one)))
        th = ctx.multiply(k, tan_half_nu)      # tanh(H/2)
        anomaly = ctx.ln(ctx.divide(ctx.add(one, th), ctx.subtract(one, th)))   # 2 atanh
        mean = ctx.subtract(ctx.multiply(e, decimal_sinh(anomaly)), anomaly)
        n = decimal_sqrt(ctx.divide(mu, ctx.power(ctx.minus(a), 3)))
        period = None
        alt = OS.hyperbolic_time(a, e, Decimal(0), nu, mu)
        t_alt, alt_checks = alt.dt_s, alt.checks
    t = ctx.divide(mean, n)
    speed = decimal_sqrt(ctx.multiply(mu, ctx.subtract(ctx.divide(two, r), ctx.divide(one, a))))
    h = decimal_sqrt(ctx.multiply(mu, p))
    checks = tuple(alt_checks) + (
        compare("t por orbit_state (otra fórmula de E/H)", t_alt, t),
        compare("ecuación de la órbita en ν", ctx.divide(p, ctx.add(one, ctx.multiply(e, decimal_cos(nu)))), r),
        # h = r·v·cos φ con tan φ = e sen ν/(1 + e cos ν): r v cos φ = h ⇔ (r v)² = h² + (r v_r)²
        compare("vis-viva frente a h y v_r",
                ctx.add(ctx.multiply(h, h), ctx.power(ctx.multiply(r, ctx.multiply(ctx.divide(mu, h),
                                                                                  ctx.multiply(e, decimal_sin(nu)))), 2)),
                ctx.power(ctx.multiply(r, speed), 2)),
    )
    return RadiusCrossing(mu, a, e, p, r, cos_nu, nu, anomaly, th, mean, n, t, period, speed, checks)
