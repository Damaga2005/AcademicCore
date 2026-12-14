"""Actitud: cuaterniones, PD float/Decimal, propagación rígida y MEKF.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
import random
from decimal import Decimal
from dataclasses import dataclass
from academic_core.domain.circuits.math import decimal_sqrt, make_context
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _f, _fail, _steps, _vec3f


def _q_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)

def _q_conj(q):
    return (q[0], -q[1], -q[2], -q[3])

def _q_norm(q):
    n = math.sqrt(sum(v * v for v in q))
    if n == 0:
        raise _fail(ControlStatus.INVALID, "cuaternión nulo")
    return tuple(v / n for v in q)

def _pointing_error_rad(q, q_target) -> float:
    err = _q_mul(_q_conj(q_target), q)
    return 2.0 * math.acos(min(1.0, abs(err[0])))

@dataclass(frozen=True)
class AttitudeClosedLoopResult:
    final_quaternion_wxyz: tuple
    final_angular_velocity_rad_s: tuple
    final_wheel_momentum_nms: tuple
    initial_pointing_error_rad: float
    final_pointing_error_rad: float
    max_applied_torque_n_m: float
    saturated_steps: int
    steps: int

def attitude_closed_loop_simulation(*, initial_quaternion_wxyz: tuple,
                                    initial_angular_velocity_rad_s: tuple,
                                    target_quaternion_wxyz: tuple,
                                    principal_moments_kg_m2: tuple,
                                    duration_s: object, step_s: object,
                                    kp_n_m_rad: object, kd_n_m_s_rad: object,
                                    wheel_torque_max_n_m: object,
                                    wheel_momentum_capacity_nms: object,
                                    gyro_bias_rad_s: tuple = (0, 0, 0),
                                    gyro_noise_std_rad_s: object = 0,
                                    external_torque_n_m: tuple = (0, 0, 0),
                                    seed: int = 0) -> AttitudeClosedLoopResult:
    """Simulación ADCS básica: cuerpo rígido (momentos principales), PD hacia el
    cuaternión objetivo con par saturado por rueda y capacidad de momento, y
    gyro con sesgo + ruido determinista (semilla) en el término derivativo.
    El conocimiento de actitud es ideal (declarado). RK4 en float."""
    q = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    q_tgt = _q_norm(tuple(_f(v, "q objetivo") for v in target_quaternion_wxyz))
    if len(q_tgt) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión objetivo de 4 componentes")
    omega = list(_vec3f(initial_angular_velocity_rad_s, "ω inicial"))
    inertia = _vec3f(principal_moments_kg_m2, "momentos principales")
    if any(v <= 0 for v in inertia):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    bias = _vec3f(gyro_bias_rad_s, "sesgo de gyro")
    tau_ext = _vec3f(external_torque_n_m, "par exterior")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    kp, kd = _f(kp_n_m_rad, "kp"), _f(kd_n_m_s_rad, "kd")
    if kp < 0 or kd < 0:
        raise _fail(ControlStatus.INVALID, "ganancias PD >= 0")
    tau_max = _f(wheel_torque_max_n_m, "par máximo de rueda")
    mom_cap = _f(wheel_momentum_capacity_nms, "capacidad de momento")
    noise_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    if tau_max <= 0 or mom_cap <= 0 or noise_std < 0:
        raise _fail(ControlStatus.INVALID, "límites de rueda > 0 y σ >= 0")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    n_steps, h = _steps(duration, step, "ADCS")
    rng = random.Random(seed)
    wheel_h = [0.0, 0.0, 0.0]
    err0 = _pointing_error_rad(q, q_tgt)
    max_torque = 0.0
    saturated = 0

    def control_torque(qs, ws, meas_offset, hh):
        qerr = _q_mul(_q_conj(q_tgt), qs)
        sign = 1.0 if qerr[0] >= 0 else -1.0
        e_vec = tuple(2.0 * sign * qerr[i] for i in (1, 2, 3))
        w_meas = tuple(ws[i] + bias[i] + meas_offset[i] for i in range(3))
        tau = []
        sat = False
        for i in range(3):
            cmd = -kp * e_vec[i] - kd * w_meas[i]
            applied = max(-tau_max, min(tau_max, cmd))
            if applied != cmd:
                sat = True
            if hh > 0:
                h_new = wheel_h[i] - applied * hh
                if h_new > mom_cap:
                    applied = (wheel_h[i] - mom_cap) / hh
                    sat = True
                elif h_new < -mom_cap:
                    applied = (wheel_h[i] + mom_cap) / hh
                    sat = True
            tau.append(applied)
        return tuple(tau), sat

    def deriv(state, meas_offset, hh):
        qs, ws = state[:4], state[4:7]
        tau, _sat = control_torque(qs, ws, meas_offset, hh)
        qd = tuple(0.5 * v for v in _q_mul(qs, (0.0, ws[0], ws[1], ws[2])))
        iw = (inertia[0] * ws[0], inertia[1] * ws[1], inertia[2] * ws[2])
        cross = (ws[1] * iw[2] - ws[2] * iw[1],
                 ws[2] * iw[0] - ws[0] * iw[2],
                 ws[0] * iw[1] - ws[1] * iw[0])
        wd = tuple((tau[i] + tau_ext[i] - cross[i]) / inertia[i] for i in range(3))
        return list(qd) + list(wd)

    state = list(q) + omega
    for _ in range(n_steps):
        meas_offset = tuple(rng.gauss(0.0, noise_std) for _ in range(3)) if noise_std > 0 else (0.0, 0.0, 0.0)
        _tau0, sat0 = control_torque(tuple(state[:4]), tuple(state[4:7]), meas_offset, h)
        tau_first, _ = control_torque(tuple(state[:4]), tuple(state[4:7]), meas_offset, h)
        max_torque = max(max_torque, max(abs(v) for v in tau_first))
        if sat0:
            saturated += 1
        k1 = deriv(state, meas_offset, h)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(7)]
        k2 = deriv(s2, meas_offset, h)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(7)]
        k3 = deriv(s3, meas_offset, h)
        s4 = [state[i] + h * k3[i] for i in range(7)]
        k4 = deriv(s4, meas_offset, h)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0 for i in range(7)]
        state[:4] = list(_q_norm(tuple(state[:4])))
        for i in range(3):
            wheel_h[i] -= tau_first[i] * h
    q_final = _q_norm(tuple(state[:4]))
    return AttitudeClosedLoopResult(
        q_final, tuple(state[4:7]), tuple(wheel_h), err0,
        _pointing_error_rad(q_final, q_tgt), max_torque, saturated, n_steps)

def _mm(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))]
            for i in range(len(a))]

def _mt(a):
    return [[a[j][i] for j in range(len(a))] for i in range(len(a[0]))]

def _mv(a, v):
    return [sum(a[i][k] * v[k] for k in range(len(v))) for i in range(len(a))]

def _inv3(m):
    aug = [list(m[i]) + [1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-300:
            raise _fail(ControlStatus.UNSUPPORTED, "matriz de medida singular en el EKF")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [v / pv for v in aug[col]]
        for row in range(3):
            if row != col and aug[row][col] != 0.0:
                factor = aug[row][col]
                aug[row] = [aug[row][j] - factor * aug[col][j] for j in range(6)]
    return [row[3:] for row in aug]

def _quat_exp(vec):
    angle = math.sqrt(sum(v * v for v in vec))
    if angle < 1e-12:
        return _q_norm((1.0, 0.5 * vec[0], 0.5 * vec[1], 0.5 * vec[2]))
    half = 0.5 * angle
    s = math.sin(half) / angle
    return (math.cos(half), s * vec[0], s * vec[1], s * vec[2])

def _skew(w):
    return [[0.0, -w[2], w[1]], [w[2], 0.0, -w[0]], [-w[1], w[0], 0.0]]

def _angle_between(qa, qb) -> float:
    dot = abs(sum(qa[i] * qb[i] for i in range(4)))
    return 2.0 * math.acos(min(1.0, dot))

@dataclass(frozen=True)
class AttitudeEkfResult:
    final_true_pointing_error_rad: float
    final_estimation_error_rad: float
    rms_estimation_error_rad: float
    final_bias_error_rad_s: float
    final_quaternion_true_wxyz: tuple
    final_quaternion_est_wxyz: tuple
    max_applied_torque_n_m: float
    saturated_steps: int
    steps: int

@dataclass(frozen=True)
class RigidBodyDecimalResult:
    final_quaternion_wxyz: tuple
    final_angular_velocity_rad_s: tuple
    angular_momentum_magnitude_kg_m2_s: Decimal
    kinetic_energy_j: Decimal
    steps: int
    hypotheses: tuple

def attitude_propagate_decimal(*, initial_quaternion_wxyz: tuple,
                               initial_angular_velocity_rad_s: tuple,
                               principal_moments_kg_m2: tuple,
                               torque_n_m: tuple = (0, 0, 0),
                               duration_s: object, step_s: object
                               ) -> RigidBodyDecimalResult:
    """Propagación Decimal del sólido rígido (AE-GNC-001, capa 90):
    cinemática de cuaternión q̇ = ½·q⊗ω y dinámica de Euler
    I·ω̇ = τ − ω×(Iω) con momentos principales y par constante en
    ejes cuerpo como datos; RK4 clásico con paso ajustado a
    duration/n y renormalización del cuaternión en cada paso.
    Camino Decimal frente al float del lazo cerrado existente:
    en torques libres conserva momento angular y energía (verificado
    en tests contra un RK4 float independiente)."""
    ctx = make_context()

    def _d3(value, label):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 3")
        if len(items) != 3:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 3")
        out = []
        for v in items:
            if isinstance(v, bool):
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
            if isinstance(v, Decimal):
                out.append(v)
            elif isinstance(v, int):
                out.append(Decimal(v))
            elif isinstance(v, float):
                out.append(Decimal(str(v)))
            else:
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
        return tuple(out)

    def _d4(value, label):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 4")
        if len(items) != 4:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 4")
        out = []
        for v in items:
            if isinstance(v, bool):
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
            if isinstance(v, Decimal):
                out.append(v)
            elif isinstance(v, int):
                out.append(Decimal(v))
            elif isinstance(v, float):
                out.append(Decimal(str(v)))
            else:
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
        return tuple(out)

    q0 = _d4(initial_quaternion_wxyz, "cuaternión inicial")
    w0 = _d3(initial_angular_velocity_rad_s, "ω inicial")
    moments = _d3(principal_moments_kg_m2, "momentos principales")
    torque = _d3(torque_n_m, "par")
    if any(m <= 0 for m in moments):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    try:

        dur = duration_s if isinstance(duration_s, Decimal) \
            else Decimal(str(duration_s))
        stp = step_s if isinstance(step_s, Decimal) else Decimal(str(step_s))
    except Exception:
        raise _fail(ControlStatus.INVALID, "duración/paso no válidos")
    if isinstance(duration_s, bool) or isinstance(step_s, bool) \
            or dur <= 0 or stp <= 0:
        raise _fail(ControlStatus.INVALID, "duración y paso > 0")
    norm0 = decimal_sqrt(sum((ctx.multiply(v, v) for v in q0), Decimal(0)))
    if norm0 <= 0:
        raise _fail(ControlStatus.INVALID, "cuaternión inicial nulo")
    q = [ctx.divide(v, norm0) for v in q0]
    w = list(w0)
    n_steps = max(1, math.ceil(float(dur) / float(stp)))
    dt = ctx.divide(dur, Decimal(n_steps))
    half = Decimal("0.5")

    def deriv(state):
        qq, ww = state[:4], state[4:]
        qd = [
            ctx.multiply(half, ctx.subtract(ctx.subtract(ctx.minus(ctx.multiply(qq[1], ww[0])), ctx.multiply(qq[2], ww[1])), ctx.multiply(qq[3], ww[2]))),
            ctx.multiply(half, ctx.add(ctx.subtract(ctx.add(ctx.multiply(qq[0], ww[0]), ctx.multiply(qq[2], ww[2])), ctx.multiply(qq[3], ww[1])), Decimal(0))),
            ctx.multiply(half, ctx.add(ctx.subtract(ctx.add(ctx.multiply(qq[0], ww[1]), ctx.multiply(qq[3], ww[0])), ctx.multiply(qq[1], ww[2])), Decimal(0))),
            ctx.multiply(half, ctx.subtract(ctx.add(ctx.multiply(qq[0], ww[2]), ctx.multiply(qq[1], ww[1])), ctx.multiply(qq[2], ww[0]))),
        ]
        iw = [ctx.multiply(moments[i], ww[i]) for i in range(3)]
        cross = [
            ctx.subtract(ctx.multiply(ww[1], iw[2]), ctx.multiply(ww[2], iw[1])),
            ctx.subtract(ctx.multiply(ww[2], iw[0]), ctx.multiply(ww[0], iw[2])),
            ctx.subtract(ctx.multiply(ww[0], iw[1]), ctx.multiply(ww[1], iw[0])),
        ]
        wd = [ctx.divide(ctx.subtract(torque[i], cross[i]), moments[i])
              for i in range(3)]
        return qd + wd

    state = q + w
    for _step in range(n_steps):
        k1 = deriv(state)
        s2 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k1[i]))
              for i in range(7)]
        k2 = deriv(s2)
        s3 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k2[i]))
              for i in range(7)]
        k3 = deriv(s3)
        s4 = [ctx.add(state[i], ctx.multiply(dt, k3[i])) for i in range(7)]
        k4 = deriv(s4)
        state = [ctx.add(state[i], ctx.multiply(dt, ctx.divide(
            ctx.add(ctx.add(k1[i], k4[i]),
                    ctx.multiply(2, ctx.add(k2[i], k3[i]))), 6)))
            for i in range(7)]
        qn = decimal_sqrt(sum((ctx.multiply(v, v) for v in state[:4]),
                              Decimal(0)))
        if qn <= 0:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "cuaternión degenerado en la propagación")
        state[:4] = [ctx.divide(v, qn) for v in state[:4]]
    iw_f = [ctx.multiply(moments[i], state[4 + i]) for i in range(3)]
    l_mag = decimal_sqrt(sum((ctx.multiply(v, v) for v in iw_f), Decimal(0)))
    energy = ctx.multiply(half, sum(
        (ctx.multiply(moments[i], ctx.multiply(state[4 + i], state[4 + i]))
         for i in range(3)), Decimal(0)))
    return RigidBodyDecimalResult(
        tuple(state[:4]), tuple(state[4:]), l_mag, energy, n_steps,
        ("par constante en ejes cuerpo; RK4 Decimal con renormalización "
         "del cuaternión por paso; sin rueda de reacción ni control "
         "(eso es el lazo float existente)",))

@dataclass(frozen=True)
class AttitudeClosedLoopDecimalResult:
    final_quaternion_wxyz: tuple
    final_angular_velocity_rad_s: tuple
    final_wheel_momentum_nms: tuple
    initial_pointing_error_rad: Decimal
    final_pointing_error_rad: Decimal
    max_applied_torque_n_m: Decimal
    saturated_steps: int
    steps: int

def attitude_closed_loop_decimal(*, initial_quaternion_wxyz: tuple,
                                 initial_angular_velocity_rad_s: tuple,
                                 target_quaternion_wxyz: tuple,
                                 principal_moments_kg_m2: tuple,
                                 duration_s: object, step_s: object,
                                 kp_n_m_rad: object, kd_n_m_s_rad: object,
                                 wheel_torque_max_n_m: object,
                                 wheel_momentum_capacity_nms: object,
                                 gyro_bias_rad_s: tuple = (0, 0, 0),
                                 gyro_noise_std_rad_s: object = 0,
                                 external_torque_n_m: tuple = (0, 0, 0),
                                 seed: int = 0
                                 ) -> AttitudeClosedLoopDecimalResult:
    """Lazo PD cerrado en Decimal (AE-GNC-001/002, capa 91): espejo
    Decimal de `attitude_closed_loop_simulation` — misma ley (error de
    cuaternión con signo, par saturado por rueda y capacidad de
    momento, gyro con sesgo y ruido determinista con la misma secuencia
    de sorteos), misma integración RK4 con renormalización por paso y
    conocimiento de actitud ideal declarado. El MEKF sigue en float."""
    from academic_core.domain.circuits.math import decimal_atan2

    ctx = make_context()

    def _dvals(value, label, count):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de {count}")
        if len(items) != count:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de {count}")
        out = []
        for v in items:
            if isinstance(v, bool):
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
            if isinstance(v, Decimal):
                out.append(v)
            elif isinstance(v, int):
                out.append(Decimal(v))
            elif isinstance(v, float):
                out.append(Decimal(str(v)))
            else:
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
        return tuple(out)

    def _d1(value, label):
        return _dvals((value,), label, 1)[0]

    def _q_norm(q):
        n = decimal_sqrt(sum((ctx.multiply(v, v) for v in q), Decimal(0)))
        if n <= 0:
            raise _fail(ControlStatus.INVALID, "cuaternión nulo")
        return tuple(ctx.divide(v, n) for v in q)

    def _q_mul(a, b):
        return (
            ctx.subtract(ctx.subtract(ctx.subtract(
                ctx.multiply(a[0], b[0]), ctx.multiply(a[1], b[1])),
                ctx.multiply(a[2], b[2])), ctx.multiply(a[3], b[3])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[1]),
                                         ctx.multiply(a[3], b[2])),
                            ctx.multiply(a[1], b[0])),
                    ctx.multiply(a[2], b[3])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[2]),
                                         ctx.multiply(a[1], b[3])),
                            ctx.multiply(a[2], b[0])),
                    ctx.multiply(a[3], b[1])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[3]),
                                         ctx.multiply(a[1], b[2])),
                            ctx.multiply(a[3], b[0])),
                    ctx.multiply(a[2], b[1])),
        )

    def _q_conj(q):
        return (q[0], ctx.minus(q[1]), ctx.minus(q[2]), ctx.minus(q[3]))

    def _pointing_error(q, q_tgt):
        err = _q_mul(_q_conj(q_tgt), q)
        vec_n = decimal_sqrt(sum((ctx.multiply(err[i], err[i])
                                  for i in (1, 2, 3)), Decimal(0)))
        return ctx.multiply(2, decimal_atan2(vec_n, err[0].copy_abs()))

    q = _q_norm(_dvals(initial_quaternion_wxyz, "q", 4))
    q_tgt = _q_norm(_dvals(target_quaternion_wxyz, "q objetivo", 4))
    omega = list(_d3 := _dvals(initial_angular_velocity_rad_s, "ω inicial", 3))
    inertia = _dvals(principal_moments_kg_m2, "momentos principales", 3)
    if any(v <= 0 for v in inertia):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    bias = _dvals(gyro_bias_rad_s, "sesgo de gyro", 3)
    tau_ext = _dvals(external_torque_n_m, "par exterior", 3)
    dur = _d1(duration_s, "duración")
    stp = _d1(step_s, "paso")
    kp = _d1(kp_n_m_rad, "kp")
    kd = _d1(kd_n_m_s_rad, "kd")
    if kp < 0 or kd < 0:
        raise _fail(ControlStatus.INVALID, "ganancias PD >= 0")
    tau_max = _d1(wheel_torque_max_n_m, "par máximo de rueda")
    mom_cap = _d1(wheel_momentum_capacity_nms, "capacidad de momento")
    noise_std = _d1(gyro_noise_std_rad_s, "σ de gyro")
    if tau_max <= 0 or mom_cap <= 0 or noise_std < 0:
        raise _fail(ControlStatus.INVALID, "límites de rueda > 0 y σ >= 0")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    if dur < 0 or stp <= 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0 y paso > 0")
    n_steps = int(math.ceil(float(dur) / float(stp))) if dur > 0 else 0
    if n_steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED, "ADCS: demasiados pasos")
    dt = ctx.divide(dur, Decimal(n_steps)) if n_steps else Decimal(0)
    rng = random.Random(seed)
    wheel_h = [Decimal(0), Decimal(0), Decimal(0)]
    err0 = _pointing_error(q, q_tgt)
    max_torque = Decimal(0)
    saturated = 0

    def control_torque(qs, ws, meas_offset):
        qerr = _q_mul(_q_conj(q_tgt), qs)
        sign = Decimal(1) if qerr[0] >= 0 else Decimal(-1)
        e_vec = tuple(ctx.multiply(ctx.multiply(2, sign), qerr[i])
                      for i in (1, 2, 3))
        w_meas = tuple(ctx.add(ws[i], ctx.add(bias[i], meas_offset[i]))
                       for i in range(3))
        tau = []
        sat = False
        for i in range(3):
            cmd = ctx.subtract(ctx.minus(ctx.multiply(kp, e_vec[i])),
                               ctx.multiply(kd, w_meas[i]))
            applied = max(-tau_max, min(tau_max, cmd))
            if applied != cmd:
                sat = True
            if dt > 0:
                h_new = ctx.subtract(wheel_h[i], ctx.multiply(applied, dt))
                if h_new > mom_cap:
                    applied = ctx.divide(ctx.subtract(wheel_h[i], mom_cap), dt)
                    sat = True
                elif h_new < -mom_cap:
                    applied = ctx.divide(ctx.add(wheel_h[i], mom_cap), dt)
                    sat = True
            tau.append(applied)
        return tuple(tau), sat

    def deriv(state, meas_offset):
        qs, ws = state[:4], state[4:7]
        tau, _sat = control_torque(qs, ws, meas_offset)
        qd = [ctx.multiply(Decimal("0.5"), v)
              for v in _q_mul(qs, (Decimal(0), ws[0], ws[1], ws[2]))]
        iw = [ctx.multiply(inertia[i], ws[i]) for i in range(3)]
        cross = [
            ctx.subtract(ctx.multiply(ws[1], iw[2]), ctx.multiply(ws[2], iw[1])),
            ctx.subtract(ctx.multiply(ws[2], iw[0]), ctx.multiply(ws[0], iw[2])),
            ctx.subtract(ctx.multiply(ws[0], iw[1]), ctx.multiply(ws[1], iw[0])),
        ]
        wd = [ctx.divide(ctx.subtract(ctx.add(tau[i], tau_ext[i]), cross[i]),
                         inertia[i]) for i in range(3)]
        return qd + wd

    state = list(q) + omega
    half = Decimal("0.5")
    for _step in range(n_steps):
        meas_offset = tuple(
            Decimal(str(rng.gauss(0.0, float(noise_std)))) for _ in range(3)) \
            if noise_std > 0 else (Decimal(0), Decimal(0), Decimal(0))
        tau_first, sat0 = control_torque(tuple(state[:4]),
                                         tuple(state[4:7]), meas_offset)
        max_torque = max(max_torque, max(abs(v) for v in tau_first))
        if sat0:
            saturated += 1
        k1 = deriv(state, meas_offset)
        s2 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k1[i]))
              for i in range(7)]
        k2 = deriv(s2, meas_offset)
        s3 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k2[i]))
              for i in range(7)]
        k3 = deriv(s3, meas_offset)
        s4 = [ctx.add(state[i], ctx.multiply(dt, k3[i])) for i in range(7)]
        k4 = deriv(s4, meas_offset)
        state = [ctx.add(state[i], ctx.multiply(dt, ctx.divide(
            ctx.add(ctx.add(k1[i], k4[i]),
                    ctx.multiply(2, ctx.add(k2[i], k3[i]))), 6)))
            for i in range(7)]
        state[:4] = list(_q_norm(tuple(state[:4])))
        for i in range(3):
            wheel_h[i] = ctx.subtract(wheel_h[i],
                                      ctx.multiply(tau_first[i], dt))
    q_final = _q_norm(tuple(state[:4]))
    return AttitudeClosedLoopDecimalResult(
        q_final, tuple(state[4:7]), tuple(wheel_h), err0,
        _pointing_error(q_final, q_tgt), max_torque, saturated, n_steps)

def attitude_ekf_closed_loop_simulation(*, initial_quaternion_wxyz: tuple,
                                        initial_angular_velocity_rad_s: tuple,
                                        target_quaternion_wxyz: tuple,
                                        principal_moments_kg_m2: tuple,
                                        duration_s: object, step_s: object,
                                        kp_n_m_rad: object, kd_n_m_s_rad: object,
                                        wheel_torque_max_n_m: object,
                                        wheel_momentum_capacity_nms: object,
                                        gyro_bias_true_rad_s: tuple = (0, 0, 0),
                                        gyro_noise_std_rad_s: object = 0,
                                        attitude_meas_std_rad: object = 0.001,
                                        attitude_meas_interval_s: object = None,
                                        bias_random_walk_std: object = 0,
                                        initial_bias_est_rad_s: tuple = (0, 0, 0),
                                        initial_estimation_error_rad: object = 0.05,
                                        initial_cov_theta_rad2: object = 0.0025,
                                        initial_cov_bias_rad2_s: object = 2.5e-5,
                                        external_torque_n_m: tuple = (0, 0, 0),
                                        seed: int = 0) -> AttitudeEkfResult:
    """Bucle ADCS cerrado con estimación MEKF (error-state [δθ, δb] 6D):
    el control PD usa el cuaternión ESTIMADO y el gyro corregido por el sesgo
    estimado; el EKF se alimenta del gyro (sesgo verdadero + ruido dados) y
    de medidas de actitud periódicas con ruido dado. Sin medidas
    (intervalo None) la estimación deriva por el error de sesgo: es el caso
    de comparación. Float declarado; semilla determinista."""
    q_true = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q_true) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    q_tgt = _q_norm(tuple(_f(v, "q objetivo") for v in target_quaternion_wxyz))
    if len(q_tgt) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión objetivo de 4 componentes")
    omega = list(_vec3f(initial_angular_velocity_rad_s, "ω inicial"))
    inertia = _vec3f(principal_moments_kg_m2, "momentos principales")
    if any(v <= 0 for v in inertia):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    bias_true = _vec3f(gyro_bias_true_rad_s, "sesgo verdadero")
    b_est = list(_vec3f(initial_bias_est_rad_s, "sesgo inicial estimado"))
    tau_ext = _vec3f(external_torque_n_m, "par exterior")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    kp, kd = _f(kp_n_m_rad, "kp"), _f(kd_n_m_s_rad, "kd")
    if kp < 0 or kd < 0:
        raise _fail(ControlStatus.INVALID, "ganancias PD >= 0")
    tau_max = _f(wheel_torque_max_n_m, "par máximo de rueda")
    mom_cap = _f(wheel_momentum_capacity_nms, "capacidad de momento")
    gyro_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    att_std = _f(attitude_meas_std_rad, "σ de actitud")
    bias_rw = _f(bias_random_walk_std, "σ random walk de sesgo")
    init_err = _f(initial_estimation_error_rad, "error inicial de estimación")
    cov_theta = _f(initial_cov_theta_rad2, "Pθ inicial")
    cov_bias = _f(initial_cov_bias_rad2_s, "Pbias inicial")
    if tau_max <= 0 or mom_cap <= 0 or gyro_std < 0 or att_std <= 0 or bias_rw < 0 \
            or init_err < 0 or cov_theta <= 0 or cov_bias <= 0:
        raise _fail(ControlStatus.INVALID, "límites/covarianzas no válidos")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    interval = None if attitude_meas_interval_s is None else _f(
        attitude_meas_interval_s, "intervalo de medida")
    if interval is not None and interval <= 0:
        raise _fail(ControlStatus.INVALID, "intervalo de medida > 0")
    n_steps, h = _steps(duration, step, "ADCS-EKF")
    rng = random.Random(seed)
    q_est = _q_norm(_q_mul(q_true, _quat_exp((init_err, 0.0, 0.0))))
    cov = [[0.0] * 6 for _ in range(6)]
    for i in range(3):
        cov[i][i] = cov_theta
        cov[3 + i][3 + i] = cov_bias
    wheel_h = [0.0, 0.0, 0.0]
    max_torque = 0.0
    saturated = 0
    err_sq = 0.0
    err_count = 0
    next_meas = 0.0

    def estimator_update(q_meas):
        nonlocal q_est, cov, b_est
        err_q = _q_mul(_q_conj(q_est), q_meas)
        if err_q[0] < 0:
            err_q = tuple(-v for v in err_q)
        resid = [2.0 * err_q[1], 2.0 * err_q[2], 2.0 * err_q[3]]
        s_mat = [[cov[i][j] + (att_std ** 2 if i == j else 0.0) for j in range(3)]
                 for i in range(3)]
        s_inv = _inv3(s_mat)
        gain = [[sum(cov[i][k] * s_inv[k][j] for k in range(3)) for j in range(3)]
                for i in range(6)]
        dx = _mv(gain, resid)
        q_est = _q_norm(_q_mul(q_est, _quat_exp(tuple(dx[:3]))))
        b_est = [b_est[i] + dx[3 + i] for i in range(3)]
        a_mat = [[(1.0 if i == j else 0.0) - (gain[i][j] if j < 3 else 0.0)
                  for j in range(6)] for i in range(6)]
        kr = [[gain[i][j] * att_std ** 2 for j in range(3)] for i in range(6)]
        joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
        krk = _mm(kr, _mt(gain))
        cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                for j in range(6)] for i in range(6)]

    def plant_deriv(state, tau):
        qs, ws = state[:4], state[4:7]
        qd = tuple(0.5 * v for v in _q_mul(qs, (0.0, ws[0], ws[1], ws[2])))
        iw = (inertia[0] * ws[0], inertia[1] * ws[1], inertia[2] * ws[2])
        cross = (ws[1] * iw[2] - ws[2] * iw[1],
                 ws[2] * iw[0] - ws[0] * iw[2],
                 ws[0] * iw[1] - ws[1] * iw[0])
        wd = tuple((tau[i] + tau_ext[i] - cross[i]) / inertia[i] for i in range(3))
        return list(qd) + list(wd)

    state = list(q_true) + omega
    for k in range(n_steps):
        t_now = k * h
        gyro_meas = tuple(state[4 + i] + bias_true[i]
                          + (rng.gauss(0.0, gyro_std) if gyro_std > 0 else 0.0)
                          for i in range(3))
        if interval is not None:
            while t_now >= next_meas - 1e-12:
                noise_vec = tuple(rng.gauss(0.0, att_std) for _ in range(3))
                q_meas = _q_norm(_q_mul(tuple(state[:4]), _quat_exp(noise_vec)))
                estimator_update(q_meas)
                next_meas += interval
        err_now = _angle_between(q_est, tuple(state[:4]))
        err_sq += err_now ** 2
        err_count += 1
        qerr = _q_mul(_q_conj(q_tgt), q_est)
        sign = 1.0 if qerr[0] >= 0 else -1.0
        e_vec = tuple(2.0 * sign * qerr[i] for i in (1, 2, 3))
        w_est = tuple(gyro_meas[i] - b_est[i] for i in range(3))
        tau = []
        sat_any = False
        for i in range(3):
            cmd = -kp * e_vec[i] - kd * w_est[i]
            applied = max(-tau_max, min(tau_max, cmd))
            if applied != cmd:
                sat_any = True
            if h > 0:
                h_new = wheel_h[i] - applied * h
                if h_new > mom_cap:
                    applied = (wheel_h[i] - mom_cap) / h
                    sat_any = True
                elif h_new < -mom_cap:
                    applied = (wheel_h[i] + mom_cap) / h
                    sat_any = True
            tau.append(applied)
        tau = tuple(tau)
        max_torque = max(max_torque, max(abs(v) for v in tau))
        if sat_any:
            saturated += 1
        for i in range(3):
            wheel_h[i] -= tau[i] * h
        # Propagar estimador (nominal + covarianza) con el gyro del paso.
        q_est = _q_norm(_q_mul(q_est, _quat_exp(tuple(w_est[i] * h for i in range(3)))))
        sk = _skew(w_est)
        f_mat = [[0.0] * 6 for _ in range(6)]
        for i in range(3):
            for j in range(3):
                f_mat[i][j] = -sk[i][j]
            f_mat[i][3 + i] = -1.0
        f_dt = [[f_mat[i][j] * h for j in range(6)] for i in range(6)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(6)] for i in range(6)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        for i in range(3):
            cov[i][i] += gyro_std ** 2 * h * h
            cov[3 + i][3 + i] += bias_rw ** 2 * h
        cov = [[0.5 * (cov[i][j] + cov[j][i]) for j in range(6)] for i in range(6)]
        # Planta verdadera (RK4, par constante en el paso).
        k1 = plant_deriv(state, tau)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(7)]
        k2 = plant_deriv(s2, tau)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(7)]
        k3 = plant_deriv(s3, tau)
        s4 = [state[i] + h * k3[i] for i in range(7)]
        k4 = plant_deriv(s4, tau)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(7)]
        state[:4] = list(_q_norm(tuple(state[:4])))
    q_final_true = _q_norm(tuple(state[:4]))
    rms_est = math.sqrt(err_sq / err_count) if err_count else 0.0
    bias_err = math.sqrt(sum((b_est[i] - bias_true[i]) ** 2 for i in range(3)))
    return AttitudeEkfResult(
        _pointing_error_rad(q_final_true, q_tgt),
        _angle_between(q_est, q_final_true), rms_est, bias_err,
        q_final_true, q_est, max_torque, saturated, n_steps)

@dataclass(frozen=True)
class AttitudeEkfDecimalResult:
    final_true_pointing_error_rad: Decimal
    final_estimation_error_rad: Decimal
    rms_estimation_error_rad: Decimal
    final_bias_error_rad_s: Decimal
    final_quaternion_true_wxyz: tuple
    final_quaternion_est_wxyz: tuple
    max_applied_torque_n_m: Decimal
    saturated_steps: int
    steps: int

def attitude_ekf_decimal(*, initial_quaternion_wxyz: tuple,
                         initial_angular_velocity_rad_s: tuple,
                         target_quaternion_wxyz: tuple,
                         principal_moments_kg_m2: tuple,
                         duration_s: object, step_s: object,
                         kp_n_m_rad: object, kd_n_m_s_rad: object,
                         wheel_torque_max_n_m: object,
                         wheel_momentum_capacity_nms: object,
                         gyro_bias_true_rad_s: tuple = (0, 0, 0),
                         gyro_noise_std_rad_s: object = 0,
                         attitude_meas_std_rad: object = 0.001,
                         attitude_meas_interval_s: object = None,
                         bias_random_walk_std: object = 0,
                         initial_bias_est_rad_s: tuple = (0, 0, 0),
                         initial_estimation_error_rad: object = 0.05,
                         initial_cov_theta_rad2: object = 0.0025,
                         initial_cov_bias_rad2_s: object = 2.5e-05,
                         external_torque_n_m: tuple = (0, 0, 0),
                         seed: int = 0) -> AttitudeEkfDecimalResult:
    """MEKF en Decimal (AE-GNC-002, capa 92): espejo Decimal del
    `attitude_ekf_closed_loop_simulation` float —error-state [δθ, δb]
    6D, lazo PD sobre el cuaternión estimado y el gyro corregido,
    medidas de actitud periódicas con ruido y covarianza de Joseph,
    misma secuencia de sorteos (gyro por paso, medida por instante)—
    con matrices y propagación en Decimal. Sin medidas la estimación
    deriva por el sesgo (caso de comparación), como en el float."""
    from academic_core.domain.circuits.math import (
        decimal_atan2,
        decimal_cos,
        decimal_sin,
    )

    ctx = make_context()

    def _dvals(value, label, count):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de {count}")
        if len(items) != count:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de {count}")
        out = []
        for v in items:
            if isinstance(v, bool):
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
            if isinstance(v, Decimal):
                out.append(v)
            elif isinstance(v, int):
                out.append(Decimal(v))
            elif isinstance(v, float):
                out.append(Decimal(str(v)))
            else:
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
        return tuple(out)

    def _d1(value, label):
        return _dvals((value,), label, 1)[0]

    def _q_norm(q):
        n = decimal_sqrt(sum((ctx.multiply(v, v) for v in q), Decimal(0)))
        if n <= 0:
            raise _fail(ControlStatus.INVALID, "cuaternión nulo")
        return tuple(ctx.divide(v, n) for v in q)

    def _q_mul(a, b):
        return (
            ctx.subtract(ctx.subtract(ctx.subtract(
                ctx.multiply(a[0], b[0]), ctx.multiply(a[1], b[1])),
                ctx.multiply(a[2], b[2])), ctx.multiply(a[3], b[3])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[1]),
                                         ctx.multiply(a[3], b[2])),
                            ctx.multiply(a[1], b[0])),
                    ctx.multiply(a[2], b[3])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[2]),
                                         ctx.multiply(a[1], b[3])),
                            ctx.multiply(a[2], b[0])),
                    ctx.multiply(a[3], b[1])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[3]),
                                         ctx.multiply(a[1], b[2])),
                            ctx.multiply(a[3], b[0])),
                    ctx.multiply(a[2], b[1])),
        )

    def _q_conj(q):
        return (q[0], ctx.minus(q[1]), ctx.minus(q[2]), ctx.minus(q[3]))

    def _quat_exp(vec):
        angle = decimal_sqrt(sum((ctx.multiply(v, v) for v in vec),
                                 Decimal(0)))
        if angle < Decimal("1E-12"):
            return _q_norm((Decimal(1), ctx.multiply(Decimal("0.5"), vec[0]),
                            ctx.multiply(Decimal("0.5"), vec[1]),
                            ctx.multiply(Decimal("0.5"), vec[2])))
        half = ctx.multiply(Decimal("0.5"), angle)
        s = ctx.divide(decimal_sin(half), angle)
        return (decimal_cos(half), ctx.multiply(s, vec[0]),
                ctx.multiply(s, vec[1]), ctx.multiply(s, vec[2]))

    def _angle_between(qa, qb):
        dot = sum((ctx.multiply(qa[i], qb[i]) for i in range(4)), Decimal(0))
        dot = dot.copy_abs()
        if dot > 1:
            dot = Decimal(1)
        rest = ctx.subtract(Decimal(1), ctx.multiply(dot, dot))
        if rest < 0:
            rest = Decimal(0)
        return ctx.multiply(2, decimal_atan2(decimal_sqrt(rest), dot))

    def _pointing_error(q, q_tgt):
        return _angle_between(q, q_tgt)

    def _mm(a, b):
        return [[sum((ctx.multiply(a[i][k], b[k][j])
                      for k in range(len(b))), Decimal(0))
                 for j in range(len(b[0]))] for i in range(len(a))]

    def _mt(a):
        return [[a[j][i] for j in range(len(a))] for i in range(len(a[0]))]

    def _mv(a, v):
        return [sum((ctx.multiply(a[i][k], v[k]) for k in range(len(v))),
                    Decimal(0)) for i in range(len(a))]

    def _inv3(m):
        aug = [list(m[i]) + [Decimal(1) if i == j else Decimal(0)
                             for j in range(3)] for i in range(3)]
        for col in range(3):
            piv = max(range(col, 3), key=lambda r: aug[r][col].copy_abs())
            if aug[piv][col] == 0:
                raise _fail(ControlStatus.UNSUPPORTED,
                            "matriz de medida singular en el EKF")
            aug[col], aug[piv] = aug[piv], aug[col]
            pv = aug[col][col]
            aug[col] = [ctx.divide(v, pv) for v in aug[col]]
            for row in range(3):
                if row != col and aug[row][col] != 0:
                    factor = aug[row][col]
                    aug[row] = [ctx.subtract(aug[row][j],
                                             ctx.multiply(factor, aug[col][j]))
                                for j in range(6)]
        return [row[3:] for row in aug]

    def _skew(w):
        z = Decimal(0)
        return [[z, ctx.minus(w[2]), w[1]],
                [w[2], z, ctx.minus(w[0])],
                [ctx.minus(w[1]), w[0], z]]

    q_true0 = _q_norm(_dvals(initial_quaternion_wxyz, "q", 4))
    q_tgt = _q_norm(_dvals(target_quaternion_wxyz, "q objetivo", 4))
    omega = list(_dvals(initial_angular_velocity_rad_s, "ω inicial", 3))
    inertia = _dvals(principal_moments_kg_m2, "momentos principales", 3)
    if any(v <= 0 for v in inertia):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    bias_true = _dvals(gyro_bias_true_rad_s, "sesgo verdadero", 3)
    b_est = list(_dvals(initial_bias_est_rad_s, "sesgo inicial estimado", 3))
    tau_ext = _dvals(external_torque_n_m, "par exterior", 3)
    dur = _d1(duration_s, "duración")
    stp = _d1(step_s, "paso")
    kp = _d1(kp_n_m_rad, "kp")
    kd = _d1(kd_n_m_s_rad, "kd")
    if kp < 0 or kd < 0:
        raise _fail(ControlStatus.INVALID, "ganancias PD >= 0")
    tau_max = _d1(wheel_torque_max_n_m, "par máximo de rueda")
    mom_cap = _d1(wheel_momentum_capacity_nms, "capacidad de momento")
    gyro_std = _d1(gyro_noise_std_rad_s, "σ de gyro")
    att_std = _d1(attitude_meas_std_rad, "σ de actitud")
    bias_rw = _d1(bias_random_walk_std, "σ random walk de sesgo")
    init_err = _d1(initial_estimation_error_rad,
                   "error inicial de estimación")
    cov_theta = _d1(initial_cov_theta_rad2, "Pθ inicial")
    cov_bias = _d1(initial_cov_bias_rad2_s, "Pbias inicial")
    if tau_max <= 0 or mom_cap <= 0 or gyro_std < 0 or att_std <= 0 \
            or bias_rw < 0 or init_err < 0 or cov_theta <= 0 or cov_bias <= 0:
        raise _fail(ControlStatus.INVALID, "límites/covarianzas no válidos")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    interval = None if attitude_meas_interval_s is None \
        else _d1(attitude_meas_interval_s, "intervalo de medida")
    if interval is not None and interval <= 0:
        raise _fail(ControlStatus.INVALID, "intervalo de medida > 0")
    if dur < 0 or stp <= 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0 y paso > 0")
    n_steps = int(math.ceil(float(dur) / float(stp))) if dur > 0 else 0
    if n_steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED, "ADCS-EKF: demasiados pasos")
    dt = ctx.divide(dur, Decimal(n_steps)) if n_steps else Decimal(0)
    rng = random.Random(seed)
    q_est = _q_norm(_q_mul(q_true0, _quat_exp((init_err, Decimal(0),
                                                Decimal(0)))))
    cov = [[Decimal(0)] * 6 for _ in range(6)]
    for i in range(3):
        cov[i][i] = cov_theta
        cov[3 + i][3 + i] = cov_bias
    wheel_h = [Decimal(0), Decimal(0), Decimal(0)]
    max_torque = Decimal(0)
    saturated = 0
    err_sq = Decimal(0)
    err_count = 0
    next_meas = Decimal(0)

    def estimator_update(q_meas):
        nonlocal q_est, cov, b_est
        err_q = _q_mul(_q_conj(q_est), q_meas)
        if err_q[0] < 0:
            err_q = tuple(ctx.minus(v) for v in err_q)
        resid = [ctx.multiply(2, err_q[1]), ctx.multiply(2, err_q[2]),
                 ctx.multiply(2, err_q[3])]
        att2 = ctx.multiply(att_std, att_std)
        s_mat = [[ctx.add(cov[i][j], att2 if i == j else Decimal(0))
                  for j in range(3)] for i in range(3)]
        s_inv = _inv3(s_mat)
        gain = [[sum((ctx.multiply(cov[i][k], s_inv[k][j])
                      for k in range(3)), Decimal(0))
                 for j in range(3)] for i in range(6)]
        dx = _mv(gain, resid)
        q_est = _q_norm(_q_mul(q_est, _quat_exp(tuple(dx[:3]))))
        b_est = [ctx.add(b_est[i], dx[3 + i]) for i in range(3)]
        a_mat = [[ctx.subtract(Decimal(1) if i == j else Decimal(0),
                                gain[i][j] if j < 3 else Decimal(0))
                  for j in range(6)] for i in range(6)]
        kr = [[ctx.multiply(gain[i][j], att2) for j in range(3)]
              for i in range(6)]
        joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
        krk = _mm(kr, _mt(gain))
        cov = [[ctx.multiply(Decimal("0.5"), ctx.add(
            ctx.add(joseph[i][j], krk[i][j]),
            ctx.add(joseph[j][i], krk[j][i]))) for j in range(6)]
            for i in range(6)]

    def plant_deriv(state, tau):
        qs, ws = state[:4], state[4:7]
        qd = [ctx.multiply(Decimal("0.5"), v)
              for v in _q_mul(qs, (Decimal(0), ws[0], ws[1], ws[2]))]
        iw = [ctx.multiply(inertia[i], ws[i]) for i in range(3)]
        cross = [
            ctx.subtract(ctx.multiply(ws[1], iw[2]), ctx.multiply(ws[2], iw[1])),
            ctx.subtract(ctx.multiply(ws[2], iw[0]), ctx.multiply(ws[0], iw[2])),
            ctx.subtract(ctx.multiply(ws[0], iw[1]), ctx.multiply(ws[1], iw[0])),
        ]
        wd = [ctx.divide(ctx.subtract(ctx.add(tau[i], tau_ext[i]), cross[i]),
                         inertia[i]) for i in range(3)]
        return qd + wd

    state = list(q_true0) + omega
    half = Decimal("0.5")
    for k in range(n_steps):
        t_now = ctx.multiply(Decimal(k), dt)
        gyro_meas = tuple(
            ctx.add(state[4 + i], ctx.add(
                bias_true[i],
                Decimal(str(rng.gauss(0.0, float(gyro_std))))
                if gyro_std > 0 else Decimal(0))) for i in range(3))
        if interval is not None:
            while t_now >= ctx.subtract(next_meas, Decimal("1E-12")):
                noise_vec = tuple(
                    Decimal(str(rng.gauss(0.0, float(att_std))))
                    for _ in range(3))
                q_meas = _q_norm(_q_mul(tuple(state[:4]),
                                        _quat_exp(noise_vec)))
                estimator_update(q_meas)
                next_meas = ctx.add(next_meas, interval)
        err_now = _angle_between(q_est, tuple(state[:4]))
        err_sq = ctx.add(err_sq, ctx.multiply(err_now, err_now))
        err_count += 1
        qerr = _q_mul(_q_conj(q_tgt), q_est)
        sign = Decimal(1) if qerr[0] >= 0 else Decimal(-1)
        e_vec = tuple(ctx.multiply(ctx.multiply(2, sign), qerr[i])
                      for i in (1, 2, 3))
        w_est = tuple(ctx.subtract(gyro_meas[i], b_est[i]) for i in range(3))
        tau = []
        sat_any = False
        for i in range(3):
            cmd = ctx.subtract(ctx.minus(ctx.multiply(kp, e_vec[i])),
                               ctx.multiply(kd, w_est[i]))
            applied = max(-tau_max, min(tau_max, cmd))
            if applied != cmd:
                sat_any = True
            if dt > 0:
                h_new = ctx.subtract(wheel_h[i], ctx.multiply(applied, dt))
                if h_new > mom_cap:
                    applied = ctx.divide(ctx.subtract(wheel_h[i], mom_cap), dt)
                    sat_any = True
                elif h_new < -mom_cap:
                    applied = ctx.divide(ctx.add(wheel_h[i], mom_cap), dt)
                    sat_any = True
            tau.append(applied)
        tau = tuple(tau)
        max_torque = max(max_torque, max(abs(v) for v in tau))
        if sat_any:
            saturated += 1
        for i in range(3):
            wheel_h[i] = ctx.subtract(wheel_h[i], ctx.multiply(tau[i], dt))
        q_est = _q_norm(_q_mul(q_est, _quat_exp(tuple(
            ctx.multiply(w_est[i], dt) for i in range(3)))))
        sk = _skew(w_est)
        f_mat = [[Decimal(0)] * 6 for _ in range(6)]
        for i in range(3):
            for j in range(3):
                f_mat[i][j] = ctx.minus(sk[i][j])
            f_mat[i][3 + i] = Decimal(-1)
        f_dt = [[ctx.multiply(f_mat[i][j], dt) for j in range(6)]
                for i in range(6)]
        f2 = _mm(f_dt, f_dt)
        phi = [[ctx.add(ctx.add(Decimal(1) if i == j else Decimal(0),
                                f_dt[i][j]),
                        ctx.multiply(half, f2[i][j]))
                for j in range(6)] for i in range(6)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        for i in range(3):
            cov[i][i] = ctx.add(cov[i][i],
                                ctx.multiply(ctx.multiply(gyro_std, gyro_std),
                                             ctx.multiply(dt, dt)))
            cov[3 + i][3 + i] = ctx.add(cov[3 + i][3 + i],
                                        ctx.multiply(
                                            ctx.multiply(bias_rw, bias_rw), dt))
        cov = [[ctx.multiply(half, ctx.add(cov[i][j], cov[j][i]))
                for j in range(6)] for i in range(6)]
        k1 = plant_deriv(state, tau)
        s2 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k1[i]))
              for i in range(7)]
        k2 = plant_deriv(s2, tau)
        s3 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k2[i]))
              for i in range(7)]
        k3 = plant_deriv(s3, tau)
        s4 = [ctx.add(state[i], ctx.multiply(dt, k3[i])) for i in range(7)]
        k4 = plant_deriv(s4, tau)
        state = [ctx.add(state[i], ctx.multiply(dt, ctx.divide(
            ctx.add(ctx.add(k1[i], k4[i]),
                    ctx.multiply(2, ctx.add(k2[i], k3[i]))), 6)))
            for i in range(7)]
        state[:4] = list(_q_norm(tuple(state[:4])))
    q_final_true = _q_norm(tuple(state[:4]))
    rms_est = decimal_sqrt(ctx.divide(err_sq, Decimal(err_count))) \
        if err_count else Decimal(0)
    bias_err = decimal_sqrt(sum((ctx.multiply(
        ctx.subtract(b_est[i], bias_true[i]),
        ctx.subtract(b_est[i], bias_true[i])) for i in range(3)), Decimal(0)))
    return AttitudeEkfDecimalResult(
        _pointing_error(q_final_true, q_tgt),
        _angle_between(q_est, q_final_true), rms_est, bias_err,
        q_final_true, q_est, max_torque, saturated, n_steps)
