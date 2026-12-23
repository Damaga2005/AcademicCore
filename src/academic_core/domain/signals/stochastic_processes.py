# SPDX-License-Identifier: MIT
"""Procesos estocasticos discretos (TRS-1): estimacion, teoria y simulacion sembrada.

Tema: procesos WSS, autocorrelacion/correlacion cruzada estimadas
(sesgada y no sesgada), matrices de covarianza Toeplitz y su
definicion positiva, procesos AR/MA/ARMA reproducibles, PSD teorica,
relacion S_y = |H|^2 S_x y ergodicidad (conjunto frente a temporal).

Toda simulacion aleatoria usa ``random.Random`` con semilla explicita:
mismas entradas -> mismos resultados, y los tests contrastan los
estimadores con la teoria y con intervalos estadisticos.
"""

from __future__ import annotations

import cmath
import math
import random
from dataclasses import dataclass
from functools import lru_cache
from operator import mul
from typing import List, Sequence, Tuple, Union

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.welch import estimate_psd_welch
from academic_core.domain.signals.windows import WindowKind
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed

Number = Union[float, complex]


@dataclass(frozen=True)
class AutocorrelationEstimate:
    """Autocorrelacion estimada sesgada y no sesgada para retardos 0..max_lag."""

    lags: List[int]
    biased: List[float]
    unbiased: List[float]
    remove_mean: bool
    n_samples: int


@dataclass(frozen=True)
class CrossCorrelationEstimate:
    """Correlacion cruzada estimada r_xy[k] para k = -max_lag..max_lag."""

    lags: List[int]
    biased: List[float]
    unbiased: List[float]


@dataclass(frozen=True)
class CovariancePropertiesReport:
    """Propiedades de la matriz Toeplitz de covarianza (caso real)."""

    matrix: List[List[float]]
    eigenvalues: List[float]
    min_eigenvalue: float
    is_positive_semidefinite: bool
    condition_number: float


@dataclass(frozen=True)
class ErgodicityReport:
    """Comparacion conjunto frente a temporal para un proceso estacionario."""

    ensemble_mean: float
    ensemble_variance: float
    temporal_mean_average: float
    temporal_variance_average: float
    theoretical_variance: float
    ensemble_mean_error: float
    temporal_variance_rel_error: float


@dataclass(frozen=True)
class StochasticSceneReport:
    """Escena TRS-1 AR(1): estimadores frente a teoria exacta."""

    a: float
    sigma2: float
    n_samples: int
    seed: int
    autocorr_lags: List[int]
    autocorr_theory: List[float]
    autocorr_biased: List[float]
    autocorr_unbiased: List[float]
    psd_freqs_hz: List[float]
    psd_theory_one_sided: List[float]
    psd_welch_one_sided: List[float]
    covariance: CovariancePropertiesReport
    fm_hz: float


def _check_series(values: Sequence[Number]) -> List[Number]:
    vals = list(values)
    if not vals:
        raise SignalsError(SignalsStatus.EMPTY, "La serie no puede estar vacia")
    return vals


def _mean(vals: Sequence[Number]) -> complex:
    return sum(complex(v) for v in vals) / len(vals)


def estimate_autocorrelation(values: Sequence[Number], max_lag: int, remove_mean: bool = True) -> AutocorrelationEstimate:
    """r^[k] sesgada (1/N) y no sesgada (1/(N-k)) para k = 0..max_lag."""
    require_finite("estimate_autocorrelation", locals())
    vals = _check_series(values)
    n = len(vals)
    if not (0 <= max_lag < n):
        raise SignalsError(SignalsStatus.INVALID, "max_lag debe cumplir 0 <= max_lag < N")
    mu = _mean(vals) if remove_mean else 0.0j
    centered = [complex(v) - mu for v in vals]
    biased: List[float] = []
    unbiased: List[float] = []
    conjugates = [v.conjugate() for v in centered]
    for k in range(max_lag + 1):
        s = sum(map(mul, conjugates, centered[k:]))  # n - k products, i = 0..n-k-1
        # Para series reales el resultado es real; se toma la parte real
        # (la imaginaria es cero por construccion en k=0 y ~0 en general).
        biased.append(float((s / n).real))
        unbiased.append(float((s / (n - k)).real))
    return AutocorrelationEstimate(lags=list(range(max_lag + 1)), biased=biased, unbiased=unbiased, remove_mean=remove_mean, n_samples=n)


