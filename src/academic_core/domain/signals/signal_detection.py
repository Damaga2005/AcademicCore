# SPDX-License-Identifier: MIT
"""Deteccion de senales conocidas (TRS-2): MAP/ML, ROC, ruido coloreado, energia.

Tema: deteccion binaria y M-aria de senales conocidas en AWGN (real,
discreto), probabilidades analiticas exactas (Pd, Pfa, Pm, Pe), umbral
optimo con prioridades y costes, curva ROC analitica, deteccion en
ruido coloreado por blanqueo de Cholesky, detector de energia no
coherente (chi-cuadrado central/no central) y validacion Monte Carlo
sembrada contra la teoria.

Modelo: x = s_i + w, w real con varianza sigma^2 por muestra
(o covarianza R en el caso coloreado). Sin librerias externas.
"""

from __future__ import annotations

import math
import random
import statistics
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.gaussian_q import q_func
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed

_NORM = statistics.NormalDist()


def q_inverse(prob: float) -> float:
    """Inversa de la funcion Q: x tal que Q(x) = prob."""
    if not (0.0 < prob < 1.0):
        raise SignalsError(SignalsStatus.INVALID, "prob debe estar en (0, 1)")
    return _NORM.inv_cdf(1.0 - prob)


@dataclass(frozen=True)
class BinaryDetectionResult:
    """Decision binaria con estadistico suficiente y LLR."""

    decision: int  # 0 (H0) o 1 (H1)
    statistic_z: float
    threshold_z: float
    log_likelihood_ratio: float
    threshold_log_ratio: float
    distance_squared: float


@dataclass(frozen=True)
class BinaryPerformanceReport:
    """Prestaciones analiticas exactas del detector binario optimo."""

    threshold_z: float
    threshold_log_ratio: float
    pd: float
    pfa: float
    pm: float
    pe: float
    distance_squared: float
    sigma: float


@dataclass(frozen=True)
class MaryDetectionResult:
    """Decision M-aria MAP/ML con puntuaciones (log-posterior salvo constante)."""

    decision_index: int
    scores: List[float]
    priors: List[float]
    sigma: float


@dataclass(frozen=True)
class MonteCarloDetectionReport:
    """Matriz de confusion y aciertos por hipotesis (simulacion sembrada)."""

    confusion: List[List[int]]  # filas: verdad, columnas: decision
    n_trials_per_hypothesis: int
    seed: int
    correct_probability_per_hypothesis: List[float]
    overall_correct_probability: float


@dataclass(frozen=True)
class RocPoint:
    threshold_z: float
    pd: float
    pfa: float


def _validate_pair(x: Sequence[float], s0: Sequence[float], s1: Sequence[float], sigma: float) -> Tuple[List[float], List[float], List[float]]:
    if sigma <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma debe ser > 0")
    if not (len(x) == len(s0) == len(s1)) or len(x) == 0:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "x, s0 y s1 deben tener igual longitud no nula")
    return [float(v) for v in x], [float(v) for v in s0], [float(v) for v in s1]


def _dist2(a: Sequence[float], b: Sequence[float]) -> float:
    return sum((float(u) - float(v)) ** 2 for u, v in zip(a, b))


def _optimal_log_ratio(prior1: float, cost_false_alarm: float = 1.0, cost_miss: float = 1.0) -> float:
    if not (0.0 < prior1 < 1.0):
        raise SignalsError(SignalsStatus.INVALID, "prior1 debe estar en (0, 1)")
    if cost_false_alarm <= 0 or cost_miss <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Los costes deben ser > 0")
    return math.log(((1.0 - prior1) * cost_false_alarm) / (prior1 * cost_miss))


