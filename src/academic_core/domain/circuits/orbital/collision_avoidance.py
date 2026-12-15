"""Probabilidad de colision en el encuentro y maniobra de evasion.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.orbital.state_vector import propagate_state
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _add, _cross, _dec, _dot, _fail, _norm, _pos, _scale, _solve, _sub, _unit, _vec3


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
