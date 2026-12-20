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
def _grid_confusion(points, sigma, step=25, span=7.0):
    pts = np.array([[p[0], p[1]] for p in points])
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
    for i, (pi, pq) in enumerate(pts):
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
@pytest.mark.parametrize("kind,k", [(ModulationKind.PSK8, 3), (ModulationKind.QAM16, 4), (ModulationKind.QAM64, 6)])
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
    """El CFO se estima y corrige antes de sumar el ruido (idealización del motor), así
    que la BER es la de AWGN: Q(√SNR) para QPSK con SNR = Es/N0."""
    snr_db = 6.0
    r = simulate_ofdm_ber(kind="qpsk", snr_db=snr_db, n_symbols=200, seed=210, cfo_norm=0.005)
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


def test_qpsk_ber_is_calibrated_across_40_seeds():
    """QPSK Gray: los dos bits dependen de ruidos independientes, así que el recuento por
    semilla es binomial(2·Nsym, Q(√(2Eb/N0))) exacto."""
    counts = [MC.simulate_monte_carlo_ber("QPSK", ChannelImpairments(eb_n0_db=4.0), num_symbols=2000, seed=s).bit_errors
              for s in range(1000, 1040)]
    _calibration(counts, 4000, float(Q(math.sqrt(2 * 10 ** 0.4))), 1)


def test_binary_detection_is_calibrated_across_40_seeds():
    counts = [simulate_detection_mc([[-1.0], [1.0]], 1.0, 2000, seed=s).confusion[0][1] for s in range(2000, 2040)]
    _calibration(counts, 2000, float(Q(1.0)), 2)


def test_ofdm_qpsk_is_calibrated_across_30_seeds():
    snr_db = 6.0
    counts = [simulate_ofdm_ber(kind="qpsk", snr_db=snr_db, n_symbols=20, seed=s).bit_errors for s in range(4000, 4030)]
    _calibration(counts, 64 * 20 * 2, float(Q(math.sqrt(10 ** (snr_db / 10)))), 3)
