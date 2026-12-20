# SPDX-License-Identifier: MIT
"""Monte Carlo frente a teoría con intervalos de confianza (SIG-GAP-04 punto 4, 2026-12-20).

Cada simulador sembrado del motor (inventario en ``tools/signals_monte_carlo_inventory.py``)
se compara con una fórmula cerrada escrita aquí, sin reutilizar el código del motor:
Q(x) = ½·erfc(x/√2) de ``math``; SER exacta de M-QAM cuadrada; BER media en Rayleigh y
MRC de Proakis (Digital Communications, 5.ª ed., ec. 13.4-15); varianzas de AR/MA por
la respuesta impulsional calculada con ``scipy.signal.lfilter``.

Intervalos: proporciones con Clopper-Pearson exacto (``scipy.stats.beta``) al 99,9 %;
medias con ±3,29 errores típicos (99,9 % normal); varianzas con el IC χ² al 99,9 %. Las
semillas son fijas, así que cada prueba es determinista: el IC dice que el resultado
observado es compatible con la teoría, no que lo sea para toda semilla. Con ~40
comparaciones al 99,9 % la probabilidad de un falso fallo con semillas nuevas es ~4 %.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import signal as ss
from scipy import stats

from academic_core.domain.signals import monte_carlo_ber as MC, trs_advanced as TA
from academic_core.domain.signals.audio_dither import AudioDitherQuantizer, DitherKind
from academic_core.domain.signals.dtmf_sequences import DTMFSequenceDialer
from academic_core.domain.signals.mimo_communications import generate_rayleigh_channel, simulate_diversity_ber
from academic_core.domain.signals.ofdm_modulation import simulate_ofdm_ber
from academic_core.domain.signals.parameter_estimation import amplitude_estimation_mc, estimator_mc
from academic_core.domain.signals.signal_detection import simulate_detection_mc
from academic_core.domain.signals.stochastic_processes import (
    ergodicity_report, generate_ar1_process, generate_arma_process, generate_ma_process, stochastic_scene_ar1)
from academic_core.domain.signals.trs_digital import ModulationKind, simulate_noisy_constellation

ALPHA = 1e-3
Z = stats.norm.ppf(1 - ALPHA / 2)  # 3,29


def Q(x):
    return 0.5 * math.erfc(x / math.sqrt(2.0))


def cp_interval(k, n):
    lo = 0.0 if k == 0 else stats.beta.ppf(ALPHA / 2, k, n - k + 1)
    hi = 1.0 if k == n else stats.beta.ppf(1 - ALPHA / 2, k + 1, n - k)
    return lo, hi


def assert_in_cp(k, n, p):
    lo, hi = cp_interval(k, n)
    assert lo <= p <= hi, f"teoría {p:.4g} fuera del IC 99,9 % [{lo:.4g}, {hi:.4g}] ({k}/{n})"


def assert_var_in_chi2(sample_var, n, sigma2):
    """IC χ² para σ² desde una varianza muestral con n − 1 grados de libertad."""
    lo = (n - 1) * sample_var / stats.chi2.ppf(1 - ALPHA / 2, n - 1)
    hi = (n - 1) * sample_var / stats.chi2.ppf(ALPHA / 2, n - 1)
    assert lo <= sigma2 <= hi, (sample_var, sigma2, lo, hi)


def sqam_ser(M, es_n0):
    """SER exacta de M-QAM cuadrada en AWGN."""
    p = 2 * (1 - 1 / math.sqrt(M)) * Q(math.sqrt(3 * es_n0 / (M - 1)))
    return 1 - (1 - p) ** 2


# ------------------------------------------------ simulate_monte_carlo_ber (monte_carlo_ber)
@pytest.mark.parametrize("ebn0", [2.0, 4.0, 6.0])
def test_qpsk_ber_inside_the_theory_interval(ebn0):
    r = MC.simulate_monte_carlo_ber("QPSK", TA.ChannelImpairments(eb_n0_db=ebn0), num_symbols=20000, seed=11)
    assert_in_cp(r.bit_errors, r.num_bits, Q(math.sqrt(2 * 10 ** (ebn0 / 10))))


@pytest.mark.parametrize("kind,M,ebn0", [("64-QAM", 64, 12.0), ("256-QAM", 256, 16.0)])
def test_square_qam_ser_inside_the_exact_interval(kind, M, ebn0):
    r = MC.simulate_monte_carlo_ber(kind, TA.ChannelImpairments(eb_n0_db=ebn0), num_symbols=20000, seed=12)
    assert_in_cp(r.symbol_errors, r.num_symbols, sqam_ser(M, math.log2(M) * 10 ** (ebn0 / 10)))


def test_engine_wilson_interval_matches_the_closed_form():
    r = MC.simulate_monte_carlo_ber("QPSK", TA.ChannelImpairments(eb_n0_db=4.0), num_symbols=5000, seed=3)
    k, n, z = r.bit_errors, r.num_bits, stats.norm.ppf(0.975)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    assert (r.ber_ci_lower_95, r.ber_ci_upper_95) == pytest.approx((c - h, c + h), rel=1e-9)


# ------------------------------------------------ simulate_ofdm_ber
@pytest.mark.parametrize("snr_db", [4.0, 7.0])
def test_ofdm_awgn_qpsk_ber_inside_the_theory_interval(snr_db):
    """Canal ideal, Es/N0 = SNR por subportadora (DFT unitaria): P_b = Q(√SNR)."""
    r = simulate_ofdm_ber(kind="qpsk", snr_db=snr_db, n_symbols=200, seed=21)
    assert_in_cp(r.bit_errors, r.total_bits, Q(math.sqrt(10 ** (snr_db / 10))))


def test_ofdm_multipath_perfect_csi_ber_inside_the_theory_interval():
    """Taps [1, 0,6j], CP 16, CSI perfecta: por subportadora P_b = Q(√(SNR·|H_k|²)) (el
    ecualizador MMSE solo escala: no cambia la decisión QPSK); se promedia en k."""
    taps, snr_db, n_sub = [1.0, 0.6j], 8.0, 64
    H = np.fft.fft(np.array(taps), n_sub)
    p = float(np.mean([Q(math.sqrt(10 ** (snr_db / 10) * abs(h) ** 2)) for h in H]))
    r = simulate_ofdm_ber(kind="qpsk", channel_taps=taps, snr_db=snr_db, n_symbols=200, seed=22)
    assert_in_cp(r.bit_errors, r.total_bits, p)


# ------------------------------------------------ simulate_diversity_ber
def _mrc_ber(gb, L):
    """BER media BPSK/QPSK-por-bit con MRC de L ramas i.i.d. Rayleigh (Proakis 13.4-15)."""
    mu = math.sqrt(gb / (1 + gb))
    return ((1 - mu) / 2) ** L * sum(math.comb(L - 1 + k, k) * ((1 + mu) / 2) ** k for k in range(L))


@pytest.mark.parametrize("scheme,L,split", [("siso", 1, 1), ("mrc2", 2, 1), ("mrc3", 3, 1),
                                            ("alamouti2x1", 2, 2), ("alamouti2x2", 4, 2)])
def test_diversity_ber_inside_the_theory_interval(scheme, L, split):
    """QPSK Gray, Es = 1, SNR = 8 dB: γ_b = SNR/2 por rama; Alamouti reparte la potencia entre
    dos antenas (γ_b/2 por rama, L = 2·n_rx)."""
    snr = 10 ** 0.8
    r = simulate_diversity_ber(scheme, 8.0, "qpsk", n_symbols=20000, seed=31)
    assert_in_cp(r.bit_errors, r.total_bits, _mrc_ber(snr / 2 / split, L))


def test_rayleigh_channel_has_unit_mean_power():
    g = [abs(h) ** 2 for s in range(400) for row in generate_rayleigh_channel(2, 2, s) for h in row]
    m, sd = float(np.mean(g)), float(np.std(g, ddof=1))
    assert abs(m - 1.0) <= Z * sd / math.sqrt(len(g))
    assert_var_in_chi2(float(np.var(g, ddof=1)), len(g), 1.0)  # |h|² ~ Exp(1): varianza 1


# ------------------------------------------------ simulate_detection_mc
def test_binary_detection_error_inside_the_theory_interval():
    """±1 con σ = 1 y priors iguales: P_e = Q(1) en cada hipótesis."""
    r = simulate_detection_mc([[-1.0], [1.0]], 1.0, 20000, seed=41)
    for h in (0, 1):
        assert_in_cp(r.n_trials_per_hypothesis - r.confusion[h][h], r.n_trials_per_hypothesis, Q(1.0))


def test_ternary_detection_inner_symbol_inside_the_theory_interval():
    """PAM {−2, 0, 2}, σ = 1: el símbolo central se equivoca con prob. 2·Q(1)."""
    r = simulate_detection_mc([[-2.0], [0.0], [2.0]], 1.0, 20000, seed=42)
    assert_in_cp(r.n_trials_per_hypothesis - r.confusion[1][1], r.n_trials_per_hypothesis, 2 * Q(1.0))


# ------------------------------------------------ estimator_mc / amplitude_estimation_mc
def test_amplitude_ml_is_unbiased_and_attains_the_crlb():
    s = [1.0, -1.0, 0.5, 2.0, 1.0, 0.0, -0.5, 1.5]
    sigma, n = 0.7, 4000
    crlb = sigma ** 2 / sum(v * v for v in s)
    r = amplitude_estimation_mc(s, 1.3, sigma, n, seed=51)
    assert abs(r.mean_estimate - 1.3) <= Z * math.sqrt(crlb / n)
    assert_var_in_chi2(r.variance * n / (n - 1), n, crlb)  # el motor divide por n


def test_estimator_mc_on_the_sample_mean():
    """Estimador externo (media de 10 normales N(2, 3²)): varianza 9/10."""
    def media(seed):
        g = np.random.default_rng(seed)
        return float(np.mean(g.normal(2.0, 3.0, 10)))
    r = estimator_mc(media, 2.0, 3000, seed=52)
    assert abs(r.bias) <= Z * math.sqrt(0.9 / 3000)
    assert_var_in_chi2(r.variance * 3000 / 2999, 3000, 0.9)


# ------------------------------------------------ simulate_noisy_constellation
def test_noisy_constellation_noise_variance():
    """QPSK a Eb/N0 = 20 dB: σ² = 1/(2·2·100) por dimensión (sin errores de decisión)."""
    ideal = [complex(1, 1) / math.sqrt(2) * u for u in (1, 1j, -1, -1j)]
    cloud = simulate_noisy_constellation(ModulationKind.QPSK, 20.0, num_symbols=4000, seed=61)
    res = []
    for i, q in cloud:
        z = complex(i, q)
        p = min(ideal, key=lambda c: abs(z - c))
        res += [(z - p).real, (z - p).imag]
    assert_var_in_chi2(float(np.var(res, ddof=1)), len(res), 1 / (2 * 2 * 100))


# ------------------------------------------------ procesos (AR, MA, ARMA, ergodicidad)
def test_ar1_variance_and_lag1_correlation():
    a, sigma = 0.6, 1.5
    x = np.array(generate_ar1_process(a, sigma, 40000, seed=71))
    r0 = sigma ** 2 / (1 - a * a)
    # IC de la varianza con tamaño efectivo n(1 − a²)/(1 + a²) (correlación AR(1))
    n_eff = int(len(x) * (1 - a * a) / (1 + a * a))
    assert_var_in_chi2(float(np.var(x, ddof=1)), n_eff, r0)
    rho1 = float(np.corrcoef(x[:-1], x[1:])[0, 1])
    assert abs(rho1 - a) <= Z * math.sqrt((1 - a * a) / len(x))  # Bartlett


def _var_from_filter(b, a_poly, sigma2):
    imp = np.zeros(4000)
    imp[0] = 1.0
    h = ss.lfilter(b, a_poly, imp)
    return sigma2 * float(np.sum(h * h))


def test_ma_and_arma_variance():
    b = [1.0, 0.5, -0.3]
    x = np.array(generate_ma_process(b, 1.0, 40000, seed=72))
    assert_var_in_chi2(float(np.var(x, ddof=1)), len(x) // 3, _var_from_filter(b, [1.0], 1.0))
    # convenio del motor: A(z)X = B(z)W, a = [1, a1, ...]; x[n] = 0,5·x[n−1] + w[n] + 0,4·w[n−1]
    target = _var_from_filter([1.0, 0.4], [1.0, -0.5], 1.0)
    y = np.array(generate_arma_process([1.0, -0.5], [1.0, 0.4], 1.0, 60000, seed=73))
    assert_var_in_chi2(float(np.var(y, ddof=1)), len(y) // 6, target)
    # a[0] ≠ 1: A y B se escalan juntos, es el mismo proceso (antes salía escalado por a[0])
    y2 = generate_arma_process([2.0, -1.0], [2.0, 0.8], 1.0, 60000, seed=73)
    assert y2 == pytest.approx(list(y), rel=1e-12, abs=1e-12)


def test_ergodicity_report_matches_the_ar1_theory():
    r = ergodicity_report(0.5, 1.0, 2000, 400, seed=74)
    assert r.theoretical_variance == pytest.approx(1 / (1 - 0.25))
    assert abs(r.ensemble_mean) <= Z * math.sqrt(r.theoretical_variance / 400)
    assert_var_in_chi2(r.ensemble_variance, 400, r.theoretical_variance)


def test_stochastic_scene_autocorrelation_within_bartlett_bands():
    a = 0.8
    sc = stochastic_scene_ar1(a, 1.0, n_samples=20000, seed=75, max_lag=3)
    r0 = 1 / (1 - a * a)
    est = sc.autocorr_biased
    for k in (1, 2, 3):
        rho_hat, rho = est[k] / est[0], a ** k
        se = math.sqrt((1 + a * a) * (1 - a ** (2 * k)) / (1 - a * a) - 2 * k * a ** (2 * k)) / math.sqrt(20000)
        assert abs(rho_hat - rho) <= Z * se, (k, rho_hat, rho)
    assert est[0] == pytest.approx(r0, rel=0.1)


# ------------------------------------------------ ruido blanco y rosa (audio_synthesis)
def test_white_noise_is_uniform_with_variance_a2_over_3():
    from academic_core.domain.signals.audio_synthesis import AudioSynthesizer
    x = np.array(AudioSynthesizer.generate_white_noise(duration_s=1.0, sample_rate=40000, amplitude=0.5, seed=101))
    assert abs(float(x.mean())) <= Z * math.sqrt(0.25 / 3 / len(x))
    assert_var_in_chi2(float(np.var(x, ddof=1)), len(x), 0.25 / 3)
    assert x.min() >= -0.5 and x.max() <= 0.5


def test_pink_noise_halves_its_power_density_per_octave():
    """1/f: la densidad media de una octava es la mitad de la anterior (−3,01 dB). Welch de
    2²⁰ muestras a 44,1 kHz (scipy), octavas de 100 Hz a 12,8 kHz. Tolerancia ±0,25 dB:
    ~0,17 dB de error de estimación al 99,9 % (≈ 130 segmentos efectivos, ≥ 19 bins por
    octava) + ±0,05 dB del filtro de Kellet sobre 1/f."""
    from academic_core.domain.signals.audio_synthesis import AudioSynthesizer
    x = np.array(AudioSynthesizer.generate_pink_noise(duration_s=2 ** 20 / 44100, sample_rate=44100, seed=102))
    f, P = ss.welch(x, fs=44100, nperseg=8192)
    edges = [100 * 2 ** k for k in range(8)]  # 100 Hz .. 12,8 kHz
    dens = [P[(f >= lo) & (f < hi)].mean() for lo, hi in zip(edges[:-1], edges[1:])]
    for a, b in zip(dens[:-1], dens[1:]):
        assert 10 * math.log10(b / a) == pytest.approx(-10 * math.log10(2), abs=0.25)


# ------------------------------------------------ dither y marcación DTMF con ruido
@pytest.mark.parametrize("kind,factor", [(DitherKind.NONE, 1 / 12), (DitherKind.RPDF, 2 / 12), (DitherKind.TPDF, 3 / 12)])
def test_dither_error_variance(kind, factor):
    """Error = Q(x + d) − x: Δ²/12 de cuantización + var(d) (RPDF Δ²/12, TPDF Δ²/6)."""
    bits = 6
    d = 2.0 / 2 ** bits
    x = [0.4 * math.sin(0.0123 * n) + 0.05 * math.sin(0.711 * n) for n in range(20000)]
    r = AudioDitherQuantizer.quantize(x, bits=bits, dither_kind=kind, seed=81)
    e = np.array(r.quantized_samples) - np.array(x)
    tol_n = len(e) if kind != DitherKind.NONE else len(e) // 20  # sin dither el error no es i.i.d.
    assert_var_in_chi2(float(np.var(e, ddof=1)), tol_n, factor * d * d)


def test_dtmf_dial_noise_power_matches_the_snr():
    clean = np.array(DTMFSequenceDialer.dial_sequence("5", snr_db=None, seed=1))
    noisy = np.array(DTMFSequenceDialer.dial_sequence("5", snr_db=10.0, seed=91))
    noise = noisy - clean
    assert_var_in_chi2(float(np.var(noise, ddof=1)), len(noise), float(np.mean(clean ** 2)) / 10.0)
