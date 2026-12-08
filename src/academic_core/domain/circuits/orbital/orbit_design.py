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
from academic_core.domain.circuits.math import decimal_cos, decimal_sqrt, make_context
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
    du_m: Decimal | None = None
    tu_s: Decimal | None = None

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def inclination_deg(self) -> Decimal:
        return _deg(self.inclination_rad)

    @property
    def cos_inclination(self) -> Decimal:
        return decimal_cos(self.inclination_rad)

    def _need_canonical(self) -> None:
        if self.du_m is None or self.tu_s is None:
            raise ControlError(ControlStatus.INVALID, "sin unidades canónicas (DU, TU) fijadas por el enunciado")

    @property
    def a_du(self) -> Decimal:
        self._need_canonical()
        return make_context().divide(self.a_m, self.du_m)

    @property
    def mean_motion_rad_tu(self) -> Decimal:
        """n = sqrt(μ/a³) en rad/TU (μ = 1 DU³/TU²)."""
        self._need_canonical()
        return decimal_sqrt(make_context().divide(Decimal(1), make_context().power(self.a_du, 3)))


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


# -- órbita de repetición de traza y sol-síncrona a la vez ------------------------------------

@dataclass(frozen=True)
class RepeatSunSynchronous:
    revolutions: int          # j: revoluciones del satélite por ciclo
    days: int                 # k: días (vueltas de la Tierra respecto al nodo) por ciclo
    sidereal_day_s: Decimal
    year_s: Decimal
    period_s: Decimal
    a_m: Decimal
    e: Decimal
    sun_synchronous: SunSynchronous
    checks: tuple
    hypotheses: tuple = ("solo J2 secular de primer orden",
                         "repetición: j·(ΔL1 + ΔL2) = −k·2π con ΔL2 = 2π·T/T_ES (nodo sol-síncrono)",
                         "día sidéreo y año dados por el enunciado")

    @property
    def verified(self) -> bool:
        return _verified(self.checks) and self.sun_synchronous.verified

    @property
    def inclination_deg(self) -> Decimal:
        return self.sun_synchronous.inclination_deg

    @property
    def a_km(self) -> Decimal:
        return make_context().divide(self.a_m, Decimal(1000))


def repeat_sun_synchronous(revolutions: int, days: int, sidereal_day_s: Decimal, year_s: Decimal,
                           mu_m3_s2: Decimal, body_radius_m: Decimal, j2: Decimal,
                           e: Decimal = Decimal(0)) -> RepeatSunSynchronous:
    """Órbita que repite la traza tras j revoluciones y k días y es sol-síncrona.

    Por revolución, la Tierra gira bajo la órbita ΔL1 = −2π·T/T_E y el nodo avanza
    ΔL2 = 2π·T/T_ES (sol-síncrona). La repetición j·(ΔL1 + ΔL2) = −k·2π da
    T = k·T_E·T_ES / [j·(T_ES − T_E)]; a sale de T (Kepler) y la inclinación de la
    condición sol-síncrona con ese a (``sun_synchronous_inclination``).

    Segundo camino: la deriva por revolución se recalcula con las tasas J2 de
    ``j2_rates`` (Ω̇·T, otra fórmula) y se comprueba j·(−2πT/T_E + Ω̇T) = −2πk.
    """
    for v, lab in ((revolutions, "j (revoluciones)"), (days, "k (días)")):
        if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
            raise ControlError(ControlStatus.INVALID, f"{lab} debe ser un entero > 0")
    te, tes = _pos(sidereal_day_s, "día sidéreo"), _pos(year_s, "año")
    if tes <= te:
        raise ControlError(ControlStatus.INVALID, "el año debe ser mayor que el día sidéreo")
    mu, rb, jj = _pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo"), _pos(j2, "J2")
    ctx = make_context()
    t = ctx.divide(ctx.multiply(ctx.multiply(Decimal(days), te), tes),
                   ctx.multiply(Decimal(revolutions), ctx.subtract(tes, te)))
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    a = _cbrt(ctx.divide(ctx.multiply(mu, ctx.multiply(t, t)), ctx.multiply(two_pi, two_pi)))
    sso = sun_synchronous_inclination(a, e, mu, rb, jj, tes)
    rates = j2_rates(a, sso.e, sso.inclination_rad, mu, rb, jj)
    raan_rad_s = ctx.divide(ctx.multiply(rates.raan_rate_deg_day, decimal_pi()),
                            ctx.multiply(Decimal(180), Decimal(86400)))
    drift = ctx.multiply(Decimal(revolutions),
                         ctx.add(ctx.minus(ctx.divide(ctx.multiply(two_pi, t), te)),
                                 ctx.multiply(raan_rad_s, t)))
    period = ctx.multiply(two_pi, decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)))
    checks = (
        compare("T = 2π·sqrt(a³/μ)", period, t),
        compare("j·(ΔL1 + Ω̇·T) = −2πk con Ω̇ de j2_rates", drift,
                ctx.minus(ctx.multiply(two_pi, Decimal(days)))),
    )
    return RepeatSunSynchronous(revolutions, days, te, tes, t, a, sso.e, sso, checks)


# -- órbita de repetición de traza con J2 (a dado, inclinación pedida) --------------------------