@fail_closed
def binary_known_signal_detector(
    x: Sequence[float],
    s0: Sequence[float],
    s1: Sequence[float],
    sigma: float,
    prior1: float = 0.5,
    cost_false_alarm: float = 1.0,
    cost_miss: float = 1.0,
) -> BinaryDetectionResult:
    """Detector optimo binario: decide H1 si ln Lambda(x) > ln((P0 C10)/(P1 C01)).

    Estadistico: z = 2 (s1-s0).x - (||s1||^2 - ||s0||^2); ln Lambda = z/sigma^2.
    Bajo H0, z ~ N(-d^2, 4 sigma^2 d^2); bajo H1, z ~ N(+d^2, 4 sigma^2 d^2),
    con d^2 = ||s1-s0||^2.
    """
    require_finite("binary_known_signal_detector", locals())
    xv, s0v, s1v = _validate_pair(x, s0, s1, sigma)
    gamma = _optimal_log_ratio(prior1, cost_false_alarm, cost_miss)
    d2 = _dist2(s1v, s0v)
    if d2 <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Senales identicas: distancia nula, deteccion imposible")
    z = 2.0 * sum((b - a) * v for a, b, v in zip(s0v, s1v, xv)) - (sum(v * v for v in s1v) - sum(v * v for v in s0v))
    llr = z / (sigma * sigma)
    return BinaryDetectionResult(
        decision=1 if llr > gamma else 0,
        statistic_z=z,
        threshold_z=gamma * sigma * sigma,
        log_likelihood_ratio=llr,
        threshold_log_ratio=gamma,
        distance_squared=d2,
    )


@engine_entry
def binary_performance_analytic(
    s0: Sequence[float],
    s1: Sequence[float],
    sigma: float,
    prior1: float = 0.5,
    cost_false_alarm: float = 1.0,
    cost_miss: float = 1.0,
) -> BinaryPerformanceReport:
    """Pd/Pfa/Pm/Pe exactas para el detector optimo binario."""
    if sigma <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma debe ser > 0")
    if len(s0) != len(s1) or len(s0) == 0:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "s0 y s1 deben tener igual longitud no nula")
    gamma = _optimal_log_ratio(prior1, cost_false_alarm, cost_miss)
    d2 = _dist2(s1, s0)
    if d2 <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Senales identicas: distancia nula")
    d = math.sqrt(d2)
    thr = gamma * sigma * sigma
    pd = q_func((thr - d2) / (2.0 * sigma * d))
    pfa = q_func((thr + d2) / (2.0 * sigma * d))
    pm = 1.0 - pd
    pe = (1.0 - prior1) * pfa + prior1 * pm
    return BinaryPerformanceReport(
        threshold_z=thr,
        threshold_log_ratio=gamma,
        pd=pd,
        pfa=pfa,
        pm=pm,
        pe=pe,
        distance_squared=d2,
        sigma=sigma,
    )


@dataclass(frozen=True)
class BinaryStatisticDensities:
    """Conditional laws of the sufficient statistic z of the optimal binary
    detector: z | H0 ~ N(mean_h0, std²), z | H1 ~ N(mean_h1, std²); decide H1
    if z > threshold_z. ``pfa``/``pd`` are the areas of each law above the
    threshold (§19.2: the shaded regions under the conditional pdfs)."""

    mean_h0: float
    mean_h1: float
    std: float
    threshold_z: float
    pfa: float
    pd: float
    pm: float = float("nan")


@engine_entry
def binary_performance_ml(s0: Sequence[float], s1: Sequence[float], sigma: float) -> BinaryPerformanceReport:
    """Maximum-likelihood rule: decide H1 when p(x|H1) > p(x|H0), i.e. the
    likelihood-ratio threshold is 1 (no priors, no costs). Same exact
    Pd/Pfa/Pm as the optimal detector with log-ratio threshold 0; ``pe`` is
    reported for equally likely hypotheses."""
    return binary_performance_analytic(s0, s1, sigma, prior1=0.5, cost_false_alarm=1.0, cost_miss=1.0)


