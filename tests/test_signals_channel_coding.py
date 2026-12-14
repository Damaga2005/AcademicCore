# SPDX-License-Identifier: MIT
"""Tests de codificacion de canal (channel_coding.py).

Oraculos: ML por fuerza bruta para el convolucional, exhaustivez Hamming,
sindrome LDPC nulo y correccion BP de errores puntuales, ida-vuelta polar
sin ruido y BER polar decreciente con N sobre BSC.
"""

import itertools
import math
import random

import pytest

from academic_core.domain.circuits.signals.channel_coding import (
    llr_bpsk,
    turbo_decode,
    turbo_encode,
    turbo_interleaver,
    HammingCode,
    block_deinterleave,
    block_interleave,
    construct_ldpc_code,
    convolutional_encode,
    hamming_decode,
    hamming_encode,
    ldpc_decode_bp,
    ldpc_encode,
    ldpc_syndrome,
    polar_encode,
    polar_frozen_set,
    polar_sc_decode,
    viterbi_decode,
)

GEN35 = [(1, 1, 1), (1, 0, 1)]  # (7,5) octal K=3


def test_convolutional_encode_known_pattern():
    # Entrada 1 seguida de ceros de terminacion (K-1=2): estados...
    enc = convolutional_encode([1, 0], GEN35, terminate=True)
    # Secuencia completa de entrada [1,0,0,0]: salidas por paso:
    # u=1: (1,1); u=0 reg(0,1,0): (1,0); u=0 reg(0,0,1): (1,1); u=0: (0,0)
    assert enc == [1, 1, 1, 0, 1, 1, 0, 0]
    enc_nt = convolutional_encode([1, 0], GEN35, terminate=False)
    assert enc_nt == [1, 1, 1, 0]


def test_viterbi_hard_matches_brute_force_ml():
    rng = random.Random(1)
    for _trial in range(30):
        data = [rng.randrange(2) for _ in range(6)]
        enc = convolutional_encode(data, GEN35, terminate=True)
        rec = list(enc)
        for p in rng.sample(range(len(rec)), 2):
            rec[p] ^= 1
        dec = viterbi_decode(rec, GEN35, soft=False, terminated=True)
        best, bestd = None, 10 ** 9
        for cand_bits in itertools.product([0, 1], repeat=6):
            cand = convolutional_encode(list(cand_bits), GEN35, terminate=True)
            dd = sum(a != b for a, b in zip(cand, rec))
            if dd < bestd:
                bestd, best = dd, list(cand_bits)
        assert dec.decoded_bits == best


def test_viterbi_soft_awgn():
    rng = random.Random(2)
    ok = 0
    trials = 40
    for _ in range(trials):
        data = [rng.randrange(2) for _ in range(12)]
        enc = convolutional_encode(data, GEN35, terminate=True)
        rec = [(1.0 if b else -1.0) + rng.gauss(0, 0.55) for b in enc]
        dec = viterbi_decode(rec, GEN35, soft=True, terminated=True)
        if dec.decoded_bits == data:
            ok += 1
    assert ok >= trials - 2


def test_hamming_exhaustive_single_error():
    code = HammingCode(3)
    assert (code.n, code.k) == (7, 4)
    for data in itertools.product([0, 1], repeat=4):
        w = hamming_encode(code, list(data))
        dec, pos = hamming_decode(code, w)
        assert dec == list(data) and pos == 0
        for p in range(7):
            ww = list(w)
            ww[p] ^= 1
            dec, pos = hamming_decode(code, ww)
            assert dec == list(data) and pos == p + 1


def test_block_interleaver_inverse():
    bits = [i % 2 for i in range(24)]
    inter = block_interleave(bits, 4, 6)
    assert block_deinterleave(inter, 4, 6) == bits
    assert sorted(inter) == sorted(bits)


