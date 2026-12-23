"""Estimación, MIMO, arrays, detección, procesos y Wiener, contrastados con numpy/scipy."""

import math

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")

from academic_core.domain.signals import mimo_communications as MIMO
from academic_core.domain.signals import parameter_estimation as PE
from academic_core.domain.signals import sensor_array_processing as SA
from academic_core.domain.signals import signal_detection as SD
from academic_core.domain.signals import stochastic_processes as SP
from academic_core.domain.signals.wiener_filtering import design_wiener_filter, design_wiener_noncausal

rng = np.random.default_rng(23)


def conv_matrix(symbols, n, L):
    return np.array([[symbols[i - k] if 0 <= i - k < len(symbols) else 0.0 for k in range(L)] for i in range(n)])


def test_bounds_and_amplitude():
    A, sigma, N = 2.0, 0.5, 10
    assert PE.crlb_frequency(A, sigma, N) == pytest.approx(12 * sigma ** 2 / (A ** 2 * N * (N ** 2 - 1)) / (4 * math.pi ** 2))
    t = [1.0, 2.0, -1.0]
    out = PE.estimate_amplitude_ml([2.0, 4.5, -2.0], t, 3.0)
    assert out.estimate == pytest.approx(13.0 / 6.0) and out.posterior_or_crlb_variance == pytest.approx(9.0 / 6.0)


def test_channel_ls_and_mmse():
    s = list(rng.choice([-1.0, 1.0], size=20))
    y = list(np.convolve(s, [0.9, -0.4, 0.2])[:22] + 0.3 * rng.normal(size=22))
    S = conv_matrix(s, len(y), 3)
    cov = np.array([[2.0, 0.3, 0.0], [0.3, 1.0, 0.1], [0.0, 0.1, 0.5]])
    ls = np.linalg.lstsq(S, y, rcond=None)[0]
    out = PE.estimate_channel_ls(y, s, 3)
    assert out.taps == pytest.approx(list(ls)) and out.residual_variance == pytest.approx(np.mean((y - S @ ls) ** 2))
    for prior, inv in ((None, np.eye(3)), (cov.tolist(), np.linalg.inv(cov))):
        ref = np.linalg.solve(S.T @ S + 4.0 * inv, S.T @ y)
        out = PE.estimate_channel_mmse(y, s, 3, 2.0, prior)
        assert out.taps == pytest.approx(list(ref))
        assert out.residual_variance == pytest.approx(np.mean((y - S @ ref) ** 2))


def test_delay_estimate_and_its_bound():
    template = [0.0, 1.0, 3.0, 4.0, 3.0, 1.0, 0.0]
    x = [0.0] * 20
    for i, v in enumerate(template):
        x[6 + i] = 2.0 * v
    out = PE.estimate_delay_ml(x, template, 0.5)
    assert out.delay_samples == pytest.approx(6.0, abs=1e-6) and out.amplitude == pytest.approx(2.0)
    deriv2 = sum(((template[k + 1] - template[k - 1]) / 2) ** 2 for k in range(1, 6))
    assert out.crlb_variance == pytest.approx(0.25 / (4.0 * deriv2))


def test_quadrature_estimate_and_bounds():
    N, F, sigma = 40, 0.13, 0.7
    k = np.arange(N)
    x = 1.5 * np.cos(2 * np.pi * F * k) + 2.0 * np.sin(2 * np.pi * F * k)
    out = PE.estimate_quadrature_ls(list(x), F, sigma)
    H = np.column_stack([np.cos(2 * np.pi * F * k), np.sin(2 * np.pi * F * k)])
    cov = sigma ** 2 * np.linalg.inv(H.T @ H)
    a, b = 1.5, 2.0
    ja, jp = np.array([a, b]) / 2.5, np.array([-b, a]) / 6.25
    assert (out.alpha, out.beta, out.amplitude) == (pytest.approx(a), pytest.approx(b), pytest.approx(2.5))
    assert out.var_amplitude_crlb == pytest.approx(ja @ cov @ ja)
    assert out.var_phase_crlb == pytest.approx(jp @ cov @ jp)


def test_mimo_linear_algebra_precoders_and_capacity():
    H = rng.normal(size=(2, 3)) + 1j * rng.normal(size=(2, 3))
    M = [[2 + 1j, 0.5], [-1j, 1.5]]
    assert np.array(MIMO.complex_matrix_inverse(M)) == pytest.approx(np.linalg.inv(np.array(M)))
    sv = np.linalg.svd(H, compute_uv=False) ** 2
    assert MIMO.singular_values_squared(H.tolist()) == pytest.approx(sorted(sv, reverse=True))

    def norm(W, p):
        return W * math.sqrt(p) / np.linalg.norm(W)

    W = H.conj().T @ np.linalg.inv(H @ H.conj().T + 3 / 10 ** (0.7) * np.eye(2))
    assert np.array(MIMO.precoder_mmse(H.tolist(), 7.0, 2.0)) == pytest.approx(norm(W, 2.0))
    assert np.array(MIMO.precoder_mrt(H.tolist(), 2.0)) == pytest.approx(norm(H.conj().T, 2.0))
    for snr_db, p in ((-3.0, 1.0), (10.0, 2.0)):
        total = p * 10 ** (snr_db / 10)
        inv = np.sort(1 / sv)
        for active in range(len(inv), 0, -1):
            mu = (total + inv[:active].sum()) / active
            if mu > inv[active - 1]:
                break
        ref = sum(math.log2(mu / c) for c in inv[:active])
        assert MIMO.mimo_capacity_waterfilling(H.tolist(), snr_db, p) == pytest.approx(ref)


