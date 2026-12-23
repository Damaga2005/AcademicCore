"""Uncertainty budgets: random error kept apart from model discrepancy (SIG-GAP-05).

A measured or simulated estimate x̂ of a quantity whose model predicts x_model
has two separate parts:

* the **random** part (noise, finite sample): standard error and a confidence
  interval that shrink with more data;
* the **model discrepancy** x̂ − x_model (bias), with a significance test: the
  discrepancy is "resolved" only when it is larger than the random part can
  explain at the stated confidence.

Three constructors cover the SignalsLab flows:

* :func:`budget_from_samples`: i.i.d. real samples, Student-t interval
  (unknown σ), two-sided p-value of the bias.
* :func:`budget_from_counts`: k errors in n trials (BER/SER), Wilson interval
  (reusing ``monte_carlo_ber.wilson_score_interval``) and the exact binomial
  two-sided p-value of the model probability.
* :func:`budget_from_residuals`: residuals y − model with a known noise σ, χ²
  goodness of fit (is the residual larger than the noise?).

The special functions (regularised incomplete beta and gamma) are implemented
here with the continued fractions of Numerical Recipes §6.2/§6.4 and checked
against SciPy in the tests (independent implementation).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional, Sequence

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.monte_carlo_ber import wilson_score_interval
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed

_EPS = 3e-16
_FPMIN = 1e-300


# ---------------------------------------------------------------------------
# Special functions
# ---------------------------------------------------------------------------

def _betacf(a: float, b: float, x: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > _FPMIN else _FPMIN)
    h = d
    for m in range(1, 10000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > _FPMIN else _FPMIN)
        c = 1.0 + aa / c
        c = c if abs(c) > _FPMIN else _FPMIN
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > _FPMIN else _FPMIN)
        c = 1.0 + aa / c
        c = c if abs(c) > _FPMIN else _FPMIN
        de = d * c
        h *= de
        if abs(de - 1.0) < _EPS:
            return h
    raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "incomplete beta did not converge")  # pragma: no cover


@fail_closed
def regularized_beta(a: float, b: float, x: float) -> float:
    """I_x(a, b), a, b > 0, 0 ≤ x ≤ 1."""
    require_finite("regularized_beta", locals())
    if not (a > 0 and b > 0) or not 0.0 <= x <= 1.0:
        raise SignalsError(SignalsStatus.INVALID, "regularized_beta needs a, b > 0 and 0 <= x <= 1")
    if x in (0.0, 1.0):
        return x
    ln_front = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    front = math.exp(ln_front)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def regularized_gamma_q(a: float, x: float) -> float:
    """Q(a, x) = Γ(a, x)/Γ(a), a > 0, x ≥ 0 (upper regularised incomplete gamma)."""
    require_finite("regularized_gamma_q", locals())
    if not a > 0 or not x >= 0:
        raise SignalsError(SignalsStatus.INVALID, "regularized_gamma_q needs a > 0 and x >= 0")
    if x == 0.0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1.0:  # series for P
        ap, s = a, 1.0 / a
        delta = s
        for _ in range(100000):
            ap += 1.0
            delta *= x / ap
            s += delta
            if abs(delta) < abs(s) * _EPS:
                return 1.0 - s * math.exp(-x + a * math.log(x) - gln)
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "gamma series did not converge")  # pragma: no cover
    b = x + 1.0 - a  # continued fraction for Q
    c, d = 1.0 / _FPMIN, 1.0 / b
    h = d
    for i in range(1, 100000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        d = 1.0 / (d if abs(d) > _FPMIN else _FPMIN)
        c = b + an / c
        c = c if abs(c) > _FPMIN else _FPMIN
        de = d * c
        h *= de
        if abs(de - 1.0) < _EPS:
            return math.exp(-x + a * math.log(x) - gln) * h
    raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "gamma fraction did not converge")  # pragma: no cover


def student_t_sf2(t: float, dof: float) -> float:
    """Two-sided tail P(|T| ≥ |t|) of Student's t with ``dof`` degrees of freedom."""
    if not dof > 0:
        raise SignalsError(SignalsStatus.INVALID, "dof must be > 0")
    if math.isinf(t):
        return 0.0
    return regularized_beta(dof / 2.0, 0.5, dof / (dof + t * t))


