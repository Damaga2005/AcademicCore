# SPDX-License-Identifier: MIT
"""Filtrado adaptativo (TRS-5): LMS, NLMS y RLS con analisis de convergencia.

Tema: algoritmos LMS/NLMS/RLS implementados muestra a muestra,
cotas de estabilidad del paso, misadjustment teorico, curvas de
aprendizaje, identificacion de sistemas, cancelacion de ruido/eco y
seguimiento de cambios, todo contrastado contra la solucion de Wiener
(soluciones empiricas de ``wiener_filtering``) y contra la teoria.
Sin librerias externas obligatorias; determinista salvo el ruido de
entrada que genera quien llama (semilla en origen).
"""

from __future__ import annotations

from operator import mul
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.stochastic_processes import symmetric_eigen_decomposition
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


@dataclass(frozen=True)
class AdaptiveFilterResult:
    """Salida de un filtro adaptativo muestra a muestra."""

    coeffs_final: List[float]
    output: List[float]
    error: List[float]
    algorithm: str
    step_size: float
    filter_len: int
    weight_snapshots: List[List[float]]  # coeficientes cada snapshot_every muestras


def _regressor(x: Sequence[float], n: int, L: int) -> List[float]:
    """u[n] = [x[n], x[n-1], ..., x[n-L+1]] con ceros fuera de rango."""
    return [float(x[n - k]) if n - k >= 0 else 0.0 for k in range(L)]


def lms_filter(
    x: Sequence[float],
    d: Sequence[float],
    filter_len: int,
    step_size: float,
    algorithm: str = "lms",
    initial_coeffs: Optional[Sequence[float]] = None,
    snapshot_every: int = 0,
) -> AdaptiveFilterResult:
    """LMS / NLMS muestra a muestra.

    NLMS: w += mu * e * u / (||u||^2 + eps), estable para 0 < mu < 2.
    LMS: w += mu * e * u (mu debe cumplir 0 < mu < 2/lambda_max(R)).
    """
    require_finite("lms_filter", locals())
    algo = algorithm.lower().strip()
    if algo not in ("lms", "nlms"):
        raise SignalsError(SignalsStatus.INVALID, "algorithm debe ser 'lms' o 'nlms'")
    if filter_len < 1 or len(x) != len(d) or not x:
        raise SignalsError(SignalsStatus.INVALID, "filter_len >= 1 y series alineadas no vacias requeridas")
    if step_size <= 0:
        raise SignalsError(SignalsStatus.INVALID, "step_size debe ser > 0")
    if algo == "nlms" and step_size >= 2.0:
        raise SignalsError(SignalsStatus.INVALID, "NLMS requiere 0 < mu < 2")
    w = [float(v) for v in initial_coeffs] if initial_coeffs is not None else [0.0] * filter_len
    if len(w) != filter_len:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "initial_coeffs debe tener filter_len coeficientes")
    from academic_core.domain.signals.backend import backend

    n_samples = len(x)
    if backend.has_numpy and n_samples >= 32:
        import numpy as np  # type: ignore

        L = filter_len
        w_np = np.array(w, dtype=float)
        x_pad = np.empty(n_samples + L - 1, dtype=float)
        x_pad[:L - 1] = 0.0
        x_pad[L - 1:] = np.asarray(x, dtype=float)
        d_arr = np.asarray(d, dtype=float)
        y_np = np.empty(n_samples, dtype=float)
        e_np = np.empty(n_samples, dtype=float)
        snapshots: List[List[float]] = []
        is_nlms = algo == "nlms"
        for n in range(n_samples):
            # u[k] = x[n - k] for k = 0..L-1
            u = x_pad[n + L - 1:n - 1 if n > 0 else None:-1]
            yv = float(w_np.dot(u))
            e = float(d_arr[n]) - yv
            y_np[n] = yv
            e_np[n] = e
            gain = (step_size / (float(u.dot(u)) + 1e-12)) if is_nlms else step_size
            w_np += (gain * e) * u
            if snapshot_every and (n + 1) % snapshot_every == 0:
                snapshots.append(w_np.tolist())
        return AdaptiveFilterResult(
            coeffs_final=w_np.tolist(), output=y_np.tolist(), error=e_np.tolist(),
            algorithm=algo, step_size=step_size, filter_len=filter_len, weight_snapshots=snapshots,
        )

    y_out: List[float] = []
    err: List[float] = []
    snapshots = []
    for n in range(n_samples):
        u = _regressor(x, n, filter_len)
        yv = sum(map(mul, w, u))
        e = float(d[n]) - yv
        y_out.append(yv)
        err.append(e)
        if algo == "nlms":
            denom = sum(map(mul, u, u)) + 1e-12
            gain = step_size / denom
        else:
            gain = step_size
        for k in range(filter_len):
            w[k] += gain * e * u[k]
        if snapshot_every and (n + 1) % snapshot_every == 0:
            snapshots.append(w[:])
    return AdaptiveFilterResult(coeffs_final=w, output=y_out, error=err, algorithm=algo, step_size=step_size, filter_len=filter_len, weight_snapshots=snapshots)


