# SPDX-License-Identifier: MIT
"""Estimacion de parametros (TRS-3): ML/MAP/LS, CRB, AR y canal.

Tema: estimacion de amplitud (ML/MAP), fase por cuadratura LS,
frecuencia por ML (busqueda LS + refinamiento), retardo y Doppler,
sesgo/varianza/MSE Monte Carlo frente a la cota de Cramer-Rao, modelos
AR por Yule-Walker (Levinson), covarianza y Burg, y estimacion de canal
LS/MMSE. Toda simulacion usa semilla explicita.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from operator import mul
from typing import Callable, List, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.stochastic_processes import estimate_autocorrelation
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


# ---------------------------------------------------------------------------
# Algebra lineal minima (sistemas pequenos)
# ---------------------------------------------------------------------------

def solve_linear_system(matrix: Sequence[Sequence[float]], rhs: Sequence[float]) -> List[float]:
    """Eliminacion gaussiana con pivote parcial."""
    require_finite("solve_linear_system", locals())
    n = len(rhs)
    if n == 0 or len(matrix) != n or any(len(r) != n for r in matrix):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Sistema no cuadrado")
    aug = [[float(matrix[i][j]) for j in range(n)] + [float(rhs[i])] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-14:
            raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Matriz singular")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        for r in range(n):
            if r != col and aug[r][col] != 0.0:
                f = aug[r][col] / pv
                for c in range(col, n + 1):
                    aug[r][c] -= f * aug[col][c]
    return [aug[i][n] / aug[i][i] for i in range(n)]


@engine_entry
def matrix_inverse(matrix: Sequence[Sequence[float]]) -> List[List[float]]:
    """Inversa por Gauss-Jordan con pivote parcial."""
    n = len(matrix)
    if any(len(r) != n for r in matrix):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "La matriz debe ser cuadrada")
    aug = [[float(matrix[i][j]) for j in range(n)] + [1.0 if j == i else 0.0 for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-14:
            raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Matriz singular")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [v / pv for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] != 0.0:
                f = aug[r][col]
                aug[r] = [a - f * b for a, b in zip(aug[r], aug[col])]
    return [row[n:] for row in aug]


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(map(mul, map(float, a), map(float, b)))


def _norm2(a: Sequence[float]) -> float:
    return _dot(a, a)


# ---------------------------------------------------------------------------
# Amplitud: ML (= LS con plantilla conocida), MAP y CRB
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AmplitudeEstimate:
    estimate: float
    method: str
    posterior_or_crlb_variance: float
    is_unbiased: bool


@fail_closed
def estimate_amplitude_ml(x: Sequence[float], template: Sequence[float], sigma: float) -> AmplitudeEstimate:
    """a_ml = (s.x)/||s||^2; varianza = CRB = sigma^2/||s||^2 (alcanzada)."""
    require_finite("estimate_amplitude_ml", locals())
    if sigma <= 0 or len(x) != len(template) or not template:
        raise SignalsError(SignalsStatus.INVALID, "x/template misma longitud no nula y sigma > 0")
    ss = _norm2(template)
    if ss <= 0:
        raise SignalsError(SignalsStatus.INVALID, "La plantilla no puede ser nula")
    return AmplitudeEstimate(estimate=_dot(template, x) / ss, method="ML", posterior_or_crlb_variance=sigma * sigma / ss, is_unbiased=True)


@fail_closed
def estimate_amplitude_map(x: Sequence[float], template: Sequence[float], sigma: float, prior_mean: float, prior_var: float) -> AmplitudeEstimate:
    """MAP con priori N(prior_mean, prior_var): media y varianza posteriores."""
    require_finite("estimate_amplitude_map", locals())
    if sigma <= 0 or prior_var <= 0 or len(x) != len(template) or not template:
        raise SignalsError(SignalsStatus.INVALID, "Entradas invalidas para MAP de amplitud")
    ss = _norm2(template)
    if ss <= 0:
        raise SignalsError(SignalsStatus.INVALID, "La plantilla no puede ser nula")
    prec_data = ss / (sigma * sigma)
    prec_prior = 1.0 / prior_var
    post_mean = (_dot(template, x) / (sigma * sigma) + prior_mean * prec_prior) / (prec_data + prec_prior)
    return AmplitudeEstimate(estimate=post_mean, method="MAP", posterior_or_crlb_variance=1.0 / (prec_data + prec_prior), is_unbiased=False)


def noise_sigma_for_snr_db(amplitude: float, snr_db: float) -> float:
    """sigma of white Gaussian noise for SNR = A^2 / sigma^2 per sample, in dB.
    Added 2026-12-19 (SIG-GAP-03: was computed in the UI)."""
    if not math.isfinite(amplitude) or amplitude == 0 or not math.isfinite(snr_db):
        raise SignalsError(SignalsStatus.INVALID, "amplitude must be finite and nonzero, snr finite")
    return abs(float(amplitude)) * 10.0 ** (-float(snr_db) / 20.0)


def crlb_amplitude(template: Sequence[float], sigma: float) -> float:
    """Cota de Cramer-Rao: sigma^2 / ||s||^2."""
    require_finite("crlb_amplitude", locals())
    ss = _norm2(template)
    if ss <= 0 or sigma <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Plantilla nula o sigma invalida")
    return sigma * sigma / ss


# ---------------------------------------------------------------------------
# Cuadratura LS (amplitud/fase) y frecuencia ML
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class QuadratureEstimate:
    alpha: float  # coeficiente cos
    beta: float  # coeficiente sin
    amplitude: float
    phase_rad: float
    var_amplitude_crlb: float
    var_phase_crlb: float
    freq_norm: float


@fail_closed
def estimate_quadrature_ls(x: Sequence[float], freq_norm: float, sigma: float) -> QuadratureEstimate:
    """LS sobre [cos(2pi F n), sin(2pi F n)]; CRB por Jacobiano desde (alpha,beta)."""
    require_finite("estimate_quadrature_ls", locals())
    if not (0.0 < freq_norm < 0.5) or sigma <= 0 or len(x) < 3:
        raise SignalsError(SignalsStatus.INVALID, "Se requiere 0 < F < 0.5, sigma > 0 y N >= 3")
    n = len(x)
    c = [math.cos(2.0 * math.pi * freq_norm * k) for k in range(n)]
    s = [math.sin(2.0 * math.pi * freq_norm * k) for k in range(n)]
    G = [[_dot(c, c), _dot(c, s)], [_dot(c, s), _dot(s, s)]]
    rhs = [_dot(c, x), _dot(s, x)]
    alpha, beta = solve_linear_system(G, rhs)
    amp = math.hypot(alpha, beta)
    if amp < 1e-14:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Amplitud nula: fase no identificable")
    phase = math.atan2(beta, alpha)
    # Cov(alpha,beta) CRB = sigma^2 G^-1; Jacobiano de (A, phi).
    Ginv = matrix_inverse(G)
    cov = [[sigma * sigma * Ginv[i][j] for j in range(2)] for i in range(2)]
    # A = sqrt(a^2+b^2); phi = atan2(b,a) con modelo a cos + b sin = A cos(wt+phi)?
    # Nuestro modelo: x = alpha*cos + beta*sin = A*cos(wt - phi) si
    # alpha=A cos(phi), beta=A sin(phi) => phi = atan2(beta, alpha) es el
    # retardo de fase. Las derivadas son las estandar de (A, atan2).
    J = [[alpha / amp, beta / amp], [-beta / (amp * amp), alpha / (amp * amp)]]
    def quad_form(jrow):
        return sum(J[jrow][i] * cov[i][j] * J[jrow][j] for i in range(2) for j in range(2))
    return QuadratureEstimate(
        alpha=alpha, beta=beta, amplitude=amp, phase_rad=phase,
        var_amplitude_crlb=quad_form(0), var_phase_crlb=quad_form(1), freq_norm=freq_norm,
    )


@fail_closed
def crlb_frequency(amplitude: float, sigma: float, n_samples: int) -> float:
    """CRB asintotica var(F) en ciclos/muestra (A y phi desconocidos).

    var(omega) >= 12 sigma^2 / (A^2 N (N^2-1)), omega en rad/muestra;
    var(F) = var(omega) / (2pi)^2. Valida para SNR y N moderados/altos.
    """
    require_finite("crlb_frequency", locals())
    if amplitude <= 0 or sigma <= 0 or n_samples < 3:
        raise SignalsError(SignalsStatus.INVALID, "Parametros invalidos para CRB de frecuencia")
    var_omega = 12.0 * sigma * sigma / (amplitude ** 2 * n_samples * (n_samples ** 2 - 1))
    return var_omega / (2.0 * math.pi) ** 2


@dataclass(frozen=True)
class FrequencyEstimate:
    freq_norm: float
    amplitude: float
    phase_rad: float
    sse: float
    crlb_variance: float


def _sinusoid_sse(x: Sequence[float], F: float) -> Tuple[float, float, float]:
    n = len(x)
    angles = list(map((2.0 * math.pi * F).__mul__, range(n)))  # 2*pi*F*k, left to right
    c = list(map(math.cos, angles))
    s = list(map(math.sin, angles))
    # c and s are floats already: plain products, c.s once (same sums as _dot)
    xf = list(map(float, x))
    cs = sum(map(mul, c, s))
    G = [[sum(map(mul, c, c)), cs], [cs, sum(map(mul, s, s))]]
    try:
        alpha, beta = solve_linear_system(G, [sum(map(mul, c, xf)), sum(map(mul, s, xf))])
    except SignalsError:
        return (float("inf"), 0.0, 0.0)
    sse = sum((v - alpha * ck - beta * sk) ** 2 for v, ck, sk in zip(xf, c, s))
    return (sse, alpha, beta)


def estimate_frequency_ml(x: Sequence[float], sigma: float) -> FrequencyEstimate:
    """ML de frecuencia: LS sobre rejilla densa + seccion dorada local."""
    if sigma <= 0 or len(x) < 8:
        raise SignalsError(SignalsStatus.INVALID, "Se requiere sigma > 0 y N >= 8")
    n = len(x)
    n_grid = min(8001, max(401, 16 * n))
    best_F, best_sse = 0.0, float("inf")
    for i in range(1, n_grid):
        F = 0.5 * i / n_grid
        sse, _, _ = _sinusoid_sse(x, F)
        if sse < best_sse:
            best_sse, best_F = sse, F
    step = 0.5 / n_grid
    lo, hi = max(1e-12, best_F - step), min(0.5 - 1e-12, best_F + step)
    invphi = (math.sqrt(5.0) - 1.0) / 2.0
    a_o, b_o = lo, hi
    c_o = b_o - invphi * (b_o - a_o)
    d_o = a_o + invphi * (b_o - a_o)
    fc = _sinusoid_sse(x, c_o)[0]
    fd = _sinusoid_sse(x, d_o)[0]
    for _ in range(80):
        if fc < fd:
            b_o, d_o, fd = d_o, c_o, fc
            c_o = b_o - invphi * (b_o - a_o)
            fc = _sinusoid_sse(x, c_o)[0]
        else:
            a_o, c_o, fc = c_o, d_o, fd
            d_o = a_o + invphi * (b_o - a_o)
            fd = _sinusoid_sse(x, d_o)[0]
    F_est = 0.5 * (a_o + b_o)
    sse, alpha, beta = _sinusoid_sse(x, F_est)
    amp = math.hypot(alpha, beta)
    if amp < 1e-14:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Sin contenido sinusoidal detectable")
    return FrequencyEstimate(
        freq_norm=F_est, amplitude=amp, phase_rad=math.atan2(beta, alpha), sse=sse,
        crlb_variance=crlb_frequency(amp, sigma, n),
    )


@fail_closed
def estimate_doppler_shift(x: Sequence[float], carrier_freq_norm: float, sigma: float) -> FrequencyEstimate:
    """Desviacion Doppler (en ciclos/muestra) = F estimada - portadora."""
    require_finite("estimate_doppler_shift", locals())
    est = estimate_frequency_ml(x, sigma)
    return FrequencyEstimate(freq_norm=est.freq_norm - carrier_freq_norm, amplitude=est.amplitude, phase_rad=est.phase_rad, sse=est.sse, crlb_variance=est.crlb_variance)


# ---------------------------------------------------------------------------
# Retardo ML (entero + fraccionario por interpolacion lineal)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DelayEstimate:
    delay_samples: float
    amplitude: float
    sse: float
    crlb_variance: float


def _interp_template(template: Sequence[float], positions: Sequence[float]) -> List[float]:
    n = len(template)
    out = []
    for pos in positions:
        if pos <= 0.0:
            out.append(float(template[0]))
        elif pos >= n - 1:
            out.append(float(template[-1]))
        else:
            lo = int(math.floor(pos))
            frac = pos - lo
            out.append(float(template[lo]) * (1.0 - frac) + float(template[lo + 1]) * frac)
    return out


@fail_closed
def estimate_delay_ml(x: Sequence[float], template: Sequence[float], sigma: float) -> DelayEstimate:
    """ML de retardo: correlacion entera + refinamiento fraccionario dorado.

    Modelo: x[n] = A * s[n-d] + w[n] sobre la ventana de solape.
    CRB aprox.: var(d) >= sigma^2 / (A^2 * sum (ds/dn)^2) con la derivada
    por diferencias finitas de la plantilla.
    """
    require_finite("estimate_delay_ml", locals())
    if sigma <= 0 or not x or not template:
        raise SignalsError(SignalsStatus.INVALID, "Entradas invalidas para estimar el retardo")
    ns = len(template)
    nx = len(x)
    if nx < ns:
        raise SignalsError(SignalsStatus.INVALID, "x debe ser al menos tan larga como la plantilla")

    def fit_at_delay(d: float) -> Tuple[float, float]:
        # SSE sobre TODA la observacion (modelo cero fuera del solape):
        # comparar ventanas deslizantes premiaria d alejado de la senal.
        idx = [nn for nn in range(nx) if 0.0 <= nn - d <= ns - 1]
        if len(idx) < 2:
            return (float("inf"), 0.0)
        s_vals = _interp_template(template, [nn - d for nn in idx])
        ss = _norm2(s_vals)
        if ss <= 0:
            return (float("inf"), 0.0)
        amp = sum(sv * float(x[nn]) for sv, nn in zip(s_vals, idx)) / ss
        sse = 0.0
        pos = 0
        for nn in range(nx):
            if 0.0 <= nn - d <= ns - 1:
                model = amp * s_vals[pos]
                pos += 1
            else:
                model = 0.0
            sse += (float(x[nn]) - model) ** 2
        return (sse, amp)

    best_d, best_sse = 0, float("inf")
    for d_int in range(0, nx - ns + 1):
        sse, _amp = fit_at_delay(float(d_int))
        if sse < best_sse:
            best_sse, best_d = sse, d_int
    lo, hi = max(0.0, best_d - 1.0), min(float(nx - ns), best_d + 1.0)
    invphi = (math.sqrt(5.0) - 1.0) / 2.0
    a_o, b_o = lo, hi
    c_o = b_o - invphi * (b_o - a_o)
    d_o = a_o + invphi * (b_o - a_o)
    fc = fit_at_delay(c_o)[0]
    fd = fit_at_delay(d_o)[0]
    for _ in range(60):
        if fc < fd:
            b_o, d_o, fd = d_o, c_o, fc
            c_o = b_o - invphi * (b_o - a_o)
            fc = fit_at_delay(c_o)[0]
        else:
            a_o, c_o, fc = c_o, d_o, fd
            d_o = a_o + invphi * (b_o - a_o)
            fd = fit_at_delay(d_o)[0]
    d_est = 0.5 * (a_o + b_o)
    sse, amp = fit_at_delay(d_est)
    # Derivada de la plantilla (diferencias centrales) para la CRB.
    deriv2 = 0.0
    for k in range(1, ns - 1):
        deriv2 += (float(template[k + 1]) - float(template[k - 1])) ** 2 / 4.0
    var_d = sigma * sigma / (amp * amp * deriv2) if deriv2 > 0 and amp != 0 else float("inf")
    return DelayEstimate(delay_samples=d_est, amplitude=amp, sse=sse, crlb_variance=var_d)


# ---------------------------------------------------------------------------
# Sesgo / varianza / MSE Monte Carlo genericos
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EstimatorMCReport:
    true_value: float
    mean_estimate: float
    bias: float
    variance: float
    mse: float
    n_trials: int
    seed: int


def estimator_mc(estimator: Callable[[int], float], true_value: float, n_trials: int, seed: int) -> EstimatorMCReport:
    """Monte Carlo de un estimador: ``estimator(trial_seed) -> estimacion``."""
    if n_trials < 1:
        raise SignalsError(SignalsStatus.INVALID, "n_trials debe ser >= 1")
    ests = [float(estimator(seed * 1000003 + t)) for t in range(n_trials)]
    mean_est = sum(ests) / n_trials
    var = sum((e - mean_est) ** 2 for e in ests) / n_trials
    mse = sum((e - true_value) ** 2 for e in ests) / n_trials
    return EstimatorMCReport(true_value=true_value, mean_estimate=mean_est, bias=mean_est - true_value, variance=var, mse=mse, n_trials=n_trials, seed=seed)


@fail_closed
def amplitude_estimation_mc(template: Sequence[float], amplitude: float, sigma: float, n_trials: int, seed: int) -> EstimatorMCReport:
    """MC del estimador ML de amplitud frente a su CRB."""
    require_finite("amplitude_estimation_mc", locals())
    rng = random.Random()
    means: list = []
    values: list = []
    norm: list = []

    def run(trial_seed: int) -> float:
        rng.seed(trial_seed)  # same stream as a new Random(trial_seed)
        if not values:
            values.extend(map(float, template))
            means.extend(amplitude * s for s in values)
        x = [mean + rng.gauss(0.0, sigma) for mean in means]
        # the template and sigma are validated once; a trial that overflows goes through the full checks
        if not norm or not all(map(math.isfinite, x)):
            estimate = estimate_amplitude_ml(x, template, sigma).estimate
            norm[:] = [_norm2(template)]
            return estimate
        return sum(map(mul, values, x)) / norm[0]
    return estimator_mc(run, amplitude, n_trials, seed)


# ---------------------------------------------------------------------------
# Modelos AR: Yule-Walker (Levinson), covarianza y Burg
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ArModelEstimate:
    method: str
    predictor_coeffs: List[float]  # x[n] = sum_k c_k x[n-k] + e
    reflection_coeffs: List[float]
    residual_variance: float
    order: int


def levinson_durbin(r: Sequence[float], order: int) -> ArModelEstimate:
    """Levinson-Durbin desde la secuencia de autocorrelacion r[0..order]."""
    require_finite("levinson_durbin", locals())
    if len(r) < order + 1 or order < 1:
        raise SignalsError(SignalsStatus.INVALID, "r debe tener al menos order+1 terminos")
    # Polinomio de prediccion A(z) = 1 + a1 z^-1 + ...; predictor c_k = -a_k.
    a = [1.0]
    refl: List[float] = []
    e_var = float(r[0])
    for m in range(1, order + 1):
        # kappa_m = -(r[m] + sum_{k=1}^{m-1} a_k r[m-k]) / e_{m-1}
        num = float(r[m]) + sum(a[k] * float(r[m - k]) for k in range(1, m))
        kappa = -num / e_var if e_var != 0 else 0.0
        refl.append(kappa)
        a_new = a + [0.0]
        for k in range(1, m):
            a_new[k] = a[k] + kappa * a[m - k]
        a_new[m] = kappa
        a = a_new
        e_var *= (1.0 - kappa * kappa)
    coeffs = [-a[k] for k in range(1, order + 1)]
    return ArModelEstimate(method="levinson", predictor_coeffs=coeffs, reflection_coeffs=refl, residual_variance=e_var, order=order)


def estimate_ar_yule_walker(values: Sequence[float], order: int) -> ArModelEstimate:
    """Yule-Walker con autocorrelacion sesgada + Levinson-Durbin."""
    if order < 1 or len(values) <= order:
        raise SignalsError(SignalsStatus.INVALID, "Valores u orden invalidos para Yule-Walker")
    est = estimate_autocorrelation(values, order, remove_mean=True)
    res = levinson_durbin(est.biased, order)
    return ArModelEstimate(method="yule_walker", predictor_coeffs=res.predictor_coeffs, reflection_coeffs=res.reflection_coeffs, residual_variance=res.residual_variance, order=order)


def estimate_ar_covariance(values: Sequence[float], order: int) -> ArModelEstimate:
    """Metodo de covarianza: minimos cuadrados de prediccion directa."""
    x = [float(v) for v in values]
    n = len(x)
    if order < 1 or n <= order:
        raise SignalsError(SignalsStatus.INVALID, "Valores u orden invalidos para covarianza")
    mu = sum(x) / n
    xc = [v - mu for v in x]
    # Ecuaciones normales R c = p con sumas sobre n=order..N-1.
    R = [[0.0] * order for _ in range(order)]
    p = [0.0] * order
    for nn in range(order, n):
        regressors = [xc[nn - 1 - k] for k in range(order)]
        for i in range(order):
            p[i] += regressors[i] * xc[nn]
            for j in range(order):
                R[i][j] += regressors[i] * regressors[j]
    coeffs = solve_linear_system(R, p)
    sse = 0.0
    for nn in range(order, n):
        pred = sum(coeffs[k] * xc[nn - 1 - k] for k in range(order))
        sse += (xc[nn] - pred) ** 2
    reflection = levinson_durbin([estimate_autocorrelation(xc, order, remove_mean=False).biased[k] for k in range(order + 1)], order).reflection_coeffs if order >= 1 else []
    return ArModelEstimate(method="covariance", predictor_coeffs=coeffs, reflection_coeffs=reflection, residual_variance=sse / max(1, n - order), order=order)


def estimate_ar_burg(values: Sequence[float], order: int) -> ArModelEstimate:
    """Algoritmo de Burg (minimos cuadrados hacia adelante/atras)."""
    x = [float(v) for v in values]
    n = len(x)
    if order < 1 or n <= order:
        raise SignalsError(SignalsStatus.INVALID, "Valores u orden invalidos para Burg")
    mu = sum(x) / n
    ef = [v - mu for v in x]
    eb = [v - mu for v in x]
    a = [1.0]  # polinomio de error directo
    refl: List[float] = []
    e_var = sum(v * v for v in ef) / n
    for m in range(1, order + 1):
        num = 0.0
        den = 0.0
        for nn in range(m, n):
            num += ef[nn] * eb[nn - 1]
            den += ef[nn] ** 2 + eb[nn - 1] ** 2
        kappa = -2.0 * num / den if den > 0 else 0.0
        refl.append(kappa)
        a_new = a + [0.0]
        for k in range(1, m):
            a_new[k] = a[k] + kappa * a[m - k]
        a_new[m] = kappa
        a = a_new
        # Descendente: eb[nn-1] debe ser todavia el error de la etapa
        # anterior (no el ya actualizado en esta etapa).
        for nn in range(n - 1, m - 1, -1):
            ef_new = ef[nn] + kappa * eb[nn - 1]
            eb_new = eb[nn - 1] + kappa * ef[nn]
            ef[nn] = ef_new
            eb[nn] = eb_new
        e_var *= (1.0 - kappa * kappa)
    coeffs = [-a[k] for k in range(1, order + 1)]
    return ArModelEstimate(method="burg", predictor_coeffs=coeffs, reflection_coeffs=refl, residual_variance=e_var, order=order)


# ---------------------------------------------------------------------------
# Estimacion de canal LS / MMSE
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ChannelEstimate:
    taps: List[float]
    method: str
    residual_variance: float


def _convolution_matrix(symbols: Sequence[float], n_out: int, channel_len: int) -> List[List[float]]:
    """S tal que y = S h: y[n] = sum_k h[k] symbols[n-k]."""
    S = [[0.0] * channel_len for _ in range(n_out)]
    for n in range(n_out):
        for k in range(channel_len):
            idx = n - k
            S[n][k] = float(symbols[idx]) if 0 <= idx < len(symbols) else 0.0
    return S


@fail_closed
def estimate_channel_ls(received: Sequence[float], symbols: Sequence[float], channel_len: int) -> ChannelEstimate:
    """Canales LS por ecuaciones normales con la matriz de convolucion."""
    require_finite("estimate_channel_ls", locals())
    if channel_len < 1 or not received or not symbols:
        raise SignalsError(SignalsStatus.INVALID, "Entradas invalidas para estimacion de canal")
    S = _convolution_matrix(symbols, len(received), channel_len)
    # Normal equations: (S^T S) h = S^T y
    StS = [[sum(S[n][i] * S[n][j] for n in range(len(received))) for j in range(channel_len)] for i in range(channel_len)]
    Sty = [sum(S[n][i] * float(received[n]) for n in range(len(received))) for i in range(channel_len)]
    h = solve_linear_system(StS, Sty)
    resid = [float(received[n]) - sum(S[n][k] * h[k] for k in range(channel_len)) for n in range(len(received))]
    rv = sum(v * v for v in resid) / len(resid)
    return ChannelEstimate(taps=h, method="ls", residual_variance=rv)


@fail_closed
def estimate_channel_mmse(received: Sequence[float], symbols: Sequence[float], channel_len: int, sigma: float, prior_cov: Optional[Sequence[Sequence[float]]] = None) -> ChannelEstimate:
    """MMSE: h = (S^T S + sigma^2 R_h^-1)^-1 S^T y (R_h = I por defecto)."""
    require_finite("estimate_channel_mmse", locals(), nonempty=("received",))
    if sigma <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sigma debe ser > 0")
    if prior_cov is None:
        Rinv = [[1.0 if i == j else 0.0 for j in range(channel_len)] for i in range(channel_len)]
    else:
        Rinv = matrix_inverse([list(row) for row in prior_cov])
    S = _convolution_matrix(symbols, len(received), channel_len)
    A = [[sum(S[n][i] * S[n][j] for n in range(len(received))) + sigma * sigma * Rinv[i][j] for j in range(channel_len)] for i in range(channel_len)]
    Sty = [sum(S[n][i] * float(received[n]) for n in range(len(received))) for i in range(channel_len)]
    h = solve_linear_system(A, Sty)
    resid = [float(received[n]) - sum(S[n][k] * h[k] for k in range(channel_len)) for n in range(len(received))]
    rv = sum(v * v for v in resid) / len(resid)
    return ChannelEstimate(taps=h, method="mmse", residual_variance=rv)