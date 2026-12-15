"""Actitud por cuaterniones, campo magnetico, par magnetico y LVLH.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.orbital.state_vector import propagate_state
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _MU0_OVER_4PI, _add, _cross, _dec, _dot, _fail, _nonneg, _norm, _pos, _scale, _sub, _vec3
from .orbit_perturbations import _steps_for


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