def student_t_quantile(confidence: float, dof: float) -> float:
    """t such that P(|T| ≤ t) = confidence (bisection on :func:`student_t_sf2`)."""
    if not 0.0 < confidence < 1.0:
        raise SignalsError(SignalsStatus.INVALID, "confidence must be in (0, 1)")
    return _student_t_bisection(confidence, dof)


@lru_cache(maxsize=1024, typed=True)
def _student_t_bisection(confidence: float, dof: float) -> float:
    target = 1.0 - confidence
    lo, hi = 0.0, 1.0
    while student_t_sf2(hi, dof) > target:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if student_t_sf2(mid, dof) > target:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-15 * hi:
            break
    return 0.5 * (lo + hi)


def chi2_sf(x: float, dof: float) -> float:
    """P(χ²_dof ≥ x)."""
    require_finite("chi2_sf", locals())
    return regularized_gamma_q(dof / 2.0, max(0.0, x) / 2.0)


@engine_entry
def binomial_two_sided_p(k: int, n: int, p: float) -> float:
    """Exact two-sided binomial p-value: sum of P(j) over all j with P(j) ≤ P(k)."""
    if not (0 <= k <= n) or not 0.0 <= p <= 1.0:
        raise SignalsError(SignalsStatus.INVALID, "binomial test needs 0 <= k <= n and 0 <= p <= 1")
    if p in (0.0, 1.0):
        return 1.0 if k == round(p * n) else 0.0

    def logpmf(j: int) -> float:
        return (math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1)
                + j * math.log(p) + (n - j) * math.log1p(-p))

    ref = logpmf(k) + 1e-7  # relative tolerance as in scipy.stats.binomtest
    total = 0.0
    for j in range(n + 1):
        lj = logpmf(j)
        if lj <= ref:
            total += math.exp(lj)
    return min(1.0, total)


# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class UncertaintyBudget:
    """Estimate, random uncertainty and model discrepancy, kept separate.

    ``standard_error`` and ``ci_low``/``ci_high`` describe only the random part;
    ``discrepancy`` = estimate − model_value is the model part; ``p_value`` tests
    whether the discrepancy can be explained by the random part, and
    ``discrepancy_resolved`` is True only when p < 1 − confidence."""

    quantity: str
    method: str
    estimate: float
    standard_error: float
    ci_low: float
    ci_high: float
    confidence: float
    n: int
    model_value: Optional[float] = None
    discrepancy: Optional[float] = None
    p_value: Optional[float] = None
    discrepancy_resolved: Optional[bool] = None

    @property
    def random_half_width(self) -> float:
        return 0.5 * (self.ci_high - self.ci_low)

    def summary(self) -> str:
        text = (f"{self.quantity} = {self.estimate:.6g} (ruido/aleatorio: ET {self.standard_error:.3g}, "
                f"IC{self.confidence * 100:.0f}% [{self.ci_low:.6g}, {self.ci_high:.6g}], n={self.n}, {self.method})")
        if self.model_value is not None:
            verdict = "discrepancia del modelo resuelta" if self.discrepancy_resolved else \
                "discrepancia explicable por el ruido"
            text += f"; modelo {self.model_value:.6g}, discrepancia {self.discrepancy:+.3g} (p={self.p_value:.3g}: {verdict})"
        return text


def _check_confidence(confidence: float) -> None:
    if not 0.0 < confidence < 1.0:
        raise SignalsError(SignalsStatus.INVALID, "confidence must be in (0, 1)")


def _model_part(estimate, model_value, p_value, confidence):
    if model_value is None:
        return None, None, None
    return estimate - model_value, p_value, p_value < 1.0 - confidence