@dataclass(frozen=True)
class EarthRepeatOrbit:
    revolutions: int          # j
    days: int                 # k
    sidereal_day_s: Decimal
    a_m: Decimal
    e: Decimal
    period_s: Decimal
    inclinations_rad: tuple   # soluciones admisibles (|cos i| <= 1), en orden creciente
    checks: tuple
    hypotheses: tuple = ("solo J2 secular de primer orden",
                         "repetición: j·|−2π·T/T_E − 3π·J2·R²·cos i/(a²(1 − e²)²)| = 2π·k",
                         "periodo kepleriano T = 2π·sqrt(a³/μ); periodo de repetición = j·T")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def inclination_rad(self) -> Decimal:
        if len(self.inclinations_rad) != 1:
            raise ControlError(ControlStatus.INVALID,
                               f"hay {len(self.inclinations_rad)} inclinaciones posibles: usa inclinations_deg")
        return self.inclinations_rad[0]

    @property
    def inclination_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.inclination_rad, Decimal(180)), decimal_pi())

    @property
    def inclinations_deg(self) -> tuple:
        ctx = make_context()
        return tuple(ctx.divide(ctx.multiply(i, Decimal(180)), decimal_pi()) for i in self.inclinations_rad)

    @property
    def period_min(self) -> Decimal:
        return make_context().divide(self.period_s, Decimal(60))

    @property
    def repeat_period_s(self) -> Decimal:
        return make_context().multiply(Decimal(self.revolutions), self.period_s)

    @property
    def repeat_period_min(self) -> Decimal:
        return make_context().divide(self.repeat_period_s, Decimal(60))

    @property
    def repeat_period_h(self) -> Decimal:
        return make_context().divide(self.repeat_period_s, Decimal(3600))

    @property
    def repeat_period_days(self) -> Decimal:
        return make_context().divide(self.repeat_period_s, Decimal(86400))


def earth_repeat_inclination(revolutions: int, days: int, sidereal_day_s: Decimal, a_m: Decimal,
                             mu_m3_s2: Decimal, body_radius_m: Decimal, j2: Decimal,
                             e: Decimal = Decimal(0)) -> EarthRepeatOrbit:
    """Inclinación de una órbita de semieje a que repite la traza tras j revoluciones y k días.

    Por revolución la traza se desplaza ΔL = −2π·T/T_E − C·cos i, con
    C = 3π·J2·R²/(a²(1 − e²)²) (regresión del nodo por J2). La condición
    j·|ΔL| = 2πk da cos i = (−2πT/T_E ∓ 2πk/j)/C; se devuelven las soluciones con
    |cos i| <= 1. Sin ninguna, la órbita no existe (INVALID).

    Segundo camino: Ω̇ de ``j2_rates`` (otra fórmula) en cada solución, y
    j·|−2πT/T_E + Ω̇·T| = 2πk.
    """
    for v, lab in ((revolutions, "j (revoluciones)"), (days, "k (días)")):
        if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
            raise ControlError(ControlStatus.INVALID, f"{lab} debe ser un entero > 0")
    te, a = _pos(sidereal_day_s, "día sidéreo"), _pos(a_m, "a")
    mu, rb, jj = _pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo"), _pos(j2, "J2")
    if not isinstance(e, Decimal) or not e.is_finite() or e < 0 or e >= 1:
        raise ControlError(ControlStatus.INVALID, "e debe cumplir 0 <= e < 1")
    if a <= rb:
        raise ControlError(ControlStatus.INVALID, "a debe ser mayor que el radio del cuerpo")
    ctx = make_context()
    pi = decimal_pi()
    two_pi = ctx.multiply(Decimal(2), pi)
    t = ctx.multiply(two_pi, decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)))
    dl1 = ctx.minus(ctx.divide(ctx.multiply(two_pi, t), te))
    one_e2 = ctx.subtract(Decimal(1), ctx.multiply(e, e))
    c = ctx.divide(ctx.multiply(ctx.multiply(ctx.multiply(Decimal(3), pi), jj), ctx.multiply(rb, rb)),
                   ctx.multiply(ctx.multiply(a, a), ctx.multiply(one_e2, one_e2)))
    shift = ctx.divide(ctx.multiply(two_pi, Decimal(days)), Decimal(revolutions))
    sols = []
    for target in (ctx.minus(shift), shift):
        cos_i = ctx.divide(ctx.subtract(dl1, target), c)
        if ctx.abs(cos_i) <= 1:
            sols.append(acos(cos_i))
    if not sols:
        raise ControlError(ControlStatus.INVALID,
                           "no existe inclinación que dé esa repetición con ese semieje (|cos i| > 1)")
    sols.sort()
    checks = []
    for inc in sols:
        rates = j2_rates(a, e, inc, mu, rb, jj)
        raan_rad_s = ctx.divide(ctx.multiply(rates.raan_rate_deg_day, pi), ctx.multiply(Decimal(180), Decimal(86400)))
        drift = ctx.multiply(Decimal(revolutions), ctx.abs(ctx.add(dl1, ctx.multiply(raan_rad_s, t))))
        checks.append(compare("j·|ΔL1 + Ω̇·T| = 2πk con Ω̇ de j2_rates", drift,
                              ctx.multiply(two_pi, Decimal(days))))
    return EarthRepeatOrbit(revolutions, days, te, a, e, t, tuple(sols), tuple(checks))
