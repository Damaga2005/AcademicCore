# SPDX-License-Identifier: MIT
"""Tests de procesos estocasticos (stochastic_processes.py).

Oraculos: formulas teoricas AR/MA/ARMA escritas en el test, identidad de
Parseval integral PSD = varianza, autovalores contra numpy si esta
disponible, y reproducibilidad por semilla.
"""

import math

import pytest

from academic_core.domain.circuits.signals.stochastic_processes import (
    covariance_properties,
    ergodicity_report,
    estimate_autocorrelation,
    estimate_cross_correlation,
    generate_ar1_process,
    generate_arma_process,
    generate_ma_process,
    output_psd_from_filter,
    stochastic_scene_ar1,
    symmetric_eigen_decomposition,
    theoretical_autocorrelation_ar1,
    theoretical_psd_ar1,
    theoretical_psd_ma,
    theoretical_psd_arma,
    toeplitz_covariance_matrix,
)


def _mean_var(x):
    mu = sum(x) / len(x)
    return mu, sum((v - mu) ** 2 for v in x) / len(x)


def test_autocorrelation_estimators_match_definition():
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    mu = 3.0
    c = [v - mu for v in x]
    est = estimate_autocorrelation(x, 2, remove_mean=True)
    for k in range(3):
        s = sum(c[i] * c[i + k] for i in range(5 - k))
        assert est.biased[k] == pytest.approx(s / 5)
        assert est.unbiased[k] == pytest.approx(s / (5 - k))
    # Sin quitar la media, r[0] = media de cuadrados.
    est2 = estimate_autocorrelation(x, 0, remove_mean=False)
    assert est2.biased[0] == pytest.approx(sum(v * v for v in x) / 5)
    with pytest.raises(Exception):
        estimate_autocorrelation(x, 5)


def test_ar1_generation_matches_theory_statistically():
    x = generate_ar1_process(0.7, 1.0, 60000, seed=42)
    _, var = _mean_var(x)
    theo_var = 1.0 / (1.0 - 0.49)
    assert var == pytest.approx(theo_var, rel=0.06)
    est = estimate_autocorrelation(x, 3, remove_mean=True)
    theory = theoretical_autocorrelation_ar1(0.7, 1.0, 3)
    for got, exp in zip(est.unbiased, theory):
        assert got == pytest.approx(exp, rel=0.08)
    # Reproducibilidad exacta por semilla y sensibilidad a la semilla.
    assert generate_ar1_process(0.7, 1.0, 50, seed=7) == generate_ar1_process(0.7, 1.0, 50, seed=7)
    assert generate_ar1_process(0.7, 1.0, 50, seed=7) != generate_ar1_process(0.7, 1.0, 50, seed=8)
    with pytest.raises(Exception):
        generate_ar1_process(1.0, 1.0, 10, seed=1)


def test_toeplitz_and_psd_properties():
    r = theoretical_autocorrelation_ar1(0.6, 2.0, 4)
    mat = toeplitz_covariance_matrix(r)
    assert mat[0][2] == pytest.approx(r[2])
    assert mat[2][4] == pytest.approx(r[2])
    props = covariance_properties(r)
    assert props.is_positive_semidefinite
    assert props.min_eigenvalue > 0
    # Una secuencia que no es autocorrelacion valida no es definida positiva.
    bad = covariance_properties([1.0, 2.0, 1.0])
    assert not bad.is_positive_semidefinite


def test_symmetric_eigen_decomposition_vs_numpy():
    np = pytest.importorskip("numpy")
    A = [[2.0, 1.0, 0.5], [1.0, 3.0, 0.25], [0.5, 0.25, 1.0]]
    vals, vecs = symmetric_eigen_decomposition(A)
    ref = sorted(np.linalg.eigvalsh(np.array(A)).tolist(), reverse=True)
    assert vals == pytest.approx(ref, abs=1e-10)
    for lam, v in zip(vals, vecs):
        Av = [sum(A[i][j] * v[j] for j in range(3)) for i in range(3)]
        assert Av == pytest.approx([lam * t for t in v], abs=1e-9)


