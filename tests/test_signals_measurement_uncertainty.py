"""Uncertainty budgets: noise kept apart from model discrepancy (SIG-GAP-05, 2026-12-20).

Independent oracles: SciPy's ``betainc``, ``gammaincc``, ``stats.t``,
``stats.chi2`` and ``stats.binomtest`` (a separate implementation of the same
special functions and tests); Monte Carlo coverage of the intervals with the
standard library's generator.

Behavioural evidence for the separation:
* more data shrink the random part (CI) and leave the bias where it is;
* an unbiased estimate is not flagged; a biased one is flagged once the random
  part is smaller than the bias; a residual at the noise level is compatible, a
  model error well above it is resolved;
* the nominal 95 % intervals cover the truth in 95 % ± 3σ of 2000 repetitions.

Not proven: coverage for non-i.i.d. samples (correlated noise needs an effective
sample size, not implemented) and for heavy-tailed noise.
"""
from __future__ import annotations

import math
import random

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.measurement_uncertainty import (
    binomial_two_sided_p,
    budget_from_counts,
    budget_from_residuals,
    budget_from_samples,
    chi2_sf,
    regularized_beta,
    regularized_gamma_q,
    student_t_quantile,
    student_t_sf2,
)
from academic_core.domain.signals.monte_carlo_ber import wilson_score_interval

sp = pytest.importorskip("scipy")
from scipy import special, stats  # noqa: E402


@pytest.mark.parametrize("a", [0.5, 1.0, 2.5, 10.0, 60.0])
@pytest.mark.parametrize("b", [0.5, 1.0, 3.0, 40.0])
def test_regularized_beta_matches_scipy(a, b):
    for x in (1e-6, 0.01, 0.2, 0.5, 0.77, 0.99, 1 - 1e-6):
        assert regularized_beta(a, b, x) == pytest.approx(special.betainc(a, b, x), rel=1e-11, abs=1e-15)
    assert regularized_beta(a, b, 0.0) == 0.0 and regularized_beta(a, b, 1.0) == 1.0


@pytest.mark.parametrize("a", [0.5, 1.0, 3.0, 12.5, 100.0])
def test_regularized_gamma_matches_scipy(a):
    for x in (0.0, 1e-4, 0.5, 2.0, a, a + 5.0, 3 * a + 10):
        assert regularized_gamma_q(a, x) == pytest.approx(special.gammaincc(a, x), rel=1e-10, abs=1e-15)


@pytest.mark.parametrize("dof", [1, 2, 3, 7, 30, 500])
def test_student_t_matches_scipy(dof):
    for t in (0.0, 0.3, 1.0, 2.2, 6.0, 40.0):
        assert student_t_sf2(t, dof) == pytest.approx(2 * stats.t.sf(t, dof), rel=1e-10, abs=1e-15)
        assert student_t_sf2(-t, dof) == student_t_sf2(t, dof)
    for c in (0.5, 0.9, 0.95, 0.99, 0.999):
        assert student_t_quantile(c, dof) == pytest.approx(stats.t.ppf(0.5 + c / 2, dof), rel=1e-9)
    assert student_t_sf2(math.inf, dof) == 0.0


@pytest.mark.parametrize("dof", [1, 2, 5, 40, 300])
def test_chi2_sf_matches_scipy(dof):
    for x in (0.0, 0.5, dof, 2 * dof + 3):
        assert chi2_sf(x, dof) == pytest.approx(stats.chi2.sf(x, dof), rel=1e-10, abs=1e-15)


@pytest.mark.parametrize("k,n,p", [(0, 10, 0.1), (3, 10, 0.1), (10, 10, 0.5), (7, 50, 0.05),
                                   (50, 1000, 0.05), (0, 1, 0.3), (25, 100, 0.25), (12, 200, 0.01),
                                   (3, 10, 0.5), (2, 6, 0.5), (40, 81, 0.5), (13, 30, 0.5)])  # symmetric ties
def test_binomial_two_sided_matches_scipy(k, n, p):
    assert binomial_two_sided_p(k, n, p) == pytest.approx(stats.binomtest(k, n, p).pvalue, rel=1e-9, abs=1e-15)


def test_binomial_degenerate_probabilities():
    assert binomial_two_sided_p(0, 10, 0.0) == 1.0 and binomial_two_sided_p(1, 10, 0.0) == 0.0
    assert binomial_two_sided_p(10, 10, 1.0) == 1.0 and binomial_two_sided_p(9, 10, 1.0) == 0.0


def test_sample_budget_matches_scipy_interval():
    rng = random.Random(3)
    xs = [rng.gauss(2.0, 0.5) for _ in range(25)]
    b = budget_from_samples(xs, "x", model_value=2.0)
    lo, hi = stats.t.interval(0.95, len(xs) - 1, loc=b.estimate, scale=stats.sem(xs))
    assert (b.ci_low, b.ci_high) == (pytest.approx(lo, rel=1e-10), pytest.approx(hi, rel=1e-10))
    assert b.standard_error == pytest.approx(stats.sem(xs), rel=1e-12)
    assert b.p_value == pytest.approx(stats.ttest_1samp(xs, 2.0).pvalue, rel=1e-9)
    assert b.discrepancy == pytest.approx(b.estimate - 2.0)
    assert b.confidence == 0.95 and "IC95%" in b.summary()
    b99 = budget_from_samples(xs, confidence=0.99)
    assert b99.confidence == 0.99 and b99.random_half_width > b.random_half_width
    assert "ruido" in b.summary() and "modelo" in b.summary()