@fail_closed
def estimate_cross_correlation(x: Sequence[Number], y: Sequence[Number], max_lag: int, remove_mean: bool = True) -> CrossCorrelationEstimate:
    """r_xy[k] = E[x[n] conj(y[n+k])] estimada, k = -max_lag..max_lag."""
    require_finite("estimate_cross_correlation", locals())
    xs = _check_series(x)
    ys = _check_series(y)
    if len(xs) != len(ys):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "x e y deben tener la misma longitud")
    n = len(xs)
    if not (0 <= max_lag < n):
        raise SignalsError(SignalsStatus.INVALID, "max_lag debe cumplir 0 <= max_lag < N")
    mx = _mean(xs) if remove_mean else 0.0j
    my = _mean(ys) if remove_mean else 0.0j
    xc = [complex(v) - mx for v in xs]
    yc = [complex(v) - my for v in ys]
    lags = list(range(-max_lag, max_lag + 1))
    biased: List[float] = []
    unbiased: List[float] = []
    for k in lags:
        if k >= 0:
            s = sum(xc[i] * yc[i + k].conjugate() for i in range(n - k))
        else:
            s = sum(xc[i - k] * yc[i].conjugate() for i in range(n + k))
        biased.append(float((s / n).real))
        unbiased.append(float((s / (n - abs(k))).real))
    return CrossCorrelationEstimate(lags=lags, biased=biased, unbiased=unbiased)


def toeplitz_covariance_matrix(autocorr_zero_to_lag: Sequence[float]) -> List[List[float]]:
    """R[i][j] = r[|i-j|] (secuencia real; r[0] en la diagonal)."""
    require_finite("toeplitz_covariance_matrix", locals())
    r = list(autocorr_zero_to_lag)
    if not r:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos r[0]")
    n = len(r)
    return [[r[abs(i - j)] for j in range(n)] for i in range(n)]