@engine_entry
def binary_statistic_densities(
    s0: Sequence[float],
    s1: Sequence[float],
    sigma: float,
    prior1: float = 0.5,
    cost_false_alarm: float = 1.0,
    cost_miss: float = 1.0,
) -> BinaryStatisticDensities:
    """Laws of z = 2 (s1-s0)·x − (‖s1‖² − ‖s0‖²) under H0/H1 and the Bayes threshold."""
    rep = binary_performance_analytic(s0, s1, sigma, prior1, cost_false_alarm, cost_miss)
    d2 = rep.distance_squared
    std = 2.0 * sigma * math.sqrt(d2)
    return BinaryStatisticDensities(
        mean_h0=-d2, mean_h1=d2, std=std, threshold_z=rep.threshold_z,
        pfa=q_func((rep.threshold_z + d2) / std), pd=q_func((rep.threshold_z - d2) / std),
        pm=q_func((d2 - rep.threshold_z) / std))


@engine_entry
def roc_binary(s0: Sequence[float], s1: Sequence[float], sigma: float, pfa_values: Sequence[float]) -> List[RocPoint]:
    """Curva ROC analitica: para cada Pfa, el Pd del detector optimo."""
    if sigma <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma debe ser > 0")
    d2 = _dist2(s1, s0)
    if d2 <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Senales identicas: distancia nula")
    d = math.sqrt(d2)
    out: List[RocPoint] = []
    for pfa in pfa_values:
        if not (0.0 < pfa < 1.0):
            raise SignalsError(SignalsStatus.INVALID, "Cada Pfa debe estar en (0, 1)")
        thr = -d2 + 2.0 * sigma * d * q_inverse(pfa)
        pd = q_func((thr - d2) / (2.0 * sigma * d))
        out.append(RocPoint(threshold_z=thr, pd=pd, pfa=pfa))
    return out


def _mary_priors(m: int, priors: Optional[Sequence[float]]) -> List[float]:
    if priors is None:
        return [1.0 / m] * m
    if len(priors) != m or any(p < 0 for p in priors) or sum(priors) <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Priores invalidos")
    return [float(p) for p in priors]


def _mary_scores(x: Sequence[float], signals: Sequence[Sequence[float]], sigma: float, pr: List[float]) -> List[float]:
    scores: List[float] = []
    for i, s in enumerate(signals):
        d2 = _dist2(x, s)
        scores.append(math.log(pr[i]) - d2 / (2.0 * sigma * sigma) if pr[i] > 0 else -math.inf)
    return scores


@fail_closed
def mary_detector(x: Sequence[float], signals: Sequence[Sequence[float]], sigma: float, priors: Optional[Sequence[float]] = None) -> MaryDetectionResult:
    """Detector M-ario MAP: argmax_i [ln P_i - ||x-s_i||^2 / (2 sigma^2)]."""
    require_finite("mary_detector", locals())
    if sigma <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma debe ser > 0")
    if not signals:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos una senal candidata")
    n = len(x)
    if n == 0 or any(len(s) != n for s in signals):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Todas las senales deben tener la longitud de x")
    m = len(signals)
    pr = _mary_priors(m, priors)
    scores = _mary_scores(x, signals, sigma, pr)
    best = max(range(m), key=lambda i: scores[i])
    return MaryDetectionResult(decision_index=best, scores=scores, priors=pr, sigma=sigma)


def union_bound_error_mary(signals: Sequence[Sequence[float]], sigma: float, priors: Optional[Sequence[float]] = None) -> List[float]:
    """Cota de la union: P(error|H_i) <= sum_{j!=i} Q(d_ij / (2 sigma))."""
    require_finite("union_bound_error_mary", locals())
    if sigma <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma debe ser > 0")
    m = len(signals)
    out: List[float] = []
    for i in range(m):
        bound = 0.0
        for j in range(m):
            if j != i:
                bound += q_func(math.sqrt(_dist2(signals[i], signals[j])) / (2.0 * sigma))
        out.append(min(1.0, bound))
    return out


