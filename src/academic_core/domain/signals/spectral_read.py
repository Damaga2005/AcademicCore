"""Inverse spectral reading algorithm for exam problems (SS-12, SS-13).

Deduces from DFT peaks, nulls and sidelobes:
1. Window family (Rectangular, Triangular, Hann, Hamming)
2. Window length L
3. Component frequencies (F and Hz) and amplitudes A_i
4. Fundamental frequency and average power
"""

from __future__ import annotations

from collections.abc import Sequence

import math
from dataclasses import dataclass
from fractions import Fraction
from functools import reduce
from typing import List, Optional, Tuple

from academic_core.domain.circuits.mathlab.senales_energia_correlacion import periodo_comun
from academic_core.domain.signals.conv import F_to_f
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.windows import WindowKind, get_window_samples
from academic_core.domain.signals.errors import require_member
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


@dataclass(frozen=True)
class ToneReading:
    """Estimated parameters of a single detected tone."""

    bin_k: int
    F: float
    f_hz: Optional[float]
    amplitude: float
    dft_magnitude: float


@dataclass(frozen=True)
class InverseReadingResult:
    """Complete deduction from spectral reading."""

    window_kind: WindowKind
    L: int
    tones: List[ToneReading]
    fundamental_F: Optional[float]
    fundamental_hz: Optional[float]
    average_power: float
    steps: List[str]
    L_interval: Tuple[int, int] = (0, 0)
    delta_k: Optional[int] = None


