# SPDX-License-Identifier: MIT
"""AE ampliado: fuerzas reales, bajo empuje, encuentro, constelaciones, TLE y plataforma.

Capacidades nuevas (todas Decimal, sin caso oficial todavía; se validan con oráculos
numéricos independientes en los tests y NO cambian ninguna puerta de certificación):

* pila de fuerzas (dos cuerpos + J2 vectorial + arrastre con atmósfera exponencial y
  abultamiento tipo Harris-Priester simplificado + SRP canónico + tercer cuerpo puntual
  con posición dada) e integrador RK4 general;
* transferencia de bajo empuje: Edelbaum (Δv) y espiral tangencial numérica;
* movimiento relativo de Clohessy-Wiltshire y rendezvous impulsivo;
* probabilidad de colisión 2D en el plano de encuentro;
* determinación orbital batch por mínimos cuadrados desde rangos (dos cuerpos);
* filtro secuencial EKF escalar de rangos (predicción Kepler + STM por diferencias
  finitas y covarianza de Joseph), con estado inicial en ``initial_time_s``;
* constelaciones de Walker (delta/estrella) y cobertura muestreada en el epoch;
* TLE: parseo completo de columnas y propagación secular J2 (SGP4-lite declarado:
  SIN términos cortoperiódicos, SIN resonancia de período profundo y SIN arrastre
  SGP4; el Bstar se parsea pero no se aplica);
* actitud: cuaterniones (propagación exacta a ω constante), par magnético y campo
  dipolar terrestre, dimensionado de rueda de reacción;
* EPS/térmica básica y decaimiento circular numérico con atmósfera exponencial.

Las posiciones del Sol/terceros cuerpos y la atmósfera entran como datos (vectores y
parámetros del enunciado/modelo): ningún efeméride se inventa aquí.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_atan2,
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.orbital.orbit_state import j2_rates
from academic_core.domain.circuits.orbital.state_vector import propagate_state, state_from_elements
from academic_core.domain.circuits.orbital.transfers import acos as _acos

ADVANCED_ORBIT_VERSION = "ae-advanced-orbit/1"

_D = Decimal
_G0 = _D("9.80665")
_SIGMA_SB = _D("5.670374419E-8")  # Stefan-Boltzmann exacta (SI)
_MU0_OVER_4PI = _D("1E-7")  # μ0/4π; μ0 medida difiere de 4πe-7 en <1e-9 (aprox. declarada)


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser > 0")
    return v


def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser >= 0")
    return v


def _vec3(value: object, label: str) -> tuple:
    v = tuple(_dec(x, label) for x in value)
    if len(v) != 3:
        raise _fail(ControlStatus.INVALID, f"{label}: vector de 3 componentes")
    return v


def _dot(ctx, a: tuple, b: tuple) -> Decimal:
    return ctx.add(ctx.add(ctx.multiply(a[0], b[0]), ctx.multiply(a[1], b[1])),
                   ctx.multiply(a[2], b[2]))


def _cross(ctx, a: tuple, b: tuple) -> tuple:
    return (
        ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1])),
        ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2])),
        ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0])),
    )


def _norm(ctx, a: tuple) -> Decimal:
    return decimal_sqrt(_dot(ctx, a, a))


def _add(ctx, a: tuple, b: tuple) -> tuple:
    return tuple(ctx.add(a[i], b[i]) for i in range(3))


def _sub(ctx, a: tuple, b: tuple) -> tuple:
    return tuple(ctx.subtract(a[i], b[i]) for i in range(3))


def _scale(ctx, a: tuple, s: Decimal) -> tuple:
    return tuple(ctx.multiply(s, v) for v in a)


def _unit(ctx, a: tuple, label: str) -> tuple:
    n = _norm(ctx, a)
    if n == 0:
        raise _fail(ControlStatus.INVALID, f"{label}: vector nulo")
    return _scale(ctx, a, ctx.divide(1, n))


def _invert_matrix(matrix: list, ctx) -> list:
    """Gauss-Jordan Decimal con pivoteo parcial; singular -> UNSUPPORTED."""
    n = len(matrix)
    aug = [list(matrix[i]) + [_D(1) if i == j else _D(0) for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: ctx.abs(aug[r][col]))
        if aug[piv][col] == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "matriz singular (geometría degenerada)")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [ctx.divide(v, pv) for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] != 0:
                factor = aug[r][col]
                aug[r] = [ctx.subtract(v, ctx.multiply(factor, u))
                          for v, u in zip(aug[r], aug[col])]
    return [row[n:] for row in aug]


def _solve(matrix: list, rhs: list, ctx) -> list:
    inv = _invert_matrix(matrix, ctx)
    return [sum((ctx.multiply(inv[i][k], rhs[k]) for k in range(len(rhs))), _D(0))
            for i in range(len(rhs))]


# --- Pila de fuerzas ------------------------------------------------------------------------

def j2_acceleration_m_s2(r_vec: tuple, *, mu_m3_s2: object, j2: object,
                         body_radius_m: object) -> tuple:
    """Aceleración perturbadora J2 (vectorial, marco inercial con el eje z polar)."""
    r = _vec3(r_vec, "posición")
    mu, j2v, rb = _pos(mu_m3_s2, "mu"), _nonneg(j2, "J2"), _pos(body_radius_m, "radio")
    ctx = make_context()
    rn = _norm(ctx, r)
    if rn == 0:
        raise _fail(ControlStatus.INVALID, "posición nula")
    r2 = ctx.multiply(rn, rn)
    r5 = ctx.multiply(ctx.multiply(r2, r2), rn)
    coef = ctx.multiply(ctx.multiply(ctx.multiply(_D("-1.5"), j2v), mu),
                        ctx.divide(ctx.multiply(rb, rb), r5))
    z2_r2 = ctx.divide(ctx.multiply(r[2], r[2]), r2)
    fx = ctx.subtract(1, ctx.multiply(5, z2_r2))
    fz = ctx.subtract(3, ctx.multiply(5, z2_r2))
    return (ctx.multiply(coef, ctx.multiply(r[0], fx)),
            ctx.multiply(coef, ctx.multiply(r[1], fx)),
            ctx.multiply(coef, ctx.multiply(r[2], fz)))


def exponential_density_kg_m3(*, altitude_m: object, reference_altitude_m: object,
                              reference_density_kg_m3: object,
                              scale_height_m: object) -> Decimal:
    """ρ(h) = ρ_ref·exp(−(h−h_ref)/H) (modelo dado como datos)."""
    h = _dec(altitude_m, "altitud")
    href = _dec(reference_altitude_m, "altitud de referencia")
    rho0 = _nonneg(reference_density_kg_m3, "densidad de referencia")
    height = _pos(scale_height_m, "altura de escala")
    ctx = make_context()
    return ctx.multiply(rho0, ctx.exp(ctx.minus(ctx.divide(ctx.subtract(h, href), height))))


def drag_acceleration_m_s2(*, velocity_rel_atmosphere_m_s: tuple,
                           density_kg_m3: object,
                           ballistic_coefficient_kg_m2: object) -> tuple:
    """Arrastre: a = −(ρ/2B)|v_rel|·v_rel, B = m/(Cd·A) en kg/m²."""
    v = _vec3(velocity_rel_atmosphere_m_s, "velocidad relativa")
    ctx = make_context()
    rho = _nonneg(density_kg_m3, "densidad")
    bcoef = _pos(ballistic_coefficient_kg_m2, "coeficiente balístico")
    if rho == 0:
        return (_D(0), _D(0), _D(0))
    factor = ctx.minus(ctx.divide(rho, ctx.multiply(2, bcoef)))
    speed = _norm(ctx, v)
    return _scale(ctx, v, ctx.multiply(factor, speed))


def srp_acceleration_m_s2(*, sun_direction_unit: tuple, solar_pressure_1au_pa: object,
                          cr_area_to_mass_m2_kg: object,
                          heliocentric_distance_au: object = 1) -> tuple:
    """SRP de placa plana canónica: a = P·Cr·(A/m)·(−ŝ), ŝ = unitario cuerpo→Sol,
    P = P_1UA/d². La presión a 1 UA es un dato (valor de diseño típico 4.54e-6 Pa)."""
    s = _unit(make_context(), _vec3(sun_direction_unit, "dirección al Sol"), "dirección al Sol")
    ctx = make_context()
    pressure = _nonneg(solar_pressure_1au_pa, "presión solar a 1 UA")
    cr_am = _nonneg(cr_area_to_mass_m2_kg, "Cr·A/m")
    dist = _pos(heliocentric_distance_au, "distancia heliocéntrica (UA)")
    coef = ctx.divide(ctx.multiply(pressure, cr_am), ctx.multiply(dist, dist))
    return _scale(ctx, s, ctx.minus(coef))


def third_body_acceleration_m_s2(r_vec: tuple, *, body_position_m: tuple,
                                 body_mu_m3_s2: object) -> tuple:
    """Perturbación de tercer cuerpo puntual (posición respecto al cuerpo central):
    a = μ_b[(r_b−r)/|r_b−r|³ − r_b/|r_b|³] (directa menos indirecta)."""
    r = _vec3(r_vec, "posición")
    rb = _vec3(body_position_m, "posición del tercer cuerpo")
    mu_b = _nonneg(body_mu_m3_s2, "mu del tercer cuerpo")
    ctx = make_context()
    d = _sub(ctx, rb, r)
    dn, rbn = _norm(ctx, d), _norm(ctx, rb)
    if dn == 0 or rbn == 0:
        raise _fail(ControlStatus.INVALID, "tercer cuerpo sobre la nave o el cuerpo central")
    dn3 = ctx.multiply(ctx.multiply(dn, dn), dn)
    rb3 = ctx.multiply(ctx.multiply(rbn, rbn), rbn)
    return tuple(ctx.subtract(ctx.multiply(mu_b, ctx.divide(d[i], dn3)),
                               ctx.multiply(mu_b, ctx.divide(rb[i], rb3))) for i in range(3))


@dataclass(frozen=True)
class PerturbedAcceleration:
    """Modelo de aceleración componible: dos cuerpos + perturbaciones opcionales como datos.

    Convenciones: ``sun_direction_unit`` apunta del cuerpo central hacia el Sol; el
    abultamiento atmosférico (tipo Harris-Priester simplificado, amplitud constante como
    dato) se centra en la dirección subsolar; la atmósfera se mueve a
    ``atmosphere_velocity_m_s`` (0 = inerte, declarado). Los terceros cuerpos son pares
    (mu, posición fija o callable(t)->vec3) respecto al cuerpo central."""
    mu_m3_s2: Decimal
    j2: Decimal | None = None
    body_radius_m: Decimal | None = None
    ballistic_coefficient_kg_m2: Decimal | None = None
    density_reference_kg_m3: Decimal | None = None
    density_reference_altitude_m: Decimal | None = None
    density_scale_height_m: Decimal | None = None
    atmosphere_bulge_amplitude: Decimal = _D(0)
    atmosphere_velocity_m_s: tuple = (_D(0), _D(0), _D(0))
    sun_direction_unit: tuple | None = None
    solar_pressure_1au_pa: Decimal | None = None
    cr_area_to_mass_m2_kg: Decimal | None = None
    heliocentric_distance_au: Decimal = _D(1)
    third_bodies: tuple = ()

    def __post_init__(self):
        if self.j2 is not None and self.body_radius_m is None:
            raise _fail(ControlStatus.INVALID, "J2 exige body_radius_m")
        if self.ballistic_coefficient_kg_m2 is not None and (
                self.density_reference_kg_m3 is None or self.body_radius_m is None
                or self.density_scale_height_m is None):
            raise _fail(ControlStatus.INVALID,
                        "arrastre exige densidad de referencia, radio y altura de escala")
        if self.sun_direction_unit is not None and (
                self.solar_pressure_1au_pa is None or self.cr_area_to_mass_m2_kg is None):
            raise _fail(ControlStatus.INVALID, "SRP exige presión y Cr·A/m")

    def density_at(self, r_vec: tuple) -> Decimal:
        ctx = make_context()
        r = _vec3(r_vec, "posición")
        rn = _norm(ctx, r)
        alt = ctx.subtract(rn, self.body_radius_m)
        rho = exponential_density_kg_m3(
            altitude_m=alt, reference_altitude_m=self.density_reference_altitude_m,
            reference_density_kg_m3=self.density_reference_kg_m3,
            scale_height_m=self.density_scale_height_m)
        if self.atmosphere_bulge_amplitude and self.sun_direction_unit is not None:
            rhat = _scale(ctx, r, ctx.divide(1, rn))
            cos_psi = _dot(ctx, rhat, _vec3(self.sun_direction_unit, "dirección al Sol"))
            rho = ctx.multiply(rho, ctx.add(1, ctx.multiply(self.atmosphere_bulge_amplitude,
                                                            cos_psi)))
        return rho

    def __call__(self, t_s: Decimal, r_vec: tuple, v_vec: tuple) -> tuple:
        ctx = make_context()
        r = _vec3(r_vec, "posición")
        v = _vec3(v_vec, "velocidad")
        rn = _norm(ctx, r)
        if rn == 0:
            raise _fail(ControlStatus.INVALID, "posición nula")
        rn3 = ctx.multiply(ctx.multiply(rn, rn), rn)
        a = _scale(ctx, r, ctx.minus(ctx.divide(_pos(self.mu_m3_s2, "mu"), rn3)))
        if self.j2 is not None:
            a = _add(ctx, a, j2_acceleration_m_s2(
                r, mu_m3_s2=self.mu_m3_s2, j2=self.j2, body_radius_m=self.body_radius_m))
        if self.ballistic_coefficient_kg_m2 is not None:
            v_rel = _sub(ctx, v, _vec3(self.atmosphere_velocity_m_s, "atmósfera"))
            a = _add(ctx, a, drag_acceleration_m_s2(
                velocity_rel_atmosphere_m_s=v_rel, density_kg_m3=self.density_at(r),
                ballistic_coefficient_kg_m2=self.ballistic_coefficient_kg_m2))
        if self.sun_direction_unit is not None:
            a = _add(ctx, a, srp_acceleration_m_s2(
                sun_direction_unit=self.sun_direction_unit,
                solar_pressure_1au_pa=self.solar_pressure_1au_pa,
                cr_area_to_mass_m2_kg=self.cr_area_to_mass_m2_kg,
                heliocentric_distance_au=self.heliocentric_distance_au))
        for body_mu, pos in self.third_bodies:
            pos_vec = pos(t_s) if callable(pos) else pos
            a = _add(ctx, a, third_body_acceleration_m_s2(
                r, body_position_m=pos_vec, body_mu_m3_s2=body_mu))
        return a


@dataclass(frozen=True)
class Rk4Propagation:
    r_vec_m: tuple
    v_vec_m_s: tuple
    steps: int
    step_s: Decimal
    elapsed_s: Decimal


def rk4_propagate(acceleration, r0_vec: tuple, v0_vec: tuple, duration_s: object,
                  step_s: object, t0_s: object = 0) -> Rk4Propagation:
    """RK4 clásico sobre (r, v) con a(t, r, v) dado: pasos = ceil(duración/paso) con
    paso efectivo = duración/pasos. Sin adaptación: la precisión la manda el paso."""
    r = _vec3(r0_vec, "r0")
    v = _vec3(v0_vec, "v0")
    duration = _dec(duration_s, "duración")
    nominal = _pos(step_s, "paso")
    t = _dec(t0_s, "t0")
    if duration < 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0")
    if duration == 0:
        return Rk4Propagation(r, v, 0, nominal, _D(0))
    steps = _steps_for(duration, nominal)
    if steps > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos RK4 (refine el paso)")
    ctx = make_context()
    h = ctx.divide(duration, steps)

    def deriv(tt, rr, vv):
        return vv, acceleration(tt, rr, vv)

    for _ in range(steps):
        k1r, k1v = deriv(t, r, v)
        k2r, k2v = deriv(ctx.add(t, ctx.divide(h, 2)),
                         _add(ctx, r, _scale(ctx, k1r, ctx.divide(h, 2))),
                         _add(ctx, v, _scale(ctx, k1v, ctx.divide(h, 2))))
        k3r, k3v = deriv(ctx.add(t, ctx.divide(h, 2)),
                         _add(ctx, r, _scale(ctx, k2r, ctx.divide(h, 2))),
                         _add(ctx, v, _scale(ctx, k2v, ctx.divide(h, 2))))
        k4r, k4v = deriv(ctx.add(t, h),
                         _add(ctx, r, _scale(ctx, k3r, h)),
                         _add(ctx, v, _scale(ctx, k3v, h)))
        r = tuple(ctx.add(r[i], ctx.multiply(h, ctx.divide(
            ctx.add(ctx.add(k1r[i], ctx.multiply(2, k2r[i])),
                    ctx.add(ctx.multiply(2, k3r[i]), k4r[i])), 6))) for i in range(3))
        v = tuple(ctx.add(v[i], ctx.multiply(h, ctx.divide(
            ctx.add(ctx.add(k1v[i], ctx.multiply(2, k2v[i])),
                    ctx.add(ctx.multiply(2, k3v[i]), k4v[i])), 6))) for i in range(3))
        t = ctx.add(t, h)
    return Rk4Propagation(r, v, steps, h, duration)


def _steps_for(duration: Decimal, step: Decimal) -> int:
    ratio = duration / step
    n = int(ratio)
    return n if _D(n) >= ratio else n + 1


# --- Bajo empuje ----------------------------------------------------------------------------

def edelbaum_delta_v(*, r1_m: object, r2_m: object, delta_inclination_rad: object,
                     mu_m3_s2: object) -> Decimal:
    """Δv de Edelbaum entre circulares: √[v1²+v2²−2v1v2·cos((π/2)·Δi)] (aprox. óptima de
    empuje continuo; Δi en [0, π]). Coplanar recupera |v2−v1|."""
    r1, r2, mu = _pos(r1_m, "r1"), _pos(r2_m, "r2"), _pos(mu_m3_s2, "mu")
    di = _dec(delta_inclination_rad, "Δi")
    ctx = make_context()
    if di < 0 or di > decimal_pi():
        raise _fail(ControlStatus.INVALID, "Δi en [0, π]")
    v1 = decimal_sqrt(ctx.divide(mu, r1))
    v2 = decimal_sqrt(ctx.divide(mu, r2))
    arg = ctx.multiply(ctx.divide(decimal_pi(), 2), di)
    inside = ctx.subtract(ctx.add(ctx.multiply(v1, v1), ctx.multiply(v2, v2)),
                          ctx.multiply(ctx.multiply(2, ctx.multiply(v1, v2)),
                                       decimal_cos(arg)))
    return decimal_sqrt(inside)


def low_thrust_propellant_fraction(*, delta_v_m_s: object, isp_s: object) -> Decimal:
    """Fracción de propelente 1 − exp(−Δv/(Isp·g0)) (masa constante en la espiral no se
    modela durante el empuje; la fracción es el coste contable)."""
    dv, isp = _nonneg(delta_v_m_s, "Δv"), _pos(isp_s, "Isp")
    ctx = make_context()
    return ctx.subtract(1, ctx.exp(ctx.minus(ctx.divide(dv, ctx.multiply(isp, _G0)))))


@dataclass(frozen=True)
class LowThrustSpiral:
    transfer_time_s: Decimal
    delta_v_m_s: Decimal
    final_radius_m: Decimal
    steps: int


def low_thrust_spiral(*, r1_m: object, r2_m: object, mu_m3_s2: object,
                      thrust_n: object, mass_kg: object, step_s: object,
                      max_duration_s: object) -> LowThrustSpiral:
    """Espiral coplanar de empuje tangencial constante (empuje/masa constantes, ley de
    guiado tangencial pura) hasta cruzar r2; RK4 con el paso dado. Δv = a_t·t."""
    r1, r2, mu = _pos(r1_m, "r1"), _pos(r2_m, "r2"), _pos(mu_m3_s2, "mu")
    thrust, mass = _pos(thrust_n, "empuje"), _pos(mass_kg, "masa")
    h = _pos(step_s, "paso")
    max_t = _pos(max_duration_s, "duración máxima")
    ctx = make_context()
    at = ctx.divide(thrust, mass)
    sign = _D(1) if r2 >= r1 else _D(-1)
    # Estado circular inicial en el eje x, velocidad +y.
    r = (r1, _D(0), _D(0))
    v = (_D(0), decimal_sqrt(ctx.divide(mu, r1)), _D(0))

    def accel(rr, vv):
        rn = _norm(ctx, rr)
        rn3 = ctx.multiply(ctx.multiply(rn, rn), rn)
        a = _scale(ctx, rr, ctx.minus(ctx.divide(mu, rn3)))
        rhat = _scale(ctx, rr, ctx.divide(1, rn))
        tang = _sub(ctx, vv, _scale(ctx, rhat, _dot(ctx, vv, rhat)))
        tn = _norm(ctx, tang)
        if tn == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "dirección tangencial indefinida")
        return _add(ctx, a, _scale(ctx, tang, ctx.divide(ctx.multiply(sign, at), tn)))

    t = _D(0)
    steps = 0
    prev_err = ctx.subtract(r1, r2)
    while ctx.abs(t) < max_t:
        # Un paso RK4.
        k1r, k1v = v, accel(r, v)
        k2r = _add(ctx, v, _scale(ctx, k1v, ctx.divide(h, 2)))
        k2v = accel(_add(ctx, r, _scale(ctx, k1r, ctx.divide(h, 2))),
                    _add(ctx, v, _scale(ctx, k1v, ctx.divide(h, 2))))
        k3r = _add(ctx, v, _scale(ctx, k2v, ctx.divide(h, 2)))
        k3v = accel(_add(ctx, r, _scale(ctx, k2r, ctx.divide(h, 2))),
                    _add(ctx, v, _scale(ctx, k2v, ctx.divide(h, 2))))
        k4r = _add(ctx, v, _scale(ctx, k3v, h))
        k4v = accel(_add(ctx, r, _scale(ctx, k3r, h)), _add(ctx, v, _scale(ctx, k3v, h)))
        r = tuple(ctx.add(r[i], ctx.multiply(h, ctx.divide(
            ctx.add(ctx.add(k1r[i], ctx.multiply(2, k2r[i])),
                    ctx.add(ctx.multiply(2, k3r[i]), k4r[i])), 6))) for i in range(3))
        v = tuple(ctx.add(v[i], ctx.multiply(h, ctx.divide(
            ctx.add(ctx.add(k1v[i], ctx.multiply(2, k2v[i])),
                    ctx.add(ctx.multiply(2, k3v[i]), k4v[i])), 6))) for i in range(3))
        t = ctx.add(t, h)
        steps += 1
        if steps > 2_000_000:
            raise _fail(ControlStatus.UNSUPPORTED, "espiral sin completar (pasos)")
        err = ctx.subtract(_norm(ctx, r), r2)
        if (prev_err < 0 and err >= 0) or (prev_err > 0 and err <= 0) or err == 0:
            if steps > 1:
                break
        prev_err = err
    else:
        raise _fail(ControlStatus.UNSUPPORTED, "espiral sin alcanzar r2 en la duración máxima")
    return LowThrustSpiral(t, ctx.multiply(at, t), _norm(ctx, r), steps)


# --- Movimiento relativo (Clohessy-Wiltshire) ----------------------------------------------

def _cw_blocks(mean_motion: Decimal, dt: Decimal, ctx) -> tuple:
    n = mean_motion
    theta = ctx.multiply(n, dt)
    c, s = decimal_cos(theta), decimal_sin(theta)
    phi_rr = [(ctx.subtract(4, ctx.multiply(3, c)), _D(0), _D(0)),
              (ctx.multiply(6, ctx.subtract(s, theta)), _D(1), _D(0)),
              (_D(0), _D(0), c)]
    phi_rv = [(ctx.divide(s, n), ctx.divide(ctx.multiply(2, ctx.subtract(1, c)), n), _D(0)),
              (ctx.divide(ctx.multiply(2, ctx.subtract(c, 1)), n),
               ctx.divide(ctx.subtract(ctx.multiply(4, s), ctx.multiply(3, theta)), n), _D(0)),
              (_D(0), _D(0), ctx.divide(s, n))]
    phi_vr = [(ctx.multiply(ctx.multiply(3, n), s), _D(0), _D(0)),
              (ctx.multiply(ctx.multiply(6, n), ctx.subtract(c, 1)), _D(0), _D(0)),
              (_D(0), _D(0), ctx.minus(ctx.multiply(n, s)))]
    phi_vv = [(c, ctx.multiply(2, s), _D(0)),
              (ctx.multiply(-2, s), ctx.subtract(ctx.multiply(4, c), 3), _D(0)),
              (_D(0), _D(0), c)]
    return phi_rr, phi_rv, phi_vr, phi_vv


def clohessy_wiltshire_state(rel_r0_m: tuple, rel_v0_m_s: tuple, *, dt_s: object,
                             mean_motion_rad_s: object) -> tuple:
    """Estado relativo CW tras dt (marco LVLH: x radial, y a lo largo, z cruzado; órbita
    de referencia circular). Devuelve (r, v). Linealizado: válido cerca de la referencia."""
    r0 = _vec3(rel_r0_m, "r0 relativo")
    v0 = _vec3(rel_v0_m_s, "v0 relativo")
    dt = _dec(dt_s, "dt")
    n = _pos(mean_motion_rad_s, "movimiento medio")
    ctx = make_context()
    phi_rr, phi_rv, phi_vr, phi_vv = _cw_blocks(n, dt, ctx)

    def apply(block_a, block_b):
        return tuple(ctx.add(sum((ctx.multiply(block_a[i][k], r0[k]) for k in range(3)), _D(0)),
                             sum((ctx.multiply(block_b[i][k], v0[k]) for k in range(3)), _D(0)))
                     for i in range(3))

    return apply(phi_rr, phi_rv), apply(phi_vr, phi_vv)


@dataclass(frozen=True)
class CwRendezvous:
    dv1_m_s: Decimal
    dv2_m_s: Decimal
    total_dv_m_s: Decimal
    required_initial_velocity_m_s: tuple
    predicted_final_velocity_m_s: tuple


def cw_rendezvous(rel_r0_m: tuple, rel_v0_m_s: tuple, rel_rf_m: tuple,
                  rel_vf_m: tuple, *, dt_s: object,
                  mean_motion_rad_s: object) -> CwRendezvous:
    """Dos impulsos CW: v0 necesaria para llegar a rf en dt (Φrv⁻¹) y Δv de llegada contra
    vf pedida. Φrv singular (p. ej. dt = período completo) -> UNSUPPORTED."""
    r0 = _vec3(rel_r0_m, "r0")
    v0 = _vec3(rel_v0_m_s, "v0")
    rf = _vec3(rel_rf_m, "rf")
    vf = _vec3(rel_vf_m, "vf")
    dt = _pos(dt_s, "dt")
    n = _pos(mean_motion_rad_s, "movimiento medio")
    ctx = make_context()
    phi_rr, phi_rv, phi_vr, phi_vv = _cw_blocks(n, dt, ctx)
    rhs = [ctx.subtract(rf[i], sum((ctx.multiply(phi_rr[i][k], r0[k]) for k in range(3)), _D(0)))
           for i in range(3)]
    v0_req = _solve([list(row) for row in phi_rv], rhs, ctx)
    vf_pred = tuple(ctx.add(sum((ctx.multiply(phi_vr[i][k], r0[k]) for k in range(3)), _D(0)),
                            sum((ctx.multiply(phi_vv[i][k], v0_req[k]) for k in range(3)), _D(0)))
                    for i in range(3))
    dv1 = _norm(ctx, _sub(ctx, tuple(v0_req), v0))
    dv2 = _norm(ctx, _sub(ctx, vf, vf_pred))
    return CwRendezvous(dv1, dv2, ctx.add(dv1, dv2), tuple(v0_req), vf_pred)


# --- Probabilidad de colisión (plano de encuentro) -----------------------------------------

@dataclass(frozen=True)
class CollisionProbability:
    probability: Decimal
    miss_distance_m: Decimal
    encounter_covariance_m2: tuple
    method: str = "integral gaussiana 2D sobre el disco de radio duro (polar Simpson/trapecio)"


def _mat3(value: object, label: str) -> tuple:
    rows = tuple(tuple(_dec(v, label) for v in row) for row in value)
    if len(rows) != 3 or any(len(r) != 3 for r in rows):
        raise _fail(ControlStatus.INVALID, f"{label}: matriz 3x3")
    return rows


def collision_probability(*, relative_position_m: tuple, relative_velocity_m_s: tuple,
                          covariance_primary_m2: tuple,
                          covariance_secondary_m2: tuple,
                          hard_body_radius_m: object) -> CollisionProbability:
    """Pc en el plano de encuentro (Foster): integral de la gaussiana 2D (media = vector
    de máximo acercamiento proyectado, covarianza = suma proyectada) sobre el disco de
    radio duro combinado. Integración polar: Simpson en ρ (24 paneles) × trapecio en θ
    (180 puntos, periódica). Covarianzas 3x3 y velocidad relativa como datos."""
    rel_r = _vec3(relative_position_m, "posición relativa")
    rel_v = _vec3(relative_velocity_m_s, "velocidad relativa")
    rhb = _pos(hard_body_radius_m, "radio duro combinado")
    c1, c2 = _mat3(covariance_primary_m2, "covarianza primaria"), \
        _mat3(covariance_secondary_m2, "covarianza secundaria")
    ctx = make_context()
    vhat = _unit(ctx, rel_v, "velocidad relativa")
    seed = (_D(1), _D(0), _D(0)) if ctx.abs(vhat[0]) < _D("0.9") else (_D(0), _D(1), _D(0))
    e1 = _unit(ctx, _sub(ctx, seed, _scale(ctx, vhat, _dot(ctx, seed, vhat))), "base e1")
    e2 = _cross(ctx, vhat, e1)
    b = (_dot(ctx, rel_r, e1), _dot(ctx, rel_r, e2))
    miss = decimal_sqrt(ctx.add(ctx.multiply(b[0], b[0]), ctx.multiply(b[1], b[1])))

    # Suma 3x3 y proyección P·Σ·Pᵀ con P de filas e1, e2.
    total3 = [[ctx.add(c1[i][j], c2[i][j]) for j in range(3)] for i in range(3)]
    basis = (e1, e2)
    cov2 = [[_D(0)] * 2 for _ in range(2)]
    for a in range(2):
        for bb in range(2):
            acc = _D(0)
            for i in range(3):
                for j in range(3):
                    acc = ctx.add(acc, ctx.multiply(ctx.multiply(basis[a][i], basis[bb][j]),
                                                    total3[i][j]))
            cov2[a][bb] = acc
    det = ctx.subtract(ctx.multiply(cov2[0][0], cov2[1][1]),
                       ctx.multiply(cov2[0][1], cov2[1][0]))
    if det <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "covarianza del encuentro no definida positiva")
    inv = [[ctx.divide(cov2[1][1], det), ctx.minus(ctx.divide(cov2[0][1], det))],
           [ctx.minus(ctx.divide(cov2[1][0], det)), ctx.divide(cov2[0][0], det)]]
    norm_const = ctx.divide(1, ctx.multiply(ctx.multiply(2, decimal_pi()), decimal_sqrt(det)))
    n_rho, n_theta = 24, 180
    h_rho = ctx.divide(rhb, n_rho)
    h_theta = ctx.divide(ctx.multiply(2, decimal_pi()), n_theta)
    total = _D(0)
    for it in range(n_theta):
        theta = ctx.multiply(h_theta, it)
        ct, st = decimal_cos(theta), decimal_sin(theta)
        inner = _D(0)
        for ir in range(n_rho + 1):
            rho = ctx.multiply(h_rho, ir)
            x = ctx.multiply(rho, ct)
            y = ctx.multiply(rho, st)
            dx = ctx.subtract(x, b[0])
            dy = ctx.subtract(y, b[1])
            quad = ctx.add(ctx.add(ctx.multiply(ctx.multiply(inv[0][0], dx), dx),
                                   ctx.multiply(ctx.multiply(
                                       ctx.add(inv[0][1], inv[1][0]), dx), dy)),
                           ctx.multiply(ctx.multiply(inv[1][1], dy), dy))
            dens = ctx.multiply(norm_const, ctx.exp(ctx.minus(ctx.divide(quad, 2))))
            w = 1 if ir in (0, n_rho) else (4 if ir % 2 else 2)
            inner = ctx.add(inner, ctx.multiply(w, ctx.multiply(dens, rho)))
        total = ctx.add(total, inner)
    prob = ctx.multiply(ctx.multiply(total, ctx.divide(h_rho, 3)), h_theta)
    return CollisionProbability(prob, miss, tuple(tuple(row) for row in cov2))


# --- Determinación orbital batch (rangos, dos cuerpos) --------------------------------------

@dataclass(frozen=True)
class OrbitDetermination:
    r_vec_m: tuple
    v_vec_m_s: tuple
    covariance: tuple
    rms_residual_m: Decimal
    iterations: int
    variance_estimate_m2: Decimal


def batch_orbit_determination(*, station_positions_m: tuple, measurement_times_s: tuple,
                              measured_ranges_m: tuple, initial_r_m: tuple,
                              initial_v_m_s: tuple, mu_m3_s2: object,
                              max_iterations: int = 20) -> OrbitDetermination:
    """Batch Gauss-Newton sobre el estado inicial (epoch t=0) desde rangos a estaciones
    fijas en el marco inercial (limitación declarada: sin rotación terrestre). Propaga
    dos cuerpos (Kepler universal) y jacobiano por diferencias finitas hacia adelante.
    La varianza se estima de los residuos si hay grados de libertad; si m=6, unitaria."""
    mu = _pos(mu_m3_s2, "mu")
    stations = [_vec3(s, "estación") for s in station_positions_m]
    times = [_dec(t, "tiempo de medida") for t in measurement_times_s]
    ranges = [_pos(r, "rango medido") for r in measured_ranges_m]
    if not (len(stations) == len(times) == len(ranges)):
        raise _fail(ControlStatus.INVALID, "una estación y un rango por medida")
    if len(times) < 6:
        raise _fail(ControlStatus.INVALID, "hacen falta ≥ 6 medidas para 6 incógnitas")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero ≥ 1")
    ctx = make_context()
    state = list(_vec3(initial_r_m, "r inicial")) + list(_vec3(initial_v_m_s, "v inicial"))
    steps_fd = [_D("0.5"), _D("0.5"), _D("0.5"),
                _D("0.0005"), _D("0.0005"), _D("0.0005")]

    def ranges_of(st):
        out = []
        for s, t in zip(stations, times):
            prop = propagate_state(tuple(st[:3]), tuple(st[3:]), t, mu)
            r_t = _vec3(prop.r_vec, "r(t)")
            out.append(_norm(ctx, _sub(ctx, r_t, s)))
        return out

    base_ranges = ranges_of(state)
    iterations = 0
    converged = False
    for it in range(1, max_iterations + 1):
        iterations = it
        res = [ctx.subtract(base_ranges[i], ranges[i]) for i in range(len(times))]
        jac = [[_D(0)] * 6 for _ in range(len(times))]
        for k in range(6):
            perturbed = list(state)
            perturbed[k] = ctx.add(perturbed[k], steps_fd[k])
            pr = ranges_of(perturbed)
            for i in range(len(times)):
                jac[i][k] = ctx.divide(ctx.subtract(pr[i], base_ranges[i]), steps_fd[k])
        ata = [[sum((ctx.multiply(jac[i][a], jac[i][bb]) for i in range(len(times))), _D(0))
                for bb in range(6)] for a in range(6)]
        atg = [sum((ctx.multiply(jac[i][a], res[i]) for i in range(len(times))), _D(0))
               for a in range(6)]
        delta = _solve([list(row) for row in ata], [ctx.minus(v) for v in atg], ctx)
        state = [ctx.add(state[i], delta[i]) for i in range(6)]
        base_ranges = ranges_of(state)
        if max(ctx.abs(v) for v in delta[:3]) < _D("1E-7") and \
                max(ctx.abs(v) for v in delta[3:]) < _D("1E-10"):
            converged = True
            break
    if not converged:
        raise _fail(ControlStatus.UNSUPPORTED, "batch OD sin convergencia")
    res = [ctx.subtract(base_ranges[i], ranges[i]) for i in range(len(times))]
    rss = sum((ctx.multiply(v, v) for v in res), _D(0))
    rms = decimal_sqrt(ctx.divide(rss, len(times)))
    jac = [[_D(0)] * 6 for _ in range(len(times))]
    for k in range(6):
        perturbed = list(state)
        perturbed[k] = ctx.add(perturbed[k], steps_fd[k])
        pr = ranges_of(perturbed)
        for i in range(len(times)):
            jac[i][k] = ctx.divide(ctx.subtract(pr[i], base_ranges[i]), steps_fd[k])
    ata = [[sum((ctx.multiply(jac[i][a], jac[i][bb]) for i in range(len(times))), _D(0))
            for bb in range(6)] for a in range(6)]
    cov_unit = _invert_matrix([list(row) for row in ata], ctx)
    dof = len(times) - 6
    variance = ctx.divide(rss, dof) if dof > 0 else _D(1)
    cov = tuple(tuple(ctx.multiply(variance, v) for v in row) for row in cov_unit)
    return OrbitDetermination(tuple(state[:3]), tuple(state[3:]), cov, rms,
                              iterations, variance)


# --- Constelaciones de Walker ----------------------------------------------------------------

@dataclass(frozen=True)
class WalkerSatellite:
    index: int
    plane: int
    slot_in_plane: int
    a_m: Decimal
    inclination_rad: Decimal
    raan_rad: Decimal
    mean_anomaly_rad: Decimal


def walker_constellation(*, total_satellites: int, num_planes: int, altitude_m: object,
                         inclination_rad: object, pattern: str, phasing: int,
                         body_radius_m: object) -> tuple:
    """Constelación de Walker T/P/S (T total, P planos, S por plano = T/P, F = phasing):
    ΔΩ = 2π/P (delta) o π/P (estrella, planos sobre 180°); M0(p,s) = 2πs/S + F·2πp/T.
    Circular a la altitud dada. Devuelve los elementos por satélite."""
    for label, val in (("total", total_satellites), ("planos", num_planes),
                       ("phasing", phasing)):
        if isinstance(val, bool) or not isinstance(val, int):
            raise _fail(ControlStatus.INVALID, f"{label}: entero")
    if pattern not in ("delta", "star"):
        raise _fail(ControlStatus.INVALID, "pattern: 'delta' o 'star'")
    if num_planes < 1 or total_satellites < num_planes or total_satellites % num_planes:
        raise _fail(ControlStatus.INVALID, "T debe ser múltiplo de P y ≥ P")
    if not (0 <= phasing < num_planes):
        raise _fail(ControlStatus.INVALID, "F en [0, P)")
    alt = _pos(altitude_m, "altitud")
    rb = _pos(body_radius_m, "radio del cuerpo")
    inc = _dec(inclination_rad, "inclinación")
    ctx = make_context()
    if inc < 0 or inc > decimal_pi():
        raise _fail(ControlStatus.INVALID, "inclinación en [0, π]")
    per_plane = total_satellites // num_planes
    a = ctx.add(rb, alt)
    span = decimal_pi() if pattern == "star" else ctx.multiply(2, decimal_pi())
    draan = ctx.divide(span, num_planes)
    sats = []
    idx = 0
    for p in range(num_planes):
        for s in range(per_plane):
            m0 = ctx.add(ctx.divide(ctx.multiply(ctx.multiply(2, decimal_pi()), s), per_plane),
                         ctx.divide(ctx.multiply(ctx.multiply(
                             ctx.multiply(2, decimal_pi()), phasing), p), total_satellites))
            sats.append(WalkerSatellite(idx, p, s, a, inc, ctx.multiply(draan, p),
                                        ctx.remainder(m0, ctx.multiply(2, decimal_pi()))))
            idx += 1
    return tuple(sats)


def walker_satellite_position_m(sat: WalkerSatellite) -> tuple:
    """Posición ECI de un satélite Walker circular en el epoch (M = M0, selección ω=0)."""
    ctx = make_context()
    r = sat.a_m
    u = sat.mean_anomaly_rad
    co, so = decimal_cos(sat.raan_rad), decimal_sin(sat.raan_rad)
    ci, si = decimal_cos(sat.inclination_rad), decimal_sin(sat.inclination_rad)
    cu, su = decimal_cos(u), decimal_sin(u)
    return (
        ctx.multiply(r, ctx.subtract(ctx.multiply(co, cu),
                                     ctx.multiply(ctx.multiply(so, su), ci))),
        ctx.multiply(r, ctx.add(ctx.multiply(so, cu),
                                ctx.multiply(ctx.multiply(co, su), ci))),
        ctx.multiply(r, ctx.multiply(su, si)),
    )


def walker_coverage_fraction(satellites: tuple, *, altitude_m: object,
                             body_radius_m: object, min_elevation_rad: object,
                             latitude_step_deg: object = 5,
                             longitude_step_deg: object = 5) -> Decimal:
    """Fracción muestreada de la esfera cubierta en el epoch (instantánea): rejilla
    lat/lon inercial con el paso dado; un punto está cubierto si algún satélite está a
    ángulo central ≤ λmax (de ``ground.coverage`` para la elevación mínima)."""
    from academic_core.domain.circuits.orbital.ground import coverage as _coverage
    alt = _pos(altitude_m, "altitud")
    rb = _pos(body_radius_m, "radio")
    elev = _dec(min_elevation_rad, "elevación mínima")
    lat_step = _pos(latitude_step_deg, "paso de latitud")
    lon_step = _pos(longitude_step_deg, "paso de longitud")
    ctx = make_context()
    lam_max = _coverage(alt, elev, rb).central_angle_rad
    cos_lam = decimal_cos(lam_max)
    sat_units = []
    for sat in satellites:
        pos = walker_satellite_position_m(sat)
        sat_units.append(_unit(ctx, pos, "satélite"))
    deg = ctx.divide(decimal_pi(), 180)
    n_lat = int(ctx.divide(_D(160), lat_step)) + 1
    n_lon = int(ctx.divide(_D(360), lon_step))
    covered = total = 0
    for ilat in range(n_lat):
        lat_deg = ctx.add(_D(-80), ctx.multiply(_D(ilat), lat_step))
        if lat_deg > 80:
            break
        lat = ctx.multiply(lat_deg, deg)
        clat, slat = decimal_cos(lat), decimal_sin(lat)
        for ilon in range(n_lon):
            lon = ctx.multiply(ctx.multiply(_D(ilon), lon_step), deg)
            point = (ctx.multiply(clat, decimal_cos(lon)),
                     ctx.multiply(clat, decimal_sin(lon)), slat)
            total += 1
            if any(_dot(ctx, point, s) >= cos_lam for s in sat_units):
                covered += 1
    if total == 0:
        raise _fail(ControlStatus.INVALID, "rejilla vacía")
    return ctx.divide(_D(covered), total)


# --- TLE / secular (SGP4-lite declarado) ----------------------------------------------------

@dataclass(frozen=True)
class TleElements:
    epoch_julian_date: Decimal
    epoch_year: int
    mean_motion_rev_day: Decimal
    eccentricity: Decimal
    inclination_rad: Decimal
    raan_rad: Decimal
    arg_perigee_rad: Decimal
    mean_anomaly_rad: Decimal
    bstar_1_per_earth_radius: Decimal


def _jdn(year: int, month: int, day: int) -> int:
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    return day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def _parse_bstar(field: str) -> Decimal:
    f = field.strip()
    if not f:
        return _D(0)
    exp_marker = len(f) - 2
    mantissa_digits = f[:exp_marker].replace(".", "").replace("+", "").replace("-", "")
    sign = _D(-1) if f.startswith("-") else _D(1)
    exponent = int(f[exp_marker:exp_marker + 2])
    ctx = make_context()
    return ctx.multiply(sign, ctx.multiply(
        _D(int(mantissa_digits)) / _D(100000), ctx.power(_D(10), exponent)))


def parse_tle(line1: str, line2: str) -> TleElements:
    """Parseo TLE por columnas estándar (epoch, movimiento medio, e, i, Ω, ω, M, Bstar).
    Bstar: notación implícita ±0.ddddd×10^±e. Año de 2 dígitos: 57–99 → 19xx, 00–56 → 20xx."""
    if len(line1) < 61 or len(line2) < 63:
        raise _fail(ControlStatus.INVALID, "líneas TLE demasiado cortas")
    ctx = make_context()
    deg2rad = ctx.divide(decimal_pi(), 180)
    year2 = int(line1[18:20])
    year = 1900 + year2 if year2 >= 57 else 2000 + year2
    doy = _D(line1[20:32].strip())
    epoch_jd = _D(_jdn(year, 1, 1)) - _D("0.5") + (doy - 1)
    ecc = _D("0." + line2[26:33].strip())
    return TleElements(
        epoch_julian_date=epoch_jd,
        epoch_year=year,
        mean_motion_rev_day=_D(line2[52:63].strip()),
        eccentricity=ecc,
        inclination_rad=ctx.multiply(_D(line2[8:16].strip()), deg2rad),
        raan_rad=ctx.multiply(_D(line2[17:25].strip()), deg2rad),
        arg_perigee_rad=ctx.multiply(_D(line2[34:42].strip()), deg2rad),
        mean_anomaly_rad=ctx.multiply(_D(line2[43:51].strip()), deg2rad),
        bstar_1_per_earth_radius=_parse_bstar(line1[53:61]),
    )


@dataclass(frozen=True)
class SecularElements:
    """Elementos tras propagación secular J2 (SGP4-lite): a de Kepler del movimiento
    medio del TLE, Ω/ω por tasas seculares de primer orden (``j2_rates``), M a ritmo
    kepleriano. Sin cortoperiódicos, sin arrastre (Bstar no aplicado), sin resonancia."""
    a_m: Decimal
    eccentricity: Decimal
    inclination_rad: Decimal
    raan_rad: Decimal
    arg_perigee_rad: Decimal
    mean_anomaly_rad: Decimal


def _cbrt(x: Decimal) -> Decimal:
    """Raíz cúbica real: potencia fraccionaria Decimal + Newton sobre |x| (12 pasos)."""
    ctx = make_context()
    if x == 0:
        return _D(0)
    ax = ctx.abs(x)
    y = ctx.power(ax, _D("0.3333333333333333333333333333333333333333333333333333"))
    for _ in range(12):
        y = ctx.divide(ctx.add(ctx.multiply(2, y), ctx.divide(ax, ctx.multiply(y, y))), 3)
    return y if x > 0 else ctx.minus(y)


def tle_secular_propagate(tle: TleElements, *, dt_s: object, mu_m3_s2: object,
                          j2: object, body_radius_m: object) -> SecularElements:
    """Secular J2 sobre los elementos medios del TLE (ver ``SecularElements``)."""
    dt = _dec(dt_s, "dt")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    n_rev_day = _pos(tle.mean_motion_rev_day, "movimiento medio")
    n = ctx.divide(ctx.multiply(ctx.multiply(2, decimal_pi()), n_rev_day), 86400)
    a = _cbrt(ctx.divide(mu, ctx.multiply(n, n)))
    rates = j2_rates(a, tle.eccentricity, tle.inclination_rad, mu,
                     _pos(body_radius_m, "radio"), _pos(j2, "J2"))
    deg2rad = ctx.divide(decimal_pi(), 180)
    days = ctx.divide(dt, 86400)
    two_pi = ctx.multiply(2, decimal_pi())

    def wrap(x: Decimal) -> Decimal:
        y = ctx.remainder(x, two_pi)
        return ctx.add(y, two_pi) if y < 0 else y

    raan = wrap(ctx.add(tle.raan_rad, ctx.multiply(
        ctx.multiply(rates.raan_rate_deg_day, deg2rad), days)))
    argp = wrap(ctx.add(tle.arg_perigee_rad, ctx.multiply(
        ctx.multiply(rates.perigee_rate_deg_day, deg2rad), days)))
    mean_anom = wrap(ctx.add(tle.mean_anomaly_rad, ctx.multiply(n, dt)))
    return SecularElements(a, tle.eccentricity, tle.inclination_rad, raan, argp, mean_anom)


# --- Actitud: cuaterniones, campo dipolar, rueda de reacción --------------------------------

def _q_norm(ctx, q: tuple) -> Decimal:
    return decimal_sqrt(sum((ctx.multiply(v, v) for v in q), _D(0)))


def _q_mul(ctx, a: tuple, b: tuple) -> tuple:
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        ctx.subtract(ctx.subtract(ctx.multiply(aw, bw), ctx.multiply(ax, bx)),
                     ctx.add(ctx.multiply(ay, by), ctx.multiply(az, bz))),
        ctx.add(ctx.add(ctx.multiply(aw, bx), ctx.multiply(ax, bw)),
                ctx.subtract(ctx.multiply(ay, bz), ctx.multiply(az, by))),
        ctx.add(ctx.add(ctx.multiply(aw, by), ctx.multiply(ay, bw)),
                ctx.subtract(ctx.multiply(az, bx), ctx.multiply(ax, bz))),
        ctx.add(ctx.add(ctx.multiply(aw, bz), ctx.multiply(az, bw)),
                ctx.subtract(ctx.multiply(ax, by), ctx.multiply(ay, bx))),
    )


def quaternion_propagate_constant_omega(q0_wxyz: tuple, omega_body_rad_s: tuple,
                                        dt_s: object) -> tuple:
    """q(t) = q0 ⊗ exp(ω·dt/2) para ω constante en el cuerpo (marco ω×q a la derecha:
    incremento en cuerpo). q se normaliza a la entrada (declarado). Devuelve (w,x,y,z)."""
    q = tuple(_dec(v, "cuaternión") for v in q0_wxyz)
    if len(q) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión (w,x,y,z)")
    omega = _vec3(omega_body_rad_s, "velocidad angular del cuerpo")
    dt = _dec(dt_s, "dt")
    ctx = make_context()
    qn = _q_norm(ctx, q)
    if qn == 0:
        raise _fail(ControlStatus.INVALID, "cuaternión nulo")
    q = tuple(ctx.divide(v, qn) for v in q)
    wn = _norm(ctx, omega)
    half = ctx.divide(ctx.multiply(wn, dt), 2)
    c = decimal_cos(half)
    if wn == 0:
        dq = (_D(1), _D(0), _D(0), _D(0))
    else:
        s = ctx.divide(decimal_sin(half), wn)
        dq = (c, ctx.multiply(s, omega[0]), ctx.multiply(s, omega[1]),
              ctx.multiply(s, omega[2]))
    out = _q_mul(ctx, q, dq)
    on = _q_norm(ctx, out)
    return tuple(ctx.divide(v, on) for v in out)


def quaternion_rotate_vector(q_wxyz: tuple, vec: tuple) -> tuple:
    """Rota vec por el cuaternión unitario q: v' = q v q⁻¹ (componente vectorial)."""
    ctx = make_context()
    q = tuple(_dec(v, "cuaternión") for v in q_wxyz)
    if len(q) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión (w,x,y,z)")
    qn = _q_norm(ctx, q)
    if qn == 0:
        raise _fail(ControlStatus.INVALID, "cuaternión nulo")
    q = tuple(ctx.divide(v, qn) for v in q)
    conj = (q[0], ctx.minus(q[1]), ctx.minus(q[2]), ctx.minus(q[3]))
    vq = _q_mul(ctx, q, (_D(0),) + _vec3(vec, "vector"))
    out = _q_mul(ctx, vq, conj)
    return out[1:]