@fail_closed
def simulate_detection_mc(
    signals: Sequence[Sequence[float]],
    sigma: float,
    n_trials_per_hypothesis: int,
    seed: int,
    priors: Optional[Sequence[float]] = None,
) -> MonteCarloDetectionReport:
    """Monte Carlo sembrado del detector MAP M-ario (incluye el binario)."""
    require_finite("simulate_detection_mc", locals())
    if sigma <= 0 or n_trials_per_hypothesis <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma > 0 y n_trials >= 1 requeridos")
    if not signals:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos una senal")
    rng = random.Random(seed)
    m = len(signals)
    n = len(signals[0])
    confusion = [[0] * m for _ in range(m)]
    # the detector's argument checks and priors do not change between trials: done once
    pr: List[float] = []
    for true_i, s in enumerate(signals):
        for trial in range(n_trials_per_hypothesis):
            x = [float(s[k]) + rng.gauss(0.0, sigma) for k in range(n)]
            if not pr:
                pr = mary_detector(x, signals, sigma, priors).priors  # validates everything
            scores = _mary_scores(x, signals, sigma, pr)
            confusion[true_i][max(range(m), key=scores.__getitem__)] += 1
    correct = [confusion[i][i] / n_trials_per_hypothesis for i in range(m)]
    total_correct = sum(sum(row) for row in confusion)
    overall = sum(confusion[i][i] for i in range(m)) / total_correct if total_correct else 0.0
    return MonteCarloDetectionReport(
        confusion=confusion,
        n_trials_per_hypothesis=n_trials_per_hypothesis,
        seed=seed,
        correct_probability_per_hypothesis=correct,
        overall_correct_probability=overall,
    )


# ---------------------------------------------------------------------------
# Ruido coloreado: blanqueo por Cholesky de R
# ---------------------------------------------------------------------------

@engine_entry
def cholesky_decomposition(matrix: Sequence[Sequence[float]]) -> List[List[float]]:
    """Factorizacion de Cholesky L (R = L L^T) de una matriz definida positiva."""
    n = len(matrix)
    if n == 0 or any(len(row) != n for row in matrix):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "La covarianza debe ser cuadrada no vacia")
    L = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = sum(L[i][k] * L[j][k] for k in range(j))
            if i == j:
                val = float(matrix[i][i]) - s
                if val <= 0:
                    raise SignalsError(SignalsStatus.INVALID, "La covarianza no es definida positiva")
                L[i][j] = math.sqrt(val)
            else:
                L[i][j] = (float(matrix[i][j]) - s) / L[j][j]
    return L


def _solve_lower_triangular(L: Sequence[Sequence[float]], b: Sequence[float]) -> List[float]:
    n = len(b)
    y = [0.0] * n
    for i in range(n):
        y[i] = (float(b[i]) - sum(L[i][k] * y[k] for k in range(i))) / L[i][i]
    return y


@engine_entry
def whiten_colored_signal(s: Sequence[float], cov: Sequence[Sequence[float]]) -> List[float]:
    """Blanquea: s' = L^{-1} s con R = L L^T (ruido blanco de varianza 1)."""
    L = cholesky_decomposition(cov)
    return _solve_lower_triangular(L, [float(v) for v in s])


@engine_entry
def binary_performance_colored(
    s0: Sequence[float],
    s1: Sequence[float],
    cov: Sequence[Sequence[float]],
    prior1: float = 0.5,
) -> Tuple[BinaryPerformanceReport, List[float], List[float]]:
    """Prestaciones en ruido coloreado via blanqueo (equivalente a R^{-1})."""
    w0 = whiten_colored_signal(s0, cov)
    w1 = whiten_colored_signal(s1, cov)
    return binary_performance_analytic(w0, w1, 1.0, prior1=prior1), w0, w1


# ---------------------------------------------------------------------------
# Detector de energia no coherente (chi-cuadrado)
# ---------------------------------------------------------------------------

def _gamma_q(a: float, x: float) -> float:
    """Q(a, x) = Gamma(a, x)/Gamma(a) regularizada superior (NR gammp/gammq)."""
    if x < 0 or a <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Se requiere a > 0 y x >= 0")
    if x == 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1.0:
        # Serie para P(a, x); Q = 1 - P.
        ap = a
        term = 1.0 / a
        total = term
        for _ in range(1000):
            ap += 1.0
            term *= x / ap
            total += term
            if abs(term) < abs(total) * 1e-15:
                break
        p_val = total * math.exp(-x + a * math.log(x) - gln)
        return max(0.0, min(1.0, 1.0 - p_val))
    # Fraccion continua para Q(a, x) (Lentz).
    tiny = 1e-300
    b = x + 1.0 - a
    c = 1.0 / tiny
    d = 1.0 / b if b != 0 else 1.0 / tiny
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < tiny:
            d = tiny
        c = b + an / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-15:
            break
    return max(0.0, min(1.0, math.exp(-x + a * math.log(x) - gln) * h))


