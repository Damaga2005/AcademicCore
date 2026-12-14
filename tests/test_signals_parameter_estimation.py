# SPDX-License-Identifier: MIT
"""Tests de estimacion de parametros (parameter_estimation.py).

Oraculos: verdad de generacion sembrada (amplitud/frecuencia/retardo/
canal conocidos), CRLB cerradas, Levinson sobre la autocorrelacion
teorica exacta, y acuerdo entre Burg/Yule-Walker/covarianza.
"""

import math
import random

import pytest

from academic_core.domain.circuits.signals.parameter_estimation import (
    amplitude_estimation_mc,
    crlb_amplitude,
    crlb_frequency,
    estimate_amplitude_map,
    estimate_amplitude_ml,
    estimate_ar_burg,
    estimate_ar_covariance,
    estimate_ar_yule_walker,
    estimate_channel_ls,
    estimate_channel_mmse,
    estimate_delay_ml,
    estimate_doppler_shift,
    estimate_frequency_ml,
    estimate_quadrature_ls,
    levinson_durbin,
)
from academic_core.domain.circuits.signals.stochastic_processes import (
    generate_ar1_process,
    generate_arma_process,
    theoretical_autocorrelation_ar1,
)


def _interp(s, pos):
    lo = int(math.floor(pos))
    fr = pos - lo
    if lo < 0 or lo + 1 >= len(s):
        return 0.0
    return s[lo] * (1.0 - fr) + s[lo + 1] * fr


def test_amplitude_ml_mc_matches_crlb():
    tmpl = [math.cos(0.5 * i) for i in range(64)]
    rep = amplitude_estimation_mc(tmpl, 1.7, 0.4, 600, seed=5)
    crlb = crlb_amplitude(tmpl, 0.4)
    assert abs(rep.bias) < 4.0 * math.sqrt(crlb / 600)
    assert rep.variance == pytest.approx(crlb, rel=0.25)
    assert rep.mse >= rep.variance - 1e-12
    # MAP con priori centrada en la verdad reduce el MSE frente a ML.
    rng = random.Random(1)
    x = [1.7 * s + rng.gauss(0, 0.4) for s in tmpl]
    ml = estimate_amplitude_ml(x, tmpl, 0.4)
    mp = estimate_amplitude_map(x, tmpl, 0.4, prior_mean=1.7, prior_var=0.01)
    assert abs(mp.estimate - 1.7) < abs(ml.estimate - 1.7)
    assert mp.posterior_or_crlb_variance < ml.posterior_or_crlb_variance


def test_quadrature_and_frequency_estimation():
    rng = random.Random(2)
    N, F, A, phi = 256, 0.11, 2.0, 0.7
    x = [A * math.cos(2 * math.pi * F * n + phi) + rng.gauss(0, 0.3) for n in range(N)]
    q = estimate_quadrature_ls(x, F, 0.3)
    assert q.amplitude == pytest.approx(A, abs=0.05)
    # Modelo: alpha cos + beta sin = A cos(wt - phi_model), phi_model = -phi.
    assert q.phase_rad == pytest.approx(-phi, abs=0.05)
    assert q.var_phase_crlb > 0
    fe = estimate_frequency_ml(x, 0.3)
    sd = math.sqrt(crlb_frequency(A, 0.3, N))
    assert abs(fe.freq_norm - F) < max(6.0 * sd, 2e-4)
    assert fe.amplitude == pytest.approx(A, abs=0.08)
    assert fe.crlb_variance == pytest.approx(crlb_frequency(fe.amplitude, 0.3, N))


def test_doppler_shift_is_frequency_offset():
    rng = random.Random(4)
    fc = 0.2
    x = [math.cos(2 * math.pi * (fc + 0.01) * n) + rng.gauss(0, 0.1) for n in range(256)]
    dop = estimate_doppler_shift(x, fc, 0.1)
    assert dop.freq_norm == pytest.approx(0.01, abs=5e-4)


