# SPDX-License-Identifier: MIT
"""Tests de Wiener (wiener_filtering.py). Oraculo: teoria R w = p en el test."""

import math
import random

import pytest

from academic_core.domain.signals.stochastic_processes import generate_ar1_process
from academic_core.domain.signals.wiener_filtering import (
    design_wiener_filter,
    design_wiener_from_correlations,
    design_wiener_noncausal,
    design_wiener_predictor,
    wiener_denoise_spectral,
    wiener_mmse_theory_from_correlations,
    wiener_noise_cancellation,
    wiener_spectral_gain,
)


def _denoise_setup(seed=8):
    rng = random.Random(3)
    s = generate_ar1_process(0.7, 1.0, 40000, seed=seed)
    x = [v + rng.gauss(0, 0.5) for v in s]
    return s, x


def test_wiener_empirical_matches_theory():
    s, x = _denoise_setup()
    res = design_wiener_filter(x, s, 16)
    var_s = 1.0 / (1.0 - 0.49)
    rs = [var_s * 0.7 ** k for k in range(16)]
    rxx = [rs[k] + (0.25 if k == 0 else 0.0) for k in range(16)]
    theory = design_wiener_from_correlations(rxx, rs, rs[0])
    assert res.coeffs == pytest.approx(theory.coeffs, abs=0.02)
    assert res.mmse_empirical == pytest.approx(theory.mmse_theory, rel=0.08)
    assert wiener_mmse_theory_from_correlations(rxx, rs, rs[0]) == pytest.approx(theory.mmse_theory)
    assert theory.mmse_theory < 0.25  # mejora sobre no filtrar (MSE = var ruido)


def test_wiener_from_correlations_closed_form_white():
    # x blanco var 1, d = x (sin ruido): w = [1,0,...], Jmin = 0.
    res = design_wiener_from_correlations([1.0, 0.0, 0.0], [1.0, 0.0, 0.0], 1.0)
    assert res.coeffs == pytest.approx([1.0, 0.0, 0.0])
    assert res.mmse_theory == pytest.approx(0.0, abs=1e-12)


def test_wiener_predictor_ar1():
    s = generate_ar1_process(0.7, 1.0, 40000, seed=8)
    pred = design_wiener_predictor(s, 4, prediction_horizon=1)
    assert pred.coeffs == pytest.approx([0.7, 0.0, 0.0, 0.0], abs=0.02)
    assert pred.mmse_empirical == pytest.approx(1.0, rel=0.06)


def test_wiener_noncausal_beats_causal():
    s, x = _denoise_setup()
    causal = design_wiener_filter(x, s, 16)
    noncausal = design_wiener_noncausal(x, s, 8)
    assert noncausal.mmse_empirical < causal.mmse_empirical


def test_wiener_noise_cancellation():
    rng = random.Random(6)
    clean = generate_ar1_process(0.9, 1.0, 30000, seed=5)
    noise = [rng.gauss(0, 1) for _ in range(30000)]
    ref = [0.6 * noise[n] - (0.4 * noise[n - 1] if n > 0 else 0.0) for n in range(30000)]
    primary = [clean[n] + ref[n] for n in range(30000)]
    cleaned, _res = wiener_noise_cancellation(primary, ref, 8)
    resid = [cleaned[i] - clean[i] for i in range(1000, 30000)]
    mse = sum(e * e for e in resid) / len(resid)
    assert mse < 0.05  # ruido de partida: varianza 0.52


def test_wiener_spectral_gain_and_denoise():
    assert wiener_spectral_gain([4.0, 0.0], [1.0, 1.0]) == pytest.approx([0.8, 0.0])
    rng = random.Random(7)
    N = 4096
    s = generate_ar1_process(0.85, 1.0, N, seed=7)
    x = [v + rng.gauss(0, 0.6) for v in s]
    Ss = []
    for k in range(N):
        F = k / N if k <= N // 2 else k / N - 1.0
        den = abs(1 - 0.85 * complex(math.cos(2 * math.pi * F), -math.sin(2 * math.pi * F))) ** 2
        Ss.append(1.0 / den)
    y = wiener_denoise_spectral(x, Ss, [0.36] * N)
    mse_in = sum((x[i] - s[i]) ** 2 for i in range(N)) / N
    mse_out = sum((y[i] - s[i]) ** 2 for i in range(N)) / N
    assert mse_out < 0.8 * mse_in
    with pytest.raises(Exception):
        wiener_spectral_gain([1.0], [1.0, 2.0])


def test_autocorrelation_statistics_rejects_invalid_statements():
    from academic_core.application.signals_service import SignalsService
    from academic_core.domain.signals.errors import SignalsError

    for args in (([], [0], 1), ([0.0, 0.5], [0], 1), ([1.0, float("nan")], [0], 1), ([1.0], [], 1), ([1.0], [0, 0], 1)):
        with pytest.raises(SignalsError):
            SignalsService.autocorrelation_mse_statistics(*args)
