# SPDX-License-Identifier: MIT
"""AE transfers: transferencia de Hohmann alrededor de un cuerpo (NUEVO).

Modelo (hipótesis declaradas, parte del resultado):

- dos cuerpos, órbitas inicial y final **circulares y coplanarias**;
- maniobras **impulsivas** (el Δv es instantáneo);
- la elipse de transferencia es tangente a las dos circunferencias y
  recorre 180° de anomalía verdadera.

Fórmulas (una sola vez cada una):

- ``a_T = (r1 + r2)/2``, ``e_T = |r2 - r1|/(r1 + r2)``;
- velocidad circular ``sqrt(mu/r)``; velocidad en la elipse por vis-viva
  ``sqrt(mu*(2/r - 1/a))``;
- ``Δv1 = |v_T(r1) - v_c(r1)|``, ``Δv2 = |v_c(r2) - v_T(r2)|``;
- tiempo de transferencia ``T_H = π*sqrt(a_T^3/mu)``.

Verificación por segundo camino (§15.5 del spec), dentro del resultado:

- la velocidad en cada ápside por momento angular ``h/r`` con
  ``h = sqrt(mu*a*(1-e^2))`` (fórmula distinta de vis-viva);
- la energía específica ``v^2/2 - mu/r`` igual a ``-mu/(2a)`` en los dos
  ápsides;
- el tiempo de transferencia igual a medio periodo calculado por
  ``period_from_radius_s`` (otra función del paquete; mismo modelo
  kepleriano, así que esta comprobación es de coherencia de código, no
  independiente en lo físico).

Si una comprobación falla, el resultado lleva ``verified = False`` y las
funciones de enunciado lo rechazan (``ControlError(INCONSISTENT)``):
nunca se presenta como bueno un resultado que no cuadra.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_atan2,
    decimal_pi,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.orbital.orbits import (
    circular_velocity_m_s,
    period_from_radius_s,
    vis_viva_velocity_m_s,
)

TRANSFERS_VERSION = "ae-transfers/1"

# Año juliano (365,25 días de 86 400 s): convención declarada para
# expresar tiempos en «años».
JULIAN_YEAR_S = Decimal(31557600)
DAY_S = Decimal(86400)

# Tolerancia relativa de las comprobaciones internas: el motor trabaja con
# 50 dígitos; 1E-30 deja margen a las raíces y funciones trigonométricas.
CHECK_REL_TOL = Decimal("1E-30")

HOHMANN_HYPOTHESES = (
    "dos cuerpos (sin perturbaciones)",
    "órbitas inicial y final circulares y coplanarias",
    "maniobras impulsivas",
    "elipse de transferencia tangente a ambas órbitas (180° de anomalía)",
)


@dataclass(frozen=True)
class Check:
    """Una comprobación por segundo camino: nombre, resultado y residuo relativo."""

    name: str
    passed: bool
    residual: Decimal
    tolerance: Decimal


def compare(name: str, value: Decimal, reference: Decimal,
            tol: Decimal = CHECK_REL_TOL) -> Check:
    """Comprobación relativa ``|v - ref| <= tol*max(|v|, |ref|)``."""
    ctx = make_context()
    scale = max(ctx.abs(value), ctx.abs(reference))
    diff = ctx.abs(ctx.subtract(value, reference))
    residual = Decimal(0) if scale == 0 else ctx.divide(diff, scale)
    return Check(name, residual <= tol, residual, tol)


def compare_abs(name: str, value: Decimal, reference: Decimal,
                tol: Decimal) -> Check:
    """Comprobación absoluta (para ángulos y cantidades que pueden ser 0)."""
    ctx = make_context()
    diff = ctx.abs(ctx.subtract(value, reference))
    return Check(name, diff <= tol, diff, tol)


def require_verified(checks: tuple, what: str) -> None:
    """Falla cerrado: si alguna comprobación no pasa, error INCONSISTENT."""
    bad = [c.name for c in checks if not c.passed]
    if bad:
        raise ControlError(ControlStatus.INCONSISTENT,
                           f"{what}: la verificación por segundo camino no cuadra ({', '.join(bad)})")


def acos(x: Decimal) -> Decimal:
    """acos en [0, π] por ``atan2(sqrt(1-x^2), x)``; exige |x| <= 1."""
    ctx = make_context()
    if ctx.abs(x) > 1:
        raise ControlError(ControlStatus.INVALID, "acos fuera de dominio (|x| > 1)")
    return decimal_atan2(decimal_sqrt(ctx.subtract(Decimal(1), ctx.multiply(x, x))), x)


def asin(x: Decimal) -> Decimal:
    """asin en [-π/2, π/2] por ``atan2(x, sqrt(1-x^2))``; exige |x| <= 1."""
    ctx = make_context()
    if ctx.abs(x) > 1:
        raise ControlError(ControlStatus.INVALID, "asin fuera de dominio (|x| > 1)")
    return decimal_atan2(x, decimal_sqrt(ctx.subtract(Decimal(1), ctx.multiply(x, x))))


def rad_to_deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


def _pos(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser Decimal")
    if not value.is_finite() or value <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser finito y > 0")
    return value


@dataclass(frozen=True)
class HohmannTransfer:
    """Transferencia de Hohmann entre dos órbitas circulares coplanarias (SI)."""

    mu_m3_s2: Decimal
    r1_m: Decimal
    r2_m: Decimal
    a_m: Decimal
    e: Decimal
    v_circ_1_m_s: Decimal
    v_circ_2_m_s: Decimal
    v_transfer_1_m_s: Decimal
    v_transfer_2_m_s: Decimal
    dv1_m_s: Decimal
    dv2_m_s: Decimal
    dv_total_m_s: Decimal
    transfer_time_s: Decimal
    checks: tuple
    hypotheses: tuple = HOHMANN_HYPOTHESES
    au_m: Decimal | None = None  # la AU del enunciado, si la fija (vista a_au)

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    @property
    def r1_km(self) -> Decimal:
        return make_context().divide(self.r1_m, Decimal(1000))

    @property
    def a_au(self) -> Decimal:
        if self.au_m is None:
            raise ControlError(ControlStatus.INVALID, "a en AU: el enunciado no fijó la AU")
        return make_context().divide(self.a_m, self.au_m)

    @property
    def transfer_time_min(self) -> Decimal:
        return make_context().divide(self.transfer_time_s, Decimal(60))

    @property
    def transfer_time_days(self) -> Decimal:
        return make_context().divide(self.transfer_time_s, DAY_S)

    @property
    def transfer_time_julian_years(self) -> Decimal:
        return make_context().divide(self.transfer_time_s, JULIAN_YEAR_S)

    # Presentación en km y km/s (la calcula el motor; quien llama solo lee).
    @property
    def a_km(self) -> Decimal:
        return make_context().divide(self.a_m, Decimal(1000))

    @property
    def dv1_km_s(self) -> Decimal:
        return make_context().divide(self.dv1_m_s, Decimal(1000))

    @property
    def dv2_km_s(self) -> Decimal:
        return make_context().divide(self.dv2_m_s, Decimal(1000))

    @property
    def dv_total_km_s(self) -> Decimal:
        return make_context().divide(self.dv_total_m_s, Decimal(1000))

    @property
    def v_circ_1_km_s(self) -> Decimal:
        return make_context().divide(self.v_circ_1_m_s, Decimal(1000))

    @property
    def v_circ_2_km_s(self) -> Decimal:
        return make_context().divide(self.v_circ_2_m_s, Decimal(1000))

    @property
    def v_transfer_1_km_s(self) -> Decimal:
        return make_context().divide(self.v_transfer_1_m_s, Decimal(1000))

    @property
    def v_transfer_2_km_s(self) -> Decimal:
        return make_context().divide(self.v_transfer_2_m_s, Decimal(1000))

    def _energy_km2_s2(self, a_m: Decimal) -> Decimal:
        ctx = make_context()
        return ctx.minus(ctx.divide(self.mu_m3_s2, ctx.multiply(Decimal(2), ctx.multiply(a_m, Decimal(10) ** 6))))

    @property
    def transfer_energy_km2_s2(self) -> Decimal:
        """Energía específica de la órbita de transferencia, −μ/(2a), en km²/s²."""
        return self._energy_km2_s2(self.a_m)

    @property
    def energy_1_km2_s2(self) -> Decimal:
        return self._energy_km2_s2(self.r1_m)

    @property
    def energy_2_km2_s2(self) -> Decimal:
        return self._energy_km2_s2(self.r2_m)


def hohmann_transfer(r1_m: Decimal, r2_m: Decimal, mu_m3_s2: Decimal) -> HohmannTransfer:
    """Hohmann de ``r1`` a ``r2`` (radios desde el centro del cuerpo, m).

    Sirve para subir (r2 > r1) y para bajar (r2 < r1); ``r1 == r2`` se
    rechaza (no hay transferencia).
    """
    r1 = _pos(r1_m, "r1")
    r2 = _pos(r2_m, "r2")
    mu = _pos(mu_m3_s2, "mu")
    if r1 == r2:
        raise ControlError(ControlStatus.INVALID,
                           "r1 y r2 son iguales: no hay transferencia de Hohmann")
    ctx = make_context()
    a = ctx.divide(ctx.add(r1, r2), Decimal(2))
    e = ctx.divide(ctx.abs(ctx.subtract(r2, r1)), ctx.add(r1, r2))
    vc1 = circular_velocity_m_s(r1, mu)
    vc2 = circular_velocity_m_s(r2, mu)
    vt1 = vis_viva_velocity_m_s(r1, a, mu)
    vt2 = vis_viva_velocity_m_s(r2, a, mu)
    dv1 = ctx.abs(ctx.subtract(vt1, vc1))
    dv2 = ctx.abs(ctx.subtract(vc2, vt2))
    t_h = ctx.multiply(decimal_pi(), decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)))

    # Segundo camino: momento angular y energía en los ápsides.
    h = decimal_sqrt(ctx.multiply(ctx.multiply(mu, a),
                                  ctx.subtract(Decimal(1), ctx.multiply(e, e))))
    eps = ctx.divide(ctx.minus(mu), ctx.multiply(Decimal(2), a))

    def energy(v: Decimal, r: Decimal) -> Decimal:
        return ctx.subtract(ctx.divide(ctx.multiply(v, v), Decimal(2)), ctx.divide(mu, r))

    checks = (
        compare("v_T(r1) por momento angular h/r1", vt1, ctx.divide(h, r1)),
        compare("v_T(r2) por momento angular h/r2", vt2, ctx.divide(h, r2)),
        compare("energía en r1 = -mu/(2a)", energy(vt1, r1), eps),
        compare("energía en r2 = -mu/(2a)", energy(vt2, r2), eps),
        compare("T_H = medio periodo de la elipse",
                t_h, ctx.divide(period_from_radius_s(a, mu), Decimal(2))),
    )
    return HohmannTransfer(mu, r1, r2, a, e, vc1, vc2, vt1, vt2, dv1, dv2,
                           ctx.add(dv1, dv2), t_h, checks)
