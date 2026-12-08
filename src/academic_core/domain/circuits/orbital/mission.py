# SPDX-License-Identifier: MIT
"""AE análisis de misión: estrategias de cambio de plano, fase coorbital y salida tangente (NUEVO).

* ``plane_change_strategies``: subir de r1 a r2 (Hohmann) y girar el plano Δi, en tres
  secuencias: giro solo en r1 y luego Hohmann; Hohmann y luego giro solo en r2; y la
  maniobra combinada en r2 (``hohmann_with_plane_change``) como referencia.
* ``coorbital_phasing``: dos vehículos en la misma órbita circular, el objetivo φ por
  delante; el perseguidor pasa a una elipse cuyo periodo hace que, tras N revoluciones
  suyas, el objetivo llegue al mismo punto: T_t = T·(2πN − φ)/(2πN). Si T_t < T se baja
  la órbita (φ > 0), si no se sube. Dos impulsos iguales y opuestos en el punto de
  partida.
* ``tangential_departure``: salida heliocéntrica tangente (paralela a la velocidad del
  planeta) desde la órbita circular r1 con exceso V∞; con V∞ sin dar, la de Hohmann a r2.
  Da la elipse (a, e), la anomalía verdadera al cruzar r2 y el tiempo de vuelo por
  Kepler (E, M).

Segundos caminos: suma vectorial de los impulsos frente al combinado (desigualdad
triangular), movimiento del objetivo durante la fase, momento angular y energía de la
elipse y vuelta atrás por Kepler (M → E → θ).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sqrt, make_context
from academic_core.domain.circuits.orbital.kepler import (
    eccentric_from_mean_rad,
    eccentric_from_true_rad,
    mean_from_eccentric_rad,
    true_from_eccentric_rad,
)
from academic_core.domain.circuits.orbital.maneuvers import (
    CircularOrbit,
    HohmannPlaneChange,
    PlaneChange,
    circular_orbit,
    hohmann_with_plane_change,
    plane_change,
)
from academic_core.domain.circuits.orbital.orbits import (
    radius_from_period_m,
    vis_viva_velocity_m_s,
)
from academic_core.domain.circuits.orbital.transfers import (
    DAY_S,
    JULIAN_YEAR_S,
    HohmannTransfer,
    acos,
    compare,
    compare_abs,
    hohmann_transfer,
    rad_to_deg,
)

MISSION_VERSION = "ae-mission/1"


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


def _km(x: Decimal) -> Decimal:
    return make_context().divide(x, Decimal(1000))


# -- estrategias: subir la órbita y girar el plano ------------------------------------------

@dataclass(frozen=True)
class PlaneChangeStrategies:
    hohmann: HohmannTransfer
    plane_at_r1: PlaneChange
    plane_at_r2: PlaneChange
    combined: HohmannPlaneChange
    total_plane_first_m_s: Decimal   # giro en r1 + Hohmann
    total_plane_last_m_s: Decimal    # Hohmann + giro en r2
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "maniobras impulsivas", "órbitas inicial y final circulares",
                         "giros de plano sin cambiar el módulo de la velocidad")

    @property
    def verified(self) -> bool:
        return (_verified(self.checks) and self.hohmann.verified and self.plane_at_r1.verified
                and self.plane_at_r2.verified and self.combined.verified)

    @property
    def total_plane_first_km_s(self) -> Decimal:
        return _km(self.total_plane_first_m_s)

    @property
    def total_plane_last_km_s(self) -> Decimal:
        return _km(self.total_plane_last_m_s)

    @property
    def combined_total_km_s(self) -> Decimal:
        return _km(self.combined.dv_total_m_s)


def plane_change_strategies(r1_m: Decimal, r2_m: Decimal, mu_m3_s2: Decimal,
                            delta_i_rad: Decimal) -> PlaneChangeStrategies:
    """Coste de subir de r1 a r2 y girar Δi con el giro aislado en r1, en r2, o combinado."""
    h = hohmann_transfer(r1_m, r2_m, mu_m3_s2)
    d = _dec(delta_i_rad, "Δi")
    p1 = plane_change(h.v_circ_1_m_s, d)
    p2 = plane_change(h.v_circ_2_m_s, d)
    comb = hohmann_with_plane_change(r1_m, r2_m, mu_m3_s2, d)
    ctx = make_context()
    first = ctx.add(p1.dv_m_s, h.dv_total_m_s)
    last = ctx.add(h.dv_total_m_s, p2.dv_m_s)
    zero = Decimal(0)
    checks = (
        # El combinado nunca cuesta más que el giro aislado en r2 (desigualdad triangular).
        compare_abs("Hohmann + giro en r2 >= combinado en r2",
                    max(zero, ctx.subtract(comb.dv_total_m_s, last)), zero, zero),
        # A mayor radio, menor velocidad: girar fuera cuesta menos si r2 > r1.
        compare_abs("giro donde la velocidad es menor cuesta menos",
                    max(zero, ctx.subtract(p2.dv_m_s, p1.dv_m_s) if r2_m > r1_m
                        else ctx.subtract(p1.dv_m_s, p2.dv_m_s)), zero, zero),
    )
    return PlaneChangeStrategies(h, p1, p2, comb, first, last, checks)


# -- fase coorbital ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CoorbitalPhasing:
    orbit: CircularOrbit
    lead_angle_rad: Decimal
    revolutions: int
    direction: str             # "lower" (bajar) o "raise" (subir)
    shift_per_rev_rad: Decimal
    transfer_period_s: Decimal
    a_transfer_m: Decimal
    v_transfer_m_s: Decimal    # en el radio inicial: apocentro si se baja, pericentro si se sube
    other_apsis_m: Decimal
    dv_each_m_s: Decimal
    dv_total_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "maniobras impulsivas", "órbita circular y coplanaria",
                         "el perseguidor completa N revoluciones exactas en la elipse")

    @property
    def verified(self) -> bool:
        return _verified(self.checks) and self.orbit.verified

    @property
    def period_s(self) -> Decimal:
        return self.orbit.period_s

    @property
    def period_min(self) -> Decimal:
        return make_context().divide(self.orbit.period_s, Decimal(60))

    @property
    def v_circ_km_s(self) -> Decimal:
        return _km(self.orbit.v_m_s)

    @property
    def shift_per_rev_deg(self) -> Decimal:
        return rad_to_deg(self.shift_per_rev_rad)

    @property
    def transfer_period_min(self) -> Decimal:
        return make_context().divide(self.transfer_period_s, Decimal(60))

    @property
    def a_transfer_km(self) -> Decimal:
        return _km(self.a_transfer_m)

    @property
    def v_transfer_km_s(self) -> Decimal:
        return _km(self.v_transfer_m_s)

    @property
    def dv_total_km_s(self) -> Decimal:
        return _km(self.dv_total_m_s)


def coorbital_phasing(r_m: Decimal, mu_m3_s2: Decimal, lead_angle_rad: Decimal, revolutions: int,
                      body_radius_m: Decimal | None = None) -> CoorbitalPhasing:
    """Fase coorbital: el objetivo va ``lead_angle`` por delante (negativo: por detrás)."""
    if isinstance(revolutions, bool) or not isinstance(revolutions, int) or revolutions < 1:
        raise ControlError(ControlStatus.INVALID, "N (revoluciones) debe ser un entero >= 1")
    phi = _dec(lead_angle_rad, "ángulo de adelanto")
    orbit = circular_orbit(r_m, mu_m3_s2)
    r, mu = orbit.r_m, orbit.mu_m3_s2
    ctx = make_context()
    two_pi_n = ctx.multiply(ctx.multiply(Decimal(2), decimal_pi()), Decimal(revolutions))
    if phi == 0:
        raise ControlError(ControlStatus.INVALID, "ángulo de adelanto nulo: ya están en fase")
    if ctx.abs(phi) >= two_pi_n:
        raise ControlError(ControlStatus.INVALID, "|φ| debe ser menor que 2π·N")
    t_t = ctx.divide(ctx.multiply(orbit.period_s, ctx.subtract(two_pi_n, phi)), two_pi_n)
    a_t = radius_from_period_m(t_t, mu)
    other = ctx.subtract(ctx.multiply(Decimal(2), a_t), r)
    if body_radius_m is not None and other <= _pos(body_radius_m, "radio del cuerpo"):
        raise ControlError(ControlStatus.INVALID,
                           "la elipse de fase corta el cuerpo: hacen falta más revoluciones")
    v_t = vis_viva_velocity_m_s(r, a_t, mu)
    dv = ctx.abs(ctx.subtract(orbit.v_m_s, v_t))
    direction = "lower" if t_t < orbit.period_s else "raise"
    # Segundos caminos.
    n_target = ctx.divide(ctx.multiply(Decimal(2), decimal_pi()), orbit.period_s)
    travelled = ctx.multiply(n_target, ctx.multiply(Decimal(revolutions), t_t))
    e_t = ctx.divide(ctx.abs(ctx.subtract(r, a_t)), a_t)
    h_sq = ctx.multiply(ctx.multiply(mu, a_t), ctx.subtract(Decimal(1), ctx.multiply(e_t, e_t)))
    checks = (
        compare("el objetivo recorre 2πN − φ en N·T_t", travelled, ctx.subtract(two_pi_n, phi)),
        compare("(r·v_t)² = μa(1 − e²) en el ápside de partida",
                ctx.multiply(ctx.multiply(r, v_t), ctx.multiply(r, v_t)), h_sq),
    )
    return CoorbitalPhasing(orbit, phi, revolutions, direction,
                            ctx.divide(phi, Decimal(revolutions)), t_t, a_t, v_t, other, dv,
                            ctx.multiply(Decimal(2), dv), checks)


# -- salida heliocéntrica tangente --------------------------------------------------------------

@dataclass(frozen=True)
class TangentialDeparture:
    mu_m3_s2: Decimal
    r_departure_m: Decimal
    r_target_m: Decimal
    au_m: Decimal | None
    v_planet_m_s: Decimal
    v_inf_m_s: Decimal
    v_helio_m_s: Decimal
    a_m: Decimal
    e: Decimal
    theta_arrival_rad: Decimal
    eccentric_anomaly_rad: Decimal
    mean_anomaly_rad: Decimal
    time_of_flight_s: Decimal
    hohmann: bool
    checks: tuple
    hypotheses: tuple = ("dos cuerpos heliocéntrico (cónicas acopladas)",
                         "planetas en órbitas circulares coplanarias",
                         "V∞ paralela a la velocidad heliocéntrica del planeta")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def v_planet_km_s(self) -> Decimal:
        return _km(self.v_planet_m_s)

    @property
    def v_inf_km_s(self) -> Decimal:
        return _km(self.v_inf_m_s)

    @property
    def v_helio_km_s(self) -> Decimal:
        return _km(self.v_helio_m_s)

    @property
    def a_km(self) -> Decimal:
        return _km(self.a_m)

    @property
    def a_au(self) -> Decimal:
        if self.au_m is None:
            raise ControlError(ControlStatus.INVALID, "a en AU: el enunciado no fijó la UA")
        return make_context().divide(self.a_m, self.au_m)

    @property
    def theta_arrival_deg(self) -> Decimal:
        return rad_to_deg(self.theta_arrival_rad)

    @property
    def time_of_flight_days(self) -> Decimal:
        return make_context().divide(self.time_of_flight_s, DAY_S)

    @property
    def time_of_flight_julian_years(self) -> Decimal:
        return make_context().divide(self.time_of_flight_s, JULIAN_YEAR_S)


def tangential_departure(mu_m3_s2: Decimal, r_departure_m: Decimal, r_target_m: Decimal,
                         v_inf_m_s: Decimal | None = None,
                         au_m: Decimal | None = None) -> TangentialDeparture:
    """Salida tangente hacia una órbita exterior con exceso V∞ (sin dar: el de Hohmann)."""
    mu = _pos(mu_m3_s2, "mu")
    r1, r2 = _pos(r_departure_m, "r de salida"), _pos(r_target_m, "r de llegada")
    if au_m is not None:
        _pos(au_m, "1 AU")
    if r2 <= r1:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "solo salida hacia una órbita exterior (r_llegada > r_salida)")
    ctx = make_context()
    v_planet = decimal_sqrt(ctx.divide(mu, r1))
    pi = decimal_pi()
    if v_inf_m_s is None:
        hoh = hohmann_transfer(r1, r2, mu)
        v_helio = hoh.v_transfer_1_m_s
        v_inf = ctx.subtract(v_helio, v_planet)
    else:
        hoh = None
        v_inf = _pos(v_inf_m_s, "V∞")
        v_helio = ctx.add(v_planet, v_inf)
    inv_a = ctx.subtract(ctx.divide(Decimal(2), r1), ctx.divide(ctx.multiply(v_helio, v_helio), mu))
    if inv_a <= 0:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "trayectoria parabólica o hiperbólica respecto al Sol: no soportada")
    a = ctx.divide(Decimal(1), inv_a)
    e = ctx.subtract(Decimal(1), ctx.divide(r1, a))  # salida en el perihelio
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(e, e)))
    if hoh is not None:
        theta = pi
        e_anom = pi
    else:
        if ctx.multiply(a, ctx.add(Decimal(1), e)) < r2:
            raise ControlError(ControlStatus.INVALID, "con ese V∞ el afelio no llega a la órbita destino")
        cos_t = ctx.divide(ctx.subtract(ctx.divide(p, r2), Decimal(1)), e)
        theta = acos(cos_t)
        e_anom = eccentric_from_true_rad(theta, e)
    m_anom = mean_from_eccentric_rad(e_anom, e)
    n = decimal_sqrt(ctx.divide(mu, ctx.power(a, 3)))
    tof = ctx.divide(m_anom, n)
    # Segundos caminos.
    h_dep = ctx.multiply(r1, v_helio)
    r_theta = ctx.divide(p, ctx.add(Decimal(1), ctx.multiply(e, decimal_cos(theta))))
    back_e = eccentric_from_mean_rad(ctx.multiply(n, tof), e)
    checks = [
        compare("h = r1·v (tangente) = sqrt(μa(1 − e²))", h_dep, decimal_sqrt(ctx.multiply(mu, p))),
        compare("r(θ_llegada) = r_destino", r_theta, r2),
        compare("Kepler inverso: n·t → E → θ", true_from_eccentric_rad(back_e, e), theta),
    ]
    if hoh is not None:
        checks.append(compare("tiempo de vuelo = T_H de Hohmann", tof, hoh.transfer_time_s))
        checks.extend(hoh.checks)
    return TangentialDeparture(mu, r1, r2, au_m, v_planet, v_inf, v_helio, a, e, theta, e_anom,
                               m_anom, tof, hoh is not None, tuple(checks))