def rls_filter(
    x: Sequence[float],
    d: Sequence[float],
    filter_len: int,
    forgetting_factor: float = 0.995,
    initial_inverse_cov: float = 100.0,
    initial_coeffs: Optional[Sequence[float]] = None,
) -> AdaptiveFilterResult:
    """RLS recursivo: P matriz de covarianza inversa, lambda factor de olvido."""
    lam = forgetting_factor
    if not (0.0 < lam <= 1.0):
        raise SignalsError(SignalsStatus.INVALID, "forgetting_factor debe estar en (0, 1]")
    if filter_len < 1 or len(x) != len(d) or not x:
        raise SignalsError(SignalsStatus.INVALID, "filter_len >= 1 y series alineadas no vacias requeridas")
    L = filter_len
    w = [float(v) for v in initial_coeffs] if initial_coeffs is not None else [0.0] * L
    if len(w) != L:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "initial_coeffs debe tener filter_len coeficientes")

    from academic_core.domain.signals.backend import backend

    n_samples = len(x)
    if backend.has_numpy and n_samples >= 32:
        import numpy as np  # type: ignore

        w_np = np.array(w, dtype=float)
        P_np = np.eye(L, dtype=float) * float(initial_inverse_cov)
        x_pad = np.empty(n_samples + L - 1, dtype=float)
        x_pad[:L - 1] = 0.0
        x_pad[L - 1:] = np.asarray(x, dtype=float)
        d_arr = np.asarray(d, dtype=float)
        y_np = np.empty(n_samples, dtype=float)
        e_np = np.empty(n_samples, dtype=float)
        inv_lam = 1.0 / lam
        for n in range(n_samples):
            u = x_pad[n + L - 1:n - 1 if n > 0 else None:-1]
            yv = float(w_np.dot(u))
            e = float(d_arr[n]) - yv
            y_np[n] = yv
            e_np[n] = e
            Pu = P_np @ u
            denom = lam + float(u.dot(Pu))
            if denom <= 0.0:
                raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Denominador RLS no positivo")
            gain = Pu / denom
            w_np += gain * e
            P_np = (P_np - np.outer(gain, Pu)) * inv_lam
            P_np = 0.5 * (P_np + P_np.T)
        return AdaptiveFilterResult(
            coeffs_final=w_np.tolist(), output=y_np.tolist(), error=e_np.tolist(),
            algorithm="rls", step_size=lam, filter_len=filter_len, weight_snapshots=[],
        )

    P = [[initial_inverse_cov if i == j else 0.0 for j in range(L)] for i in range(L)]
    y_out: List[float] = []
    err: List[float] = []
    for n in range(n_samples):
        u = _regressor(x, n, filter_len)
        yv = sum(map(mul, w, u))
        e = float(d[n]) - yv
        y_out.append(yv)
        err.append(e)
        # k = P u / (lam + u^T P u)
        Pu = [sum(map(mul, row, u)) for row in P]
        denom = lam + sum(map(mul, u, Pu))
        if denom <= 0:
            raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Denominador RLS no positivo")
        gain = [v / denom for v in Pu]
        for i in range(L):
            w[i] += gain[i] * e
        # P = (P - k u^T P) / lam, simetrizada para evitar deriva numerica
        for i in range(L):
            row, gi, qi = P[i], gain[i], Pu[i]
            row[i] = (row[i] - gi * qi) / lam
            for j in range(i + 1, L):
                other = P[j]
                row[j] = other[i] = 0.5 * ((row[j] - gi * Pu[j]) / lam + (other[i] - gain[j] * qi) / lam)
    return AdaptiveFilterResult(coeffs_final=w, output=y_out, error=err, algorithm="rls", step_size=lam, filter_len=filter_len, weight_snapshots=[])


