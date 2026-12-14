# SPDX-License-Identifier: MIT
"""Tests de transformadas (discrete_transforms.py). Oraculos: Parseval,
reconstruccion exacta, autovalores conocidos y DCT de scipy si esta."""

import math
import random

import pytest

from academic_core.domain.circuits.signals.discrete_transforms import (
    WAVELET_FILTERS,
    dct_ii,
    dct_ii_2d,
    idct_ii,
    idct_ii_2d,
    klt_reconstruct,
    klt_transform,
    qmf_analysis,
    qmf_synthesis,
    wavelet_dwt,
    wavelet_idwt,
)


def test_dct_orthonormal_roundtrip_and_parseval():
    rng = random.Random(5)
    x = [rng.gauss(0, 1) for _ in range(32)]
    X = dct_ii(x)
    assert idct_ii(X) == pytest.approx(x, abs=1e-12)
    assert sum(v * v for v in X) == pytest.approx(sum(v * v for v in x), rel=1e-12)


def test_dct_matches_scipy_when_available():
    sfft = pytest.importorskip("scipy.fft")
    rng = random.Random(1)
    x = [rng.gauss(0, 1) for _ in range(16)]
    ref = sfft.dct(x, type=2, norm="ortho")
    assert dct_ii(x) == pytest.approx([float(v) for v in ref], abs=1e-10)


def test_dct_constant_signal_only_dc():
    X = dct_ii([3.0] * 8)
    assert X[0] == pytest.approx(3.0 * math.sqrt(8))
    assert X[1:] == pytest.approx([0.0] * 7, abs=1e-12)


def test_dct2d_roundtrip():
    rng = random.Random(2)
    blk = [[rng.gauss(0, 1) for _ in range(8)] for _ in range(8)]
    rec = idct_ii_2d(dct_ii_2d(blk))
    for i in range(8):
        assert rec[i] == pytest.approx(blk[i], abs=1e-12)


def test_klt_recovers_known_variances():
    rng = random.Random(0)
    data = []
    for _ in range(4000):
        data.append([2.0 * rng.gauss(0, 1), 0.5 * rng.gauss(0, 1), 0.1 * rng.gauss(0, 1)])
    res = klt_transform(data)
    assert res.eigenvalues == pytest.approx([4.0, 0.25, 0.01], rel=0.08)
    full = klt_reconstruct(res, 3)
    err = max(abs(data[i][j] - full[i][j]) for i in range(4000) for j in range(3))
    assert err < 1e-9
    one = klt_reconstruct(res, 1)
    mse = sum((data[i][j] - one[i][j]) ** 2 for i in range(4000) for j in range(3)) / (4000 * 3)
    assert mse == pytest.approx((0.25 + 0.01) / 3, rel=0.08)
    assert res.energy_fraction[0] > 0.9


def test_qmf_and_wavelet_perfect_reconstruction():
    rng = random.Random(7)
    x = [rng.gauss(0, 1) for _ in range(64)]
    for name in ("haar", "db2"):
        a, d = qmf_analysis(x, WAVELET_FILTERS[name])
        rec = qmf_synthesis(a, d, WAVELET_FILTERS[name])
        assert rec == pytest.approx(x, abs=1e-12)
        for levels in (1, 2, 3):
            coeffs = wavelet_dwt(x, name, levels)
            assert sum(v * v for v in coeffs) == pytest.approx(sum(v * v for v in x), rel=1e-12)
            assert wavelet_idwt(coeffs, name, levels) == pytest.approx(x, abs=1e-12)
    with pytest.raises(Exception):
        wavelet_dwt(x, "db99", 1)
    with pytest.raises(Exception):
        qmf_analysis([1.0, 2.0, 3.0], WAVELET_FILTERS["haar"])