@fail_closed
def solve_inverse_spectrum(
    N: int,
    peaks: List[Tuple[int, float]],  # (k, magnitude)
    nulls: Optional[List[int]] = None,
    sidelobes: Optional[List[Tuple[int, float]]] = None,
    fm: Optional[float] = None,
    window_hint: Optional[WindowKind] = None,
    L_hint: Optional[int] = None,
    null_order: int = 1,
    triangular_length_offset: int = 1,
) -> InverseReadingResult:
    """Perform deterministic inverse reading from DFT peak and null measurements.

    ``null_order`` says which null the given ``nulls`` are, counted from the
    nearest peak (1 = first null; e.g. "the 5th zero falls at k=0" is
    ``null_order=5``): the per-null spacing is then Delta_k / null_order.

    ``triangular_length_offset`` fixes the length convention of the triangular
    window ``w[n] = p_M[n] * p_M[n] / M``: ``L = 2M + 1`` (default, counting the
    two zero end samples) or ``L = 2M - 1`` (only the nonzero samples, as
    statements that write "L = 2 L1 - 1" define it). The coherent gain is
    ``M`` in both conventions.
    """
    require_finite("solve_inverse_spectrum", locals())
    if window_hint is not None:
        require_member(window_hint, WindowKind, "window_hint")
    if triangular_length_offset not in (1, -1):
        raise SignalsError(SignalsStatus.INVALID, "triangular_length_offset must be +1 or -1")
    if int(null_order) != null_order or null_order < 1:
        raise SignalsError(SignalsStatus.INVALID, "null_order must be an integer >= 1")
    if N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "DFT size N must be positive")
    if not peaks:
        raise SignalsError(SignalsStatus.INVALID, "At least one peak reading (k, mag) is required")

    steps: List[str] = []
    steps.append(f"1. Tamaño de la DFT: N = {N}")

    # 1. Deduce Window Kind
    window_kind = window_hint or WindowKind.RECTANGULAR
    if sidelobes and peaks and window_hint is None:
        main_mag = max(p[1] for p in peaks)
        sec_mag = max(s[1] for s in sidelobes)
        if sec_mag > 0:
            ratio_db = 20.0 * math.log10(main_mag / sec_mag)
            steps.append(
                f"2. Cociente lóbulo principal / secundario: 20*log10({main_mag:.3f} / {sec_mag:.3f}) = {ratio_db:.2f} dB"
            )
            if ratio_db < 19.0:
                window_kind = WindowKind.RECTANGULAR
                steps.append("   -> Identificada ventana RECTANGULAR (nominal -13 dB)")
            elif ratio_db < 28.5:
                window_kind = WindowKind.TRIANGULAR
                steps.append("   -> Identificada ventana TRIANGULAR (nominal -26 dB)")
            elif ratio_db < 36.0:
                window_kind = WindowKind.HANN
                steps.append("   -> Identificada ventana de HANN (nominal -31.5 dB)")
            else:
                window_kind = WindowKind.HAMMING
                steps.append("   -> Identificada ventana HAMMING (nominal -43 dB)")
    else:
        steps.append(f"2. Ventana asumida o especificada: {window_kind.value}")

    # 2. Deduce Window Length L
    L = L_hint or N
    if nulls and L_hint is None and window_kind in (WindowKind.BLACKMAN, WindowKind.KAISER, WindowKind.FLATTOP):
        # Until 2026-12-23 these fell through and returned L = N without saying so.
        raise SignalsError(SignalsStatus.INVALID, f"reading L from a null is not supported for {window_kind.value}: give L_hint")
    if nulls and L_hint is None:
        # Find distance between first null and closest peak
        delta_k = min(abs(n - p[0]) for n in nulls for p in peaks) / float(null_order)
        if delta_k > 0:
            delta_F = delta_k / float(N)
            steps.append(
                f"3. Separación del pico al primer cero nulo: Delta_k = {delta_k} muestras -> Delta_F = {delta_k}/{N} = {delta_F:.5f}"
            )
            if window_kind == WindowKind.RECTANGULAR:
                L = int(round(float(N) / delta_k))
                steps.append(f"   Para rectangular, Delta_F = 1/L -> L = N / Delta_k = {L} muestras")
            elif window_kind == WindowKind.TRIANGULAR:
                M = float(N) / delta_k
                # In UPC triangular: w[n] = p_M * p_M / M, L = 2M + 1 (or 2M - 1)
                M_int = int(round(M))
                L = 2 * M_int + triangular_length_offset
                steps.append(
                    f"   Para triangular, Delta_F = 1/M -> M = {M_int} muestras -> "
                    f"L = 2*M {'+' if triangular_length_offset > 0 else '-'} 1 = {L} muestras"
                )
            elif window_kind in (WindowKind.HANN, WindowKind.HAMMING):
                L = int(round(2.0 * float(N) / delta_k))
                steps.append(f"   Para {window_kind.value}, Delta_F = 2/L -> L = 2*N / Delta_k = {L} muestras")
    # Intervalo de L permitido por la cuantizacion del bin (SS-14):
    # el cero leido esta a +-0.5 bin del verdadero.
    L_interval = (L, L)
    delta_k_used = None
    if nulls:
        delta_k_used = min(abs(n - p[0]) for n in nulls for p in peaks) / float(null_order)
        if delta_k_used and delta_k_used > 0:
            dk = float(delta_k_used)
            hb = 0.5 / float(null_order)
            if window_kind == WindowKind.RECTANGULAR:
                lo_f, hi_f = N / (dk + hb), (N / (dk - hb) if dk > hb else float(N))
            elif window_kind == WindowKind.TRIANGULAR:
                lo_f = 2 * (N / (dk + hb)) + triangular_length_offset
                hi_f = 2 * (N / (dk - hb) if dk > hb else float(N)) + triangular_length_offset
            elif window_kind in (WindowKind.HANN, WindowKind.HAMMING):
                lo_f, hi_f = 2.0 * N / (dk + hb), (2.0 * N / (dk - hb) if dk > hb else 2.0 * float(N))
            else:
                lo_f, hi_f = float(L), float(L)
            import math as _math
            L_interval = (max(1, int(_math.ceil(lo_f))), int(_math.floor(hi_f)))
            steps.append(f"   Intervalo de L por cuantizacion del bin (+-0.5): [{L_interval[0]}, {L_interval[1]}] (estimacion {L})")
    else:
        steps.append(f"3. Longitud de ventana L = {L}")

    # 3. Deduce Tone Frequencies and Amplitudes
    tones: List[ToneReading] = []
    # Coherent sum of window
    if window_kind == WindowKind.RECTANGULAR:
        sum_w = float(L)
    elif window_kind == WindowKind.TRIANGULAR:
        M = (L - triangular_length_offset) / 2.0
        sum_w = M if M > 0 else float(L)
    elif window_kind == WindowKind.HANN:
        sum_w = float(L) / 2.0
    elif window_kind == WindowKind.HAMMING:
        sum_w = 0.54 * float(L)
    elif window_kind == WindowKind.BLACKMAN:
        sum_w = 0.42 * float(L)
    elif window_kind == WindowKind.FLATTOP:
        sum_w = sum(get_window_samples(WindowKind.FLATTOP, int(L)))
    else:
        sum_w = float(L)

    steps.append("4. Extracción de frecuencias y amplitudes de cada tono:")
    for k_orig, mag in peaks:
        k_pos = k_orig if k_orig <= N // 2 else N - k_orig
        F = k_pos / float(N)
        f_hz = F_to_f(F, fm) if fm is not None else None
        # Peak magnitude: for AC (k > 0), mag = (A / 2) * sum(w) -> A = 2 * mag / sum(w)
        # for DC (k = 0) and Nyquist (k = N/2) the image falls on the same bin, so A = mag / sum(w)
        # (at Nyquist this is A*|cos(phase)|: the phase is not recoverable from the magnitude).
        if k_pos == 0 or 2 * k_pos == N:
            A = mag / sum_w
            calc_str = f"{mag:.3f} / {sum_w:.1f}"
        else:
            A = 2.0 * mag / sum_w
            calc_str = f"2 * {mag:.3f} / {sum_w:.1f}"
        tone = ToneReading(
            bin_k=k_pos,
            F=F,
            f_hz=f_hz,
            amplitude=A,
            dft_magnitude=mag,
        )
        tones.append(tone)
        if 2 * k_pos == N:
            steps.append("   (bin de Nyquist: A es A*|cos(fase)|; la fase no se deduce del módulo)")
        f_str = f", f = {f_hz:.2f} Hz" if f_hz is not None else ""
        steps.append(
            f"   - {'Componente continua DC' if k_pos == 0 else 'Pico'} en k = {k_pos}: F = {F:.4f}{f_str} -> Amplitud A = {calc_str} = {A:.4f}"
        )

    # 4. Fundamental Frequency (if harmonic set)
    fund_F = None
    fund_hz = None
    if len(tones) >= 2:
        ac_tones = [t for t in tones if t.bin_k > 0]
        if len(ac_tones) >= 2:
            periods = [Fraction(N, t.bin_k) for t in ac_tones]
            t0 = reduce(periodo_comun, periods)
            fund_F = float(1 / t0)
        elif len(ac_tones) == 1:
            fund_F = ac_tones[0].F
        else:
            fund_F = 0.0

        if fund_F is not None and fm is not None:
            fund_hz = fund_F * fm
            steps.append(f"5. Frecuencia fundamental deducida: F0 = {fund_F:.4f}, f0 = {fund_hz:.2f} Hz")
        elif fund_F is not None:
            steps.append(f"5. Frecuencia fundamental deducida: F0 = {fund_F:.4f}")

    # 5. Average Power: A_i^2 for DC (k=0), A_i^2 / 2 for AC (k > 0)
    total_power = sum(
        (t.amplitude ** 2) if t.bin_k == 0 or 2 * t.bin_k == N else ((t.amplitude ** 2) / 2.0)
        for t in tones
    )
    steps.append(f"6. Potencia media total: Px = sum(A_i^2/2 [AC] + A^2 [DC y Nyquist]) = {total_power:.4f} W")

    return InverseReadingResult(
        window_kind=window_kind,
        L=L,
        L_interval=L_interval,
        delta_k=delta_k_used,
        tones=tones,
        fundamental_F=fund_F,
        fundamental_hz=fund_hz,
        average_power=total_power,
        steps=steps,
    )