def test_count_budget_reuses_wilson_and_exact_test():
    b = budget_from_counts(7, 200, model_value=0.05)
    assert (b.ci_low, b.ci_high) == wilson_score_interval(7, 200, 0.95)
    assert b.p_value == pytest.approx(stats.binomtest(7, 200, 0.05).pvalue, rel=1e-9)
    assert b.discrepancy == pytest.approx(7 / 200 - 0.05)
    assert b.standard_error == pytest.approx(math.sqrt(0.035 * 0.965 / 200), rel=1e-12)
    assert b.confidence == 0.95 and "IC95%" in b.summary()
    plain = budget_from_counts(0, 50)
    assert plain.model_value is None and plain.discrepancy is None and plain.ci_low == 0.0


def test_more_data_shrink_noise_not_bias():
    """The random part falls like 1/√n; the bias of a mis-specified model stays."""
    rng = random.Random(11)
    truth, model = 1.00, 0.97  # the model is off by 0.03
    widths = []
    for n in (20, 200, 2000, 20000):
        xs = [rng.gauss(truth, 0.4) for _ in range(n)]
        b = budget_from_samples(xs, model_value=model)
        widths.append(b.random_half_width)
        # the discrepancy estimates the true bias 0.03 within its own random part (3 SE)
        assert abs(b.discrepancy - 0.03) <= 3 * b.standard_error, (n, b.discrepancy)
    assert all(w2 < 0.45 * w1 for w1, w2 in zip(widths, widths[1:]))  # ≈ 1/√10 per step
    small = budget_from_samples([rng.gauss(truth, 0.4) for _ in range(20)], model_value=model)
    big = budget_from_samples([rng.gauss(truth, 0.4) for _ in range(20000)], model_value=model)
    assert not small.discrepancy_resolved  # 0.03 is hidden in the noise of 20 samples
    assert big.discrepancy_resolved        # and resolved with 20000


def test_unbiased_model_is_not_flagged_at_the_nominal_rate():
    rng = random.Random(5)
    flags = sum(budget_from_samples([rng.gauss(0.0, 1.0) for _ in range(30)], model_value=0.0).discrepancy_resolved
                for _ in range(2000))
    # false-alarm rate 5 %: 100 ± 3·√(2000·0.05·0.95) ≈ 100 ± 29
    assert 71 <= flags <= 129


@pytest.mark.parametrize("kind", ["samples", "counts"])
def test_interval_coverage(kind):
    rng = random.Random(17)
    hits, reps = 0, 2000
    for _ in range(reps):
        if kind == "samples":
            b = budget_from_samples([rng.gauss(3.0, 2.0) for _ in range(12)])
            truth = 3.0
        else:
            k = sum(rng.random() < 0.2 for _ in range(150))
            b = budget_from_counts(k, 150)
            truth = 0.2
        hits += b.ci_low <= truth <= b.ci_high
    sd = math.sqrt(reps * 0.95 * 0.05)
    assert abs(hits - 0.95 * reps) <= 3 * sd + (12 if kind == "counts" else 0)  # Wilson is approximate


def test_residual_budget_separates_noise_from_model_error():
    rng = random.Random(23)
    xs = [k / 50 for k in range(200)]
    truth = [math.sin(x) for x in xs]
    meas = [y + rng.gauss(0.0, 0.05) for y in truth]
    ok = budget_from_residuals(meas, truth, noise_sigma=0.05)
    assert not ok.discrepancy_resolved and ok.dof == 200
    assert ok.p_value == pytest.approx(stats.chi2.sf(ok.chi2, 200), rel=1e-10)
    wrong = budget_from_residuals(meas, [x - x ** 3 / 6 for x in xs], noise_sigma=0.05, n_params=1)
    assert wrong.discrepancy_resolved and wrong.dof == 199
    assert "χ²" in wrong.summary()


@pytest.mark.parametrize("call", [
    lambda: budget_from_samples([1.0]),
    lambda: budget_from_samples([1.0, float("nan")]),
    lambda: budget_from_samples([1.0, 2.0], confidence=1.0),
    lambda: budget_from_counts(3, 0),
    lambda: budget_from_counts(5, 4),
    lambda: budget_from_counts(True, 4),
    lambda: budget_from_counts(1, 4, model_value=1.5),
    lambda: budget_from_residuals([1.0], [1.0, 2.0], 1.0),
    lambda: budget_from_residuals([1.0], [1.0], 0.0),
    lambda: budget_from_residuals([1.0], [1.0], 1.0, n_params=1),
    lambda: regularized_beta(0.0, 1.0, 0.5),
    lambda: regularized_beta(1.0, 1.0, 1.5),
    lambda: regularized_gamma_q(-1.0, 1.0),
    lambda: student_t_sf2(1.0, 0),
    lambda: student_t_quantile(1.2, 3),
    lambda: binomial_two_sided_p(3, 2, 0.5),
])
def test_invalid_inputs_are_rejected(call):
    with pytest.raises(SignalsError):
        call()


def test_zero_spread_samples():
    b = budget_from_samples([2.0, 2.0, 2.0], model_value=2.0)
    assert b.standard_error == 0.0 and b.p_value == 1.0 and not b.discrepancy_resolved
    assert budget_from_samples([2.0, 2.0], model_value=1.0).discrepancy_resolved
