# SPDX-License-Identifier: MIT
"""MSE error surface J(w) of a linear estimator and its contours (SIG-GAP-01).

For a filter w (regressors x[n], x[n-1], ...) with input autocorrelation
matrix R, cross-correlation p = E[x d] and r_dd = E[d²]:

    J(w) = r_dd - 2 pᵀ w + wᵀ R w ,   minimum J_min at w_o = R⁻¹ p.

For two taps the level sets J(w) = c (c > J_min) are ellipses centred at w_o
with semi-axes sqrt((c - J_min)/λ_i) along the eigenvectors v_i of R
(closed form; no grid/marching squares). Added for the §19.2 «superficies de
error» plot (contours of J(w) with the LMS trajectory).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.parameter_estimation import solve_linear_system
from academic_core.domain.signals.stochastic_processes import symmetric_eigen_decomposition
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


@dataclass(frozen=True)
class ErrorContour:
    level: float                         # J value of the contour
    points: List[Tuple[float, float]]    # closed ellipse (w0, w1), first point repeated at the end


@dataclass(frozen=True)
class ErrorSurface:
    w_opt: Tuple[float, float]
    j_min: float
    eigenvalues: Tuple[float, float]
    contours: List[ErrorContour]


def wiener_cost(w: Sequence[float], R: Sequence[Sequence[float]], p: Sequence[float], r_dd: float) -> float:
    """J(w) = r_dd - 2 pᵀw + wᵀRw."""
    require_finite("wiener_cost", locals())
    n = len(w)
    if len(p) != n or len(R) != n or any(len(row) != n for row in R):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "w, p y R deben tener dimensiones coherentes")
    quad = sum(w[i] * R[i][j] * w[j] for i in range(n) for j in range(n))
    return float(r_dd) - 2.0 * sum(p[i] * w[i] for i in range(n)) + quad


def error_surface_contours(R: Sequence[Sequence[float]], p: Sequence[float], r_dd: float,
                           levels: Sequence[float], num_points: int = 128) -> ErrorSurface:
    """Contours J(w) = level of a 2-tap MSE surface (closed-form ellipses).

    ``R`` must be symmetric positive definite. Levels ≤ J_min have no contour
    and are omitted (not clamped).
    """
    require_finite("error_surface_contours", locals())
    if len(p) != 2 or len(R) != 2 or any(len(row) != 2 for row in R):
        raise SignalsError(SignalsStatus.INVALID, "La superficie de error se dibuja para 2 coeficientes")
    if abs(R[0][1] - R[1][0]) > 1e-12 * max(1.0, abs(R[0][1])):
        raise SignalsError(SignalsStatus.INVALID, "R debe ser simétrica")
    if num_points < 8:
        raise SignalsError(SignalsStatus.INVALID, "num_points debe ser >= 8")
    vals, vecs = symmetric_eigen_decomposition([[float(v) for v in row] for row in R])
    if min(vals) <= 0:
        raise SignalsError(SignalsStatus.INVALID, "R debe ser definida positiva")
    w_o = solve_linear_system([[float(v) for v in row] for row in R], [float(v) for v in p])
    j_min = float(r_dd) - (p[0] * w_o[0] + p[1] * w_o[1])
    contours: List[ErrorContour] = []
    for c in levels:
        if not math.isfinite(c) or c <= j_min:
            continue
        a0 = math.sqrt((c - j_min) / vals[0])
        a1 = math.sqrt((c - j_min) / vals[1])
        pts = []
        for k in range(num_points):
            t = 2.0 * math.pi * k / num_points
            u0, u1 = a0 * math.cos(t), a1 * math.sin(t)
            pts.append((w_o[0] + u0 * vecs[0][0] + u1 * vecs[1][0], w_o[1] + u0 * vecs[0][1] + u1 * vecs[1][1]))
        pts.append(pts[0])  # closed exactly
        contours.append(ErrorContour(level=float(c), points=pts))
    return ErrorSurface(w_opt=(w_o[0], w_o[1]), j_min=j_min, eigenvalues=(vals[0], vals[1]), contours=contours)


@fail_closed
def sample_mse_statistics(x: Sequence[float], d: Sequence[float], n_taps: int):
    """(R, p, r_dd) estimated from data with the same conventions as
    ``wiener_filtering.design_wiener_filter``: means removed, aligned samples
    t = L-1 .. N-1, averages over those samples. Hence the surface minimum is
    that filter's coefficients and J(w_o) its empirical MMSE."""
    require_finite("sample_mse_statistics", locals())
    if n_taps < 1 or len(x) != len(d) or len(x) <= n_taps:
        raise SignalsError(SignalsStatus.INVALID, "n_taps >= 1 y series alineadas con N > L requeridas")
    n = len(x)
    mx = sum(float(v) for v in x) / n
    md = sum(float(v) for v in d) / n
    xc = [float(v) - mx for v in x]
    dc = [float(v) - md for v in d]
    idx = range(n_taps - 1, n)
    m = float(len(idx))
    R = [[sum(xc[t - i] * xc[t - j] for t in idx) / m for j in range(n_taps)] for i in range(n_taps)]
    p = [sum(xc[t - k] * dc[t] for t in idx) / m for k in range(n_taps)]
    r_dd = sum(dc[t] * dc[t] for t in idx) / m
    return R, p, r_dd


@engine_entry
def autocorrelation_mse_statistics(r: Sequence[float], input_lags: Sequence[int], target_lead: int):
    """(R, p, r_dd) of a linear predictor of a real WSS process u(n) from its
    autocorrelation: regressors u(n - input_lags[i]), desired d = u(n + target_lead).

    ``r`` lists r(0), r(1), ..., r(K); r(-k) = r(k) and r(k) = 0 for k > K
    (an MA-type sequence given by its non-zero lags). Then
    R[i][j] = r(lag_i - lag_j), p[i] = E[u(n - lag_i) u(n + lead)] = r(lead + lag_i),
    r_dd = r(0). Added (2026-12-19) so an exercise stated by r(k) and the
    filter inputs is solved by the engine (rule 11), not by the test."""
    if not r or any(not math.isfinite(float(v)) for v in r):
        raise SignalsError(SignalsStatus.INVALID, "r debe ser una lista finita no vacía (r(0), r(1), ...)")
    if float(r[0]) <= 0:
        raise SignalsError(SignalsStatus.INVALID, "r(0) debe ser > 0")
    if not input_lags or len(set(input_lags)) != len(input_lags):
        raise SignalsError(SignalsStatus.INVALID, "input_lags debe ser no vacío y sin repeticiones")

    def rk(k: int) -> float:
        k = abs(int(k))
        return float(r[k]) if k < len(r) else 0.0

    R = [[rk(li - lj) for lj in input_lags] for li in input_lags]
    p = [rk(target_lead + li) for li in input_lags]
    return R, p, rk(0)