def earth_dipole_field_tesla(r_vec_m: tuple, dipole_moment_a_m2: tuple) -> tuple:
    """Campo dipolar terrestre B = (μ0/4π r³)[3r̂(r̂·m) − m], m vector dado (A·m²)."""
    r = _vec3(r_vec_m, "posición")
    m = _vec3(dipole_moment_a_m2, "momento dipolar")
    ctx = make_context()
    rn = _norm(ctx, r)
    if rn == 0:
        raise _fail(ControlStatus.INVALID, "posición nula")
    rhat = _scale(ctx, r, ctx.divide(1, rn))
    rm = _dot(ctx, rhat, m)
    field = _sub(ctx, _scale(ctx, rhat, ctx.multiply(3, rm)), m)
    coef = ctx.divide(_MU0_OVER_4PI, ctx.multiply(ctx.multiply(rn, rn), rn))
    return _scale(ctx, field, coef)


def magnetic_torque_n_m(dipole_moment_a_m2: tuple, field_tesla: tuple) -> tuple:
    """Par magnético τ = m × B (N·m)."""
    ctx = make_context()
    return _cross(ctx, _vec3(dipole_moment_a_m2, "momento"), _vec3(field_tesla, "campo"))


@dataclass(frozen=True)
class ReactionWheelSizing:
    stored_momentum_n_m_s: Decimal
    required_wheel_speed_rad_s: Decimal


def reaction_wheel_sizing(*, disturbance_torque_n_m: object, accumulation_time_s: object,
                          wheel_inertia_kg_m2: object) -> ReactionWheelSizing:
    """Rueda para acumular el momento de un par de perturbación constante durante un
    tiempo: h = τ·t; velocidad mínima ω = h/I de la rueda dada."""
    tau = _nonneg(disturbance_torque_n_m, "par de perturbación")
    t = _nonneg(accumulation_time_s, "tiempo de acumulación")
    inertia = _pos(wheel_inertia_kg_m2, "inercia de la rueda")
    ctx = make_context()
    h = ctx.multiply(tau, t)
    return ReactionWheelSizing(h, ctx.divide(h, inertia))


# --- EPS y térmica básicas -------------------------------------------------------------------

def battery_capacity_ah(*, load_w: object, eclipse_duration_s: object,
                        depth_of_discharge: object, discharge_efficiency: object,
                        bus_voltage_v: object) -> Decimal:
    """Capacidad de batería (Ah) para sostener la carga en eclipse: P·t/(DoD·η·V·3600)."""
    power = _nonneg(load_w, "carga")
    t = _nonneg(eclipse_duration_s, "duración del eclipse")
    dod = _dec(depth_of_discharge, "profundidad de descarga")
    eff = _dec(discharge_efficiency, "eficiencia de descarga")
    volts = _pos(bus_voltage_v, "tensión del bus")
    if not (0 < dod <= 1) or not (0 < eff <= 1):
        raise _fail(ControlStatus.INVALID, "DoD y eficiencia en (0, 1]")
    ctx = make_context()
    return ctx.divide(ctx.multiply(ctx.multiply(power, t), 1),
                      ctx.multiply(ctx.multiply(ctx.multiply(dod, eff), volts), 3600))


def solar_array_area_m2(*, required_power_w: object, cell_efficiency: object,
                        packing_factor: object = 1, pointing_cos: object = 1,
                        degradation_factor: object = 1,
                        solar_constant_w_m2: object = _D("1361")) -> Decimal:
    """Área de panel (m²) para la potencia requerida: P/(S·η·f_pack·cos·f_deg)."""
    power = _pos(required_power_w, "potencia requerida")
    eff = _dec(cell_efficiency, "eficiencia de célula")
    pack = _dec(packing_factor, "factor de empaquetado")
    cosi = _dec(pointing_cos, "coseno de incidencia")
    degr = _dec(degradation_factor, "factor de degradación")
    solar = _pos(solar_constant_w_m2, "constante solar")
    if not (0 < eff <= 1 and 0 < pack <= 1 and 0 < cosi <= 1 and 0 < degr <= 1):
        raise _fail(ControlStatus.INVALID, "factores en (0, 1]")
    ctx = make_context()
    return ctx.divide(power, ctx.multiply(ctx.multiply(ctx.multiply(solar, eff), pack),
                                          ctx.multiply(cosi, degr)))


def flat_plate_temperature_k(*, absorptivity: object, emissivity: object,
                             absorbed_flux_w_m2: object,
                             emitting_sides: int = 2) -> Decimal:
    """Equilibrio radiativo de placa plana: T = [α·S/(ε·σ·N_p_caras)]^{1/4} (K)."""
    alpha = _dec(absorptivity, "absortividad")
    eps = _dec(emissivity, "emisividad")
    flux = _nonneg(absorbed_flux_w_m2, "flujo absorbido")
    if isinstance(emitting_sides, bool) or emitting_sides not in (1, 2):
        raise _fail(ControlStatus.INVALID, "emitting_sides: 1 o 2")
    if not (0 < alpha <= 1) or not (0 < eps <= 1):
        raise _fail(ControlStatus.INVALID, "α y ε en (0, 1]")
    ctx = make_context()
    ratio = ctx.divide(ctx.multiply(alpha, flux),
                       ctx.multiply(ctx.multiply(eps, _SIGMA_SB), emitting_sides))
    return ctx.power(ratio, _D("0.25"))


@dataclass(frozen=True)
class CircularDecayResult:
    final_altitude_m: Decimal
    final_semimajor_m: Decimal
    steps: int


def circular_orbit_decay(*, initial_altitude_m: object, duration_s: object,
                         ballistic_coefficient_kg_m2: object,
                         density_reference_kg_m3: object,
                         density_reference_altitude_m: object,
                         density_scale_height_m: object, mu_m3_s2: object,
                         body_radius_m: object, step_s: object) -> CircularDecayResult:
    """Decaimiento circular numérico (RK4 sobre a): ȧ = −ρ·v³·a²/(μ·B), v = √(μ/a), con
    atmósfera exponencial de referencia dada. Complementa a ``drag_decay`` (por vuelta)."""
    alt = _dec(initial_altitude_m, "altitud inicial")
    duration = _nonneg(duration_s, "duración")
    bcoef = _pos(ballistic_coefficient_kg_m2, "coeficiente balístico")
    mu = _pos(mu_m3_s2, "mu")
    rb = _pos(body_radius_m, "radio del cuerpo")
    h = _pos(step_s, "paso")
    ctx = make_context()
    a = ctx.add(rb, alt)

    def deriv(aa: Decimal) -> Decimal:
        rho = exponential_density_kg_m3(
            altitude_m=ctx.subtract(aa, rb),
            reference_altitude_m=density_reference_altitude_m,
            reference_density_kg_m3=density_reference_kg_m3,
            scale_height_m=density_scale_height_m)
        v = decimal_sqrt(ctx.divide(mu, aa))
        return ctx.minus(ctx.divide(
            ctx.multiply(ctx.multiply(rho, ctx.power(v, 3)), ctx.multiply(aa, aa)),
            ctx.multiply(mu, bcoef)))

    if duration == 0:
        return CircularDecayResult(alt, a, 0)
    steps = _steps_for(duration, h)
    if steps > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos de decaimiento")
    hh = ctx.divide(duration, steps)
    for _ in range(steps):
        k1 = deriv(a)
        k2 = deriv(ctx.add(a, ctx.multiply(ctx.divide(hh, 2), k1)))
        k3 = deriv(ctx.add(a, ctx.multiply(ctx.divide(hh, 2), k2)))
        k4 = deriv(ctx.add(a, ctx.multiply(hh, k3)))
        a = ctx.add(a, ctx.multiply(hh, ctx.divide(
            ctx.add(ctx.add(k1, ctx.multiply(2, k2)), ctx.add(ctx.multiply(2, k3), k4)), 6)))
        if a <= rb:
            raise _fail(ControlStatus.UNSUPPORTED, "la órbita alcanza la superficie en el intervalo")
    return CircularDecayResult(ctx.subtract(a, rb), a, steps)

# --- Movimiento relativo elíptico (LVDT numérico) y OD multimedida ---------------------------
# El LVDT lineal se integra numéricamente con el gradiente de gravedad en el marco LVLH
# (sin formas cerradas f/g que transcribir mal): para referencia circular se reduce a
# Clohessy-Wiltshire, lo que da un ancla de validación exacta. La variante exacta
# propaga la diferencia no lineal de aceleraciones en el marco rotante.

def _lvlh_basis(ctx, r_c: tuple, v_c: tuple):
    rn = _norm(ctx, r_c)
    xhat = _scale(ctx, r_c, ctx.divide(1, rn))
    hvec = _cross(ctx, r_c, v_c)
    hn = _norm(ctx, hvec)
    if hn == 0:
        raise _fail(ControlStatus.INVALID, "referencia rectilínea: LVLH indefinido")
    zhat = _scale(ctx, hvec, ctx.divide(1, hn))
    yhat = _cross(ctx, zhat, xhat)
    omega = ctx.divide(hn, ctx.multiply(rn, rn))
    rdot = ctx.divide(_dot(ctx, r_c, v_c), rn)
    omega_dot = ctx.minus(ctx.multiply(ctx.multiply(2, omega), ctx.divide(rdot, rn)))
    return (xhat, yhat, zhat), omega, omega_dot, rn


def _lvdt_accel(t_s, rho, rho_dot, ref_r0, ref_v0, mu, linearized: bool, ctx):
    prop = propagate_state(ref_r0, ref_v0, t_s, mu)
    r_c, v_c = _vec3(prop.r_vec, "ref"), _vec3(prop.v_vec, "ref v")
    basis, omega, omega_dot, rn = _lvlh_basis(ctx, r_c, v_c)
    xhat, yhat, zhat = basis
    om_vec = (lambda w: ( _D(0), _D(0), w))(omega)
    if linearized:
        # G_lv = Qᵀ G Q, G = -mu/r^3 (I - 3 rhat rhat^T) evaluado en la referencia.
        coef = ctx.divide(ctx.minus(mu), ctx.power(rn, 3))
        # G[i][j] = coef*(delta_ij - 3*xhat_i*xhat_j)
        g_eci = [[ctx.multiply(coef, ctx.subtract(_D(1) if i == j else _D(0),
                                                  ctx.multiply(3, ctx.multiply(xhat[i], xhat[j]))))
                  for j in range(3)] for i in range(3)]
        # G_lv[a][b] = basis[a]^T G basis[b]
        g_lv = [[_D(0)] * 3 for _ in range(3)]
        for a in range(3):
            for b in range(3):
                acc = _D(0)
                for i in range(3):
                    for j in range(3):
                        acc = ctx.add(acc, ctx.multiply(ctx.multiply(basis[a][i], basis[b][j]),
                                                        g_eci[i][j]))
                g_lv[a][b] = acc
        grav = tuple(sum((ctx.multiply(g_lv[a][k], rho[k]) for k in range(3)), _D(0))
                     for a in range(3))
    else:
        def to_eci(w):
            return tuple(sum((ctx.multiply(basis[k][i], w[k]) for k in range(3)), _D(0))
                         for i in range(3))

        def to_lv(w):
            return tuple(_dot(ctx, basis[k], w) for k in range(3))

        r_d = _add(ctx, r_c, to_eci(rho))
        rd_n = _norm(ctx, r_d)
        rc_n3 = ctx.power(rn, 3)
        rd_n3 = ctx.power(rd_n, 3)
        a_dep = _scale(ctx, r_d, ctx.minus(ctx.divide(mu, rd_n3)))
        a_ref = _scale(ctx, r_c, ctx.minus(ctx.divide(mu, rc_n3)))
        grav = to_lv(_sub(ctx, a_dep, a_ref))
    # Términos del marco rotante: -2Ω×ρ̇ - Ω̇×ρ - Ω×(Ω×ρ), Ω = (0,0,ω)
    cor = _scale(ctx, _cross(ctx, om_vec, rho_dot), ctx.minus(2))
    euler = _scale(ctx, _cross(ctx, ( _D(0), _D(0), omega_dot), rho), -1)
    cent = _scale(ctx, _cross(ctx, om_vec, _cross(ctx, om_vec, rho)), ctx.minus(1))
    return tuple(ctx.add(ctx.add(grav[a], cor[a]), ctx.add(euler[a], cent[a])) for a in range(3))


def lvdt_propagate(ref_r0_m: tuple, ref_v0_m_s: tuple, rel_r0_m: tuple,
                   rel_v0_m_s: tuple, *, dt_s: object, mu_m3_s2: object,
                   step_s: object, linearized: bool = True) -> tuple:
    """Movimiento relativo en LVLH de una referencia elíptica (Tschauner-Hempel numérico).

    Integra ρ̈ = G(ρ) − 2Ω×ρ̇ − Ω̇×ρ − Ω×(Ω×ρ) con RK4; ``linearized=True`` usa el gradiente
    de gravedad en la referencia (LVDT lineal), ``False`` la diferencia exacta de
    aceleraciones (relativo no lineal expresado en LVLH). Devuelve (ρ, ρ̇) en LVLH al
    final. Para referencia circular el modo lineal reproduce Clohessy-Wiltshire."""
    r0 = _vec3(ref_r0_m, "ref r0")
    v0 = _vec3(ref_v0_m_s, "ref v0")
    rho = _vec3(rel_r0_m, "relativo r0")
    rho_dot = _vec3(rel_v0_m_s, "relativo v0")
    dt = _dec(dt_s, "dt")
    mu = _pos(mu_m3_s2, "mu")
    h = _pos(step_s, "paso")
    if dt < 0:
        raise _fail(ControlStatus.INVALID, "dt >= 0")
    ctx = make_context()
    if dt == 0:
        return rho, rho_dot
    steps = _steps_for(dt, h)
    if steps > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos LVDT")
    hh = ctx.divide(dt, steps)
    t = _D(0)

    def deriv(tt, rr, vv):
        return vv, _lvdt_accel(tt, rr, vv, r0, v0, mu, linearized, ctx)

    for _ in range(steps):
        k1r, k1v = deriv(t, rho, rho_dot)
        k2r, k2v = deriv(ctx.add(t, ctx.divide(hh, 2)),
                         _add(ctx, rho, _scale(ctx, k1r, ctx.divide(hh, 2))),
                         _add(ctx, rho_dot, _scale(ctx, k1v, ctx.divide(hh, 2))))
        k3r, k3v = deriv(ctx.add(t, ctx.divide(hh, 2)),
                         _add(ctx, rho, _scale(ctx, k2r, ctx.divide(hh, 2))),
                         _add(ctx, rho_dot, _scale(ctx, k2v, ctx.divide(hh, 2))))
        k4r, k4v = deriv(ctx.add(t, hh),
                         _add(ctx, rho, _scale(ctx, k3r, hh)),
                         _add(ctx, rho_dot, _scale(ctx, k3v, hh)))
        rho = tuple(ctx.add(rho[i], ctx.multiply(hh, ctx.divide(
            ctx.add(ctx.add(k1r[i], ctx.multiply(2, k2r[i])),
                    ctx.add(ctx.multiply(2, k3r[i]), k4r[i])), 6))) for i in range(3))
        rho_dot = tuple(ctx.add(rho_dot[i], ctx.multiply(hh, ctx.divide(
            ctx.add(ctx.add(k1v[i], ctx.multiply(2, k2v[i])),
                    ctx.add(ctx.multiply(2, k3v[i]), k4v[i])), 6))) for i in range(3))
        t = ctx.add(t, hh)
    return rho, rho_dot


def _gmst_rad(ctx, jd: Decimal) -> Decimal:
    from academic_core.domain.circuits.orbital.orbit_state import gmst_deg
    return ctx.multiply(gmst_deg(jd), ctx.divide(decimal_pi(), 180))


def _rot_z(ctx, vec: tuple, angle: Decimal) -> tuple:
    c, s = decimal_cos(angle), decimal_sin(angle)
    return (ctx.subtract(ctx.multiply(c, vec[0]), ctx.multiply(s, vec[1])),
            ctx.add(ctx.multiply(s, vec[0]), ctx.multiply(c, vec[1])), vec[2])


def _wrap_pi(ctx, x: Decimal) -> Decimal:
    twopi = ctx.multiply(2, decimal_pi())
    y = _mod_pos_lv(ctx, x)
    return ctx.subtract(y, twopi) if y > decimal_pi() else y


def _mod_pos_lv(ctx, x: Decimal) -> Decimal:
    from decimal import ROUND_FLOOR
    twopi = ctx.multiply(2, decimal_pi())
    q = ctx.divide(x, twopi).to_integral_value(rounding=ROUND_FLOOR)
    return ctx.subtract(x, ctx.multiply(q, twopi))


def batch_od_general(*, measurements: tuple, initial_r_m: tuple, initial_v_m_s: tuple,
                     epoch_jd: object, mu_m3_s2: object,
                     weights: tuple | None = None,
                     max_iterations: int = 25) -> OrbitDetermination:
    """Batch Gauss-Newton multimedida: cada medida es (kind, estación_ECF_m, t_s, valor)
    con kind en {'range','range_rate','azimuth','elevation'} (az/el esféricos declarados,
    ángulos en radianes). Estaciones rotantes con GMST (``orbit_state.gmst_deg``) desde
    el epoch JD. Pesos opcionales por medida (defecto 1 en unidades nativas)."""
    mu = _pos(mu_m3_s2, "mu")
    epoch = _dec(epoch_jd, "JD del epoch")
    if len(measurements) < 6:
        raise _fail(ControlStatus.INVALID, "≥ 6 medidas")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero ≥ 1")
    ctx = make_context()
    meas = []
    for kind, station_ecef, t_s, value in measurements:
        if kind not in ("range", "range_rate", "azimuth", "elevation"):
            raise _fail(ControlStatus.INVALID, f"tipo de medida desconocido: {kind}")
        meas.append((kind, _vec3(station_ecef, "estación"), _dec(t_s, "t"), _dec(value, "valor")))
    if weights is None:
        wts = [_D(1)] * len(meas)
    else:
        if len(weights) != len(meas):
            raise _fail(ControlStatus.INVALID, "un peso por medida")
        wts = [_pos(w, "peso") for w in weights]

    def modeled(st):
        out = []
        for kind, s_ecef, t_s, _val in meas:
            prop = propagate_state(tuple(st[:3]), tuple(st[3:]), t_s, mu)
            r_eci = _vec3(prop.r_vec, "r(t)")
            v_eci = _vec3(prop.v_vec, "v(t)")
            jd = ctx.add(epoch, ctx.divide(t_s, 86400))
            gmst = _gmst_rad(ctx, jd)
            s_eci = _rot_z(ctx, s_ecef, gmst)
            rel = _sub(ctx, r_eci, s_eci)
            rng = _norm(ctx, rel)
            if kind == "range":
                out.append(rng)
            elif kind == "range_rate":
                out.append(ctx.divide(_dot(ctx, rel, v_eci), rng))
            else:
                r_ecef = _rot_z(ctx, r_eci, ctx.minus(gmst))
                rel_ecef = _sub(ctx, r_ecef, s_ecef)
                from academic_core.domain.circuits.math import decimal_atan2 as _at2
                lat = _at2(s_ecef[2], decimal_sqrt(ctx.add(ctx.multiply(s_ecef[0], s_ecef[0]),
                                                           ctx.multiply(s_ecef[1], s_ecef[1]))))
                lon = _at2(s_ecef[1], s_ecef[0])
                slat, clat = decimal_sin(lat), decimal_cos(lat)
                slon, clon = decimal_sin(lon), decimal_cos(lon)
                east = (ctx.minus(slon), clon, _D(0))
                north = (ctx.multiply(ctx.minus(slat), clon),
                         ctx.multiply(ctx.minus(slat), slon), clat)
                up = (ctx.multiply(clat, clon), ctx.multiply(clat, slon), slat)
                ce = _dot(ctx, rel_ecef, east)
                cn = _dot(ctx, rel_ecef, north)
                cu = _dot(ctx, rel_ecef, up)
                if kind == "azimuth":
                    out.append(_mod_pos_lv(ctx, _at2(ce, cn)))
                else:
                    out.append(_asin_dec(ctx, ctx.divide(cu, rng)))
        return out

    def residuals_of(st):
        mod = modeled(st)
        res = []
        for (kind, _s, _t, val), mval, w in zip(meas, mod, wts):
            r_ = ctx.subtract(mval, val)
            if kind == "azimuth":
                r_ = _wrap_pi(ctx, r_)
            res.append(ctx.multiply(w, r_))
        return res

    def jac_of(st, base_res):
        steps_fd = [_D("0.5")] * 3 + [_D("0.0005")] * 3
        jac = [[_D(0)] * 6 for _ in meas]
        for k in range(6):
            pert = list(st)
            pert[k] = ctx.add(pert[k], steps_fd[k])
            pres = residuals_of(pert)
            for i in range(len(meas)):
                jac[i][k] = ctx.divide(ctx.subtract(pres[i], base_res[i]), steps_fd[k])
        return jac

    state = list(_vec3(initial_r_m, "r inicial")) + list(_vec3(initial_v_m_s, "v inicial"))
    converged = False
    iterations = 0
    for it in range(1, max_iterations + 1):
        iterations = it
        res = residuals_of(state)
        jac = jac_of(state, res)
        ata = [[sum((ctx.multiply(jac[i][a], jac[i][b]) for i in range(len(meas))), _D(0))
                for b in range(6)] for a in range(6)]
        atg = [sum((ctx.multiply(jac[i][a], res[i]) for i in range(len(meas))), _D(0))
               for a in range(6)]
        delta = _solve([list(row) for row in ata], [ctx.minus(v) for v in atg], ctx)
        state = [ctx.add(state[i], delta[i]) for i in range(6)]
        if max(ctx.abs(v) for v in delta[:3]) < _D("1E-7") and \
                max(ctx.abs(v) for v in delta[3:]) < _D("1E-10"):
            converged = True
            break
    if not converged:
        raise _fail(ControlStatus.UNSUPPORTED, "OD multimedida sin convergencia")
    res = residuals_of(state)
    jac = jac_of(state, res)
    ata = [[sum((ctx.multiply(jac[i][a], jac[i][b]) for i in range(len(meas))), _D(0))
            for b in range(6)] for a in range(6)]
    cov_unit = _invert_matrix([list(row) for row in ata], ctx)
    rss = sum((ctx.multiply(v, v) for v in res), _D(0))
    dof = len(meas) - 6
    variance = ctx.divide(rss, dof) if dof > 0 else _D(1)
    cov = tuple(tuple(ctx.multiply(variance, v) for v in row) for row in cov_unit)
    rms = decimal_sqrt(ctx.divide(rss, len(meas)))
    return OrbitDetermination(tuple(state[:3]), tuple(state[3:]), cov, rms,
                              iterations, variance)




def _cov6(value: object, label: str) -> tuple:
    try:
        rows = tuple(tuple(_dec(v, label) for v in row) for row in value)
    except TypeError:
        raise _fail(ControlStatus.INVALID, f"{label}: matriz 6x6")
    if len(rows) != 6 or any(len(row) != 6 for row in rows):
        raise _fail(ControlStatus.INVALID, f"{label}: matriz 6x6")
    ctx = make_context()
    for i in range(6):
        if rows[i][i] < 0:
            raise _fail(ControlStatus.INVALID, f"{label}: varianza diagonal negativa")
        for j in range(i + 1, 6):
            scale = ctx.add(ctx.add(_D(1), ctx.abs(rows[i][j])), ctx.abs(rows[j][i]))
            if ctx.abs(ctx.subtract(rows[i][j], rows[j][i])) > ctx.multiply(_D("1E-12"), scale):
                raise _fail(ControlStatus.INVALID, f"{label}: covarianza no simétrica")
    return rows


def _mat6_mul(ctx, a, b) -> list:
    return [[sum((ctx.multiply(a[i][k], b[k][j]) for k in range(6)), _D(0))
             for j in range(6)] for i in range(6)]


def _mat6_transpose(a) -> list:
    return [[a[j][i] for j in range(6)] for i in range(6)]


def _sym6(ctx, a) -> list:
    return [[ctx.divide(ctx.add(a[i][j], a[j][i]), 2) for j in range(6)]
            for i in range(6)]


@dataclass(frozen=True)
class SequentialOdResult:
    r_vec_m: tuple
    v_vec_m_s: tuple
    covariance_6x6: tuple
    epoch_s: Decimal
    innovations_m: tuple
    predicted_ranges_m: tuple
    rms_innovation_m: Decimal
    updates: int


