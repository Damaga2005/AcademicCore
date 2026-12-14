# SPDX-License-Identifier: MIT
"""Tests de compresion multimedia (media_compression.py)."""

import math
import random

import pytest

from academic_core.domain.circuits.signals.media_compression import (
    compress_audio_dct,
    compress_image_grayscale,
    compress_video_dct,
    jpeg_quantization_table,
    lpc_encode,
    lpc_synthesis,
    psnr_db,
)
from academic_core.domain.circuits.signals.stochastic_processes import generate_ar1_process


def _image():
    return [[float((r * 4 + c * 2 + (30 if (r // 8 + c // 8) % 2 else 0)) % 256) for c in range(32)] for r in range(24)]


def test_jpeg_table_scaling():
    assert jpeg_quantization_table(50)[0][0] == 16  # base
    assert jpeg_quantization_table(100)[0] == [1] * 8
    assert jpeg_quantization_table(25)[0][0] == 32
    with pytest.raises(Exception):
        jpeg_quantization_table(0)


def test_image_codec_quality_monotonic():
    img = _image()
    results = {q: compress_image_grayscale(img, q) for q in (10, 50, 90)}
    assert results[10].psnr_db < results[50].psnr_db < results[90].psnr_db
    assert results[90].estimated_bytes > results[10].estimated_bytes
    assert results[50].psnr_db > 35.0
    assert psnr_db(img, results[50].reconstructed) == pytest.approx(results[50].psnr_db)
    # Imagen constante: MSE nula tras cuantizar (DC exacto en la tabla).
    const = [[128.0] * 16 for _ in range(16)]
    rc = compress_image_grayscale(const, 75)
    assert rc.mse == pytest.approx(0.0, abs=1e-18)
    with pytest.raises(Exception):
        compress_image_grayscale([[300.0]], 50)


def test_lpc_recovers_ar_coefficients_and_stable():
    rng = random.Random(2)
    w = [rng.gauss(0, 1) for _ in range(30000)]
    x = [0.0] * 30000
    for n in range(2, 30000):
        x[n] = 1.2 * x[n - 1] - 0.5 * x[n - 2] + w[n]
    x = x[1000:]
    res = lpc_encode(x, 2)
    assert res.predictor_coeffs == pytest.approx([1.2, -0.5], abs=0.03)
    assert res.is_stable
    assert all(abs(k) < 1.0 for k in res.reflection_coeffs)
    assert res.residual_variance == pytest.approx(1.0, rel=0.1)
    rec = lpc_synthesis(res.predictor_coeffs, res.residual)
    assert rec == pytest.approx(x, abs=1e-9)


def test_audio_dct_compression_snr_increases_with_keep():
    rng = random.Random(3)
    sig = [math.cos(2 * math.pi * 0.01 * n) + 0.4 * math.cos(2 * math.pi * 0.05 * n + 1) + rng.gauss(0, 0.05) for n in range(4096)]
    low = compress_audio_dct(sig, 256, 0.05)
    high = compress_audio_dct(sig, 256, 0.5)
    assert high.snr_db > low.snr_db + 5.0
    assert high.compression_ratio < low.compression_ratio
    assert len(high.reconstructed) == len(sig)

def test_video_codec_dpcm_smooth_motion():
    # Secuencia suave: patron que se desplaza lentamente (DPCM eficaz).
    frames = []
    for f in range(6):
        frames.append([[float(120 + 40 * math.sin((r + f) * 0.3) * math.cos((c - f) * 0.2)) for c in range(32)] for r in range(24)])
    res = compress_video_dct(frames, 75)
    assert res.frame_count == 6
    assert len(res.reconstructed_frames) == 6
    assert res.psnr_db > 30.0
    assert res.compression_ratio > 3.0
