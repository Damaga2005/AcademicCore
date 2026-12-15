"""Fusión GNSS/INS 1D/3D, strapdown y observabilidad EKF.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_attitude import _angle_between, _inv3, _mm, _mt, _mv, _q_conj, _q_mul, _q_norm, _quat_exp, _skew
from .spacecraft_common import _f, _fail, _steps, _vec3f


@dataclass(frozen=True)
class GnssInsResult:
    final_position_error_m: float
    rms_position_error_m: float
    ins_only_final_error_m: float
    bias_estimate_error_m_s2: float
    final_position_m: float
    final_bias_m_s2: float
    updates: int

def gnss_ins_fusion(*, x0_m: object, v0_m_s: object, true_accel_m_s2: object,
                    bias_true_m_s2: object, accel_noise_std_m_s2: object,
                    gnss_std_m: object, gnss_every_steps: int, steps: int,
                    dt_s: object, seed: int = 0,
                    initial_cov_pos_m2: object = 1,
                    initial_cov_vel_m2_s2: object = 0.01,
                    initial_cov_bias_m2_s4: object = 0.01,
                    bias_random_walk_std: object = 0) -> GnssInsResult:
    """Fusión GNSS/INS 1D Kalman [posición, velocidad, sesgo de acelerómetro]:
    la INS propaga con la aceleración medida (sesgo verdadero + ruido dados,
    semilla determinista) y el GNSS corrige con fixes de posición periódicos
    ruidosos. Se devuelve también el error de la INS sola (misma secuencia
    de ruido) como oráculo de degradación sin fusión. Float declarado."""
    import random as _random

    x0 = _f(x0_m, "x0")
    v0 = _f(v0_m_s, "v0")
    a_true = _f(true_accel_m_s2, "aceleración verdadera")
    bias_true = _f(bias_true_m_s2, "sesgo verdadero")
    sa = _f(accel_noise_std_m_s2, "σ de acelerómetro")
    sg = _f(gnss_std_m, "σ GNSS")
    dt = _f(dt_s, "paso")
    if dt <= 0 or sa < 0 or sg <= 0:
        raise _fail(ControlStatus.INVALID, "paso > 0, σa >= 0, σGNSS > 0")
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
        raise _fail(ControlStatus.INVALID, "steps: entero >= 1")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    rw = _f(bias_random_walk_std, "σ random walk de sesgo")
    if rw < 0:
        raise _fail(ControlStatus.INVALID, "σ random walk >= 0")
    p_cov = [_f(initial_cov_pos_m2, "P0 posición"),
             _f(initial_cov_vel_m2_s2, "P0 velocidad"),
             _f(initial_cov_bias_m2_s4, "P0 sesgo")]
    if any(v < 0 for v in p_cov):
        raise _fail(ControlStatus.INVALID, "covarianzas iniciales >= 0")
    rng = _random.Random(seed)
    accel_noise = [rng.gauss(0.0, sa) if sa > 0 else 0.0 for _ in range(steps)]
    # INS sola con la misma secuencia de ruido.
    xp, vp = x0, v0
    for k in range(steps):
        am = a_true + bias_true + accel_noise[k]
        xp += vp * dt + 0.5 * am * dt * dt
        vp += am * dt
    # Kalman fusionado.
    state = [x0, v0, 0.0]
    cov = [[p_cov[0] if i == j == 0 else p_cov[1] if i == j == 1 else
            p_cov[2] if i == j == 2 else 0.0 for j in range(3)] for i in range(3)]
    f_mat = [[1.0, dt, -0.5 * dt * dt], [0.0, 1.0, -dt], [0.0, 0.0, 1.0]]
    q_mat = [[0.0] * 3 for _ in range(3)]
    if sa > 0:
        q_mat[0][0] = sa * sa * dt ** 4 / 4.0
        q_mat[0][1] = q_mat[1][0] = sa * sa * dt ** 3 / 2.0
        q_mat[1][1] = sa * sa * dt * dt
    q_mat[2][2] = rw * rw * dt
    err_sq = 0.0
    updates = 0
    for k in range(1, steps + 1):
        am = a_true + bias_true + accel_noise[k - 1]
        a_corr = am - state[2]
        state[0] += state[1] * dt + 0.5 * a_corr * dt * dt
        state[1] += a_corr * dt
        prop = _mm(f_mat, _mm(cov, _mt(f_mat)))
        cov = [[prop[i][j] + q_mat[i][j] for j in range(3)] for i in range(3)]
        if k % gnss_every_steps == 0:
            t_now = k * dt
            x_true = x0 + v0 * t_now + 0.5 * a_true * t_now * t_now
            z = x_true + rng.gauss(0.0, sg)
            s_var = cov[0][0] + sg * sg
            if s_var <= 0:
                raise _fail(ControlStatus.UNSUPPORTED, "varianza GNSS no positiva")
            gain = [cov[i][0] / s_var for i in range(3)]
            resid = z - state[0]
            state = [state[i] + gain[i] * resid for i in range(3)]
            a_mat = [[(1.0 if i == j else 0.0) - gain[i] * (1.0 if j == 0 else 0.0)
                      for j in range(3)] for i in range(3)]
            joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
            kr = [[gain[i] * sg * sg] for i in range(3)]
            krk = [[kr[i][0] * gain[j] for j in range(3)] for i in range(3)]
            cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                    for j in range(3)] for i in range(3)]
            updates += 1
        t_now = k * dt
        x_true = x0 + v0 * t_now + 0.5 * a_true * t_now * t_now
        err_sq += (state[0] - x_true) ** 2
    t_end = steps * dt
    x_true_end = x0 + v0 * t_end + 0.5 * a_true * t_end * t_end
    return GnssInsResult(abs(state[0] - x_true_end),
                         math.sqrt(err_sq / steps),
                         abs(xp - x_true_end),
                         abs(state[2] - bias_true),
                         state[0], state[2], updates)

@dataclass(frozen=True)
class GnssIns3dResult:
    final_position_error_m: tuple
    rms_position_error_m: tuple
    ins_only_final_error_m: tuple
    bias_estimate_error_m_s2: tuple
    final_position_m: tuple
    final_bias_m_s2: tuple
    updates: int

@dataclass(frozen=True)
class StrapdownResult:
    final_position_m: tuple
    final_velocity_m_s: tuple
    final_quaternion_wxyz: tuple
    steps: int

@dataclass(frozen=True)
class StrapdownGnssResult:
    final_position_error_m: float
    rms_position_error_m: float
    ins_only_final_error_m: float
    final_bias_error_m_s2: float
    final_position_m: tuple
    updates: int
    steps: int

def strapdown_gnss_ekf(*, initial_position_m: tuple,
                       initial_velocity_m_s: tuple,
                       initial_quaternion_wxyz: tuple,
                       gyro_true_rad_s: tuple, accel_true_body_m_s2: tuple,
                       bias_gyro_true_rad_s: tuple = (0, 0, 0),
                       bias_accel_true_m_s2: tuple = (0, 0, 0),
                       gyro_noise_std_rad_s: object = 0,
                       accel_noise_std_m_s2: object = 0,
                       gnss_std_m: object, gnss_every_steps: int,
                       duration_s: object, step_s: object,
                       mu_m3_s2: object = 0,
                       initial_bias_est_m_s2: tuple = (0, 0, 0),
                       initial_cov_pos_m2: object = 1,
                       initial_cov_vel_m2_s2: object = 0.01,
                       initial_cov_bias_m2_s4: object = 0.01,
                       bias_random_walk_std: object = 0,
                       seed: int = 0) -> StrapdownGnssResult:
    """Fusión strapdown+GNSS (AE-GNSS-001, capa 103): la nominal
    strapdown integra las medidas de gyro/accel con sesgos y ruido
    (semilla determinista; sorteos por paso gyro→accel→fix) y un
    error-state EKF [δpos, δvel, δbias_accel] 9D con Φ=I+F·dt+½(F·dt)²,
    F acoplando −R(q̂)·δb en velocidad y el gradiente gravitatorio
    puntual si mu>0, corrige posición/velocidad/sesgo con fixes GNSS
    de posición (Joseph). La actitud nominal viene del gyro (sin
    corrección de actitud ni sesgo de gyro estimado: declarado).
    Devuelve también el error de la strapdown sola (misma secuencia
    de ruido) como oráculo de degradación. Float declarado."""
    q0 = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q0) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    pos0 = _vec3f(initial_position_m, "posición inicial")
    vel0 = _vec3f(initial_velocity_m_s, "velocidad inicial")
    gyro_t = _vec3f(gyro_true_rad_s, "giro verdadero")
    accel_t = _vec3f(accel_true_body_m_s2, "aceleración verdadera")
    bias_g = _vec3f(bias_gyro_true_rad_s, "sesgo gyro verdadero")
    bias_a_t = _vec3f(bias_accel_true_m_s2, "sesgo accel verdadero")
    b_est = list(_vec3f(initial_bias_est_m_s2, "sesgo accel estimado inicial"))
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "μ")
    g_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    a_std = _f(accel_noise_std_m_s2, "σ de acelerómetro")
    gnss_std = _f(gnss_std_m, "σ GNSS")
    rw = _f(bias_random_walk_std, "σ random walk de sesgo")
    if duration < 0 or step <= 0 or mu < 0 or g_std < 0 or a_std < 0 \
            or gnss_std <= 0 or rw < 0:
        raise _fail(ControlStatus.INVALID,
                    "duración >= 0, paso/μ/σ válidos, σGNSS > 0")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    cov_p0 = _f(initial_cov_pos_m2, "P0 posición")
    cov_v0 = _f(initial_cov_vel_m2_s2, "P0 velocidad")
    cov_b0 = _f(initial_cov_bias_m2_s4, "P0 sesgo")
    if cov_p0 < 0 or cov_v0 < 0 or cov_b0 < 0:
        raise _fail(ControlStatus.INVALID, "covarianzas iniciales >= 0")
    n_steps, h = _steps(duration, step, "strapdown-EKF")
    rng = random.Random(seed)

    def _rot_vec(q, v):
        r = _q_mul(_q_mul(q, (0.0, v[0], v[1], v[2])), _q_conj(q))
        return (r[1], r[2], r[3])

    def _rot_mat(q):
        cols = [_rot_vec(q, e) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                         (0.0, 0.0, 1.0))]
        return [[cols[j][i] for j in range(3)] for i in range(3)]

    def deriv(state, gyro, accel_b):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro[0], gyro[1], gyro[2])))
        acc = list(_rot_vec(qq, accel_b))
        if mu > 0:
            rn = math.sqrt(sum(v * v for v in pp))
            if rn <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (rn ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    def rk4_step(state, gyro, accel_b):
        k1 = deriv(state, gyro, accel_b)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2, gyro, accel_b)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3, gyro, accel_b)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4, gyro, accel_b)
        out = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
               for i in range(10)]
        out[:4] = list(_q_norm(tuple(out[:4])))
        return out

    cov = [[0.0] * 9 for _ in range(9)]
    for i in range(3):
        cov[i][i] = cov_p0
        cov[3 + i][3 + i] = cov_v0
        cov[6 + i][6 + i] = cov_b0
    true_state = list(q0) + list(pos0) + list(vel0)
    est_state = list(q0) + list(pos0) + list(vel0)
    ins_state = list(q0) + list(pos0) + list(vel0)
    err_sq = 0.0
    updates = 0
    for k in range(1, n_steps + 1):
        gyro_meas = tuple(gyro_t[i] + bias_g[i]
                          + (rng.gauss(0.0, g_std) if g_std > 0 else 0.0)
                          for i in range(3))
        accel_meas = tuple(accel_t[i] + bias_a_t[i]
                            + (rng.gauss(0.0, a_std) if a_std > 0 else 0.0)
                            for i in range(3))
        # Propagar covarianza con la actitud nominal del paso.
        rot = _rot_mat(tuple(est_state[:4]))
        f_mat = [[0.0] * 9 for _ in range(9)]
        for i in range(3):
            f_mat[i][3 + i] = 1.0
            for j in range(3):
                f_mat[3 + i][6 + j] = -rot[i][j]
        if mu > 0:
            pp = est_state[4:7]
            rn = math.sqrt(sum(v * v for v in pp))
            if rn > 0:
                gfac = mu / (rn ** 3)
                for i in range(3):
                    for j in range(3):
                        delta = 1.0 if i == j else 0.0
                        f_mat[3 + i][j] = gfac * (
                            3.0 * pp[i] * pp[j] / (rn * rn) - delta)
        f_dt = [[f_mat[i][j] * h for j in range(9)] for i in range(9)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(9)] for i in range(9)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        q_pp = a_std ** 2 * h ** 4 / 4.0
        q_pv = a_std ** 2 * h ** 3 / 2.0
        q_vv = a_std ** 2 * h * h
        for i in range(3):
            cov[i][i] += q_pp
            cov[i][3 + i] += q_pv
            cov[3 + i][i] += q_pv
            cov[3 + i][3 + i] += q_vv
            cov[6 + i][6 + i] += rw * rw * h
        cov = [[0.5 * (cov[i][j] + cov[j][i]) for j in range(9)]
               for i in range(9)]
        # Nominal (medidas corregidas del sesgo estimado) y verdad.
        accel_corr = tuple(accel_meas[i] - b_est[i] for i in range(3))
        est_state = rk4_step(est_state, gyro_meas, accel_corr)
        true_state = rk4_step(true_state, gyro_t, accel_t)
        ins_state = rk4_step(ins_state, gyro_meas, accel_meas)
        if k % gnss_every_steps == 0:
            z = tuple(true_state[4 + i] + rng.gauss(0.0, gnss_std)
                      for i in range(3))
            s_mat = [[cov[i][j] + (gnss_std ** 2 if i == j else 0.0)
                      for j in range(3)] for i in range(3)]
            s_inv = _inv3(s_mat)
            p_ht = [[cov[i][j] for j in range(3)] for i in range(9)]
            gain = _mm(p_ht, s_inv)
            resid = [z[i] - est_state[4 + i] for i in range(3)]
            dx = _mv(gain, resid)
            for i in range(3):
                est_state[4 + i] += dx[i]
                est_state[7 + i] += dx[3 + i]
                b_est[i] += dx[6 + i]
            a_mat = [[(1.0 if i == j else 0.0)
                      - (gain[i][j] if j < 3 else 0.0)
                      for j in range(9)] for i in range(9)]
            kr = [[gain[i][j] * gnss_std ** 2 for j in range(3)]
                  for i in range(9)]
            joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
            krk = _mm(kr, _mt(gain))
            cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                    for j in range(9)] for i in range(9)]
            updates += 1
        err_sq += sum((est_state[4 + i] - true_state[4 + i]) ** 2
                      for i in range(3))
    final_err = math.sqrt(sum((est_state[4 + i] - true_state[4 + i]) ** 2
                              for i in range(3)))
    ins_err = math.sqrt(sum((ins_state[4 + i] - true_state[4 + i]) ** 2
                            for i in range(3)))
    rms = math.sqrt(err_sq / n_steps) if n_steps else 0.0
    bias_err = math.sqrt(sum((b_est[i] - bias_a_t[i]) ** 2 for i in range(3)))
    return StrapdownGnssResult(final_err, rms, ins_err, bias_err,
                               tuple(est_state[4:7]), updates, n_steps)

@dataclass(frozen=True)
class StrapdownAttitudeGnssResult:
    final_position_error_m: float
    rms_position_error_m: float
    ins_only_final_error_m: float
    final_attitude_error_rad: float
    ins_only_final_attitude_error_rad: float
    rms_attitude_error_rad: float
    final_bias_accel_error_m_s2: float
    final_bias_gyro_error_rad_s: float
    final_position_m: tuple
    updates: int
    steps: int

def strapdown_gnss_ekf_attitude(*, initial_position_m: tuple,
                                initial_velocity_m_s: tuple,
                                initial_quaternion_wxyz: tuple,
                                gyro_true_rad_s: tuple,
                                accel_true_body_m_s2: tuple,
                                bias_gyro_true_rad_s: tuple = (0, 0, 0),
                                bias_accel_true_m_s2: tuple = (0, 0, 0),
                                gyro_noise_std_rad_s: object = 0,
                                accel_noise_std_m_s2: object = 0,
                                gnss_std_m: object, gnss_every_steps: int,
                                duration_s: object, step_s: object,
                                mu_m3_s2: object = 0,
                                initial_bias_accel_est_m_s2: tuple = (0, 0, 0),
                                initial_bias_gyro_est_rad_s: tuple = (0, 0, 0),
                                initial_cov_pos_m2: object = 1,
                                initial_cov_vel_m2_s2: object = 0.01,
                                initial_cov_theta_rad2: object = 0.0025,
                                initial_cov_bias_m2_s4: object = 0.01,
                                initial_cov_gyro_bias_rad2_s: object = 2.5e-05,
                                bias_random_walk_std: object = 0,
                                gyro_bias_random_walk_std: object = 0,
                                seed: int = 0) -> StrapdownAttitudeGnssResult:
    """Fusión strapdown+GNSS con actitud (AE-GNSS-001, capa 104):
    error-state EKF 15D [δpos, δvel, δθ, δb_accel, δb_gyro] sobre la
    misma nominal strapdown corregida por ambos sesgos estimados.
    δvel se acopla a δθ vía R(q̂)·[a_corr]× y a δb_accel vía −R(q̂);
    δθ sigue −[ω̂]×δθ − δb_gyro (patrón MEKF). Fixes GNSS de posición
    (Joseph genérico); la actitud se corrige q̂←q̂⊗exp(δθ). Sin
    medidas de actitud directas: la actitud es observable solo a
    través del acoplamiento con la aceleración (declarado)."""
    q0 = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q0) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    pos0 = _vec3f(initial_position_m, "posición inicial")
    vel0 = _vec3f(initial_velocity_m_s, "velocidad inicial")
    gyro_t = _vec3f(gyro_true_rad_s, "giro verdadero")
    accel_t = _vec3f(accel_true_body_m_s2, "aceleración verdadera")
    bias_g_t = _vec3f(bias_gyro_true_rad_s, "sesgo gyro verdadero")
    bias_a_t = _vec3f(bias_accel_true_m_s2, "sesgo accel verdadero")
    b_a = list(_vec3f(initial_bias_accel_est_m_s2, "sesgo accel estimado inicial"))
    b_g = list(_vec3f(initial_bias_gyro_est_rad_s, "sesgo gyro estimado inicial"))
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "μ")
    g_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    a_std = _f(accel_noise_std_m_s2, "σ de acelerómetro")
    gnss_std = _f(gnss_std_m, "σ GNSS")
    rw_a = _f(bias_random_walk_std, "σ random walk sesgo accel")
    rw_g = _f(gyro_bias_random_walk_std, "σ random walk sesgo gyro")
    if duration < 0 or step <= 0 or mu < 0 or g_std < 0 or a_std < 0 \
            or gnss_std <= 0 or rw_a < 0 or rw_g < 0:
        raise _fail(ControlStatus.INVALID,
                    "duración >= 0, paso/μ/σ válidos, σGNSS > 0")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    cov_p0 = _f(initial_cov_pos_m2, "P0 posición")
    cov_v0 = _f(initial_cov_vel_m2_s2, "P0 velocidad")
    cov_t0 = _f(initial_cov_theta_rad2, "P0 actitud")
    cov_b0 = _f(initial_cov_bias_m2_s4, "P0 sesgo accel")
    cov_g0 = _f(initial_cov_gyro_bias_rad2_s, "P0 sesgo gyro")
    if min(cov_p0, cov_v0, cov_b0, cov_g0) < 0 or cov_t0 <= 0:
        raise _fail(ControlStatus.INVALID, "covarianzas iniciales no válidas")
    n_steps, h = _steps(duration, step, "strapdown-EKF-att")
    rng = random.Random(seed)

    def _rot_vec(q, v):
        r = _q_mul(_q_mul(q, (0.0, v[0], v[1], v[2])), _q_conj(q))
        return (r[1], r[2], r[3])

    def _rot_mat(q):
        cols = [_rot_vec(q, e) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                         (0.0, 0.0, 1.0))]
        return [[cols[j][i] for j in range(3)] for i in range(3)]

    def deriv(state, gyro, accel_b):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro[0], gyro[1], gyro[2])))
        acc = list(_rot_vec(qq, accel_b))
        if mu > 0:
            rn = math.sqrt(sum(v * v for v in pp))
            if rn <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (rn ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    def rk4_step(state, gyro, accel_b):
        k1 = deriv(state, gyro, accel_b)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2, gyro, accel_b)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3, gyro, accel_b)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4, gyro, accel_b)
        out = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
               for i in range(10)]
        out[:4] = list(_q_norm(tuple(out[:4])))
        return out

    cov = [[0.0] * 15 for _ in range(15)]
    for i in range(3):
        cov[i][i] = cov_p0
        cov[3 + i][3 + i] = cov_v0
        cov[6 + i][6 + i] = cov_t0
        cov[9 + i][9 + i] = cov_b0
        cov[12 + i][12 + i] = cov_g0
    true_state = list(q0) + list(pos0) + list(vel0)
    est_state = list(q0) + list(pos0) + list(vel0)
    ins_state = list(q0) + list(pos0) + list(vel0)
    err_sq = 0.0
    att_sq = 0.0
    updates = 0
    for k in range(1, n_steps + 1):
        gyro_meas = tuple(gyro_t[i] + bias_g_t[i]
                          + (rng.gauss(0.0, g_std) if g_std > 0 else 0.0)
                          for i in range(3))
        accel_meas = tuple(accel_t[i] + bias_a_t[i]
                            + (rng.gauss(0.0, a_std) if a_std > 0 else 0.0)
                            for i in range(3))
        gyro_corr = tuple(gyro_meas[i] - b_g[i] for i in range(3))
        accel_corr = tuple(accel_meas[i] - b_a[i] for i in range(3))
        rot = _rot_mat(tuple(est_state[:4]))
        f_mat = [[0.0] * 15 for _ in range(15)]
        for i in range(3):
            f_mat[i][3 + i] = 1.0
            for j in range(3):
                f_mat[3 + i][9 + j] = -rot[i][j]
        vel_theta = _mm(rot, _skew(accel_corr))
        for i in range(3):
            for j in range(3):
                # signo fijado empíricamente: con δθ definido por q_true=q_est⊗exp(δθ)
                f_mat[3 + i][6 + j] = -vel_theta[i][j]
        sk_w = _skew(gyro_corr)
        for i in range(3):
            for j in range(3):
                f_mat[6 + i][6 + j] = -sk_w[i][j]
            f_mat[6 + i][12 + i] = 1.0
        if mu > 0:
            pp = est_state[4:7]
            rn = math.sqrt(sum(v * v for v in pp))
            if rn > 0:
                gfac = mu / (rn ** 3)
                for i in range(3):
                    for j in range(3):
                        delta = 1.0 if i == j else 0.0
                        f_mat[3 + i][j] = gfac * (
                            3.0 * pp[i] * pp[j] / (rn * rn) - delta)
        f_dt = [[f_mat[i][j] * h for j in range(15)] for i in range(15)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(15)] for i in range(15)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        for i in range(3):
            cov[i][i] += a_std ** 2 * h ** 4 / 4.0
            cov[i][3 + i] += a_std ** 2 * h ** 3 / 2.0
            cov[3 + i][i] += a_std ** 2 * h ** 3 / 2.0
            cov[3 + i][3 + i] += a_std ** 2 * h * h
            cov[6 + i][6 + i] += g_std ** 2 * h * h
            cov[9 + i][9 + i] += rw_a ** 2 * h
            cov[12 + i][12 + i] += rw_g ** 2 * h
        cov = [[0.5 * (cov[i][j] + cov[j][i]) for j in range(15)]
               for i in range(15)]
        est_state = rk4_step(est_state, gyro_corr, accel_corr)
        true_state = rk4_step(true_state, gyro_t, accel_t)
        ins_state = rk4_step(ins_state, gyro_meas, accel_meas)
        if k % gnss_every_steps == 0:
            z = tuple(true_state[4 + i] + rng.gauss(0.0, gnss_std)
                      for i in range(3))
            s_mat = [[cov[i][j] + (gnss_std ** 2 if i == j else 0.0)
                      for j in range(3)] for i in range(3)]
            s_inv = _inv3(s_mat)
            p_ht = [[cov[i][j] for j in range(3)] for i in range(15)]
            gain = _mm(p_ht, s_inv)
            resid = [z[i] - est_state[4 + i] for i in range(3)]
            dx = _mv(gain, resid)
            for i in range(3):
                est_state[4 + i] += dx[i]
                est_state[7 + i] += dx[3 + i]
                b_a[i] += dx[9 + i]
                b_g[i] += dx[12 + i]
            est_state[:4] = list(_q_norm(_q_mul(
                tuple(est_state[:4]), _quat_exp(tuple(dx[6:9])))))
            a_mat = [[(1.0 if i == j else 0.0)
                      - (gain[i][j] if j < 3 else 0.0)
                      for j in range(15)] for i in range(15)]
            kr = [[gain[i][j] * gnss_std ** 2 for j in range(3)]
                  for i in range(15)]
            joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
            krk = _mm(kr, _mt(gain))
            cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                    for j in range(15)] for i in range(15)]
            updates += 1
        err_sq += sum((est_state[4 + i] - true_state[4 + i]) ** 2
                      for i in range(3))
        att_sq += _angle_between(tuple(est_state[:4]),
                                 tuple(true_state[:4])) ** 2
    final_err = math.sqrt(sum((est_state[4 + i] - true_state[4 + i]) ** 2
                              for i in range(3)))
    ins_err = math.sqrt(sum((ins_state[4 + i] - true_state[4 + i]) ** 2
                            for i in range(3)))
    att_final = _angle_between(tuple(est_state[:4]), tuple(true_state[:4]))
    att_ins = _angle_between(tuple(ins_state[:4]), tuple(true_state[:4]))
    rms = math.sqrt(err_sq / n_steps) if n_steps else 0.0
    rms_att = math.sqrt(att_sq / n_steps) if n_steps else 0.0
    bias_a_err = math.sqrt(sum((b_a[i] - bias_a_t[i]) ** 2 for i in range(3)))
    bias_g_err = math.sqrt(sum((b_g[i] - bias_g_t[i]) ** 2 for i in range(3)))
    return StrapdownAttitudeGnssResult(
        final_err, rms, ins_err, att_final, att_ins, rms_att,
        bias_a_err, bias_g_err, tuple(est_state[4:7]), updates, n_steps)

@dataclass(frozen=True)
class StrapdownObservabilityResult:
    final_std_pos_m: tuple
    final_std_vel_m_s: tuple
    final_std_theta_rad: tuple
    final_std_bias_accel_m_s2: tuple
    final_std_bias_gyro_rad_s: tuple
    initial_std_theta_rad: float
    attitude_observable: bool
    updates: int
    steps: int

def strapdown_observability(*, initial_position_m: tuple,
                            initial_velocity_m_s: tuple,
                            initial_quaternion_wxyz: tuple,
                            gyro_true_rad_s: tuple,
                            accel_true_body_m_s2: tuple,
                            bias_gyro_true_rad_s: tuple = (0, 0, 0),
                            bias_accel_true_m_s2: tuple = (0, 0, 0),
                            gyro_noise_std_rad_s: object = 0,
                            accel_noise_std_m_s2: object = 0,
                            gnss_std_m: object, gnss_every_steps: int,
                            duration_s: object, step_s: object,
                            mu_m3_s2: object = 0,
                            initial_bias_accel_est_m_s2: tuple = (0, 0, 0),
                            initial_bias_gyro_est_rad_s: tuple = (0, 0, 0),
                            initial_cov_pos_m2: object = 1,
                            initial_cov_vel_m2_s2: object = 0.01,
                            initial_cov_theta_rad2: object = 0.0025,
                            initial_cov_bias_m2_s4: object = 0.01,
                            initial_cov_gyro_bias_rad2_s: object = 2.5e-05,
                            bias_random_walk_std: object = 0,
                            gyro_bias_random_walk_std: object = 0
                            ) -> StrapdownObservabilityResult:
    """Diagnóstico de observabilidad del EKF strapdown+GNSS 15D
    (AE-GNSS-001, capa 105): propaga solo la covarianza del filtro de
    la capa 104 sobre la nominal sin ruido (gyro/accel nominales =
    verdad + sesgos verdaderos − estimados iniciales) con updates de
    Joseph en los fixes, sin sorteos ni correcciones de estado. σ por
    bloque al final; `attitude_observable` si la norma σθ final es
    menor que la mitad de la inicial (criterio declarado del
    diagnóstico, no una garantía física)."""
    q0 = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q0) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    pos0 = _vec3f(initial_position_m, "posición inicial")
    vel0 = _vec3f(initial_velocity_m_s, "velocidad inicial")
    gyro_t = _vec3f(gyro_true_rad_s, "giro verdadero")
    accel_t = _vec3f(accel_true_body_m_s2, "aceleración verdadera")
    bias_g_t = _vec3f(bias_gyro_true_rad_s, "sesgo gyro verdadero")
    bias_a_t = _vec3f(bias_accel_true_m_s2, "sesgo accel verdadero")
    b_a0 = _vec3f(initial_bias_accel_est_m_s2, "sesgo accel estimado inicial")
    b_g0 = _vec3f(initial_bias_gyro_est_rad_s, "sesgo gyro estimado inicial")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "μ")
    g_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    a_std = _f(accel_noise_std_m_s2, "σ de acelerómetro")
    gnss_std = _f(gnss_std_m, "σ GNSS")
    rw_a = _f(bias_random_walk_std, "σ random walk sesgo accel")
    rw_g = _f(gyro_bias_random_walk_std, "σ random walk sesgo gyro")
    if duration < 0 or step <= 0 or mu < 0 or g_std < 0 or a_std < 0 \
            or gnss_std <= 0 or rw_a < 0 or rw_g < 0:
        raise _fail(ControlStatus.INVALID,
                    "duración >= 0, paso/μ/σ válidos, σGNSS > 0")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    cov_p0 = _f(initial_cov_pos_m2, "P0 posición")
    cov_v0 = _f(initial_cov_vel_m2_s2, "P0 velocidad")
    cov_t0 = _f(initial_cov_theta_rad2, "P0 actitud")
    cov_b0 = _f(initial_cov_bias_m2_s4, "P0 sesgo accel")
    cov_g0 = _f(initial_cov_gyro_bias_rad2_s, "P0 sesgo gyro")
    if min(cov_p0, cov_v0, cov_b0, cov_g0) < 0 or cov_t0 <= 0:
        raise _fail(ControlStatus.INVALID, "covarianzas iniciales no válidas")
    n_steps, h = _steps(duration, step, "observabilidad")
    gyro_nom = tuple(gyro_t[i] + bias_g_t[i] - b_g0[i] for i in range(3))
    accel_nom = tuple(accel_t[i] + bias_a_t[i] - b_a0[i] for i in range(3))

    def _rot_vec(q, v):
        r = _q_mul(_q_mul(q, (0.0, v[0], v[1], v[2])), _q_conj(q))
        return (r[1], r[2], r[3])

    def _rot_mat(q):
        cols = [_rot_vec(q, e) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                         (0.0, 0.0, 1.0))]
        return [[cols[j][i] for j in range(3)] for i in range(3)]

    def deriv(state):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro_nom[0],
                                                gyro_nom[1], gyro_nom[2])))
        acc = list(_rot_vec(qq, accel_nom))
        if mu > 0:
            rn = math.sqrt(sum(v * v for v in pp))
            if rn <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (rn ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    cov = [[0.0] * 15 for _ in range(15)]
    for i in range(3):
        cov[i][i] = cov_p0
        cov[3 + i][3 + i] = cov_v0
        cov[6 + i][6 + i] = cov_t0
        cov[9 + i][9 + i] = cov_b0
        cov[12 + i][12 + i] = cov_g0
    state = list(q0) + list(pos0) + list(vel0)
    updates = 0
    for k in range(1, n_steps + 1):
        rot = _rot_mat(tuple(state[:4]))
        f_mat = [[0.0] * 15 for _ in range(15)]
        for i in range(3):
            f_mat[i][3 + i] = 1.0
            for j in range(3):
                f_mat[3 + i][9 + j] = -rot[i][j]
        vel_theta = _mm(rot, _skew(accel_nom))
        for i in range(3):
            for j in range(3):
                f_mat[3 + i][6 + j] = -vel_theta[i][j]
        sk_w = _skew(gyro_nom)
        for i in range(3):
            for j in range(3):
                f_mat[6 + i][6 + j] = -sk_w[i][j]
            f_mat[6 + i][12 + i] = 1.0
        if mu > 0:
            pp = state[4:7]
            rn = math.sqrt(sum(v * v for v in pp))
            if rn > 0:
                gfac = mu / (rn ** 3)
                for i in range(3):
                    for j in range(3):
                        delta = 1.0 if i == j else 0.0
                        f_mat[3 + i][j] = gfac * (
                            3.0 * pp[i] * pp[j] / (rn * rn) - delta)
        f_dt = [[f_mat[i][j] * h for j in range(15)] for i in range(15)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(15)] for i in range(15)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        for i in range(3):
            cov[i][i] += a_std ** 2 * h ** 4 / 4.0
            cov[i][3 + i] += a_std ** 2 * h ** 3 / 2.0
            cov[3 + i][i] += a_std ** 2 * h ** 3 / 2.0
            cov[3 + i][3 + i] += a_std ** 2 * h * h
            cov[6 + i][6 + i] += g_std ** 2 * h * h
            cov[9 + i][9 + i] += rw_a ** 2 * h
            cov[12 + i][12 + i] += rw_g ** 2 * h
        cov = [[0.5 * (cov[i][j] + cov[j][i]) for j in range(15)]
               for i in range(15)]
        if k % gnss_every_steps == 0:
            s_mat = [[cov[i][j] + (gnss_std ** 2 if i == j else 0.0)
                      for j in range(3)] for i in range(3)]
            s_inv = _inv3(s_mat)
            p_ht = [[cov[i][j] for j in range(3)] for i in range(15)]
            gain = _mm(p_ht, s_inv)
            a_mat = [[(1.0 if i == j else 0.0)
                      - (gain[i][j] if j < 3 else 0.0)
                      for j in range(15)] for i in range(15)]
            kr = [[gain[i][j] * gnss_std ** 2 for j in range(3)]
                  for i in range(15)]
            joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
            krk = _mm(kr, _mt(gain))
            cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                    for j in range(15)] for i in range(15)]
            updates += 1
        k1 = deriv(state)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(10)]
        state[:4] = list(_q_norm(tuple(state[:4])))

    def _stds(offset):
        return tuple(math.sqrt(max(0.0, cov[offset + i][offset + i]))
                     for i in range(3))

    theta_std = _stds(6)
    theta_norm = math.sqrt(sum(v * v for v in theta_std))
    initial_norm = math.sqrt(3.0 * cov_t0)
    return StrapdownObservabilityResult(
        _stds(0), _stds(3), theta_std, _stds(9), _stds(12),
        math.sqrt(cov_t0), theta_norm < 0.5 * initial_norm,
        updates, n_steps)


@dataclass(frozen=True)
class StrapdownObsRankResult:
    """Rango formal de observabilidad (AE-GNSS-001, capa 285): rango de la
    matriz de observabilidad apilada de los fixes GNSS sobre la nominal;
    `observable` solo si el rango es pleno (15)."""

    rank: int
    nullity: int
    observable: bool
    col_norms: tuple
    steps: int
    fixes: int


def strapdown_observability_rank(*, initial_position_m: tuple,
                                 initial_velocity_m_s: tuple,
                                 initial_quaternion_wxyz: tuple,
                                 gyro_true_rad_s: tuple,
                                 accel_true_body_m_s2: tuple,
                                 bias_gyro_true_rad_s: tuple = (0, 0, 0),
                                 bias_accel_true_m_s2: tuple = (0, 0, 0),
                                 initial_bias_accel_est_m_s2: tuple = (0, 0, 0),
                                 initial_bias_gyro_est_rad_s: tuple = (0, 0, 0),
                                 gnss_every_steps: int,
                                 duration_s: object, step_s: object,
                                 mu_m3_s2: object = 0
                                 ) -> StrapdownObsRankResult:
    """Rango formal de observabilidad del error-state 15D [dpos, dvel,
    dtheta, db_accel, db_gyro] sin excitación inventada (AE-GNSS-001,
    capa 285): propaga la nominal strapdown (misma deriv/F_discreta que
    `strapdown_observability`) y acumula Phi(t_k,0) hasta cada fix GNSS;
    la matriz apilada O reúna H*Phi(t_k,0) (H = [I3 0...]) y su rango se
    calcula con columnas normalizadas y eliminación gaussiana con pivote
    parcial (tolerancia 1e-9 relativa). `observable` solo si rango=15:
    en caso contrario el diagnostico por covarianza no puede prometer
    convergencia de los modos en el núcleo (p. ej. guiñada con
    aceleración constante alineada). Sin ruido: rango del modelo
    linealizado declarado."""
    q0 = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q0) != 4:
        raise _fail(ControlStatus.INVALID, "cuaterión de 4 componentes")
    pos0 = _vec3f(initial_position_m, "posición inicial")
    vel0 = _vec3f(initial_velocity_m_s, "velocidad inicial")
    gyro_t = _vec3f(gyro_true_rad_s, "giro verdadero")
    accel_t = _vec3f(accel_true_body_m_s2, "aceleración verdadera")
    bias_g_t = _vec3f(bias_gyro_true_rad_s, "sesgo gyro verdadero")
    bias_a_t = _vec3f(bias_accel_true_m_s2, "sesgo accel verdadero")
    b_a0 = _vec3f(initial_bias_accel_est_m_s2, "sesgo accel estimado inicial")
    b_g0 = _vec3f(initial_bias_gyro_est_rad_s, "sesgo gyro estimado inicial")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "mu")
    if duration < 0 or step <= 0 or mu < 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0, paso/mu válidos")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    n_steps, h = _steps(duration, step, "observabilidad-rango")
    gyro_nom = tuple(gyro_t[i] + bias_g_t[i] - b_g0[i] for i in range(3))
    accel_nom = tuple(accel_t[i] + bias_a_t[i] - b_a0[i] for i in range(3))

    def _rot_vec(q, v):
        r = _q_mul(_q_mul(q, (0.0, v[0], v[1], v[2])), _q_conj(q))
        return (r[1], r[2], r[3])

    def _rot_mat(q):
        cols = [_rot_vec(q, e) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                         (0.0, 0.0, 1.0))]
        return [[cols[j][i] for j in range(3)] for i in range(3)]

    def deriv(state):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro_nom[0],
                                                gyro_nom[1], gyro_nom[2])))
        acc = list(_rot_vec(qq, accel_nom))
        if mu > 0:
            rn = math.sqrt(sum(v * v for v in pp))
            if rn <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (rn ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    state = list(q0) + list(pos0) + list(vel0)
    phi_total = [[1.0 if i == j else 0.0 for j in range(15)] for i in range(15)]
    rows = []
    fixes = 0
    for k in range(1, n_steps + 1):
        rot = _rot_mat(tuple(state[:4]))
        f_mat = [[0.0] * 15 for _ in range(15)]
        for i in range(3):
            f_mat[i][3 + i] = 1.0
            for j in range(3):
                f_mat[3 + i][9 + j] = -rot[i][j]
        vel_theta = _mm(rot, _skew(accel_nom))
        for i in range(3):
            for j in range(3):
                f_mat[3 + i][6 + j] = -vel_theta[i][j]
        sk_w = _skew(gyro_nom)
        for i in range(3):
            for j in range(3):
                f_mat[6 + i][6 + j] = -sk_w[i][j]
            f_mat[6 + i][12 + i] = 1.0
        if mu > 0:
            pp = state[4:7]
            rn = math.sqrt(sum(v * v for v in pp))
            if rn > 0:
                gfac = mu / (rn ** 3)
                for i in range(3):
                    for j in range(3):
                        delta = 1.0 if i == j else 0.0
                        f_mat[3 + i][j] = gfac * (
                            3.0 * pp[i] * pp[j] / (rn * rn) - delta)
        f_dt = [[f_mat[i][j] * h for j in range(15)] for i in range(15)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(15)] for i in range(15)]
        phi_total = _mm(phi, phi_total)
        if k % gnss_every_steps == 0:
            rows.extend([list(phi_total[0]), list(phi_total[1]), list(phi_total[2])])
            fixes += 1
        k1 = deriv(state)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(10)]
        state[:4] = list(_q_norm(tuple(state[:4])))
    col_norms = tuple(math.sqrt(sum(row[j] ** 2 for row in rows))
                      if rows else 0.0 for j in range(15))
    # rango por eliminacion gaussiana con columnas normalizadas
    mat = [list(r) for r in rows]
    for j in range(15):
        scale = max((abs(r[j]) for r in mat), default=0.0)
        if scale > 0:
            for r in mat:
                r[j] /= scale
    rank = 0
    n_rows = len(mat)
    for col in range(15):
        piv = max(range(rank, n_rows),
                  key=lambda rr: abs(mat[rr][col]), default=None)
        if piv is None or abs(mat[piv][col]) <= 1e-9:
            continue
        mat[rank], mat[piv] = mat[piv], mat[rank]
        pv = mat[rank][col]
        for rr in range(n_rows):
            if rr != rank and mat[rr][col] != 0.0:
                factor = mat[rr][col] / pv
                for cc in range(col, 15):
                    mat[rr][cc] -= factor * mat[rank][cc]
        rank += 1
        if rank >= n_rows:
            break
    return StrapdownObsRankResult(rank, 15 - rank, rank == 15,
                                  col_norms, n_steps, fixes)


def strapdown_ins_propagate(*, initial_position_m: tuple,
                            initial_velocity_m_s: tuple,
                            initial_quaternion_wxyz: tuple,
                            gyro_rate_body_rad_s: tuple,
                            accel_body_m_s2: tuple,
                            duration_s: object, step_s: object,
                            mu_m3_s2: object = 0) -> StrapdownResult:
    """Mecanización strapdown INS (AE-GNSS-001, capa 102): tasas de
    giro y aceleraciones constantes en ejes cuerpo (tramo único
    declarado) integradas en RK4 float —la actitud sigue
    q̇ = ½·q⊗ω con renormalización, la aceleración de medida rota a
    inercial con R(q) y, si mu > 0, se resta la gravedad puntual
    −μ·r/|r|³—. Sin modelo de errores de sensor ni fusión (eso es el
    MEKF/GNSS existente); entrada para verificar la mecanización."""
    q = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    pos = list(_vec3f(initial_position_m, "posición inicial"))
    vel = list(_vec3f(initial_velocity_m_s, "velocidad inicial"))
    gyro = _vec3f(gyro_rate_body_rad_s, "tasas de giro")
    accel_b = _vec3f(accel_body_m_s2, "aceleración en cuerpo")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "μ")
    if duration < 0 or step <= 0 or mu < 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0, paso y μ > 0")
    n_steps, h = _steps(duration, step, "strapdown")

    def deriv(state):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro[0], gyro[1], gyro[2])))
        rotated = _q_mul(_q_mul(qq, (0.0, accel_b[0], accel_b[1], accel_b[2])),
                         _q_conj(qq))
        acc = [rotated[1], rotated[2], rotated[3]]
        if mu > 0:
            r_norm = math.sqrt(sum(v * v for v in pp))
            if r_norm <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (r_norm ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    state = list(q) + pos + vel
    for _ in range(n_steps):
        k1 = deriv(state)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(10)]
        state[:4] = list(_q_norm(tuple(state[:4])))
    return StrapdownResult(tuple(state[4:7]), tuple(state[7:10]),
                           tuple(state[:4]), n_steps)

def gnss_ins_fusion_3d(*, x0_m: object, v0_m_s: object,
                       true_accel_m_s2: object, bias_true_m_s2: object,
                       accel_noise_std_m_s2: object, gnss_std_m: object,
                       gnss_every_steps: int, steps: int, dt_s: object,
                       seed: int = 0,
                       initial_cov_pos_m2: object = 1,
                       initial_cov_vel_m2_s2: object = 0.01,
                       initial_cov_bias_m2_s4: object = 0.01,
                       bias_random_walk_std: object = 0
                       ) -> GnssIns3dResult:
    """Fusión GNSS/INS 3D traslacional (AE-GNSS-001, capa 76): tres ejes
    [posición, velocidad, sesgo] independientes con la misma dinámica
    1D de `gnss_ins_fusion`, reutilizada por eje con streams de ruido
    separados (semilla del eje i: seed + i*1000003, declarado) y fixes
    GNSS vectoriales con la misma cadencia. INS de traslación por ejes:
    sin actitud, sin giroscopios ni errores de factor de escala
    (declarado); la salida es por eje y en el orden (x, y, z), sin
    velocidad estimada (el kernel 1D tampoco la devuelve)."""
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")

    def _vec3f(value, label):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 3")
        if len(items) != 3:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 3")
        return tuple(_f(v, label) for v in items)

    x0s = _vec3f(x0_m, "x0")
    v0s = _vec3f(v0_m_s, "v0")
    accs = _vec3f(true_accel_m_s2, "aceleración verdadera")
    biases = _vec3f(bias_true_m_s2, "sesgo verdadero")
    per_axis = []
    for axis in range(3):
        per_axis.append(gnss_ins_fusion(
            x0_m=x0s[axis], v0_m_s=v0s[axis], true_accel_m_s2=accs[axis],
            bias_true_m_s2=biases[axis],
            accel_noise_std_m_s2=accel_noise_std_m_s2,
            gnss_std_m=gnss_std_m, gnss_every_steps=gnss_every_steps,
            steps=steps, dt_s=dt_s, seed=seed + axis * 1000003,
            initial_cov_pos_m2=initial_cov_pos_m2,
            initial_cov_vel_m2_s2=initial_cov_vel_m2_s2,
            initial_cov_bias_m2_s4=initial_cov_bias_m2_s4,
            bias_random_walk_std=bias_random_walk_std))
    return GnssIns3dResult(
        tuple(r.final_position_error_m for r in per_axis),
        tuple(r.rms_position_error_m for r in per_axis),
        tuple(r.ins_only_final_error_m for r in per_axis),
        tuple(r.bias_estimate_error_m_s2 for r in per_axis),
        tuple(r.final_position_m for r in per_axis),
        tuple(r.final_bias_m_s2 for r in per_axis),
        per_axis[0].updates)