@engine_entry
def symmetric_eigen_decomposition(matrix: Sequence[Sequence[float]]) -> Tuple[List[float], List[List[float]]]:
    """Autovalores/autovectores de una matriz real simetrica (Jacobi clasico).

    Devuelve (valores ordenados de mayor a menor, vectores como filas:
    ``vectors[i]`` es el autovector unitario asociado a ``values[i]``).
    """
    n = len(matrix)
    if n == 0 or any(len(row) != n for row in matrix):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "La matriz debe ser cuadrada no vacia")
    a = [[float(matrix[i][j]) for j in range(n)] for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if abs(a[i][j] - a[j][i]) > 1e-9 * max(1.0, abs(a[i][j])):
                raise SignalsError(SignalsStatus.INVALID, "La matriz debe ser simetrica")
            a[j][i] = a[i][j]
    v = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for _sweep in range(100):
        off = math.sqrt(sum(a[i][j] ** 2 for i in range(n) for j in range(n) if i != j))
        if off < 1e-14:
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                apq = a[p][q]
                if abs(apq) < 1e-300:
                    continue
                theta = (a[q][q] - a[p][p]) / (2.0 * apq)
                t = (1.0 if theta >= 0 else -1.0) / (abs(theta) + math.sqrt(theta * theta + 1.0))
                c = 1.0 / math.sqrt(t * t + 1.0)
                s = t * c
                for k in range(n):
                    akp = a[k][p]
                    akq = a[k][q]
                    a[k][p] = c * akp - s * akq
                    a[k][q] = s * akp + c * akq
                for k in range(n):
                    apk = a[p][k]
                    aqk = a[q][k]
                    a[p][k] = c * apk - s * aqk
                    a[q][k] = s * apk + c * aqk
                for k in range(n):
                    vkp = v[k][p]
                    vkq = v[k][q]
                    v[k][p] = c * vkp - s * vkq
                    v[k][q] = s * vkp + c * vkq
    values = [a[i][i] for i in range(n)]
    order = sorted(range(n), key=lambda i: -values[i])
    sorted_values = [values[i] for i in order]
    vectors = [[v[row][i] for row in range(n)] for i in order]
    return sorted_values, vectors


@fail_closed
def covariance_properties(autocorr_zero_to_lag: Sequence[float]) -> CovariancePropertiesReport:
    """Toeplitz + autovalores: definicion positiva y condicionamiento."""
    require_finite("covariance_properties", locals())
    mat = toeplitz_covariance_matrix(autocorr_zero_to_lag)
    values, _vecs = symmetric_eigen_decomposition(mat)
    lo = min(values)
    hi = max(values)
    cond = float("inf") if lo <= 0 else hi / lo
    return CovariancePropertiesReport(
        matrix=mat,
        eigenvalues=values,
        min_eigenvalue=lo,
        is_positive_semidefinite=lo >= -1e-9 * max(1.0, abs(hi)),
        condition_number=cond,
    )


@fail_closed
def generate_ar1_process(a: float, sigma: float, n_samples: int, seed: int, burn_in: int = 200) -> List[float]:
    """AR(1) estacionario: x[n] = a x[n-1] + w[n], w ~ N(0, sigma^2)."""
    require_finite("generate_ar1_process", locals())
    if abs(a) >= 1.0:
        raise SignalsError(SignalsStatus.INVALID, "AR(1) estacionario requiere |a| < 1")
    if sigma < 0 or n_samples <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma >= 0 y n_samples >= 1 requeridos")
    if seed is None or n_samples > 100_000:  # not reproducible, or too long to keep
        return list(_ar1_samples.__wrapped__(a, sigma, n_samples, seed, burn_in))
    return list(_ar1_samples(a, sigma, n_samples, seed, burn_in))


@lru_cache(maxsize=4, typed=True)  # one click asks for the same series several times
def _ar1_samples(a, sigma, n_samples, seed, burn_in) -> tuple:
    rng = random.Random(seed)
    x = 0.0
    out: List[float] = []
    for i in range(burn_in + n_samples):
        x = a * x + rng.gauss(0.0, sigma)
        if i >= burn_in:
            out.append(x)
    return tuple(out)


@fail_closed
def generate_ma_process(b: Sequence[float], sigma: float, n_samples: int, seed: int) -> List[float]:
    """MA(q): x[n] = sum_k b[k] w[n-k], b[0] coeficiente del termino actual."""
    require_finite("generate_ma_process", locals())
    if not b:
        raise SignalsError(SignalsStatus.EMPTY, "b no puede estar vacio")
    if sigma < 0 or n_samples <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma >= 0 y n_samples >= 1 requeridos")
    rng = random.Random(seed)
    q = len(b) - 1
    w = [rng.gauss(0.0, sigma) for _ in range(n_samples + q)]
    return [sum(b[k] * w[n + q - k] for k in range(q + 1)) for n in range(n_samples)]


@fail_closed
def generate_arma_process(a: Sequence[float], b: Sequence[float], sigma: float, n_samples: int, seed: int, burn_in: int = 500) -> List[float]:
    """ARMA: x[n] = -sum_{i>=1} a[i] x[n-i] + sum_k b[k] w[n-k] (a[0]=1)."""
    require_finite("generate_arma_process", locals())
    if not a or a[0] == 0:
        raise SignalsError(SignalsStatus.INVALID, "a debe ser no vacio con a[0] != 0")
    if not b:
        raise SignalsError(SignalsStatus.EMPTY, "b no puede estar vacio")
    if sigma < 0 or n_samples <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma >= 0 y n_samples >= 1 requeridos")
    # A(z) X = B(z) W con a[0] cualquiera: se normalizan a y b por a[0]. Corregido el
    # 2026-12-20 (SIG-GAP-04): antes solo se dividía a, y con a[0] != 1 el proceso salía
    # escalado por a[0].
    aa = [v / a[0] for v in a]
    bb = [v / a[0] for v in b]
    rng = random.Random(seed)
    total = burn_in + n_samples
    w = [rng.gauss(0.0, sigma) for _ in range(total)]
    x = [0.0] * total
    for n in range(total):
        val = sum(bb[k] * w[n - k] for k in range(len(bb)) if n - k >= 0)
        val -= sum(aa[i] * x[n - i] for i in range(1, len(aa)) if n - i >= 0)
        x[n] = val
    return x[burn_in:]


@fail_closed
def theoretical_autocorrelation_ar1(a: float, sigma2: float, max_lag: int) -> List[float]:
    """r[k] = sigma^2/(1-a^2) * a^|k|."""
    require_finite("theoretical_autocorrelation_ar1", locals())
    if abs(a) >= 1.0:
        raise SignalsError(SignalsStatus.INVALID, "AR(1) estacionario requiere |a| < 1")
    var = sigma2 / (1.0 - a * a)
    return [var * (a ** k) for k in range(max_lag + 1)]


def _freq_response_poly(coeffs: Sequence[float], F: float) -> complex:
    """H(e^{j2piF}) = sum_k coeffs[k] e^{-j2piF k} (convencion a[0]=1)."""
    acc = 0.0j
    for k, c in enumerate(coeffs):
        acc += c * cmath.exp(complex(0.0, -2.0 * math.pi * F * k))
    return acc


@fail_closed
def theoretical_psd_ar1(a: float, sigma2: float, freqs_norm: Sequence[float]) -> List[float]:
    """S(F) = sigma^2 / |1 - a e^{-j2piF}|^2 (bilateral, por ciclo/muestra)."""
    require_finite("theoretical_psd_ar1", locals())
    out = []
    for F in freqs_norm:
        den = abs(_freq_response_poly([1.0, -a], F)) ** 2
        out.append(sigma2 / den)
    return out


@fail_closed
def theoretical_psd_ma(b: Sequence[float], sigma2: float, freqs_norm: Sequence[float]) -> List[float]:
    """S(F) = sigma^2 |B(e^{j2piF})|^2."""
    require_finite("theoretical_psd_ma", locals())
    return [sigma2 * abs(_freq_response_poly(list(b), F)) ** 2 for F in freqs_norm]


def _normalize_arma(b: Sequence[float], a: Sequence[float]) -> tuple:
    """(a, b) divided by a[0]; an empty ``a`` means 1. Until 2026-12-22 only ``a`` was divided."""
    if not a:
        return [1.0], list(b)
    if a[0] == 0:
        raise SignalsError(SignalsStatus.INVALID, "a[0] no puede ser cero")
    return [v / a[0] for v in a], [v / a[0] for v in b]


@fail_closed
def theoretical_psd_arma(a: Sequence[float], b: Sequence[float], sigma2: float, freqs_norm: Sequence[float]) -> List[float]:
    """S(F) = sigma^2 |B|^2 / |A|^2 con A en convencion z^-1 (a[0]=1)."""
    require_finite("theoretical_psd_arma", locals())
    aa, bb = _normalize_arma(b, a)
    out = []
    for F in freqs_norm:
        den = abs(_freq_response_poly(aa, F)) ** 2
        out.append(sigma2 * abs(_freq_response_poly(bb, F)) ** 2 / den)
    return out


def output_psd_from_filter(freqs_norm: Sequence[float], input_psd: Sequence[float], b: Sequence[float], a: Sequence[float]) -> List[float]:
    """S_y(F) = |H(e^{j2piF})|^2 S_x(F) para un LTI discreto (b, a)."""
    require_finite("output_psd_from_filter", locals())
    if len(freqs_norm) != len(input_psd):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "freqs_norm e input_psd deben tener igual longitud")
    aa, bb = _normalize_arma(b, a)
    out = []
    for F, sx in zip(freqs_norm, input_psd):
        H = _freq_response_poly(bb, F) / _freq_response_poly(aa, F)
        out.append(abs(H) ** 2 * sx)
    return out