def test_ma_arma_psd_parseval_and_sample_variance():
    # MA: integral de la PSD bilateral = sigma^2 * sum(b^2).
    b = [1.0, 0.5, -0.25]
    freqs = [i / 4000 for i in range(4000)]
    S = theoretical_psd_ma(b, 2.0, freqs)
    assert sum(S) / len(S) == pytest.approx(2.0 * sum(v * v for v in b), rel=1e-9)
    # ARMA: varianza muestral larga ~ integral de su PSD teorica.
    S2 = theoretical_psd_arma([1.0, -0.5], [1.0, 0.3], 1.0, freqs)
    theo_var = sum(S2) / len(S2)
    x = generate_arma_process([1.0, -0.5], [1.0, 0.3], 1.0, 120000, seed=11)
    _, var = _mean_var(x)
    assert var == pytest.approx(theo_var, rel=0.05)
    # Generacion MA reproducibe y varianza correcta.
    y = generate_ma_process(b, 1.5, 20000, seed=3)
    _, vary = _mean_var(y)
    assert vary == pytest.approx(1.5 ** 2 * sum(v * v for v in b), rel=0.06)


def test_output_psd_from_filter_white_input():
    # Entrada blanca S_x = sigma^2; salida = |H|^2 sigma^2, y su integral
    # es sigma^2 * sum(h^2) para un FIR (Parseval en frecuencia).
    h = [0.5, 0.25, -0.125]
    freqs = [i / 4000 for i in range(4000)]
    Sy = output_psd_from_filter(freqs, [3.0] * len(freqs), h, [1.0])
    assert sum(Sy) / len(Sy) == pytest.approx(3.0 * sum(v * v for v in h), rel=1e-9)
    with pytest.raises(Exception):
        output_psd_from_filter(freqs, [1.0], h, [1.0])


def test_cross_correlation_peak_at_delay():
    x = generate_ar1_process(0.5, 1.0, 20000, seed=5)
    y = [0.0, 0.0] + x[:-2]
    cc = estimate_cross_correlation(x, y, 5)
    k_peak = cc.lags[max(range(len(cc.biased)), key=lambda i: cc.biased[i])]
    assert k_peak == 2
    # r_xy[k] = r_yx[-k] (simetria por construccion en el estimador).
    cc2 = estimate_cross_correlation(y, x, 5)
    assert cc2.biased == pytest.approx(cc.biased[::-1], abs=1e-12)


def test_ergodicity_and_scene():
    rep = ergodicity_report(0.6, 1.0, 4000, 60, seed=3)
    assert rep.theoretical_variance == pytest.approx(1.0 / (1.0 - 0.36))
    assert rep.temporal_variance_average == pytest.approx(rep.theoretical_variance, rel=0.05)
    scene = stochastic_scene_ar1(0.7, 1.0, n_samples=8192, seed=7, max_lag=4, fm_hz=1000.0)
    assert scene.covariance.is_positive_semidefinite
    for got, exp in zip(scene.autocorr_unbiased, scene.autocorr_theory):
        assert got == pytest.approx(exp, rel=0.15)
    # La PSD de Welch en banda media sigue a la teoria (tolerancia teo./est.).
    mid = len(scene.psd_freqs_hz) // 2
    assert scene.psd_welch_one_sided[mid] == pytest.approx(scene.psd_theory_one_sided[mid], rel=0.35)
    # Suma de la PSD bilateral AR(1) = varianza teorica.
    freqs = [i / 4000 for i in range(4000)]
    S = theoretical_psd_ar1(0.7, 1.0, freqs)
    assert sum(S) / len(S) == pytest.approx(1.0 / (1.0 - 0.49), rel=1e-6)