def sequential_range_orbit_determination(*, station_positions_m: tuple,
                                         measurement_times_s: tuple,
                                         measured_ranges_m: tuple,
                                         measurement_std_m: object,
                                         initial_r_m: tuple, initial_v_m_s: tuple,
                                         initial_covariance_6x6: tuple,
                                         mu_m3_s2: object,
                                         process_noise_covariance_6x6: tuple | None = None,
                                         initial_time_s: object = 0) -> SequentialOdResult:
    """Filtro secuencial EKF escalar de rangos a estaciones fijas inerciales.

    El estado inicial vale en ``initial_time_s`` y todas las medidas deben ser
    posteriores o simultáneas. Cada medida se procesa en orden cronológico:
    predicción Kepler con STM por diferencias finitas (y Q discreta si se da,
    solo cuando hay predicción) y actualización escalar de rango con forma de
    Joseph. La covarianza devuelta está en el epoch de la última medida; no
    modela sesgo de reloj, rotación de estaciones ni medidas no-rango.
    """
    mu = _pos(mu_m3_s2, "mu")
    t0 = _dec(initial_time_s, "tiempo inicial")
    stations = [_vec3(s, "estación") for s in station_positions_m]
    times = [_dec(t, "tiempo de medida") for t in measurement_times_s]
    ranges = [_pos(r, "rango medido") for r in measured_ranges_m]
    if not (len(stations) == len(times) == len(ranges)) or not times:
        raise _fail(ControlStatus.INVALID, "una estación y un rango por medida; al menos una medida")
    if isinstance(measurement_std_m, (tuple, list)):
        if len(measurement_std_m) != len(times):
            raise _fail(ControlStatus.INVALID, "una desviación de medida por rango")
        stds = [_pos(s, "desviación de medida") for s in measurement_std_m]
    else:
        stds = [_pos(measurement_std_m, "desviación de medida")] * len(times)
    if any(t < t0 for t in times):
        raise _fail(ControlStatus.INVALID, "las medidas no pueden preceder a initial_time_s")
    items = sorted(zip(times, stations, ranges, stds), key=lambda item: item[0])
    cov = [list(row) for row in _cov6(initial_covariance_6x6, "covarianza inicial")]
    if process_noise_covariance_6x6 is None or (
            isinstance(process_noise_covariance_6x6, (tuple, list))
            and len(process_noise_covariance_6x6) == 0):
        q_cov = [[_D(0)] * 6 for _ in range(6)]
    else:
        q_cov = [list(row) for row in _cov6(
            process_noise_covariance_6x6, "covarianza de proceso")]
    ctx = make_context()
    state = list(_vec3(initial_r_m, "r inicial")) + list(_vec3(initial_v_m_s, "v inicial"))
    current_t = t0
    innovations = []
    predicted_ranges = []
    for t_meas, station, z_range, std in items:
        dt = ctx.subtract(t_meas, current_t)
        if dt != 0:
            phi, prop = _stm_fd(tuple(state[:3]), tuple(state[3:]), dt, mu, ctx)
            state = list(prop.r_vec) + list(prop.v_vec)
            propagated = _mat6_mul(ctx, phi, _mat6_mul(ctx, cov, _mat6_transpose(phi)))
            cov = _sym6(ctx, [[ctx.add(propagated[i][j], q_cov[i][j])
                               for j in range(6)] for i in range(6)])
            current_t = t_meas
        rel = _sub(ctx, tuple(state[:3]), station)
        pred = _norm(ctx, rel)
        if pred == 0:
            raise _fail(ControlStatus.INVALID, "rango predicho nulo (satélite sobre la estación)")
        h_vec = [ctx.divide(rel[0], pred), ctx.divide(rel[1], pred),
                 ctx.divide(rel[2], pred), _D(0), _D(0), _D(0)]
        innov = ctx.subtract(z_range, pred)
        ph = [sum((ctx.multiply(cov[i][k], h_vec[k]) for k in range(6)), _D(0))
              for i in range(6)]
        var_r = ctx.multiply(std, std)
        s_var = ctx.add(sum((ctx.multiply(h_vec[i], ph[i]) for i in range(6)), _D(0)), var_r)
        if s_var <= 0:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "varianza de innovación no positiva (covarianzas no definidas)")
        gain = [ctx.divide(v, s_var) for v in ph]
        state = [ctx.add(state[i], ctx.multiply(gain[i], innov)) for i in range(6)]
        a_mat = [[ctx.subtract(_D(1) if i == j else _D(0),
                                ctx.multiply(gain[i], h_vec[j]))
                  for j in range(6)] for i in range(6)]
        joseph = _mat6_mul(ctx, a_mat, _mat6_mul(ctx, cov, _mat6_transpose(a_mat)))
        cov = _sym6(ctx, [[ctx.add(joseph[i][j], ctx.multiply(var_r, ctx.multiply(gain[i], gain[j])))
                           for j in range(6)] for i in range(6)])
        innovations.append(innov)
        predicted_ranges.append(pred)
    rss = sum((ctx.multiply(v, v) for v in innovations), _D(0))
    rms = decimal_sqrt(ctx.divide(rss, len(innovations)))
    return SequentialOdResult(
        tuple(state[:3]), tuple(state[3:]),
        tuple(tuple(row) for row in cov), current_t,
        tuple(innovations), tuple(predicted_ranges), rms, len(items))

def _asin_dec(ctx, x: Decimal) -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_asin
    return decimal_asin(x)


@dataclass(frozen=True)
class EncounterResult:
    probability: CollisionProbability
    relative_position_m: tuple
    relative_velocity_m_s: tuple
    primary_position_m: tuple
    secondary_position_m: tuple


def _stm_fd(r0, v0, dt, mu, ctx):
    steps_fd = [_D("0.5")] * 3 + [_D("0.0005")] * 3
    state0 = list(r0) + list(v0)
    base = propagate_state(r0, v0, dt, mu)
    cols = []
    for k in range(6):
        pert = list(state0)
        pert[k] = ctx.add(pert[k], steps_fd[k])
        prop = propagate_state(tuple(pert[:3]), tuple(pert[3:]), dt, mu)
        d_state = list(prop.r_vec) + list(prop.v_vec)
        b_state = list(base.r_vec) + list(base.v_vec)
        cols.append([ctx.divide(ctx.subtract(d_state[i], b_state[i]), steps_fd[k])
                     for i in range(6)])
    # Phi[i][k] = cols[k][i]
    return [[cols[k][i] for k in range(6)] for i in range(6)], base


def _pos_covariance_from_6x6(phi, cov6, ctx):
    # Cpos[a][b] = sum_{i,j} Phi[a][i] C[i][j] Phi[b][j]  (a,b en 0..2)
    out = [[_D(0)] * 3 for _ in range(3)]
    for a in range(3):
        for b in range(3):
            acc = _D(0)
            for i in range(6):
                for j in range(6):
                    acc = ctx.add(acc, ctx.multiply(ctx.multiply(phi[a][i], phi[b][j]),
                                                    cov6[i][j]))
            out[a][b] = acc
    return out


def collision_probability_at_encounter(*, state_primary: tuple, covariance_primary_6x6: tuple,
                                       state_secondary: tuple, covariance_secondary_6x6: tuple,
                                       dt_s: object, mu_m3_s2: object,
                                       hard_body_radius_m: object) -> EncounterResult:
    """Pc en el encuentro tras propagar ambos estados (Kepler) y sus covarianzas 6x6 con
    el STM por diferencias finitas hasta el epoch de encuentro (dt desde el epoch común)."""
    mu = _pos(mu_m3_s2, "mu")
    dt = _dec(dt_s, "dt")
    ctx = make_context()
    r1 = _vec3(state_primary[0], "r1"); v1 = _vec3(state_primary[1], "v1")
    r2 = _vec3(state_secondary[0], "r2"); v2 = _vec3(state_secondary[1], "v2")
    c1 = tuple(tuple(_dec(v, "cov1") for v in row) for row in covariance_primary_6x6)
    c2 = tuple(tuple(_dec(v, "cov2") for v in row) for row in covariance_secondary_6x6)
    if len(c1) != 6 or len(c2) != 6:
        raise _fail(ControlStatus.INVALID, "covarianzas 6x6")
    phi1, prop1 = _stm_fd(r1, v1, dt, mu, ctx)
    phi2, prop2 = _stm_fd(r2, v2, dt, mu, ctx)
    covp1 = _pos_covariance_from_6x6(phi1, c1, ctx)
    covp2 = _pos_covariance_from_6x6(phi2, c2, ctx)
    rel_r = _sub(ctx, _vec3(prop1.r_vec, "r1(t)"), _vec3(prop2.r_vec, "r2(t)"))
    rel_v = _sub(ctx, _vec3(prop1.v_vec, "v1(t)"), _vec3(prop2.v_vec, "v2(t)"))
    result = collision_probability(
        relative_position_m=rel_r, relative_velocity_m_s=rel_v,
        covariance_primary_m2=tuple(tuple(row) for row in covp1),
        covariance_secondary_m2=tuple(tuple(row) for row in covp2),
        hard_body_radius_m=hard_body_radius_m)
    return EncounterResult(result, rel_r, rel_v, _vec3(prop1.r_vec, "r1(t)"),
                           _vec3(prop2.r_vec, "r2(t)"))

@dataclass(frozen=True)
class AvoidanceManeuverResult:
    dv_vector_m_s: tuple
    dv_magnitude_m_s: Decimal
    target_probability: Decimal
    predicted_probability: Decimal
    verified_probability: Decimal
    miss_distance_before_m: Decimal
    miss_distance_after_m: Decimal
    bplane_displacement_m: Decimal
    burn_time_s: Decimal
    iterations: int


def collision_avoidance_maneuver(*, state_primary: tuple,
                                 covariance_primary_6x6: tuple,
                                 state_secondary: tuple,
                                 covariance_secondary_6x6: tuple,
                                 dt_s: object, mu_m3_s2: object,
                                 hard_body_radius_m: object,
                                 target_probability: object,
                                 burn_time_s: object = 0) -> AvoidanceManeuverResult:
    """Maniobra de evitación impulsiva del primario: busca el desplazamiento
    mínimo en el plano de encuentro (a lo largo del autovector mayor de la
    covarianza proyectada, con la distancia de Mahalanobis creciente) que
    baja la Pc al objetivo (bisección sobre el modelo linealizado del
    encuentro), lo convierte en un Δv de norma mínima en el instante de
    quemado vía el bloque Φ_rv del STM, y verifica la Pc propagando el
    quemado de forma no lineal (Kepler completo). Linealización declarada:
    la Pc verificada puede diferir de la predicha si Δv no es pequeño."""
    mu = _pos(mu_m3_s2, "mu")
    dt = _dec(dt_s, "dt al encuentro")
    if dt <= 0:
        raise _fail(ControlStatus.INVALID, "dt al encuentro debe ser > 0")
    burn_t = _dec(burn_time_s, "instante de quemado")
    if burn_t < 0 or burn_t > dt:
        raise _fail(ControlStatus.INVALID, "instante de quemado fuera de [0, dt]")
    target = _dec(target_probability, "probabilidad objetivo")
    if not (0 < target < 1):
        raise _fail(ControlStatus.INVALID, "probabilidad objetivo en (0, 1)")
    ctx = make_context()
    r1 = _vec3(state_primary[0], "r1"); v1 = _vec3(state_primary[1], "v1")
    r2 = _vec3(state_secondary[0], "r2"); v2 = _vec3(state_secondary[1], "v2")
    c1 = tuple(tuple(_dec(v, "cov1") for v in row) for row in covariance_primary_6x6)
    c2 = tuple(tuple(_dec(v, "cov2") for v in row) for row in covariance_secondary_6x6)
    if len(c1) != 6 or len(c2) != 6 or any(len(r) != 6 for r in c1 + c2):
        raise _fail(ControlStatus.INVALID, "covarianzas 6x6")
    rhb = _pos(hard_body_radius_m, "radio duro")
    phi1_0, prop1_0 = _stm_fd(r1, v1, dt, mu, ctx)
    phi2, prop2 = _stm_fd(r2, v2, dt, mu, ctx)
    covp1_0 = _pos_covariance_from_6x6(phi1_0, c1, ctx)
    covp2 = _pos_covariance_from_6x6(phi2, c2, ctx)
    rel_r0 = _sub(ctx, _vec3(prop1_0.r_vec, "r1(t)"), _vec3(prop2.r_vec, "r2(t)"))
    rel_v0 = _sub(ctx, _vec3(prop1_0.v_vec, "v1(t)"), _vec3(prop2.r_vec if False else prop2.v_vec, "v2(t)"))
    base = collision_probability(
        relative_position_m=rel_r0, relative_velocity_m_s=rel_v0,
        covariance_primary_m2=tuple(tuple(row) for row in covp1_0),
        covariance_secondary_m2=tuple(tuple(row) for row in covp2),
        hard_body_radius_m=rhb)
    pc0 = base.probability
    miss0 = base.miss_distance_m
    zero3 = (_D(0), _D(0), _D(0))
    if pc0 <= target:
        return AvoidanceManeuverResult(zero3, _D(0), target, pc0, pc0, miss0,
                                       miss0, _D(0), burn_t, 0)
    # Base del plano de encuentro (misma construcción que collision_probability).
    vhat = _unit(ctx, rel_v0, "velocidad relativa")
    seed = (_D(1), _D(0), _D(0)) if ctx.abs(vhat[0]) < _D("0.9") else (_D(0), _D(1), _D(0))
    e1 = _unit(ctx, _sub(ctx, seed, _scale(ctx, vhat, _dot(ctx, seed, vhat))), "base e1")
    e2 = _cross(ctx, vhat, e1)
    basis = (e1, e2)
    b_vec = (_dot(ctx, rel_r0, e1), _dot(ctx, rel_r0, e2))
    cov2 = [list(row) for row in base.encounter_covariance_m2]
    det = ctx.subtract(ctx.multiply(cov2[0][0], cov2[1][1]),
                       ctx.multiply(cov2[0][1], cov2[1][0]))
    if det <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "covarianza del encuentro no definida positiva")
    inv2 = [[ctx.divide(cov2[1][1], det), ctx.minus(ctx.divide(cov2[0][1], det))],
            [ctx.minus(ctx.divide(cov2[1][0], det)), ctx.divide(cov2[0][0], det)]]
    # Autovector mayor de cov2 (2x2 simétrica).
    a_, b_, d_ = cov2[0][0], cov2[0][1], cov2[1][1]
    half_diff = ctx.divide(ctx.subtract(a_, d_), 2)
    lam = ctx.add(ctx.divide(ctx.add(a_, d_), 2),
                  decimal_sqrt(ctx.add(ctx.multiply(half_diff, half_diff),
                                       ctx.multiply(b_, b_))))
    cand1 = (ctx.subtract(lam, d_), b_)
    cand2 = (b_, ctx.subtract(lam, a_))
    n1 = ctx.add(ctx.multiply(cand1[0], cand1[0]), ctx.multiply(cand1[1], cand1[1]))
    n2 = ctx.add(ctx.multiply(cand2[0], cand2[0]), ctx.multiply(cand2[1], cand2[1]))
    cand = cand1 if n1 >= n2 else cand2
    cn = decimal_sqrt(n1 if n1 >= n2 else n2)
    if cn == 0:
        raise _fail(ControlStatus.UNSUPPORTED, "autovector nulo en el plano de encuentro")
    u_vec = (ctx.divide(cand[0], cn), ctx.divide(cand[1], cn))
    w_vec = tuple(ctx.add(ctx.multiply(inv2[i][0], b_vec[0]),
                          ctx.multiply(inv2[i][1], b_vec[1])) for i in range(2))
    s_sign = _D(1) if ctx.add(ctx.multiply(u_vec[0], w_vec[0]),
                              ctx.multiply(u_vec[1], w_vec[1])) >= 0 else _D(-1)
    u_world = tuple(ctx.add(ctx.multiply(ctx.multiply(s_sign, u_vec[0]), e1[i]),
                            ctx.multiply(ctx.multiply(s_sign, u_vec[1]), e2[i]))
                    for i in range(3))

    def pc_at(alpha):
        rel = tuple(ctx.add(rel_r0[i], ctx.multiply(alpha, u_world[i]))
                    for i in range(3))
        return collision_probability(
            relative_position_m=rel, relative_velocity_m_s=rel_v0,
            covariance_primary_m2=tuple(tuple(row) for row in covp1_0),
            covariance_secondary_m2=tuple(tuple(row) for row in covp2),
            hard_body_radius_m=rhb).probability

    iterations = 0
    scale0 = decimal_sqrt(ctx.add(cov2[0][0], cov2[1][1]))
    hi = scale0 if scale0 > 0 else _D(1)
    while pc_at(hi) > target:
        hi = ctx.multiply(hi, 2)
        iterations += 1
        if iterations > 80 or hi > _D("1E12"):
            raise _fail(ControlStatus.UNSUPPORTED,
                        "objetivo de Pc inalcanzable con desplazamiento en el plano B")
    lo = _D(0)
    for _ in range(60):
        mid = ctx.divide(ctx.add(lo, hi), 2)
        iterations += 1
        if pc_at(mid) > target:
            lo = mid
        else:
            hi = mid
    alpha = hi
    predicted = pc_at(alpha)
    delta_b2 = (ctx.multiply(alpha, ctx.multiply(s_sign, u_vec[0])),
                ctx.multiply(alpha, ctx.multiply(s_sign, u_vec[1])))
    # Quemado: estado en burn_t y STM quemado->encuentro.
    if burn_t == 0:
        burn_r, burn_v = r1, v1
        phi_eb = [[_D(1) if i == j else _D(0) for j in range(6)] for i in range(6)]
    else:
        phi_eb, prop_burn = _stm_fd(r1, v1, burn_t, mu, ctx)
        burn_r = _vec3(prop_burn.r_vec, "r quemado")
        burn_v = _vec3(prop_burn.v_vec, "v quemado")
    phi_be, _prop_enc = _stm_fd(burn_r, burn_v, ctx.subtract(dt, burn_t), mu, ctx)
    # M = P_B * Phi_rv (2x3); dv de norma mínima con M*dv = delta_b2.
    m_mat = [[sum((ctx.multiply(basis[k][i], phi_be[i][3 + j]) for i in range(3)), _D(0))
              for j in range(3)] for k in range(2)]
    mmt = [[sum((ctx.multiply(m_mat[i][t], m_mat[j][t]) for t in range(3)), _D(0))
            for j in range(2)] for i in range(2)]
    y_vec = _solve([list(row) for row in mmt], list(delta_b2), ctx)
    dv_vec = tuple(sum((ctx.multiply(m_mat[k][j], y_vec[k]) for k in range(2)), _D(0))
                   for j in range(3))
    dv_mag = _norm(ctx, dv_vec)
    burn_v_new = _add(ctx, burn_v, dv_vec)
    prop_enc_new = propagate_state(burn_r, burn_v_new,
                                   ctx.subtract(dt, burn_t), mu)
    rel_r_new = _sub(ctx, _vec3(prop_enc_new.r_vec, "r1+dv(t)"),
                     _vec3(prop2.r_vec, "r2(t)"))
    rel_v_new = _sub(ctx, _vec3(prop_enc_new.v_vec, "v1+dv(t)"),
                     _vec3(prop2.v_vec, "v2(t)"))

    def _mm6(aa, bb):
        return [[sum((ctx.multiply(aa[i][k], bb[k][j]) for k in range(6)), _D(0))
                 for j in range(6)] for i in range(6)]

    phi_be_new, _pn = _stm_fd(burn_r, burn_v_new, ctx.subtract(dt, burn_t), mu, ctx)
    phi_total = _mm6(phi_be_new, phi_eb)
    covp1_new = _pos_covariance_from_6x6(phi_total, c1, ctx)
    verified = collision_probability(
        relative_position_m=rel_r_new, relative_velocity_m_s=rel_v_new,
        covariance_primary_m2=tuple(tuple(row) for row in covp1_new),
        covariance_secondary_m2=tuple(tuple(row) for row in covp2),
        hard_body_radius_m=rhb)
    return AvoidanceManeuverResult(
        dv_vec, dv_mag, target, predicted, verified.probability, miss0,
        verified.miss_distance_m, alpha, burn_t, iterations)


# --- Estructuras básicas y Prandtl-Meyer -----------------------------------------------------

def euler_buckling_load_n(*, youngs_modulus_pa: object, second_moment_m4: object,
                          length_m: object, end_factor_k: object = 1) -> Decimal:
    """Carga crítica de Euler Pcr = π²EI/(KL)² (columna ideal, K como dato)."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    inertia = _pos(second_moment_m4, "segundo momento")
    length = _pos(length_m, "longitud")
    kfac = _pos(end_factor_k, "factor de extremos K")
    ctx = make_context()
    leff = ctx.multiply(kfac, length)
    num = ctx.multiply(ctx.multiply(ctx.multiply(decimal_pi(), decimal_pi()), e_mod), inertia)
    return ctx.divide(num, ctx.multiply(leff, leff))


def cantilever_beam_frequency_hz(*, youngs_modulus_pa: object, second_moment_m4: object,
                                 density_kg_m3: object, area_m2: object,
                                 length_m: object) -> Decimal:
    """Frecuencia propia fundamental de viga en voladizo: f1 = (1.875²/2π)·√(EI/(ρA·L⁴))."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    inertia = _pos(second_moment_m4, "segundo momento")
    rho = _pos(density_kg_m3, "densidad")
    area = _pos(area_m2, "área")
    length = _pos(length_m, "longitud")
    ctx = make_context()
    ratio = ctx.divide(ctx.multiply(e_mod, inertia),
                       ctx.multiply(ctx.multiply(rho, area), ctx.power(length, 4)))
    return ctx.multiply(ctx.divide(ctx.power(_D("1.8751040687"), 2),
                                   ctx.multiply(2, decimal_pi())),
                        decimal_sqrt(ratio))


def thin_wall_vessel_thickness_m(*, pressure_pa: object, radius_m: object,
                                 allowable_stress_pa: object,
                                 joint_efficiency: object = 1,
                                 safety_factor: object = 1) -> Decimal:
    """Espesor de pared delgada (Barlow): t = P·r·FS/(σ_allow·e_joint)."""
    p = _nonneg(pressure_pa, "presión")
    r = _pos(radius_m, "radio")
    sigma = _pos(allowable_stress_pa, "tensión admisible")
    eff = _dec(joint_efficiency, "eficiencia de junta")
    fs = _pos(safety_factor, "factor de seguridad")
    if not (0 < eff <= 1):
        raise _fail(ControlStatus.INVALID, "eficiencia de junta en (0, 1]")
    ctx = make_context()
    return ctx.divide(ctx.multiply(ctx.multiply(p, r), fs), ctx.multiply(sigma, eff))


def von_mises_mpa(*, s1_mpa: object, s2_mpa: object, s3_mpa: object) -> Decimal:
    """Von Mises desde tensiones principales (MPa): √[½((s1−s2)²+(s2−s3)²+(s3−s1)²)]."""
    s = [_dec(s1_mpa, "s1"), _dec(s2_mpa, "s2"), _dec(s3_mpa, "s3")]
    ctx = make_context()
    inside = _D(0)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        d = ctx.subtract(s[i], s[j])
        inside = ctx.add(inside, ctx.multiply(d, d))
    return decimal_sqrt(ctx.divide(inside, 2))


def prandtl_meyer_rad(*, mach: object, gamma: object) -> Decimal:
    """Función de Prandtl-Meyer ν(M) (rad): √((γ+1)/(γ−1))·atan(√((γ−1)/(γ+1)(M²−1))) − atan(√(M²−1))."""
    m = _pos(mach, "Mach")
    g = _pos(gamma, "γ")
    ctx = make_context()
    if m < 1:
        raise _fail(ControlStatus.INVALID, "Mach >= 1 para Prandtl-Meyer")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    from academic_core.domain.circuits.math import decimal_atan2 as _at2
    ratio = ctx.divide(ctx.add(g, 1), ctx.subtract(g, 1))
    m2m1 = ctx.subtract(ctx.multiply(m, m), 1)
    return ctx.subtract(ctx.multiply(decimal_sqrt(ratio),
                                     _at2(decimal_sqrt(ctx.multiply(ctx.divide(1, ratio), m2m1)), 1)),
                        _at2(decimal_sqrt(m2m1), 1))


def mach_from_prandtl_meyer_rad(*, nu_rad: object, gamma: object,
                                initial_mach: object = 2,
                                tolerance: object = _D("1E-12")) -> Decimal:
    """Inversión de Prandtl-Meyer por Newton (derivada numérica Decimal)."""
    nu_t = _nonneg(nu_rad, "ν")
    g = _pos(gamma, "γ")
    m = _pos(initial_mach, "Mach inicial")
    tol = _pos(tolerance, "tolerancia")
    ctx = make_context()
    if m < 1:
        m = _D(1) + _D("1E-9")
    for _ in range(100):
        f = ctx.subtract(prandtl_meyer_rad(mach=m, gamma=g), nu_t)
        if ctx.abs(f) < tol:
            return m
        hstep = ctx.multiply(_D("1E-6"), m)
        dnu = ctx.divide(ctx.subtract(prandtl_meyer_rad(mach=ctx.add(m, hstep), gamma=g),
                                      prandtl_meyer_rad(mach=m, gamma=g)), hstep)
        if dnu == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "derivada nula en inversión Prandtl-Meyer")
        m = ctx.add(m, ctx.minus(ctx.divide(f, dnu)))
        if m < 1:
            m = _D(1) + _D("1E-9")
    raise _fail(ControlStatus.UNSUPPORTED, "inversión Prandtl-Meyer sin converger")

# --- Estructuras (ampliación): placa, columna excéntrica, márgenes, Goodman -------------------

def simply_supported_plate_frequency_hz(*, length_a_m: object, length_b_m: object,
                                        thickness_m: object, density_kg_m3: object,
                                        youngs_modulus_pa: object,
                                        poisson_ratio: object) -> Decimal:
    """Modo fundamental (1,1) de placa rectangular simplemente apoyada:
    f = (π/2)·√(D/(ρh))·(1/a² + 1/b²), D = Eh³/(12(1−ν²))."""
    a_len = _pos(length_a_m, "lado a")
    b_len = _pos(length_b_m, "lado b")
    h = _pos(thickness_m, "espesor")
    rho = _pos(density_kg_m3, "densidad")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    ctx = make_context()
    flex_d = ctx.divide(ctx.multiply(e_mod, ctx.power(h, 3)),
                        ctx.multiply(12, ctx.subtract(1, ctx.multiply(nu, nu))))
    inside = ctx.divide(flex_d, ctx.multiply(rho, h))
    bracket = ctx.add(ctx.divide(1, ctx.multiply(a_len, a_len)),
                      ctx.divide(1, ctx.multiply(b_len, b_len)))
    from academic_core.domain.circuits.math import decimal_pi as _pi
    return ctx.divide(ctx.multiply(ctx.multiply(_pi(), decimal_sqrt(inside)), bracket), 2)


def eccentric_column_max_stress_pa(*, load_n: object, eccentricity_m: object,
                                   section_area_m2: object, outer_fiber_m: object,
                                   radius_of_gyration_m: object, youngs_modulus_pa: object,
                                   length_m: object, end_factor_k: object = 1) -> Decimal:
    """Fórmula secante: σmax = (P/A)·[1 + (e·c/r²)·sec((KL/2r)·√(P/(EA)))])."""
    load = _nonneg(load_n, "carga")
    ecc = _nonneg(eccentricity_m, "excentricidad")
    area = _pos(section_area_m2, "área")
    c_fiber = _pos(outer_fiber_m, "fibra extrema c")
    r_g = _pos(radius_of_gyration_m, "radio de giro")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    length = _pos(length_m, "longitud")
    kfac = _pos(end_factor_k, "factor K")
    ctx = make_context()
    p_over_a = ctx.divide(load, area)
    arg = ctx.multiply(ctx.divide(ctx.multiply(kfac, length), ctx.multiply(2, r_g)),
                       decimal_sqrt(ctx.divide(load, ctx.multiply(e_mod, area))))
    # sec(arg) = 1/cos(arg); si cos(arg) <= 0 la columna ya pandearía: UNSUPPORTED.
    cos_arg = decimal_cos(arg)
    if cos_arg <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "argumento secante >= π/2: pandeo alcanzado")
    factor = ctx.add(1, ctx.multiply(ctx.divide(ctx.multiply(ecc, c_fiber),
                                                ctx.multiply(r_g, r_g)),
                                     ctx.divide(1, cos_arg)))
    return ctx.multiply(p_over_a, factor)


def margin_of_safety(*, allowable: object, applied: object,
                     safety_factor: object = 1) -> Decimal:
    """Margen de seguridad MS = admisible/(aplicado·FS) − 1 (adimensional; negativo = falla)."""
    allow = _dec(allowable, "admisible")
    appl = _pos(applied, "aplicado")
    fs = _pos(safety_factor, "factor de seguridad")
    ctx = make_context()
    return ctx.subtract(ctx.divide(allow, ctx.multiply(appl, fs)), 1)


def cylinder_external_buckling_pressure_pa(*, youngs_modulus_pa: object, diameter_m: object,
                                           thickness_m: object,
                                           length_m: object) -> Decimal:
    """Presión externa crítica de pandeo (fórmula de von Mises para carcasa cilíndrica):
    Pcr = 2.6·E·(t/D)^2.5/(L/D) (aproximación empírica clásica, L/D moderado)."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    diam = _pos(diameter_m, "diámetro")
    thick = _pos(thickness_m, "espesor")
    length = _pos(length_m, "longitud")
    ctx = make_context()
    td = ctx.divide(thick, diam)
    ld = ctx.divide(length, diam)
    return ctx.divide(ctx.multiply(ctx.multiply(_D("2.6"), e_mod), ctx.power(td, _D("2.5"))), ld)


def goodman_allowable_alternating_mpa(*, endurance_limit_mpa: object,
                                      ultimate_strength_mpa: object,
                                      mean_stress_mpa: object) -> Decimal:
    """Diagrama de Goodman: σa,adm = Se·(1 − σm/Sut) (lineal, σm < Sut)."""
    se = _nonneg(endurance_limit_mpa, "límite de fatiga Se")
    sut = _pos(ultimate_strength_mpa, "resistencia última Sut")
    sm = _dec(mean_stress_mpa, "tensión media")
    ctx = make_context()
    if sm >= sut:
        raise _fail(ControlStatus.INVALID, "σm >= Sut: fuera del diagrama de Goodman")
    return ctx.multiply(se, ctx.subtract(1, ctx.divide(sm, sut)))


@dataclass(frozen=True)
class CombinedStress:
    max_stress_pa: Decimal
    min_stress_pa: Decimal


def combined_axial_bending_stress(*, axial_force_n: object, section_area_m2: object,
                                  bending_moment_n_m: object,
                                  section_modulus_m3: object) -> CombinedStress:
    """σ = ±P/A ± M/Z: devuelve las tensiones extremas (tracción del axial como dato con signo)."""
    force = _dec(axial_force_n, "esfuerzo axial")
    area = _pos(section_area_m2, "área")
    moment = _dec(bending_moment_n_m, "momento flector")
    z_mod = _pos(section_modulus_m3, "módulo resistente")
    ctx = make_context()
    s_axial = ctx.divide(force, area)
    s_bend = ctx.divide(ctx.abs(moment), z_mod)
    return CombinedStress(ctx.add(s_axial, s_bend), ctx.subtract(s_axial, s_bend))

# --- FEM de barra axial, pandeo de placa y precarga de tornillo --------------------------------

@dataclass(frozen=True)
class FemBarResult:
    """Resultado FEM de barra axial 1D: desplazamientos nodales, fuerza y tensión por
    elemento, reacciones en apoyos. Unidades SI (m, N, Pa)."""
    displacements_m: tuple
    element_forces_n: tuple
    element_stresses_pa: tuple
    reactions_n: tuple


def fem_bar_analysis(*, elements: tuple, nodal_forces_n: tuple,
                     fixed_nodes: tuple = ()) -> FemBarResult:
    """FEM de barra axial de 1D (elementos entre nodos consecutivos 0..N).

    Cada elemento es (E_Pa, A_m2, L_m). ``nodal_forces_n`` tiene N+1 entradas (N =
    número de elementos); ``fixed_nodes`` son los nodos con desplazamiento nulo.
    Matriz de rigidez por ensamblaje (k = EA/L), resuelta en Decimal."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "un valor de fuerza por nodo")
    ctx = make_context()
    elems = []
    for e_mod_raw, area_raw, len_raw in elements:
        elems.append((_pos(e_mod_raw, "E del elemento"), _pos(area_raw, "A del elemento"),
                      _pos(len_raw, "L del elemento")))
    forces = [_dec(f, "fuerza nodal") for f in nodal_forces_n]
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.add(node)
    stiff = [[_D(0)] * n_nodes for _ in range(n_nodes)]
    for idx, (e_mod, area, length) in enumerate(elems):
        k = ctx.divide(ctx.multiply(e_mod, area), length)
        stiff[idx][idx] = ctx.add(stiff[idx][idx], k)
        stiff[idx + 1][idx + 1] = ctx.add(stiff[idx + 1][idx + 1], k)
        stiff[idx][idx + 1] = ctx.subtract(stiff[idx][idx + 1], k)
        stiff[idx + 1][idx] = ctx.subtract(stiff[idx + 1][idx], k)
    free = [i for i in range(n_nodes) if i not in fixed]
    disp = [_D(0)] * n_nodes
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        rhs = [forces[i] for i in free]
        sol = _solve(sub, rhs, ctx)
        for node, val in zip(free, sol):
            disp[node] = val
    elem_forces = []
    elem_stresses = []
    for idx, (e_mod, area, length) in enumerate(elems):
        delta = ctx.subtract(disp[idx + 1], disp[idx])
        force = ctx.multiply(ctx.divide(ctx.multiply(e_mod, area), length), delta)
        elem_forces.append(force)
        elem_stresses.append(ctx.divide(force, area))
    reactions = []
    for node in range(n_nodes):
        reactions.append(ctx.subtract(
            sum((ctx.multiply(stiff[node][j], disp[j]) for j in range(n_nodes)), _D(0)),
            forces[node]))
    return FemBarResult(tuple(disp), tuple(elem_forces), tuple(elem_stresses),
                        tuple(reactions))


