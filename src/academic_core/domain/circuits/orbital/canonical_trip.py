# SPDX-License-Identifier: MIT
"""AE transferencias heliocéntricas en unidades canónicas (Lutze, AOE 4134, cap. 6) (NUEVO).

Unidades canónicas del Sol: μ = 1, AU, TU. Órbitas planetarias circulares y coplanarias.

``tangent_transfer``: cónica de transferencia tangente a la órbita interior en su perihelio
(r_p = r1) y que corta la órbita exterior en r2: Hohmann (afelio en r2), elipse dada por su
semieje mayor, o parábola. Salida tangente: ΔV1 = V_p − Vc1. Llegada: ν2 por la ecuación de la
órbita, φ2 = atan2(e sen ν, 1 + e cos ν), V2 por la energía y ΔV2 por la ley de cosenos (ec. 24)
con la velocidad circular (φ = 0). Tiempo de vuelo de ν = 0 a ν2 (Kepler o Barker) y ángulo de
fase en el lanzamiento (θ2 − θ1) = ν2 − n2·TOF (ec. 23, reducido a (−π, π]).

``hohmann_round_trip``: ida y vuelta con dos Hohmann (ecs. 17-24): espera hasta el lanzamiento
desde un ángulo de fase en la época, llegada, espera en el destino y regreso, con las posiciones
(acumuladas desde la posición del planeta de salida en el lanzamiento) y los ángulos de fase.

Comprobaciones: ΔV2 por componentes radial/transversal, φ2 por h = r V cos φ, ecuación de la órbita,
tiempo de vuelo por el camino propio de Kepler/Barker y, en Hohmann, π√(a³); en la ida y vuelta, las
condiciones de oposición en la llegada (múltiplos impares de π) y la simetría del ángulo de fase.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.math.trig import decimal_atan2, decimal_pi
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital.transfers import acos, compare, compare_abs

CANONICAL_TRIP_VERSION = "ae-canonical-trip/1"
JULIAN_YEAR_DAYS = Decimal("365.25")
_ANG_TOL = Decimal("1E-35")


def _pos(x: object, label: str) -> Decimal:
    if isinstance(x, bool) or not isinstance(x, Decimal) or not x.is_finite() or x <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito > 0")
    return x


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


def _reduce(angle: Decimal) -> Decimal:
    """Ángulo reducido a (−π, π]."""
    ctx = make_context()
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    x = ctx.remainder(angle, two_pi)
    pi = decimal_pi()
    if x > pi:
        x = ctx.subtract(x, two_pi)
    elif x <= ctx.minus(pi):
        x = ctx.add(x, two_pi)
    return x


def _mod_2pi(x: Decimal) -> Decimal:
    """x reducido a [0, 2π)."""
    ctx = make_context()
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    y = ctx.remainder(x, two_pi)
    return ctx.add(y, two_pi) if y < 0 else y


class _Units:
    ref_speed_km_s: Decimal | None
    tu_days: Decimal | None

    def _km_s(self, x: Decimal) -> Decimal:
        if self.ref_speed_km_s is None:
            raise ControlError(ControlStatus.INVALID, "km/s: hace falta la velocidad de referencia (km/s por AU/TU)")
        return make_context().multiply(x, self.ref_speed_km_s)

    def _days(self, t: Decimal) -> Decimal:
        if self.tu_days is None:
            raise ControlError(ControlStatus.INVALID, "días: hace falta la unidad de tiempo (días por TU)")
        return make_context().multiply(t, self.tu_days)

    def _years(self, t: Decimal) -> Decimal:
        return make_context().divide(self._days(t), JULIAN_YEAR_DAYS)


@dataclass(frozen=True)
class TangentTransfer(_Units):
    kind: str                 # "hohmann" | "ellipse" | "parabola"
    r1: Decimal
    r2: Decimal
    a: Decimal | None         # None en la parábola
    e: Decimal
    p: Decimal
    v1: Decimal
    vc1: Decimal
    dv1: Decimal
    cos_nu2: Decimal
    nu2_rad: Decimal
    phi2_rad: Decimal
    v2: Decimal
    vc2: Decimal
    dv2: Decimal
    dv_total: Decimal
    tof: Decimal
    n2: Decimal
    phase_launch_rad: Decimal
    ref_speed_km_s: Decimal | None
    tu_days: Decimal | None
    checks: tuple
    hypotheses: tuple = ("unidades canónicas del Sol (μ = 1, AU, TU)",
                         "órbitas planetarias circulares y coplanarias",
                         "transferencia tangente a la órbita interior en su perihelio (r_p = r1)",
                         "rama de ida: 0 < ν2 ≤ π, φ2 ≥ 0",
                         "impulsos instantáneos; ΔV2 iguala la velocidad circular (φ = 0) en r2")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    def deg(self, name: str) -> Decimal:
        return _deg(getattr(self, name))

    def km_s(self, name: str) -> Decimal:
        return self._km_s(getattr(self, name))

    @property
    def tof_days(self) -> Decimal:
        return self._days(self.tof)

    @property
    def tof_years(self) -> Decimal:
        return self._years(self.tof)

    @property
    def n2_tof(self) -> Decimal:
        return make_context().multiply(self.n2, self.tof)


def tangent_transfer(*, r1: Decimal, r2: Decimal, kind: str, a: Decimal | None = None,
                     ref_speed_km_s: Decimal | None = None, tu_days: Decimal | None = None) -> TangentTransfer:
    """Transferencia tangente en el perihelio r1 hasta la órbita circular r2 (> r1), μ = 1."""
    r1, r2 = _pos(r1, "r1"), _pos(r2, "r2")
    if kind not in ("hohmann", "ellipse", "parabola"):
        raise ControlError(ControlStatus.INVALID, "kind: 'hohmann', 'ellipse' o 'parabola'")
    if (a is not None) != (kind == "ellipse"):
        raise ControlError(ControlStatus.INVALID, "el semieje mayor se da solo con kind='ellipse'")
    if ref_speed_km_s is not None:
        _pos(ref_speed_km_s, "velocidad de referencia")
    if tu_days is not None:
        _pos(tu_days, "unidad de tiempo")
    if r2 <= r1:
        raise ControlError(ControlStatus.UNSUPPORTED, "solo transferencias hacia fuera (r2 > r1) desde el perihelio")
    ctx = make_context()
    one, two = Decimal(1), Decimal(2)
    pi = decimal_pi()
    if kind == "hohmann":
        a = ctx.divide(ctx.add(r1, r2), two)
    if kind == "parabola":
        e = one
        energy = Decimal(0)
    else:
        a = _pos(a, "a de la transferencia")
        if a <= r1:
            raise ControlError(ControlStatus.INVALID, "transferencia hacia fuera tangente en el perihelio: a > r1")
        e = ctx.subtract(one, ctx.divide(r1, a))
        energy = ctx.minus(ctx.divide(one, ctx.multiply(two, a)))
    p = ctx.multiply(r1, ctx.add(one, e))
    h = decimal_sqrt(p)

    def speed(r: Decimal) -> Decimal:
        return decimal_sqrt(ctx.multiply(two, ctx.add(energy, ctx.divide(one, r))))

    v1 = speed(r1)
    vc1 = decimal_sqrt(ctx.divide(one, r1))
    dv1 = ctx.subtract(v1, vc1)
    # -- llegada: r2 = p/(1 + e cos ν2)
    cos_nu2 = ctx.divide(ctx.subtract(ctx.divide(p, r2), one), e)
    if kind == "hohmann":
        if cos_nu2.copy_abs() > ctx.add(one, Decimal("1E-40")) or ctx.add(cos_nu2, one).copy_abs() > Decimal("1E-40"):
            raise ControlError(ControlStatus.INCONSISTENT, "Hohmann: r2 no es el afelio")
        cos_nu2, nu2 = ctx.minus(one), pi
    else:
        if cos_nu2 < ctx.minus(ctx.add(one, Decimal("1E-40"))):
            raise ControlError(ControlStatus.UNSUPPORTED,
                               "la órbita de llegada está más allá del afelio de la transferencia")
        cos_nu2 = max(cos_nu2, ctx.minus(one))
        nu2 = acos(cos_nu2)
    sin_nu2 = decimal_sin(nu2)
    phi2 = decimal_atan2(ctx.multiply(e, sin_nu2), ctx.add(one, ctx.multiply(e, cos_nu2)))
    v2 = speed(r2)
    vc2 = decimal_sqrt(ctx.divide(one, r2))
    dv2 = decimal_sqrt(max(Decimal(0), ctx.subtract(
        ctx.add(ctx.multiply(v2, v2), ctx.multiply(vc2, vc2)),
        ctx.multiply(ctx.multiply(two, ctx.multiply(v2, vc2)), decimal_cos(phi2)))))
    dv_total = ctx.add(dv1.copy_abs(), dv2)
    # -- tiempo de vuelo de ν = 0 a ν2
    if kind == "parabola":
        motion = OS.parabolic_time(r1, nu2, one, units="canonical")
        tof, tof_checks = motion.dt, motion.checks
    else:
        kt = OS.time_between_true_anomalies(a, e, Decimal(0), nu2, one)
        tof, tof_checks = kt.dt_s, kt.checks
    n2 = decimal_sqrt(ctx.divide(one, ctx.power(r2, 3)))
    # Dentro del alcance (ν2 ∈ (0, π], 0 < n2·TOF < ν2 + π) la fase ya cae en (−π, π]; la reducción es defensiva.
    phase = _reduce(ctx.subtract(nu2, ctx.multiply(n2, tof)))
    # -- comprobaciones
    vr, vt = ctx.multiply(v2, decimal_sin(phi2)), ctx.subtract(ctx.multiply(v2, decimal_cos(phi2)), vc2)
    checks = list(tof_checks) + [
        compare_abs("ΔV2 por componentes radial/transversal",
                    decimal_sqrt(ctx.add(ctx.multiply(vr, vr), ctx.multiply(vt, vt))), dv2, Decimal("1E-30")),
        compare("φ2 por h = r2·V2·cos φ2", ctx.multiply(ctx.multiply(r2, v2), decimal_cos(phi2)), h),
        compare("ecuación de la órbita en ν2", ctx.divide(p, ctx.add(one, ctx.multiply(e, cos_nu2))), r2),
        compare("V1 por h = r1·V1 (perihelio)", ctx.multiply(r1, v1), h),
    ]
    if kind == "hohmann":
        checks.append(compare("TOF Hohmann = π√(a³)", ctx.multiply(decimal_sqrt(ctx.power(a, 3)), pi), tof))
    return TangentTransfer(kind, r1, r2, None if kind == "parabola" else a, e, p, v1, vc1, dv1, cos_nu2, nu2,
                           phi2, v2, vc2, dv2, dv_total, tof, n2, phase, ref_speed_km_s, tu_days, tuple(checks))


@dataclass(frozen=True)
class TripEvent:
    label: str
    t: Decimal                 # TU desde el lanzamiento
    theta1_rad: Decimal        # acumulada desde la posición del planeta 1 en el lanzamiento
    theta2_rad: Decimal

    @property
    def phase_rad(self) -> Decimal:
        return _reduce(make_context().subtract(self.theta2_rad, self.theta1_rad))

    @property
    def theta1_deg(self) -> Decimal:
        return _deg(self.theta1_rad)

    @property
    def theta2_deg(self) -> Decimal:
        return _deg(self.theta2_rad)

    @property
    def theta1_reduced_deg(self) -> Decimal:
        return _deg(_mod_2pi(self.theta1_rad))

    @property
    def theta2_reduced_deg(self) -> Decimal:
        return _deg(_mod_2pi(self.theta2_rad))

    @property
    def phase_deg(self) -> Decimal:
        return _deg(self.phase_rad)

    @property
    def phase_raw_rad(self) -> Decimal:
        """θ2 − θ1 con las posiciones acumuladas, sin reducir."""
        return make_context().subtract(self.theta2_rad, self.theta1_rad)

    @property
    def phase_positive_rad(self) -> Decimal:
        """θ2 − θ1 reducido a [0, 2π)."""
        return _mod_2pi(self.phase_raw_rad)

    @property
    def phase_positive_deg(self) -> Decimal:
        return _deg(self.phase_positive_rad)


@dataclass(frozen=True)
class HohmannRoundTrip(_Units):
    transfer: TangentTransfer
    n1: Decimal
    n2: Decimal
    phase_epoch_rad: Decimal
    wait_launch: Decimal       # TU desde la época hasta el primer lanzamiento
    wait_target: Decimal       # TU de estancia en el destino
    events: tuple              # t_L1, t2, t_L2, t4
    ref_speed_km_s: Decimal | None
    tu_days: Decimal | None
    checks: tuple

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks) and self.transfer.verified

    def event(self, label: str) -> TripEvent:
        for ev in self.events:
            if ev.label == label:
                return ev
        raise ControlError(ControlStatus.INVALID, f"evento desconocido: {label!r}")

    def days(self, name: str) -> Decimal:
        return self._days(getattr(self, name))

    def years(self, name: str) -> Decimal:
        return self._years(getattr(self, name))

    def event_days(self, label: str) -> Decimal:
        return self._days(self.event(label).t)

    def event_years(self, label: str) -> Decimal:
        return self._years(self.event(label).t)


def _smallest_wait(x: Decimal, w: Decimal) -> Decimal:
    """Menor t ≥ 0 con w·t = x + 2πk (k entero); w = n1 − n2 > 0 porque r2 > r1."""
    return make_context().divide(_mod_2pi(x), w)


def hohmann_round_trip(*, r1: Decimal, r2: Decimal, phase_epoch_rad: Decimal,
                       ref_speed_km_s: Decimal | None = None, tu_days: Decimal | None = None) -> HohmannRoundTrip:
    """Ida (1 → 2) y vuelta (2 → 1) por Hohmann, r2 > r1, μ = 1; fase en la época θ2 − θ1."""
    if not isinstance(phase_epoch_rad, Decimal) or not phase_epoch_rad.is_finite():
        raise ControlError(ControlStatus.INVALID, "ángulo de fase en la época: Decimal finito")
    tr = tangent_transfer(r1=r1, r2=r2, kind="hohmann", ref_speed_km_s=ref_speed_km_s, tu_days=tu_days)
    ctx = make_context()
    pi = decimal_pi()
    n1 = decimal_sqrt(ctx.divide(Decimal(1), ctx.power(tr.r1, 3)))
    n2 = tr.n2
    w = ctx.subtract(n1, n2)
    tof = tr.tof
    # ec. 22: (n1 − n2) t = φ0 + n2·TOF − (1 + 2k)π
    t_wait1 = _smallest_wait(ctx.subtract(ctx.add(phase_epoch_rad, ctx.multiply(n2, tof)), pi), w)
    phase_l = tr.phase_launch_rad
    # ec. 24: (n1 − n2) t = (1 + 2k)π − [(θ1 − θ2)_L + (2 n1 − n2) TOF]
    c = ctx.add(ctx.minus(phase_l), ctx.multiply(ctx.subtract(ctx.multiply(Decimal(2), n1), n2), tof))
    t_wait2 = _smallest_wait(ctx.subtract(pi, c), w)

    def ev(label: str, t: Decimal) -> TripEvent:
        return TripEvent(label, t, ctx.multiply(n1, t), ctx.add(phase_l, ctx.multiply(n2, t)))

    t_l2 = ctx.add(tof, t_wait2)
    events = (ev("t_L1", Decimal(0)), ev("t2", tof), ev("t_L2", t_l2), ev("t4", ctx.add(t_l2, tof)))
    two_pi = ctx.multiply(Decimal(2), pi)

    def odd_pi(x: Decimal) -> Decimal:
        """Distancia de x al múltiplo impar de π más cercano."""
        return _reduce(ctx.subtract(x, pi)).copy_abs()

    e_l1, e_2, e_l2, e_4 = events
    theta1_l1_epoch = ctx.minus(ctx.multiply(n1, t_wait1))   # posiciones en la época, misma referencia
    theta2_l1_epoch = ctx.subtract(phase_l, ctx.multiply(n2, t_wait1))
    checks = (
        # llegada al destino: el planeta 2 está en oposición al punto de lanzamiento (θ = 0)
        compare_abs("ida: θ2(t2) − θ1(t_L1) = (1 + 2k)π", odd_pi(ctx.subtract(e_2.theta2_rad, e_l1.theta1_rad)),
                    Decimal(0), _ANG_TOL),
        # regreso: el planeta 1 está en oposición al punto de salida del destino
        compare_abs("vuelta: θ1(t4) − θ2(t_L2) = (1 + 2k)π", odd_pi(ctx.subtract(e_4.theta1_rad, e_l2.theta2_rad)),
                    Decimal(0), _ANG_TOL),
        # simetría: la fase a la llegada de vuelta es la opuesta de la del lanzamiento
        compare_abs("fase en t4 = −fase en t_L1", _reduce(ctx.add(e_4.phase_rad, e_l1.phase_rad)),
                    Decimal(0), _ANG_TOL),
        # la fase en la época, propagada hasta el lanzamiento, da la fase de lanzamiento
        compare_abs("fase en la época propagada = fase de lanzamiento",
                    _reduce(ctx.subtract(ctx.subtract(theta2_l1_epoch, theta1_l1_epoch), phase_epoch_rad)),
                    Decimal(0), _ANG_TOL),
        compare_abs("esperas en [0, periodo sinódico)", Decimal(0) if (
            0 <= t_wait1 < ctx.divide(two_pi, w.copy_abs()) and 0 <= t_wait2 < ctx.divide(two_pi, w.copy_abs()))
            else Decimal(1), Decimal(0), Decimal(0)),
    )
    return HohmannRoundTrip(tr, n1, n2, phase_epoch_rad, t_wait1, t_wait2, events, ref_speed_km_s, tu_days, checks)