@engine_entry
def lms_stability_bound(covariance: Sequence[Sequence[float]]) -> Tuple[float, float]:
    """(mu_max_media, mu_practico): 2/lambda_max y 2/tr(R) (rapida)."""
    values, _vecs = symmetric_eigen_decomposition([list(row) for row in covariance])
    lam_max = max(values)
    tr = sum(float(covariance[i][i]) for i in range(len(covariance)))
    if lam_max <= 0 or tr <= 0:
        raise SignalsError(SignalsStatus.INVALID, "La covarianza debe ser definida positiva")
    return 2.0 / lam_max, (2.0 / tr if tr > 0 else float("inf"))


@fail_closed
def lms_misadjustment(mu: float, covariance: Sequence[Sequence[float]]) -> float:
    """Misadjustment LMS (aprox. clasica): M ~ mu*tr(R) / (2 - mu*tr(R))."""
    require_finite("lms_misadjustment", locals())
    tr = sum(float(covariance[i][i]) for i in range(len(covariance)))
    denom = 2.0 - mu * tr
    if denom <= 0:
        raise SignalsError(SignalsStatus.INVALID, "mu fuera del rango de estabilidad en media")
    return mu * tr / denom


def nlms_misadjustment(mu: float) -> float:
    """Misadjustment NLMS: M ~ mu / (2 - mu)."""
    if not (0.0 < mu < 2.0):
        raise SignalsError(SignalsStatus.INVALID, "NLMS requiere 0 < mu < 2")
    return mu / (2.0 - mu)


@fail_closed
def learning_curve_mse(errors: Sequence[float], window: int = 128) -> List[float]:
    """MSE suavizada por ventana deslizante (media de e^2 en cada ventana)."""
    require_finite("learning_curve_mse", locals())
    if window < 1:
        raise SignalsError(SignalsStatus.INVALID, "window debe ser >= 1")
    sq = [float(e) * float(e) for e in errors]
    out: List[float] = []
    acc = 0.0
    for i, v in enumerate(sq):
        acc += v
        if i >= window:
            acc -= sq[i - window]
            out.append(acc / window)
        else:
            out.append(acc / (i + 1))
    return out


def steady_state_mse(errors: Sequence[float], tail: int) -> float:
    """MSE de régimen permanente: media de e^2 en las ultimas ``tail`` muestras.

    Added 2026-12-19 (SIG-GAP-03: la pestaña Wiener lo calculaba a mano).
    """
    require_finite("steady_state_mse", locals())
    if int(tail) != tail or tail < 1:
        raise SignalsError(SignalsStatus.INVALID, "tail debe ser un entero >= 1")
    errs = [float(e) for e in errors]
    if len(errs) < tail:
        raise SignalsError(SignalsStatus.INVALID, "hay menos muestras de error que tail")
    seg = errs[-int(tail):]
    return sum(e * e for e in seg) / len(seg)


def estimate_convergence_time(mse_curve: Sequence[float], steady_state: float, tolerance_fraction: float = 0.1) -> int:
    """Primera muestra desde la que la curva queda dentro de la tolerancia final."""
    require_finite("estimate_convergence_time", locals())
    if not mse_curve:
        raise SignalsError(SignalsStatus.EMPTY, "Curva vacia")
    thr = steady_state * (1.0 + tolerance_fraction)
    for i in range(len(mse_curve) - 1, -1, -1):
        if mse_curve[i] > thr:
            return i + 1
    return 0


@engine_entry
def adaptive_system_identification(
    x: Sequence[float],
    d: Sequence[float],
    filter_len: int,
    step_size: float = 0.2,
    algorithm: str = "nlms",
) -> AdaptiveFilterResult:
    """Identifica la planta desconocida que genera d desde x (misma API LMS)."""
    return lms_filter(x, d, filter_len, step_size, algorithm=algorithm)


@engine_entry
def adaptive_noise_cancellation(
    primary: Sequence[float],
    reference: Sequence[float],
    filter_len: int,
    step_size: float = 0.2,
    algorithm: str = "nlms",
) -> AdaptiveFilterResult:
    """Cancela el ruido del primario usando la referencia (salida = error)."""
    return lms_filter(reference, primary, filter_len, step_size, algorithm=algorithm)


@fail_closed
def coefficient_misalignment(coeffs: Sequence[float], true_coeffs: Sequence[float]) -> float:
    """||w - h||^2 / ||h||^2 (desalineacion de coeficientes)."""
    require_finite("coefficient_misalignment", locals())
    if len(coeffs) != len(true_coeffs) or not true_coeffs:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Coeficientes y verdad con igual longitud no nula")
    num = sum((float(a) - float(b)) ** 2 for a, b in zip(coeffs, true_coeffs))
    den = sum(float(b) ** 2 for b in true_coeffs)
    return num / den if den > 0 else float("inf")