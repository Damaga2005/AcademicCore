# SPDX-License-Identifier: MIT
"""AE transfers: vuelo interplanetario con cónicas acopladas (NUEVO).

Modelo de primer orden (hipótesis declaradas en cada resultado):

- planetas en órbitas **circulares y coplanarias** alrededor del Sol;
- **cónicas acopladas** (*patched conics*): fase heliocéntrica de dos
  cuerpos con el Sol y fases planetocéntricas hiperbólicas; la esfera de
  influencia se trata como un punto a escala heliocéntrica;
- maniobras **impulsivas** en el pericentro de la hipérbola, partiendo de
  y llegando a una órbita de aparcamiento circular.

Contenido:

- :func:`interplanetary_hohmann`: semieje y excentricidad de la
  transferencia, tiempo de viaje, velocidades de exceso ``V∞`` en salida y
  llegada, velocidades circulares de aparcamiento, velocidades en el
  pericentro de las hipérbolas (``sqrt(2*mu/r0 + V∞^2)``) y Δv.
- :func:`synodic_period`: ``1/T_syn = |1/T1 - 1/T2|``.
- :func:`hohmann_phasing`: época de salida y de llegada de una Hohmann
  desde las posiciones angulares en una época común ``t0``:
  ``t1 - t0 = (θ2(t0) - θ1(t0) + n2*T_H - π)/(n1 - n2)``,
  ``t2 = t1 + T_H``. Se devuelve la **solución directa** de esa expresión
  (puede ser negativa: la ventana ya pasó); las demás ventanas son
  ``t1 + k*T_syn``.
- :func:`round_trip`: misión de ida y vuelta con dos Hohmann y estancia;
  ``t_stay(N) = (2π(N+1) - 2*n_E*T_H)/(n_E - n_P)`` con ``N`` entero
  (vueltas extra de la Tierra); estancia mínima no negativa.
- :func:`gravity_assist`: asistencia gravitatoria con la hipérbola
  **simétrica respecto de la velocidad del planeta**: ``a = -mu/V∞^2``,
  ``e = 1 - r_p/a``, ``cos θ_lim = -1/e``, ángulo de giro
  ``ΔΨ = 2*θ_lim - π``, velocidades heliocéntricas antes y después por el
  triángulo de velocidades y ganancia de energía específica.

Cada resultado lleva ``checks`` por un segundo camino (fórmula o
construcción distinta) y ``verified``; las funciones de enunciado
(:mod:`.problems`) fallan cerradas si algo no cuadra.
"""

from __future__ import annotations

import datetime as _dt
import math
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital.calendar_dates import CalendarInstant, epoch_plus_seconds
from academic_core.domain.circuits.math import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.orbital.orbits import (
    circular_velocity_m_s,
    period_from_radius_s,
)
from academic_core.domain.circuits.orbital.transfers import (
    Check,
    DAY_S,
    JULIAN_YEAR_S,
    HohmannTransfer,
    acos,
    asin,
    compare,
    compare_abs,
    hohmann_transfer,
    rad_to_deg,
    require_verified,
)

PATCHED_CONICS_HYPOTHESES = (
    "planetas en órbitas circulares y coplanarias",
    "cónicas acopladas: fase heliocéntrica de dos cuerpos con el Sol",
    "esfera de influencia puntual a escala heliocéntrica",
    "maniobras impulsivas en el pericentro de la hipérbola",
    "aparcamiento en órbita circular",
)
GRAVITY_ASSIST_HYPOTHESES = (
    "hipérbola simétrica respecto de la velocidad heliocéntrica del planeta",
    "planeta en órbita circular; velocidades coplanarias",
    "sin maniobra propulsada durante el sobrevuelo",
)

_ANGLE_TOL = Decimal("1E-30")