def test_array_response_and_delays():
    pos = [[0.0, 0.0], [0.5, 0.0], [1.0, 0.0]]
    a = np.array(SA.steering_vector(pos, 0.4, 1.0))
    w = np.array([1.0, 2.0 + 1j, -0.5j])
    ref = abs(np.vdot(w, a)) / (np.linalg.norm(w) * math.sqrt(3))
    assert SA.array_response(list(w), pos, 0.4, 1.0) == pytest.approx(ref)
    n = np.arange(200)
    pulse = lambda d: list(np.exp(-((n - 80 - d) / 6.0) ** 2))  # noqa: E731
    for delay in (0.0, 3.0, 4.4, -2.6):
        assert SA.estimate_delay_between_sensors(pulse(0.0), pulse(delay), 12) == pytest.approx(delay, abs=0.15)


def test_direction_of_arrival_power_and_mvdr():
    pos = [[0.0, 0.0], [0.5, 0.0]]
    sig = [list(rng.normal(size=32) + 2.0), list(rng.normal(size=32) - 1.0)]
    best, angles, powers = SA.estimate_direction_of_arrival(sig, pos, 340.0, 1e-3, angles_rad=[0.0, 0.7])
    ref = [np.mean(np.array(SA.delay_and_sum_beamform(sig, pos, a, 340.0, 1e-3)) ** 2) for a in angles]
    assert powers == pytest.approx(ref) and best == angles[int(np.argmax(ref))]
    out = SA.mvdr_beamformer(sig, pos, 0.3, 1.0, regularization=0.01)
    X = np.array(sig) - np.mean(sig, axis=1, keepdims=True)
    R = X @ X.T / 32 + 0.01 * np.eye(2)
    a = np.array(SA.steering_vector(pos, 0.3, 1.0))
    wv = np.linalg.solve(R, a) / (a.conj() @ np.linalg.solve(R, a))
    assert np.array(out.weights) == pytest.approx(wv)
    assert out.output_power == pytest.approx((wv.conj() @ R @ wv).real)


def test_binary_detector_and_monte_carlo_bookkeeping():
    out = SD.binary_known_signal_detector([0.9, 0.2], [0.0, 0.0], [1.0, 1.0], 3.0, prior1=0.25)
    assert out.threshold_log_ratio == pytest.approx(math.log(3)) and out.threshold_z == pytest.approx(9 * math.log(3))
    assert out.log_likelihood_ratio == pytest.approx((2 * 1.1 - 2) / 9) and out.decision == 0
    mc = SD.simulate_detection_mc([[0.0], [2.0]], 1.0, 4000, 3)
    assert mc.overall_correct_probability == pytest.approx((mc.confusion[0][0] + mc.confusion[1][1]) / 8000)
    assert mc.overall_correct_probability == pytest.approx(0.8413, abs=0.015)  # 1 - Q(1)


def test_processes():
    rep = SP.covariance_properties([2.0, 1.0])
    assert rep.condition_number == pytest.approx(3.0) and rep.is_positive_semidefinite
    bad = SP.covariance_properties([1.0, 2.0])
    assert bad.condition_number == float("inf") and not bad.is_positive_semidefinite
    ergo = SP.ergodicity_report(0.5, 1.0, 400, 3, 9)
    assert ergo.theoretical_variance == pytest.approx(4 / 3)
    assert ergo.temporal_variance_rel_error == pytest.approx(abs(ergo.temporal_variance_average - 4 / 3) / (4 / 3))
    import random

    r = random.Random(5)
    w = [r.gauss(0.0, 2.0) for _ in range(6 + 2)]
    ref = signal.lfilter([1.0, 0.5, -0.3], [1.0], w)[2:]
    assert SP.generate_ma_process([1.0, 0.5, -0.3], 2.0, 6, 5) == pytest.approx(list(ref))
    F = [0.0, 0.1, 0.37]
    b, a = [1.0, 0.4], [2.0, -1.0, 0.5]
    H = signal.freqz(b, a, worN=2 * np.pi * np.array(F))[1]
    assert SP.theoretical_psd_arma(a, b, 3.0, F) == pytest.approx(list(3 * np.abs(H) ** 2))
    assert SP.output_psd_from_filter(F, [1.0, 2.0, 3.0], b, a) == pytest.approx(list(np.abs(H) ** 2 * [1, 2, 3]))


def test_wiener_causal_and_centred():
    x = rng.normal(size=80) + 0.5
    d = signal.lfilter([0.7, -0.3, 0.2], [1.0], x) + 1.0 + 0.1 * rng.normal(size=80)
    xc, dc = x - x.mean(), d - d.mean()
    out = design_wiener_filter(list(x), list(d), 3)
    X = np.array([[xc[t - k] for k in range(3)] for t in range(2, 80)])
    R_w = np.array(out.coeffs)
    y = d.mean() + X @ R_w
    assert out.output == pytest.approx(list(y)) and out.error == pytest.approx(list(d[2:] - y))
    assert R_w == pytest.approx(np.linalg.lstsq(X, dc[2:], rcond=None)[0], abs=0.02)
    out = design_wiener_noncausal(list(x), list(d), 2)
    X = np.array([[xc[t + k] for k in range(-2, 3)] for t in range(2, 78)])
    y = d.mean() + X @ np.array(out.coeffs)
    assert out.output == pytest.approx(list(y)) and out.mmse_empirical == pytest.approx(np.mean((d[2:78] - y) ** 2))
    assert np.array(out.coeffs) == pytest.approx(np.linalg.lstsq(X, dc[2:78], rcond=None)[0], abs=0.02)
