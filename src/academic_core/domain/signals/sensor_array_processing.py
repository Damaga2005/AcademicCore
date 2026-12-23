# SPDX-License-Identifier: MIT
"""Procesado de arrays de sensores: beamforming, DoA, TDOA y Kalman.

Tema: formacion de haces delay-and-sum y MVDR para arrays de sensores
con geometria explicita, estimacion de la direccion de llegada (DoA)
por barrido de haz convencional, retardo entre sensores por
correlacion con refinamiento parabolico, localizacion 2D por TDOA con
busqueda en rejilla, y fusion de sensores con filtro de Kalman
(posicion/velocidad). Senales reales en tiempo; magnitud/retardos
fraccionarios por interpolacion lineal.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.mimo_communications import complex_matrix_inverse
from academic_core.domain.signals.stochastic_processes import estimate_cross_correlation
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed

Position = Tuple[float, float]


def _check_positions(positions: Sequence[Sequence[float]]) -> List[Position]:
    pos = [(float(p[0]), float(p[1]) if len(p) > 1 else 0.0) for p in positions]
    if not pos:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un sensor")
    return pos


def direction_vector(angle_rad: float) -> Tuple[float, float]:
    """Vector unitario hacia la fuente para un angulo (rad, desde el eje x)."""
    require_finite("direction_vector", locals())
    return (math.cos(angle_rad), math.sin(angle_rad))


@fail_closed
def steering_vector(positions: Sequence[Sequence[float]], angle_rad: float, wavelength: float) -> List[complex]:
    """Vector director de banda estrecha h_m = exp(j k p_m . u), k=2pi/lambda.

    Una onda plana procedente de la direccion ``angle_rad`` llega al
    sensor en p_m con adelanto (p_m.u)/c respecto al origen, es decir
    fase +k (p_m.u) en banda estrecha.
    """
    require_finite("steering_vector", locals())
    if wavelength <= 0:
        raise SignalsError(SignalsStatus.INVALID, "wavelength debe ser > 0")
    pos = _check_positions(positions)
    u = direction_vector(angle_rad)
    k_wave = 2.0 * math.pi / wavelength
    return [cmath.exp(complex(0.0, k_wave * (p[0] * u[0] + p[1] * u[1]))) for p in pos]


def _interp_real(values: Sequence[float], pos: float) -> float:
    if pos <= 0.0:
        return float(values[0])
    if pos >= len(values) - 1:
        return float(values[-1])
    lo = int(math.floor(pos))
    frac = pos - lo
    return float(values[lo]) * (1.0 - frac) + float(values[lo + 1]) * frac


def _delayed_average(signals, shifts: List[float], n: int) -> List[float]:
    """Mean of the series read at ``index - shift``: ``_interp_real`` on arrays, same operations in the
    same order (sensor by sensor)."""
    import numpy as np

    index = np.arange(n, dtype=float)
    total = np.zeros(n)
    with np.errstate(all="ignore"):
        for series, shift in zip(signals, shifts):
            values = np.fromiter(map(float, series), dtype=float, count=n)
            at = index - shift
            sample = np.where(at <= 0.0, values[0], values[-1])
            inner = (at > 0.0) & (at < n - 1)
            position = at[inner]
            lo = np.floor(position).astype(np.intp)
            frac = position - lo
            sample[inner] = values[lo] * (1.0 - frac) + values[lo + 1] * frac
            total += sample
        return (total / len(shifts)).tolist()


@fail_closed
def apply_array_delays(signal: Sequence[float], positions: Sequence[Sequence[float]], angle_rad: float, wave_speed: float, dt: float) -> List[List[float]]:
    """Genera las senales de cada sensor para una onda plana incidente.

    x_m[n] = s(n*dt + (p_m.u)/c): el sensor mas cercano a la fuente
    (p.u > 0) recibe la senal adelantada.
    """
    require_finite("apply_array_delays", locals())
    if wave_speed <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "wave_speed y dt deben ser > 0")
    pos = _check_positions(positions)
    u = direction_vector(angle_rad)
    s = [float(v) for v in signal]
    out: List[List[float]] = []
    for p in pos:
        advance_samples = (p[0] * u[0] + p[1] * u[1]) / (wave_speed * dt)
        out.append([_interp_real(s, n + advance_samples) for n in range(len(s))])
    return out


@fail_closed
def delay_and_sum_beamform(signals: Sequence[Sequence[float]], positions: Sequence[Sequence[float]], angle_rad: float, wave_speed: float, dt: float) -> List[float]:
    """Beamforming DAS en tiempo: realinea con -(p.u)/c y promedia."""
    require_finite("delay_and_sum_beamform", locals())
    if wave_speed <= 0 or dt <= 0:
        raise SignalsError(SignalsStatus.INVALID, "wave_speed y dt deben ser > 0")
    pos = _check_positions(positions)
    if len(signals) != len(pos) or not signals or not signals[0]:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "signals debe tener una serie por sensor")
    u = direction_vector(angle_rad)
    n = len(signals[0])
    if any(len(s) != n for s in signals):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Todas las series deben tener igual longitud")
    shifts = [(p[0] * u[0] + p[1] * u[1]) / (wave_speed * dt) for p in pos]
    if backend.has_numpy and all(map(math.isfinite, shifts)):
        return _delayed_average(signals, shifts, n)
    out: List[float] = []
    for idx in range(n):
        acc = 0.0
        for series, shift_samples in zip(signals, shifts):
            acc += _interp_real(series, idx - shift_samples)
        out.append(acc / len(pos))
    return out


@fail_closed
def array_response(weights: Sequence[complex], positions: Sequence[Sequence[float]], angle_rad: float, wavelength: float) -> float:
    """Respuesta normalizada |w^H a(theta)| (base de datos del haz)."""
    require_finite("array_response", locals())
    a = steering_vector(positions, angle_rad, wavelength)
    if len(weights) != len(a):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "weights y posiciones incompatibles")
    val = sum(complex(w).conjugate() * av for w, av in zip(weights, a))
    norm_w = math.sqrt(sum(abs(complex(w)) ** 2 for w in weights))
    norm_a = math.sqrt(len(a))
    if norm_w == 0:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Pesos nulos")
    return abs(val) / (norm_w * norm_a)


@dataclass(frozen=True)
class MvdrResult:
    weights: List[complex]
    array_gain_db: float
    output_power: float


@fail_closed
def mvdr_beamformer(signals: Sequence[Sequence[float]], positions: Sequence[Sequence[float]], angle_rad: float, wavelength: float, regularization: float = 1e-6) -> MvdrResult:
    """MVDR: w = R^-1 a / (a^H R^-1 a) con R la covarianza muestral."""
    require_finite("mvdr_beamformer", locals())
    pos = _check_positions(positions)
    n_sens = len(pos)
    if len(signals) != n_sens or not signals or not signals[0]:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Una serie por sensor requerida")
    n = len(signals[0])
    a = steering_vector(pos, angle_rad, wavelength)
    # Covarianza muestral compleja desde las series reales (analytic-free:
    # se usa la covarianza de senales reales embebida como compleja).
    means = [sum(float(v) for v in s) / n for s in signals]
    R = [[0.0j] * n_sens for _ in range(n_sens)]
    for i in range(n_sens):
        for j in range(n_sens):
            R[i][j] = sum((float(signals[i][t]) - means[i]) * (float(signals[j][t]) - means[j]) for t in range(n)) / n + (regularization if i == j else 0.0)
    Rinv = complex_matrix_inverse(R)
    Ra = [sum(Rinv[i][j] * a[j] for j in range(n_sens)) for i in range(n_sens)]
    denom = sum(av.conjugate() * rv for av, rv in zip(a, Ra))
    if denom == 0:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Denominador MVDR nulo")
    w = [rv / denom for rv in Ra]
    # Potencia de salida: w^H R w.
    Rw = [sum(R[i][j] * w[j] for j in range(n_sens)) for i in range(n_sens)]
    out_pow = float(sum(wi.conjugate() * rv for wi, rv in zip(w, Rw)).real)
    gain_db = -10.0 * math.log10(max(out_pow, 1e-300)) if out_pow > 0 else 0.0
    return MvdrResult(weights=w, array_gain_db=gain_db, output_power=out_pow)


@fail_closed
def estimate_direction_of_arrival(signals: Sequence[Sequence[float]], positions: Sequence[Sequence[float]], wave_speed: float, dt: float, angles_rad: Optional[Sequence[float]] = None) -> Tuple[float, List[float], List[float]]:
    """DoA por barrido DAS: angulo que maximiza la potencia del haz.

    Devuelve (angulo_agudo, angulos_barridos, potencias). Por defecto
    barre [-pi, pi) en 181 puntos.
    """
    require_finite("estimate_direction_of_arrival", locals())
    if angles_rad is None:
        angles = [-math.pi + 2.0 * math.pi * i / 180 for i in range(181)]
    else:
        angles = [float(a) for a in angles_rad]
    powers: List[float] = []
    for ang in angles:
        y = delay_and_sum_beamform(signals, positions, ang, wave_speed, dt)
        powers.append(sum(v * v for v in y) / len(y) if y else 0.0)
    best = max(range(len(angles)), key=lambda i: powers[i])
    return angles[best], angles, powers


def estimate_delay_between_sensors(x1: Sequence[float], x2: Sequence[float], max_lag: int) -> float:
    """Retardo fraccionario de x2 respecto a x1 (muestras) por correlacion + parabola."""
    require_finite("estimate_delay_between_sensors", locals())
    est = estimate_cross_correlation(x1, x2, max_lag, remove_mean=True)
    # est.lags[k] con r[k] = sum x1[n] x2[n+k]: pico en k = retardo de x2.
    # Se usa la estimacion sesgada (suma / N): la insesgada divide por N-|k|, lo que
    # inclina el pico y desplazaba el retardo (corregido el 2026-12-22).
    k_peak = max(range(len(est.biased)), key=lambda i: est.biased[i])
    if k_peak == 0 or k_peak == len(est.biased) - 1:
        return float(est.lags[k_peak])
    y0, y1, y2 = est.biased[k_peak - 1], est.biased[k_peak], est.biased[k_peak + 1]
    denom = (y0 - 2.0 * y1 + y2)
    if denom == 0:
        return float(est.lags[k_peak])
    delta = 0.5 * (y0 - y2) / denom
    return float(est.lags[k_peak] + delta)


@fail_closed
def localize_source_tdoa(
    positions: Sequence[Sequence[float]],
    tdoa_seconds_relative_to_first: Sequence[float],
    wave_speed: float,
    search_region: Tuple[float, float, float, float] = (-50.0, 50.0, -50.0, 50.0),
    grid_step: float = 0.25,
) -> Tuple[float, float, float]:
    """Localizacion 2D por TDOA con busqueda en rejilla (sensor 0 de referencia).

    ``tdoa_seconds[i] = t_i - t_0``. Minimiza sum_i (|p-p_i|-|p-p_0| - c*tdoa_i)^2.
    Devuelve (x, y, residuo_rms_m).
    """
    require_finite("localize_source_tdoa", locals())
    pos = _check_positions(positions)
    if len(tdoa_seconds_relative_to_first) != len(pos) - 1:
        raise SignalsError(SignalsStatus.INVALID, "tdoa debe tener len(positions)-1 valores")
    if wave_speed <= 0 or grid_step <= 0:
        raise SignalsError(SignalsStatus.INVALID, "wave_speed y grid_step > 0 requeridos")
    x_lo, x_hi, y_lo, y_hi = search_region
    best = (0.0, 0.0, float("inf"))
    nx = int(round((x_hi - x_lo) / grid_step)) + 1
    ny = int(round((y_hi - y_lo) / grid_step)) + 1
    for ix in range(nx):
        x = x_lo + ix * grid_step
        for iy in range(ny):
            y = y_lo + iy * grid_step
            d0 = math.hypot(x - pos[0][0], y - pos[0][1])
            sse = 0.0
            for i in range(1, len(pos)):
                di = math.hypot(x - pos[i][0], y - pos[i][1])
                resid = (di - d0) - wave_speed * float(tdoa_seconds_relative_to_first[i - 1])
                sse += resid * resid
            if sse < best[2]:
                best = (x, y, sse)
    rms = math.sqrt(best[2] / max(1, len(tdoa_seconds_relative_to_first)))
    return best[0], best[1], rms


def range_from_roundtrip_delay(delay_samples: float, sample_rate_hz: float, wave_speed: float) -> float:
    """Distancia desde el retardo ida+vuelta: r = c * delay / (2 fs)."""
    require_finite("range_from_roundtrip_delay", locals())
    if sample_rate_hz <= 0 or wave_speed <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sample_rate y wave_speed > 0 requeridos")
    return wave_speed * float(delay_samples) / (2.0 * sample_rate_hz)


@dataclass(frozen=True)
class KalmanTrackResult:
    position: List[float]
    velocity: List[float]
    position_variance: List[float]


@fail_closed
def kalman_track(
    measurements: Sequence[float],
    dt: float,
    measurement_variance: float,
    process_accel_variance: float = 0.01,
    initial_state: Optional[Tuple[float, float]] = None,
) -> KalmanTrackResult:
    """Filtro de Kalman CV (posicion/velocidad) con ruido de aceleracion blanco.

    Modelo: F = [[1, dt],[0,1]], Q = sigma_a^2 [[dt^4/4, dt^3/2],[dt^3/2, dt^2]],
    medida de posicion con varianza dada. Estado inicial por defecto de la
    primera medida con velocidad cero y covarianza grande.
    """
    require_finite("kalman_track", locals())
    if dt <= 0 or measurement_variance <= 0 or process_accel_variance < 0:
        raise SignalsError(SignalsStatus.INVALID, "Parametros Kalman invalidos")
    meas = [float(v) for v in measurements]
    if not meas:
        raise SignalsError(SignalsStatus.EMPTY, "Sin medidas")
    if initial_state is None:
        state = [meas[0], 0.0]
        P = [[measurement_variance, 0.0], [0.0, 100.0 * measurement_variance + 1.0]]
    else:
        state = [float(initial_state[0]), float(initial_state[1])]
        P = [[measurement_variance, 0.0], [0.0, measurement_variance]]
    F = [[1.0, dt], [0.0, 1.0]]
    sa2 = process_accel_variance
    Q = [[sa2 * dt ** 4 / 4.0, sa2 * dt ** 3 / 2.0], [sa2 * dt ** 3 / 2.0, sa2 * dt ** 2]]
    positions: List[float] = []
    velocities: List[float] = []
    variances: List[float] = []
    for z in meas:
        # Prediccion (excepto la primera muestra se predice desde el estado inicial igualmente).
        state = [F[0][0] * state[0] + F[0][1] * state[1], F[1][0] * state[0] + F[1][1] * state[1]]
        # P = F P F^T + Q
        FP = [[F[i][0] * P[0][j] + F[i][1] * P[1][j] for j in range(2)] for i in range(2)]
        P = [[sum(FP[i][k] * F[j][k] for k in range(2)) + Q[i][j] for j in range(2)] for i in range(2)]
        # Actualizacion con z = posicion.
        S = P[0][0] + measurement_variance
        K = [P[0][0] / S, P[1][0] / S]
        innov = z - state[0]
        state = [state[0] + K[0] * innov, state[1] + K[1] * innov]
        P = [[P[i][j] - K[i] * P[0][j] for j in range(2)] for i in range(2)]
        positions.append(state[0])
        velocities.append(state[1])
        variances.append(P[0][0])
    return KalmanTrackResult(position=positions, velocity=velocities, position_variance=variances)