def _pos(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser Decimal")
    if not value.is_finite() or value <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser finito y > 0")
    return value


def _finite(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser Decimal")
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser finito")
    return value


def _ctx():
    return make_context()


def _years(seconds: Decimal) -> Decimal:
    return _ctx().divide(seconds, JULIAN_YEAR_S)


def _days(seconds: Decimal) -> Decimal:
    return _ctx().divide(seconds, DAY_S)


def _km_s(v: Decimal) -> Decimal:
    return _ctx().divide(v, Decimal(1000))


def _wrap_signed(angle: Decimal) -> Decimal:
    """Reduce a (-π, π]."""
    ctx = _ctx()
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    out = ctx.remainder(angle, two_pi)
    if out > decimal_pi():
        out = ctx.subtract(out, two_pi)
    elif out <= ctx.minus(decimal_pi()):
        out = ctx.add(out, two_pi)
    return out


def mean_motion_rad_s(radius_m: Decimal, mu_m3_s2: Decimal) -> Decimal:
    """``n = sqrt(mu/r^3)`` de una órbita circular (rad/s)."""
    r = _pos(radius_m, "radio orbital")
    mu = _pos(mu_m3_s2, "mu")
    ctx = _ctx()
    return decimal_sqrt(ctx.divide(mu, ctx.power(r, 3)))


# -- hipérbola planetocéntrica -----------------------------------------------

def hyperbolic_periapsis_speed_m_s(mu_m3_s2: Decimal, periapsis_m: Decimal,
                                   v_inf_m_s: Decimal) -> Decimal:
    """``V0 = sqrt(2*mu/r0 + V∞^2)`` (m/s): velocidad en el pericentro."""
    mu = _pos(mu_m3_s2, "mu del planeta")
    r0 = _pos(periapsis_m, "radio del pericentro")
    v_inf = _finite(v_inf_m_s, "V∞")
    if v_inf < 0:
        raise ControlError(ControlStatus.INVALID, "V∞ debe ser >= 0")
    ctx = _ctx()
    return decimal_sqrt(ctx.add(ctx.divide(ctx.multiply(Decimal(2), mu), r0),
                                ctx.multiply(v_inf, v_inf)))


def _hyperbola_speed_by_elements(mu: Decimal, r0: Decimal, v_inf: Decimal) -> Decimal:
    """Segundo camino: ``e = 1 + r0*V∞^2/mu`` y ``V0 = sqrt(mu*(1+e)/r0)``."""
    ctx = _ctx()
    e = ctx.add(Decimal(1), ctx.divide(ctx.multiply(r0, ctx.multiply(v_inf, v_inf)), mu))
    return decimal_sqrt(ctx.divide(ctx.multiply(mu, ctx.add(Decimal(1), e)), r0))


# -- Hohmann interplanetaria --------------------------------------------------

@dataclass(frozen=True)
class InterplanetaryHohmann:
    """Hohmann interplanetaria con salida y llegada desde aparcamiento (SI)."""

    heliocentric: HohmannTransfer
    au_m: Decimal
    v_dep_planet_m_s: Decimal
    v_tar_planet_m_s: Decimal
    v_inf_dep_m_s: Decimal
    v_inf_tar_m_s: Decimal
    r_park_dep_m: Decimal
    r_park_tar_m: Decimal
    v_circ_park_dep_m_s: Decimal
    v_circ_park_tar_m_s: Decimal
    v_hyp_dep_m_s: Decimal
    v_hyp_tar_m_s: Decimal
    dv_dep_m_s: Decimal
    dv_tar_m_s: Decimal
    dv_total_m_s: Decimal
    checks: tuple
    hypotheses: tuple = PATCHED_CONICS_HYPOTHESES

    @property
    def verified(self) -> bool:
        return self.heliocentric.verified and all(c.passed for c in self.checks)

    # Presentación (la calcula el motor; quien llama solo lee).
    @property
    def a_au(self) -> Decimal:
        return _ctx().divide(self.heliocentric.a_m, self.au_m)

    @property
    def a_km(self) -> Decimal:
        return _ctx().divide(self.heliocentric.a_m, Decimal(1000))

    @property
    def e(self) -> Decimal:
        return self.heliocentric.e

    @property
    def transfer_time_s(self) -> Decimal:
        return self.heliocentric.transfer_time_s

    @property
    def transfer_time_julian_years(self) -> Decimal:
        return self.heliocentric.transfer_time_julian_years

    @property
    def transfer_time_days(self) -> Decimal:
        return self.heliocentric.transfer_time_days

    @property
    def v_inf_dep_km_s(self) -> Decimal:
        return _km_s(self.v_inf_dep_m_s)

    @property
    def v_inf_tar_km_s(self) -> Decimal:
        return _km_s(self.v_inf_tar_m_s)

    @property
    def v_circ_park_dep_km_s(self) -> Decimal:
        return _km_s(self.v_circ_park_dep_m_s)

    @property
    def v_circ_park_tar_km_s(self) -> Decimal:
        return _km_s(self.v_circ_park_tar_m_s)

    @property
    def v_hyp_dep_km_s(self) -> Decimal:
        return _km_s(self.v_hyp_dep_m_s)

    @property
    def v_hyp_tar_km_s(self) -> Decimal:
        return _km_s(self.v_hyp_tar_m_s)

    @property
    def dv_dep_km_s(self) -> Decimal:
        return _km_s(self.dv_dep_m_s)

    @property
    def dv_tar_km_s(self) -> Decimal:
        return _km_s(self.dv_tar_m_s)

    @property
    def dv_total_km_s(self) -> Decimal:
        return _km_s(self.dv_total_m_s)

    @property
    def v_dep_planet_km_s(self) -> Decimal:
        return _km_s(self.v_dep_planet_m_s)

    @property
    def v_tar_planet_km_s(self) -> Decimal:
        return _km_s(self.v_tar_planet_m_s)

    @property
    def v_helio_dep_km_s(self) -> Decimal:
        """Velocidad heliocéntrica de la nave al salir (en la elipse de transferencia)."""
        return _km_s(self.heliocentric.v_transfer_1_m_s)

    @property
    def v_helio_tar_km_s(self) -> Decimal:
        """Velocidad heliocéntrica de la nave al llegar (en la elipse de transferencia)."""
        return _km_s(self.heliocentric.v_transfer_2_m_s)


def interplanetary_hohmann(*, mu_sun_m3_s2: Decimal, au_m: Decimal,
                           r_dep_orbit_m: Decimal, r_tar_orbit_m: Decimal,
                           mu_dep_m3_s2: Decimal, mu_tar_m3_s2: Decimal,
                           r_park_dep_m: Decimal, r_park_tar_m: Decimal
                           ) -> InterplanetaryHohmann:
    """Hohmann entre dos planetas, con aparcamiento circular en cada extremo.

    ``r_*_orbit_m``: radio heliocéntrico de la órbita del planeta;
    ``r_park_*_m``: radio de la órbita de aparcamiento **desde el centro
    del planeta** (radio del planeta + altitud).
    """
    au = _pos(au_m, "1 AU")
    mu_dep = _pos(mu_dep_m3_s2, "mu del planeta de salida")
    mu_tar = _pos(mu_tar_m3_s2, "mu del planeta de llegada")
    r0 = _pos(r_park_dep_m, "radio de aparcamiento de salida")
    r3 = _pos(r_park_tar_m, "radio de aparcamiento de llegada")
    helio = hohmann_transfer(r_dep_orbit_m, r_tar_orbit_m, mu_sun_m3_s2)
    ctx = _ctx()
    v_dep = helio.v_circ_1_m_s
    v_tar = helio.v_circ_2_m_s
    v_inf_1 = ctx.abs(ctx.subtract(helio.v_transfer_1_m_s, v_dep))
    v_inf_2 = ctx.abs(ctx.subtract(helio.v_transfer_2_m_s, v_tar))
    vc0 = circular_velocity_m_s(r0, mu_dep)
    vc3 = circular_velocity_m_s(r3, mu_tar)
    v0 = hyperbolic_periapsis_speed_m_s(mu_dep, r0, v_inf_1)
    v3 = hyperbolic_periapsis_speed_m_s(mu_tar, r3, v_inf_2)
    dv0 = ctx.abs(ctx.subtract(v0, vc0))
    dv3 = ctx.abs(ctx.subtract(v3, vc3))
    checks = (
        compare("V0 salida por elementos de la hipérbola", v0,
                _hyperbola_speed_by_elements(mu_dep, r0, v_inf_1)),
        compare("V3 llegada por elementos de la hipérbola", v3,
                _hyperbola_speed_by_elements(mu_tar, r3, v_inf_2)),
        # V∞ = Δv heliocéntrico de la Hohmann (mismo valor por otra vía)
        compare("V∞ salida = Δv1 heliocéntrico", v_inf_1, helio.dv1_m_s),
        compare("V∞ llegada = Δv2 heliocéntrico", v_inf_2, helio.dv2_m_s),
    )
    return InterplanetaryHohmann(helio, au, v_dep, v_tar, v_inf_1, v_inf_2, r0, r3,
                                 vc0, vc3, v0, v3, dv0, dv3, ctx.add(dv0, dv3), checks)


# -- periodo sinódico ---------------------------------------------------------

@dataclass(frozen=True)
class SynodicResult:
    period_1_s: Decimal
    period_2_s: Decimal
    synodic_s: Decimal
    checks: tuple

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def period_1_julian_years(self) -> Decimal:
        return _years(self.period_1_s)

    @property
    def period_2_julian_years(self) -> Decimal:
        return _years(self.period_2_s)

    @property
    def synodic_julian_years(self) -> Decimal:
        return _years(self.synodic_s)

    @property
    def period_1_days(self) -> Decimal:
        return _days(self.period_1_s)

    @property
    def period_2_days(self) -> Decimal:
        return _days(self.period_2_s)

    @property
    def synodic_days(self) -> Decimal:
        return _days(self.synodic_s)


def synodic_period_s(period_1_s: Decimal, period_2_s: Decimal) -> Decimal:
    """``T_syn = 1/|1/T1 - 1/T2|`` (s). Periodos iguales: no hay sinódico."""
    t1 = _pos(period_1_s, "T1")
    t2 = _pos(period_2_s, "T2")
    if t1 == t2:
        raise ControlError(ControlStatus.INVALID,
                           "periodos iguales: la geometría relativa no se repite (T_syn infinito)")
    ctx = _ctx()
    inv = ctx.abs(ctx.subtract(ctx.divide(Decimal(1), t1), ctx.divide(Decimal(1), t2)))
    return ctx.divide(Decimal(1), inv)


def synodic_period(*, mu_sun_m3_s2: Decimal, r1_m: Decimal, r2_m: Decimal) -> SynodicResult:
    """Periodos orbitales circulares de dos cuerpos y su periodo sinódico."""
    mu = _pos(mu_sun_m3_s2, "mu del Sol")
    t1 = period_from_radius_s(_pos(r1_m, "r1"), mu)
    t2 = period_from_radius_s(_pos(r2_m, "r2"), mu)
    tsyn = synodic_period_s(t1, t2)
    ctx = _ctx()
    # Segundo camino: con movimientos medios n = sqrt(mu/r^3), el ángulo
    # relativo avanza exactamente 2π en un periodo sinódico.
    n1 = mean_motion_rad_s(r1_m, mu)
    n2 = mean_motion_rad_s(r2_m, mu)
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    checks = (compare("|n1 - n2|·T_syn = 2π",
                      ctx.multiply(ctx.abs(ctx.subtract(n1, n2)), tsyn), two_pi),)
    return SynodicResult(t1, t2, tsyn, checks)


# -- fechas de salida y llegada ----------------------------------------------

@dataclass(frozen=True)
class HohmannPhasing:
    transfer_time_s: Decimal
    n1_rad_s: Decimal
    n2_rad_s: Decimal
    departure_s: Decimal   # t1 - t0
    arrival_s: Decimal     # t2 - t0
    synodic_s: Decimal
    checks: tuple
    epoch: _dt.datetime | None = None  # fecha de calendario de t0, si el enunciado la da
    hypotheses: tuple = PATCHED_CONICS_HYPOTHESES[:1] + (
        "posiciones angulares medidas en el mismo plano y sentido",
        "solución directa de la fórmula; otras ventanas: t1 + k·T_syn",
    )

    def _calendar(self, offset_s: Decimal, what: str) -> CalendarInstant:
        if self.epoch is None:
            raise ControlError(ControlStatus.INVALID, f"{what}: el enunciado no da la fecha de t0")
        out = epoch_plus_seconds(self.epoch, offset_s)
        require_verified(out.checks, f"{what} en calendario")
        return out

    @property
    def departure_calendar(self) -> CalendarInstant:
        """Fecha y hora de salida ``t0 + t1`` (necesita ``epoch``)."""
        return self._calendar(self.departure_s, "salida")

    @property
    def arrival_calendar(self) -> CalendarInstant:
        """Fecha y hora de llegada ``t0 + t2`` (necesita ``epoch``)."""
        return self._calendar(self.arrival_s, "llegada")

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def transfer_time_julian_years(self) -> Decimal:
        return _years(self.transfer_time_s)

    @property
    def transfer_time_days(self) -> Decimal:
        return _days(self.transfer_time_s)

    @property
    def departure_days(self) -> Decimal:
        return _days(self.departure_s)

    @property
    def arrival_days(self) -> Decimal:
        return _days(self.arrival_s)

    @property
    def arrival_julian_years(self) -> Decimal:
        return _years(self.arrival_s)

    @property
    def lead_angle_rad(self) -> Decimal:
        """Ángulo que recorre el objetivo durante la transferencia, n2·TOF."""
        return _ctx().multiply(self.n2_rad_s, self.transfer_time_s)

    @property
    def phase_at_departure_rad(self) -> Decimal:
        """Fase objetivo − interceptor al iniciar la transferencia, π − n2·TOF."""
        return _ctx().subtract(decimal_pi(), self.lead_angle_rad)

    @property
    def departure_min(self) -> Decimal:
        return _ctx().divide(self.departure_s, Decimal(60))

    @property
    def n1_deg_day(self) -> Decimal:
        return _ctx().multiply(rad_to_deg(self.n1_rad_s), DAY_S)

    @property
    def n2_deg_day(self) -> Decimal:
        return _ctx().multiply(rad_to_deg(self.n2_rad_s), DAY_S)


def hohmann_phasing(*, mu_sun_m3_s2: Decimal, r1_m: Decimal, r2_m: Decimal,
                    theta1_t0_rad: Decimal, theta2_t0_rad: Decimal,
                    epoch: _dt.datetime | None = None) -> HohmannPhasing:
    """Época de salida ``t1`` y llegada ``t2`` (relativas a ``t0``).

    Con ``epoch`` (fecha de calendario de ``t0``) el resultado da además
    las fechas de salida y llegada (``departure_calendar``, ``arrival_calendar``).
    """
    mu = _pos(mu_sun_m3_s2, "mu del Sol")
    th1 = _finite(theta1_t0_rad, "θ1(t0)")
    th2 = _finite(theta2_t0_rad, "θ2(t0)")
    helio = hohmann_transfer(r1_m, r2_m, mu)
    t_h = helio.transfer_time_s
    n1 = mean_motion_rad_s(r1_m, mu)
    n2 = mean_motion_rad_s(r2_m, mu)
    ctx = _ctx()
    pi = decimal_pi()
    num = ctx.subtract(ctx.add(ctx.subtract(th2, th1), ctx.multiply(n2, t_h)), pi)
    t1 = ctx.divide(num, ctx.subtract(n1, n2))
    t2 = ctx.add(t1, t_h)
    tsyn = synodic_period_s(period_from_radius_s(r1_m, mu), period_from_radius_s(r2_m, mu))
    # Segundo camino: propagar las posiciones y comprobar que la nave
    # (opuesta a su punto de salida tras 180°) coincide con el planeta 2.
    sat_arrival = ctx.add(ctx.add(th1, ctx.multiply(n1, t1)), pi)
    planet2_arrival = ctx.add(th2, ctx.multiply(n2, t2))
    checks = (compare_abs("θ_nave(t2) ≡ θ2(t2) (mód. 2π)",
                          _wrap_signed(ctx.subtract(sat_arrival, planet2_arrival)),
                          Decimal(0), _ANGLE_TOL),)
    if epoch is not None and (not isinstance(epoch, _dt.datetime) or epoch.tzinfo is not None):
        raise ControlError(ControlStatus.INVALID, "la época t0 debe ser una fecha y hora sin huso (UT)")
    return HohmannPhasing(t_h, n1, n2, t1, t2, tsyn, checks, epoch)


# -- ida y vuelta ---------------------------------------------------------------

@dataclass(frozen=True)
class RoundTrip:
    transfer_time_s: Decimal
    n_home_rad_s: Decimal
    n_target_rad_s: Decimal
    n_min: int
    stay_min_s: Decimal
    total_min_s: Decimal
    checks: tuple
    hypotheses: tuple = (
        "dos transferencias de Hohmann (ida y vuelta) entre órbitas circulares coplanarias",
        "la nave vuelve cuando la Tierra está donde la Hohmann de vuelta termina",
        "N: vueltas enteras extra de la Tierra respecto de la nave",
    )

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def transfer_time_julian_years(self) -> Decimal:
        return _years(self.transfer_time_s)

    @property
    def transfer_time_days(self) -> Decimal:
        return _days(self.transfer_time_s)

    @property
    def stay_min_days(self) -> Decimal:
        return _days(self.stay_min_s)

    @property
    def total_min_days(self) -> Decimal:
        return _days(self.total_min_s)

    @property
    def stay_min_julian_years(self) -> Decimal:
        return _years(self.stay_min_s)

    @property
    def total_min_julian_years(self) -> Decimal:
        return _years(self.total_min_s)

    def stay_s(self, n: int) -> Decimal:
        """``t_stay(N)``; puede salir negativa (combinación imposible)."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise ControlError(ControlStatus.INVALID, "N debe ser entero")
        return _stay(self.n_home_rad_s, self.n_target_rad_s, self.transfer_time_s, n)

    def stay_julian_years(self, n: int) -> Decimal:
        return _years(self.stay_s(n))


def _stay(n_e: Decimal, n_p: Decimal, t_h: Decimal, n: int) -> Decimal:
    ctx = _ctx()
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    num = ctx.subtract(ctx.multiply(two_pi, Decimal(n + 1)),
                       ctx.multiply(Decimal(2), ctx.multiply(n_e, t_h)))
    return ctx.divide(num, ctx.subtract(n_e, n_p))


def round_trip(*, mu_sun_m3_s2: Decimal, r_home_m: Decimal, r_target_m: Decimal) -> RoundTrip:
    """Ida y vuelta con estancia mínima no negativa."""
    mu = _pos(mu_sun_m3_s2, "mu del Sol")
    helio = hohmann_transfer(r_home_m, r_target_m, mu)
    t_h = helio.transfer_time_s
    n_e = mean_motion_rad_s(r_home_m, mu)
    n_p = mean_motion_rad_s(r_target_m, mu)
    ctx = _ctx()
    # t_stay(N) = 2π(N - x)/(n_E - n_P) con x = n_E·T_H/π - 1: lineal en N.
    # Destino exterior (n_E > n_P): la mínima no negativa es el menor N >= x;
    # interior (n_E < n_P): el mayor N <= x. El float solo da el punto de
    # partida; el ajuste final es exacto en Decimal.
    x = ctx.subtract(ctx.divide(ctx.multiply(n_e, t_h), decimal_pi()), Decimal(1))
    outer = n_e > n_p
    step = -1 if outer else 1  # hacia menos estancia
    n_min = math.ceil(float(x)) if outer else math.floor(float(x))
    while _stay(n_e, n_p, t_h, n_min + step) >= 0:
        n_min += step
    while _stay(n_e, n_p, t_h, n_min) < 0:
        n_min -= step
    stay = _stay(n_e, n_p, t_h, n_min)
    total = ctx.add(ctx.multiply(Decimal(2), t_h), stay)
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    # Segundo camino: ángulo recorrido por la Tierra = el de la nave + 2πN,
    # con la nave recorriendo π (ida) + n_P·t_stay + π (vuelta).
    earth_angle = ctx.multiply(n_e, total)
    sat_angle = ctx.add(ctx.add(two_pi, ctx.multiply(n_p, stay)),
                        ctx.multiply(two_pi, Decimal(n_min)))
    neighbour = _stay(n_e, n_p, t_h, n_min + step)
    checks = (
        compare("ángulo Tierra = ángulo nave + 2πN", earth_angle, sat_angle),
        Check("N mínimo: el N vecino da estancia negativa", neighbour < 0,
              neighbour, Decimal(0)),
    )
    return RoundTrip(t_h, n_e, n_p, n_min, stay, total, checks)


# -- asistencia gravitatoria ------------------------------------------------------

@dataclass(frozen=True)
class GravityAssist:
    a_m: Decimal
    e: Decimal
    theta_lim_rad: Decimal
    bending_rad: Decimal
    v_planet_m_s: Decimal
    v_inf_m_s: Decimal
    v_before_m_s: Decimal
    v_after_m_s: Decimal
    delta_energy_j_kg: Decimal
    checks: tuple
    hypotheses: tuple = GRAVITY_ASSIST_HYPOTHESES

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def a_km(self) -> Decimal:
        return _ctx().divide(self.a_m, Decimal(1000))

    @property
    def theta_lim_deg(self) -> Decimal:
        return rad_to_deg(self.theta_lim_rad)

    @property
    def bending_deg(self) -> Decimal:
        return rad_to_deg(self.bending_rad)

    @property
    def v_planet_km_s(self) -> Decimal:
        return _km_s(self.v_planet_m_s)

    @property
    def v_before_km_s(self) -> Decimal:
        return _km_s(self.v_before_m_s)

    @property
    def v_after_km_s(self) -> Decimal:
        return _km_s(self.v_after_m_s)

    @property
    def delta_energy_km2_s2(self) -> Decimal:
        return _ctx().divide(self.delta_energy_j_kg, Decimal(10) ** 6)


def gravity_assist(*, mu_sun_m3_s2: Decimal, r_planet_orbit_m: Decimal,
                   mu_planet_m3_s2: Decimal, periapsis_m: Decimal,
                   v_inf_m_s: Decimal) -> GravityAssist:
    """Asistencia gravitatoria simétrica (sin maniobra) en un planeta."""
    mu_s = _pos(mu_sun_m3_s2, "mu del Sol")
    mu_p = _pos(mu_planet_m3_s2, "mu del planeta")
    rp = _pos(periapsis_m, "distancia de máxima aproximación")
    v_inf = _pos(v_inf_m_s, "V∞")
    ctx = _ctx()
    pi = decimal_pi()
    a = ctx.divide(ctx.minus(mu_p), ctx.multiply(v_inf, v_inf))
    e = ctx.subtract(Decimal(1), ctx.divide(rp, a))
    theta_lim = acos(ctx.divide(Decimal(-1), e))
    bending = ctx.subtract(ctx.multiply(Decimal(2), theta_lim), pi)
    v_p = circular_velocity_m_s(_pos(r_planet_orbit_m, "radio orbital del planeta"), mu_s)
    half = ctx.divide(bending, Decimal(2))
    s = decimal_sin(half)
    base = ctx.add(ctx.multiply(v_p, v_p), ctx.multiply(v_inf, v_inf))
    cross = ctx.multiply(ctx.multiply(Decimal(2), v_p), ctx.multiply(v_inf, s))
    v1 = decimal_sqrt(ctx.subtract(base, cross))
    v2 = decimal_sqrt(ctx.add(base, cross))
    d_e = ctx.subtract(ctx.divide(ctx.multiply(v2, v2), Decimal(2)),
                       ctx.divide(ctx.multiply(v1, v1), Decimal(2)))

    # Segundo camino 1: ΔΨ = 2·asin(1/e) (relación distinta de 2θ_lim - π).
    bending_2 = ctx.multiply(Decimal(2), asin(ctx.divide(Decimal(1), e)))
    # Segundo camino 2: construcción vectorial. V_planet = (v_p, 0);
    # V∞ entra formando π/2 + ΔΨ/2 con V_planet y sale formando π/2 - ΔΨ/2
    # (giro ΔΨ simétrico respecto de V_planet).
    def vec_norm(phi: Decimal) -> Decimal:
        x = ctx.add(v_p, ctx.multiply(v_inf, decimal_cos(phi)))
        y = ctx.multiply(v_inf, decimal_sin(phi))
        return decimal_sqrt(ctx.add(ctx.multiply(x, x), ctx.multiply(y, y)))

    phi_in = ctx.add(ctx.divide(pi, Decimal(2)), half)
    phi_out = ctx.subtract(ctx.divide(pi, Decimal(2)), half)
    d_e_2 = ctx.multiply(ctx.multiply(Decimal(2), v_p), ctx.multiply(v_inf, s))
    checks = (
        compare_abs("ΔΨ = 2·asin(1/e)", bending, bending_2, _ANGLE_TOL),
        compare("V antes por construcción vectorial", v1, vec_norm(phi_in)),
        compare("V después por construcción vectorial", v2, vec_norm(phi_out)),
        compare("ΔE = 2·V_planeta·V∞·sin(ΔΨ/2)", d_e, d_e_2),
    )
    return GravityAssist(a, e, theta_lim, bending, v_p, v_inf, v1, v2, d_e, checks)