def plate_buckling_stress_pa(*, youngs_modulus_pa: object, poisson_ratio: object,
                             thickness_m: object, width_m: object,
                             buckling_coeff_k: object = 4) -> Decimal:
    """Tensión crítica de pandeo de placa (compresión uniaxial): σcr = kπ²E/(12(1−ν²))·(t/b)².
    k = 4 placa simplemente apoyada larga (dato por defecto)."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    thick = _pos(thickness_m, "espesor")
    width = _pos(width_m, "ancho")
    kfac = _pos(buckling_coeff_k, "coeficiente de pandeo k")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    ctx = make_context()
    ratio = ctx.divide(thick, width)
    return ctx.divide(ctx.multiply(ctx.multiply(ctx.multiply(kfac, ctx.multiply(decimal_pi(), decimal_pi())),
                                               e_mod), ctx.multiply(ratio, ratio)),
                      ctx.multiply(12, ctx.subtract(1, ctx.multiply(nu, nu))))


@dataclass(frozen=True)
class BoltPreload:
    preload_n: Decimal
    tightening_torque_n_m: Decimal


def bolt_preload(*, tightening_torque_n_m: object = None, preload_n: object = None,
                 nominal_diameter_m: object, nut_factor_k: object = _D("0.2")) -> BoltPreload:
    """Precarga de tornillo: T = K·d·F (K = factor de tuerca como dato, ~0.2 en seco).
    Exactamente uno de (torque, precarga) debe darse; el otro se calcula."""
    if (tightening_torque_n_m is None) == (preload_n is None):
        raise _fail(ControlStatus.INVALID, "dé exactamente uno: par o precarga")
    diam = _pos(nominal_diameter_m, "diámetro nominal")
    kfac = _pos(nut_factor_k, "factor de tuerca K")
    ctx = make_context()
    if tightening_torque_n_m is not None:
        torque = _nonneg(tightening_torque_n_m, "par de apriete")
        preload = ctx.divide(torque, ctx.multiply(kfac, diam))
    else:
        preload = _nonneg(preload_n, "precarga")
        torque = ctx.multiply(ctx.multiply(kfac, diam), preload)
    return BoltPreload(preload, torque)

# --- Tobera cónica: coeficiente de empuje, divergencia y fricción (modelo declarado) ---------
# CF ideal 1D isentrópico (adaptada, Pe dada), factor de divergencia exacto para flujo
# uniforme cónico λ=(1+cosθ)/2 y pérdida por fricción lineal declarada con coeficiente
# como dato (modelo: CF = CF_id·λ·(1 − kf·L_cono/rt)). Sin kf el óptimo es θ=0 trivial.

def _isentropic_pe_pc_from_mach(ctx, mach: Decimal, gamma: Decimal) -> Decimal:
    return ctx.power(ctx.add(1, ctx.multiply(ctx.divide(ctx.subtract(gamma, 1), 2),
                                             ctx.multiply(mach, mach))),
                     ctx.minus(ctx.divide(gamma, ctx.subtract(gamma, 1))))


def conical_nozzle_thrust_coefficient(*, expansion_ratio: object, gamma: object,
                                      pe_over_pc: object) -> Decimal:
    """CF ideal 1D adaptada: √[γ/(γ−1)·(2/(γ+1))^((γ+1)/(γ−1))·(1−(Pe/Pc)^((γ−1)/γ))].
    ε se valida como dato geométrico consistente (vía área-Mach); la fórmula usa Pe/Pc."""
    eps = _pos(expansion_ratio, "relación de expansión")
    g = _pos(gamma, "γ")
    pe_pc = _pos(pe_over_pc, "Pe/Pc")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    if not (0 < pe_pc <= 1):
        raise _fail(ControlStatus.INVALID, "Pe/Pc debe estar en (0, 1]")
    ctx = make_context()
    gm1 = ctx.subtract(g, 1)
    inside = ctx.multiply(ctx.divide(g, gm1),
                          ctx.subtract(1, ctx.power(pe_pc, ctx.divide(gm1, g))))
    coef = ctx.power(ctx.divide(2, ctx.add(g, 1)), ctx.divide(ctx.add(g, 1), gm1))
    return decimal_sqrt(ctx.multiply(inside, coef))


def divergence_factor(*, cone_half_angle_rad: object) -> Decimal:
    """Factor de divergencia de tobera cónica (flujo uniforme): λ = (1+cosθ)/2."""
    theta = _dec(cone_half_angle_rad, "semiángulo del cono")
    ctx = make_context()
    if theta < 0 or theta > decimal_pi():
        raise _fail(ControlStatus.INVALID, "θ en [0, π]")
    return ctx.divide(ctx.add(1, decimal_cos(theta)), 2)


def conical_nozzle_cf(*, expansion_ratio: object, gamma: object, pe_over_pc: object,
                      cone_half_angle_rad: object,
                      friction_coeff: object = 0) -> Decimal:
    """CF cónica declarada: CF_id·λ(θ)·(1 − kf·L_cono/rt), con L_cono/rt de la geometría:
    (√ε−1)/sin θ para θ>0 (en θ=0 el término de fricción se anula por el límite dado
    de longitud cero)."""
    eps = _pos(expansion_ratio, "relación de expansión")
    theta = _nonneg(cone_half_angle_rad, "semiángulo del cono")
    kf = _nonneg(friction_coeff, "coeficiente de fricción kf")
    ctx = make_context()
    cf_id = conical_nozzle_thrust_coefficient(expansion_ratio=eps, gamma=gamma,
                                              pe_over_pc=pe_over_pc)
    lam = divergence_factor(cone_half_angle_rad=theta)
    if theta == 0:
        # L_cono/rt = (√ε−1)/sinθ → ∞ para ε>1: con fricción el CF tiende a 0
        # (un cono de 0° nunca alcanza ε); sin fricción queda CF_id·λ.
        if kf > 0 and eps > 1:
            return _D(0)
        return ctx.multiply(cf_id, lam)
    l_over_rt = ctx.divide(ctx.subtract(decimal_sqrt(eps), 1), decimal_sin(theta))
    fric = ctx.subtract(1, ctx.multiply(kf, l_over_rt))
    if fric <= 0:
        raise _fail(ControlStatus.INVALID, "pérdida por fricción >= 100%: modelo fuera de rango")
    return ctx.multiply(ctx.multiply(cf_id, lam), fric)


def optimum_cone_half_angle_rad(*, expansion_ratio: object, gamma: object,
                                pe_over_pc: object, friction_coeff: object,
                                search_step_deg: object = _D("0.25")) -> Decimal:
    """Barrido del modelo declarado CF(θ) en [0, 45°] con el paso dado; devuelve el
    semiángulo de máximo CF (primer máximo en caso de empate)."""
    eps = _pos(expansion_ratio, "relación de expansión")
    kf = _pos(friction_coeff, "coeficiente de fricción kf")
    step_deg = _pos(search_step_deg, "paso del barrido")
    if step_deg > 45:
        raise _fail(ControlStatus.INVALID, "paso del barrido <= 45 grados")
    ctx = make_context()
    best_theta, best_cf = _D(0), None
    deg = _D(0)
    while deg <= 45:
        theta = ctx.multiply(deg, ctx.divide(decimal_pi(), 180))
        try:
            cf = conical_nozzle_cf(expansion_ratio=eps, gamma=gamma, pe_over_pc=pe_over_pc,
                                   cone_half_angle_rad=theta, friction_coeff=kf)
        except ControlError:
            deg = ctx.add(deg, step_deg)
            continue
        if best_cf is None or cf > best_cf:
            best_theta, best_cf = theta, cf
        deg = ctx.add(deg, step_deg)
    if best_cf is None:
        raise _fail(ControlStatus.UNSUPPORTED, "sin ángulo válido en el barrido")
    return best_theta


# --- Fatiga: Basquin y daño de Miner -----------------------------------------------------------

def basquin_life_cycles(*, stress_amplitude_mpa: object, coefficient_a_mpa: object,
                        exponent_b: object) -> Decimal:
    """Vida Basquin N = (σa/A)^(1/b) con b < 0 (curva S-N σa = A·N^b como dato)."""
    sigma = _pos(stress_amplitude_mpa, "amplitud de tensión")
    coeff = _pos(coefficient_a_mpa, "coeficiente A")
    b_exp = _dec(exponent_b, "exponente b")
    if b_exp >= 0:
        raise _fail(ControlStatus.INVALID, "b debe ser < 0 en Basquin")
    ctx = make_context()
    return ctx.power(ctx.divide(sigma, coeff), ctx.divide(1, b_exp))


@dataclass(frozen=True)
class MinerResult:
    damage: Decimal
    life_fraction_percent: Decimal
    failed: bool


def miner_cumulative_damage(*, blocks: tuple, coefficient_a_mpa: object,
                            exponent_b: object) -> MinerResult:
    """Daño de Miner D = Σ n_i/N_i para bloques (ciclos, σa_MPa) con Basquin dado."""
    if not blocks:
        raise _fail(ControlStatus.INVALID, "sin bloques de carga")
    ctx = make_context()
    damage = _D(0)
    for cycles_raw, stress_raw in blocks:
        cycles = _nonneg(cycles_raw, "ciclos del bloque")
        stress = _pos(stress_raw, "amplitud del bloque")
        life = basquin_life_cycles(stress_amplitude_mpa=stress,
                                   coefficient_a_mpa=coefficient_a_mpa, exponent_b=exponent_b)
        damage = ctx.add(damage, ctx.divide(cycles, life))
    return MinerResult(damage, ctx.multiply(damage, 100), damage >= 1)


# --- Grupo de tornillos (cortante directo + torsor) --------------------------------------------

@dataclass(frozen=True)
class BoltGroupResult:
    bolt_forces_n: tuple
    max_force_n: Decimal


def bolted_joint_shear_group(*, bolt_positions_m: tuple, shear_force_x_n: object,
                             shear_force_y_n: object,
                             torque_n_m: object = 0) -> BoltGroupResult:
    """Fuerza por tornillo: cortante directo uniforme + torsor F_i = T·r_i/Σr² (2D,
    torsor perpendicular al plano, sin levantamento). Posiciones relativas al centroide
    del grupo como datos."""
    if not bolt_positions_m:
        raise _fail(ControlStatus.INVALID, "sin tornillos")
    ctx = make_context()
    positions = [(_dec(x, "x del tornillo"), _dec(y, "y del tornillo"))
                 for x, y in bolt_positions_m]
    fx = _dec(shear_force_x_n, "cortante x")
    fy = _dec(shear_force_y_n, "cortante y")
    torque = _dec(torque_n_m, "torsor")
    n_bolts = len(positions)
    sum_r2 = sum((ctx.add(ctx.multiply(x, x), ctx.multiply(y, y)) for x, y in positions), _D(0))
    if torque != 0 and sum_r2 == 0:
        raise _fail(ControlStatus.INVALID, "torsor con Σr² = 0 (todos en el centroide)")
    forces = []
    for x, y in positions:
        f_direct = (ctx.divide(fx, n_bolts), ctx.divide(fy, n_bolts))
        if torque != 0:
            f_torsion = (ctx.divide(ctx.minus(ctx.multiply(torque, y)), sum_r2),
                         ctx.divide(ctx.multiply(torque, x), sum_r2))
        else:
            f_torsion = (_D(0), _D(0))
        combined = (ctx.add(f_direct[0], f_torsion[0]), ctx.add(f_direct[1], f_torsion[1]))
        forces.append(decimal_sqrt(ctx.add(ctx.multiply(combined[0], combined[0]),
                                           ctx.multiply(combined[1], combined[1]))))
    return BoltGroupResult(tuple(forces), max(forces))

# --- Fatiga espectral: puntos de inflexión y conteo rainflow (3 puntos) -----------------------

@dataclass(frozen=True)
class RainflowCycle:
    """Ciclo contado: rango, media (mismas unidades de la serie) y conteo (1 entero, 0.5 residuo)."""
    range_value: Decimal
    mean_value: Decimal
    count: Decimal


def _turning_points(series: tuple) -> tuple:
    pts = [_dec(v, "valor de la serie") for v in series]
    if len(pts) < 2:
        raise _fail(ControlStatus.INVALID, "serie de menos de 2 puntos")
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        d1 = pts[i] - pts[i - 1]
        d2 = pts[i + 1] - pts[i]
        if (d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0):
            out.append(pts[i])
        elif d1 == 0 and pts[i] != out[-1]:
            # Meseta: conservar un solo extremo (el último distinto).
            if len(out) < i + 1:
                out.append(pts[i])
    if pts[-1] != out[-1]:
        out.append(pts[-1])
    return tuple(out)


def rainflow_cycles(series: tuple) -> tuple:
    """Conteo rainflow de 3 puntos (Downling): ciclos completos interiores y medios
    ciclos residuales, sobre los puntos de inflexión de la serie."""
    ctx = make_context()
    stack = []
    cycles = []

    def record(a, b, count):
        cycles.append(RainflowCycle(ctx.abs(ctx.subtract(b, a)),
                                    ctx.divide(ctx.add(a, b), 2), count))

    for point in _turning_points(series):
        stack.append(point)
        while len(stack) >= 3:
            x_rng = ctx.abs(ctx.subtract(stack[-1], stack[-2]))
            y_rng = ctx.abs(ctx.subtract(stack[-2], stack[-3]))
            if x_rng < y_rng:
                break
            if len(stack) == 3:
                record(stack[0], stack[1], _D("0.5"))
                stack.pop(0)
            else:
                record(stack[-3], stack[-2], _D(1))
                last = stack.pop()
                stack.pop()
                stack.pop()
                stack.append(last)
    while len(stack) > 1:
        record(stack[0], stack[1], _D("0.5"))
        stack.pop(0)
    return tuple(cycles)


def rainflow_miner_damage(*, series: tuple, coefficient_a_mpa: object,
                          exponent_b: object) -> MinerResult:
    """Daño de Miner directo desde la serie: ciclos rainflow con σa = rango/2."""
    cycles = rainflow_cycles(series)
    blocks = tuple((cyc.count, ctx_half(cyc.range_value)) for cyc in cycles if cyc.count > 0)
    return miner_cumulative_damage(blocks=blocks, coefficient_a_mpa=coefficient_a_mpa,
                                   exponent_b=exponent_b)


def ctx_half(v: Decimal) -> Decimal:
    return v / 2


# --- FEM de viga de Euler-Bernoulli ------------------------------------------------------------

@dataclass(frozen=True)
class FemBeamResult:
    displacements_m: tuple
    rotations_rad: tuple
    element_end_moments_n_m: tuple
    reactions: tuple


def fem_beam_analysis(*, elements: tuple, nodal_loads: tuple,
                      supports: tuple, extreme_fiber_m: object = None,
                      element_uniform_loads_n_m: tuple = ()) -> FemBeamResult:
    """FEM de viga de Euler-Bernoulli con cargas nodales.

    Elementos (E_Pa, I_m4, L_m) entre nodos consecutivos; ``nodal_loads`` son pares
    (Fy_N, M_N·m) por nodo (v positiva hacia arriba, θ = dv/dx, momento conjugado a θ);
    ``supports`` son pares (fix_v, fix_theta) booleanos por nodo. Sin carga distribuida
    (limitación declarada: usar mallas finas o cargas equivalentes del usuario)."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(nodal_loads) != n_nodes or len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "un apoyo y una carga por nodo")
    ctx = make_context()
    elems = [(_pos(e, "E"), _pos(i_m4, "I"), _pos(l, "L")) for e, i_m4, l in elements]
    loads = [(_dec(fy, "carga Fy"), _dec(m, "momento nodal")) for fy, m in nodal_loads]
    for fix_v, fix_t in supports:
        if not isinstance(fix_v, bool) or not isinstance(fix_t, bool):
            raise _fail(ControlStatus.INVALID, "apoyos: pares de booleanos (fix_v, fix_theta)")
    ndof = 2 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    for idx, (e_mod, inertia, length) in enumerate(elems):
        b = 0
        dofs = (2 * idx, 2 * idx + 1, 2 * idx + 2, 2 * idx + 3)
        ei = ctx.multiply(e_mod, inertia)
        l2 = ctx.multiply(length, length)
        l3 = ctx.multiply(l2, length)
        ke = [[ctx.divide(ctx.multiply(12, ei), l3),
               ctx.divide(ctx.multiply(6, ei), l2),
               ctx.divide(ctx.multiply(-12, ei), l3),
               ctx.divide(ctx.multiply(6, ei), l2)],
              [ctx.divide(ctx.multiply(6, ei), l2),
               ctx.divide(ctx.multiply(4, ei), length),
               ctx.divide(ctx.multiply(-6, ei), l2),
               ctx.divide(ctx.multiply(2, ei), length)],
              [ctx.divide(ctx.multiply(-12, ei), l3),
               ctx.divide(ctx.multiply(-6, ei), l2),
               ctx.divide(ctx.multiply(12, ei), l3),
               ctx.divide(ctx.multiply(-6, ei), l2)],
              [ctx.divide(ctx.multiply(6, ei), l2),
               ctx.divide(ctx.multiply(2, ei), length),
               ctx.divide(ctx.multiply(-6, ei), l2),
               ctx.divide(ctx.multiply(4, ei), length)]]
        for a in range(4):
            for bb in range(4):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
    rhs_all = []
    for fy, m in loads:
        rhs_all.extend([fy, m])
    if element_uniform_loads_n_m:
        if len(element_uniform_loads_n_m) != len(elems):
            raise _fail(ControlStatus.INVALID, "una carga uniforme por elemento")
        for idx, q_raw in enumerate(element_uniform_loads_n_m):
            q_load = _dec(q_raw, "carga uniforme")
            length = elems[idx][2]
            f_eq = [ctx.divide(ctx.multiply(q_load, length), 2),
                    ctx.divide(ctx.multiply(q_load, ctx.multiply(length, length)), 12),
                    ctx.divide(ctx.multiply(q_load, length), 2),
                    ctx.minus(ctx.divide(ctx.multiply(q_load, ctx.multiply(length, length)), 12))]
            for a in range(4):
                rhs_all[2 * idx + a] = ctx.add(rhs_all[2 * idx + a], f_eq[a])
    fixed = set()
    for node, (fix_v, fix_t) in enumerate(supports):
        if fix_v:
            fixed.add(2 * node)
        if fix_t:
            fixed.add(2 * node + 1)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    end_moments = []
    for idx, (e_mod, inertia, length) in enumerate(elems):
        dofs = (2 * idx, 2 * idx + 1, 2 * idx + 2, 2 * idx + 3)
        local = [disp[d] for d in dofs]
        ei = ctx.multiply(e_mod, inertia)
        l2 = ctx.multiply(length, length)
        l3 = ctx.multiply(l2, length)
        ke_row_start = [ctx.divide(ctx.multiply(6, ei), l2),
                        ctx.divide(ctx.multiply(4, ei), length),
                        ctx.divide(ctx.multiply(-6, ei), l2),
                        ctx.divide(ctx.multiply(2, ei), length)]
        ke_row_end = [ctx.divide(ctx.multiply(6, ei), l2),
                      ctx.divide(ctx.multiply(2, ei), length),
                      ctx.divide(ctx.multiply(-6, ei), l2),
                      ctx.divide(ctx.multiply(4, ei), length)]
        m_start = sum((ctx.multiply(ke_row_start[k], local[k]) for k in range(4)), _D(0))
        m_end = sum((ctx.multiply(ke_row_end[k], local[k]) for k in range(4)), _D(0))
        if element_uniform_loads_n_m:
            q_load = _dec(element_uniform_loads_n_m[idx], "carga uniforme")
            ql2_12 = ctx.divide(ctx.multiply(q_load, l2), 12)
            m_start = ctx.subtract(m_start, ql2_12)
            m_end = ctx.add(m_end, ql2_12)
        end_moments.append((m_start, m_end))
    return FemBeamResult(
        tuple(disp[0::2]), tuple(disp[1::2]), tuple(end_moments), reactions)


def beam_max_bending_stress_pa(result: FemBeamResult, *, extreme_fiber_m: object,
                               inertia_m4: object) -> Decimal:
    """Tensión flectora máxima en extremos de elemento: σ = |M|·c/I (con M de FEM)."""
    c_fiber = _pos(extreme_fiber_m, "fibra extrema c")
    inertia = _pos(inertia_m4, "inercia I")
    ctx = make_context()
    moments = [ctx.abs(m) for pair in result.element_end_moments_n_m for m in pair]
    if not moments:
        raise _fail(ControlStatus.INVALID, "sin momentos en el resultado")
    return ctx.divide(ctx.multiply(max(moments), c_fiber), inertia)


# --- FEM 2D de tensiones planas (triángulo CST) ------------------------------------------------

@dataclass(frozen=True)
class FemTriangleResult:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple


def fem_triangles_plane_stress(*, nodes: tuple, elements: tuple, thickness_m: object,
                               youngs_modulus_pa: object, poisson_ratio: object,
                               nodal_forces_n: tuple,
                               fixed_nodes: tuple = (),
                               fixed_dofs: tuple = ()) -> FemTriangleResult:
    """FEM 2D de tensiones planas con triángulos CST (3 nodos).

    ``nodes``: pares (x,y) en metros. ``elements``: ternas de índices de nodo.
    ``nodal_forces_n``: pares (Fx,Fy) por nodo. ``fixed_nodes``: nodos totalmente
    fijos. Material único (E, ν) para toda la malla. Tensión constante por elemento."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    thick = _pos(thickness_m, "espesor")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = [_vec2_dec(p) for p in nodes]
    ctx = make_context()
    denom = ctx.subtract(1, ctx.multiply(nu, nu))
    dmat = [[ctx.divide(e_mod, denom), ctx.divide(ctx.multiply(e_mod, nu), denom), _D(0)],
            [ctx.divide(ctx.multiply(e_mod, nu), denom), ctx.divide(e_mod, denom), _D(0)],
            [_D(0), _D(0), ctx.divide(ctx.multiply(e_mod, ctx.subtract(1, nu)), ctx.multiply(2, denom))]]
    ndof = 2 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []
    for tri in elements:
        if len(tri) != 3:
            raise _fail(ControlStatus.INVALID, "elemento triangular de 3 nodos")
        idx = []
        for node in tri:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        (x1, y1), (x2, y2), (x3, y3) = pts[idx[0]], pts[idx[1]], pts[idx[2]]
        two_a = ctx.subtract(ctx.add(ctx.multiply(x2, y3), ctx.add(ctx.multiply(x3, y1), ctx.multiply(x1, y2))),
                             ctx.add(ctx.multiply(x3, y2), ctx.add(ctx.multiply(x1, y3), ctx.multiply(x2, y1))))
        if two_a == 0:
            raise _fail(ControlStatus.INVALID, "elemento degenerado (área 0)")
        # b_i, c_i del CST: b1=y2-y3, b2=y3-y1, b3=y1-y2 (cíclico con x).
        b = (ctx.subtract(y2, y3), ctx.subtract(y3, y1), ctx.subtract(y1, y2))
        cvec = (ctx.subtract(x3, x2), ctx.subtract(x1, x3), ctx.subtract(x2, x1))
        area = ctx.divide(ctx.abs(two_a), 2)
        bmat = [[_D(0)] * 6 for _ in range(3)]
        for k in range(3):
            bmat[0][2 * k] = ctx.divide(b[k], two_a)
            bmat[1][2 * k + 1] = ctx.divide(cvec[k], two_a)
            bmat[2][2 * k] = ctx.divide(cvec[k], two_a)
            bmat[2][2 * k + 1] = ctx.divide(b[k], two_a)
        ke = [[_D(0)] * 6 for _ in range(6)]
        for a in range(6):
            for bb in range(6):
                acc = _D(0)
                for i in range(3):
                    for j in range(3):
                        acc = ctx.add(acc, ctx.multiply(ctx.multiply(bmat[i][a], dmat[i][j]),
                                                        bmat[j][bb]))
                ke[a][bb] = ctx.multiply(ctx.multiply(thick, area), acc)
        dofs = []
        for node in idx:
            dofs.extend([2 * node, 2 * node + 1])
        for a in range(6):
            for bb in range(6):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((idx, bmat, dofs))
    rhs_all = []
    for fx_raw, fy_raw in nodal_forces_n:
        rhs_all.extend([_dec(fx_raw, "Fx"), _dec(fy_raw, "Fy")])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([2 * node, 2 * node + 1])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(2 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for _idx, bmat, dofs in elem_data:
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(6)), _D(0))
                  for i in range(3)]
        stress = [sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(3)), _D(0))
                  for i in range(3)]
        stresses.append(tuple(stress))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_pairs = tuple((disp[2 * i], disp[2 * i + 1]) for i in range(n_nodes))
    return FemTriangleResult(disp_pairs, tuple(stresses), reactions)


def _vec2_dec(value: object) -> tuple:
    v = tuple(_dec(x, "coordenada") for x in value)
    if len(v) != 2:
        raise _fail(ControlStatus.INVALID, "nodo: 2 coordenadas")
    return v

# --- FEM 2D Q4 (bilinear) de tensiones planas y conducción térmica 1D --------------------------

@dataclass(frozen=True)
class FemQuadResult:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple


def fem_quads_plane_stress(*, nodes: tuple, elements: tuple, thickness_m: object,
                           youngs_modulus_pa: object, poisson_ratio: object,
                           nodal_forces_n: tuple,
                           fixed_nodes: tuple = (),
                           fixed_dofs: tuple = ()) -> FemQuadResult:
    """FEM 2D de tensiones planas con cuadriláteros Q4 bilineales (Gauss 2×2).

    Nodos y elementos en orden antihorario local (−1,−1),(1,−1),(1,1),(−1,1).
    Tensiones recuperadas en el centroide del elemento. Resto de convenciones como
    en ``fem_triangles_plane_stress``."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    thick = _pos(thickness_m, "espesor")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = [_vec2_dec(p) for p in nodes]
    ctx = make_context()
    denom = ctx.subtract(1, ctx.multiply(nu, nu))
    dmat = [[ctx.divide(e_mod, denom), ctx.divide(ctx.multiply(e_mod, nu), denom), _D(0)],
            [ctx.divide(ctx.multiply(e_mod, nu), denom), ctx.divide(e_mod, denom), _D(0)],
            [_D(0), _D(0), ctx.divide(ctx.multiply(e_mod, ctx.subtract(1, nu)), ctx.multiply(2, denom))]]
    ndof = 2 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    gauss = ctx.divide(1, decimal_sqrt(3))
    gauss_pts = [(ctx.minus(gauss), ctx.minus(gauss)), (gauss, ctx.minus(gauss)),
                 (gauss, gauss), (ctx.minus(gauss), gauss)]
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    elem_data = []
    for quad in elements:
        if len(quad) != 4:
            raise _fail(ControlStatus.INVALID, "elemento cuadrilátero de 4 nodos")
        idx = []
        for node in quad:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([2 * node, 2 * node + 1])
        ke = [[_D(0)] * 8 for _ in range(8)]

        def b_at(xi, eta, coords=coords):
            dn_dxi, dn_deta = [], []
            for sx, sy in corners:
                dn_dxi.append(ctx.multiply(_D("0.25") * sx, ctx.add(1, ctx.multiply(sy, eta))))
                dn_deta.append(ctx.multiply(_D("0.25") * sy, ctx.add(1, ctx.multiply(sx, xi))))
            dx_dxi = sum((ctx.multiply(dn_dxi[k], coords[k][0]) for k in range(4)), _D(0))
            dy_dxi = sum((ctx.multiply(dn_dxi[k], coords[k][1]) for k in range(4)), _D(0))
            dx_deta = sum((ctx.multiply(dn_deta[k], coords[k][0]) for k in range(4)), _D(0))
            dy_deta = sum((ctx.multiply(dn_deta[k], coords[k][1]) for k in range(4)), _D(0))
            det = ctx.subtract(ctx.multiply(dx_dxi, dy_deta), ctx.multiply(dy_dxi, dx_deta))
            if det == 0:
                raise _fail(ControlStatus.INVALID, "elemento degenerado (Jacobiano 0)")
            bmat = [[_D(0)] * 8 for _ in range(3)]
            for k in range(4):
                dn_dx = ctx.divide(ctx.subtract(ctx.multiply(dy_deta, dn_dxi[k]),
                                                ctx.multiply(dy_dxi, dn_deta[k])), det)
                dn_dy = ctx.divide(ctx.subtract(ctx.multiply(dx_dxi, dn_deta[k]),
                                                ctx.multiply(dx_deta, dn_dxi[k])), det)
                bmat[0][2 * k] = dn_dx
                bmat[1][2 * k + 1] = dn_dy
                bmat[2][2 * k] = dn_dy
                bmat[2][2 * k + 1] = dn_dx
            return bmat, ctx.abs(det)

        for xi, eta in gauss_pts:
            bmat, detj = b_at(xi, eta, coords)
            for a in range(8):
                for bb in range(8):
                    acc = _D(0)
                    for i in range(3):
                        for j in range(3):
                            acc = ctx.add(acc, ctx.multiply(ctx.multiply(bmat[i][a], dmat[i][j]),
                                                            bmat[j][bb]))
                    ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(ctx.multiply(thick, detj), acc))
        for a in range(8):
            for bb in range(8):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((dofs, b_at, coords))
    rhs_all = []
    for fx_raw, fy_raw in nodal_forces_n:
        rhs_all.extend([_dec(fx_raw, "Fx"), _dec(fy_raw, "Fy")])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([2 * node, 2 * node + 1])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(2 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, b_at, coords in elem_data:
        bmat, _detj = b_at(_D(0), _D(0), coords)
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(8)), _D(0))
                  for i in range(3)]
        stresses.append(tuple(
            sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(3)), _D(0))
            for i in range(3)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_pairs = tuple((disp[2 * i], disp[2 * i + 1]) for i in range(n_nodes))
    return FemQuadResult(disp_pairs, tuple(stresses), reactions)


@dataclass(frozen=True)
class FemThermalResult:
    temperatures_k: tuple
    element_heat_flux_w_m2: tuple


