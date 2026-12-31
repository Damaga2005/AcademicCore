"""Spectrum calculation and analysis: DTFT, DFT, FFT, and Peak Detection (SS-12).

Implements:
- Vectorized DTFT `sv_trf(x, F, n)` (from prof. Sisco Vallverdú)
- Fast DFT/FFT with zero-padding and multiple frequency axes (k, F, f)
- Orthogonal DFT matrix F
- Local peak detection with positive/negative image pairing
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Optional, Tuple, Union

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.conv import F_to_f, mag_to_db
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.windows import WindowKind, get_window_samples
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed



@fail_closed
def sv_trf(
    x: List[Union[float, complex]],
    F_grid: List[float],
    n_indices: Optional[List[int | float]] = None,
) -> List[complex]:
    """Vectorized Discrete-Time Fourier Transform (DTFT) evaluation.

    Corresponds to Sisco Vallverdú's canonical MATLAB function:
    X(F_k) = sum_{m=1}^{Lx} x[m] * e^{-j*2*pi*n[m]*F_k}.
    """
    require_finite("sv_trf", locals())
    Lx = len(x)
    if Lx == 0:
        return []
    if n_indices is None:
        n_indices = list(range(Lx))
    if len(n_indices) != Lx:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "n and x must have equal length")

    if backend.has_numpy:
        import numpy as np  # type: ignore
        F_arr = np.asarray(F_grid, dtype=float)
        n_arr = np.asarray(n_indices, dtype=float)
        x_arr = np.asarray(x, dtype=complex)
        phase_mat = -2.0 * math.pi * np.outer(F_arr, n_arr)
        kernel = np.exp(1j * phase_mat)
        res = kernel @ x_arr
        return [complex(z) for z in res.tolist()]

    out: List[complex] = []
    two_pi = 2.0 * math.pi
    for F in F_grid:
        acc = 0.0 + 0.0j
        for m in range(Lx):
            phase = -two_pi * n_indices[m] * F
            acc += x[m] * cmath.exp(complex(0.0, phase))
        out.append(acc)
    return out


@engine_entry
def dft_matrix(N: int) -> List[List[complex]]:
    """Generate the N x N orthogonal DFT matrix F."""
    if N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "N must be positive")
    two_pi_over_N = 2.0 * math.pi / N
    mat: List[List[complex]] = []
    for k in range(N):
        row = [cmath.exp(complex(0.0, -two_pi_over_N * k * n)) for n in range(N)]
        mat.append(row)
    return mat


@dataclass(frozen=True)
class SpectrumResult:
    """Complete spectrum representation with synchronized axes."""

    N: int
    fm: Optional[float]
    k_bins: List[int]
    F_frequencies: List[float]
    f_hz: Optional[List[float]]
    values: List[complex]
    magnitudes: List[float]
    magnitudes_db: List[float]
    phases: List[float]
    unwrapped_phases: List[float]

    def bin_of_hz(self, f_hz: float) -> int:
        """Index (0..N-1) of the DFT bin nearest to f_hz: k = round(f*N/fm) mod N.

        Needs the sampling frequency (the signal's ``fm``); raises otherwise.
        """
        if self.fm is None or not self.fm > 0:
            raise SignalsError(SignalsStatus.INVALID, "bin_of_hz needs a spectrum of a signal with fm")
        f = float(f_hz)
        if not math.isfinite(f):
            raise SignalsError(SignalsStatus.INVALID, "f_hz must be finite")
        return int(math.floor(f * self.N / self.fm + 0.5)) % self.N

    def magnitude_at_hz(self, f_hz: float) -> float:
        """|X[k]| at the bin nearest to f_hz (see ``bin_of_hz``)."""
        k = self.bin_of_hz(f_hz)
        return self.magnitudes[self.k_bins.index(k)]

    def positive_frequency_peak(self) -> Tuple[int, float]:
        """(k, |X[k]|) of the largest magnitude over 0 <= k <= N/2 (non-negative
        frequencies; for a real signal the other half is its mirror). Ties go to the
        lowest k."""
        best_k, best = None, -1.0
        for k, m in zip(self.k_bins, self.magnitudes):
            if 0 <= k <= self.N // 2 and (best_k is None or m > best * (1.0 + 1e-12) + 1e-15):
                best_k, best = k, m
        if best_k is None:
            raise SignalsError(SignalsStatus.NOT_FOUND, "empty spectrum")
        return best_k, best

    def find_peaks(
        self, threshold_fraction: float = 0.05, min_distance: int = 1
    ) -> List[Tuple[int, float]]:
        """Find local maxima above threshold_fraction of peak magnitude.

        Returns list of (k, magnitude) sorted by magnitude descending.
        """
        require_finite("find_peaks", locals())
        max_mag = max(self.magnitudes) if self.magnitudes else 0.0
        thresh = max_mag * threshold_fraction
        peaks: List[Tuple[int, float]] = []

        m = self.magnitudes
        num = len(m)
        for i in range(num):
            left = m[(i - 1) % num]
            right = m[(i + 1) % num]
            val = m[i]
            if val >= thresh and val >= left and val >= right:
                # Local peak found
                peaks.append((self.k_bins[i], val))

        # Filter by min_distance
        peaks.sort(key=lambda item: item[1], reverse=True)
        filtered: List[Tuple[int, float]] = []
        for k, mag in peaks:
            if not any(abs(k - fk) < min_distance for fk, _ in filtered):
                filtered.append((k, mag))

        return filtered


@engine_entry
def compute_spectrum(
    signal: Signal,
    N: Optional[int] = None,
    window: Optional[Union[WindowKind, str]] = None,
    zero_padding: int = 1,
    shift_zero_to_center: bool = False,
) -> SpectrumResult:
    """Compute DFT/FFT spectrum of a Signal with optional windowing, zero-padding, and centering."""
    Lx = signal.axis.count
    if Lx == 0:
        raise SignalsError(SignalsStatus.EMPTY, "Cannot compute spectrum of an empty signal")

    # Apply window if requested
    if window is not None:
        win_kind = WindowKind(window) if isinstance(window, str) else window
        w = get_window_samples(win_kind, Lx)
        sig_vals = [signal.values[i] * w[i] for i in range(Lx)]
    else:
        sig_vals = list(signal.values)

    zp = max(1, zero_padding)
    if N is not None:
        dft_N = N
        if zp > 1:
            dft_N = max(dft_N, Lx * zp)
    else:
        dft_N = Lx * zp

    if dft_N < Lx:
        raise SignalsError(
            SignalsStatus.INVALID,
            f"DFT size N ({dft_N}) cannot be smaller than signal length ({Lx}) without data truncation",
        )

    # Pad with zeros if dft_N > Lx and compute FFT
    if backend.has_numpy:
        import numpy as np  # type: ignore

        x_arr = np.asarray(sig_vals)
        fft_arr = np.fft.fft(x_arr, n=dft_N)
        if shift_zero_to_center:
            fft_arr = np.fft.fftshift(fft_arr)
            k_bins = list(range(-dft_N // 2, dft_N // 2)) if dft_N % 2 == 0 else list(range(-(dft_N - 1) // 2, (dft_N - 1) // 2 + 1))
        else:
            k_bins = list(range(dft_N))
        inv_N = 1.0 / float(dft_N)
        F_freqs = [k * inv_N for k in k_bins]
        if signal.fm is not None:
            fm_f = float(signal.fm)
            if not math.isfinite(fm_f) or fm_f <= 0.0:
                raise SignalsError(SignalsStatus.INVALID, "fm must be finite and positive")
            f_hz = [F * fm_f for F in F_freqs]
        else:
            f_hz = None

        mags_arr = np.abs(fft_arr)
        max_m = float(mags_arr.max()) if mags_arr.size else 1.0
        href = max_m if max_m > 0.0 else 1.0
        with np.errstate(divide="ignore"):
            mags_db_arr = np.where(mags_arr > 0.0, 20.0 * np.log10(mags_arr / href), -np.inf)
        phases_arr = np.angle(fft_arr)
        unwrapped_arr = np.unwrap(phases_arr)

        fft_vals = fft_arr.tolist()
        mags = mags_arr.tolist()
        mags_db = mags_db_arr.tolist()
        phases = phases_arr.tolist()
        unwrapped = unwrapped_arr.tolist()
    else:
        padded_vals = sig_vals + [0.0] * (dft_N - Lx)
        fft_vals = backend.fft(padded_vals, n=dft_N)

        if shift_zero_to_center:
            fft_vals = backend.fftshift(fft_vals)
            if dft_N % 2 == 0:
                k_bins = list(range(-dft_N // 2, dft_N // 2))
            else:
                k_bins = list(range(-(dft_N - 1) // 2, (dft_N - 1) // 2 + 1))
            F_freqs = [k / float(dft_N) for k in k_bins]
        else:
            k_bins = list(range(dft_N))
            F_freqs = [k / float(dft_N) for k in k_bins]

        f_hz = [F_to_f(F, signal.fm) for F in F_freqs] if signal.fm is not None else None

        mags = [abs(v) for v in fft_vals]
        max_m = max(mags) if mags else 1.0
        href = max_m if max_m > 0 else 1.0
        log10 = math.log10
        mags_db = [20.0 * log10(m / href) if m > 0.0 else -float("inf") for m in mags]

        phases = backend.angle(fft_vals)
        unwrapped = backend.unwrap(phases)

    return SpectrumResult(
        N=dft_N,
        fm=signal.fm,
        k_bins=k_bins,
        F_frequencies=F_freqs,
        f_hz=f_hz,
        values=fft_vals,
        magnitudes=mags,
        magnitudes_db=mags_db,
        phases=phases,
        unwrapped_phases=unwrapped,
    )



# Alias con nombre descriptivo (sv_trf es el nombre del curso de S. Vallverdu).
dtft_evaluate = sv_trf


def energy_bandwidth_hz(signal: Signal, fraction: float, n_fft: Optional[int] = None) -> float:
    """Smallest B (Hz) such that ``fraction`` of the energy lies in |f| <= B.

    For an analog-model signal sampled with step dt the spectrum is read from a
    zero-padded DFT (resolution 1/(n_fft*dt)); the answer is the |f| of the bin
    where the cumulative two-sided energy first reaches the fraction, so it is
    quantized to that resolution, and energy beyond fs/2 (aliasing) or outside
    the record is not seen. Added 2026-12-19 (Rule 11 audit).
    """
    from academic_core.domain.signals.model import SignalKind

    if signal.kind != SignalKind.ANALOG_MODEL:
        raise SignalsError(SignalsStatus.INVALID, "energy_bandwidth_hz needs an analog-model signal (step = dt)")
    fr = float(fraction)
    if not (0.0 < fr < 1.0):
        raise SignalsError(SignalsStatus.INVALID, "fraction must lie in (0, 1)")
    L = len(signal.values)
    N = int(n_fft) if n_fft is not None else 1 << max(1, (8 * L - 1).bit_length())
    if N < L:
        raise SignalsError(SignalsStatus.INVALID, "n_fft must be >= the signal length")
    X = backend.fft(list(signal.values) + [0.0] * (N - L), n=N)
    e = [abs(v) ** 2 for v in X]
    tot = sum(e)
    if tot == 0.0:
        raise SignalsError(SignalsStatus.INVALID, "zero-energy signal")
    df = 1.0 / (N * signal.axis.step)
    acc = e[0]
    if acc >= fr * tot:
        return 0.0
    for k in range(1, N // 2 + 1):
        acc += e[k] + (e[N - k] if N - k != k else 0.0)
        if acc >= fr * tot:
            return k * df
    return (N // 2) * df



@engine_entry
def dfs_synthesis(coeffs, periods: int = 1) -> Signal:
    """x[n] = sum_k c_k exp(j 2 pi k n / N0), N0 = len(coeffs), over ``periods`` periods.

    Synthesis from the discrete Fourier series coefficients of the statement
    (added 2026-12-19 for rule 11). The result is real when every imaginary part
    is below 1e-12 times the largest |c_k|.
    """
    c = [complex(v) for v in coeffs]
    if not c:
        raise SignalsError(SignalsStatus.INVALID, "need at least one coefficient")
    if not all(math.isfinite(v.real) and math.isfinite(v.imag) for v in c):
        raise SignalsError(SignalsStatus.INVALID, "coefficients must be finite")
    if int(periods) != periods or periods <= 0:
        raise SignalsError(SignalsStatus.INVALID, "periods must be a positive integer")
    N0 = len(c)
    one = [sum(ck * cmath.exp(2j * math.pi * k * n / N0) for k, ck in enumerate(c)) for n in range(N0)]
    vals = one * int(periods)
    tol = 1e-12 * max(1.0, max(abs(v) for v in c))
    out = tuple(v.real for v in vals) if all(abs(v.imag) <= tol for v in vals) else tuple(vals)
    return Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=len(out), unit="samples"),
                  values=out, name="DFS synthesis")


@dataclass(frozen=True)
class AmplitudeSpectrumDBFS:
    """Single-sided amplitude spectrum in dBFS of an audio buffer."""

    freqs_hz: List[float]
    mags_db: List[float]
    peak_hz: float
    nonfinite_count: int


@fail_closed
def single_sided_amplitude_dbfs(samples, sample_rate: float, window: WindowKind = WindowKind.HANN,
                                max_len: int = 1024, floor_amplitude: float = 1e-6) -> AmplitudeSpectrumDBFS:
    """Single-sided amplitude spectrum in dBFS of the first ``max_len`` samples.

    DFT by :func:`compute_spectrum` with ``window``, corrected for the window's
    coherent gain: A_k = 2|X[k]| / sum(w) (k = 0 and, for even N, k = N/2:
    |X[k]| / sum(w)), so a full-scale on-bin sine reads 0 dBFS. Non-finite
    samples are replaced by 0 and counted. Frequencies f_k = k·fs/N.
    (2026-12-19, SIG-GAP-03: moved from ui/audio_spectrum_plots.py.)
    """
    fs = float(sample_rate)
    if not math.isfinite(fs) or fs <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "sample_rate must be finite and > 0")
    if not math.isfinite(floor_amplitude) or floor_amplitude <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "floor_amplitude must be finite and > 0")
    n = min(len(samples), int(max_len))
    if n < 2:
        raise SignalsError(SignalsStatus.INVALID, "need at least 2 samples")

    def ok(v) -> bool:
        try:
            return math.isfinite(float(v))
        except (TypeError, ValueError):
            return False

    head = list(samples[:n])
    x = [float(v) if ok(v) else 0.0 for v in head]
    bad = sum(1 for v in head if not ok(v))
    sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0 / fs, count=n, unit="s"),
                 values=tuple(x), fm=fs)
    spec = compute_spectrum(sig, window=window)
    gain = sum(get_window_samples(window, n)) or 1.0
    half = n // 2
    freqs: List[float] = []
    mags: List[float] = []
    best_db, best_f = -math.inf, 0.0
    for k in range(half + 1):
        edge = k == 0 or (n % 2 == 0 and k == half)
        amp = spec.magnitudes[k] / gain * (1.0 if edge else 2.0)
        db = 20.0 * math.log10(max(floor_amplitude, amp))
        f = k * fs / n
        freqs.append(f)
        mags.append(db)
        if db > best_db:
            best_db, best_f = db, f
    return AmplitudeSpectrumDBFS(freqs, mags, best_f, bad)