@fail_closed
def ergodicity_report(a: float, sigma: float, n_samples: int, n_realizations: int, seed: int) -> ErgodicityReport:
    """Conjunto (a tiempo fijo) frente a temporal (media sobre realizaciones)."""
    require_finite("ergodicity_report", locals())
    if n_realizations < 2 or n_samples < 2:
        raise SignalsError(SignalsStatus.INVALID, "Se necesitan >= 2 realizaciones y >= 2 muestras")
    series = [generate_ar1_process(a, sigma, n_samples, seed + i) for i in range(n_realizations)]
    mid = n_samples // 2
    ens_values = [s[mid] for s in series]
    ens_mean = sum(ens_values) / len(ens_values)
    ens_var = sum((v - ens_mean) ** 2 for v in ens_values) / len(ens_values)
    temp_means = [sum(s) / len(s) for s in series]
    temp_vars = []
    for s, mu_t in zip(series, temp_means):
        temp_vars.append(sum((v - mu_t) ** 2 for v in s) / len(s))
    theo_var = sigma * sigma / (1.0 - a * a)
    temp_mean_avg = sum(temp_means) / len(temp_means)
    temp_var_avg = sum(temp_vars) / len(temp_vars)
    return ErgodicityReport(
        ensemble_mean=ens_mean,
        ensemble_variance=ens_var,
        temporal_mean_average=temp_mean_avg,
        temporal_variance_average=temp_var_avg,
        theoretical_variance=theo_var,
        ensemble_mean_error=abs(ens_mean),
        temporal_variance_rel_error=abs(temp_var_avg - theo_var) / theo_var if theo_var > 0 else 0.0,
    )


