"""SIG-GAP-06: objective metrics (SSIM, segmental SNR, PSNR, bits per pixel/sample).

Independent oracles: scikit-image's structural_similarity configured as in Wang et
al. 2004 (Gaussian σ = 1.5, population covariance), and numpy re-computations of
the segmental SNR and PSNR definitions.
"""

from __future__ import annotations

import math
import random

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.media_quality_metrics import (
    bits_per_pixel,
    bits_per_sample,
    psnr_db_8bit,
    segmental_snr_db,
    ssim,
)

np = pytest.importorskip("numpy")


def _img(rows, cols, seed):
    rng = random.Random(seed)
    return [[rng.randint(0, 255) for _ in range(cols)] for _ in range(rows)]


def _noisy(img, sigma, seed):
    rng = random.Random(seed)
    return [[min(255, max(0, round(v + rng.gauss(0, sigma)))) for v in r] for r in img]


@pytest.mark.parametrize("rows,cols,sigma,seed", [(11, 11, 5, 1), (32, 24, 10, 2), (40, 40, 30, 3),
                                                  (17, 29, 1, 4), (64, 48, 60, 5)])
def test_ssim_matches_scikit_image(rows, cols, sigma, seed):
    metrics = pytest.importorskip("skimage.metrics")
    a = _img(rows, cols, seed)
    b = _noisy(a, sigma, seed + 10)
    ours = ssim(a, b)
    ref = metrics.structural_similarity(np.asarray(a, float), np.asarray(b, float), gaussian_weights=True,
                                        sigma=1.5, use_sample_covariance=False, data_range=255)
    assert ours == pytest.approx(ref, abs=1e-9)


def test_ssim_on_a_natural_image_matches_scikit_image():
    data = pytest.importorskip("skimage.data")
    metrics = pytest.importorskip("skimage.metrics")
    cam = data.camera()[200:248, 200:248].astype(int).tolist()
    b = _noisy(cam, 12, 7)
    ref = metrics.structural_similarity(np.asarray(cam, float), np.asarray(b, float), gaussian_weights=True,
                                        sigma=1.5, use_sample_covariance=False, data_range=255)
    assert ssim(cam, b) == pytest.approx(ref, abs=1e-9)


def test_ssim_identity_symmetry_and_monotonicity():
    a = _img(24, 24, 9)
    assert ssim(a, a) == pytest.approx(1.0, abs=1e-12)
    b = _noisy(a, 20, 1)
    assert ssim(a, b) == pytest.approx(ssim(b, a), abs=1e-12)
    vals = [ssim(a, _noisy(a, s, 3)) for s in (2, 10, 40)]
    assert vals[0] > vals[1] > vals[2]


@pytest.mark.parametrize("a,b,kw", [([[1] * 10] * 10, [[1] * 10] * 10, {}),
                                    ([[1] * 11] * 11, [[1] * 12] * 11, {}),
                                    ([[1] * 11] * 11, [[1] * 11] * 11, {"data_range": 0}),
                                    ([], [], {})])
def test_ssim_rejects(a, b, kw):
    with pytest.raises(SignalsError):
        ssim(a, b, **kw)


def _segsnr_oracle(x, y, n, lo=-10.0, hi=35.0):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    out = []
    for s in range(0, len(x), n):
        xs, ys = x[s:s + n], y[s:s + n]
        if s > 0 and len(xs) < max(1, n // 2):
            break
        ps, pe = float((xs ** 2).sum()), float(((xs - ys) ** 2).sum())
        v = hi if pe == 0 else (lo if ps == 0 else 10 * math.log10(ps / pe))
        out.append(min(hi, max(lo, v)))
    return float(np.mean(out))


@pytest.mark.parametrize("n_samples,frame,noise,seed", [(1024, 256, 0.01, 1), (1000, 256, 0.1, 2),
                                                        (1100, 256, 0.3, 3), (300, 64, 0.05, 4)])
def test_segmental_snr_matches_numpy(n_samples, frame, noise, seed):
    rng = random.Random(seed)
    x = [math.sin(0.05 * k) * (1 + (k // 200) % 3) for k in range(n_samples)]
    y = [v + rng.gauss(0, noise) for v in x]
    assert segmental_snr_db(x, y, frame) == pytest.approx(_segsnr_oracle(x, y, frame), abs=1e-9)


def test_segmental_snr_clamps_and_partial_frame_rule():
    x = [1.0] * 256 + [0.0] * 256
    y = [1.0] * 256 + [0.5] * 256
    assert segmental_snr_db(x, y, 256) == pytest.approx((35.0 - 10.0) / 2)
    # 256 + 100 samples: the 100-sample tail (< 128) is ignored
    x2 = [1.0] * 256 + [0.0] * 100
    assert segmental_snr_db(x2, [1.0] * 256 + [5.0] * 100, 256) == 35.0
    with pytest.raises(SignalsError):
        segmental_snr_db([1.0], [1.0, 2.0])
    with pytest.raises(SignalsError):
        segmental_snr_db([1.0], [1.0], frame_len=0)
    with pytest.raises(SignalsError):
        segmental_snr_db([1.0], [1.0], floor_db=5, ceiling_db=5)


def test_psnr_and_rates():
    a = _img(16, 16, 1)
    b = _noisy(a, 5, 2)
    mse = float(((np.asarray(a, float) - np.asarray(b, float)) ** 2).mean())
    assert psnr_db_8bit(a, b) == pytest.approx(10 * math.log10(255 ** 2 / mse), abs=1e-9)
    assert bits_per_pixel(100, 10, 20) == 4.0 and bits_per_sample(3, 8) == 3.0
    for bad in ((-1, 1, 1), (1, 0, 1), (1, 1, 0)):
        with pytest.raises(SignalsError):
            bits_per_pixel(*bad)
    with pytest.raises(SignalsError):
        bits_per_sample(1, 0)
