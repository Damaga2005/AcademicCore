# SPDX-License-Identifier: MIT
"""Tests MIMO (mimo_communications.py). Oraculos: numpy det/SVD si esta,
Alamouti exacto sin ruido, ZF = identidad escalada y orden de diversidad."""

import math
import random

import pytest

from academic_core.domain.circuits.signals.mimo_communications import (
    alamouti_decode,
    alamouti_decode_2x2,
    alamouti_encode,
    generate_rayleigh_channel,
    gram_matrix,
    matmul,
    mimo_capacity,
    mimo_capacity_waterfilling,
    mrc_combine,
    precoder_mmse,
    precoder_zf,
    simulate_diversity_ber,
    singular_values_squared,
)


def _random_H(seed=3):
    rng = random.Random(seed)
    return [[complex(rng.gauss(0, 1), rng.gauss(0, 1)) for _ in range(3)] for _ in range(2)]


def test_singular_values_and_capacity_vs_numpy():
    np = pytest.importorskip("numpy")
    H = _random_H()
    ours = singular_values_squared(H)
    ref = sorted((np.linalg.svd(np.array(H), compute_uv=False) ** 2).tolist(), reverse=True)
    assert ours == pytest.approx(ref, rel=1e-9)
    for snr in (0.0, 10.0):
        A = np.eye(2) + (10 ** (snr / 10)) / 3 * np.array(H) @ np.array(H).conj().T
        ref_cap = float(np.log2(np.linalg.det(A)).real)
        assert mimo_capacity(H, snr) == pytest.approx(ref_cap, rel=1e-9)
    assert mimo_capacity_waterfilling(H, 10.0) >= mimo_capacity(H, 10.0) - 1e-9
    assert mimo_capacity(H, 0.0) < mimo_capacity(H, 20.0)


def test_capacity_identity_channel():
    H = [[1.0 + 0j, 0j], [0j, 1.0 + 0j]]
    # lambda = (1,1), nt=2, SNR=10dB -> rho=5: C = 2*log2(1+5)
    assert mimo_capacity(H, 10.0) == pytest.approx(2 * math.log2(6.0))


def test_alamouti_exact_noiseless():
    s1, s2 = 0.7 - 0.4j, -0.2 + 0.9j
    h = [0.8 + 0.3j, -0.5 + 0.6j]
    slot1, slot2 = alamouti_encode(s1, s2)
    r1 = h[0] * slot1[0] + h[1] * slot1[1]
    r2 = h[0] * slot2[0] + h[1] * slot2[1]
    d1, d2 = alamouti_decode(r1, r2, h)
    assert abs(d1 - s1) < 1e-12 and abs(d2 - s2) < 1e-12
    H = [[0.8 + 0.3j, -0.5 + 0.6j], [0.2 - 0.7j, 0.9 + 0.1j]]
    rx = [[H[i][0] * slot1[0] + H[i][1] * slot1[1] for i in range(2)],
          [H[i][0] * slot2[0] + H[i][1] * slot2[1] for i in range(2)]]
    d1, d2 = alamouti_decode_2x2(rx, H)
    assert abs(d1 - s1) < 1e-12 and abs(d2 - s2) < 1e-12


def test_mrc_combine_exact():
    s = 0.5 + 0.5j
    gains = [1.0 + 0j, 0.5j, -0.3 + 0.2j]
    received = [g * s for g in gains]
    assert abs(mrc_combine(received, gains) - s) < 1e-12


def test_precoders_power_and_zf_identity():
    H = _random_H()
    for W in (precoder_zf(H), precoder_mmse(H, 10.0)):
        assert sum(abs(v) ** 2 for row in W for v in row) == pytest.approx(1.0)
    W = precoder_zf(H)
    HW = matmul(H, W)
    # H W debe ser diagonal (escalar por identidad tras normalizar potencia).
    assert abs(HW[0][1]) < 1e-9 and abs(HW[1][0]) < 1e-9
    assert HW[0][0] == pytest.approx(HW[1][1]) and HW[0][0].real > 0


def test_rayleigh_channel_seeded_and_gram_psd():
    H1 = generate_rayleigh_channel(2, 2, seed=5)
    H2 = generate_rayleigh_channel(2, 2, seed=5)
    assert H1 == H2
    G = gram_matrix(H1)
    # Hermitiana: G[i][j] = conj(G[j][i]), diagonal real >= 0.
    assert G[0][1] == pytest.approx(G[1][0].conjugate())
    assert G[0][0].real >= 0 and abs(G[0][0].imag) < 1e-15


def test_diversity_ber_ordering():
    siso = simulate_diversity_ber("siso", 10.0, "qpsk", 4000, seed=5)
    mrc2 = simulate_diversity_ber("mrc2", 10.0, "qpsk", 4000, seed=5)
    ala = simulate_diversity_ber("alamouti2x1", 10.0, "qpsk", 4000, seed=5)
    assert ala.ber < siso.ber
    assert mrc2.ber < siso.ber
    assert siso.ber > 0.02  # Rayleigh sin diversidad a 10 dB (del orden de 4e-2)
    ala20 = simulate_diversity_ber("alamouti2x1", 20.0, "qpsk", 4000, seed=5)
    assert ala20.ber < ala.ber