@fail_closed
def stochastic_scene_ar1(a: float, sigma: float, n_samples: int = 8192, seed: int = 12345, max_lag: int = 10, fm_hz: float = 1000.0) -> StochasticSceneReport:
    """Escena completa AR(1): generacion, estimacion, teoria, Welch y covarianza."""
    require_finite("stochastic_scene_ar1", locals(), positive=("fm_hz",))
    if n_samples < 256:
        raise SignalsError(SignalsStatus.INVALID, "La escena requiere n_samples >= 256")
    values = generate_ar1_process(a, sigma, n_samples, seed)
    est = estimate_autocorrelation(values, max_lag, remove_mean=True)
    theory = theoretical_autocorrelation_ar1(a, sigma * sigma, max_lag)
    cov = covariance_properties(theory)
    sig = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0 / fm_hz, count=len(values), unit="s"),
        values=tuple(values),
        fm=fm_hz,
        name="ar1_scene",
    )
    seg = 256 if n_samples >= 256 else 64
    welch = estimate_psd_welch(sig, segment_length=seg, window_kind=WindowKind.HANN)
    freqs_norm = [f / fm_hz for f in welch.freqs_hz]
    s_theory = theoretical_psd_ar1(a, sigma * sigma, freqs_norm)
    # Bilateral por ciclo/muestra -> unilateral por Hz: x2/fm (interior).
    s_theory_1sided = []
    for i, s in enumerate(s_theory):
        factor = 1.0 if i in (0, len(s_theory) - 1) else 2.0
        s_theory_1sided.append(factor * s / fm_hz)
    return StochasticSceneReport(
        a=a,
        sigma2=sigma * sigma,
        n_samples=n_samples,
        seed=seed,
        autocorr_lags=est.lags,
        autocorr_theory=theory,
        autocorr_biased=est.biased,
        autocorr_unbiased=est.unbiased,
        psd_freqs_hz=list(welch.freqs_hz),
        psd_theory_one_sided=s_theory_1sided,
        psd_welch_one_sided=list(welch.psd_v2_per_hz),
        covariance=cov,
        fm_hz=fm_hz,
    )