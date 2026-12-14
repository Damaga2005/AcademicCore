# SPDX-License-Identifier: MIT
"""Tests OFDM (ofdm_modulation.py). Oraculos: ida-vuelta exacta, CP vs ISI,
PAPR analitico de casos extremos y tendencias BER conocidas."""

import math
import random

import pytest

from academic_core.domain.circuits.signals.ofdm_modulation import (
    apply_cfo,
    apply_multipath_channel,
    channel_frequency_response,
    constellation_points,
    correct_cfo,
    equalize_symbol,
    estimate_ofdm_cfo_cp,
    ofdm_clip,
    ofdm_demodulate,
    ofdm_modulate,
    papr_db,
    simulate_ofdm_ber,
)


def _symbols(seed=1):
    rng = random.Random(seed)
    const = constellation_points("qpsk")
    return [[const[rng.randrange(4)][0] for _ in range(16)] for _ in range(5)]


def _max_err(a, b):
    return max(abs(x - y) for ra, rb in zip(a, b) for x, y in zip(ra, rb))


def test_ofdm_roundtrip_and_multipath_within_cp():
    syms = _symbols()
    wave = ofdm_modulate(syms, 4)
    assert _max_err(ofdm_demodulate(wave, 16, 4), syms) < 1e-12
    taps = [1.0, 0.5j, 0.3]
    rx = ofdm_demodulate(apply_multipath_channel(wave, taps), 16, 4)
    H = channel_frequency_response(taps, 16)
    eq = [equalize_symbol(s, H, 0.0, "zf") for s in rx]
    err = max(abs(a - b) for ra, rb in zip(syms, eq) for a, b in zip(ra, rb))
    assert err < 1e-9


def test_ofdm_short_cp_causes_isi():
    syms = _symbols()
    taps = [1.0, 0.5j, 0.3]
    wave = ofdm_modulate(syms, 1)
    rx = ofdm_demodulate(apply_multipath_channel(wave, taps), 16, 1)
    H = channel_frequency_response(taps, 16)
    eq = [equalize_symbol(s, H, 0.0, "zf") for s in rx]
    err = max(abs(a - b) for ra, rb in zip(syms, eq) for a, b in zip(ra, rb))
    assert err > 0.05


def test_ofdm_cfo_cp_estimator_and_correction():
    syms = _symbols()
    wave = ofdm_modulate(syms, 4)
    shifted = apply_cfo(wave, 0.002)
    assert estimate_ofdm_cfo_cp(shifted, 16, 4) == pytest.approx(0.002, abs=1e-9)
    corrected = correct_cfo(shifted, estimate_ofdm_cfo_cp(shifted, 16, 4))
    assert _max_err(ofdm_demodulate(corrected, 16, 4), syms) < 1e-9


def test_papr_analytic_extremes_and_clipping():
    one_tone = ofdm_modulate([[1.0 + 0j] + [0j] * 15], 0)
    assert papr_db(one_tone) == pytest.approx(0.0, abs=1e-9)
    all_same = ofdm_modulate([[1.0 + 0j] * 16], 0)
    assert papr_db(all_same) == pytest.approx(10 * math.log10(16), abs=1e-6)
    wave = ofdm_modulate(_symbols(), 4)
    clipped, err = ofdm_clip(wave, 1.2)
    assert papr_db(clipped) < papr_db(wave)
    assert max(abs(v) for v in clipped) <= 1.2 * math.sqrt(sum(abs(v) ** 2 for v in wave) / len(wave)) + 1e-12
    assert sum(abs(e) ** 2 for e in err) > 0


def test_ofdm_ber_trends_and_csi():
    low = simulate_ofdm_ber("qpsk", 64, 16, [1.0], 0.0, 60, seed=5)
    high = simulate_ofdm_ber("qpsk", 64, 16, [1.0], 15.0, 60, seed=5)
    assert high.ber < low.ber
    assert high.ber < 0.005
    q16 = simulate_ofdm_ber("16qam", 64, 16, [1.0], 20.0, 60, seed=5)
    assert q16.ber < 0.01
    mp_taps = [1.0, 0.4j, 0.2]
    perfect = simulate_ofdm_ber("qpsk", 64, 16, mp_taps, 15.0, 80, seed=6, csi="perfect")
    pilot = simulate_ofdm_ber("qpsk", 64, 16, mp_taps, 15.0, 80, seed=6, csi="pilot_ls")
    none = simulate_ofdm_ber("qpsk", 64, 16, mp_taps, 15.0, 80, seed=6, csi="none")
    assert perfect.ber < 0.01
    assert pilot.ber < none.ber
    assert pilot.ber < 0.02
    assert high.papr_mean_db > 4.0  # PAPR tipico OFDM ~ 6-8 dB en media


def test_ofdm_ber_with_cfo_compensated():
    r = simulate_ofdm_ber("qpsk", 64, 16, [1.0, 0.4], 15.0, 60, seed=7, cfo_norm=0.001)
    assert r.ber < 0.01