def fem_thermal_bar_1d(*, elements: tuple, nodal_heat_sources_w: tuple,
                       fixed_temperatures_k: tuple = (),
                       convection_bc: tuple = ()) -> FemThermalResult:
    """FEM de conducción térmica estacionaria 1D (barra axial).

    Elementos (k_W_mK, A_m2, L_m) entre nodos consecutivos. Fuentes de calor nodales
    en W (positivas entrando). ``fixed_temperatures_k``: pares (nodo, T). BC de
    convección: ternas (nodo, hA_W_K, T_inf) que añaden hA·T al sistema y hA·T_inf
    al lado derecho. Flujos por elemento q'' = −k·dT/dx (constante por elemento)."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(nodal_heat_sources_w) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuente de calor por nodo")
    ctx = make_context()
    elems = [(_pos(k, "k"), _pos(a, "A"), _pos(l, "L")) for k, a, l in elements]
    sources = [_dec(q, "fuente de calor") for q in nodal_heat_sources_w]
    stiff = [[_D(0)] * n_nodes for _ in range(n_nodes)]
    ks = []
    for idx, (k_cond, area, length) in enumerate(elems):
        g = ctx.divide(ctx.multiply(k_cond, area), length)
        ks.append(g)
        stiff[idx][idx] = ctx.add(stiff[idx][idx], g)
        stiff[idx + 1][idx + 1] = ctx.add(stiff[idx + 1][idx + 1], g)
        stiff[idx][idx + 1] = ctx.subtract(stiff[idx][idx + 1], g)
        stiff[idx + 1][idx] = ctx.subtract(stiff[idx + 1][idx], g)
    rhs = list(sources)
    for node, ha_raw, t_inf_raw in convection_bc:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo de convección fuera de rango: {node}")
        ha = _nonneg(ha_raw, "hA")
        t_inf = _dec(t_inf_raw, "T_inf")
        stiff[node][node] = ctx.add(stiff[node][node], ha)
        rhs[node] = ctx.add(rhs[node], ctx.multiply(ha, t_inf))
    temps = [_D(0)] * n_nodes
    fixed = {}
    for node, t_raw in fixed_temperatures_k:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed[node] = _dec(t_raw, "temperatura fija")
    for node, val in fixed.items():
        temps[node] = val
    free = [i for i in range(n_nodes) if i not in fixed]
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        adj_rhs = []
        for i in free:
            adj = rhs[i]
            for j, val in fixed.items():
                adj = ctx.subtract(adj, ctx.multiply(stiff[i][j], val))
            adj_rhs.append(adj)
        sol = _solve(sub, adj_rhs, ctx)
        for node, val in zip(free, sol):
            temps[node] = val
    fluxes = []
    for idx, (k_cond, _area, length) in enumerate(elems):
        grad = ctx.divide(ctx.subtract(temps[idx + 1], temps[idx]), length)
        fluxes.append(ctx.minus(ctx.multiply(k_cond, grad)))
    return FemThermalResult(tuple(temps), tuple(fluxes))

@dataclass(frozen=True)
class FemThermalPlate2dResult:
    temperatures_k: tuple
    dirichlet_reactions_w: tuple
    total_generated_w: float
    total_reaction_w: float


def _thermal_plate2d_system(nx, ny, dx, dy, kcond, thick, qvol):
    """Ensambla rigidez Q4 y carga por generación uniforme (float)."""
    nxn, nyn = nx + 1, ny + 1
    n_nodes = nxn * nyn

    def nid(i, j):
        return j * nxn + i

    stiff = [[0.0] * n_nodes for _ in range(n_nodes)]
    load = [0.0] * n_nodes
    a2, b2 = dx * dx, dy * dy
    s_sum = a2 + b2
    factor = kcond * thick / (6.0 * dx * dy)
    ke = [[factor * 2.0 * s_sum, factor * (a2 - 2.0 * b2),
           -factor * s_sum, factor * (b2 - 2.0 * a2)],
          [factor * (a2 - 2.0 * b2), factor * 2.0 * s_sum,
           factor * (b2 - 2.0 * a2), -factor * s_sum],
          [-factor * s_sum, factor * (b2 - 2.0 * a2),
           factor * 2.0 * s_sum, factor * (a2 - 2.0 * b2)],
          [factor * (b2 - 2.0 * a2), -factor * s_sum,
           factor * (a2 - 2.0 * b2), factor * 2.0 * s_sum]]
    elem_load = qvol * thick * dx * dy / 4.0
    for j in range(ny):
        for i in range(nx):
            nodes = [nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)]
            for a in range(4):
                load[nodes[a]] += elem_load
                for b in range(4):
                    stiff[nodes[a]][nodes[b]] += ke[a][b]
    return stiff, load

def fem_thermal_plate_2d(*, nx: int, ny: int, dx_m: object, dy_m: object,
                         conductivity_w_mk: object, thickness_m: object,
                         dirichlet_temperatures_k: tuple = (),
                         volumetric_heat_w_m3: object = 0,
                         convection_bc: tuple = (),
                         radiation_bc: tuple = (),
                         edge_convection_bc: tuple = (),
                         edge_radiation_bc: tuple = ()
                         ) -> FemThermalPlate2dResult:
    """FEM térmico 2D estacionario de placa con elementos Q4 bilineales
    en malla rectangular (float declarado, como el FEM de viga del
    módulo): conducción k·∇²T + q''' = 0 con T de Dirichlet en nodos
    dados (i, j, T) y lados libres adiabáticos; conductividad y espesor
    uniformes. Devuelve temperaturas por filas (j) y reacciones en los
    nodos de Dirichlet. Acotado a nx, ny ≤ 20 (sistema denso)."""
    if isinstance(nx, bool) or not isinstance(nx, int) or not 1 <= nx <= 20:
        raise _fail(ControlStatus.INVALID, "nx: entero en [1, 20]")
    if isinstance(ny, bool) or not isinstance(ny, int) or not 1 <= ny <= 20:
        raise _fail(ControlStatus.INVALID, "ny: entero en [1, 20]")
    dx = float(_pos(dx_m, "paso x"))
    dy = float(_pos(dy_m, "paso y"))
    kcond = float(_pos(conductivity_w_mk, "conductividad"))
    thick = float(_pos(thickness_m, "espesor"))
    qvol = float(_dec(volumetric_heat_w_m3, "generación volumétrica"))
    nxn, nyn = nx + 1, ny + 1
    n_nodes = nxn * nyn

    def nid(i, j):
        return j * nxn + i

    fixed = {}
    for entry in dirichlet_temperatures_k:
        try:
            i, j, t_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "Dirichlet: tupla (i, j, T)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo Dirichlet fuera de rango: {entry!r}")
        if nid(i, j) in fixed:
            raise _fail(ControlStatus.INVALID, f"nodo Dirichlet duplicado: {entry!r}")
        fixed[nid(i, j)] = float(_dec(t_raw, "temperatura Dirichlet"))
    stiff, load = _thermal_plate2d_system(nx, ny, dx, dy, kcond, thick, qvol)

    def _node_area(i, j):
        return dx * (0.5 if i in (0, nx) else 1.0) \
            * dy * (0.5 if j in (0, ny) else 1.0)

    sigma_rad = 5.670374419e-8  # W/m²K⁴ (constante SI exacta)
    seen_cv = set()
    for entry in convection_bc:
        try:
            i, j, h_raw, tinf_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "convección: tupla (i, j, h, Tinf)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo de convección fuera de rango: {entry!r}")
        if nid(i, j) in seen_cv:
            raise _fail(ControlStatus.INVALID, f"nodo de convección duplicado: {entry!r}")
        seen_cv.add(nid(i, j))
        h_conv = float(_nonneg(h_raw, "h de convección"))
        tinf = float(_dec(tinf_raw, "Tinf de convección"))
        area_n = _node_area(i, j)
        stiff[nid(i, j)][nid(i, j)] += h_conv * area_n
        load[nid(i, j)] += h_conv * area_n * tinf
    radiation = {}
    for entry in radiation_bc:
        try:
            i, j, eps_raw, tsur_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "radiación: tupla (i, j, ε, Tsur)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo de radiación fuera de rango: {entry!r}")
        if nid(i, j) in radiation:
            raise _fail(ControlStatus.INVALID, f"nodo de radiación duplicado: {entry!r}")
        eps = float(_dec(eps_raw, "emisividad"))
        tsur = float(_dec(tsur_raw, "T de alrededores"))
        if not 0.0 <= eps <= 1.0 or tsur < 0.0:
            raise _fail(ControlStatus.INVALID, "radiación: ε en [0,1] y Tsur >= 0")
        radiation[nid(i, j)] = (eps, tsur, _node_area(i, j))
    # BC laterales continuas por arista (capa 106): segmentos de borde
    # con matriz consistente (h·L·t/6)[[2,1],[1,2]] y carga h·L·t·Tinf/2.
    def _edge_segments(edge_name):
        if edge_name == "left":
            return [(nid(0, j), nid(0, j + 1), dy) for j in range(ny)]
        if edge_name == "right":
            return [(nid(nx, j), nid(nx, j + 1), dy) for j in range(ny)]
        if edge_name == "bottom":
            return [(nid(i, 0), nid(i + 1, 0), dx) for i in range(nx)]
        if edge_name == "top":
            return [(nid(i, ny), nid(i + 1, ny), dx) for i in range(nx)]
        raise _fail(ControlStatus.INVALID, f"arista desconocida: {edge_name!r}")

    edge_rad_segments = []
    seen_edges = set()
    edge_conv_tempdep = []
    for entry in edge_convection_bc:
        try:
            _parts = tuple(entry)
        except TypeError:
            raise _fail(ControlStatus.INVALID,
                        "convección lateral: tupla (arista, h, Tinf[, h_por_segmento])")
        if len(_parts) == 3:
            edge_name, h_raw, tinf_raw = _parts
            coeffs_raw = None
            exp_raw = None
        elif len(_parts) == 4:
            edge_name, h_raw, tinf_raw, coeffs_raw = _parts
            exp_raw = None
        elif len(_parts) == 5:
            edge_name, h_raw, tinf_raw, coeffs_raw, exp_raw = _parts
        else:
            raise _fail(ControlStatus.INVALID,
                        "convección lateral: tupla (arista, h, Tinf[, h_por_segmento[, exp]])")
        if edge_name in seen_edges:
            raise _fail(ControlStatus.INVALID,
                        f"arista de convección duplicada: {edge_name!r}")
        seen_edges.add(edge_name)
        h_conv = float(_nonneg(h_raw, "h lateral"))
        tinf = float(_dec(tinf_raw, "Tinf lateral"))
        segs_e = _edge_segments(edge_name)
        if coeffs_raw is None:
            coeffs_e = [h_conv] * len(segs_e)
        else:
            coeffs_e = [float(_nonneg(v, "h por segmento"))
                        for v in tuple(coeffs_raw)]
            if len(coeffs_e) != len(segs_e):
                raise _fail(ControlStatus.INVALID,
                            "h por segmento: una por segmento de la arista")
        exp_e = 0.0 if exp_raw is None else float(_nonneg(exp_raw, "exponente h(T)"))
        if exp_e > 0 and tinf <= 0:
            raise _fail(ControlStatus.INVALID, "h(T) requiere Tinf > 0")
        for (na, nb, seg_len), h_i in zip(segs_e, coeffs_e):
            if exp_e > 0:
                edge_conv_tempdep.append((na, nb, seg_len, h_i, tinf, exp_e))
                continue
            factor = h_i * seg_len * thick / 6.0
            stiff[na][na] += 2.0 * factor
            stiff[nb][nb] += 2.0 * factor
            stiff[na][nb] += factor
            stiff[nb][na] += factor
            half_load = h_i * seg_len * thick * tinf / 2.0
            load[na] += half_load
            load[nb] += half_load
    for entry in edge_radiation_bc:
        try:
            _parts = tuple(entry)
        except TypeError:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: tupla (arista, ε, Tsur[, ε_por_segmento])")
        if len(_parts) == 3:
            edge_name, eps_raw, tsur_raw = _parts
            coeffs_raw = None
            exp_raw = None
        elif len(_parts) == 4:
            edge_name, eps_raw, tsur_raw, coeffs_raw = _parts
            exp_raw = None
        elif len(_parts) == 5:
            edge_name, eps_raw, tsur_raw, coeffs_raw, exp_raw = _parts
        else:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: tupla (arista, ε, Tsur[, ε_por_segmento[, exp]])")
        if any(s[0] == edge_name for s in edge_rad_segments):
            raise _fail(ControlStatus.INVALID,
                        f"arista de radiación duplicada: {edge_name!r}")
        eps = float(_dec(eps_raw, "emisividad lateral"))
        tsur = float(_dec(tsur_raw, "T alrededores lateral"))
        if not 0.0 <= eps <= 1.0 or tsur < 0.0:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: ε en [0,1] y Tsur >= 0")
        segs_e = _edge_segments(edge_name)
        if coeffs_raw is None:
            coeffs_e = [eps] * len(segs_e)
        else:
            coeffs_e = [float(_dec(v, "emisividad por segmento"))
                        for v in tuple(coeffs_raw)]
            if len(coeffs_e) != len(segs_e) \
                    or any(not 0.0 <= v <= 1.0 for v in coeffs_e):
                raise _fail(ControlStatus.INVALID,
                            "ε por segmento: una por segmento en [0,1]")
        exp_e = 0.0 if exp_raw is None else float(_nonneg(exp_raw, "exponente ε(T)"))
        if exp_e > 0 and tsur <= 0:
            raise _fail(ControlStatus.INVALID, "ε(T) requiere Tsur > 0")
        for (na, nb, seg_len), eps_i in zip(segs_e, coeffs_e):
            edge_rad_segments.append((edge_name, na, nb, seg_len, eps_i, tsur, exp_e))
    temps = [0.0] * n_nodes
    for node, val in fixed.items():
        temps[node] = val
    for node, (_eps, tsur, _area) in radiation.items():
        temps[node] = fixed.get(node, tsur)
    for _ename, na, nb, _seg_len, _eps_e, tsur_e, _exp_e in edge_rad_segments:
        temps[na] = fixed.get(na, tsur_e)
        temps[nb] = fixed.get(nb, tsur_e)
    free = [i for i in range(n_nodes) if i not in fixed]

    def _solve_linear_with(stiff_m, load_v):
        sub = [[stiff_m[i][j] for j in free] for i in free]
        rhs = []
        for i in free:
            adj = load_v[i]
            for j_node, val in fixed.items():
                adj -= stiff_m[i][j_node] * val
            rhs.append(adj)
        sol = _solve_linear_float(sub, rhs)
        for node, val in zip(free, sol):
            temps[node] = val

    if free and (radiation or edge_rad_segments or edge_conv_tempdep):
        converged = False
        for _it in range(100):
            stiff_r = [row[:] for row in stiff]
            load_r = list(load)
            for node, (eps, tsur, area_n) in radiation.items():
                tc = temps[node]
                h_rad = eps * sigma_rad * (tc + tsur) * (tc * tc + tsur * tsur)
                stiff_r[node][node] += h_rad * area_n
                load_r[node] += h_rad * area_n * tsur
            for _ename, na, nb, seg_len, eps_e, tsur_e, exp_e in edge_rad_segments:
                t_mean = 0.5 * (temps[na] + temps[nb])
                h_rad_e = eps_e * sigma_rad * (t_mean + tsur_e) \
                    * (t_mean * t_mean + tsur_e * tsur_e)
                factor_e = h_rad_e * seg_len * thick / 6.0
                stiff_r[na][na] += 2.0 * factor_e
                stiff_r[nb][nb] += 2.0 * factor_e
                stiff_r[na][nb] += factor_e
                stiff_r[nb][na] += factor_e
                half_load_e = h_rad_e * seg_len * thick * tsur_e / 2.0
                load_r[na] += half_load_e
                load_r[nb] += half_load_e
            for na, nb, seg_len, h_i, tinf_e, exp_e in edge_conv_tempdep:
                tm = 0.5 * (temps[na] + temps[nb])
                h_t = h_i * (max(tm, 0.0) / tinf_e) ** exp_e
                factor_t = h_t * seg_len * thick / 6.0
                stiff_r[na][na] += 2.0 * factor_t
                stiff_r[nb][nb] += 2.0 * factor_t
                stiff_r[na][nb] += factor_t
                stiff_r[nb][na] += factor_t
                half_load_t = h_t * seg_len * thick * tinf_e / 2.0
                load_r[na] += half_load_t
                load_r[nb] += half_load_t
            prev = list(temps)
            _solve_linear_with(stiff_r, load_r)
            if max(abs(temps[i] - prev[i]) for i in free) < 1e-10:
                converged = True
                break
        if not converged:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "radiación: Picard no converge en 100 iteraciones")
    elif free:
        _solve_linear_with(stiff, load)
    stiff_r = [row[:] for row in stiff]
    load_r = list(load)
    for node, (eps, tsur, area_n) in radiation.items():
        tc = temps[node]
        h_rad = eps * sigma_rad * (tc + tsur) * (tc * tc + tsur * tsur)
        stiff_r[node][node] += h_rad * area_n
        load_r[node] += h_rad * area_n * tsur
    for _ename, na, nb, seg_len, eps_e, tsur_e, exp_e in edge_rad_segments:
        tm = 0.5 * (temps[na] + temps[nb])
        h_rad_e = eps_e * sigma_rad * (tm + tsur_e) * (tm * tm + tsur_e * tsur_e)
        if exp_e > 0:
            h_rad_e *= (max(tm, 0.0) / tsur_e) ** exp_e
        factor_e = h_rad_e * seg_len * thick / 6.0
        stiff_r[na][na] += 2.0 * factor_e
        stiff_r[nb][nb] += 2.0 * factor_e
        stiff_r[na][nb] += factor_e
        stiff_r[nb][na] += factor_e
        half_load_e = h_rad_e * seg_len * thick * tsur_e / 2.0
        load_r[na] += half_load_e
        load_r[nb] += half_load_e
    for na, nb, seg_len, h_i, tinf_e, exp_e in edge_conv_tempdep:
        tm = 0.5 * (temps[na] + temps[nb])
        h_t = h_i * (max(tm, 0.0) / tinf_e) ** exp_e
        factor_t = h_t * seg_len * thick / 6.0
        stiff_r[na][na] += 2.0 * factor_t
        stiff_r[nb][nb] += 2.0 * factor_t
        stiff_r[na][nb] += factor_t
        stiff_r[nb][na] += factor_t
        half_load_t = h_t * seg_len * thick * tinf_e / 2.0
        load_r[na] += half_load_t
        load_r[nb] += half_load_t
    reactions = []
    total_reaction = 0.0
    for node in sorted(fixed):
        r = sum(stiff_r[node][j] * temps[j] for j in range(n_nodes)) - load_r[node]
        reactions.append(((node % nxn, node // nxn), r))
        total_reaction += r
    total_generated = qvol * thick * (nx * dx) * (ny * dy)
    rows = tuple(tuple(temps[nid(i, j)] for i in range(nxn))
                 for j in range(nyn))
    return FemThermalPlate2dResult(rows, tuple(reactions), total_generated,
                                   total_reaction)

@dataclass(frozen=True)
class FemThermalPlate2dTransientResult:
    temperatures_k: tuple
    peak_temperatures_k: tuple
    steps_executed: int
    total_generated_w: float
    final_reactions_w: tuple
    total_final_reaction_w: float


def fem_thermal_plate_2d_transient(*, nx: int, ny: int, dx_m: object,
                                   dy_m: object, conductivity_w_mk: object,
                                   thickness_m: object,
                                   density_kg_m3: object,
                                   specific_heat_j_kg_k: object,
                                   initial_temperatures_k: tuple,
                                   dirichlet_temperatures_k: tuple = (),
                                   volumetric_heat_w_m3: object = 0,
                                   convection_bc: tuple = (),
                                   radiation_bc: tuple = (),
                                   edge_convection_bc: tuple = (),
                                   edge_radiation_bc: tuple = (),
                                   duration_s: object, step_s: object
                                   ) -> FemThermalPlate2dTransientResult:
    """Transitorio térmico 2D de placa Q4 (AE-THM-001, capa 88):
    backward Euler con masa concentrada diagonal (área nodal
    compartida), rigidez del estacionario `_thermal_plate2d_system`,
    Dirichlet constantes en el tiempo y paso ajustado a duration/n.
    Devuelve temperaturas finales, pico por nodo (incluye el inicial),
    pasos ejecutados y reacciones finales en Dirichlet."""
    if isinstance(nx, bool) or not isinstance(nx, int) or not 1 <= nx <= 20:
        raise _fail(ControlStatus.INVALID, "nx: entero en [1, 20]")
    if isinstance(ny, bool) or not isinstance(ny, int) or not 1 <= ny <= 20:
        raise _fail(ControlStatus.INVALID, "ny: entero en [1, 20]")
    dx = float(_pos(dx_m, "paso x"))
    dy = float(_pos(dy_m, "paso y"))
    kcond = float(_pos(conductivity_w_mk, "conductividad"))
    thick = float(_pos(thickness_m, "espesor"))
    rho = float(_pos(density_kg_m3, "densidad"))
    chet = float(_pos(specific_heat_j_kg_k, "calor específico"))
    qvol = float(_dec(volumetric_heat_w_m3, "generación volumétrica"))
    dur = float(_pos(duration_s, "duración"))
    dt_in = float(_pos(step_s, "paso de tiempo"))
    nxn, nyn = nx + 1, ny + 1
    n_nodes = nxn * nyn

    def nid(i, j):
        return j * nxn + i

    try:
        init_rows = tuple(tuple(row) for row in initial_temperatures_k)
    except TypeError:
        raise _fail(ControlStatus.INVALID, "temperaturas iniciales: filas")
    if len(init_rows) != nyn or any(len(r) != nxn for r in init_rows):
        raise _fail(ControlStatus.INVALID,
                    "temperaturas iniciales: forma (ny+1)x(nx+1)")
    temps = [float(_dec(v, "temperatura inicial"))
             for row in init_rows for v in row]
    fixed = {}
    for entry in dirichlet_temperatures_k:
        try:
            i, j, t_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "Dirichlet: tupla (i, j, T)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID,
                        f"nodo Dirichlet fuera de rango: {entry!r}")
        if nid(i, j) in fixed:
            raise _fail(ControlStatus.INVALID,
                        f"nodo Dirichlet duplicado: {entry!r}")
        fixed[nid(i, j)] = float(_dec(t_raw, "temperatura Dirichlet"))
    stiff, load = _thermal_plate2d_system(nx, ny, dx, dy, kcond, thick, qvol)
    edge_conv_tempdep_t = []

    def _node_area(i, j):
        return dx * (0.5 if i in (0, nx) else 1.0) \
            * dy * (0.5 if j in (0, ny) else 1.0)

    sigma_rad = 5.670374419e-8  # W/m²K⁴ (constante SI exacta)
    seen_cv = set()
    for entry in convection_bc:
        try:
            i, j, h_raw, tinf_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "convección: tupla (i, j, h, Tinf)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo de convección fuera de rango: {entry!r}")
        if nid(i, j) in seen_cv:
            raise _fail(ControlStatus.INVALID, f"nodo de convección duplicado: {entry!r}")
        seen_cv.add(nid(i, j))
        h_conv = float(_nonneg(h_raw, "h de convección"))
        tinf = float(_dec(tinf_raw, "Tinf de convección"))
        area_n = _node_area(i, j)
        stiff[nid(i, j)][nid(i, j)] += h_conv * area_n
        load[nid(i, j)] += h_conv * area_n * tinf
    radiation = {}
    for entry in radiation_bc:
        try:
            i, j, eps_raw, tsur_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "radiación: tupla (i, j, ε, Tsur)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo de radiación fuera de rango: {entry!r}")
        if nid(i, j) in radiation:
            raise _fail(ControlStatus.INVALID, f"nodo de radiación duplicado: {entry!r}")
        eps = float(_dec(eps_raw, "emisividad"))
        tsur = float(_dec(tsur_raw, "T de alrededores"))
        if not 0.0 <= eps <= 1.0 or tsur < 0.0:
            raise _fail(ControlStatus.INVALID, "radiación: ε en [0,1] y Tsur >= 0")
        radiation[nid(i, j)] = (eps, tsur, _node_area(i, j))
    for entry in edge_convection_bc:
        try:
            _parts = tuple(entry)
        except TypeError:
            raise _fail(ControlStatus.INVALID,
                        "convección lateral: tupla (arista, h, Tinf[, h_por_segmento])")
        if len(_parts) == 3:
            edge_name, h_raw, tinf_raw = _parts
            coeffs_raw = None
            exp_raw = None
        elif len(_parts) == 4:
            edge_name, h_raw, tinf_raw, coeffs_raw = _parts
            exp_raw = None
        elif len(_parts) == 5:
            edge_name, h_raw, tinf_raw, coeffs_raw, exp_raw = _parts
        else:
            raise _fail(ControlStatus.INVALID,
                        "convección lateral: tupla (arista, h, Tinf[, h_por_segmento[, exp]])")
        h_conv = float(_nonneg(h_raw, "h lateral"))
        tinf = float(_dec(tinf_raw, "Tinf lateral"))
        if edge_name == "left":
            segs_e = [(nid(0, j), nid(0, j + 1), dy) for j in range(ny)]
        elif edge_name == "right":
            segs_e = [(nid(nx, j), nid(nx, j + 1), dy) for j in range(ny)]
        elif edge_name == "bottom":
            segs_e = [(nid(i, 0), nid(i + 1, 0), dx) for i in range(nx)]
        elif edge_name == "top":
            segs_e = [(nid(i, ny), nid(i + 1, ny), dx) for i in range(nx)]
        else:
            raise _fail(ControlStatus.INVALID, f"arista desconocida: {edge_name!r}")
        if coeffs_raw is None:
            coeffs_e = [h_conv] * len(segs_e)
        else:
            coeffs_e = [float(_nonneg(v, "h por segmento"))
                        for v in tuple(coeffs_raw)]
            if len(coeffs_e) != len(segs_e):
                raise _fail(ControlStatus.INVALID,
                            "h por segmento: una por segmento de la arista")
        exp_e = 0.0 if exp_raw is None else float(_nonneg(exp_raw, "exponente h(T)"))
        if exp_e > 0 and tinf <= 0:
            raise _fail(ControlStatus.INVALID, "h(T) requiere Tinf > 0")
        for (na, nb, seg_len), h_i in zip(segs_e, coeffs_e):
            if exp_e > 0:
                edge_conv_tempdep_t.append((na, nb, seg_len, h_i, tinf, exp_e))
                continue
            factor_e = h_i * seg_len * thick / 6.0
            stiff[na][na] += 2.0 * factor_e
            stiff[nb][nb] += 2.0 * factor_e
            stiff[na][nb] += factor_e
            stiff[nb][na] += factor_e
            half_load_e = h_i * seg_len * thick * tinf / 2.0
            load[na] += half_load_e
            load[nb] += half_load_e
    edge_rad_segments_t = []
    for entry in edge_radiation_bc:
        try:
            _parts = tuple(entry)
        except TypeError:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: tupla (arista, ε, Tsur[, ε_por_segmento])")
        if len(_parts) == 3:
            edge_name, eps_raw, tsur_raw = _parts
            coeffs_raw = None
            exp_raw = None
        elif len(_parts) == 4:
            edge_name, eps_raw, tsur_raw, coeffs_raw = _parts
            exp_raw = None
        elif len(_parts) == 5:
            edge_name, eps_raw, tsur_raw, coeffs_raw, exp_raw = _parts
        else:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: tupla (arista, ε, Tsur[, ε_por_segmento[, exp]])")
        if any(s[0] == edge_name for s in edge_rad_segments_t):
            raise _fail(ControlStatus.INVALID,
                        f"arista de radiación duplicada: {edge_name!r}")
        eps = float(_dec(eps_raw, "emisividad lateral"))
        tsur = float(_dec(tsur_raw, "T alrededores lateral"))
        if not 0.0 <= eps <= 1.0 or tsur < 0.0:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: ε en [0,1] y Tsur >= 0")
        if edge_name == "left":
            segs_e = [(nid(0, j), nid(0, j + 1), dy) for j in range(ny)]
        elif edge_name == "right":
            segs_e = [(nid(nx, j), nid(nx, j + 1), dy) for j in range(ny)]
        elif edge_name == "bottom":
            segs_e = [(nid(i, 0), nid(i + 1, 0), dx) for i in range(nx)]
        elif edge_name == "top":
            segs_e = [(nid(i, ny), nid(i + 1, ny), dx) for i in range(nx)]
        else:
            raise _fail(ControlStatus.INVALID, f"arista desconocida: {edge_name!r}")
        if coeffs_raw is None:
            coeffs_e = [eps] * len(segs_e)
        else:
            coeffs_e = [float(_dec(v, "emisividad por segmento"))
                        for v in tuple(coeffs_raw)]
            if len(coeffs_e) != len(segs_e) \
                    or any(not 0.0 <= v <= 1.0 for v in coeffs_e):
                raise _fail(ControlStatus.INVALID,
                            "ε por segmento: una por segmento en [0,1]")
        exp_e = 0.0 if exp_raw is None else float(_nonneg(exp_raw, "exponente ε(T)"))
        if exp_e > 0 and tsur <= 0:
            raise _fail(ControlStatus.INVALID, "ε(T) requiere Tsur > 0")
        for (na, nb, seg_len), eps_i in zip(segs_e, coeffs_e):
            edge_rad_segments_t.append((edge_name, na, nb, seg_len, eps_i, tsur, exp_e))
    mass = []
    for j in range(nyn):
        wy = dy * (0.5 if j in (0, ny) else 1.0)
        for i in range(nxn):
            wx = dx * (0.5 if i in (0, nx) else 1.0)
            mass.append(rho * chet * thick * wx * wy)
    n_steps = max(1, math.ceil(dur / dt_in - 1e-12))
    dt = dur / n_steps
    free = [i for i in range(n_nodes) if i not in fixed]
    peak = list(temps)
    for node, val in fixed.items():
        temps[node] = val
        peak[node] = max(peak[node], val)
    if free:
        amat = [[stiff[i][j] for j in free] for i in free]
        for a, node in enumerate(free):
            amat[a][a] += mass[node] / dt
        free_index = {node: a for a, node in enumerate(free)}
        for _step in range(n_steps):
            edge_terms = []
            for _ename, na, nb, seg_len, eps_e, tsur_e, exp_e in edge_rad_segments_t:
                tm = 0.5 * (temps[na] + temps[nb])
                h_rad_e = eps_e * sigma_rad * (tm + tsur_e) * (tm * tm + tsur_e * tsur_e)
                if exp_e > 0:
                    h_rad_e *= (max(tm, 0.0) / tsur_e) ** exp_e
                if exp_e > 0:
                    h_rad_e *= (max(tm, 0.0) / tsur_e) ** exp_e
                edge_terms.append((na, nb, h_rad_e * seg_len * thick / 6.0,
                                   h_rad_e * seg_len * thick * tsur_e / 2.0))
            for na, nb, seg_len, h_i, tinf_e, exp_e in edge_conv_tempdep_t:
                tm = 0.5 * (temps[na] + temps[nb])
                h_t = h_i * (max(tm, 0.0) / tinf_e) ** exp_e
                edge_terms.append((na, nb, h_t * seg_len * thick / 6.0,
                                   h_t * seg_len * thick * tinf_e / 2.0))
            rad_diag = {}
            for node, (eps, tsur, area_n) in radiation.items():
                if node in free_index:
                    tc = temps[node]
                    rad_diag[node] = eps * sigma_rad * (tc + tsur) \
                        * (tc * tc + tsur * tsur) * area_n
            rhs = []
            for a, node in enumerate(free):
                adj = load[node] + mass[node] / dt * temps[node]
                for j_node, val in fixed.items():
                    adj -= stiff[node][j_node] * val
                if node in rad_diag:
                    adj += rad_diag[node] * radiation[node][1]
                rhs.append(adj)
            amat_step = [row[:] for row in amat]
            for node, coeff in rad_diag.items():
                amat_step[free_index[node]][free_index[node]] += coeff
            for na, nb, factor_e, half_load_e in edge_terms:
                if na in free_index:
                    rhs[free_index[na]] += half_load_e
                    if nb in fixed:
                        rhs[free_index[na]] -= factor_e * fixed[nb]
                    amat_step[free_index[na]][free_index[na]] += 2.0 * factor_e
                if nb in free_index:
                    rhs[free_index[nb]] += half_load_e
                    if na in fixed:
                        rhs[free_index[nb]] -= factor_e * fixed[na]
                    amat_step[free_index[nb]][free_index[nb]] += 2.0 * factor_e
                if na in free_index and nb in free_index:
                    amat_step[free_index[na]][free_index[nb]] += factor_e
                    amat_step[free_index[nb]][free_index[na]] += factor_e
            sol = _solve_linear_float(amat_step, rhs)
            for node, val in zip(free, sol):
                temps[node] = val
                if val > peak[node]:
                    peak[node] = val
    stiff_r = [row[:] for row in stiff]
    load_r = list(load)
    for node, (eps, tsur, area_n) in radiation.items():
        tc = temps[node]
        h_rad = eps * sigma_rad * (tc + tsur) * (tc * tc + tsur * tsur)
        stiff_r[node][node] += h_rad * area_n
        load_r[node] += h_rad * area_n * tsur
    for _ename, na, nb, seg_len, eps_e, tsur_e, exp_e in edge_rad_segments_t:
        tm = 0.5 * (temps[na] + temps[nb])
        h_rad_e = eps_e * sigma_rad * (tm + tsur_e) * (tm * tm + tsur_e * tsur_e)
        if exp_e > 0:
            h_rad_e *= (max(tm, 0.0) / tsur_e) ** exp_e
        factor_e = h_rad_e * seg_len * thick / 6.0
        stiff_r[na][na] += 2.0 * factor_e
        stiff_r[nb][nb] += 2.0 * factor_e
        stiff_r[na][nb] += factor_e
        stiff_r[nb][na] += factor_e
        half_load_e = h_rad_e * seg_len * thick * tsur_e / 2.0
        load_r[na] += half_load_e
        load_r[nb] += half_load_e
    for na, nb, seg_len, h_i, tinf_e, exp_e in edge_conv_tempdep_t:
        tm = 0.5 * (temps[na] + temps[nb])
        h_t = h_i * (max(tm, 0.0) / tinf_e) ** exp_e
        factor_t = h_t * seg_len * thick / 6.0
        stiff_r[na][na] += 2.0 * factor_t
        stiff_r[nb][nb] += 2.0 * factor_t
        stiff_r[na][nb] += factor_t
        stiff_r[nb][na] += factor_t
        half_load_t = h_t * seg_len * thick * tinf_e / 2.0
        load_r[na] += half_load_t
        load_r[nb] += half_load_t
    reactions = []
    total_reaction = 0.0
    for node in sorted(fixed):
        r = sum(stiff_r[node][j] * temps[j] for j in range(n_nodes)) - load_r[node]
        reactions.append(((node % nxn, node // nxn), r))
        total_reaction += r
    total_generated = qvol * thick * (nx * dx) * (ny * dy)
    return FemThermalPlate2dTransientResult(
        tuple(tuple(temps[nid(i, j)] for i in range(nxn)) for j in range(nyn)),
        tuple(tuple(peak[nid(i, j)] for i in range(nxn)) for j in range(nyn)),
        n_steps, total_generated, tuple(reactions), total_reaction)

@dataclass(frozen=True)
class MaterialSpec:
    designation: str
    youngs_modulus_pa: Decimal
    poisson_ratio: Decimal
    density_kg_m3: Decimal
    thermal_expansion_per_k: Decimal | None
    source: str
    yield_strength_pa: Decimal | None = None


@dataclass(frozen=True)
class MaterialDerivedResult:
    spec: MaterialSpec
    specific_stiffness_m2_s2: Decimal
    bar_wave_speed_m_s: Decimal
    thermal_stress_pa: Decimal | None
    yield_strain: Decimal | None
    delta_t_to_yield_k: Decimal | None


def validate_material(spec: MaterialSpec) -> MaterialSpec:
    """Valida un material aportado por el llamante (AE-STR-002, capa 93):
    designación y fuente citadas no vacías, E y ρ > 0, Poisson en
    (−1, 0,5) (estabilidad termodinámica isótropa), α finito de
    cualquier signo y límite elástico > 0 si se da. Los valores son
    datos del llamante con su procedencia; el motor no embebe ninguna
    tabla de materiales."""
    if not isinstance(spec, MaterialSpec):
        raise _fail(ControlStatus.INVALID, "se esperaba MaterialSpec")
    for label, txt in (("designación", spec.designation),
                       ("fuente", spec.source)):
        if not isinstance(txt, str) or not txt.strip():
            raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
    young = _pos(spec.youngs_modulus_pa, "módulo de Young")
    nu = _dec(spec.poisson_ratio, "coeficiente de Poisson")
    rho = _pos(spec.density_kg_m3, "densidad")
    if not (Decimal(-1) < nu < Decimal("0.5")):
        raise _fail(ControlStatus.INVALID, "Poisson en (−1, 0.5)")
    alpha = None if spec.thermal_expansion_per_k is None else _dec(
        spec.thermal_expansion_per_k, "expansión térmica")
    yield_pa = None if spec.yield_strength_pa is None else _pos(
        spec.yield_strength_pa, "límite elástico")
    return MaterialSpec(spec.designation.strip(), young, nu, rho, alpha,
                        spec.source.strip(), yield_pa)


def material_derived_properties(spec: MaterialSpec,
                                delta_t_k: object = 0) -> MaterialDerivedResult:
    """Propiedades derivadas de un material validado: rigidez específica
    E/ρ, velocidad de onda en barra √(E/ρ), tensión térmica E·α·ΔT si
    hay α, deformación en fluencia σy/E y ΔT hasta fluencia
    σy/(E·α) cuando ambos datos existen (None en caso contrario)."""
    spec = validate_material(spec)
    dt = _dec(delta_t_k, "ΔT")
    ctx = make_context()
    young, rho, alpha = (spec.youngs_modulus_pa, spec.density_kg_m3,
                         spec.thermal_expansion_per_k)
    specific = ctx.divide(young, rho)
    wave = decimal_sqrt(specific)
    thermal = None if alpha is None else ctx.multiply(
        ctx.multiply(young, alpha), dt)
    yield_strain = None if spec.yield_strength_pa is None else ctx.divide(
        spec.yield_strength_pa, young)
    dt_yield = None
    if alpha is not None and spec.yield_strength_pa is not None \
            and alpha != 0:
        dt_yield = ctx.divide(spec.yield_strength_pa,
                              ctx.multiply(young, alpha.copy_abs()))
    return MaterialDerivedResult(spec, specific, wave, thermal,
                                 yield_strain, dt_yield)


def material_from_registry(registry, designation: str) -> MaterialSpec:
    """Busca un material por designación en un registro del llamante
    (mapping designación → MaterialSpec) y lo valida; designación
    desconocida: INVALID con las disponibles ordenadas."""
    if not isinstance(designation, str) or not designation.strip():
        raise _fail(ControlStatus.INVALID, "designación: texto no vacío")
    try:
        items = list(registry.items())
    except AttributeError:
        raise _fail(ControlStatus.INVALID, "registro: mapping designación->material")
    table = {}
    for key, spec in items:
        validated = validate_material(spec)
        table[validated.designation] = validated
    key = designation.strip()
    if key not in table:
        available = ", ".join(sorted(table)) or "ninguno"
        raise _fail(ControlStatus.INVALID,
                    f"material desconocido: {key!r} (disponibles: {available})")
    return table[key]


def material_from_data(*, designation: str, youngs_modulus_pa: object,
                       poisson_ratio: object, density_kg_m3: object,
                       thermal_expansion_per_k: object = None,
                       yield_strength_pa: object = None,
                       source: str, delta_t_k: object = 0
                       ) -> MaterialDerivedResult:
    """Puerta de entrada única (Workbench): construye el MaterialSpec
    desde datos tecleados con su fuente citada y devuelve las
    propiedades derivadas verificadas."""
    spec = MaterialSpec(designation, youngs_modulus_pa, poisson_ratio,
                        density_kg_m3, thermal_expansion_per_k, source,
                        yield_strength_pa)
    return material_derived_properties(spec, delta_t_k)

# --- FEM 3D hexaédrico trilineal, térmico transitorio 1D y tornillos a tracción ----------------

@dataclass(frozen=True)
class FemHexResult:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple


_HEX_CORNERS = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]


def fem_hex_plane(*, nodes: tuple, elements: tuple,
                  youngs_modulus_pa: object, poisson_ratio: object,
                  nodal_forces_n: tuple,
                  fixed_nodes: tuple = (),
                  fixed_dofs: tuple = ()) -> FemHexResult:
    """FEM 3D elástico con hexadros trilineales de 8 nodos (Gauss 2×2×2).

    Nodos en orden local (−1,−1,−1),(1,−1,−1),(1,1,−1),(−1,1,−1),(−1,−1,1),(1,−1,1),
    (1,1,1),(−1,1,1). Tensiones (σx,σy,σz,τxy,τyz,τzx) en el centroide del elemento.
    ISO elástico lineal; sin fuerzas de volumen (declarado)."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = []
    for p in nodes:
        v = tuple(_dec(x, "coordenada") for x in p)
        if len(v) != 3:
            raise _fail(ControlStatus.INVALID, "nodo: 3 coordenadas")
        pts.append(v)
    ctx = make_context()
    lam = ctx.divide(ctx.multiply(e_mod, nu), ctx.multiply(ctx.add(1, nu), ctx.subtract(1, ctx.multiply(2, nu))))
    mu_shear = ctx.divide(e_mod, ctx.multiply(2, ctx.add(1, nu)))
    diag_n = ctx.add(lam, ctx.multiply(2, mu_shear))
    dmat = [[diag_n if i == j else (lam if i < 3 and j < 3 else _D(0)) for j in range(6)]
            for i in range(6)]
    for i in range(3, 6):
        dmat[i][i] = mu_shear
    ndof = 3 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    gauss = ctx.divide(1, decimal_sqrt(3))
    gauss_pts = [(sx, sy, sz) for sx in (-gauss, gauss) for sy in (-gauss, gauss)
                 for sz in (-gauss, gauss)]
    elem_data = []

    def b_at(xi, eta, zeta, coords):
        dn_dloc = [[_D(0)] * 3 for _ in range(8)]
        for k, (sx, sy, sz) in enumerate(_HEX_CORNERS):
            dn_dloc[k][0] = ctx.multiply(ctx.multiply(_D("0.125") * sx, ctx.add(1, ctx.multiply(sy, eta))),
                                         ctx.add(1, ctx.multiply(sz, zeta)))
            dn_dloc[k][1] = ctx.multiply(ctx.multiply(_D("0.125") * sy, ctx.add(1, ctx.multiply(sx, xi))),
                                         ctx.add(1, ctx.multiply(sz, zeta)))
            dn_dloc[k][2] = ctx.multiply(ctx.multiply(_D("0.125") * sz, ctx.add(1, ctx.multiply(sx, xi))),
                                         ctx.add(1, ctx.multiply(sy, eta)))
        jac = [[sum((ctx.multiply(dn_dloc[k][a], coords[k][b]) for k in range(8)), _D(0))
                for b in range(3)] for a in range(3)]
        det = ctx.subtract(ctx.subtract(
            ctx.multiply(jac[0][0], ctx.subtract(ctx.multiply(jac[1][1], jac[2][2]),
                                                 ctx.multiply(jac[1][2], jac[2][1]))),
            ctx.multiply(jac[0][1], ctx.subtract(ctx.multiply(jac[1][0], jac[2][2]),
                                                 ctx.multiply(jac[1][2], jac[2][0])))),
            ctx.multiply(jac[0][2], ctx.subtract(ctx.multiply(jac[1][0], jac[2][1]),
                                                 ctx.multiply(jac[1][1], jac[2][0]))))
        if det == 0:
            raise _fail(ControlStatus.INVALID, "elemento degenerado (Jacobiano 0)")
        inv = _invert_matrix([list(row) for row in jac], ctx)
        bmat = [[_D(0)] * 24 for _ in range(6)]
        for k in range(8):
            grad = [sum((ctx.multiply(inv[b][a], dn_dloc[k][a]) for a in range(3)), _D(0))
                    for b in range(3)]
            bmat[0][3 * k] = grad[0]
            bmat[1][3 * k + 1] = grad[1]
            bmat[2][3 * k + 2] = grad[2]
            bmat[3][3 * k] = grad[1]
            bmat[3][3 * k + 1] = grad[0]
            bmat[4][3 * k + 1] = grad[2]
            bmat[4][3 * k + 2] = grad[1]
            bmat[5][3 * k] = grad[2]
            bmat[5][3 * k + 2] = grad[0]
        return bmat, ctx.abs(det)

    for elem in elements:
        if len(elem) != 8:
            raise _fail(ControlStatus.INVALID, "elemento hexaédrico de 8 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[_D(0)] * 24 for _ in range(24)]
        for xi, eta, zeta in gauss_pts:
            bmat, detj = b_at(xi, eta, zeta, coords)
            for a in range(24):
                for bb in range(24):
                    acc = _D(0)
                    for i in range(6):
                        for j in range(6):
                            if dmat[i][j] != 0 and bmat[i][a] != 0 and bmat[j][bb] != 0:
                                acc = ctx.add(acc, ctx.multiply(ctx.multiply(bmat[i][a], dmat[i][j]),
                                                                bmat[j][bb]))
                    ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(detj, acc))
        for a in range(24):
            for bb in range(24):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((dofs, coords))
    rhs_all = []
    for fx_raw, fy_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([_dec(fx_raw, "Fx"), _dec(fy_raw, "Fy"), _dec(fz_raw, "Fz")])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([3 * node, 3 * node + 1, 3 * node + 2])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1, 2):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(3 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, coords in elem_data:
        bmat, _det = b_at(_D(0), _D(0), _D(0), coords)
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(24)), _D(0))
                  for i in range(6)]
        stresses.append(tuple(
            sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(6)), _D(0))
            for i in range(6)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_triples = tuple((disp[3 * i], disp[3 * i + 1], disp[3 * i + 2]) for i in range(n_nodes))
    return FemHexResult(disp_triples, tuple(stresses), reactions)


@dataclass(frozen=True)
class FemThermalTransientResult:
    temperatures_k: tuple
    steps: int


def fem_thermal_bar_transient(*, elements: tuple, nodal_heat_sources_w: tuple,
                              initial_temperatures_k: tuple,
                              fixed_temperatures_k: tuple,
                              duration_s: object, step_s: object,
                              density_kg_m3: object,
                              specific_heat_j_kg_k: object) -> FemThermalTransientResult:
    """Conducción térmica transitoria 1D (Euler hacia atrás, matriz de masa consistente).

    (M/Δt + K)·T^{n+1} = (M/Δt)·T^n + Q con M_e = ρcAL/6·[[2,1],[1,2]] y K_e como en
    ``fem_thermal_bar_1d``. Dirichlet fijos constantes en el tiempo por eliminación."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(nodal_heat_sources_w) != n_nodes or len(initial_temperatures_k) != n_nodes:
        raise _fail(ControlStatus.INVALID, "fuentes e iniciales por nodo")
    duration = _nonneg(duration_s, "duración")
    dt = _pos(step_s, "paso temporal")
    rho_c = ctx_pos_rho(rho_c_value=density_kg_m3, spec_heat=specific_heat_j_kg_k)
    ctx = make_context()
    elems = [(_pos(k, "k"), _pos(a, "A"), _pos(l, "L")) for k, a, l in elements]
    sources = [_dec(q, "fuente") for q in nodal_heat_sources_w]
    temps = [_dec(t, "T inicial") for t in initial_temperatures_k]
    fixed = {}
    for node, t_raw in fixed_temperatures_k:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed[node] = _dec(t_raw, "temperatura fija")
    stiff = [[_D(0)] * n_nodes for _ in range(n_nodes)]
    mass = [[_D(0)] * n_nodes for _ in range(n_nodes)]
    for idx, (k_cond, area, length) in enumerate(elems):
        g = ctx.divide(ctx.multiply(k_cond, area), length)
        mfac = ctx.divide(ctx.multiply(ctx.multiply(rho_c, area), length), 6)
        stiff[idx][idx] = ctx.add(stiff[idx][idx], g)
        stiff[idx + 1][idx + 1] = ctx.add(stiff[idx + 1][idx + 1], g)
        stiff[idx][idx + 1] = ctx.subtract(stiff[idx][idx + 1], g)
        stiff[idx + 1][idx] = ctx.subtract(stiff[idx + 1][idx], g)
        mass[idx][idx] = ctx.add(mass[idx][idx], ctx.multiply(2, mfac))
        mass[idx + 1][idx + 1] = ctx.add(mass[idx + 1][idx + 1], ctx.multiply(2, mfac))
        mass[idx][idx + 1] = ctx.add(mass[idx][idx + 1], mfac)
        mass[idx + 1][idx] = ctx.add(mass[idx + 1][idx], mfac)
    for node, val in fixed.items():
        temps[node] = val
    if duration == 0:
        return FemThermalTransientResult(tuple(temps), 0)
    steps = _steps_for(duration, dt)
    if steps > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos temporales")
    hh = ctx.divide(duration, steps)
    free = [i for i in range(n_nodes) if i not in fixed]
    for _step in range(steps):
        lhs = [[ctx.add(stiff[i][j], ctx.divide(mass[i][j], hh)) for j in free] for i in free]
        rhs = []
        for i in free:
            acc = sources[i]
            acc = ctx.add(acc, sum((ctx.multiply(ctx.divide(mass[i][j], hh), temps[j])
                                    for j in range(n_nodes)), _D(0)))
            for j, val in fixed.items():
                acc = ctx.subtract(acc, ctx.multiply(
                    ctx.add(stiff[i][j], ctx.divide(mass[i][j], hh)), val))
            rhs.append(acc)
        if free:
            sol = _solve(lhs, rhs, ctx)
            for node, val in zip(free, sol):
                temps[node] = val
    return FemThermalTransientResult(tuple(temps), steps)


def ctx_pos_rho(*, rho_c_value: object, spec_heat: object) -> Decimal:
    ctx_p = make_context()
    return ctx_p.multiply(_pos(rho_c_value, "densidad"), _pos(spec_heat, "calor específico"))


@dataclass(frozen=True)
class BoltTensionGroupResult:
    bolt_forces_n: tuple
    max_force_n: Decimal


def bolted_joint_tension_group(*, bolt_offsets_m: tuple, axial_force_n: object,
                               overturning_moment_n_m: object) -> BoltTensionGroupResult:
    """Tracción excéntrica en grupo de tornillos (eje y como brazo): F_i = P/n ± M·y_i/Σy².
    Levantamiento (F_i < 0) se devuelve tal cual: el modelo lineal no reparte tras despegar."""
    if not bolt_offsets_m:
        raise _fail(ControlStatus.INVALID, "sin tornillos")
    ctx = make_context()
    offs = [_dec(y, "offset del tornillo") for y in bolt_offsets_m]
    axial = _dec(axial_force_n, "carga axial")
    moment = _dec(overturning_moment_n_m, "momento de vuelco")
    sum_y2 = sum((ctx.multiply(y, y) for y in offs), _D(0))
    if moment != 0 and sum_y2 == 0:
        raise _fail(ControlStatus.INVALID, "momento con Σy² = 0")
    n_bolts = len(offs)
    forces = tuple(ctx.add(ctx.divide(axial, n_bolts),
                           ctx.divide(ctx.multiply(moment, y), sum_y2) if sum_y2 else _D(0))
                   for y in offs)
    return BoltTensionGroupResult(forces, max(forces))


def bolt_bearing_stress_pa(*, force_n: object, bolt_diameter_m: object,
                           plate_thickness_m: object) -> Decimal:
    """Tensión de contacto (bearing) tornillo-placa: σ = F/(d·t)."""
    force = _nonneg(force_n, "fuerza")
    diam = _pos(bolt_diameter_m, "diámetro del tornillo")
    thick = _pos(plate_thickness_m, "espesor de placa")
    ctx = make_context()
    return ctx.divide(force, ctx.multiply(diam, thick))

# --- Placa a flexión de Mindlin Q4 (cortante con integración reducida) -------------------------

@dataclass(frozen=True)
class FemPlateResult:
    """Placa Mindlin: desplazamientos (w, φx, φy) por nodo, momentos (Mx, My, Mxy) en el
    centroide por elemento (N·m/m) y reacciones por GDL."""
    displacements: tuple
    element_moments_n_m_m: tuple
    reactions_n: tuple


def fem_plate_mindlin(*, nodes: tuple, elements: tuple, thickness_m: object,
                      youngs_modulus_pa: object, poisson_ratio: object,
                      nodal_loads: tuple, uniform_pressure_pa: object = 0,
                      shear_correction_factor: object = _D("0.8333333333333333"),
                      fixed_nodes: tuple = (),
                      fixed_dofs: tuple = ()) -> FemPlateResult:
    """Placa fina de Mindlin (Q4 bilineal, 3 GDL/nodo: w, φx, φy; u=−z·φx, v=−z·φy).

    Flexión con Gauss 2×2 y cortante transversal con integración reducida (1 punto)
    anti-bloqueo. Presión uniforme (positiva en +w) por cargas consistentes ∫N·q.
    Sin inercia ni cortante de membrana (placa pura, declarado)."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    thick = _pos(thickness_m, "espesor")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    ks = _dec(shear_correction_factor, "factor de corrección a cortante")
    if not (0 < ks <= 1):
        raise _fail(ControlStatus.INVALID, "ks en (0, 1]")
    pressure = _dec(uniform_pressure_pa, "presión uniforme")
    n_nodes = len(nodes)
    if len(nodal_loads) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una carga por nodo")
    pts = [_vec2_dec(p) for p in nodes]
    ctx = make_context()
    d_bend = ctx.divide(ctx.multiply(e_mod, ctx.power(thick, 3)),
                        ctx.multiply(12, ctx.subtract(1, ctx.multiply(nu, nu))))
    db = [[d_bend, ctx.multiply(d_bend, nu), _D(0)],
          [ctx.multiply(d_bend, nu), d_bend, _D(0)],
          [_D(0), _D(0), ctx.multiply(d_bend, ctx.divide(ctx.subtract(1, nu), 2))]]
    g_shear = ctx.divide(e_mod, ctx.multiply(2, ctx.add(1, nu)))
    dshear = ctx.multiply(ctx.multiply(ks, g_shear), thick)
    ndof = 3 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    rhs_all = [_D(0)] * ndof
    for node, loads_triple in enumerate(nodal_loads):
        fz, mx, my = loads_triple
        rhs_all[3 * node] = ctx.add(rhs_all[3 * node], _dec(fz, "Fz nodal"))
        rhs_all[3 * node + 1] = ctx.add(rhs_all[3 * node + 1], _dec(mx, "Mx nodal"))
        rhs_all[3 * node + 2] = ctx.add(rhs_all[3 * node + 2], _dec(my, "My nodal"))
    gauss = ctx.divide(1, decimal_sqrt(3))
    gauss_pts = [(ctx.minus(gauss), ctx.minus(gauss)), (gauss, ctx.minus(gauss)),
                 (gauss, gauss), (ctx.minus(gauss), gauss)]
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    elem_data = []

    def mats_at(xi, eta, coords):
        nn, dn_dxi, dn_deta = [], [], []
        for sx, sy in corners:
            nn.append(ctx.multiply(_D("0.25"), ctx.multiply(ctx.add(1, ctx.multiply(sx, xi)),
                                                           ctx.add(1, ctx.multiply(sy, eta)))))
            dn_dxi.append(ctx.multiply(_D("0.25") * sx, ctx.add(1, ctx.multiply(sy, eta))))
            dn_deta.append(ctx.multiply(_D("0.25") * sy, ctx.add(1, ctx.multiply(sx, xi))))
        dx_dxi = sum((ctx.multiply(dn_dxi[k], coords[k][0]) for k in range(4)), _D(0))
        dy_dxi = sum((ctx.multiply(dn_dxi[k], coords[k][1]) for k in range(4)), _D(0))
        dx_deta = sum((ctx.multiply(dn_deta[k], coords[k][0]) for k in range(4)), _D(0))
        dy_deta = sum((ctx.multiply(dn_deta[k], coords[k][1]) for k in range(4)), _D(0))
        det = ctx.subtract(ctx.multiply(dx_dxi, dy_deta), ctx.multiply(dy_dxi, dx_deta))
        if det == 0:
            raise _fail(ControlStatus.INVALID, "elemento degenerado (Jacobiano 0)")
        dn_dx = [ctx.divide(ctx.subtract(ctx.multiply(dy_deta, dn_dxi[k]),
                                         ctx.multiply(dy_dxi, dn_deta[k])), det) for k in range(4)]
        dn_dy = [ctx.divide(ctx.subtract(ctx.multiply(dx_dxi, dn_deta[k]),
                                         ctx.multiply(dx_deta, dn_dxi[k])), det) for k in range(4)]
        bk = [[_D(0)] * 12 for _ in range(3)]
        bg = [[_D(0)] * 12 for _ in range(2)]
        for k in range(4):
            bk[0][3 * k + 1] = dn_dx[k]
            bk[1][3 * k + 2] = dn_dy[k]
            bk[2][3 * k + 1] = dn_dy[k]
            bk[2][3 * k + 2] = dn_dx[k]
            bg[0][3 * k] = dn_dx[k]
            bg[0][3 * k + 1] = ctx.minus(nn[k])
            bg[1][3 * k] = dn_dy[k]
            bg[1][3 * k + 2] = ctx.minus(nn[k])
        return bk, bg, ctx.abs(det), nn

    for elem in elements:
        if len(elem) != 4:
            raise _fail(ControlStatus.INVALID, "elemento de placa de 4 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[_D(0)] * 12 for _ in range(12)]
        for xi, eta in gauss_pts:
            bk, _bg, detj, _nn = mats_at(xi, eta, coords)
            for a in range(12):
                for bb in range(12):
                    acc = _D(0)
                    for i in range(3):
                        for j in range(3):
                            if bk[i][a] != 0 and bk[j][bb] != 0:
                                acc = ctx.add(acc, ctx.multiply(ctx.multiply(bk[i][a], db[i][j]),
                                                                bk[j][bb]))
                    ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(detj, acc))
        bk_c, bg_c, detj_c, nn_c = mats_at(_D(0), _D(0), coords)
        for a in range(12):
            for bb in range(12):
                acc = _D(0)
                for i in range(2):
                    acc = ctx.add(acc, ctx.multiply(ctx.multiply(bg_c[i][a], dshear), bg_c[i][bb]))
                ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(ctx.multiply(4, detj_c), acc))
        for a in range(12):
            for bb in range(12):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        if pressure != 0:
            # ∫N_k dA por Gauss 2×2 (exacta para Q4 rectangular/afín).
            for node_local in range(4):
                acc = _D(0)
                for xi, eta in gauss_pts:
                    _bk, _bg, detj, nn = mats_at(xi, eta, coords)
                    acc = ctx.add(acc, ctx.multiply(detj, nn[node_local]))
                rhs_all[dofs[3 * node_local]] = ctx.add(
                    rhs_all[dofs[3 * node_local]], ctx.multiply(pressure, acc))
        elem_data.append((dofs, coords))
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([3 * node, 3 * node + 1, 3 * node + 2])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1, 2):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(3 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    moments = []
    for dofs, coords in elem_data:
        bk_c, _bg_c, _detj_c, _nn_c = mats_at(_D(0), _D(0), coords)
        local = [disp[d] for d in dofs]
        kappa = [sum((ctx.multiply(bk_c[i][k], local[k]) for k in range(12)), _D(0))
                 for i in range(3)]
        moments.append(tuple(
            sum((ctx.multiply(db[i][j], kappa[j]) for j in range(3)), _D(0)) for i in range(3)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_triples = tuple((disp[3 * i], disp[3 * i + 1], disp[3 * i + 2]) for i in range(n_nodes))
    return FemPlateResult(disp_triples, tuple(moments), reactions)

# --- Pórtico espacial 3D (viga Euler-Bernoulli en 3D) -------------------------------------------

@dataclass(frozen=True)
class FemFrame3dResult:
    displacements: tuple  # por nodo: (ux, uy, uz, θx, θy, θz) en SI
    element_end_forces_local: tuple  # por elemento: 12 fuerzas locales (ni, nj)
    reactions: tuple  # plano, 6 por nodo


def fem_frame3d_analysis(*, nodes: tuple, elements: tuple, nodal_loads_n_m: tuple,
                         supports: tuple, reference_directions: tuple = ()) -> FemFrame3dResult:
    """FEM de pórtico espacial: vigas Euler-Bernoulli 3D con torsión.

    Nodos (x, y, z) en metros. Elementos (ni, nj, E, G, A, Iy, Iz, J): eje local
    x de ni a nj; ejes locales y, z por la dirección de referencia (por defecto
    la global Y, o la Z si el eje es paralelo a Y; ``reference_directions`` puede
    dar una por elemento o None). GDL por nodo (ux, uy, uz, θx, θy, θz) globales;
    cargas (Fx, Fy, Fz, Mx, My, Mz) y apoyos de 6 booleanos por nodo. Sin cargas
    distribuidas ni alabeo (declarado); J > 0 exigido (torsión de Saint-Venant).
    """
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    ctx = make_context()
    pts = [_vec3(p, "coordenadas de nodo") for p in nodes]
    n_nodes = len(pts)
    if len(nodal_loads_n_m) != n_nodes or len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una carga y un apoyo por nodo")
    if reference_directions and len(reference_directions) != len(elements):
        raise _fail(ControlStatus.INVALID, "una dirección de referencia por elemento")

    def dot3(a, b):
        return sum((ctx.multiply(a[k], b[k]) for k in range(3)), _D(0))

    def cross3(a, b):
        return (ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1])),
                ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2])),
                ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0])))

    def unit3(v):
        nrm = decimal_sqrt(dot3(v, v))
        return tuple(ctx.divide(v[k], nrm) for k in range(3))

    ndof = 6 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []
    for ei, elem in enumerate(elements):
        if len(elem) != 8:
            raise _fail(ControlStatus.INVALID,
                        "elemento de pórtico: (ni, nj, E, G, A, Iy, Iz, J)")
        ni, nj, e_raw, g_raw, a_raw, iy_raw, iz_raw, j_raw = elem
        for nd in (ni, nj):
            if isinstance(nd, bool) or not isinstance(nd, int) or not (0 <= nd < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {nd}")
        e_mod = _pos(e_raw, "E")
        g_mod = _pos(g_raw, "G")
        area = _pos(a_raw, "A")
        iy = _pos(iy_raw, "Iy")
        iz = _pos(iz_raw, "Iz")
        jt = _pos(j_raw, "J")
        axis = tuple(ctx.subtract(pts[nj][k], pts[ni][k]) for k in range(3))
        length = _norm(ctx, axis)
        if length == 0:
            raise _fail(ControlStatus.INVALID, "elemento de longitud nula")
        ex = tuple(ctx.divide(axis[k], length) for k in range(3))
        ref_raw = reference_directions[ei] if reference_directions else None
        if ref_raw is None:
            ref_y = (_D(0), _D(1), _D(0))
            ref = ref_y if ctx.abs(dot3(ex, ref_y)) < _D("0.9") else (_D(0), _D(0), _D(1))
        else:
            ref_vec = _vec3(ref_raw, "dirección de referencia")
            if _norm(ctx, ref_vec) == 0:
                raise _fail(ControlStatus.INVALID, "dirección de referencia nula")
            ref = unit3(ref_vec)
            if ctx.abs(dot3(ex, ref)) >= _D("0.999"):
                raise _fail(ControlStatus.INVALID,
                            "dirección de referencia paralela al eje del elemento")
        ez = unit3(cross3(ex, ref))
        ey = cross3(ez, ex)
        rot = [ex, ey, ez]
        # Rigidez local 12x12: axial, torsión y flexiones (Euler-Bernoulli).
        kl = [[_D(0)] * 12 for _ in range(12)]

        def add_block(idxs, mat):
            for a in range(4):
                for b in range(4):
                    kl[idxs[a]][idxs[b]] = ctx.add(kl[idxs[a]][idxs[b]], mat[a][b])

        def beam_block(ei_, sign):
            l2 = ctx.multiply(length, length)
            l3 = ctx.multiply(l2, length)
            a12 = ctx.divide(ctx.multiply(12, ei_), l3)
            a6 = ctx.divide(ctx.multiply(6, ei_), l2)
            a4 = ctx.divide(ctx.multiply(4, ei_), length)
            a2 = ctx.divide(ctx.multiply(2, ei_), length)
            return [[a12, ctx.multiply(sign, a6), ctx.minus(a12), ctx.multiply(sign, a6)],
                    [ctx.multiply(sign, a6), a4, ctx.minus(ctx.multiply(sign, a6)), a2],
                    [ctx.minus(a12), ctx.minus(ctx.multiply(sign, a6)), a12,
                     ctx.minus(ctx.multiply(sign, a6))],
                    [ctx.multiply(sign, a6), a2, ctx.minus(ctx.multiply(sign, a6)), a4]]

        add_block([1, 5, 7, 11], beam_block(ctx.multiply(e_mod, iz), _D(1)))
        add_block([2, 4, 8, 10], beam_block(ctx.multiply(e_mod, iy), _D(-1)))
        ea_l = ctx.divide(ctx.multiply(e_mod, area), length)
        gj_l = ctx.divide(ctx.multiply(g_mod, jt), length)
        for (ia, ib, val) in ((0, 0, ea_l), (0, 6, ctx.minus(ea_l)), (6, 0, ctx.minus(ea_l)),
                              (6, 6, ea_l), (3, 3, gj_l), (3, 9, ctx.minus(gj_l)),
                              (9, 3, ctx.minus(gj_l)), (9, 9, gj_l)):
            kl[ia][ib] = ctx.add(kl[ia][ib], val)
        # Transformación T = diag(R, R, R, R); kg = T^T · kl · T.
        tmat = [[_D(0)] * 12 for _ in range(12)]
        for blk in range(4):
            for i in range(3):
                for j in range(3):
                    tmat[3 * blk + i][3 * blk + j] = rot[i][j]
        tmp = [[sum((ctx.multiply(kl[i][k], tmat[k][j]) for k in range(12)), _D(0))
                for j in range(12)] for i in range(12)]
        kg = [[sum((ctx.multiply(tmat[k][i], tmp[k][j]) for k in range(12)), _D(0))
               for j in range(12)] for i in range(12)]
        dofs = list(range(6 * ni, 6 * ni + 6)) + list(range(6 * nj, 6 * nj + 6))
        for a in range(12):
            for b in range(12):
                if kg[a][b] != 0:
                    stiff[dofs[a]][dofs[b]] = ctx.add(stiff[dofs[a]][dofs[b]], kg[a][b])
        elem_data.append((dofs, kl, tmat))
    rhs_all = []
    for load in nodal_loads_n_m:
        if len(load) != 6:
            raise _fail(ControlStatus.INVALID, "carga nodal: 6 componentes")
        rhs_all.extend(_dec(v, "carga nodal") for v in load)
    fixed = set()
    for node, sup in enumerate(supports):
        if len(sup) != 6 or any(not isinstance(s, bool) for s in sup):
            raise _fail(ControlStatus.INVALID, "apoyo: 6 booleanos por nodo")
        for d, is_fixed in enumerate(sup):
            if is_fixed:
                fixed.add(6 * node + d)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    end_forces = []
    for dofs, kl, tmat in elem_data:
        u_glob = [disp[d] for d in dofs]
        u_loc = [sum((ctx.multiply(tmat[i][k], u_glob[k]) for k in range(12)), _D(0))
                 for i in range(12)]
        end_forces.append(tuple(
            sum((ctx.multiply(kl[i][k], u_loc[k]) for k in range(12)), _D(0))
            for i in range(12)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_nodes = tuple(tuple(disp[6 * i + k] for k in range(6)) for i in range(n_nodes))
    return FemFrame3dResult(disp_nodes, tuple(end_forces), reactions)


# --- Grupo soldado rectangular (unión soldada) ---------------------------------------------------

@dataclass(frozen=True)
class WeldGroupResult:
    perimeter_m: Decimal
    polar_moment_m4: Decimal
    direct_shear_pa: Decimal
    torsional_shear_pa: Decimal
    max_shear_pa: Decimal
    critical_point_m: tuple
    utilization: object  # Decimal si se da admisible; None en caso contrario


def weld_rectangular_group(*, width_m: object, depth_m: object, throat_m: object,
                           shear_force_n: object, in_plane_moment_n_m: object,
                           allowable_shear_pa: object = None) -> WeldGroupResult:
    """Grupo soldado rectangular cerrado (4 cordones) por el área de garganta.

    Lados b (x) × d (y), garganta ``throat_m`` (para cordón de lados iguales,
    g = 0,707·h; se da como dato). Cortante directo uniforme en el plano
    (dirección y) más cortante torsor por momento en el plano (M_z), con el
    momento polar de la garganta J = g·∫(x²+y²)ds sobre los 4 segmentos;
    resultante máxima en las 4 esquinas. Sin flexión fuera del plano ni
    reparto por rigidez (método simplificado declarado, tipo Shigley).
    """
    b = _pos(width_m, "ancho b")
    d = _pos(depth_m, "profundidad d")
    t = _pos(throat_m, "garganta g")
    force_y = _dec(shear_force_n, "cortante Vy")
    moment_z = _dec(in_plane_moment_n_m, "momento en el plano Mz")
    allow = _pos(allowable_shear_pa, "admisible") if allowable_shear_pa is not None else None
    ctx = make_context()
    perimeter = ctx.multiply(2, ctx.add(b, d))
    b2 = ctx.multiply(b, b)
    d2 = ctx.multiply(d, d)
    j_line = ctx.add(
        ctx.add(ctx.divide(ctx.multiply(b2, b), 6), ctx.divide(ctx.multiply(d2, d), 6)),
        ctx.add(ctx.divide(ctx.multiply(b, d2), 2),
                ctx.divide(ctx.multiply(b2, d), 2)))
    # ∫(x²+y²)ds por segmento: horizontales b³/6 + b·d²/2; verticales d³/6 + b²·d/2.
    j_polar = ctx.multiply(t, j_line)
    tau_direct = ctx.divide(force_y, ctx.multiply(t, perimeter))
    hb = ctx.divide(b, 2)
    hd = ctx.divide(d, 2)
    best = None
    for sx in (1, -1):
        for sy in (1, -1):
            x_c = ctx.multiply(hb, sx)
            y_c = ctx.multiply(hd, sy)
            tau_tx = ctx.divide(ctx.minus(ctx.multiply(moment_z, y_c)), j_polar)
            tau_ty = ctx.add(ctx.divide(ctx.multiply(moment_z, x_c), j_polar), tau_direct)
            res = decimal_sqrt(ctx.add(ctx.multiply(tau_tx, tau_tx),
                                         ctx.multiply(tau_ty, tau_ty)))
            if best is None or res > best[0]:
                tau_tors = decimal_sqrt(ctx.add(
                    ctx.multiply(ctx.divide(ctx.multiply(moment_z, x_c), j_polar),
                                 ctx.divide(ctx.multiply(moment_z, x_c), j_polar)),
                    ctx.multiply(ctx.divide(ctx.multiply(moment_z, y_c), j_polar),
                                 ctx.divide(ctx.multiply(moment_z, y_c), j_polar))))
                best = (res, tau_tors, (x_c, y_c))
    max_shear, tau_tors_crit, crit = best
    util = ctx.divide(max_shear, allow) if allow is not None else None
    return WeldGroupResult(perimeter, j_polar, tau_direct, tau_tors_crit,
                           max_shear, crit, util)

# --- FEM 3D tetraédrico lineal y propagación de grietas (Paris) ----------------------------------

@dataclass(frozen=True)
class FemTetResult:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple


def fem_tetrahedra_3d(*, nodes: tuple, elements: tuple,
                      youngs_modulus_pa: object, poisson_ratio: object,
                      nodal_forces_n: tuple,
                      fixed_nodes: tuple = (),
                      fixed_dofs: tuple = ()) -> FemTetResult:
    """FEM 3D con tetraedros lineales de 4 nodos (deformación constante).

    Integración exacta de 1 punto (B constante por elemento); tensiones
    (σx, σy, σz, τxy, τyz, τzx) en el centroide. Limitación declarada: tet4
    bloquea en flexión con mallas gruesas (desplazamientos por debajo de la
    solución de viga); sin fuerzas de volumen.
    """
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = [_vec3(p, "coordenadas de nodo") for p in nodes]
    ctx = make_context()
    lam = ctx.divide(ctx.multiply(e_mod, nu),
                     ctx.multiply(ctx.add(1, nu), ctx.subtract(1, ctx.multiply(2, nu))))
    mu_shear = ctx.divide(e_mod, ctx.multiply(2, ctx.add(1, nu)))
    diag_n = ctx.add(lam, ctx.multiply(2, mu_shear))
    dmat = [[diag_n if i == j else (lam if i < 3 and j < 3 else _D(0)) for j in range(6)]
            for i in range(6)]
    for i in range(3, 6):
        dmat[i][i] = mu_shear

    def cross3(a, b):
        return (ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1])),
                ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2])),
                ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0])))

    ndof = 3 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []
    for elem in elements:
        if len(elem) != 4:
            raise _fail(ControlStatus.INVALID, "elemento tetraédrico de 4 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        edges = [tuple(ctx.subtract(coords[k][axis], coords[0][axis]) for axis in range(3))
                 for k in (1, 2, 3)]
        c23 = cross3(edges[1], edges[2])
        det3 = sum((ctx.multiply(edges[0][k], c23[k]) for k in range(3)), _D(0))
        if det3 == 0:
            raise _fail(ControlStatus.INVALID, "tetraedro degenerado (volumen 0)")
        volume = ctx.divide(ctx.abs(det3), 6)
        tmat = [[_D(1), coords[k][0], coords[k][1], coords[k][2]] for k in range(4)]
        inv = _invert_matrix([list(row) for row in tmat], ctx)
        bmat = [[_D(0)] * 12 for _ in range(6)]
        for k in range(4):
            gx, gy, gz = inv[1][k], inv[2][k], inv[3][k]
            bmat[0][3 * k] = gx
            bmat[1][3 * k + 1] = gy
            bmat[2][3 * k + 2] = gz
            bmat[3][3 * k] = gy
            bmat[3][3 * k + 1] = gx
            bmat[4][3 * k + 1] = gz
            bmat[4][3 * k + 2] = gy
            bmat[5][3 * k] = gz
            bmat[5][3 * k + 2] = gx
        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[_D(0)] * 12 for _ in range(12)]
        for a in range(12):
            for bb in range(12):
                acc = _D(0)
                for i in range(6):
                    if bmat[i][a] == 0:
                        continue
                    for j in range(6):
                        if dmat[i][j] != 0 and bmat[j][bb] != 0:
                            acc = ctx.add(acc, ctx.multiply(
                                ctx.multiply(bmat[i][a], dmat[i][j]), bmat[j][bb]))
                ke[a][bb] = ctx.multiply(volume, acc)
        for a in range(12):
            for bb in range(12):
                if ke[a][bb] != 0:
                    stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((dofs, bmat))
    rhs_all = []
    for fx_raw, fy_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([_dec(fx_raw, "Fx"), _dec(fy_raw, "Fy"), _dec(fz_raw, "Fz")])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([3 * node, 3 * node + 1, 3 * node + 2])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1, 2):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(3 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, bmat in elem_data:
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(12)), _D(0))
                  for i in range(6)]
        stresses.append(tuple(
            sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(6)), _D(0))
            for i in range(6)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_triples = tuple((disp[3 * i], disp[3 * i + 1], disp[3 * i + 2]) for i in range(n_nodes))
    return FemTetResult(disp_triples, tuple(stresses), reactions)


@dataclass(frozen=True)
class ParisLifeResult:
    cycles: Decimal
    delta_k_initial_mpa_sqrt_m: Decimal
    delta_k_final_mpa_sqrt_m: Decimal
    final_crack_m: Decimal
    stopped_at_threshold: bool


def fatigue_paris_life(*, initial_crack_m: object, critical_crack_m: object,
                       stress_range_mpa: object, paris_coefficient: object,
                       paris_exponent: object, geometry_factor: object = _D(1),
                       threshold_delta_k_mpa_sqrt_m: object = None) -> ParisLifeResult:
    """Vida a propagación de París con Y constante (unidades MPa, MPa√m, m).

    Ley da/dN = C·(ΔK)^m con ΔK(a) = Y·Δσ·√(πa); integración analítica en a
    (equivalente a la numérica para Y constante). Si ΔK(ai) < ΔKth no hay
    crecimiento (cycles=0, stopped_at_threshold=True). Sin retardación ni
    Y(a) variable (declarado); ac suele venir de ``critical_crack_length_m``.
    """
    a_i = _pos(initial_crack_m, "grieta inicial")
    a_c = _pos(critical_crack_m, "grieta crítica")
    if a_c <= a_i:
        raise _fail(ControlStatus.INVALID, "la grieta crítica debe ser mayor que la inicial")
    d_sigma = _pos(stress_range_mpa, "rango de tensión Δσ")
    coef_c = _pos(paris_coefficient, "coeficiente de Paris C")
    exponent_m = _pos(paris_exponent, "exponente de Paris m")
    y_fac = _pos(geometry_factor, "factor geométrico Y")
    thr = (_nonneg(threshold_delta_k_mpa_sqrt_m, "umbral ΔKth")
           if threshold_delta_k_mpa_sqrt_m is not None else None)
    ctx = make_context()
    pi_v = decimal_pi()

    def delta_k(a):
        return ctx.multiply(ctx.multiply(y_fac, d_sigma),
                            decimal_sqrt(ctx.multiply(pi_v, a)))

    dk_i = delta_k(a_i)
    dk_f = delta_k(a_c)
    if thr is not None and dk_i < thr:
        return ParisLifeResult(_D(0), dk_i, dk_i, a_i, True)
    # da/dN = C·(Y·Δσ)^m·π^(m/2)·a^(m/2); integral analítica en a.
    coef = ctx.multiply(ctx.multiply(coef_c, ctx.power(ctx.multiply(y_fac, d_sigma), exponent_m)),
                        ctx.power(pi_v, ctx.divide(exponent_m, 2)))
    expo = ctx.subtract(1, ctx.divide(exponent_m, 2))
    if expo == 0:
        cycles = ctx.divide(ctx.ln(ctx.divide(a_c, a_i)), coef)
    else:
        cycles = ctx.divide(
            ctx.subtract(ctx.power(a_c, expo), ctx.power(a_i, expo)),
            ctx.multiply(expo, coef))
    if cycles <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "vida de Paris no positiva")
    return ParisLifeResult(cycles, dk_i, dk_f, a_c, False)


def critical_crack_length_m(*, fracture_toughness_mpa_sqrt_m: object,
                            max_stress_mpa: object,
                            geometry_factor: object = _D(1)) -> Decimal:
    """Longitud crítica de grieta desde Kc: ac = (1/π)·(Kc/(Y·σmax))²."""
    k_c = _pos(fracture_toughness_mpa_sqrt_m, "tenacidad Kc")
    s_max = _pos(max_stress_mpa, "tensión máxima")
    y_fac = _pos(geometry_factor, "factor geométrico Y")
    ctx = make_context()
    ratio = ctx.divide(k_c, ctx.multiply(y_fac, s_max))
    return ctx.divide(ctx.multiply(ratio, ratio), decimal_pi())

def fatigue_paris_life_variable_y(*, initial_crack_m: object, critical_crack_m: object,
                                  stress_range_mpa: object, paris_coefficient: object,
                                  paris_exponent: object, y_coefficients: tuple,
                                  threshold_delta_k_mpa_sqrt_m: object = None,
                                  panels: int = 400) -> ParisLifeResult:
    """Vida de Paris con factor geométrico Y(a) polinómico dado como coeficientes.

    Y(a) = Σ_k c_k·a^k (a en metros, coeficientes ascendentes como datos);
    da/dN = C·(Y(a)·Δσ·√(πa))^m integrada numéricamente (Simpson Decimal en
    u = ln a, ``panels`` subintervalos pares). El umbral ΔKth se evalúa solo
    en a_i (declarado: Y(a) no se garantiza monótona). Con Y constante
    (un solo coeficiente) reproduce ``fatigue_paris_life`` salvo el error de
    cuadratura."""
    a_i = _pos(initial_crack_m, "grieta inicial")
    a_c = _pos(critical_crack_m, "grieta crítica")
    if a_c <= a_i:
        raise _fail(ControlStatus.INVALID, "la grieta crítica debe ser mayor que la inicial")
    d_sigma = _pos(stress_range_mpa, "rango de tensión Δσ")
    coef_c = _pos(paris_coefficient, "coeficiente de Paris C")
    exponent_m = _pos(paris_exponent, "exponente de Paris m")
    if not y_coefficients:
        raise _fail(ControlStatus.INVALID, "sin coeficientes de Y(a)")
    coeffs = [_dec(c, "coeficiente de Y(a)") for c in y_coefficients]
    if isinstance(panels, bool) or not isinstance(panels, int) or panels < 2 or panels % 2:
        raise _fail(ControlStatus.INVALID, "panels: entero par >= 2")
    thr = (_nonneg(threshold_delta_k_mpa_sqrt_m, "umbral ΔKth")
           if threshold_delta_k_mpa_sqrt_m is not None else None)
    ctx = make_context()
    pi_v = decimal_pi()

    def y_at(a):
        total = _D(0)
        power_a = _D(1)
        for c in coeffs:
            total = ctx.add(total, ctx.multiply(c, power_a))
            power_a = ctx.multiply(power_a, a)
        return total

    def delta_k_at(a):
        y_v = y_at(a)
        if y_v <= 0:
            raise _fail(ControlStatus.UNSUPPORTED, "Y(a) no positiva en el intervalo")
        return ctx.multiply(ctx.multiply(y_v, d_sigma),
                            decimal_sqrt(ctx.multiply(pi_v, a)))

    dk_i = delta_k_at(a_i)
    dk_f = delta_k_at(a_c)
    if thr is not None and dk_i < thr:
        return ParisLifeResult(_D(0), dk_i, dk_i, a_i, True)
    u_lo = ctx.ln(a_i)
    u_hi = ctx.ln(a_c)
    h = ctx.divide(ctx.subtract(u_hi, u_lo), panels)
    total = _D(0)
    for i in range(panels + 1):
        u_i = ctx.add(u_lo, ctx.multiply(h, i))
        a_i_pt = ctx.exp(u_i)
        dk = delta_k_at(a_i_pt)
        integrand = ctx.divide(a_i_pt, ctx.multiply(coef_c, ctx.power(dk, exponent_m)))
        weight = _D(1) if i in (0, panels) else (_D(4) if i % 2 else _D(2))
        total = ctx.add(total, ctx.multiply(weight, integrand))
    cycles = ctx.divide(ctx.multiply(total, h), 3)
    if cycles <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "vida de Paris no positiva")
    return ParisLifeResult(cycles, dk_i, dk_f, a_c, False)

# --- FEM 3D hexaédrico cuadrático (hex20 serendípity, float) -------------------------------------
# Hex8 trilineal ya existe en Decimal; el hex20 en Decimal sería prohibitivo
# (60 GDL × 27 Gauss), así que este solver trabaja en float a la entrada/salida
# Decimal, como el trazado de streamlines del MoC. Orden de nodos del elemento:
# 8 esquinas como _HEX_CORNERS y 12 puntos medios de arista en el orden de
# _HEX20_EDGES. Gauss 3×3×3 completo; detJ ≤ 0 en un punto de Gauss es
# elemento invertido/degenerado (INVALID). Tensiones en el centroide.

import math as _math_f


@dataclass(frozen=True)
class FemHex20Result:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple


_HEX20_EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6),
                (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def _hex20_shape(xi, eta, zeta):
    """Funciones de forma serendípity de 20 nodos y derivadas locales."""
    shape = [0.0] * 20
    deriv = [[0.0, 0.0, 0.0] for _ in range(20)]
    for k, (sx, sy, sz) in enumerate(_HEX_CORNERS):
        s = xi * sx + eta * sy + zeta * sz
        fx = 1.0 + xi * sx
        fy = 1.0 + eta * sy
        fz = 1.0 + zeta * sz
        shape[k] = 0.125 * fx * fy * fz * (s - 2.0)
        deriv[k][0] = 0.125 * sx * fy * fz * (s + xi * sx - 1.0)
        deriv[k][1] = 0.125 * sy * fx * fz * (s + eta * sy - 1.0)
        deriv[k][2] = 0.125 * sz * fx * fy * (s + zeta * sz - 1.0)
    for e_idx, (n1, n2) in enumerate(_HEX20_EDGES):
        k = 8 + e_idx
        c1 = _HEX_CORNERS[n1]
        c2 = _HEX_CORNERS[n2]
        axis = next(a for a in range(3) if c1[a] != c2[a])
        signs = [c1[0], c1[1], c1[2]]
        if axis == 0:
            sy, sz = signs[1], signs[2]
            shape[k] = 0.25 * (1.0 - xi * xi) * (1.0 + eta * sy) * (1.0 + zeta * sz)
            deriv[k][0] = -0.5 * xi * (1.0 + eta * sy) * (1.0 + zeta * sz)
            deriv[k][1] = 0.25 * (1.0 - xi * xi) * sy * (1.0 + zeta * sz)
            deriv[k][2] = 0.25 * (1.0 - xi * xi) * (1.0 + eta * sy) * sz
        elif axis == 1:
            sx, sz = signs[0], signs[2]
            shape[k] = 0.25 * (1.0 + xi * sx) * (1.0 - eta * eta) * (1.0 + zeta * sz)
            deriv[k][0] = 0.25 * sx * (1.0 - eta * eta) * (1.0 + zeta * sz)
            deriv[k][1] = -0.5 * eta * (1.0 + xi * sx) * (1.0 + zeta * sz)
            deriv[k][2] = 0.25 * (1.0 + xi * sx) * (1.0 - eta * eta) * sz
        else:
            sx, sy = signs[0], signs[1]
            shape[k] = 0.25 * (1.0 + xi * sx) * (1.0 + eta * sy) * (1.0 - zeta * zeta)
            deriv[k][0] = 0.25 * sx * (1.0 + eta * sy) * (1.0 - zeta * zeta)
            deriv[k][1] = 0.25 * (1.0 + xi * sx) * sy * (1.0 - zeta * zeta)
            deriv[k][2] = -0.5 * zeta * (1.0 + xi * sx) * (1.0 + eta * sy)
    return shape, deriv


def _solve_linear_float(matrix, rhs):
    """Eliminación gaussiana con pivote parcial (float)."""
    n = len(rhs)
    aug = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    scale = max((abs(aug[i][i]) for i in range(n)), default=0.0)
    if scale == 0.0:
        raise _fail(ControlStatus.UNSUPPORTED, "matriz singular (FEM hex20)")
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) <= 1e-13 * scale:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "matriz singular o mecanismo (FEM hex20): revisa apoyos")
        aug[col], aug[piv] = aug[piv], aug[col]
        pivot_row = aug[col]
        for r in range(col + 1, n):
            factor = aug[r][col] / pivot_row[col]
            if factor != 0.0:
                row_r = aug[r]
                for c in range(col, n + 1):
                    row_r[c] -= factor * pivot_row[c]
    sol = [0.0] * n
    for i in range(n - 1, -1, -1):
        acc = aug[i][n] - sum(aug[i][j] * sol[j] for j in range(i + 1, n))
        sol[i] = acc / aug[i][i]
    return sol


def fem_hex20_3d(*, nodes: tuple, elements: tuple,
                 youngs_modulus_pa: object, poisson_ratio: object,
                 nodal_forces_n: tuple,
                 fixed_nodes: tuple = (),
                 fixed_dofs: tuple = ()) -> FemHex20Result:
    """FEM 3D con hexaedros cuadráticos serendípity de 20 nodos (Gauss 3×3×3).

    Nodos y elementos en el orden documentado en la sección; entrada Decimal
    validada y cálculo en float (salida en Decimal). Tensiones
    (σx, σy, σz, τxy, τyz, τzx) en el centroide. Sin fuerzas de volumen
    (declarado); detJ ≤ 0 en algún punto de Gauss se rechaza.
    """
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = float(_pos(youngs_modulus_pa, "módulo de Young"))
    nu = float(_dec(poisson_ratio, "coeficiente de Poisson"))
    if not (-1.0 < nu < 0.5):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = []
    for p in nodes:
        v = tuple(float(_dec(x, "coordenada")) for x in p)
        if len(v) != 3:
            raise _fail(ControlStatus.INVALID, "nodo: 3 coordenadas")
        pts.append(v)
    lam = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    mu_s = e_mod / (2.0 * (1.0 + nu))
    diag_n = lam + 2.0 * mu_s
    gauss_1d = [(-_math_f.sqrt(0.6), 5.0 / 9.0), (0.0, 8.0 / 9.0),
                (_math_f.sqrt(0.6), 5.0 / 9.0)]
    ndof = 3 * n_nodes
    stiff = [[0.0] * ndof for _ in range(ndof)]
    elem_data = []

    def b_at(xi, eta, zeta, coords):
        _shape, dn_dloc = _hex20_shape(xi, eta, zeta)
        jac = [[sum(dn_dloc[k][a] * coords[k][b] for k in range(20))
                for b in range(3)] for a in range(3)]
        det = (jac[0][0] * (jac[1][1] * jac[2][2] - jac[1][2] * jac[2][1])
               - jac[0][1] * (jac[1][0] * jac[2][2] - jac[1][2] * jac[2][0])
               + jac[0][2] * (jac[1][0] * jac[2][1] - jac[1][1] * jac[2][0]))
        if det <= 0.0:
            raise _fail(ControlStatus.INVALID,
                        "elemento invertido o degenerado (detJ ≤ 0 en un punto de Gauss)")
        inv = [[0.0] * 3 for _ in range(3)]
        inv[0][0] = (jac[1][1] * jac[2][2] - jac[1][2] * jac[2][1]) / det
        inv[0][1] = (jac[0][2] * jac[2][1] - jac[0][1] * jac[2][2]) / det
        inv[0][2] = (jac[0][1] * jac[1][2] - jac[0][2] * jac[1][1]) / det
        inv[1][0] = (jac[1][2] * jac[2][0] - jac[1][0] * jac[2][2]) / det
        inv[1][1] = (jac[0][0] * jac[2][2] - jac[0][2] * jac[2][0]) / det
        inv[1][2] = (jac[0][2] * jac[1][0] - jac[0][0] * jac[1][2]) / det
        inv[2][0] = (jac[1][0] * jac[2][1] - jac[1][1] * jac[2][0]) / det
        inv[2][1] = (jac[0][1] * jac[2][0] - jac[0][0] * jac[2][1]) / det
        inv[2][2] = (jac[0][0] * jac[1][1] - jac[0][1] * jac[1][0]) / det
        bmat = [[0.0] * 60 for _ in range(6)]
        for k in range(20):
            gx = inv[0][0] * dn_dloc[k][0] + inv[0][1] * dn_dloc[k][1] + inv[0][2] * dn_dloc[k][2]
            gy = inv[1][0] * dn_dloc[k][0] + inv[1][1] * dn_dloc[k][1] + inv[1][2] * dn_dloc[k][2]
            gz = inv[2][0] * dn_dloc[k][0] + inv[2][1] * dn_dloc[k][1] + inv[2][2] * dn_dloc[k][2]
            bmat[0][3 * k] = gx
            bmat[1][3 * k + 1] = gy
            bmat[2][3 * k + 2] = gz
            bmat[3][3 * k] = gy
            bmat[3][3 * k + 1] = gx
            bmat[4][3 * k + 1] = gz
            bmat[4][3 * k + 2] = gy
            bmat[5][3 * k] = gz
            bmat[5][3 * k + 2] = gx
        return bmat, det

    for elem in elements:
        if len(elem) != 20:
            raise _fail(ControlStatus.INVALID, "elemento hexaédrico20 de 20 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[0.0] * 60 for _ in range(60)]
        for gx_, wx in gauss_1d:
            for gy_, wy in gauss_1d:
                for gz_, wz in gauss_1d:
                    bmat, detj = b_at(gx_, gy_, gz_, coords)
                    weight = wx * wy * wz * detj
                    db = [[0.0] * 60 for _ in range(6)]
                    for b in range(60):
                        db[0][b] = diag_n * bmat[0][b] + lam * (bmat[1][b] + bmat[2][b])
                        db[1][b] = lam * bmat[0][b] + diag_n * bmat[1][b] + lam * bmat[2][b]
                        db[2][b] = lam * (bmat[0][b] + bmat[1][b]) + diag_n * bmat[2][b]
                        db[3][b] = mu_s * bmat[3][b]
                        db[4][b] = mu_s * bmat[4][b]
                        db[5][b] = mu_s * bmat[5][b]
                    for a in range(60):
                        ke_a = ke[a]
                        for bb in range(60):
                            acc = 0.0
                            for i in range(6):
                                ba = bmat[i][a]
                                if ba != 0.0:
                                    acc += ba * db[i][bb]
                            ke_a[bb] += weight * acc
        for a in range(60):
            for bb in range(60):
                if ke[a][bb] != 0.0:
                    stiff[dofs[a]][dofs[bb]] += ke[a][bb]
        elem_data.append((dofs, coords))
    rhs_all = []
    for fx_raw, fy_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([float(_dec(fx_raw, "Fx")), float(_dec(fy_raw, "Fy")),
                        float(_dec(fz_raw, "Fz"))])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([3 * node, 3 * node + 1, 3 * node + 2])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1, 2):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(3 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [0.0] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve_linear_float(sub, [rhs_all[i] for i in free])
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, coords in elem_data:
        bmat, _det = b_at(0.0, 0.0, 0.0, coords)
        local = [disp[d] for d in dofs]
        strain = [sum(bmat[i][k] * local[k] for k in range(60)) for i in range(6)]
        sig = [diag_n * strain[0] + lam * (strain[1] + strain[2]),
               lam * strain[0] + diag_n * strain[1] + lam * strain[2],
               lam * (strain[0] + strain[1]) + diag_n * strain[2],
               mu_s * strain[3], mu_s * strain[4], mu_s * strain[5]]
        stresses.append(tuple(_D(str(v)) for v in sig))
    reactions = tuple(
        _D(str(sum(stiff[d][j] * disp[j] for j in range(ndof)) - rhs_all[d]))
        for d in range(ndof))
    disp_triples = tuple(
        tuple(_D(str(disp[3 * i + k])) for k in range(3)) for i in range(n_nodes))
    return FemHex20Result(disp_triples, tuple(stresses), reactions)

# --- Grupo soldado rectangular con flexión fuera del plano ---------------------------------------

@dataclass(frozen=True)
class WeldBendingResult:
    throat_area_m2: Decimal
    section_modulus_x_m3: Decimal
    section_modulus_y_m3: Decimal
    max_tensile_stress_pa: Decimal
    max_compressive_stress_pa: Decimal
    critical_point_m: tuple
    utilization: object  # Decimal si se da admisible; None en caso contrario


def weld_rectangular_group_bending(*, width_m: object, depth_m: object,
                                   throat_m: object, axial_tension_n: object = _D(0),
                                   bending_moment_x_n_m: object = _D(0),
                                   bending_moment_y_n_m: object = _D(0),
                                   allowable_tensile_pa: object = None) -> WeldBendingResult:
    """Grupo soldado rectangular cerrado bajo axil y flexión fuera del plano.

    Tensión normal en la garganta σ(x,y) = P/A_g + Mx·y/(g·Ix) + My·x/(g·Iy),
    con A_g = g·perímetro e Ix = g·∫y²ds, Iy = g·∫x²ds sobre los 4 cordones
    (b × d, garganta g como dato). Máximos en las esquinas (σ lineal).
    Declarado: sin cortante directo en el plano (úsese
    ``weld_rectangular_group``) ni concentración en esquinas; método de la
    línea de garganta (primeros principios), no tabla de código.
    """
    b = _pos(width_m, "ancho b")
    d = _pos(depth_m, "profundidad d")
    t = _pos(throat_m, "garganta g")
    force_p = _dec(axial_tension_n, "tracción axial")
    moment_x = _dec(bending_moment_x_n_m, "momento Mx")
    moment_y = _dec(bending_moment_y_n_m, "momento My")
    allow = _pos(allowable_tensile_pa, "admisible") if allowable_tensile_pa is not None else None
    ctx = make_context()
    perimeter = ctx.multiply(2, ctx.add(b, d))
    throat_area = ctx.multiply(t, perimeter)
    b2 = ctx.multiply(b, b)
    d2 = ctx.multiply(d, d)
    # ∫y²ds: horizontales 2·b·(d/2)² = b·d²/2; verticales 2·d³/12 = d³/6.
    i_line_x = ctx.add(ctx.divide(ctx.multiply(b, d2), 2),
                       ctx.divide(ctx.multiply(d2, d), 6))
    i_line_y = ctx.add(ctx.divide(ctx.multiply(d, b2), 2),
                       ctx.divide(ctx.multiply(b2, b), 6))
    i_x = ctx.multiply(t, i_line_x)
    i_y = ctx.multiply(t, i_line_y)
    sigma_axial = ctx.divide(force_p, throat_area)
    hb = ctx.divide(b, 2)
    hd = ctx.divide(d, 2)
    best_max = None
    best_min = None
    for sx in (1, -1):
        for sy in (1, -1):
            x_c = ctx.multiply(hb, sx)
            y_c = ctx.multiply(hd, sy)
            sigma = ctx.add(
                ctx.add(sigma_axial, ctx.divide(ctx.multiply(moment_x, y_c), i_x)),
                ctx.divide(ctx.multiply(moment_y, x_c), i_y))
            if best_max is None or sigma > best_max[0]:
                best_max = (sigma, (x_c, y_c))
            if best_min is None or sigma < best_min[0]:
                best_min = (sigma, (x_c, y_c))
    max_tension, crit = best_max
    min_stress = best_min[0]
    util = ctx.divide(max_tension, allow) if allow is not None else None
    sec_x = ctx.divide(i_x, hd)
    sec_y = ctx.divide(i_y, hb)
    return WeldBendingResult(throat_area, sec_x, sec_y, max_tension,
                             min_stress, crit, util)

# --- FEM 3D tetraédrico cuadrático (tet10, float) ------------------------------------------------
# Complemento del tet4 lineal: 4 vértices + 6 puntos medios de arista
# (orden de aristas _TET10_EDGES), funciones N_i = L_i(2L_i−1) (vértices) y
# N_ij = 4·L_i·L_j (aristas) en coordenadas baricéntricas L. Gauss de 4
# puntos (exacta grado 3) sobre el elemento afín; cálculo en float con
# entrada/salida Decimal, como el hex20. Tensiones en el centroide.

@dataclass(frozen=True)
class FemTet10Result:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple


_TET10_EDGES = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]


def _tet10_shape(lam, grad_lam):
    """(N, gradientes cartesianos) en un punto con baricéntricas ``lam``."""
    shape = [0.0] * 10
    grads = [[0.0, 0.0, 0.0] for _ in range(10)]
    for i in range(4):
        shape[i] = lam[i] * (2.0 * lam[i] - 1.0)
        factor = 4.0 * lam[i] - 1.0
        for b in range(3):
            grads[i][b] = factor * grad_lam[i][b]
    for e_idx, (i, j) in enumerate(_TET10_EDGES):
        k = 4 + e_idx
        shape[k] = 4.0 * lam[i] * lam[j]
        for b in range(3):
            grads[k][b] = 4.0 * (lam[j] * grad_lam[i][b] + lam[i] * grad_lam[j][b])
    return shape, grads


def fem_tet10_3d(*, nodes: tuple, elements: tuple,
                 youngs_modulus_pa: object, poisson_ratio: object,
                 nodal_forces_n: tuple,
                 fixed_nodes: tuple = (),
                 fixed_dofs: tuple = ()) -> FemTet10Result:
    """FEM 3D con tetraedros cuadráticos de 10 nodos (Gauss 4 puntos).

    Nodos del elemento: 4 vértices y 6 puntos medios de arista en el orden
    de ``_TET10_EDGES``. Entrada Decimal validada, cálculo en float.
    Tensiones (σx, σy, σz, τxy, τyz, τzx) en el centroide; sin fuerzas de
    volumen (declarado). Voladizo con mallas razonables sin el locking
    volumétrico del tet4 (validado en tests frente a la solución de viga).
    """
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = float(_pos(youngs_modulus_pa, "módulo de Young"))
    nu = float(_dec(poisson_ratio, "coeficiente de Poisson"))
    if not (-1.0 < nu < 0.5):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = []
    for p in nodes:
        v = tuple(float(_dec(x, "coordenada")) for x in p)
        if len(v) != 3:
            raise _fail(ControlStatus.INVALID, "nodo: 3 coordenadas")
        pts.append(v)
    lam_c = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    mu_s = e_mod / (2.0 * (1.0 + nu))
    diag_n = lam_c + 2.0 * mu_s
    # Regla de 4 puntos (grado 3): permutaciones de (α, β, β, β), pesos 1/4.
    alpha = 0.5854101956241379
    beta = 0.1381965972936625
    gauss_lam = [(alpha, beta, beta, beta), (beta, alpha, beta, beta),
                 (beta, beta, alpha, beta), (beta, beta, beta, alpha)]
    ndof = 3 * n_nodes
    stiff = [[0.0] * ndof for _ in range(ndof)]
    elem_data = []
    for elem in elements:
        if len(elem) != 10:
            raise _fail(ControlStatus.INVALID, "elemento tetraédrico10 de 10 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        corners = coords[:4]
        edges = [tuple(corners[k][axis] - corners[0][axis] for axis in range(3))
                 for k in (1, 2, 3)]
        det3 = (edges[0][0] * (edges[1][1] * edges[2][2] - edges[1][2] * edges[2][1])
                - edges[0][1] * (edges[1][0] * edges[2][2] - edges[1][2] * edges[2][0])
                + edges[0][2] * (edges[1][0] * edges[2][1] - edges[1][1] * edges[2][0]))
        if det3 == 0.0:
            raise _fail(ControlStatus.INVALID, "tetraedro degenerado (volumen 0)")
        volume = abs(det3) / 6.0
        tmat = [[1.0, corners[k][0], corners[k][1], corners[k][2]] for k in range(4)]
        # Inversa 4x4 por eliminación (filas = nodos).
        aug = [row[:] + [1.0 if i == j else 0.0 for j in range(4)] for i, row in enumerate(tmat)]
        for col in range(4):
            piv = max(range(col, 4), key=lambda r: abs(aug[r][col]))
            if abs(aug[piv][col]) < 1e-300:
                raise _fail(ControlStatus.INVALID, "tetraedro degenerado (volumen 0)")
            aug[col], aug[piv] = aug[piv], aug[col]
            piv_val = aug[col][col]
            aug[col] = [v / piv_val for v in aug[col]]
            for r in range(4):
                if r != col and aug[r][col] != 0.0:
                    factor = aug[r][col]
                    aug[r] = [rv - factor * cv for rv, cv in zip(aug[r], aug[col])]
        inv = [row[4:] for row in aug]
        grad_lam = [(inv[1][k], inv[2][k], inv[3][k]) for k in range(4)]

        def b_at(lam_vals):
            _shape, grads = _tet10_shape(lam_vals, grad_lam)
            bmat = [[0.0] * 30 for _ in range(6)]
            for k in range(10):
                gx, gy, gz = grads[k]
                bmat[0][3 * k] = gx
                bmat[1][3 * k + 1] = gy
                bmat[2][3 * k + 2] = gz
                bmat[3][3 * k] = gy
                bmat[3][3 * k + 1] = gx
                bmat[4][3 * k + 1] = gz
                bmat[4][3 * k + 2] = gy
                bmat[5][3 * k] = gz
                bmat[5][3 * k + 2] = gx
            return bmat

        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[0.0] * 30 for _ in range(30)]
        weight_v = volume / 4.0
        for lam_vals in gauss_lam:
            bmat = b_at(lam_vals)
            db = [[0.0] * 30 for _ in range(6)]
            for b in range(30):
                db[0][b] = diag_n * bmat[0][b] + lam_c * (bmat[1][b] + bmat[2][b])
                db[1][b] = lam_c * bmat[0][b] + diag_n * bmat[1][b] + lam_c * bmat[2][b]
                db[2][b] = lam_c * (bmat[0][b] + bmat[1][b]) + diag_n * bmat[2][b]
                db[3][b] = mu_s * bmat[3][b]
                db[4][b] = mu_s * bmat[4][b]
                db[5][b] = mu_s * bmat[5][b]
            for a in range(30):
                ke_a = ke[a]
                for bb in range(30):
                    acc = 0.0
                    for i in range(6):
                        ba = bmat[i][a]
                        if ba != 0.0:
                            acc += ba * db[i][bb]
                    ke_a[bb] += weight_v * acc
        for a in range(30):
            for bb in range(30):
                if ke[a][bb] != 0.0:
                    stiff[dofs[a]][dofs[bb]] += ke[a][bb]
        elem_data.append((dofs, b_at((0.25, 0.25, 0.25, 0.25))))
    rhs_all = []
    for fx_raw, fy_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([float(_dec(fx_raw, "Fx")), float(_dec(fy_raw, "Fy")),
                        float(_dec(fz_raw, "Fz"))])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([3 * node, 3 * node + 1, 3 * node + 2])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1, 2):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(3 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [0.0] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve_linear_float(sub, [rhs_all[i] for i in free])
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, bmat in elem_data:
        local = [disp[d] for d in dofs]
        strain = [sum(bmat[i][k] * local[k] for k in range(30)) for i in range(6)]
        sig = [diag_n * strain[0] + lam_c * (strain[1] + strain[2]),
               lam_c * strain[0] + diag_n * strain[1] + lam_c * strain[2],
               lam_c * (strain[0] + strain[1]) + diag_n * strain[2],
               mu_s * strain[3], mu_s * strain[4], mu_s * strain[5]]
        stresses.append(tuple(_D(str(v)) for v in sig))
    reactions = tuple(
        _D(str(sum(stiff[d][j] * disp[j] for j in range(ndof)) - rhs_all[d]))
        for d in range(ndof))
    disp_triples = tuple(
        tuple(_D(str(disp[3 * i + k])) for k in range(3)) for i in range(n_nodes))
    return FemTet10Result(disp_triples, tuple(stresses), reactions)

# --- FEM axisimétrico (r, z) para sólidos de revolución -----------------------------------------

@dataclass(frozen=True)
class FemAxisymResult:
    displacements_m: tuple  # por nodo: (u_r, u_z)
    element_stresses_pa: tuple  # por elemento en el centroide: (σr, σz, σθ, τrz)
    reactions_n: tuple  # plano, 2 por nodo


def fem_axisymmetric_rz(*, nodes: tuple, elements: tuple,
                        youngs_modulus_pa: object, poisson_ratio: object,
                        nodal_forces_n: tuple,
                        fixed_nodes: tuple = (),
                        fixed_dofs: tuple = ()) -> FemAxisymResult:
    """FEM axisimétrico con cuadriláteros Q4 en el semiplano (r, z).

    Elementos de 4 nodos en orden horario (r1,z1),(r2,z1),(r2,z2),(r1,z2);
    deformación circunferencial εθ = u_r/r e integración con peso 2π·r
    (Gauss 2×2). Tensiones (σr, σz, σθ, τrz) en el centroide. Declarado:
    todos los radios deben ser > 0 (sin nodos en el eje: para sólidos con
    eje se emplaza el primer anillo en r>0 o se usa otro modelo); sin
    fuerzas de volumen ni presión como carga distribuida (el usuario da las
    fuerzas nodales equivalentes, p. ej. de presión interior)."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = []
    for p in nodes:
        v = tuple(_dec(x, "coordenada") for x in p)
        if len(v) != 2:
            raise _fail(ControlStatus.INVALID, "nodo: 2 coordenadas (r, z)")
        if v[0] <= 0:
            raise _fail(ControlStatus.INVALID,
                        "radio debe ser > 0 (sin nodos en el eje en este modelo)")
        pts.append(v)
    ctx = make_context()
    lam = ctx.divide(ctx.multiply(e_mod, nu),
                     ctx.multiply(ctx.add(1, nu), ctx.subtract(1, ctx.multiply(2, nu))))
    mu_s = ctx.divide(e_mod, ctx.multiply(2, ctx.add(1, nu)))
    diag_n = ctx.add(lam, ctx.multiply(2, mu_s))
    dmat = [[diag_n, lam, lam, _D(0)],
            [lam, diag_n, lam, _D(0)],
            [lam, lam, diag_n, _D(0)],
            [_D(0), _D(0), _D(0), mu_s]]
    gauss = ctx.divide(1, decimal_sqrt(3))
    gauss_pts = [(-gauss, -gauss), (gauss, -gauss), (gauss, gauss), (-gauss, gauss)]
    corners_loc = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ndof = 2 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []

    def b_at(xi, eta, coords):
        dn_dloc = [[ctx.multiply(_D("0.25") * sx, ctx.add(1, ctx.multiply(sy, eta))),
                    ctx.multiply(_D("0.25") * sy, ctx.add(1, ctx.multiply(sx, xi)))]
                   for (sx, sy) in corners_loc]
        shape = [ctx.multiply(_D("0.25"), ctx.multiply(ctx.add(1, ctx.multiply(sx, xi)),
                                                       ctx.add(1, ctx.multiply(sy, eta))))
                 for (sx, sy) in corners_loc]
        jac = [[sum((ctx.multiply(dn_dloc[k][a], coords[k][b]) for k in range(4)), _D(0))
                for b in range(2)] for a in range(2)]
        det = ctx.subtract(ctx.multiply(jac[0][0], jac[1][1]),
                           ctx.multiply(jac[0][1], jac[1][0]))
        if det <= 0:
            raise _fail(ControlStatus.INVALID,
                        "elemento invertido o degenerado (detJ ≤ 0)")
        inv = [[ctx.divide(jac[1][1], det), ctx.divide(ctx.minus(jac[0][1]), det)],
               [ctx.divide(ctx.minus(jac[1][0]), det), ctx.divide(jac[0][0], det)]]
        r_g = sum((ctx.multiply(shape[k], coords[k][0]) for k in range(4)), _D(0))
        bmat = [[_D(0)] * 8 for _ in range(4)]
        for k in range(4):
            gr = ctx.add(ctx.multiply(inv[0][0], dn_dloc[k][0]),
                         ctx.multiply(inv[0][1], dn_dloc[k][1]))
            gz = ctx.add(ctx.multiply(inv[1][0], dn_dloc[k][0]),
                         ctx.multiply(inv[1][1], dn_dloc[k][1]))
            bmat[0][2 * k] = gr
            bmat[1][2 * k + 1] = gz
            bmat[2][2 * k] = ctx.divide(shape[k], r_g)
            bmat[3][2 * k] = gz
            bmat[3][2 * k + 1] = gr
        return bmat, det, r_g

    for elem in elements:
        if len(elem) != 4:
            raise _fail(ControlStatus.INVALID, "elemento axisimétrico de 4 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([2 * node, 2 * node + 1])
        ke = [[_D(0)] * 8 for _ in range(8)]
        for xi, eta in gauss_pts:
            bmat, detj, r_g = b_at(xi, eta, coords)
            weight = ctx.multiply(ctx.multiply(2, decimal_pi()),
                                  ctx.multiply(r_g, detj))
            for a in range(8):
                for bb in range(8):
                    acc = _D(0)
                    for i in range(4):
                        for j in range(4):
                            if dmat[i][j] != 0 and bmat[i][a] != 0 and bmat[j][bb] != 0:
                                acc = ctx.add(acc, ctx.multiply(
                                    ctx.multiply(bmat[i][a], dmat[i][j]), bmat[j][bb]))
                    ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(weight, acc))
        for a in range(8):
            for bb in range(8):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((dofs, coords))
    rhs_all = []
    for fr_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([_dec(fr_raw, "Fr"), _dec(fz_raw, "Fz")])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([2 * node, 2 * node + 1])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(2 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, coords in elem_data:
        bmat, _det, _rg = b_at(_D(0), _D(0), coords)
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(8)), _D(0))
                  for i in range(4)]
        stresses.append(tuple(
            sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(4)), _D(0))
            for i in range(4)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_pairs = tuple((disp[2 * i], disp[2 * i + 1]) for i in range(n_nodes))
    return FemAxisymResult(disp_pairs, tuple(stresses), reactions)

# --- Pandeo FEM de viga, Walker y factor geométrico de grieta centrada ---------------------------

def fem_beam_buckling_load_n(*, elements: tuple, supports: tuple) -> Decimal:
    """Carga crítica de pandeo elástico de una viga por elementos finitos.

    Autovalor mínimo de K·φ = λ·Kg·φ (λ = carga axial de compresión crítica)
    por iteración inversa en float, con la rigidez geométrica estándar de
    Euler-Bernoulli (Kg con compresión positiva). Elementos (E, I, L) y
    apoyos (fix_v, fix_θ) como en ``fem_beam_analysis``. Sin cortante ni
    imperfecciones (lineal; declarado)."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "un apoyo por nodo")
    elems = [(float(_pos(e, "E")), float(_pos(i_m4, "I")), float(_pos(l, "L")))
             for e, i_m4, l in elements]
    for fix_v, fix_t in supports:
        if not isinstance(fix_v, bool) or not isinstance(fix_t, bool):
            raise _fail(ControlStatus.INVALID, "apoyos: pares de booleanos (fix_v, fix_theta)")
    ndof = 2 * n_nodes
    stiff = [[0.0] * ndof for _ in range(ndof)]
    geom = [[0.0] * ndof for _ in range(ndof)]
    for idx, (e_mod, inertia, length) in enumerate(elems):
        ei = e_mod * inertia
        l2 = length * length
        l3 = l2 * length
        ke = [[12 * ei / l3, 6 * ei / l2, -12 * ei / l3, 6 * ei / l2],
              [6 * ei / l2, 4 * ei / length, -6 * ei / l2, 2 * ei / length],
              [-12 * ei / l3, -6 * ei / l2, 12 * ei / l3, -6 * ei / l2],
              [6 * ei / l2, 2 * ei / length, -6 * ei / l2, 4 * ei / length]]
        # Kg con P=1 (compresión positiva): (1/(30L))·[[36,3L,-36,3L],...]
        kg = [[36.0, 3 * length, -36.0, 3 * length],
              [3 * length, 4 * l2, -3 * length, -l2],
              [-36.0, -3 * length, 36.0, -3 * length],
              [3 * length, -l2, -3 * length, 4 * l2]]
        dofs = (2 * idx, 2 * idx + 1, 2 * idx + 2, 2 * idx + 3)
        for a in range(4):
            for b in range(4):
                stiff[dofs[a]][dofs[b]] += ke[a][b]
                geom[dofs[a]][dofs[b]] += kg[a][b] / (30.0 * length)
    fixed = set()
    for node, (fix_v, fix_t) in enumerate(supports):
        if fix_v:
            fixed.add(2 * node)
        if fix_t:
            fixed.add(2 * node + 1)
    free = [d for d in range(ndof) if d not in fixed]
    if not free:
        raise _fail(ControlStatus.INVALID, "sin grados de libertad libres")
    kff = [[stiff[i][j] for j in free] for i in free]
    gff = [[geom[i][j] for j in free] for i in free]
    n_free = len(free)
    def _inverse_iteration(start):
        vec = list(start)
        lam_prev = None
        lam_local = None
        for _ in range(300):
            rhs = [sum(gff[i][j] * vec[j] for j in range(n_free)) for i in range(n_free)]
            if all(v == 0.0 for v in rhs):
                raise _fail(ControlStatus.UNSUPPORTED,
                            "rigidez geométrica nula en los grados libres")
            sol = _solve_linear_float([row[:] for row in kff], rhs)
            scale = max(abs(v) for v in sol)
            if scale == 0.0:
                raise _fail(ControlStatus.UNSUPPORTED, "iteración de pandeo degenerada")
            vec = [v / scale for v in sol]
            kv = sum(vec[i] * sum(kff[i][j] * vec[j] for j in range(n_free))
                     for i in range(n_free))
            gv = sum(vec[i] * sum(gff[i][j] * vec[j] for j in range(n_free))
                     for i in range(n_free))
            if gv == 0.0:
                raise _fail(ControlStatus.UNSUPPORTED,
                            "rigidez geométrica nula en los grados libres")
            lam_local = kv / gv
            if lam_prev is not None and abs(lam_local - lam_prev) <= \
                    1e-12 * max(1.0, abs(lam_local)):
                break
            lam_prev = lam_local
        return lam_local

    # Dos arranques (rampa y alternante): un arranque simétrico puede ser
    # ortogonal al modo fundamental (p. ej. SS con 1 elemento: 60EI/L² en vez
    # de 12EI/L²); se toma el menor autovalor positivo de ambos.
    candidates = []
    for start in ([float(i + 1) for i in range(n_free)],
                  [1.0 if i % 2 == 0 else -1.0 for i in range(n_free)]):
        cand = _inverse_iteration(start)
        if cand is not None and cand > 0:
            candidates.append(cand)
    if not candidates:
        raise _fail(ControlStatus.UNSUPPORTED, "sin modo de pandeo positivo")
    return _D(str(min(candidates)))


def fatigue_walker_life(*, initial_crack_m: object, critical_crack_m: object,
                        stress_range_mpa: object, paris_coefficient: object,
                        paris_exponent: object, mean_stress_ratio: object,
                        walker_exponent: object, geometry_factor: object = _D(1),
                        threshold_delta_k_mpa_sqrt_m: object = None) -> ParisLifeResult:
    """Vida de Paris-Walker: da/dN = C·[ΔK·(1−R)^(γ−1)]^m, con Y constante.

    γ=1 recupera Paris plano; γ=0 usa ΔKmax (ΔK/(1−R)). Dominio declarado
    0 ≤ R < 1 y 0 ≤ γ ≤ 1 (sin cierre de grieta; el umbral, si se da, se
    aplica sobre el ΔK efectivo de Walker en a_i vía ``fatigue_paris_life``)."""
    ctx = make_context()
    ratio_r = _dec(mean_stress_ratio, "cociente R")
    if not (0 <= ratio_r < 1):
        raise _fail(ControlStatus.INVALID, "R debe estar en [0, 1) en este modelo")
    gamma_w = _dec(walker_exponent, "exponente de Walker γ")
    if not (0 <= gamma_w <= 1):
        raise _fail(ControlStatus.INVALID, "γ debe estar en [0, 1] en este modelo")
    d_sigma = _pos(stress_range_mpa, "rango de tensión Δσ")
    eff_sigma = ctx.multiply(
        d_sigma, ctx.power(ctx.subtract(1, ratio_r), ctx.subtract(gamma_w, 1)))
    return fatigue_paris_life(
        initial_crack_m=initial_crack_m, critical_crack_m=critical_crack_m,
        stress_range_mpa=eff_sigma, paris_coefficient=paris_coefficient,
        paris_exponent=paris_exponent, geometry_factor=geometry_factor,
        threshold_delta_k_mpa_sqrt_m=threshold_delta_k_mpa_sqrt_m)


def geometry_factor_center_crack_finite_width(*, crack_half_length_m: object,
                                              plate_width_m: object) -> Decimal:
    """Factor geométrico Y de grieta centrada en placa finita: Y = √(sec(π·a/W)).

    a = semilongitud de grieta, W = ancho de placa; válido para a/W < 0,5
    (aproximación clásica de Isida; declarada)."""
    a_crack = _pos(crack_half_length_m, "semilongitud de grieta")
    width = _pos(plate_width_m, "ancho de placa")
    ctx = make_context()
    ratio = ctx.divide(a_crack, width)
    if ratio >= _D("0.5"):
        raise _fail(ControlStatus.INVALID, "se exige a/W < 0.5")
    cos_v = decimal_cos(ctx.multiply(decimal_pi(), ratio))
    if cos_v <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "secante no positiva en el rango dado")
    return decimal_sqrt(ctx.divide(1, cos_v))

# --- Plasticidad uniaxial (barra elastoplástica con endurecimiento isótropo) ---------------------

@dataclass(frozen=True)
class ElastoplasticBarResult:
    stresses_pa: tuple
    plastic_strains: tuple
    cumulative_plastic_strain: Decimal
    final_stress_pa: Decimal


def elastoplastic_bar_stress_history(*, youngs_modulus_pa: object,
                                     yield_stress_pa: object,
                                     hardening_modulus_pa: object,
                                     total_strains: tuple) -> ElastoplasticBarResult:
    """Historia tensión-deformación de una barra 1D elastoplástica (return radial).

    Deformación total impuesta por pasos; tensión de fluencia isótropa
    σ_y(κ) = σ_y0 + H·κ con κ la deformación plástica acumulada. Corrección
    plástica Δγ = (|σ_trial| − σ_y(κ_prev))/(E+H) cuando hay fluencia.
    Sin endurecimiento cinemático (el límite elástico inverso crece con κ)."""
    if not total_strains:
        raise _fail(ControlStatus.INVALID, "sin historia de deformación")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    sig_y0 = _pos(yield_stress_pa, "tensión de fluencia")
    hardening = _nonneg(hardening_modulus_pa, "módulo de endurecimiento")
    ctx = make_context()
    ep = _D(0)
    kappa = _D(0)
    stresses = []
    plastic = []
    for raw in total_strains:
        eps = _dec(raw, "deformación total")
        trial = ctx.multiply(e_mod, ctx.subtract(eps, ep))
        sig_y = ctx.add(sig_y0, ctx.multiply(hardening, kappa))
        if ctx.abs(trial) <= sig_y:
            sigma = trial
        else:
            sign = _D(1) if trial > 0 else _D(-1)
            d_gamma = ctx.divide(ctx.subtract(ctx.abs(trial), sig_y),
                                 ctx.add(e_mod, hardening))
            sigma = ctx.subtract(trial, ctx.multiply(sign, ctx.multiply(e_mod, d_gamma)))
            ep = ctx.add(ep, ctx.multiply(sign, d_gamma))
            kappa = ctx.add(kappa, d_gamma)
        stresses.append(sigma)
        plastic.append(ep)
    return ElastoplasticBarResult(tuple(stresses), tuple(plastic), kappa, stresses[-1])

# --- Palanca con brida flexible (viga de brida + muelle de tornillo + contacto) ------------------

@dataclass(frozen=True)
class BoltPryingFlexibleResult:
    bolt_force_n: Decimal
    prying_force_n: Decimal
    contact_active: bool
    bolt_elongation_m: Decimal
    edge_deflection_m: Decimal


def bolted_joint_prying_flexible(*, external_load_per_bolt_n: object,
                                 bolt_stiffness_n_m: object,
                                 flange_youngs_modulus_pa: object,
                                 flange_width_m: object, flange_thickness_m: object,
                                 load_arm_b_m: object, prying_arm_a_m: object,
                                 stem_rotational_stiffness_n_m_rad: object
                                 ) -> BoltPryingFlexibleResult:
    """Fuerza de tornillo con palanca y brida flexible (modelo de viga declarado).

    Semibrida como viga Euler-Bernoulli de dos tramos (raíz en el vástago →
    tornillo a distancia b → borde a distancia a más): muelle del tornillo
    k_b en el nudo 1, rigidez rotacional de la raíz k_θ en el nudo 0 (ambas
    como datos) y contacto unilateral en el borde (v ≥ 0, conjunto activo).
    Sin contacto el tornillo carga P; con contacto tiende al factor rígido
    (a+b)/a según rigideces. Declarado: sin precarga en este modelo (úsese
    ``preloaded_bolted_joint`` para el reparto Φ sin palanca)."""
    load_p = _nonneg(external_load_per_bolt_n, "carga exterior por tornillo")
    k_bolt = _pos(bolt_stiffness_n_m, "rigidez del tornillo")
    e_mod = _pos(flange_youngs_modulus_pa, "módulo de la brida")
    width = _pos(flange_width_m, "ancho de brida tributario")
    thick = _pos(flange_thickness_m, "espesor de brida")
    arm_b = _pos(load_arm_b_m, "brazo b (tornillo-carga)")
    arm_a = _pos(prying_arm_a_m, "brazo a (tornillo-borde)")
    k_root = _pos(stem_rotational_stiffness_n_m_rad, "rigidez rotacional de raíz")
    ctx = make_context()
    inertia = ctx.divide(ctx.multiply(width, ctx.multiply(ctx.multiply(thick, thick), thick)), 12)
    ei = ctx.multiply(e_mod, inertia)
    stiff = [[_D(0)] * 6 for _ in range(6)]

    def add_beam(n1, n2, length):
        l2 = ctx.multiply(length, length)
        l3 = ctx.multiply(l2, length)
        ke = [[ctx.divide(ctx.multiply(12, ei), l3), ctx.divide(ctx.multiply(6, ei), l2),
               ctx.divide(ctx.multiply(-12, ei), l3), ctx.divide(ctx.multiply(6, ei), l2)],
              [ctx.divide(ctx.multiply(6, ei), l2), ctx.divide(ctx.multiply(4, ei), length),
               ctx.divide(ctx.multiply(-6, ei), l2), ctx.divide(ctx.multiply(2, ei), length)],
              [ctx.divide(ctx.multiply(-12, ei), l3), ctx.divide(ctx.multiply(-6, ei), l2),
               ctx.divide(ctx.multiply(12, ei), l3), ctx.divide(ctx.multiply(-6, ei), l2)],
              [ctx.divide(ctx.multiply(6, ei), l2), ctx.divide(ctx.multiply(2, ei), length),
               ctx.divide(ctx.multiply(-6, ei), l2), ctx.divide(ctx.multiply(4, ei), length)]]
        dofs = [2 * n1, 2 * n1 + 1, 2 * n2, 2 * n2 + 1]
        for a in range(4):
            for b in range(4):
                stiff[dofs[a]][dofs[b]] = ctx.add(stiff[dofs[a]][dofs[b]], ke[a][b])

    add_beam(0, 1, arm_b)
    add_beam(1, 2, arm_a)
    stiff[2][2] = ctx.add(stiff[2][2], k_bolt)
    stiff[1][1] = ctx.add(stiff[1][1], k_root)
    rhs = [load_p, _D(0), _D(0), _D(0), _D(0), _D(0)]

    def solve_with(fixed):
        free = [d for d in range(6) if d not in fixed]
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs[i] for i in free], ctx)
        u = [_D(0)] * 6
        for dof, val in zip(free, sol):
            u[dof] = val
        return u

    u_free = solve_with(set())
    if u_free[4] >= 0:
        bolt_force = ctx.multiply(k_bolt, u_free[2])
        return BoltPryingFlexibleResult(bolt_force, _D(0), False,
                                        u_free[2], u_free[4])
    u = solve_with({4})
    bolt_force = ctx.multiply(k_bolt, u[2])
    prying = ctx.subtract(bolt_force, load_p)
    return BoltPryingFlexibleResult(bolt_force, prying, True, u[2], _D(0))


def sgp4_propagate_tle_lines(*, line1: str, line2: str, dt_s: object,
                             whichconst: str = "wgs72"):
    """SGP4 desde las dos líneas TLE en texto (parseo + propagación del motor)."""
    from academic_core.domain.circuits.orbital.sgp4 import sgp4_propagate_tle

    return sgp4_propagate_tle(parse_tle(line1, line2), dt_s=dt_s,
                              whichconst=whichconst)

# --- Ala finita y turbomaquinaria media (Euler) --------------------------------------------------

def finite_wing_lift_slope_per_rad(*, section_lift_slope_per_rad: object,
                                   aspect_ratio: object,
                                   oswald_efficiency: object) -> Decimal:
    """Pendiente de sustentación de ala finita (línea sustentadora simple).

    a = a0 / (1 + a0/(π·AR·e)), con a0 la pendiente del perfil por radián,
    AR la relación de aspecto y e el factor de Oswald (datos)."""
    a0 = _pos(section_lift_slope_per_rad, "pendiente del perfil a0")
    ar = _pos(aspect_ratio, "relación de aspecto")
    eff = _pos(oswald_efficiency, "factor de Oswald e")
    ctx = make_context()
    denom = ctx.add(1, ctx.divide(a0, ctx.multiply(ctx.multiply(decimal_pi(), ar), eff)))
    return ctx.divide(a0, denom)


def finite_wing_lift_coefficient(*, section_lift_slope_per_deg: object,
                                 aspect_ratio: object, oswald_efficiency: object,
                                 angle_of_attack_deg: object,
                                 zero_lift_angle_deg: object) -> Decimal:
    """C_L de ala finita desde datos de enunciado en grados.

    Convierte a0 de por grado a por radián dentro del motor y aplica
    C_L = a·(α − α0) con la pendiente de ala finita
    (:func:`finite_wing_lift_slope_per_rad`)."""
    a0_deg = _pos(section_lift_slope_per_deg, "pendiente del perfil a0")
    alpha = _dec(angle_of_attack_deg, "ángulo de ataque")
    alpha0 = _dec(zero_lift_angle_deg, "ángulo de sustentación nula")
    ctx = make_context()
    a0_rad = ctx.multiply(a0_deg, ctx.divide(180, decimal_pi()))
    slope = finite_wing_lift_slope_per_rad(
        section_lift_slope_per_rad=a0_rad, aspect_ratio=aspect_ratio,
        oswald_efficiency=oswald_efficiency)
    delta_rad = ctx.multiply(ctx.subtract(alpha, alpha0),
                             ctx.divide(decimal_pi(), 180))
    return ctx.multiply(slope, delta_rad)


def turbomachinery_euler_specific_work_j_kg(
        *, inlet_blade_speed_m_s: object, inlet_tangential_velocity_m_s: object,
        outlet_blade_speed_m_s: object, outlet_tangential_velocity_m_s: object) -> Decimal:
    """Trabajo específico de Euler w = U2·Vθ2 − U1·Vθ1 (J/kg).

    Positivo = trabajo entregado al fluido (compresor); en turbina con
    triángulos típicos resulta negativo (trabajo extraído). Componentes
    tangenciales Vθ como datos (signo según el sentido de rotación dado)."""
    u1 = _dec(inlet_blade_speed_m_s, "velocidad de pala entrada U1")
    v1 = _dec(inlet_tangential_velocity_m_s, "velocidad tangencial entrada Vθ1")
    u2 = _dec(outlet_blade_speed_m_s, "velocidad de pala salida U2")
    v2 = _dec(outlet_tangential_velocity_m_s, "velocidad tangencial salida Vθ2")
    ctx = make_context()
    return ctx.subtract(ctx.multiply(u2, v2), ctx.multiply(u1, v1))


def turbomachinery_temperature_rise_k(*, specific_work_j_kg: object,
                                      specific_heat_capacity_j_kg_k: object) -> Decimal:
    """Salto de temperatura de estancamiento: ΔT0 = w/cp (trabajo de Euler)."""
    work = _dec(specific_work_j_kg, "trabajo específico")
    cp = _pos(specific_heat_capacity_j_kg_k, "calor específico cp")
    ctx = make_context()
    return ctx.divide(work, cp)

import math


# --- Monte Carlo orbital y CR3BP (float declarado) ------------------------------------------------

@dataclass(frozen=True)
class MonteCarloResult:
    position_mean_m: tuple
    position_std_m: tuple
    velocity_mean_m_s: tuple
    velocity_std_m_s: tuple
    radius_mean_m: Decimal
    radius_std_m: Decimal
    num_samples: int


def _cholesky6(cov):
    """Cholesky float 6×6; covarianza no definida positiva → UNSUPPORTED."""
    n = 6
    chol = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = cov[i][j] - sum(chol[i][k] * chol[j][k] for k in range(j))
            if i == j:
                if s < -1e-9 * max(1.0, abs(cov[i][i])):
                    raise _fail(ControlStatus.UNSUPPORTED,
                                "la covarianza no es definida positiva")
                chol[i][j] = math.sqrt(max(s, 0.0))
            elif chol[j][j] > 0.0:
                chol[i][j] = s / chol[j][j]
            elif abs(s) > 1e-9 * max(1.0, abs(cov[i][i]), abs(cov[j][j])):
                raise _fail(ControlStatus.UNSUPPORTED,
                            "la covarianza no es definida positiva")
            else:
                chol[i][j] = 0.0
    return chol


def monte_carlo_orbital_propagation(*, nominal_r_m: tuple, nominal_v_m_s: tuple,
                                    covariance_6x6: tuple, mu_m3_s2: object,
                                    dt_s: object, num_samples: int,
                                    seed: int) -> MonteCarloResult:
    """Monte Carlo de propagación kepleriana dos-cuerpos con estado inicial gaussiano.

    Muestrea el estado inicial nominal + L·z (covarianza 6×6 dada, semilla
    determinista) y propaga cada muestra con RK4 de dos cuerpos (paso interno
    ≈30 s). Estadística poblacional (ddof=0) del estado final. En float
    (declarado): pensado para dispersiones de misión, no para efemérides."""
    import random as _random

    r0_nom = _vec3(nominal_r_m, "r nominal")
    v0_nom = _vec3(nominal_v_m_s, "v nominal")
    mu_v = _pos(mu_m3_s2, "mu")
    dt_v = _dec(dt_s, "dt")
    if isinstance(num_samples, bool) or not isinstance(num_samples, int) or num_samples < 1:
        raise _fail(ControlStatus.INVALID, "num_samples: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    if len(covariance_6x6) != 6 or any(len(row) != 6 for row in covariance_6x6):
        raise _fail(ControlStatus.INVALID, "covariance_6x6: matriz 6x6")
    cov = [[float(_dec(covariance_6x6[i][j], "covarianza")) for j in range(6)]
           for i in range(6)]
    chol = _cholesky6(cov)
    mu_f = float(mu_v)
    dt_f = float(dt_v)
    steps = max(50, math.ceil(abs(dt_f) / 30.0)) if dt_f != 0 else 1
    if num_samples * steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "trabajo excesivo (muestras × pasos): reduce muestras o dt")
    h_step = dt_f / steps
    rng = _random.Random(seed)
    finals_r = []
    finals_v = []
    radii = []

    def accel(rx, ry, rz):
        r2 = rx * rx + ry * ry + rz * rz
        inv_r3 = 1.0 / (r2 * math.sqrt(r2))
        return -mu_f * rx * inv_r3, -mu_f * ry * inv_r3, -mu_f * rz * inv_r3

    for _sample in range(num_samples):
        z = [rng.gauss(0.0, 1.0) for _ in range(6)]
        delta = [sum(chol[i][j] * z[j] for j in range(6)) for i in range(6)]
        state = [float(r0_nom[a]) + delta[a] for a in range(3)] \
            + [float(v0_nom[a]) + delta[3 + a] for a in range(3)]
        for _step in range(steps):
            def deriv(s):
                ax, ay, az = accel(s[0], s[1], s[2])
                return [s[3], s[4], s[5], ax, ay, az]

            k1 = deriv(state)
            s2 = [state[i] + 0.5 * h_step * k1[i] for i in range(6)]
            k2 = deriv(s2)
            s3 = [state[i] + 0.5 * h_step * k2[i] for i in range(6)]
            k3 = deriv(s3)
            s4 = [state[i] + h_step * k3[i] for i in range(6)]
            k4 = deriv(s4)
            state = [state[i] + h_step * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                     for i in range(6)]
        finals_r.append(state[:3])
        finals_v.append(state[3:])
        radii.append(math.sqrt(sum(x * x for x in state[:3])))

    def mean_std(values):
        mean = sum(values) / len(values)
        var = sum((v - mean) ** 2 for v in values) / len(values)
        return mean, math.sqrt(var)

    pos_mean, pos_std, vel_mean, vel_std = [], [], [], []
    for a in range(3):
        m_, s_ = mean_std([f[a] for f in finals_r])
        pos_mean.append(m_)
        pos_std.append(s_)
        m_, s_ = mean_std([f[a] for f in finals_v])
        vel_mean.append(m_)
        vel_std.append(s_)
    rad_mean, rad_std = mean_std(radii)
    return MonteCarloResult(
        tuple(_D(str(v)) for v in pos_mean), tuple(_D(str(v)) for v in pos_std),
        tuple(_D(str(v)) for v in vel_mean), tuple(_D(str(v)) for v in vel_std),
        _D(str(rad_mean)), _D(str(rad_std)), num_samples)


@dataclass(frozen=True)
class Cr3bpResult:
    final_state: tuple
    jacobi_initial: Decimal
    jacobi_final: Decimal


def _cr3bp_f(x, mu_f):
    d1 = max(abs(x + mu_f), 1e-12)
    d2 = max(abs(x - 1.0 + mu_f), 1e-12)
    return (x - (1.0 - mu_f) * (x + mu_f) / d1 ** 3
            - mu_f * (x - 1.0 + mu_f) / d2 ** 3)


def cr3bp_collinear_points(*, mu: object) -> tuple:
    """Puntos de Lagrange colineales L3 < L1 < L2 del CR3BP plano (unidades canónicas).

    Raíces de f(x) = x − (1−μ)(x+μ)/|x+μ|³ − μ(x−1+μ)/|x−1+μ|³ por barrido con
    bisección; μ ∈ (0, 0.5) exigido (orden de los primarios)."""
    mu_v = _pos(mu, "mu")
    mu_f = float(mu_v)
    if not (0.0 < mu_f < 0.5):
        raise _fail(ControlStatus.INVALID, "mu debe estar en (0, 0.5)")
    roots = []
    prev_x = -2.0
    prev_f = _cr3bp_f(prev_x, mu_f)
    steps = 4000
    for i in range(1, steps + 1):
        x = -2.0 + 4.0 * i / steps
        if abs(x + mu_f) < 1e-9 or abs(x - 1.0 + mu_f) < 1e-9:
            prev_x, prev_f = x, None
            continue
        fx = _cr3bp_f(x, mu_f)
        crosses_singularity = ((prev_x + mu_f) * (x + mu_f) < 0
                             or (prev_x - 1.0 + mu_f) * (x - 1.0 + mu_f) < 0)
        if prev_f is not None and fx == 0.0 and not crosses_singularity:
            roots.append(x)
        elif prev_f is not None and fx * prev_f < 0 and not crosses_singularity:
            lo, hi = prev_x, x
            flo = prev_f
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                fm = _cr3bp_f(mid, mu_f)
                if flo * fm <= 0:
                    hi = mid
                else:
                    lo, flo = mid, fm
            roots.append(0.5 * (lo + hi))
        prev_x, prev_f = x, fx
    if len(roots) != 3:
        raise _fail(ControlStatus.UNSUPPORTED,
                    f"se esperaban 3 puntos colineales y se hallaron {len(roots)}")
    roots_sorted = sorted(roots)
    return tuple(_D(str(v)) for v in roots_sorted)


def cr3bp_propagate(*, state0: tuple, mu: object, duration_tu: object,
                    step_tu: object) -> Cr3bpResult:
    """Propaga el CR3BP plano (RK4 en float, unidades canónicas) y devuelve el
    estado final con la constante de Jacobi inicial/final (invariante)."""
    mu_v = _pos(mu, "mu")
    mu_f = float(mu_v)
    if not (0.0 < mu_f < 0.5):
        raise _fail(ControlStatus.INVALID, "mu debe estar en (0, 0.5)")
    if len(state0) != 4:
        raise _fail(ControlStatus.INVALID, "state0: (x, y, vx, vy)")
    state = [float(_dec(v, "estado CR3BP")) for v in state0]
    duration = float(_dec(duration_tu, "duración"))
    step = float(_pos(step_tu, "paso"))
    n_steps = int(math.ceil(abs(duration) / step)) if duration != 0 else 0
    if n_steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos CR3BP")

    def jacobi(s):
        r1 = math.hypot(s[0] + mu_f, s[1])
        r2 = math.hypot(s[0] - 1.0 + mu_f, s[1])
        return (s[0] ** 2 + s[1] ** 2 + 2.0 * (1.0 - mu_f) / r1
                + 2.0 * mu_f / r2 - (s[2] ** 2 + s[3] ** 2))

    def deriv(s):
        x, y, vx, vy = s
        r1sq = (x + mu_f) ** 2 + y * y
        r2sq = (x - 1.0 + mu_f) ** 2 + y * y
        r1 = math.sqrt(r1sq)
        r2 = math.sqrt(r2sq)
        ax = 2 * vy + x - (1.0 - mu_f) * (x + mu_f) / (r1sq * r1) \
            - mu_f * (x - 1.0 + mu_f) / (r2sq * r2)
        ay = -2 * vx + y - (1.0 - mu_f) * y / (r1sq * r1) - mu_f * y / (r2sq * r2)
        return [vx, vy, ax, ay]

    jacobi0 = jacobi(state)
    h_step = duration / n_steps if n_steps else 0.0
    for _ in range(n_steps):
        k1 = deriv(state)
        s2 = [state[i] + 0.5 * h_step * k1[i] for i in range(4)]
        k2 = deriv(s2)
        s3 = [state[i] + 0.5 * h_step * k2[i] for i in range(4)]
        k3 = deriv(s3)
        s4 = [state[i] + h_step * k3[i] for i in range(4)]
        k4 = deriv(s4)
        state = [state[i] + h_step * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(4)]
    return Cr3bpResult(tuple(_D(str(v)) for v in state),
                       _D(str(jacobi0)), _D(str(jacobi(state))))

# --- Cercha espacial 3D, palanca en unión atornillada y pandeo de cilindro -----------------------

@dataclass(frozen=True)
class FemTruss3dResult:
    displacements_m: tuple
    element_axial_forces_n: tuple  # tracción positiva
    reactions: tuple  # plano, 3 por nodo


def fem_truss3d_analysis(*, nodes: tuple, elements: tuple, nodal_forces_n: tuple,
                         supports: tuple) -> FemTruss3dResult:
    """Cercha espacial de barras de dos fuerzas (rigidez axial EA/L rotada).

    Elementos (ni, nj, E, A); cargas (Fx, Fy, Fz) y apoyos de 3 booleanos por
    nodo; solo traslaciones (sin momentos en los nudos, declarado)."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    ctx = make_context()
    pts = [_vec3(p, "coordenadas de nodo") for p in nodes]
    n_nodes = len(pts)
    if len(nodal_forces_n) != n_nodes or len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una carga y un apoyo por nodo")
    ndof = 3 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []
    for elem in elements:
        if len(elem) != 4:
            raise _fail(ControlStatus.INVALID, "elemento de cercha: (ni, nj, E, A)")
        ni, nj, e_raw, a_raw = elem
        for nd in (ni, nj):
            if isinstance(nd, bool) or not isinstance(nd, int) or not (0 <= nd < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {nd}")
        e_mod = _pos(e_raw, "E")
        area = _pos(a_raw, "A")
        dvec = tuple(ctx.subtract(pts[nj][k], pts[ni][k]) for k in range(3))
        length = _norm(ctx, dvec)
        if length == 0:
            raise _fail(ControlStatus.INVALID, "elemento de longitud nula")
        direction = tuple(ctx.divide(dvec[k], length) for k in range(3))
        k_axial = ctx.divide(ctx.multiply(e_mod, area), length)
        dofs = [3 * ni, 3 * ni + 1, 3 * ni + 2, 3 * nj, 3 * nj + 1, 3 * nj + 2]
        for a in range(3):
            for b in range(3):
                val = ctx.multiply(k_axial, ctx.multiply(direction[a], direction[b]))
                stiff[dofs[a]][dofs[b]] = ctx.add(stiff[dofs[a]][dofs[b]], val)
                stiff[dofs[a]][dofs[b + 3]] = ctx.subtract(stiff[dofs[a]][dofs[b + 3]], val)
                stiff[dofs[a + 3]][dofs[b]] = ctx.subtract(stiff[dofs[a + 3]][dofs[b]], val)
                stiff[dofs[a + 3]][dofs[b + 3]] = ctx.add(stiff[dofs[a + 3]][dofs[b + 3]], val)
        elem_data.append((ni, nj, k_axial, direction))
    rhs_all = []
    for load in nodal_forces_n:
        if len(load) != 3:
            raise _fail(ControlStatus.INVALID, "carga nodal: 3 componentes")
        rhs_all.extend(_dec(v, "carga nodal") for v in load)
    fixed = set()
    for node, sup in enumerate(supports):
        if len(sup) != 3 or any(not isinstance(s, bool) for s in sup):
            raise _fail(ControlStatus.INVALID, "apoyo: 3 booleanos por nodo")
        for d, is_fixed in enumerate(sup):
            if is_fixed:
                fixed.add(3 * node + d)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    axial_forces = []
    for ni, nj, k_axial, direction in elem_data:
        elong = sum((ctx.multiply(ctx.subtract(disp[3 * nj + a], disp[3 * ni + a]),
                                   direction[a]) for a in range(3)), _D(0))
        axial_forces.append(ctx.multiply(k_axial, elong))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_triples = tuple(tuple(disp[3 * i + k] for k in range(3)) for i in range(n_nodes))
    return FemTruss3dResult(disp_triples, tuple(axial_forces), reactions)


@dataclass(frozen=True)
class BoltPryingResult:
    external_forces_n: tuple
    bolt_forces_n: tuple
    prying_forces_n: tuple
    max_bolt_force_n: Decimal


def bolted_joint_prying(*, bolt_offsets_m: tuple, axial_force_n: object,
                        overturning_moment_n_m: object, prying_arm_a_m: object,
                        load_arm_b_m: object) -> BoltPryingResult:
    """Fuerza en tornillos con efecto palanca (prying) simplificado de placa rígida.

    Reparto rígido F_ext,i = F/n + M·y_i/Σy² (como ``bolted_joint_tension_group``);
    en el lado traccionado, el equilibrio de la placa hasta el contacto en el
    borde (a = distancia tornillo→borde, b = tornillo→línea de carga) amplifica
    el tornillo por (a+b)/a y la diferencia es la fuerza de palanca; en
    compresión no hay palanca. Declarado: placa rígida y contacto en el borde
    (sin flexibilidad de brida tipo Shigley ni precarga)."""
    if not bolt_offsets_m:
        raise _fail(ControlStatus.INVALID, "sin tornillos")
    ctx = make_context()
    arm_a = _pos(prying_arm_a_m, "brazo a (tornillo-borde)")
    arm_b = _nonneg(load_arm_b_m, "brazo b (tornillo-carga)")
    offs = [_dec(y, "offset del tornillo") for y in bolt_offsets_m]
    axial = _dec(axial_force_n, "carga axial")
    moment = _dec(overturning_moment_n_m, "momento de vuelco")
    sum_y2 = sum((ctx.multiply(y, y) for y in offs), _D(0))
    if moment != 0 and sum_y2 == 0:
        raise _fail(ControlStatus.INVALID, "momento con Σy² = 0")
    factor = ctx.divide(ctx.add(arm_a, arm_b), arm_a)
    externals = []
    bolt_forces = []
    prying = []
    for y in offs:
        f_ext = ctx.add(ctx.divide(axial, len(offs)),
                        ctx.divide(ctx.multiply(moment, y), sum_y2) if sum_y2 else _D(0))
        if f_ext > 0:
            f_bolt = ctx.multiply(f_ext, factor)
        else:
            f_bolt = f_ext
        externals.append(f_ext)
        bolt_forces.append(f_bolt)
        prying.append(ctx.subtract(f_bolt, f_ext))
    return BoltPryingResult(tuple(externals), tuple(bolt_forces),
                            tuple(prying), max(bolt_forces))


def axial_shell_buckling_stress_pa(*, youngs_modulus_pa: object, poisson_ratio: object,
                                   thickness_m: object, radius_m: object,
                                   knockdown_factor: object = _D(1)) -> Decimal:
    """Tensión crítica clásica de pandeo elástico de un cilindro bajo compresión axial.

    σ_cr = k·E·t / (R·√(3(1−ν²))) (fórmula clásica lineal de Donnell; para
    ν=0,3 vale ≈0,605·k·E·t/R). ``knockdown_factor`` en (0,1] como dato
    (imperfección real; 1 = clásico sin reducir). Sin presión ni cargas
    combinadas (declarado)."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    thick = _pos(thickness_m, "espesor")
    radius = _pos(radius_m, "radio")
    knock = _dec(knockdown_factor, "factor de reducción")
    if not (0 < knock <= 1):
        raise _fail(ControlStatus.INVALID, "el factor de reducción debe estar en (0, 1]")
    ctx = make_context()
    denom = ctx.multiply(radius, decimal_sqrt(
        ctx.multiply(3, ctx.subtract(1, ctx.multiply(nu, nu)))))
    return ctx.divide(ctx.multiply(ctx.multiply(knock, e_mod), thick), denom)

# --- Unión atornillada pretensada (precarga + flexión fuera del plano) ---------------------------

@dataclass(frozen=True)
class PreloadedJointResult:
    external_forces_n: tuple
    bolt_forces_total_n: tuple
    clamp_forces_n: tuple
    max_bolt_force_n: Decimal
    min_clamp_force_n: Decimal
    separated: bool
    proof_utilization: object  # Decimal si se da proof_force_n; None en caso contrario


def preloaded_bolted_joint(*, bolt_offsets_m: tuple, axial_force_n: object,
                           overturning_moment_n_m: object, stiffness_ratio: object,
                           preload_force_n: object = None,
                           tightening_torque_n_m: object = None,
                           nominal_diameter_m: object = None,
                           nut_factor_k: object = _D("0.2"),
                           proof_force_n: object = None) -> PreloadedJointResult:
    """Junta atornillada pretensada con tracción axial y momento de vuelco.

    Reparación rígida de placa (como ``bolted_joint_tension_group``) combinada
    con el reparto de rigideces de Shigley: con Φ = kb/(kb+km) como dato
    (0<Φ<1), la carga exterior por tornillo F_ext_i = F/n + M·y_i/Σy² eleva la
    fuerza en el tornillo a Fpre + Φ·F_ext_i y reduce el apriete a
    Fpre − (1−Φ)·F_ext_i; hay separación local si el apriete se anula.
    La precarga se da directa o vía par con ``bolt_preload`` (exactamente una
    ruta). Sin efecto palanca (prying) — declarado: Φ constante y placa rígida.
    """
    if not bolt_offsets_m:
        raise _fail(ControlStatus.INVALID, "sin tornillos")
    if (preload_force_n is None) == (tightening_torque_n_m is None):
        raise _fail(ControlStatus.INVALID, "dé exactamente uno: precarga o par de apriete")
    ctx = make_context()
    phi = _dec(stiffness_ratio, "factor Φ")
    if not (0 < phi < 1):
        raise _fail(ControlStatus.INVALID, "Φ debe estar en (0, 1)")
    if preload_force_n is not None:
        preload = _nonneg(preload_force_n, "precarga por tornillo")
    else:
        if nominal_diameter_m is None:
            raise _fail(ControlStatus.INVALID,
                        "diámetro nominal requerido para precarga por par")
        bp = bolt_preload(tightening_torque_n_m=tightening_torque_n_m,
                          nominal_diameter_m=nominal_diameter_m,
                          nut_factor_k=nut_factor_k)
        preload = bp.preload_n
    proof = _pos(proof_force_n, "carga de prueba del tornillo") \
        if proof_force_n is not None else None
    offs = [_dec(y, "offset del tornillo") for y in bolt_offsets_m]
    axial = _dec(axial_force_n, "carga axial")
    moment = _dec(overturning_moment_n_m, "momento de vuelco")
    sum_y2 = sum((ctx.multiply(y, y) for y in offs), _D(0))
    if moment != 0 and sum_y2 == 0:
        raise _fail(ControlStatus.INVALID, "momento con Σy² = 0")
    n_bolts = len(offs)
    one_minus_phi = ctx.subtract(1, phi)
    externals = []
    bolt_forces = []
    clamp_forces = []
    for y in offs:
        f_ext = ctx.add(ctx.divide(axial, n_bolts),
                        ctx.divide(ctx.multiply(moment, y), sum_y2) if sum_y2 else _D(0))
        externals.append(f_ext)
        bolt_forces.append(ctx.add(preload, ctx.multiply(phi, f_ext)))
        clamp_forces.append(ctx.subtract(preload, ctx.multiply(one_minus_phi, f_ext)))
    max_bolt = max(bolt_forces)
    min_clamp = min(clamp_forces)
    util = ctx.divide(max_bolt, proof) if proof is not None else None
    return PreloadedJointResult(tuple(externals), tuple(bolt_forces),
                                tuple(clamp_forces), max_bolt, min_clamp,
                                min_clamp <= 0, util)

@dataclass(frozen=True)
class FidelityBenchmarkResult:
    samples: int
    duration_s: Decimal
    step_s: Decimal
    kepler_final_r_m: tuple
    rk4_2body_final_r_m: tuple
    rk4_full_final_r_m: tuple
    div_kepler_rk42_final_km: Decimal
    div_kepler_rk42_max_km: Decimal
    div_kepler_rk42_rms_km: Decimal
    div_kepler_full_final_km: Decimal
    div_kepler_full_max_km: Decimal
    div_kepler_full_rms_km: Decimal
    div_full_vs_2body_final_km: Decimal


def propagation_fidelity_benchmark(*, r0_m: tuple, v0_m_s: tuple,
                                   mu_m3_s2: object, duration_s: object,
                                   step_s: object, j2: object = None,
                                   body_radius_m: object = None,
                                   ballistic_coefficient_kg_m2: object = None,
                                   density_reference_kg_m3: object = None,
                                   density_reference_altitude_m: object = None,
                                   density_scale_height_m: object = None,
                                   sample_every_steps: int = 10) -> FidelityBenchmarkResult:
    """Benchmark de fidelidad de propagación (Oleada 6): mismo estado inicial
    propagado con (a) Kepler analítico dos-cuerpos del motor, (b) RK4 con
    solo gravedad puntual y (c) RK4 con la pila de fuerzas completa
    (`PerturbedAcceleration`: J2/arrastre según datos). Divergencias en km
    (final/máxima/RMS sobre muestras) entre modelos: (a)-(b) aisla el error
    del integrador RK4 al paso dado; (a)-(c) mide el efecto físico de las
    perturbaciones. Determinista para paso/duración dados."""
    r0 = _vec3(r0_m, "r0")
    v0 = _vec3(v0_m_s, "v0")
    mu = _pos(mu_m3_s2, "mu")
    duration = _pos(duration_s, "duración")
    step = _pos(step_s, "paso")
    if isinstance(sample_every_steps, bool) or not isinstance(sample_every_steps, int) \
            or sample_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "sample_every_steps: entero >= 1")
    j2_v = None if j2 is None else _nonneg(j2, "J2")
    radius_v = None if body_radius_m is None else _pos(body_radius_m, "radio del cuerpo")
    ballistic_v = None if ballistic_coefficient_kg_m2 is None else _pos(
        ballistic_coefficient_kg_m2, "coeficiente balístico")
    dens_v = None if density_reference_kg_m3 is None else _nonneg(
        density_reference_kg_m3, "densidad de referencia")
    dens_alt_v = None if density_reference_altitude_m is None else _dec(
        density_reference_altitude_m, "altitud de referencia")
    dens_h_v = None if density_scale_height_m is None else _pos(
        density_scale_height_m, "altura de escala")
    ctx = make_context()
    accel_2b = PerturbedAcceleration(mu_m3_s2=mu)
    accel_full = PerturbedAcceleration(
        mu_m3_s2=mu, j2=j2_v, body_radius_m=radius_v,
        ballistic_coefficient_kg_m2=ballistic_v,
        density_reference_kg_m3=dens_v,
        density_reference_altitude_m=dens_alt_v,
        density_scale_height_m=dens_h_v)
    seg_len = ctx.multiply(step, Decimal(sample_every_steps))
    n_seg = int(ctx.divide(duration, seg_len).to_integral_value(rounding="ROUND_CEILING"))
    if n_seg < 1:
        n_seg = 1
    seg = ctx.divide(duration, Decimal(n_seg))
    r_2b, v_2b = r0, v0
    r_fu, v_fu = r0, v0
    divs_2b = []
    divs_fu = []
    r_kep = r0
    for i in range(1, n_seg + 1):
        t_i = ctx.multiply(seg, Decimal(i))
        kep = propagate_state(r0, v0, t_i, mu)
        r_kep = _vec3(kep.r_vec, "r Kepler")
        t_start = ctx.multiply(seg, Decimal(i - 1))
        out_2b = rk4_propagate(accel_2b, r_2b, v_2b, seg, step, t_start)
        r_2b, v_2b = _vec3(out_2b.r_vec_m, "r RK4 2b"), _vec3(out_2b.v_vec_m_s, "v RK4 2b")
        out_fu = rk4_propagate(accel_full, r_fu, v_fu, seg, step, t_start)
        r_fu, v_fu = _vec3(out_fu.r_vec_m, "r RK4 full"), _vec3(out_fu.v_vec_m_s, "v RK4 full")
        divs_2b.append(_norm(ctx, _sub(ctx, r_2b, r_kep)))
        divs_fu.append(_norm(ctx, _sub(ctx, r_fu, r_kep)))

    def _metrics(divs):
        final = divs[-1]
        maxv = max(divs)
        rms = decimal_sqrt(ctx.divide(
            sum((ctx.multiply(d, d) for d in divs), _D(0)), Decimal(len(divs))))
        return (final, maxv, rms)

    f_2b, m_2b, r_2b_rms = _metrics(divs_2b)
    f_fu, m_fu, r_fu_rms = _metrics(divs_fu)
    km = Decimal(1000)
    return FidelityBenchmarkResult(
        n_seg, duration, step, r_kep, r_2b, r_fu,
        ctx.divide(f_2b, km), ctx.divide(m_2b, km), ctx.divide(r_2b_rms, km),
        ctx.divide(f_fu, km), ctx.divide(m_fu, km), ctx.divide(r_fu_rms, km),
        ctx.divide(_norm(ctx, _sub(ctx, r_fu, r_2b)), km))

@dataclass(frozen=True)
class BallisticFitResult:
    ballistic_coefficient_kg_m2: Decimal
    initial_guess_kg_m2: Decimal
    rms_residual_m: Decimal
    max_residual_m: Decimal
    iterations: int
    converged: bool
    observations_used: int


def fit_ballistic_coefficient(*, r0_m: tuple, v0_m_s: tuple, mu_m3_s2: object,
                              observations: tuple, initial_guess_kg_m2: object,
                              body_radius_m: object,
                              density_reference_kg_m3: object,
                              density_reference_altitude_m: object,
                              density_scale_height_m: object,
                              step_s: object,
                              max_iterations: int = 25) -> BallisticFitResult:
    """Calibración del coeficiente balístico (Oleada 6) por Gauss-Newton
    sobre altitudes observadas: el modelo directo propaga con la pila de
    fuerzas del motor (gravedad + arrastre exponencial como datos) por
    segmentos entre observaciones; el parámetro único Bc se actualiza con
    jacobiano por diferencias finitas y búsqueda lineal amortiguada.
    Las observaciones (t_s, altitud_m sobre el radio del cuerpo) son datos;
    el ruido de observación lo pone el llamante (aquí no se inventa)."""
    r0 = _vec3(r0_m, "r0")
    v0 = _vec3(v0_m_s, "v0")
    mu = _pos(mu_m3_s2, "mu")
    radius = _pos(body_radius_m, "radio del cuerpo")
    step = _pos(step_s, "paso")
    bc = _pos(initial_guess_kg_m2, "Bc inicial")
    rho_ref = _pos(density_reference_kg_m3, "densidad de referencia")
    alt_ref = _dec(density_reference_altitude_m, "altitud de referencia")
    scale_h = _pos(density_scale_height_m, "altura de escala")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero >= 1")
    obs = []
    prev_t = None
    for t_obs, alt_obs in observations:
        t_v = _pos(t_obs, "tiempo de observación")
        a_v = _dec(alt_obs, "altitud observada")
        if prev_t is not None and t_v <= prev_t:
            raise _fail(ControlStatus.INVALID,
                        "tiempos de observación estrictamente crecientes")
        prev_t = t_v
        obs.append((t_v, a_v))
    if len(obs) < 3:
        raise _fail(ControlStatus.INVALID, "se necesitan >= 3 observaciones")
    ctx = make_context()

    def modeled_altitudes(bc_val):
        accel = PerturbedAcceleration(
            mu_m3_s2=mu, ballistic_coefficient_kg_m2=bc_val,
            density_reference_kg_m3=rho_ref,
            density_reference_altitude_m=alt_ref,
            density_scale_height_m=scale_h, body_radius_m=radius)
        r_cur, v_cur = r0, v0
        prev = Decimal(0)
        out = []
        for t_obs, _a in obs:
            seg = rk4_propagate(accel, r_cur, v_cur,
                                ctx.subtract(t_obs, prev), step, prev)
            r_cur = _vec3(seg.r_vec_m, "r de segmento")
            v_cur = _vec3(seg.v_vec_m_s, "v de segmento")
            r_norm = _norm(ctx, r_cur)
            out.append(ctx.subtract(r_norm, radius))
            prev = t_obs
        return out

    def residuals(bc_val):
        modeled = modeled_altitudes(bc_val)
        return [ctx.subtract(modeled[i], obs[i][1]) for i in range(len(obs))]

    def rms_of(res):
        return decimal_sqrt(ctx.divide(
            sum((ctx.multiply(v, v) for v in res), _D(0)), Decimal(len(res))))

    guess0 = bc
    res = residuals(bc)
    rms = rms_of(res)
    rms_initial = rms
    converged = False
    iterations = 0
    for iterations in range(1, max_iterations + 1):
        bc_pert = ctx.multiply(bc, _D("1.001"))
        res_p = residuals(bc_pert)
        delta_bc = ctx.subtract(bc_pert, bc)
        jac = [ctx.divide(ctx.subtract(res_p[i], res[i]), delta_bc)
               for i in range(len(obs))]
        denom = sum((ctx.multiply(j, j) for j in jac), _D(0))
        if denom == 0:
            break
        numer = sum((ctx.multiply(jac[i], res[i]) for i in range(len(obs))), _D(0))
        step_bc = ctx.minus(ctx.divide(numer, denom))
        scale = _D(1)
        accepted = False
        for _try in range(12):
            cand = ctx.add(bc, ctx.multiply(scale, step_bc))
            if cand <= 0:
                scale = ctx.divide(scale, 2)
                continue
            res_c = residuals(cand)
            rms_c = rms_of(res_c)
            if rms_c < rms:
                rel_change = ctx.abs(ctx.divide(
                    ctx.multiply(scale, step_bc), bc)) if bc != 0 else _D(1)
                bc, res, rms = cand, res_c, rms_c
                accepted = True
                if rel_change < _D("1E-10"):
                    converged = True
                break
            scale = ctx.divide(scale, 2)
        if converged:
            break
        if not accepted:
            converged = rms < rms_initial * _D("0.3")
            break
    return BallisticFitResult(bc, guess0, rms, max(ctx.abs(v) for v in res),
                              iterations, converged, len(obs))

@dataclass(frozen=True)
class Sgp4ComparisonResult:
    samples: int
    duration_days: int
    final_div_num_sgp4_km: Decimal
    max_div_num_sgp4_km: Decimal
    final_div_kep_sgp4_km: Decimal
    max_div_kep_sgp4_km: Decimal
    nodal_regression_num_deg: Decimal
    nodal_regression_analytic_deg: Decimal
    sample_divergences: tuple


def sgp4_numerical_comparison(*, line1: str, line2: str,
                              whichconst: str = "wgs72",
                              duration_days: int = 7,
                              step_s: object = 60,
                              sample_every_days: int = 1) -> Sgp4ComparisonResult:
    """Comparación de modelos contra SGP4 (Oleada 6): desde el estado epoch
    SGP4 del TLE dado, propaga (a) Kepler analítico y (b) RK4 con gravedad
    + J2 (sin arrastre: SGP4 sí lo incluye vía Bstar, diferencia declarada)
    usando las constantes del sistema SGP4 elegido, y mide la divergencia
    en km contra SGP4 por muestras diarias. La regresión nodal numérica se
    contrasta con la tasa secular J2 de primer orden."""
    if not isinstance(line1, str) or not isinstance(line2, str) \
            or not line1.strip() or not line2.strip():
        raise _fail(ControlStatus.INVALID, "TLE: líneas 1 y 2 requeridas")
    if isinstance(duration_days, bool) or not isinstance(duration_days, int) \
            or duration_days < 1:
        raise _fail(ControlStatus.INVALID, "duration_days: entero >= 1")
    if isinstance(sample_every_days, bool) or not isinstance(sample_every_days, int) \
            or sample_every_days < 1 or duration_days % sample_every_days:
        raise _fail(ControlStatus.INVALID,
                    "sample_every_days debe dividir a duration_days")
    step = _pos(step_s, "paso RK4")
    from academic_core.domain.circuits.orbital.sgp4 import gravity_constants

    gc = gravity_constants(whichconst)
    ctx = make_context()
    mu = ctx.multiply(gc.mu_km3_s2, _D(1000000000))
    radius = ctx.multiply(gc.radius_earth_km, _D(1000))
    j2v = gc.j2
    epoch = sgp4_propagate_tle_lines(line1=line1, line2=line2, dt_s=_D(0),
                                     whichconst=whichconst)
    if epoch.decayed:
        raise _fail(ControlStatus.UNSUPPORTED, "el TLE ya decayó en el epoch")
    r0 = _vec3(epoch.position_m, "r epoch SGP4")
    v0 = _vec3(epoch.velocity_m_s, "v epoch SGP4")
    accel = PerturbedAcceleration(mu_m3_s2=mu, j2=j2v, body_radius_m=radius)
    seg_s = _D(86400) * Decimal(sample_every_days)
    n_seg = duration_days // sample_every_days
    r_num, v_num = r0, v0
    divs_num = []
    divs_kep = []
    omega0 = None
    r_num_final = r0
    v_num_final = v0
    for i in range(1, n_seg + 1):
        t_i = ctx.multiply(seg_s, Decimal(i))
        out = rk4_propagate(accel, r_num, v_num, seg_s, step,
                            ctx.multiply(seg_s, Decimal(i - 1)))
        r_num = _vec3(out.r_vec_m, "r numérico")
        v_num = _vec3(out.v_vec_m_s, "v numérico")
        r_num_final, v_num_final = r_num, v_num
        sgp4_i = sgp4_propagate_tle_lines(line1=line1, line2=line2, dt_s=t_i,
                                          whichconst=whichconst)
        if sgp4_i.decayed:
            raise _fail(ControlStatus.UNSUPPORTED,
                        f"decayó antes de la muestra {i}")
        r_sgp4 = _vec3(sgp4_i.position_m, "r SGP4")
        kep = propagate_state(r0, v0, t_i, mu)
        r_kep = _vec3(kep.r_vec, "r Kepler")
        divs_num.append(ctx.divide(_norm(ctx, _sub(ctx, r_num, r_sgp4)), _D(1000)))
        divs_kep.append(ctx.divide(_norm(ctx, _sub(ctx, r_kep, r_sgp4)), _D(1000)))
        if i == 1:
            h0 = _cross(ctx, r0, v0)
            omega0 = decimal_atan2(h0[0], ctx.minus(h0[1]))
    # Regresión nodal numérica (desenvolvida con la estimación analítica).
    h0 = _cross(ctx, r0, v0)
    hf = _cross(ctx, r_num_final, v_num_final)
    if omega0 is None:
        omega0 = decimal_atan2(h0[0], ctx.minus(h0[1]))
    omega_f = decimal_atan2(hf[0], ctx.minus(hf[1]))
    # Elementos osculantes epoch para la tasa secular analítica.
    r_n = _norm(ctx, r0)
    v2 = _dot(ctx, v0, v0)
    energy = ctx.subtract(ctx.divide(v2, 2), ctx.divide(mu, r_n))
    if energy >= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "estado epoch no elíptico")
    a_sma = ctx.minus(ctx.divide(mu, ctx.multiply(2, energy)))
    p_semi = ctx.divide(ctx.multiply(_norm(ctx, h0), _norm(ctx, h0)), mu)
    cos_i = ctx.divide(h0[2], _norm(ctx, h0))
    n_mean = decimal_sqrt(ctx.divide(mu, ctx.power(a_sma, 3)))
    # Ωdot = -(3/2) J2 (Re/p)^2 n cos(i)
    omega_dot = ctx.minus(ctx.multiply(
        ctx.multiply(ctx.multiply(_D("1.5"), j2v),
                     ctx.power(ctx.divide(radius, p_semi), 2)),
        ctx.multiply(n_mean, cos_i)))
    total_s = ctx.multiply(_D(86400), Decimal(duration_days))
    analytic_rad = ctx.multiply(omega_dot, total_s)
    raw_diff = ctx.subtract(omega_f, omega0)
    two_pi = ctx.multiply(2, decimal_pi())
    k_rev = int(ctx.divide(ctx.subtract(analytic_rad, raw_diff), two_pi)
                .to_integral_value(rounding="ROUND_HALF_EVEN"))
    numeric_rad = ctx.add(raw_diff, ctx.multiply(two_pi, Decimal(k_rev)))
    deg = Decimal(180) / decimal_pi()
    samples = tuple((Decimal(i * sample_every_days), divs_num[i - 1],
                     divs_kep[i - 1]) for i in range(1, n_seg + 1))
    return Sgp4ComparisonResult(
        n_seg, duration_days, divs_num[-1], max(divs_num),
        divs_kep[-1], max(divs_kep),
        ctx.multiply(numeric_rad, deg), ctx.multiply(analytic_rad, deg),
        samples)

# --- Benchmarks de rendimiento/escalabilidad (Oleada 6, float declarado) --------
D = Decimal

@dataclass(frozen=True)
class PerformanceRow:
    name: str
    size: int
    seconds_per_batch: float
    seconds_per_op: float


@dataclass(frozen=True)
class PerformanceBenchmarkResult:
    repeats: int
    rows: tuple
    kepler_scaling: float
    rk4_scaling: float
    fem_scaling: float


def engine_performance_benchmark(*, repeats: int = 5) -> PerformanceBenchmarkResult:
    """Benchmarks de rendimiento/escalabilidad del motor (Oleada 6): tiempos
    mínimo-de-reps (perf_counter) de cargas representativas — propagación
    Kepler Decimal, RK4 dos-cuerpos al duplicar pasos, integral de Pc y
    FEM de viga a dos tamaños — con ratios de escalado al duplicar trabajo.
    Los tiempos absolutos dependen de la máquina; los ratios son la señal
    (lineal ~2 al duplicar pasos, ~1 por llamada Kepler)."""
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise _fail(ControlStatus.INVALID, "repeats: entero >= 1")
    mu = D("398600441800000")
    r0 = (D(7000000), D(0), D(0))
    v0 = (D(0), D(7546), D(0))

    def timed(fn):
        best = math.inf
        for _ in range(repeats):
            t0 = time.perf_counter()
            fn()
            best = min(best, time.perf_counter() - t0)
        return best

    def kepler_batch(n):
        def run():
            for _ in range(n):
                propagate_state(r0, v0, D(5000), mu)
        return run

    accel_2b = PerturbedAcceleration(mu_m3_s2=mu)

    def rk4_batch(step):
        def run():
            rk4_propagate(accel_2b, r0, v0, D(5000), step)
        return run

    cov3 = tuple(tuple(D(1000000) if i == j else D(0) for j in range(3))
                 for i in range(3))

    def pc_batch():
        for _ in range(10):
            collision_probability(
                relative_position_m=(D(0), D(3000), D(100000)),
                relative_velocity_m_s=(D(0), D(0), D(-10000)),
                covariance_primary_m2=cov3, covariance_secondary_m2=cov3,
                hard_body_radius_m=D(10))

    def fem_batch(n_elem):
        elems = tuple((D(200000000000), D("8E-6"), D(1)) for _ in range(n_elem))
        loads = tuple((D(0), D(-1000)) if i == n_elem else (D(0), D(0))
                      for i in range(n_elem + 1))
        supports = ((True, True),) + ((False, False),) * n_elem

        def run():
            fem_beam_analysis(elements=elems, nodal_loads=loads,
                              supports=supports)
        return run

    rows = []
    specs = [
        ("kepler_propagate", 200, kepler_batch(200)),
        ("kepler_propagate", 400, kepler_batch(400)),
        ("rk4_2body_1000steps", 1000, rk4_batch(D(5))),
        ("rk4_2body_2000steps", 2000, rk4_batch(D("2.5"))),
        ("collision_probability", 10, pc_batch),
        ("fem_beam_5elem", 5, fem_batch(5)),
        ("fem_beam_20elem", 20, fem_batch(20)),
    ]
    for name, size, fn in specs:
        total = timed(fn)
        rows.append(PerformanceRow(name, size, total, total / size))

    return PerformanceBenchmarkResult(
        repeats, tuple(rows), rows[1].seconds_per_op / rows[0].seconds_per_op,
        rows[3].seconds_per_batch / rows[2].seconds_per_batch,
        rows[6].seconds_per_op / rows[5].seconds_per_op)

