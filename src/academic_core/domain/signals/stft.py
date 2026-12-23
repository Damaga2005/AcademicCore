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

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.windows import WindowKind, get_window_samples
from .errors import engine_entry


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

    if backend.has_numpy and not any(isinstance(v, complex) for v in vals):
        import numpy as np  # type: ignore

        n_frames = (n_samples - window_length) // hop_size + 1
        arr = np.asarray(vals, dtype=float)
        w_arr = np.asarray(w, dtype=float)
        idx = np.arange(n_frames)[:, None] * hop_size + np.arange(window_length)[None, :]
        frames = arr[idx] * w_arr
        spec_mat = np.fft.rfft(frames, n=n_fft, axis=1)
        stft_rows = spec_mat.tolist()
        time_points = [signal.axis.origin + (m * hop_size + window_length / 2.0) * dt for m in range(n_frames)]
    else:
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


@dataclass(frozen=True)
class COLAReport:
    """Condicion COLA/NOLA de la ventana y el salto (regimen permanente).

    ``min_sum``/``max_sum`` son los extremos de la suma de solape de w^2
    (analisis y sintesis con la misma ventana). COLA estricta: suma
    constante > 0. Con suma variable pero > 0 hay reconstruccion por
    division WOLA (NOLA); los puntos con suma ~ 0 son irrecuperables.
    """

    window_kind: WindowKind
    window_length: int
    hop_size: int
    min_sum: float
    max_sum: float
    is_constant: bool


@engine_entry
def cola_report(window_kind: WindowKind, window_length: int, hop_size: int) -> COLAReport:
    """Suma de solape w^2 en regimen permanente para (ventana, salto)."""
    if window_length <= 0 or hop_size <= 0:
        raise SignalsError(SignalsStatus.INVALID, "window_length y hop_size deben ser >= 1")
    w = get_window_samples(kind=window_kind, L=window_length, symmetric=True)
    n_frames = 64
    total = (n_frames - 1) * hop_size + window_length
    sums = [0.0] * total
    for m in range(n_frames):
        base = m * hop_size
        for i, wi in enumerate(w):
            sums[base + i] += wi * wi
    interior = sums[window_length: total - window_length] or sums
    lo = min(interior) if interior else 0.0
    hi = max(interior) if interior else 0.0
    is_constant = hi > 0.0 and (hi - lo) <= 1e-9 * max(1.0, hi)
    return COLAReport(window_kind=window_kind, window_length=window_length, hop_size=hop_size, min_sum=lo, max_sum=hi, is_constant=is_constant)


@dataclass(frozen=True)
class ISTFTResult:
    """Reconstruccion ISTFT por suma ponderada de solape (WOLA)."""

    signal: Signal
    hop_size: int
    window_length: int
    n_fft: int
    uncovered_samples: int
    denominator: Tuple[float, ...]  # suma w^2 por muestra reconstruida


def compute_istft(stft: STFTResult, window_kind: WindowKind = WindowKind.HANN, signal_length: Optional[int] = None) -> ISTFTResult:
    """Invierte ``compute_stft`` (espectro unilateral, senal real).

    Reconstruye el espectro completo por simetria hermitica, aplica IFFT a
    cada trama, re-ventana y suma dividiendo por la suma de w^2 en cada
    muestra. Donde esa suma es cero la salida es 0 y queda en
    ``uncovered_samples``. El eje de salida empieza en la muestra 0 (las
    tramas de ``compute_stft`` empiezan en la muestra 0, sin padding).
    """
    if not stft.stft_matrix:
        raise SignalsError(SignalsStatus.INVALID, "STFT vacia: no hay tramas que invertir")
    n_fft = stft.n_fft
    num_bins = len(stft.stft_matrix[0])
    if num_bins != n_fft // 2 + 1:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "bins unilaterales no coinciden con n_fft/2+1")
    L = stft.window_length
    w = get_window_samples(kind=window_kind, L=L, symmetric=True)
    length = signal_length if signal_length is not None else (len(stft.stft_matrix) - 1) * stft.hop_size + L
    if length <= 0:
        raise SignalsError(SignalsStatus.INVALID, "signal_length debe ser positivo")
    numerator = [0.0] * length
    denominator = [0.0] * length
    for m, row in enumerate(stft.stft_matrix):
        full: List[complex] = [0.0j] * n_fft
        for k in range(num_bins):
            full[k] = complex(row[k])
        for k in range(num_bins, n_fft):
            full[k] = complex(row[n_fft - k]).conjugate()
        frame = backend.ifft(full, n=n_fft)
        base = m * stft.hop_size
        for i in range(L):
            pos = base + i
            if pos >= length:
                break
            wi = w[i]
            numerator[pos] += frame[i].real * wi
            denominator[pos] += wi * wi
    values = tuple((numerator[i] / denominator[i]) if denominator[i] > 1e-12 else 0.0 for i in range(length))
    uncovered = sum(1 for d in denominator if d <= 1e-12)
    step = 1.0 / stft.fm_hz if stft.fm_hz > 0 else 1.0
    sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=step, count=length, unit='samples'), values=values, fm=stft.fm_hz, name='istft')
    return ISTFTResult(signal=sig, hop_size=stft.hop_size, window_length=L, n_fft=n_fft, uncovered_samples=uncovered, denominator=tuple(denominator))


@dataclass(frozen=True)
class STFTReconstructionReport:
    """Ida y vuelta STFT -> ISTFT con error sobre las muestras cubiertas."""

    result: ISTFTResult
    max_abs_error: float
    rms_error: float
    covered_samples: int
    cola: COLAReport


@engine_entry
def stft_roundtrip(signal: Signal, window_length: int = 64, hop_size: int = 16, window_kind: WindowKind = WindowKind.HANN) -> STFTReconstructionReport:
    """``compute_stft`` + ``compute_istft`` y error frente a la señal original."""
    stft_res = compute_stft(signal=signal, window_length=window_length, hop_size=hop_size, window_kind=window_kind)
    istft_res = compute_istft(stft_res, window_kind=window_kind)
    errs = []
    for i, d in enumerate(istft_res.denominator):
        if d > 1e-12 and i < len(signal.values):
            errs.append(abs(float(istft_res.signal.values[i]) - float(signal.values[i])))
    max_err = max(errs) if errs else 0.0
    rms_err = math.sqrt(sum(e * e for e in errs) / len(errs)) if errs else 0.0
    return STFTReconstructionReport(result=istft_res, max_abs_error=max_err, rms_error=rms_err, covered_samples=len(errs), cola=cola_report(window_kind, window_length, hop_size))

