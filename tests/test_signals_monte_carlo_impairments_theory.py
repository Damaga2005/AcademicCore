# SPDX-License-Identifier: MIT
"""Monte Carlo frente a teoría: subcasos que el 2026-12-20 quedaban «en parte»
(SIG-GAP-04, residuo de ``test_signals_monte_carlo_theory.py``).

Oráculos (escritos aquí, sin llamar al simulador del motor):

* **QAM cuadrada con distorsión determinista** (exacto): el detector de mínima distancia
  de una rejilla cuadrada decide cada eje por separado, así que con una media
  distorsionada (desequilibrio IQ, DC, compresión de Rapp, rotación por CFO) la
  probabilidad de cada nivel decidido es una diferencia de Q(·), y la BER/SER esperadas
  salen sumando sobre la etiqueta decidida. La distorsión se transcribe del modelo
  documentado en ``ChannelImpairments`` (orden IQ → DC → Rapp p = 2 → rotación → AWGN).
* **Jitter de fase gaussiano**: el mismo oráculo promediado en θ ~ N(0, σθ) por
  cuadratura de Gauss-Hermite (40 nodos).
* **16-APSK** (sin forma cerrada): integración numérica de la gaussiana sobre las
  regiones de Voronoi en una malla de paso σ/25 hasta ±7σ; la malla se valida contra el
  oráculo exacto de 16-QAM (error relativo < 0,5 %).
* **OFDM**: 16QAM con ecualización MMSE (escala 1/(1 + N0)) por el oráculo por ejes;
  pilotos LS con interpolación lineal promediando la BER condicional de QPSK sobre el
  error de estimación gaussiano (Gauss-Hermite 2-D); CFO dentro del rango del estimador.
* **Dither con modelado de ruido**: error total e = e_q(1 − z⁻¹) con e_q blanco de
  varianza Δ²/12 + Δ²/6: varianza Δ²/2, ρ(1) = −½, ρ(2) = 0 y DEP 4 sen²(πF)·Δ²/4.
* **Calibración con varias semillas**: con K semillas, el recuento conjunto dentro del IC,
  la dispersión entre semillas frente a la binomial (χ²) y la uniformidad de los PIT
  aleatorizados (Kolmogórov-Smirnov).

Intervalos al 99,9 %: normales con la varianza exacta del oráculo (suma de varianzas
por símbolo, independientes) o Clopper-Pearson donde el recuento es binomial. Las
etiquetas y coordenadas de las constelaciones son entradas (definición de la
constelación), no estimaciones. Todo es evidencia finita: semillas fijas y parámetros
nombrados.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats

from academic_core.domain.signals import monte_carlo_ber as MC
from academic_core.domain.signals.advanced_constellations import MappingScheme, generate_apsk16_points
from academic_core.domain.signals.audio_dither import AudioDitherQuantizer, DitherKind
from academic_core.domain.signals.channel_impairments import ChannelImpairments
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.ofdm_modulation import constellation_points, simulate_ofdm_ber
from academic_core.domain.signals.signal_detection import simulate_detection_mc
from academic_core.domain.signals.trs_digital import (
    ModulationKind, get_constellation_ideal_points, simulate_noisy_constellation)

ALPHA = 1e-3
Z = stats.norm.ppf(1 - ALPHA / 2)


def Q(x):
    return 0.5 * np.vectorize(math.erfc)(np.asarray(x, dtype=float) / math.sqrt(2.0))


def gray(k, n):
    return format(k ^ (k >> 1), f"0{n}b")


def ham(a, b):
    return sum(x != y for x, y in zip(a, b))


# ------------------------------------------------------------------ oráculo por ejes
class SquareQam:
    """Rejilla cuadrada: niveles por eje y etiqueta label(ci, ri) de cada punto."""

    def __init__(self, levels, label):
        self.levels = np.asarray(levels, dtype=float)
        L = len(levels)
        self.L = L
        self.bounds = np.concatenate(([-np.inf], (self.levels[:-1] + self.levels[1:]) / 2, [np.inf]))
        labs = [label(c, r) for c in range(L) for r in range(L)]
        self.H = np.array([[ham(a, b) for b in labs] for a in labs], dtype=float)

    def axis_probs(self, m, sigma):
        cdf_hi = 1.0 - Q((self.bounds[1:] - m) / sigma)
        cdf_lo = 1.0 - Q((self.bounds[:-1] - m) / sigma)
        return np.clip(cdf_hi - cdf_lo, 0.0, 1.0)

    def moments(self, distort, sigma):
        """Media y varianza (por símbolo transmitido uniforme) de errores de símbolo y bit."""
        s_mean = s_m2 = b_mean = b_m2 = 0.0
        n = self.L * self.L
        for c in range(self.L):
            for r in range(self.L):
                mi, mq = distort(self.levels[c], self.levels[r])
                joint = np.outer(self.axis_probs(mi, sigma), self.axis_probs(mq, sigma)).ravel()
                idx = c * self.L + r
                pe = 1.0 - joint[idx]
                h = self.H[idx]
                s_mean += pe / n
                s_m2 += pe / n
                b_mean += float(joint @ h) / n
                b_m2 += float(joint @ (h * h)) / n
        return s_mean, s_m2 - s_mean ** 2, b_mean, b_m2 - b_mean ** 2


def _engine_square(kind, mapping):
    """Convenio de etiquetado del simulador (transcrito de su docstring/código como entrada)."""
    if kind == "QPSK":
        c = 1 / math.sqrt(2)
        g = {(c, c): "00", (-c, c): "01", (-c, -c): "11", (c, -c): "10"}
        nat = {(c, c): "00", (-c, c): "01", (-c, -c): "10", (c, -c): "11"}
        tab = g if mapping == MappingScheme.GRAY else nat
        lv = [-c, c]
        return SquareQam(lv, lambda ci, ri: tab[(lv[ci], lv[ri])]), 2
    M, norm = {"16-QAM": (16, math.sqrt(10)), "64-QAM": (64, math.sqrt(42))}[kind]
    L, n = int(math.isqrt(M)), int(math.log2(M)) // 2
    lv = [(-(L - 1) + 2 * k) / norm for k in range(L)]
    if mapping == MappingScheme.GRAY:
        return SquareQam(lv, lambda ci, ri: gray(ci, n) + gray(ri, n)), 2 * n
    return SquareQam(lv, lambda ci, ri: format(ci, f"0{n}b") + format(ri, f"0{n}b")), 2 * n


def _sigma(k, ebn0_db):
    return 1.0 / math.sqrt(2.0 * k * 10 ** (ebn0_db / 10))


def _distortion(imp: ChannelImpairments, phase=0.0):
    g = 10 ** (imp.iq_gain_imbalance_db / 20)
    ph = math.radians(imp.iq_phase_error_deg)

    def f(i, q):
        i2, q2 = g * i, math.sin(ph) * i + math.cos(ph) * q
        i2, q2 = i2 + imp.dc_offset_i, q2 + imp.dc_offset_q
        if imp.amplifier_compression_p1db is not None:
            vs = 10 ** (imp.amplifier_compression_p1db / 20)
            m = math.hypot(i2, q2)
            s = 1.0 / (1.0 + (m / vs) ** 4) ** 0.25
            i2, q2 = i2 * s, q2 * s
        c, sn = math.cos(phase), math.sin(phase)
        return i2 * c - q2 * sn, i2 * sn + q2 * c

    return f


def _assert_normal(observed, mean, var, what):
    half = Z * math.sqrt(var)
    assert abs(observed - mean) <= half, f"{what}: observado {observed}, teoría {mean:.2f} ± {half:.2f} (99,9 %)"


N_SYM = 20000


@pytest.mark.parametrize("kind,mapping,ebn0", [
    ("QPSK", MappingScheme.NATURAL, 4.0),
    ("16-QAM", MappingScheme.NATURAL, 10.0),
    ("64-QAM", MappingScheme.NATURAL, 14.0),
    ("16-QAM", MappingScheme.GRAY, 10.0),
])
def test_mapping_ber_and_ser_inside_the_exact_interval(kind, mapping, ebn0):
    sq, k = _engine_square(kind, mapping)
    r = MC.simulate_monte_carlo_ber(kind, ChannelImpairments(eb_n0_db=ebn0), mapping=mapping, num_symbols=N_SYM, seed=201)
    sm, sv, bm, bv = sq.moments(lambda i, q: (i, q), _sigma(k, ebn0))
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * sv, "SER")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * bv, "BER")


def test_natural_mapping_costs_more_bits_than_gray_on_the_same_symbols():
    """Con la misma semilla los errores de símbolo coinciden; el natural da más bits."""
    imp = ChannelImpairments(eb_n0_db=8.0)
    g = MC.simulate_monte_carlo_ber("16-QAM", imp, mapping=MappingScheme.GRAY, num_symbols=N_SYM, seed=202)
    n = MC.simulate_monte_carlo_ber("16-QAM", imp, mapping=MappingScheme.NATURAL, num_symbols=N_SYM, seed=202)
    assert g.symbol_errors == n.symbol_errors and n.bit_errors > g.bit_errors


IMPAIRMENTS = {
    "iq": ChannelImpairments(eb_n0_db=10.0, iq_gain_imbalance_db=1.0, iq_phase_error_deg=5.0),
    "dc": ChannelImpairments(eb_n0_db=10.0, dc_offset_i=0.05, dc_offset_q=-0.08),
    "rapp": ChannelImpairments(eb_n0_db=10.0, amplifier_compression_p1db=0.0),
    "todo": ChannelImpairments(eb_n0_db=12.0, iq_gain_imbalance_db=0.5, iq_phase_error_deg=2.0,
                               dc_offset_i=0.02, dc_offset_q=0.01, amplifier_compression_p1db=2.0),
}


@pytest.mark.parametrize("name", sorted(IMPAIRMENTS))
def test_static_impairments_on_16qam_inside_the_exact_interval(name):
    imp = IMPAIRMENTS[name]
    sq, k = _engine_square("16-QAM", MappingScheme.GRAY)
    r = MC.simulate_monte_carlo_ber("16-QAM", imp, num_symbols=N_SYM, seed=203)
    sm, sv, bm, bv = sq.moments(_distortion(imp), _sigma(k, imp.eb_n0_db))
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * sv, f"SER {name}")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * bv, f"BER {name}")
    # y la teoría con deterioro difiere de la AWGN pura más que el IC (la prueba discrimina)
    _, _, bm0, _ = sq.moments(lambda i, q: (i, q), _sigma(k, imp.eb_n0_db))
    assert abs(bm - bm0) * N_SYM > Z * math.sqrt(N_SYM * bv)


def test_cfo_rotation_on_16qam_inside_the_exact_interval():
    """Rotación acumulada de 0 a 30° en N = 8000 símbolos (cfo = 30/360/8000·Rs): la BER
    depende de la velocidad de giro, así que el oráculo suma el término exacto de cada n."""
    nsym = 8000
    rs = 1000.0
    cfo = 30.0 / 360.0 / nsym * rs
    imp = ChannelImpairments(eb_n0_db=12.0, cfo_hz=cfo, symbol_rate_hz=rs)
    sq, k = _engine_square("16-QAM", MappingScheme.GRAY)
    r = MC.simulate_monte_carlo_ber("16-QAM", imp, num_symbols=nsym, seed=204)
    sig = _sigma(k, imp.eb_n0_db)
    S = Sv = B = Bv = 0.0
    for n in range(nsym):
        sm, sv, bm, bv = sq.moments(_distortion(imp, 2 * math.pi * cfo / rs * n), sig)
        S, Sv, B, Bv = S + sm, Sv + sv, B + bm, Bv + bv
    _assert_normal(r.symbol_errors, S, Sv, "SER CFO")
    _assert_normal(r.bit_errors, B, Bv, "BER CFO")


def test_gaussian_phase_jitter_on_16qam_inside_the_interval():
    imp = ChannelImpairments(eb_n0_db=12.0, phase_jitter_deg=4.0)
    sq, k = _engine_square("16-QAM", MappingScheme.GRAY)
    r = MC.simulate_monte_carlo_ber("16-QAM", imp, num_symbols=N_SYM, seed=205)
    x, w = np.polynomial.hermite_e.hermegauss(40)
    w = w / w.sum()
    sj = math.radians(4.0)
    sig = _sigma(k, imp.eb_n0_db)
    # momentos de la mezcla: E[X] = Σ w E[X|θ]; Var = E[Var|θ] + Var(E[X|θ])
    mom = [sq.moments(_distortion(imp, sj * xi), sig) for xi in x]
    sm = sum(wi * m[0] for wi, m in zip(w, mom))
    bm = sum(wi * m[2] for wi, m in zip(w, mom))
    s2 = sum(wi * (m[1] + m[0] ** 2) for wi, m in zip(w, mom)) - sm ** 2
    b2 = sum(wi * (m[3] + m[2] ** 2) for wi, m in zip(w, mom)) - bm ** 2
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * s2, "SER jitter")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * b2, "BER jitter")


# ------------------------------------------------------------------ 16-APSK (malla)
def _grid_confusion(points, sigma, step=25, span=7.0, means=None):
    """P(decidir j | transmitido i); ``means`` (opcional): media recibida de cada i."""
    pts = np.array([[p[0], p[1]] for p in points])
    mus = pts if means is None else np.array([[m[0], m[1]] for m in means])
    h = sigma / step
    # rejilla desplazada 0,37·h para que ningún nodo caiga sobre una frontera de decisión
    ax = np.arange(-span * sigma, span * sigma, h) + 0.37 * h
    gx, gy = np.meshgrid(ax, ax)
    # girada 0,3 rad (la gaussiana es isótropa): sin fronteras alineadas con la rejilla el
    # error de las celdas cortadas se compensa (con fronteras alineadas sería O(h) sistemático)
    ca, sa = math.cos(0.3), math.sin(0.3)
    gx, gy = ca * gx - sa * gy, sa * gx + ca * gy
    w = np.exp(-(gx ** 2 + gy ** 2) / (2 * sigma ** 2)).ravel()
    w /= w.sum()
    conf = np.zeros((len(pts), len(pts)))
    for i, (pi, pq) in enumerate(mus):
        x = pi + gx.ravel()
        y = pq + gy.ravel()
        d = (x[:, None] - pts[None, :, 0]) ** 2 + (y[:, None] - pts[None, :, 1]) ** 2
        dec = np.argmin(d, axis=1)
        conf[i] = np.bincount(dec, weights=w, minlength=len(pts))
    return conf


def _moments_from_confusion(conf, labels):
    H = np.array([[ham(a, b) for b in labels] for a in labels], dtype=float)
    pe = 1 - np.diag(conf)
    bm = float(np.mean(np.sum(conf * H, axis=1)))
    b2 = float(np.mean(np.sum(conf * H * H, axis=1)))
    return float(pe.mean()), float(pe.mean()) - float(pe.mean()) ** 2, bm, b2 - bm ** 2


def test_grid_oracle_reproduces_the_exact_16qam_oracle():
    sq, k = _engine_square("16-QAM", MappingScheme.GRAY)
    sig = _sigma(k, 10.0)
    pts = [(sq.levels[c], sq.levels[r]) for c in range(4) for r in range(4)]
    labels = [gray(c, 2) + gray(r, 2) for c in range(4) for r in range(4)]
    g = _moments_from_confusion(_grid_confusion(pts, sig), labels)
    e = sq.moments(lambda i, q: (i, q), sig)
    assert g[0] == pytest.approx(e[0], rel=5e-3) and g[2] == pytest.approx(e[2], rel=5e-3)


@pytest.mark.parametrize("ebn0", [8.0, 11.0])
def test_16apsk_ser_and_ber_inside_the_grid_oracle_interval(ebn0):
    pts = generate_apsk16_points()
    conf = _grid_confusion([(p.i, p.q) for p in pts], _sigma(4, ebn0))
    sm, sv, bm, bv = _moments_from_confusion(conf, [p.gray_bits for p in pts])
    r = MC.simulate_monte_carlo_ber("16-APSK", ChannelImpairments(eb_n0_db=ebn0), num_symbols=N_SYM, seed=206)
    # tolerancia del oráculo (0,5 % relativo) sumada al IC
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * sv + (5e-3 * N_SYM * sm) ** 2, "SER APSK")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * bv + (5e-3 * N_SYM * bm) ** 2, "BER APSK")


# ------------------------------------------------------------------ trs_digital: nubes
@pytest.mark.parametrize("kind,k", [(ModulationKind.BPSK, 1), (ModulationKind.BFSK, 1), (ModulationKind.PSK8, 3),
                                    (ModulationKind.QAM16, 4), (ModulationKind.QAM64, 6)])
def test_noisy_constellation_noise_variance_for_other_constellations(kind, k):
    """Eb/N0 = 30 dB: ninguna muestra cruza una frontera (≥ 17σ), σ² = 1/(2·k·1000)."""
    ideal = [complex(p.i, p.q) for p in get_constellation_ideal_points(kind)]
    cloud = simulate_noisy_constellation(kind, 30.0, num_symbols=4000, seed=207)
    res = []
    for i, q in cloud:
        z = complex(i, q)
        p = min(ideal, key=lambda c: abs(z - c))
        res += [(z - p).real, (z - p).imag]
    n = len(res)
    sv = float(np.var(res, ddof=1))
    lo = (n - 1) * sv / stats.chi2.ppf(1 - ALPHA / 2, n - 1)
    hi = (n - 1) * sv / stats.chi2.ppf(ALPHA / 2, n - 1)
    assert lo <= 1 / (2 * k * 1000) <= hi


def test_noisy_constellation_phase_jitter_variance_on_8psk():
    """Jitter 3°, Eb/N0 = 30 dB: el ángulo respecto al punto ideal tiene varianza
    σθ² + σ²/|p|² (linealización; el término de orden θ⁴ es < 1e-5 relativo)."""
    ideal = [complex(p.i, p.q) for p in get_constellation_ideal_points(ModulationKind.PSK8)]
    cloud = simulate_noisy_constellation(ModulationKind.PSK8, 30.0, num_symbols=6000, phase_jitter_deg=3.0, seed=208)
    ang = []
    for i, q in cloud:
        z = complex(i, q)
        p = min(ideal, key=lambda c: abs(z - c))
        ang.append(math.atan2((z / p).imag, (z / p).real))
    theory = math.radians(3.0) ** 2 + 1 / (2 * 3 * 1000)
    n = len(ang)
    sv = float(np.var(ang, ddof=1))
    lo = (n - 1) * sv / stats.chi2.ppf(1 - ALPHA / 2, n - 1)
    hi = (n - 1) * sv / stats.chi2.ppf(ALPHA / 2, n - 1)
    assert lo <= theory <= hi


# ------------------------------------------------------------------ OFDM
def test_ofdm_16qam_awgn_mmse_inside_the_exact_interval():
    snr_db, nsym = 14.0, 100
    n0 = 10 ** (-snr_db / 10)
    const = constellation_points("16qam")
    lv = sorted({p.real for p, _ in const})
    lab = {(round(p.real, 12), round(p.imag, 12)): "".join(map(str, b)) for p, b in const}
    sq = SquareQam(lv, lambda c, r: lab[(round(lv[c], 12), round(lv[r], 12))])
    scale = 1.0 / (1.0 + n0)  # MMSE con H = 1: conj(H)·Y/(|H|² + N0)
    sm, sv, bm, bv = sq.moments(lambda i, q: (i * scale, q * scale), math.sqrt(n0 / 2) * scale)
    r = simulate_ofdm_ber(kind="16qam", snr_db=snr_db, n_symbols=nsym, seed=209)
    N = 64 * nsym
    _assert_normal(r.symbol_errors, N * sm, N * sv, "SER OFDM 16QAM")
    _assert_normal(r.bit_errors, N * bm, N * bv, "BER OFDM 16QAM")


def test_ofdm_multipath_without_equalisation_inside_the_exact_interval():
    """csi = 'none', canal [1, 0,35 e^{j0,6}] (CP de 16 ≥ 1 retardo): en la subportadora k
    llega H_k·s + ruido, con H_k = Σ h_l e^{−j2πkl/N} (FFT de numpy, no la del motor); el
    detector compara con la constelación sin ecualizar."""
    snr_db, nsym, N = 12.0, 100, 64
    taps = [1.0, 0.35 * complex(math.cos(0.6), math.sin(0.6))]
    Hk = np.fft.fft(np.array(taps + [0] * (N - len(taps))))
    n0 = 10 ** (-snr_db / 10)
    c = 1 / math.sqrt(2)
    lab = {(1, 1): "11", (1, 0): "10", (0, 1): "01", (0, 0): "00"}
    sq = SquareQam([-c, c], lambda ci, ri: lab[(ci, ri)])
    S = Sv = B = Bv = 0.0
    for h in Hk:
        def f(i, q, h=h):
            z = h * complex(i, q)
            return z.real, z.imag
        sm, sv, bm, bv = sq.moments(f, math.sqrt(n0 / 2))
        S, Sv, B, Bv = S + sm * nsym, Sv + sv * nsym, B + bm * nsym, Bv + bv * nsym
    r = simulate_ofdm_ber(kind="qpsk", channel_taps=taps, snr_db=snr_db, n_symbols=nsym, seed=212, csi="none")
    _assert_normal(r.symbol_errors, S, Sv, "SER OFDM sin ecualizar")
    _assert_normal(r.bit_errors, B, Bv, "BER OFDM sin ecualizar")


def test_ofdm_cfo_inside_the_estimator_range_matches_the_awgn_theory():
    """Modo 'noiseless': el CFO se estima y corrige antes de sumar el ruido (idealización), así
    que la BER es la de AWGN: Q(√SNR) para QPSK con SNR = Es/N0."""
    snr_db = 6.0
    r = simulate_ofdm_ber(kind="qpsk", snr_db=snr_db, n_symbols=200, seed=210, cfo_norm=0.005,
                          cfo_estimation="noiseless")
    p = float(Q(math.sqrt(10 ** (snr_db / 10))))
    bits = 64 * 200 * 2
    lo = stats.beta.ppf(ALPHA / 2, r.bit_errors, bits - r.bit_errors + 1)
    hi = stats.beta.ppf(1 - ALPHA / 2, r.bit_errors + 1, bits - r.bit_errors)
    assert lo <= p <= hi


@pytest.mark.parametrize("cfo", [1 / 128, 0.01, -0.2, float("nan")])
def test_ofdm_cfo_outside_the_estimator_range_is_rejected(cfo):
    with pytest.raises(SignalsError, match="cfo_norm"):
        simulate_ofdm_ber(kind="qpsk", snr_db=20.0, n_symbols=2, seed=1, cfo_norm=cfo)


def _pilot_ls_qpsk_ber(snr_db, n_sub=64, spacing=8):
    """BER media de QPSK con H = 1, LS en pilotos (valor 1) e interpolación lineal.

    En la subportadora k, Ĥ = 1 + e con e ~ CN(0, v_k·N0), v_k = (1 − w)² + w² entre
    pilotos y 1 fuera; la ecualización MMSE es un escalado real positivo de conj(Ĥ)·Y,
    así que el bit de I falla con probabilidad Q(Re(conj(Ĥ)s)/(|Ĥ|·√(N0/2)))."""
    n0 = 10 ** (-snr_db / 10)
    pil = list(range(0, n_sub, spacing))
    x, w = np.polynomial.hermite_e.hermegauss(30)
    w = w / w.sum()
    c = 1 / math.sqrt(2)
    total, count = 0.0, 0
    for kk in range(n_sub):
        if kk in pil:
            continue
        if kk > pil[-1]:
            v = 1.0
        else:
            i = max(j for j in range(len(pil)) if pil[j] <= kk)
            fr = (kk - pil[i]) / spacing
            v = (1 - fr) ** 2 + fr ** 2
        sd = math.sqrt(v * n0 / 2)
        er, ei = np.meshgrid(sd * x, sd * x)
        ww = np.outer(w, w)
        Hr, Hi = 1 + er, ei
        mod = np.sqrt(Hr ** 2 + Hi ** 2)
        # s = c(±1 ± j); por simetría basta s = c(1 + j): Re(conj(H)s) = c(Hr + Hi), Im = c(Hr − Hi)
        pI = Q(c * (Hr + Hi) / (mod * math.sqrt(n0 / 2)))
        pQ = Q(c * (Hr - Hi) / (mod * math.sqrt(n0 / 2)))
        total += float(np.sum(ww * (pI + pQ) / 2))
        count += 1
    return total / count


def test_ofdm_pilot_ls_ber_inside_the_replicate_interval():
    """300 réplicas independientes (semillas) de 4 símbolos OFDM: los errores de una
    réplica están correlados (comparten pilotos), así que el IC usa la media y la
    desviación típica entre réplicas (normal, 99,9 %)."""
    snr_db = 8.0
    per = []
    for s in range(300):
        r = simulate_ofdm_ber(kind="qpsk", snr_db=snr_db, n_symbols=4, seed=3000 + s, csi="pilot_ls")
        per.append(r.ber)
    m, sd = float(np.mean(per)), float(np.std(per, ddof=1))
    theory = _pilot_ls_qpsk_ber(snr_db)
    assert abs(m - theory) <= Z * sd / math.sqrt(len(per))
    # la estimación por pilotos cuesta BER frente al canal perfecto (la prueba discrimina)
    assert theory - float(Q(math.sqrt(10 ** (snr_db / 10)))) > Z * sd / math.sqrt(len(per))


# ------------------------------------------------------------------ dither con modelado
def test_noise_shaping_error_is_first_difference_of_white_noise():
    bits = 8
    delta = 2.0 / 2 ** bits
    n = 200000
    x = [0.3 * math.sin(2 * math.pi * 0.01 * k) for k in range(n)]
    e = np.array(AudioDitherQuantizer.quantize(x, bits=bits, dither_kind=DitherKind.NOISE_SHAPING, seed=211).error_samples)
    s2 = delta ** 2 / 4  # Δ²/12 (cuantificación) + Δ²/6 (dither TPDF)
    # medias por lotes (200 lotes de 1000): la correlación MA(1) no afecta a lotes largos
    b = e.reshape(200, -1)
    var_b = b.var(axis=1, ddof=1)
    assert abs(var_b.mean() - 2 * s2) <= Z * var_b.std(ddof=1) / math.sqrt(len(var_b))
    r1 = np.array([np.mean(row[:-1] * row[1:]) for row in b]) / (2 * s2)
    r2 = np.array([np.mean(row[:-2] * row[2:]) for row in b]) / (2 * s2)
    assert abs(r1.mean() + 0.5) <= Z * r1.std(ddof=1) / math.sqrt(len(r1))
    assert abs(r2.mean()) <= Z * r2.std(ddof=1) / math.sqrt(len(r2))
    # forma de la DEP: media de |E|²/(N·σ²·4 sen²(πF)) por octavas altas ≈ 1 (±10 %)
    E = np.abs(np.fft.rfft(e[: 2 ** 16])) ** 2 / 2 ** 16
    F = np.arange(len(E)) / 2 ** 16
    for lo_f, hi_f in [(0.0625, 0.125), (0.125, 0.25), (0.25, 0.5)]:
        sel = (F >= lo_f) & (F < hi_f)
        ratio = float(np.mean(E[sel] / (s2 * 4 * np.sin(np.pi * F[sel]) ** 2)))
        assert ratio == pytest.approx(1.0, abs=0.1)
    # y no crece con el tiempo (el defecto corregido era un paseo aleatorio)
    assert var_b[-20:].mean() == pytest.approx(var_b[:20].mean(), rel=0.15)


# ------------------------------------------------------------------ varias semillas
def _calibration(counts, n, p, rng_seed):
    counts = np.asarray(counts)
    K = len(counts)
    tot = int(counts.sum())
    lo = stats.beta.ppf(ALPHA / 2, tot, K * n - tot + 1)
    hi = stats.beta.ppf(1 - ALPHA / 2, tot + 1, K * n - tot)
    assert lo <= p <= hi, ("conjunto", tot, K * n, p)
    disp = float(np.sum((counts - n * p) ** 2) / (n * p * (1 - p)))
    assert stats.chi2.ppf(ALPHA / 2, K) <= disp <= stats.chi2.ppf(1 - ALPHA / 2, K), ("dispersión", disp)
    u = np.random.default_rng(rng_seed).uniform(size=K)
    pit = stats.binom.cdf(counts - 1, n, p) + u * stats.binom.pmf(counts, n, p)
    assert stats.kstest(pit, "uniform").pvalue > ALPHA, ("KS", pit)


def test_qpsk_ber_is_calibrated_across_200_seeds():
    """QPSK Gray: los dos bits dependen de ruidos independientes, así que el recuento por
    semilla es binomial(2·Nsym, Q(√(2Eb/N0))) exacto."""
    counts = [MC.simulate_monte_carlo_ber("QPSK", ChannelImpairments(eb_n0_db=4.0), num_symbols=2000, seed=s).bit_errors
              for s in range(1000, 1200)]
    _calibration(counts, 4000, float(Q(math.sqrt(2 * 10 ** 0.4))), 1)


def test_binary_detection_is_calibrated_across_200_seeds():
    counts = [simulate_detection_mc([[-1.0], [1.0]], 1.0, 2000, seed=s).confusion[0][1] for s in range(2000, 2200)]
    _calibration(counts, 2000, float(Q(1.0)), 2)


def test_ofdm_qpsk_is_calibrated_across_100_seeds():
    snr_db = 6.0
    counts = [simulate_ofdm_ber(kind="qpsk", snr_db=snr_db, n_symbols=20, seed=s).bit_errors for s in range(4000, 4100)]
    _calibration(counts, 64 * 20 * 2, float(Q(math.sqrt(10 ** (snr_db / 10)))), 3)


# ================================================================== ampliación (2026-12-20, 3.ª pasada)
def _qam256_square():
    pts = MC.generate_qam256_points()
    lv = sorted({round(p.i, 12) for p in pts})
    lab = {(lv.index(round(p.i, 12)), lv.index(round(p.q, 12))): p.gray_bits for p in pts}
    assert len(lab) == 256
    return SquareQam(lv, lambda c, r: lab[(c, r)])


@pytest.mark.parametrize("name", ["iq", "dc", "rapp", "todo"])
def test_static_impairments_on_256qam_inside_the_exact_interval(name):
    """Mismo oráculo por ejes que en 16-QAM; etiquetas tomadas del generador (definición)."""
    base = IMPAIRMENTS[name]
    imp = ChannelImpairments(**{**base.__dict__, "eb_n0_db": 20.0})
    sq = _qam256_square()
    r = MC.simulate_monte_carlo_ber("256-QAM", imp, num_symbols=N_SYM, seed=213)
    sm, sv, bm, bv = sq.moments(_distortion(imp), _sigma(8, imp.eb_n0_db))
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * sv, f"SER 256 {name}")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * bv, f"BER 256 {name}")


def test_phase_jitter_on_256qam_inside_the_interval():
    imp = ChannelImpairments(eb_n0_db=22.0, phase_jitter_deg=1.0)
    sq = _qam256_square()
    r = MC.simulate_monte_carlo_ber("256-QAM", imp, num_symbols=N_SYM, seed=214)
    x, w = np.polynomial.hermite_e.hermegauss(40)
    w = w / w.sum()
    mom = [sq.moments(_distortion(imp, math.radians(1.0) * xi), _sigma(8, imp.eb_n0_db)) for xi in x]
    sm = sum(wi * m[0] for wi, m in zip(w, mom))
    bm = sum(wi * m[2] for wi, m in zip(w, mom))
    s2 = sum(wi * (m[1] + m[0] ** 2) for wi, m in zip(w, mom)) - sm ** 2
    b2 = sum(wi * (m[3] + m[2] ** 2) for wi, m in zip(w, mom)) - bm ** 2
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * s2, "SER 256 jitter")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * b2, "BER 256 jitter")


@pytest.mark.parametrize("name", ["iq", "dc", "rapp", "todo"])
def test_static_impairments_on_16apsk_inside_the_grid_oracle_interval(name):
    """16-APSK: malla sobre las regiones de Voronoi de los puntos ideales con la media
    recibida distorsionada por el modelo transcrito."""
    imp = IMPAIRMENTS[name]
    pts = generate_apsk16_points()
    f = _distortion(imp)
    conf = _grid_confusion([(p.i, p.q) for p in pts], _sigma(4, imp.eb_n0_db), means=[f(p.i, p.q) for p in pts])
    sm, sv, bm, bv = _moments_from_confusion(conf, [p.gray_bits for p in pts])
    r = MC.simulate_monte_carlo_ber("16-APSK", imp, num_symbols=N_SYM, seed=215)
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * sv + (5e-3 * N_SYM * sm) ** 2, f"SER APSK {name}")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * bv + (5e-3 * N_SYM * bm) ** 2, f"BER APSK {name}")


def test_phase_jitter_on_16apsk_inside_the_grid_oracle_interval():
    imp = ChannelImpairments(eb_n0_db=11.0, phase_jitter_deg=5.0)
    pts = generate_apsk16_points()
    labels = [p.gray_bits for p in pts]
    x, w = np.polynomial.hermite_e.hermegauss(20)
    w = w / w.sum()
    mom = []
    for xi in x:
        f = _distortion(imp, math.radians(5.0) * xi)
        conf = _grid_confusion([(p.i, p.q) for p in pts], _sigma(4, 11.0), step=15, means=[f(p.i, p.q) for p in pts])
        mom.append(_moments_from_confusion(conf, labels))
    sm = sum(wi * m[0] for wi, m in zip(w, mom))
    bm = sum(wi * m[2] for wi, m in zip(w, mom))
    s2 = sum(wi * (m[1] + m[0] ** 2) for wi, m in zip(w, mom)) - sm ** 2
    b2 = sum(wi * (m[3] + m[2] ** 2) for wi, m in zip(w, mom)) - bm ** 2
    r = MC.simulate_monte_carlo_ber("16-APSK", imp, num_symbols=N_SYM, seed=216)
    # malla más gruesa (σ/15): tolerancia del oráculo 1 % relativa sumada al IC
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * s2 + (1e-2 * N_SYM * sm) ** 2, "SER APSK jitter")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * b2 + (1e-2 * N_SYM * bm) ** 2, "BER APSK jitter")


# ------------------------------------------------------------------ OFDM: pilotos con multitrayecto
def _pilot_ls_multipath_qpsk_ber(taps, snr_db, n_sub=64, spacing=8):
    """QPSK con pilotos LS e interpolación lineal sobre un canal selectivo.

    Ĥ_k = (1 − w)·H_p + w·H_{p'} + e, e ~ CN(0, ((1 − w)² + w²)·N0) (fuera del último
    piloto: Ĥ_k = H_p + e, varianza N0); H_k por FFT de numpy. Con y = H_k s + n, la
    MMSE escala conj(Ĥ)·y por un real positivo: el bit de I de s falla con probabilidad
    Q(sgn(Re s)·Re(conj(Ĥ) H_k s)/(|Ĥ| √(N0/2))). Promedio sobre s y sobre e (Gauss-Hermite)."""
    n0 = 10 ** (-snr_db / 10)
    H = np.fft.fft(np.array(list(taps) + [0] * (n_sub - len(taps))))
    pil = list(range(0, n_sub, spacing))
    x, w = np.polynomial.hermite_e.hermegauss(30)
    w = w / w.sum()
    ww = np.outer(w, w)
    c = 1 / math.sqrt(2)
    syms = [complex(a, b) * c for a in (1, -1) for b in (1, -1)]
    total, count = 0.0, 0
    for k in range(n_sub):
        if k in pil:
            continue
        if k > pil[-1]:
            mean, v = H[pil[-1]], 1.0
        else:
            i = max(j for j in range(len(pil)) if pil[j] <= k)
            fr = (k - pil[i]) / spacing
            mean, v = (1 - fr) * H[pil[i]] + fr * H[pil[i + 1]], (1 - fr) ** 2 + fr ** 2
        sd = math.sqrt(v * n0 / 2)
        er, ei = np.meshgrid(sd * x, sd * x)
        Hh = mean + er + 1j * ei
        for s in syms:
            z = np.conj(Hh) * H[k] * s
            den = np.abs(Hh) * math.sqrt(n0 / 2)
            pI = Q(np.sign(s.real) * z.real / den)
            pQ = Q(np.sign(s.imag) * z.imag / den)
            total += float(np.sum(ww * (pI + pQ) / 2)) / 4
        count += 1
    return total / count


def test_ofdm_pilot_ls_on_multipath_inside_the_replicate_interval():
    taps = [1.0, 0.4 * complex(math.cos(1.1), math.sin(1.1)), 0.2]
    snr_db = 12.0
    per = [simulate_ofdm_ber(kind="qpsk", channel_taps=taps, snr_db=snr_db, n_symbols=4, seed=5000 + s,
                             csi="pilot_ls").ber for s in range(300)]
    m, sd = float(np.mean(per)), float(np.std(per, ddof=1))
    theory = _pilot_ls_multipath_qpsk_ber(taps, snr_db)
    assert abs(m - theory) <= Z * sd / math.sqrt(len(per))
    # discrimina frente al canal plano con pilotos
    assert abs(_pilot_ls_qpsk_ber(snr_db) - theory) > Z * sd / math.sqrt(len(per))


# ------------------------------------------------------------------ OFDM: CP más corto que el canal
def _np_ofdm_chain(X, taps, cp):
    """Cadena independiente en numpy: IFFT unitaria, CP, convolución lineal truncada, FFT."""
    N = X.shape[1]
    t = np.fft.ifft(X, axis=1) * math.sqrt(N)
    tx = np.concatenate([t[:, N - cp:], t], axis=1).ravel() if cp else t.ravel()
    rx = np.convolve(tx, np.asarray(taps, dtype=complex))[: len(tx)]
    blocks = rx.reshape(X.shape[0], N + cp)[:, cp:]
    return np.fft.fft(blocks, axis=1) / math.sqrt(N)


def test_ofdm_chain_with_short_cp_matches_an_independent_linear_model():
    """Sin ruido, la cadena del motor (modulación, canal, demodulación) coincide muestra a
    muestra con la cadena numpy, también con CP < longitud del canal (ISI + ICI)."""
    from academic_core.domain.signals.ofdm_modulation import apply_multipath_channel, ofdm_demodulate, ofdm_modulate
    g = np.random.default_rng(7)
    X = (g.choice([-1, 1], (5, 16)) + 1j * g.choice([-1, 1], (5, 16))) / math.sqrt(2)
    taps = [1.0, 0.5j, 0.3, -0.2]
    for cp in (0, 1, 3, 4):
        eng = np.array(ofdm_demodulate(apply_multipath_channel(ofdm_modulate(X.tolist(), cp), taps), 16, cp))
        assert np.allclose(eng, _np_ofdm_chain(X, taps, cp), atol=1e-12)


def test_ofdm_short_cp_ber_matches_an_independent_numpy_simulation():
    """CP = 1 < 3 retardos: la BER con ISI/ICI no tiene forma cerrada sencilla; el oráculo es
    una simulación independiente (numpy, otro generador, 4000 símbolos OFDM) de la misma
    cadena con CSI perfecta y MMSE. IC: réplicas del motor (200 semillas) y error típico
    del oráculo, normal al 99,9 %."""
    taps = [1.0, 0.7j, 0.6, -0.5]
    cp, N, snr_db = 1, 64, 14.0
    n0 = 10 ** (-snr_db / 10)
    g = np.random.default_rng(11)
    nsym = 4000
    bits = g.integers(0, 2, (nsym, N, 2))
    X = ((2 * bits[..., 0] - 1) + 1j * (2 * bits[..., 1] - 1)) / math.sqrt(2)
    Y = _np_ofdm_chain(X, taps, cp)
    # ruido en el tiempo (varianza N0 por muestra) → por subportadora CN(0, N0)
    Y = Y + (g.normal(size=Y.shape) + 1j * g.normal(size=Y.shape)) * math.sqrt(n0 / 2)
    H = np.fft.fft(np.array(taps + [0] * (N - len(taps))))
    Zeq = np.conj(H) * Y / (np.abs(H) ** 2 + n0)
    err = ((Zeq.real > 0) != (bits[..., 0] == 1)).astype(int) + ((Zeq.imag > 0) != (bits[..., 1] == 1)).astype(int)
    per_sym = err.sum(axis=1) / (2 * N)
    oracle, oracle_se = float(per_sym.mean()), float(per_sym.std(ddof=1) / math.sqrt(nsym))
    eng = [simulate_ofdm_ber(kind="qpsk", channel_taps=taps, cp_len=cp, snr_db=snr_db, n_symbols=5,
                             seed=6000 + s).ber for s in range(200)]
    m, se = float(np.mean(eng)), float(np.std(eng, ddof=1) / math.sqrt(len(eng)))
    assert abs(m - oracle) <= Z * math.hypot(se, oracle_se)
    # el CP corto empeora la BER frente al CP suficiente (la prueba discrimina)
    ok = [simulate_ofdm_ber(kind="qpsk", channel_taps=taps, cp_len=16, snr_db=snr_db, n_symbols=5,
                            seed=6000 + s).ber for s in range(200)]
    assert m - float(np.mean(ok)) > Z * math.hypot(se, float(np.std(ok, ddof=1) / math.sqrt(len(ok))))


# ------------------------------------------------------------------ OFDM: CFO estimado con ruido
def test_cp_cfo_estimator_variance_matches_its_first_order_theory():
    """Estimador por CP con ruido (señal generada en numpy). Condicionado a S = Σ|x_n|²
    sobre el CP, var(fase) ≈ (2·N0·S + cp·N0²)/(2·S²) a primer orden; var(F̂) = var(fase)/(2πN)².
    Tolerancia: IC χ² al 99,9 % ensanchado un 5 % por la aproximación de primer orden."""
    from academic_core.domain.signals.ofdm_modulation import estimate_ofdm_cfo_cp
    N, cp, snr_db, f0 = 64, 16, 15.0, 0.003
    n0 = 10 ** (-snr_db / 10)
    g = np.random.default_rng(13)
    est, cond = [], []
    for _ in range(3000):
        X = (g.choice([-1, 1], N) + 1j * g.choice([-1, 1], N)) / math.sqrt(2)
        t = np.fft.ifft(X) * math.sqrt(N)
        x = np.concatenate([t[N - cp:], t])
        S = float(np.sum(np.abs(x[:cp]) ** 2))
        y = x * np.exp(2j * math.pi * f0 * np.arange(N + cp))
        y = y + (g.normal(size=N + cp) + 1j * g.normal(size=N + cp)) * math.sqrt(n0 / 2)
        est.append(estimate_ofdm_cfo_cp(y.tolist(), N, cp))
        cond.append((2 * n0 * S + cp * n0 ** 2) / (2 * S ** 2))
    est = np.array(est)
    theory = float(np.mean(cond)) / (2 * math.pi * N) ** 2
    n = len(est)
    sv = float(np.var(est, ddof=1))
    lo = (n - 1) * sv / stats.chi2.ppf(1 - ALPHA / 2, n - 1) / 1.05
    hi = (n - 1) * sv / stats.chi2.ppf(ALPHA / 2, n - 1) * 1.05
    assert lo <= theory <= hi
    assert abs(est.mean() - f0) <= Z * math.sqrt(sv / n)  # insesgado a primer orden


def _np_noisy_cfo_ber(snr_db, f0, nsym_blocks, rng_seed, N=64, cp=16, blk=10):
    """Simulación numpy independiente del modo 'noisy': bloques de ``blk`` símbolos OFDM,
    CFO f0, ruido, estimación por CP sumando los CP de los ``blk`` símbolos, corrección, FFT."""
    n0 = 10 ** (-snr_db / 10)
    g = np.random.default_rng(rng_seed)
    out = []
    for _ in range(nsym_blocks):
        bits = g.integers(0, 2, (blk, N, 2))
        X = ((2 * bits[..., 0] - 1) + 1j * (2 * bits[..., 1] - 1)) / math.sqrt(2)
        t = np.fft.ifft(X, axis=1) * math.sqrt(N)
        tx = np.concatenate([t[:, N - cp:], t], axis=1).ravel()
        n = np.arange(len(tx))
        y = tx * np.exp(2j * math.pi * f0 * n) + (g.normal(size=len(tx)) + 1j * g.normal(size=len(tx))) * math.sqrt(n0 / 2)
        yb = y.reshape(blk, N + cp)
        R = np.sum(yb[:, :cp] * np.conj(yb[:, N:N + cp]))  # estimador de trama (todos los CP)
        fh = -np.angle(R) / (2 * math.pi * N)
        y = y * np.exp(-2j * math.pi * fh * n)
        Yf = np.fft.fft(y.reshape(blk, N + cp)[:, cp:], axis=1) / math.sqrt(N)
        Zeq = Yf / (1 + n0)
        e = ((Zeq.real > 0) != (bits[..., 0] == 1)).sum() + ((Zeq.imag > 0) != (bits[..., 1] == 1)).sum()
        out.append(e / (blk * N * 2))
    return np.array(out)


def test_ofdm_noisy_cfo_estimation_ber_matches_an_independent_numpy_simulation():
    snr_db, f0 = 8.0, 0.006
    eng = [simulate_ofdm_ber(kind="qpsk", snr_db=snr_db, n_symbols=10, seed=7000 + s, cfo_norm=f0,
                             cfo_estimation="noisy").ber for s in range(150)]
    ora = _np_noisy_cfo_ber(snr_db, f0, 1500, 17)
    m, se = float(np.mean(eng)), float(np.std(eng, ddof=1) / math.sqrt(len(eng)))
    mo, seo = float(ora.mean()), float(ora.std(ddof=1) / math.sqrt(len(ora)))
    assert abs(m - mo) <= Z * math.hypot(se, seo)
    # el CFO residual cuesta BER frente a la estimación sin ruido (la prueba discrimina)
    ideal = float(Q(math.sqrt(10 ** (snr_db / 10))))
    assert m - ideal > Z * se


def test_frame_cfo_estimator_variance_shrinks_with_the_number_of_blocks():
    """Sumar las correlaciones de K bloques divide la varianza del estimador por ~K
    (bloques independientes): con K = 8 la razón de varianzas queda en el IC F al 99,9 %
    de 1/8 frente a K = 1."""
    from academic_core.domain.signals.ofdm_modulation import estimate_ofdm_cfo_cp
    N, cp, K, n0, f0 = 64, 16, 8, 10 ** (-1.0), 0.002
    g = np.random.default_rng(19)
    e1, eK = [], []
    for _ in range(1500):
        X = (g.choice([-1, 1], (K, N)) + 1j * g.choice([-1, 1], (K, N))) / math.sqrt(2)
        t = np.fft.ifft(X, axis=1) * math.sqrt(N)
        x = np.concatenate([t[:, N - cp:], t], axis=1).ravel()
        y = x * np.exp(2j * math.pi * f0 * np.arange(len(x)))
        y = (y + (g.normal(size=len(x)) + 1j * g.normal(size=len(x))) * math.sqrt(n0 / 2)).tolist()
        e1.append(estimate_ofdm_cfo_cp(y, N, cp))
        eK.append(estimate_ofdm_cfo_cp(y, N, cp, n_blocks=K))
    ratio = float(np.var(eK, ddof=1) / np.var(e1, ddof=1))
    n = len(e1)
    lo = ratio / stats.f.ppf(1 - ALPHA / 2, n - 1, n - 1)
    hi = ratio / stats.f.ppf(ALPHA / 2, n - 1, n - 1)
    assert lo <= 1 / K <= hi
    with pytest.raises(SignalsError):
        estimate_ofdm_cfo_cp(y, N, cp, n_blocks=K + 1)


def test_ofdm_cfo_estimation_mode_is_validated_and_reported():
    r = simulate_ofdm_ber(kind="qpsk", snr_db=60.0, n_symbols=2, seed=1, cfo_norm=0.004)  # 'noisy' por defecto
    assert r.cfo_estimate == pytest.approx(0.004, abs=1e-5) and r.bit_errors == 0
    assert simulate_ofdm_ber(kind="qpsk", snr_db=10.0, n_symbols=2, seed=1).cfo_estimate is None
    with pytest.raises(SignalsError, match="cfo_estimation"):
        simulate_ofdm_ber(kind="qpsk", snr_db=10.0, n_symbols=2, seed=1, cfo_norm=0.001, cfo_estimation="x")


def test_pilot_ls_estimator_follows_the_model_used_by_the_oracle():
    """Sin ruido, Ĥ del motor en cada subportadora es la interpolación lineal entre pilotos
    y, tras el último piloto, el valor de ese piloto: el modelo que supone el oráculo."""
    from academic_core.domain.signals.ofdm_modulation import estimate_channel_ls_pilots
    taps = [1.0, 0.4 * complex(math.cos(1.1), math.sin(1.1)), 0.2]
    N, sp = 64, 8
    H = np.fft.fft(np.array(taps + [0] * (N - len(taps))))
    pil = list(range(0, N, sp))
    est = np.array(estimate_channel_ls_pilots(list(H), pil, [1.0] * len(pil)))
    for k in range(N):
        if k >= pil[-1]:
            ref = H[pil[-1]]
        else:
            i = k // sp
            fr = (k - pil[i]) / sp
            ref = (1 - fr) * H[pil[i]] + fr * H[pil[i + 1]]
        assert abs(est[k] - ref) < 1e-12


# ================================================================== ampliación (4.ª pasada)
@pytest.mark.parametrize("kind,k,ebn0", [("QPSK", 2, 6.0), ("64-QAM", 6, 16.0)])
@pytest.mark.parametrize("name", ["iq", "dc", "rapp", "todo"])
def test_static_impairments_on_qpsk_and_64qam_inside_the_exact_interval(kind, k, ebn0, name):
    imp = ChannelImpairments(**{**IMPAIRMENTS[name].__dict__, "eb_n0_db": ebn0})
    sq, _ = _engine_square(kind, MappingScheme.GRAY)
    r = MC.simulate_monte_carlo_ber(kind, imp, num_symbols=N_SYM, seed=217)
    sm, sv, bm, bv = sq.moments(_distortion(imp), _sigma(k, ebn0))
    _assert_normal(r.symbol_errors, N_SYM * sm, N_SYM * sv, f"SER {kind} {name}")
    _assert_normal(r.bit_errors, N_SYM * bm, N_SYM * bv, f"BER {kind} {name}")


def _binned_cfo_moments(moments_at_phase, nsym, dphi, bins):
    """Suma de momentos sobre n = 0..nsym−1 agrupando en ``bins`` tramos con la fase del
    centro de cada tramo (la fase varía < dphi·nsym/bins dentro del tramo)."""
    per = nsym // bins
    S = Sv = B = Bv = 0.0
    for b in range(bins):
        sm, sv, bm, bv = moments_at_phase(dphi * (b * per + (per - 1) / 2))
        S, Sv, B, Bv = S + per * sm, Sv + per * sv, B + per * bm, Bv + per * bv
    return S, Sv, B, Bv


def test_cfo_rotation_on_256qam_inside_the_interval():
    """Rotación de 0 a 3° en 4000 símbolos; 200 tramos (0,015° por tramo). La discretización
    se acota comparando con 400 tramos (diferencia relativa < 1e-3)."""
    nsym, rs = 4000, 1000.0
    cfo = 3.0 / 360.0 / nsym * rs
    imp = ChannelImpairments(eb_n0_db=20.0, cfo_hz=cfo, symbol_rate_hz=rs)
    sq, sig = _qam256_square(), _sigma(8, 20.0)
    dphi = 2 * math.pi * cfo / rs
    mom = lambda ph: sq.moments(_distortion(imp, ph), sig)  # noqa: E731
    S, Sv, B, Bv = _binned_cfo_moments(mom, nsym, dphi, 200)
    S2, _, B2, _ = _binned_cfo_moments(mom, nsym, dphi, 400)
    assert abs(B2 - B) <= 1e-3 * B and abs(S2 - S) <= 1e-3 * S
    r = MC.simulate_monte_carlo_ber("256-QAM", imp, num_symbols=nsym, seed=218)
    _assert_normal(r.symbol_errors, S, Sv, "SER 256 CFO")
    _assert_normal(r.bit_errors, B, Bv, "BER 256 CFO")
    s0, _, b0, _ = sq.moments(_distortion(ChannelImpairments(eb_n0_db=20.0)), sig)
    assert B - nsym * b0 > Z * math.sqrt(Bv)  # el CFO se nota (la prueba discrimina)


def test_cfo_rotation_on_16apsk_inside_the_grid_oracle_interval():
    nsym, rs = 8000, 1000.0
    cfo = 20.0 / 360.0 / nsym * rs
    imp = ChannelImpairments(eb_n0_db=11.0, cfo_hz=cfo, symbol_rate_hz=rs)
    pts = generate_apsk16_points()
    labels = [p.gray_bits for p in pts]

    def mom(ph):
        f = _distortion(imp, ph)
        conf = _grid_confusion([(p.i, p.q) for p in pts], _sigma(4, 11.0), means=[f(p.i, p.q) for p in pts])
        return _moments_from_confusion(conf, labels)

    S, Sv, B, Bv = _binned_cfo_moments(mom, nsym, 2 * math.pi * cfo / rs, 40)
    r = MC.simulate_monte_carlo_ber("16-APSK", imp, num_symbols=nsym, seed=219)
    _assert_normal(r.symbol_errors, S, Sv + (5e-3 * S) ** 2, "SER APSK CFO")
    _assert_normal(r.bit_errors, B, Bv + (5e-3 * B) ** 2, "BER APSK CFO")


def _pilot_ls_16qam_moments(snr_db, n_sub=64, spacing=8, nodes=16):
    """16QAM con pilotos LS sobre canal plano: condicionado a Ĥ = 1 + e, la MMSE da
    z = conj(Ĥ)(s + n)/(|Ĥ|² + N0): media c·conj(Ĥ)·s y ruido por eje c·|Ĥ|·√(N0/2), con
    c = 1/(|Ĥ|² + N0); decisión por ejes frente a la constelación ideal. Gauss-Hermite 2-D
    sobre e ~ CN(0, v·N0) para cada varianza v de la interpolación."""
    n0 = 10 ** (-snr_db / 10)
    const = constellation_points("16qam")
    lv = sorted({p.real for p, _ in const})
    lab = {(round(p.real, 12), round(p.imag, 12)): "".join(map(str, b)) for p, b in const}
    sq = SquareQam(lv, lambda c, r: lab[(round(lv[c], 12), round(lv[r], 12))])
    pil = list(range(0, n_sub, spacing))
    vs = []
    for k in range(n_sub):
        if k in pil:
            continue
        if k > pil[-1]:
            vs.append(1.0)
        else:
            fr = (k % spacing) / spacing
            vs.append((1 - fr) ** 2 + fr ** 2)
    x, w = np.polynomial.hermite_e.hermegauss(nodes)
    w = w / w.sum()
    cache = {}
    tot_b = tot_s = 0.0
    for v in vs:
        if v not in cache:
            sd = math.sqrt(v * n0 / 2)
            b = s = 0.0
            for xi, wi in zip(x, w):
                for xj, wj in zip(x, w):
                    Hh = complex(1 + sd * xi, sd * xj)
                    c = 1.0 / (abs(Hh) ** 2 + n0)
                    g = c * Hh.conjugate()

                    def f(i, q, g=g):
                        z = g * complex(i, q)
                        return z.real, z.imag

                    m = sq.moments(f, c * abs(Hh) * math.sqrt(n0 / 2))
                    s += wi * wj * m[0]
                    b += wi * wj * m[2]
            cache[v] = (s, b)
        tot_s += cache[v][0]
        tot_b += cache[v][1]
    return tot_s / len(vs), tot_b / (4 * len(vs))


def test_ofdm_16qam_pilot_ls_inside_the_replicate_interval():
    snr_db = 16.0
    per = [simulate_ofdm_ber(kind="16qam", snr_db=snr_db, n_symbols=4, seed=8000 + s, csi="pilot_ls").ber
           for s in range(300)]
    m, sd = float(np.mean(per)), float(np.std(per, ddof=1))
    _, ber = _pilot_ls_16qam_moments(snr_db)
    assert abs(m - ber) <= Z * sd / math.sqrt(len(per))


def _short_cp_exact_ber(taps, cp, N, snr_db, npts=4000):
    """BER exacta de QPSK-OFDM con CSI perfecta y MMSE cuando el CP es más corto que el
    canal. La salida es lineal: Y = A·X_actual + B·X_anterior + ruido, con A y B sacadas
    de la cadena numpy (respuesta a cada subportadora unidad). En la subportadora k,
    Re Z_k = μ + Σ α_m ε_m + ruido gaussiano, con ε_m = ±1 independientes; la probabilidad
    de error sale de la fórmula de inversión de Gil-Pelaez,
    P = ½ − (1/π) ∫₀^∞ sen(tμ)·Π cos(α_m t)·e^{−σ²t²/2}/t dt (integral numérica convergida
    a < 1e-12). Devuelve (BER del primer símbolo, sin símbolo anterior; BER de los demás)."""
    n0 = 10 ** (-snr_db / 10)
    H = np.fft.fft(np.array(list(taps) + [0] * (N - len(taps))))
    c = np.conj(H) / (np.abs(H) ** 2 + n0)
    A = np.zeros((N, N), complex)
    Bm = np.zeros((N, N), complex)
    for j in range(N):
        X = np.zeros((2, N), complex)
        X[1, j] = 1
        A[:, j] = _np_ofdm_chain(X, taps, cp)[1]
        X = np.zeros((2, N), complex)
        X[0, j] = 1
        Bm[:, j] = _np_ofdm_chain(X, taps, cp)[1]
    out = []
    for with_prev in (False, True):
        tot = 0.0
        for k in range(N):
            wv = c[k] * np.concatenate([A[k], Bm[k] if with_prev else np.zeros(N)])
            L = len(wv)
            sig = abs(c[k]) * math.sqrt(n0 / 2)
            t = np.linspace(1e-9, math.sqrt(80.0) / sig, npts)
            for alpha, idx in ((np.concatenate([wv.real, -wv.imag]) / math.sqrt(2), k),
                               (np.concatenate([wv.imag, wv.real]) / math.sqrt(2), L + k)):
                mu = alpha[idx]
                rest = np.delete(alpha, idx)
                rest = rest[np.abs(rest) > 1e-15]
                phi = np.prod(np.cos(np.outer(t, rest)), axis=1) * np.exp(-(sig * t) ** 2 / 2)
                tot += 0.5 - np.trapezoid(np.sin(t * mu) * phi / t, t) / math.pi
        out.append(tot / (2 * N))
    return out


def test_ofdm_short_cp_ber_matches_the_exact_gil_pelaez_oracle():
    """CP = 1 < 3 retardos, 5 símbolos por réplica (el primero sin ISI): BER esperada
    (1/5)·BER₀ + (4/5)·BER₁ frente a 300 réplicas del motor (normal, 99,9 %)."""
    taps = [1.0, 0.7j, 0.6, -0.5]
    b0, b1 = _short_cp_exact_ber(taps, 1, 64, 14.0)
    theory = 0.2 * b0 + 0.8 * b1
    eng = [simulate_ofdm_ber(kind="qpsk", channel_taps=taps, cp_len=1, snr_db=14.0, n_symbols=5,
                             seed=9000 + s).ber for s in range(300)]
    m, se = float(np.mean(eng)), float(np.std(eng, ddof=1) / math.sqrt(len(eng)))
    assert abs(m - theory) <= Z * se
    # con CP suficiente el mismo oráculo da la BER de AWGN-MMSE por subportadora
    c0, c1 = _short_cp_exact_ber(taps, 16, 64, 14.0)
    assert c0 == pytest.approx(c1, rel=1e-9) and b1 > 3 * c1


def test_ofdm_default_cfo_estimation_is_the_noisy_receiver():
    kw = dict(kind="qpsk", snr_db=5.0, n_symbols=4, seed=3, cfo_norm=0.003)
    d = simulate_ofdm_ber(**kw)
    assert d.cfo_estimate == simulate_ofdm_ber(**kw, cfo_estimation="noisy").cfo_estimate
    assert d.cfo_estimate != simulate_ofdm_ber(**kw, cfo_estimation="noiseless").cfo_estimate