@fail_closed
def chi2_survival(x: float, dof: float) -> float:
    """P(Chi2_dof > x) = Q(dof/2, x/2)."""
    require_finite("chi2_survival", locals())
    if dof <= 0:
        raise SignalsError(SignalsStatus.INVALID, "dof debe ser > 0")
    return _gamma_q(dof / 2.0, max(0.0, x) / 2.0)


def _ncx2_survival(x: float, dof: float, noncentrality: float) -> float:
    """P(Chi2_dof(lambda) > x) por mezcla de Poisson de chi-cuadrados centrales."""
    if noncentrality < 0:
        raise SignalsError(SignalsStatus.INVALID, "La no centralidad debe ser >= 0")
    if noncentrality == 0.0:
        return chi2_survival(x, dof)
    lam2 = noncentrality / 2.0
    # Poisson(lam2) truncada con masa despreciable en las colas.
    lo = max(0, int(lam2 - 12.0 * math.sqrt(lam2 + 1.0)))
    hi = int(lam2 + 12.0 * math.sqrt(lam2 + 1.0)) + 1
    total = 0.0
    for k in range(lo, hi + 1):
        pk = math.exp(-lam2 + k * math.log(lam2) - math.lgamma(k + 1))
        total += pk * chi2_survival(x, dof + 2.0 * k)
    return max(0.0, min(1.0, total))


@dataclass(frozen=True)
class EnergyDetectorReport:
    threshold_energy: float
    pd: float
    pfa: float
    signal_energy: float
    sigma: float
    n_samples: int


@fail_closed
def energy_detector_performance(signal_energy: float, sigma: float, n_samples: int, threshold_energy: Optional[float] = None, target_pfa: Optional[float] = None) -> EnergyDetectorReport:
    """Detector de energia: T = ||x||^2; H0 chi2 central, H1 no central.

    Exactamente uno entre ``threshold_energy`` y ``target_pfa``.
    lambda = E_s/sigma^2; bajo H0, T/sigma^2 ~ Chi2_N; bajo H1, ~ Chi2_N(lambda).
    """
    require_finite("energy_detector_performance", locals())
    if sigma <= 0 or n_samples <= 0 or signal_energy < 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma > 0, n_samples >= 1 y E_s >= 0 requeridos")
    if (threshold_energy is None) == (target_pfa is None):
        raise SignalsError(SignalsStatus.INVALID, "Indique exactamente uno: threshold_energy o target_pfa")
    if target_pfa is not None:
        if not (0.0 < target_pfa < 1.0):
            raise SignalsError(SignalsStatus.INVALID, "target_pfa debe estar en (0, 1)")
        # Biseccion sobre el umbral normalizado para igualar Pfa objetivo.
        lo_t, hi_t = 0.0, float(n_samples) * 4.0 + 100.0
        for _ in range(100):
            mid = 0.5 * (lo_t + hi_t)
            if chi2_survival(mid, float(n_samples)) > target_pfa:
                lo_t = mid
            else:
                hi_t = mid
        thr_norm = 0.5 * (lo_t + hi_t)
        threshold_energy = thr_norm * sigma * sigma
    assert threshold_energy is not None
    if threshold_energy < 0:
        raise SignalsError(SignalsStatus.INVALID, "threshold_energy debe ser >= 0")
    thr_norm = threshold_energy / (sigma * sigma)
    lam = signal_energy / (sigma * sigma)
    pfa = chi2_survival(thr_norm, float(n_samples))
    pd = _ncx2_survival(thr_norm, float(n_samples), lam)
    return EnergyDetectorReport(
        threshold_energy=float(threshold_energy),
        pd=pd,
        pfa=pfa,
        signal_energy=float(signal_energy),
        sigma=sigma,
        n_samples=n_samples,
    )