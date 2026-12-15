"""Bajo empuje (Edelbaum/espiral) y movimiento relativo Clohessy-Wiltshire/rendezvous.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, decimal_sqrt, make_context
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _G0, _add, _dec, _dot, _fail, _nonneg, _norm, _pos, _scale, _solve, _sub, _vec3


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
