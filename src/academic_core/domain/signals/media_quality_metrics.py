# SPDX-License-Identifier: MIT
"""Objective quality metrics for the media profiles (SIG-GAP-06, 2026-12-20).

* :func:`psnr_db_8bit`: PSNR with peak 255 (``media_compression.psnr_db``).
* :func:`ssim`: structural similarity, Wang, Bovik, Sheikh and Simoncelli
  (IEEE TIP 13(4), 2004) with their parameters: 11×11 circular-symmetric Gaussian
  window σ = 1.5 (normalised), K1 = 0.01, K2 = 0.03, L = 255; local statistics are
  weighted population moments; the index is the mean SSIM map over the positions
  where the whole window fits in the image (the 'valid' region of the authors'
  MATLAB code).
* :func:`segmental_snr_db`: mean of per-frame SNRs, each clamped to
  [−10, 35] dB (the usual convention for speech codecs; frames with no error count
  as 35 dB, frames with no signal as −10 dB).
* :func:`bits_per_pixel` and :func:`bits_per_sample`.
"""

from __future__ import annotations

import math
from typing import List, Sequence

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.media_compression import psnr_db as _psnr
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed

SSIM_K1 = 0.01
SSIM_K2 = 0.03
SSIM_WINDOW = 11
SSIM_SIGMA = 1.5


@engine_entry
def psnr_db_8bit(original: Sequence[Sequence[float]], reconstructed: Sequence[Sequence[float]]) -> float:
    return _psnr(original, reconstructed)


def _gaussian_window(size: int, sigma: float) -> List[float]:
    half = size // 2
    w = [math.exp(-((k - half) ** 2) / (2.0 * sigma * sigma)) for k in range(size)]
    s = sum(w)
    return [v / s for v in w]


@fail_closed
def ssim(original: Sequence[Sequence[float]], distorted: Sequence[Sequence[float]],
         data_range: float = 255.0) -> float:
    """Mean SSIM (module docstring). Images must be at least 11×11."""
    require_finite("ssim", locals())
    rows = len(original)
    cols = len(original[0]) if rows else 0
    if rows == 0 or any(len(r) != cols for r in original) or len(distorted) != rows \
            or any(len(r) != cols for r in distorted):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "images must be equal-size rectangles")
    if rows < SSIM_WINDOW or cols < SSIM_WINDOW:
        raise SignalsError(SignalsStatus.INVALID, "SSIM needs images of at least 11x11")
    if not data_range > 0:
        raise SignalsError(SignalsStatus.INVALID, "data_range must be > 0")
    g = _gaussian_window(SSIM_WINDOW, SSIM_SIGMA)
    x = [[float(v) for v in r] for r in original]
    y = [[float(v) for v in r] for r in distorted]

    def filt(img):  # separable 'valid' correlation
        h = [[sum(g[k] * row[c + k] for k in range(SSIM_WINDOW)) for c in range(cols - SSIM_WINDOW + 1)]
             for row in img]
        return [[sum(g[k] * h[r + k][c] for k in range(SSIM_WINDOW)) for c in range(len(h[0]))]
                for r in range(rows - SSIM_WINDOW + 1)]

    mx, my = filt(x), filt(y)
    sxx = filt([[v * v for v in r] for r in x])
    syy = filt([[v * v for v in r] for r in y])
    sxy = filt([[a * b for a, b in zip(rx, ry)] for rx, ry in zip(x, y)])
    c1 = (SSIM_K1 * data_range) ** 2
    c2 = (SSIM_K2 * data_range) ** 2
    total, n = 0.0, 0
    for i in range(len(mx)):
        for j in range(len(mx[0])):
            ux, uy = mx[i][j], my[i][j]
            vx, vy, cxy = sxx[i][j] - ux * ux, syy[i][j] - uy * uy, sxy[i][j] - ux * uy
            total += ((2 * ux * uy + c1) * (2 * cxy + c2)) / ((ux * ux + uy * uy + c1) * (vx + vy + c2))
            n += 1
    return total / n


@fail_closed
def segmental_snr_db(reference: Sequence[float], processed: Sequence[float], frame_len: int = 256,
                     floor_db: float = -10.0, ceiling_db: float = 35.0) -> float:
    """Mean of per-frame SNR (dB) clamped to [floor_db, ceiling_db]; the last partial
    frame counts if it has at least frame_len/2 samples."""
    require_finite("segmental_snr_db", locals())
    if len(reference) != len(processed) or not reference:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "signals must have the same, non-zero length")
    if isinstance(frame_len, bool) or not isinstance(frame_len, int) or frame_len < 1:
        raise SignalsError(SignalsStatus.INVALID, "frame_len must be an integer >= 1")
    if not floor_db < ceiling_db:
        raise SignalsError(SignalsStatus.INVALID, "floor_db < ceiling_db required")
    vals = []
    for start in range(0, len(reference), frame_len):
        x = reference[start:start + frame_len]
        if len(x) < max(1, frame_len // 2) and start > 0:
            break
        y = processed[start:start + frame_len]
        ps = math.fsum(float(v) ** 2 for v in x)
        pe = math.fsum((float(a) - float(b)) ** 2 for a, b in zip(x, y))
        if pe == 0.0:
            snr = ceiling_db
        elif ps == 0.0:
            snr = floor_db
        else:
            snr = 10.0 * math.log10(ps / pe)
        vals.append(min(ceiling_db, max(floor_db, snr)))
    return math.fsum(vals) / len(vals)


def bits_per_pixel(coded_bytes: int, width: int, height: int) -> float:
    if coded_bytes < 0 or width < 1 or height < 1:
        raise SignalsError(SignalsStatus.INVALID, "coded_bytes >= 0 and positive size required")
    return 8.0 * coded_bytes / (width * height)


def bits_per_sample(coded_bytes: int, n_samples: int) -> float:
    if coded_bytes < 0 or n_samples < 1:
        raise SignalsError(SignalsStatus.INVALID, "coded_bytes >= 0 and n_samples >= 1 required")
    return 8.0 * coded_bytes / n_samples
