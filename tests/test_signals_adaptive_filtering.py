# SPDX-License-Identifier: MIT
"""Tests adaptativos (adaptive_filtering.py). Oraculo: planta conocida y Wiener LS."""

import math
import random

import pytest

from academic_core.domain.circuits.signals.adaptive_filtering import (
    adaptive_noise_cancellation,
    adaptive_system_identification,
    coefficient_misalignment,
    estimate_convergence_time,
    learning_curve_mse,
    lms_filter,
    lms_misadjustment,
    lms_stability_bound,
    nlms_misadjustment,
    rls_filter,
)
from academic_core.domain.circuits.signals.stochastic_processes import (
    generate_ar1_process,
    symmetric_eigen_decomposition,
)
from academic_core.domain.circuits.signals.wiener_filtering import design_wiener_filter


def _identification_setup():
    rng = random.Random(11)
    h_true = [0.8, -0.35, 0.2, 0.1]
    N = 20000
    x = generate_ar1_process(0.6, 1.0, N, seed=12)
    d = []
    for n in range(N):
        acc = sum(h_true[k] * (x[n - k] if n - k >= 0 else 0.0) for k in range(4))
        d.append(acc + rng.gauss(0, 0.2))
    return x, d, h_true


def test_lms_nlms_identify_and_converge_to_wiener():
    x, d, h_true = _identification_setup()
    wien = design_wiener_filter(x, d, 4)
    for algo, mu in (("nlms", 0.3), ("lms", 0.04)):
        res = lms_filter(x, d, 4, mu, algorithm=algo)
        assert coefficient_misalignment(res.coeffs_final, h_true) < 0.03
        assert res.coeffs_final == pytest.approx(wien.coeffs, abs=0.08)
        tail = res.error[-3000:]
        mse = sum(e * e for e in tail) / len(tail)
        assert mse == pytest.approx(0.04, rel=0.45)  # sigma^2 (1+M), M moderado


def test_rls_matches_least_squares_and_tracks():
    x, d, h_true = _identification_setup()
    res = rls_filter(x, d, 4, forgetting_factor=1.0)
    wien = design_wiener_filter(x, d, 4)
    assert res.coeffs_final == pytest.approx(wien.coeffs, abs=0.01)
    # Seguimiento tras cambio de planta con olvido.
    rng = random.Random(31)
    h2 = [-0.5, 0.6, 0.1, 0.0]
    d2 = []
    N = len(x)
    for n in range(N):
        hh = h_true if n < N // 2 else h2
        d2.append(sum(hh[k] * (x[n - k] if n - k >= 0 else 0.0) for k in range(4)) + rng.gauss(0, 0.2))
    tracked = rls_filter(x, d2, 4, forgetting_factor=0.98)
    assert coefficient_misalignment(tracked.coeffs_final, h2) < 0.02


def test_stability_bounds_and_misadjustment_theory():
    # R = [[2,1],[1,2]]: autovalores 3 y 1.
    R = [[2.0, 1.0], [1.0, 2.0]]
    vals, _ = symmetric_eigen_decomposition(R)
    assert vals == pytest.approx([3.0, 1.0])
    mu_max, mu_prac = lms_stability_bound(R)
    assert mu_max == pytest.approx(2.0 / 3.0)
    assert mu_prac == pytest.approx(2.0 / 4.0)
    assert lms_misadjustment(0.1, R) == pytest.approx(0.1 * 4.0 / (2.0 - 0.4))
    assert nlms_misadjustment(0.5) == pytest.approx(0.5 / 1.5)
    with pytest.raises(Exception):
        lms_filter([1.0, 2.0], [1.0, 2.0], 1, 0.0)
    with pytest.raises(Exception):
        lms_filter([1.0, 2.0], [1.0, 2.0], 1, 2.0, algorithm="nlms")
    with pytest.raises(Exception):
        rls_filter([1.0, 2.0], [1.0, 2.0], 1, forgetting_factor=1.5)


def test_learning_curve_and_convergence_time():
    x, d, _h = _identification_setup()
    res = lms_filter(x, d, 4, 0.3, algorithm="nlms")
    curve = learning_curve_mse(res.error, window=256)
    steady = sum(curve[-100:]) / 100
    t_conv = estimate_convergence_time(curve, steady, tolerance_fraction=0.5)
    assert 0 < t_conv < len(curve)
    assert curve[0] > curve[-1] * 5  # aprendizaje desde MSE inicial grande


def test_adaptive_noise_cancellation():
    rng = random.Random(21)
    clean = generate_ar1_process(0.9, 1.0, 30000, seed=22)
    noise = [rng.gauss(0, 1) for _ in range(30000)]
    ref = [0.7 * noise[n] - (0.3 * noise[n - 1] if n > 0 else 0.0) for n in range(30000)]
    primary = [clean[n] + ref[n] for n in range(30000)]
    canc = adaptive_noise_cancellation(primary, ref, 6, 0.05, "nlms")
    resid = [canc.error[i] - clean[i] for i in range(20000, 30000)]
    mse_resid = sum(e * e for e in resid) / len(resid)
    assert mse_resid < 0.35  # ruido original var ~0.58; el exceso adaptativo es pequeno con mu chico
    ident = adaptive_system_identification(ref, primary, 6, 0.05, "nlms")
    assert ident.coeffs_final[0] == pytest.approx(1.0, abs=0.15)