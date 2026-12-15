"""Aceleraciones perturbadoras (J2, arrastre, SRP, tercer cuerpo) e integrador RK4.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import make_context
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _add, _dec, _dot, _fail, _nonneg, _norm, _pos, _scale, _sub, _unit, _vec3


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