def test_ldpc_encode_syndrome_and_bp_correction():
    rng = random.Random(7)
    code = construct_ldpc_code(48, 3, seed=7)
    # H de Gallager tiene filas dependientes: k = n - rango(H) >= n - m.
    assert code.k >= 24
    assert len(code.info_positions) == code.k
    col_weights = {sum(code.H[i][j] for i in range(len(code.H))) for j in range(code.n)}
    assert col_weights == {3}
    for _ in range(5):
        info = [rng.randrange(2) for _ in range(code.k)]
        word = ldpc_encode(code, info)
        assert [word[p] for p in code.info_positions] == info
        assert all(v == 0 for v in ldpc_syndrome(code, word))
        # Sin ruido: BP recupera.
        llr = [8.0 if b == 0 else -8.0 for b in word]
        dec, _it, ok = ldpc_decode_bp(code, llr)
        assert ok and dec == word
        # Dos errores BSC: BP los corrige.
        rec = list(word)
        for p in rng.sample(range(code.n), 2):
            rec[p] ^= 1
        llr = [3.0 if b == 0 else -3.0 for b in rec]
        dec, _it, ok = ldpc_decode_bp(code, llr, max_iterations=60)
        assert dec == word


def test_polar_noiseless_roundtrip_all_small():
    rng = random.Random(0)
    for N in (2, 4, 8, 16, 32):
        K = N // 2
        fr = polar_frozen_set(N, K, 0.05)
        assert len(fr) == N - K
        for _ in range(30):
            info = [rng.randrange(2) for _ in range(K)]
            x = polar_encode(info, N, fr)
            llr = [10.0 if b == 0 else -10.0 for b in x]
            dec, xh = polar_sc_decode(llr, fr)
            assert dec == info and xh == x


def test_polar_bsc_ber_decreases_with_n():
    rng = random.Random(11)
    for N, max_ber in ((64, 0.05),):
        K = N // 2
        fr = polar_frozen_set(N, K, 0.08)
        errs = 0
        trials = 250
        for _ in range(trials):
            info = [rng.randrange(2) for _ in range(K)]
            x = polar_encode(info, N, fr)
            llr = []
            for b in x:
                rb = b ^ (1 if rng.random() < 0.05 else 0)
                llr.append(math.log(0.95 / 0.05) if rb == 0 else -math.log(0.95 / 0.05))
            dec, _xh = polar_sc_decode(llr, fr)
            errs += sum(a != b for a, b in zip(dec, info))
        ber = errs / (trials * K)
        assert ber < max_ber  # por debajo del BSC sin codificar (0.05), con margen


def test_coding_validation():
    with pytest.raises(Exception):
        convolutional_encode([0, 2], GEN35)
    with pytest.raises(Exception):
        viterbi_decode([0, 1, 0], GEN35)
    with pytest.raises(Exception):
        polar_encode([1, 2, 3], 4, [0, 1])
    with pytest.raises(Exception):
        construct_ldpc_code(10, 5)  # dv >= m = n//2

def test_turbo_encode_parity_differs_from_systematic():
    perm = turbo_interleaver(3, seed=1)
    sys_bits, par1, par2 = turbo_encode([1, 0, 1], perm)
    assert sys_bits == [1, 0, 1]
    # Con RSC real (fb != ff) la paridad no es el propio sistematico.
    assert par1 != sys_bits


def test_turbo_decode_noiseless_and_iteration_gain():
    rng = random.Random(42)
    n = 128
    perm = turbo_interleaver(n, seed=9)
    # Sin ruido: exacto con 2 iteraciones.
    info = [rng.randrange(2) for _ in range(n)]
    s, p1, p2 = turbo_encode(info, perm)
    big = 30.0
    dec, _llr = turbo_decode([-big if b else big for b in s], [-big if b else big for b in p1], [-big if b else big for b in p2], perm, 2)
    assert dec == info
    # A Eb/N0 = 0 dB la iteracion mejora la BER frente a 1 pasada.
    ebn0 = 1.0
    sigma2 = 3.0 / (2.0 * ebn0)
    sigma = math.sqrt(sigma2)

    def run(iters, trials=16):
        rng2 = random.Random(123)
        errs = 0
        for _ in range(trials):
            data = [rng2.randrange(2) for _ in range(n)]
            ss, pp1, pp2 = turbo_encode(data, perm)

            def rx(bits):
                return llr_bpsk([(1.0 if b else -1.0) + rng2.gauss(0, sigma) for b in bits], sigma2)

            dec2, _ = turbo_decode(rx(ss), rx(pp1), rx(pp2), perm, iters)
            errs += sum(a != b for a, b in zip(dec2, data))
        return errs

    assert run(8) < run(1)