@dataclass(frozen=True)
class EchoInferenceResult:
    """Parámetros del sistema eco inferidos de lecturas DFT (SS-13).

    Sistema: y[n] = x[n] + a*x[n-L] (EchoFIR), |H(F)| = |1 + a e^{-j2πFL}|.
    De los picos de |Y| se lee el espaciado Δk (→ L = N/Δk, con intervalo
    por cuantización del bin) y de max/min el |a| = (r-1)/(r+1),
    r = mag_max/mag_min. El signo de a no es identificable solo con
    magnitudes: se devuelve |a|.
    """

    a_abs: float
    L_est: int
    L_interval: Tuple[int, int]
    delta_k: float
    fundamental_F: float
    mag_ratio: float


@fail_closed
def infer_echo_parameters(N: int, delta_k: float, mag_max: float, mag_min: float) -> EchoInferenceResult:
    """Infiere (a, L) del eco desde Δk entre picos y ratio max/min."""
    require_finite("infer_echo_parameters", locals())
    if N <= 0 or delta_k <= 0 or mag_max <= 0 or mag_min <= 0 or mag_max < mag_min:
        raise SignalsError(SignalsStatus.INVALID, "Lecturas DFT invalidas para inferir el eco")
    ratio = mag_max / mag_min
    a_abs = (ratio - 1.0) / (ratio + 1.0)
    L_est = int(round(N / delta_k))
    lo = int(math.ceil(N / (delta_k + 0.5)))
    hi = int(math.floor(N / (delta_k - 0.5))) if delta_k > 0.5 else N
    return EchoInferenceResult(
        a_abs=a_abs,
        L_est=L_est,
        L_interval=(max(1, lo), max(lo, hi)),
        delta_k=float(delta_k),
        fundamental_F=(1.0 / L_est if L_est else 0.0),
        mag_ratio=ratio,
    )


