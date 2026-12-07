# SPDX-License-Identifier: MIT
"""AE diseño de órbitas con J2: sol-síncrona, inclinación crítica y Molniya (NUEVO).

* ``sun_synchronous_inclination``: inclinación con la que la regresión nodal J2 iguala el
  movimiento medio del Sol, Ω̇ = 2π/año: cos i = −Ω̇·/[3/2·n·J2·(R/p)²]. Si |cos i| > 1 no
  existe (órbita demasiado alta): ``UNSUPPORTED``.
* ``critical_inclination``: ω̇ = 0 ⇔ 4 − 5 sin² i = 0 ⇒ i = 63,435° (o 116,565° retrógrada).
* ``molniya_design``: elipse de periodo dado y perigeo dado, a la inclinación crítica.

Segundo camino: las tasas de la órbita diseñada se recalculan con ``j2_rates`` (fórmula
directa, otro código) y el periodo con 2π·sqrt(a³/μ). Hipótesis: solo J2 secular de primer
orden; la duración del año (o la tasa nodal pedida) la da el enunciado.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_sqrt, make_context
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.orbital.orbit_state import j2_rates
from academic_core.domain.circuits.orbital.orbits import _cbrt
from academic_core.domain.circuits.orbital.transfers import acos, asin, compare, compare_abs

ORBIT_DESIGN_VERSION = "ae-orbit-design/1"


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


@dataclass(frozen=True)
class SunSynchronous:
    a_m: Decimal
    e: Decimal
    inclination_rad: Decimal
    required_rate_deg_day: Decimal
    raan_rate_deg_day: Decimal
    perigee_rate_deg_day: Decimal
    checks: tuple
    hypotheses: tuple = ("solo J2 secular de primer orden", "año (tasa del Sol) dado por el enunciado")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def inclination_deg(self) -> Decimal:
        return _deg(self.inclination_rad)


def sun_synchronous_inclination(a_m: Decimal, e: Decimal, mu_m3_s2: Decimal, body_radius_m: Decimal,
                                j2: Decimal, year_s: Decimal) -> SunSynchronous:
    a = _pos(a_m, "a")
    ecc = _dec(e, "e")
    if ecc < 0 or ecc >= 1:
        raise ControlError(ControlStatus.INVALID, "0 <= e < 1")
    mu, rb = _pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo")
    j, year = _pos(j2, "J2"), _pos(year_s, "año")
    ctx = make_context()
    if ctx.multiply(a, ctx.subtract(Decimal(1), ecc)) <= rb:
        raise ControlError(ControlStatus.INVALID, "el perigeo queda dentro del cuerpo")
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    rate = ctx.divide(two_pi, year)  # rad/s pedidos
    n = decimal_sqrt(ctx.divide(mu, ctx.power(a, 3)))
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(ecc, ecc)))
    k = ctx.multiply(ctx.multiply(Decimal("1.5"), ctx.multiply(n, j)), ctx.power(ctx.divide(rb, p), 2))
    cos_i = ctx.minus(ctx.divide(rate, k))
    if cos_i < -1:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "no hay órbita sol-síncrona: J2 no basta a esa altura (|cos i| > 1)")
    inc = acos(cos_i)
    rates = j2_rates(a, ecc, inc, mu, rb, j)
    to_deg_day = ctx.divide(ctx.multiply(Decimal(86400), Decimal(180)), decimal_pi())
    required = ctx.multiply(rate, to_deg_day)
    checks = tuple(rates.checks) + (
        compare("Ω̇ (j2_rates) = 360°/año", rates.raan_rate_deg_day, required),)
    return SunSynchronous(a, ecc, inc, required, rates.raan_rate_deg_day, rates.perigee_rate_deg_day,
                          checks)


def critical_inclination(retrograde: bool = False) -> Decimal:
    """i con ω̇ = 0: sin² i = 4/5 (rad). Prógrada 63,43°; retrógrada 116,57°."""
    ctx = make_context()
    i = asin(decimal_sqrt(ctx.divide(Decimal(4), Decimal(5))))
    return ctx.subtract(decimal_pi(), i) if retrograde else i


@dataclass(frozen=True)
class MolniyaDesign:
    a_m: Decimal
    e: Decimal
    rp_m: Decimal
    ra_m: Decimal
    inclination_rad: Decimal
    period_s: Decimal
    raan_rate_deg_day: Decimal
    perigee_rate_deg_day: Decimal
    checks: tuple
    hypotheses: tuple = ("solo J2 secular de primer orden", "inclinación crítica: ω̇ = 0",
                         "periodo y altitud del perigeo dados por el enunciado")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def inclination_deg(self) -> Decimal:
        return _deg(self.inclination_rad)

    @property
    def ra_km(self) -> Decimal:
        return make_context().divide(self.ra_m, Decimal(1000))

    @property
    def a_km(self) -> Decimal:
        return make_context().divide(self.a_m, Decimal(1000))


def molniya_design(period_s: Decimal, perigee_altitude_m: Decimal, mu_m3_s2: Decimal,
                   body_radius_m: Decimal, j2: Decimal, retrograde: bool = False) -> MolniyaDesign:
    t = _pos(period_s, "periodo")
    hp = _dec(perigee_altitude_m, "altitud del perigeo")
    if hp <= 0:
        raise ControlError(ControlStatus.INVALID, "altitud del perigeo > 0")
    mu, rb, j = _pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo"), _pos(j2, "J2")
    ctx = make_context()
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    a = _cbrt(ctx.divide(ctx.multiply(mu, ctx.multiply(t, t)), ctx.multiply(two_pi, two_pi)))
    rp = ctx.add(rb, hp)
    if rp >= a:
        raise ControlError(ControlStatus.INVALID, "el perigeo pedido no cabe: rp >= a")
    ecc = ctx.subtract(Decimal(1), ctx.divide(rp, a))
    ra = ctx.subtract(ctx.multiply(Decimal(2), a), rp)
    inc = critical_inclination(retrograde)
    rates = j2_rates(a, ecc, inc, mu, rb, j)
    period = ctx.multiply(two_pi, decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)))
    checks = (
        compare("T = 2π·sqrt(a³/μ)", period, t),
        compare("rp + ra = 2a", ctx.add(rp, ra), ctx.multiply(Decimal(2), a)),
        compare_abs("ω̇ (j2_rates) = 0 a la inclinación crítica", rates.perigee_rate_deg_day,
                    Decimal(0), Decimal("1E-30")),
    )
    return MolniyaDesign(a, ecc, rp, ra, inc, t, rates.raan_rate_deg_day, rates.perigee_rate_deg_day,
                         checks)
