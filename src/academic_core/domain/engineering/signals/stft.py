# SPDX-License-Identifier: MIT
"""Short-Time Fourier Transform (STFT) and Spectrograms (SIGNALS_LAB §14).

Implements:
- Sliding-window STFT matrix X[m, k] for time-frequency distribution.
- Spectrogram power density in dB: 10 * log10(|X[m, k]|^2).
- Time and frequency grid coordinate mappings for 2D UI heatmaps.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from academic_core.domain.engineering.signals.backend import backend
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.windows import WindowKind, get_window_samples


@dataclass(frozen=True)
class STFTResult:
    """Complex 2D Short-Time Fourier Transform result."""

    stft_matrix: List[List[complex]]  # [frame_m][freq_bin_k]
    time_points_sec: List[float]
    freqs_hz: List[float]
    window_length: int
    hop_size: int
    n_fft: int
    fm_hz: float


@dataclass(frozen=True)
class SpectrogramData:
    """Logarithmic magnitude / power density matrix for spectrogram visualization."""

    power_db_matrix: List[List[float]]  # [frame_m][freq_bin_k]
    time_points_sec: List[float]
    freqs_hz: List[float]
    max_power_db: float
    min_power_db: float
    window_length: int
    hop_size: int
    n_fft: int


def compute_stft(
    signal: Signal,
    window_length: int = 64,
    hop_size: int = 16,
    n_fft: Optional[int] = None,
    window_kind: WindowKind = WindowKind.HANN,
) -> STFTResult:
    """Compute Short-Time Fourier Transform using sliding window and FFT."""
    vals = list(signal.values)
    n_samples = len(vals)
    if n_samples < window_length:
        raise SignalsError(SignalsStatus.INVALID, f"Signal length {n_samples} is shorter than window {window_length}")
    if hop_size <= 0:
        raise SignalsError(SignalsStatus.INVALID, "hop_size must be >= 1")

    fm = signal.fm if signal.fm is not None else (1.0 / signal.axis.step if signal.axis.step > 0 else 1.0)

    # Next power of 2 for FFT
    if n_fft is None or n_fft < window_length:
        n_fft = 1 << (window_length - 1).bit_length()
        n_fft = max(n_fft, 32)

    w = get_window_samples(kind=window_kind, L=window_length, symmetric=True)

    stft_rows: List[List[complex]] = []
    time_points: List[float] = []

    num_bins = n_fft // 2 + 1  # One-sided spectrum
    freqs = [k * fm / float(n_fft) for k in range(num_bins)]

    start = 0
    dt = signal.axis.step

    while start + window_length <= n_samples:
        # Windowed chunk
        chunk = [vals[start + i] * w[i] for i in range(window_length)]
        # Zero pad to n_fft
        padded = chunk + [0.0] * (n_fft - window_length)
        # Compute FFT via backend
        spec = backend.fft(padded, n=n_fft)
        # Keep positive frequencies [0, fm/2]
        stft_rows.append(spec[:num_bins])
        # Center of window time point
        t_center = signal.axis.origin + (start + window_length / 2.0) * dt
        time_points.append(t_center)

        start += hop_size

    return STFTResult(
        stft_matrix=stft_rows,
        time_points_sec=time_points,
        freqs_hz=freqs,
        window_length=window_length,
        hop_size=hop_size,
        n_fft=n_fft,
        fm_hz=fm,
    )


def compute_spectrogram(
    signal: Signal,
    window_length: int = 64,
    hop_size: int = 16,
    n_fft: Optional[int] = None,
    window_kind: WindowKind = WindowKind.HANN,
) -> SpectrogramData:
    """Compute 2D power spectrogram in decibels (dB)."""
    stft_res = compute_stft(
        signal=signal,
        window_length=window_length,
        hop_size=hop_size,
        n_fft=n_fft,
        window_kind=window_kind,
    )

    db_matrix: List[List[float]] = []
    max_db = -1000.0
    min_db = 1000.0

    for row in stft_res.stft_matrix:
        db_row: List[float] = []
        for val in row:
            mag_sq = val.real * val.real + val.imag * val.imag
            p_db = 10.0 * math.log10(max(mag_sq, 1e-12))
            db_row.append(p_db)
            if p_db > max_db:
                max_db = p_db
            if p_db < min_db:
                min_db = p_db
        db_matrix.append(db_row)

    return SpectrogramData(
        power_db_matrix=db_matrix,
        time_points_sec=stft_res.time_points_sec,
        freqs_hz=stft_res.freqs_hz,
        max_power_db=max_db,
        min_power_db=min_db,
        window_length=window_length,
        hop_size=hop_size,
        n_fft=stft_res.n_fft,
    )