def test_delay_estimation_fractional():
    s = [math.exp(-((i - 15) ** 2) / 18.0) for i in range(31)]
    rng = random.Random(9)
    d_true = 7.3
    x = [2.0 * _interp(s, n - d_true) + rng.gauss(0, 0.05) for n in range(80)]
    est = estimate_delay_ml(x, s, 0.05)
    assert est.delay_samples == pytest.approx(d_true, abs=0.25)
    assert est.amplitude == pytest.approx(2.0, abs=0.1)
    assert est.crlb_variance > 0


def test_levinson_on_theory_is_exact():
    r = theoretical_autocorrelation_ar1(0.8, 1.0, 4)
    res = levinson_durbin(r, 2)
    assert res.predictor_coeffs == pytest.approx([0.8, 0.0], abs=1e-12)
    assert res.residual_variance == pytest.approx(1.0, abs=1e-12)
    # AR(2) teorico: autocorrelacion via recursion de Yule-Walker en el test.
    a1, a2 = 1.0, -0.4
    # rho0=1, rho1=a1/(1-a2); rho_k = a1 rho_{k-1}+a2 rho_{k-2}
    rho1 = a1 / (1.0 - a2)
    # varianza con sigma_e^2=1: R0 = (1-a2)/((1+a2)((1-a2)^2-a1^2))
    R0 = (1.0 - a2) / ((1.0 + a2) * ((1.0 - a2) ** 2 - a1 ** 2))
    rho = [R0, R0 * rho1]
    for _k in range(2):
        rho.append(a1 * rho[-1] + a2 * rho[-2])
    res2 = levinson_durbin(rho, 2)
    assert res2.predictor_coeffs == pytest.approx([a1, a2], abs=1e-10)
    assert res2.residual_variance == pytest.approx(1.0, abs=1e-10)


def test_ar_estimators_agree_on_ar1_and_ar2():
    x1 = generate_ar1_process(0.8, 1.0, 40000, seed=1)
    for fn in (estimate_ar_burg, estimate_ar_yule_walker, estimate_ar_covariance):
        r = fn(x1, 1)
        assert r.predictor_coeffs[0] == pytest.approx(0.8, abs=0.02)
        assert r.residual_variance == pytest.approx(1.0, rel=0.05)
    rng = random.Random(3)
    w = [rng.gauss(0, 1) for _ in range(60000)]
    xx = [0.0] * 60000
    for n in range(2, 60000):
        xx[n] = xx[n - 1] - 0.4 * xx[n - 2] + w[n]
    xx = xx[2000:]
    burg = estimate_ar_burg(xx, 2)
    yw = estimate_ar_yule_walker(xx, 2)
    assert burg.predictor_coeffs == pytest.approx([1.0, -0.4], abs=0.03)
    assert burg.predictor_coeffs == pytest.approx(yw.predictor_coeffs, abs=0.02)


def test_channel_estimation_ls_mmse():
    rng = random.Random(4)
    h_true = [0.8, -0.3, 0.15]
    syms = [rng.choice([-1.0, 1.0]) for _ in range(600)]
    y = []
    for n in range(len(syms) + 2):
        acc = sum(hk * syms[n - k] for k, hk in enumerate(h_true) if 0 <= n - k < len(syms))
        y.append(acc + rng.gauss(0, 0.05))
    ls = estimate_channel_ls(y, syms, 3)
    mm = estimate_channel_mmse(y, syms, 3, 0.05)
    for got, exp in zip(ls.taps, h_true):
        assert got == pytest.approx(exp, abs=0.02)
    for got, exp in zip(mm.taps, h_true):
        assert got == pytest.approx(exp, abs=0.02)


def test_estimation_validation():
    with pytest.raises(Exception):
        estimate_amplitude_ml([1.0], [1.0, 2.0], 1.0)
    with pytest.raises(Exception):
        estimate_quadrature_ls([0.0, 0.0, 0.0], 0.1, 1.0)  # amplitud nula
    with pytest.raises(Exception):
        estimate_delay_ml([1.0], [1.0, 2.0, 3.0], 1.0)
    with pytest.raises(Exception):
        levinson_durbin([1.0], 2)