@fail_closed
def budget_from_samples(
    samples: Sequence[float],
    quantity: str = "x",
    model_value: Optional[float] = None,
    confidence: float = 0.95,
) -> UncertaintyBudget:
    """Mean of i.i.d. real samples with a Student-t interval (σ estimated)."""
    require_finite("budget_from_samples", locals())
    _check_confidence(confidence)
    xs = [float(v) for v in samples]
    n = len(xs)
    if n < 2:
        raise SignalsError(SignalsStatus.INVALID, "at least 2 samples are needed to estimate the random part")
    if not all(math.isfinite(v) for v in xs):
        raise SignalsError(SignalsStatus.INVALID, "samples must be finite")
    mean = math.fsum(xs) / n
    var = math.fsum((v - mean) ** 2 for v in xs) / (n - 1)
    se = math.sqrt(var / n)
    t = student_t_quantile(confidence, n - 1)
    p = None
    if model_value is not None:
        if se == 0.0:
            p = 1.0 if mean == model_value else 0.0
        else:
            p = student_t_sf2((mean - model_value) / se, n - 1)
    disc, p, resolved = _model_part(mean, model_value, p, confidence)
    return UncertaintyBudget(quantity, "media muestral, IC t de Student", mean, se, mean - t * se, mean + t * se,
                             confidence, n, model_value, disc, p, resolved)


@engine_entry
def budget_from_counts(
    errors: int,
    trials: int,
    quantity: str = "BER",
    model_value: Optional[float] = None,
    confidence: float = 0.95,
) -> UncertaintyBudget:
    """Proportion k/n with a Wilson interval and an exact binomial test of the model."""
    _check_confidence(confidence)
    if isinstance(errors, bool) or isinstance(trials, bool) or not isinstance(errors, int) \
            or not isinstance(trials, int) or trials <= 0 or not 0 <= errors <= trials:
        raise SignalsError(SignalsStatus.INVALID, "counts need integers 0 <= errors <= trials, trials > 0")
    p_hat = errors / trials
    lo, hi = wilson_score_interval(errors, trials, confidence)
    se = math.sqrt(p_hat * (1.0 - p_hat) / trials)
    p = None
    if model_value is not None:
        if not 0.0 <= model_value <= 1.0:
            raise SignalsError(SignalsStatus.INVALID, "a model probability must be in [0, 1]")
        p = binomial_two_sided_p(errors, trials, model_value)
    disc, p, resolved = _model_part(p_hat, model_value, p, confidence)
    return UncertaintyBudget(quantity, "proporción, IC de Wilson; test binomial exacto", p_hat, se, lo, hi,
                             confidence, trials, model_value, disc, p, resolved)


@dataclass(frozen=True)
class ResidualBudget:
    """Fit residuals against a known noise level: χ² = Σ(r/σ)², dof = n − n_params."""

    n: int
    n_params: int
    noise_sigma: float
    rms_residual: float
    mean_residual: float
    chi2: float
    dof: int
    p_value: float
    confidence: float
    discrepancy_resolved: bool

    def summary(self) -> str:
        verdict = "el modelo no explica los datos más allá del ruido" if self.discrepancy_resolved \
            else "residuo compatible con el ruido"
        return (f"residuo RMS {self.rms_residual:.3g} frente a ruido σ={self.noise_sigma:.3g}; "
                f"χ²={self.chi2:.4g} con {self.dof} g.l., p={self.p_value:.3g}: {verdict}")


def budget_from_residuals(
    measured: Sequence[float],
    model: Sequence[float],
    noise_sigma: float,
    n_params: int = 0,
    confidence: float = 0.95,
) -> ResidualBudget:
    """χ² goodness-of-fit of ``model`` to ``measured`` with a known noise σ."""
    require_finite("budget_from_residuals", locals())
    _check_confidence(confidence)
    if len(measured) != len(model) or not measured:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "measured and model must have the same, non-zero length")
    if not noise_sigma > 0 or not math.isfinite(noise_sigma):
        raise SignalsError(SignalsStatus.INVALID, "noise_sigma must be finite and > 0")
    n = len(measured)
    dof = n - n_params
    if n_params < 0 or dof < 1:
        raise SignalsError(SignalsStatus.INVALID, "need n - n_params >= 1")
    r = [float(a) - float(b) for a, b in zip(measured, model)]
    chi2 = math.fsum((v / noise_sigma) ** 2 for v in r)
    p = chi2_sf(chi2, dof)
    return ResidualBudget(n, n_params, float(noise_sigma), math.sqrt(math.fsum(v * v for v in r) / n),
                          math.fsum(r) / n, chi2, dof, p, confidence, p < 1.0 - confidence)