def infer_echo_from_dft_magnitudes(magnitudes: Sequence[float], N: int) -> EchoInferenceResult:
    """Infiere el eco desde la lista de magnitudes DFT |Y[k]| (k=0..N-1).

    Detecta picos locales (k>=1) sobre el 50% del máximo y estima Δk
    como (ultimo-primero)/(n_picos-1); mag_max/mag_min de la envolvente
    (|H|max=1+|a|, |H|min=|1-|a|| escalados por |X| constante solo si la
    entrada es impulsiva/plana: se asume esa lectura de examen).
    """
    mags = [float(m) for m in magnitudes]
    if len(mags) < 8 or N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Se necesitan magnitudes suficientes y N > 0")
    gmax = max(mags)
    if gmax <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Magnitudes nulas")
    peaks = [k for k in range(1, len(mags) - 1) if mags[k] >= mags[k - 1] and mags[k] >= mags[k + 1] and mags[k] > 0.5 * gmax]
    if len(peaks) < 2:
        raise SignalsError(SignalsStatus.INVALID, "No se detectan al menos 2 picos: no se puede leer el espaciado del eco")
    delta_k = (peaks[-1] - peaks[0]) / (len(peaks) - 1)
    mag_min = min(mags[1:])
    return infer_echo_parameters(N, delta_k, gmax, mag_min)

@engine_entry
def rect_window_length_from_line(peak_magnitude: float, line_coefficient: complex) -> int:
    """L of a rectangular window from one bin-aligned DFT line.

    A periodic signal with Fourier coefficient c at the line's frequency, windowed
    by L samples (rectangular) and with the line on a DFT bin, gives |X[k]| = L |c|
    (P_L(0) = L). So L = round(|X[k]| / |c|).
    """
    m = float(peak_magnitude)
    c = abs(complex(line_coefficient))
    if not (math.isfinite(m) and m > 0.0) or not (math.isfinite(c) and c > 0.0):
        raise SignalsError(SignalsStatus.INVALID, "peak magnitude and |c| must be finite and > 0")
    L = int(round(m / c))
    if L < 1:
        raise SignalsError(SignalsStatus.NOT_FOUND, "the reading gives no window sample")
    return L


def window_duration_s(L: int, fm_hz: float) -> float:
    """Duration spanned by L samples at fm: Tw = (L - 1) / fm (first to last sample)."""
    if int(L) != L or L < 1:
        raise SignalsError(SignalsStatus.INVALID, "L must be an integer >= 1")
    fm = float(fm_hz)
    if not (math.isfinite(fm) and fm > 0.0):
        raise SignalsError(SignalsStatus.INVALID, "fm must be finite and > 0")
    return (int(L) - 1) / fm
