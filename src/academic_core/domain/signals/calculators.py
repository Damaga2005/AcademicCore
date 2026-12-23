# SPDX-License-Identifier: MIT
"""Signals and Systems Interactive Calculators (SIGNALS_LAB §20, C1 to C25).

Provides closed-form, deterministic mathematical calculators for:
- C4: Decibel conversions (Amplitude vs Power, "100 veces inferior" warning).
- C5: Spectral resolution, main lobe width, and minimum tone separation.
- C10: Filter tolerance conversion (alpha_p, alpha_a <-> delta_p, delta_a).
- C12: Estimated FIR filter lengths (Kaiser and Herrmann formulas).
- C14: Echo, reverberation, and inverse canceler stability.
- C15: D/A sinc and sinc^2 aperture roll-off and compensation equalizer gain.
- C23: Effective continuous impulse response duration t_eff = tau * ln(1/eps).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from academic_core.domain.signals.conv import sinc
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.sampling import ReconstructorKind
from academic_core.domain.signals.windows import WindowKind, analyze_window
from academic_core.domain.signals.errors import require_member
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed


@dataclass(frozen=True)
class DecibelReport:
    """Decibel and linear ratio calculation report."""

    value_linear: float
    db_amplitude: float  # 20 * log10(ratio)
    db_power: float      # 10 * log10(ratio)
    interpretation_amplitude: str
    interpretation_power: str


def db_calculator(ratio: float) -> DecibelReport:
    """Convert linear ratio to amplitude and power decibels.

    Avoids common exam pitfall: '100 times smaller' is -40 dB in amplitude, but -20 dB in power.
    """
    require_finite("db_calculator", locals())
    if ratio <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "Ratio must be positive for decibel computation")
    db_amp = 20.0 * math.log10(ratio)
    db_pow = 10.0 * math.log10(ratio)
    return DecibelReport(
        value_linear=ratio,
        db_amplitude=db_amp,
        db_power=db_pow,
        interpretation_amplitude=f"{db_amp:.2f} dB (amplitud, escala 20*log10)",
        interpretation_power=f"{db_pow:.2f} dB (potencia, escala 10*log10)",
    )


@fail_closed
def db_to_ratio(db_val: float, is_amplitude: bool = True) -> float:
    """Convert decibels back to linear ratio."""
    require_finite("db_to_ratio", locals())
    factor = 20.0 if is_amplitude else 10.0
    return 10.0 ** (db_val / factor)


@dataclass(frozen=True)
class SpectralResolutionInfo:
    """Spectral resolution metrics for given window length and sampling rate."""

    L: int
    fm_hz: float
    window_kind: WindowKind
    null_to_null_width_hz: float
    min_tone_separation_hz: float
    df_bin_hz: float  # fm / L
    equivalent_noise_bandwidth_hz: float


@fail_closed
def spectral_resolution_calculator(
    L: int,
    fm_hz: float,
    window_kind: WindowKind = WindowKind.HAMMING,
) -> SpectralResolutionInfo:
    """Calculate spectral resolution and minimum separable tone distance."""
    require_finite("spectral_resolution_calculator", locals())
    if L <= 0 or fm_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "L and fm must be positive")
    spec = analyze_window(kind=window_kind, L=L, symmetric=True)
    df_bin = fm_hz / float(L)
    main_lobe_hz = 2.0 * spec.null_F_factor * df_bin
    enbw_hz = spec.enbw * df_bin

    return SpectralResolutionInfo(
        L=L,
        fm_hz=fm_hz,
        window_kind=window_kind,
        null_to_null_width_hz=main_lobe_hz,
        min_tone_separation_hz=main_lobe_hz,
        df_bin_hz=df_bin,
        equivalent_noise_bandwidth_hz=enbw_hz,
    )


@dataclass(frozen=True)
class FilterTolerances:
    """Filter specification tolerances in dB and linear ripple."""

    alpha_p_db: float
    alpha_a_db: float
    delta_p: float
    delta_a: float
    H_max: float


@fail_closed
def alpha_to_delta(alpha_p_db: float, alpha_a_db: float) -> FilterTolerances:
    """Convert passband ripple alpha_p and stopband attenuation alpha_a (in dB) to delta_p, delta_a.

    delta_p = (10^(alpha_p / 20) - 1) / (10^(alpha_p / 20) + 1).
    delta_a = (1 + delta_p) * 10^(-alpha_a / 20).
    H_max = 1 + delta_p.
    """
    require_finite("alpha_to_delta", locals())
    if alpha_p_db <= 0 or alpha_a_db <= 0:
        raise SignalsError(SignalsStatus.INVALID, "alpha_p and alpha_a must be positive in dB")
    ten_p = 10.0 ** (alpha_p_db / 20.0)
    delta_p = (ten_p - 1.0) / (ten_p + 1.0)
    delta_a = (1.0 + delta_p) * (10.0 ** (-alpha_a_db / 20.0))
    return FilterTolerances(
        alpha_p_db=alpha_p_db,
        alpha_a_db=alpha_a_db,
        delta_p=delta_p,
        delta_a=delta_a,
        H_max=1.0 + delta_p,
    )


def delta_to_alpha(delta_p: float, delta_a: float) -> FilterTolerances:
    """Convert delta_p and delta_a to alpha_p (dB) and alpha_a (dB)."""
    require_finite("delta_to_alpha", locals())
    if not (0.0 < delta_p < 1.0) or delta_a <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "delta_p must be in (0, 1) and delta_a > 0")
    alpha_p = 20.0 * math.log10((1.0 + delta_p) / (1.0 - delta_p))
    alpha_a = 20.0 * math.log10((1.0 + delta_p) / delta_a)
    return FilterTolerances(
        alpha_p_db=alpha_p,
        alpha_a_db=alpha_a,
        delta_p=delta_p,
        delta_a=delta_a,
        H_max=1.0 + delta_p,
    )


@dataclass(frozen=True)
class DACorrectionInfo:
    """D/A reconstructor roll-off and equalizer compensation."""

    f_hz: float
    fm_hz: float
    reconstructor: ReconstructorKind
    sinc_roll_off: float
    roll_off_db: float
    required_equalizer_gain_db: float


@fail_closed
def da_reconstruction_compensation(
    f_hz: float,
    fm_hz: float,
    reconstructor: ReconstructorKind = ReconstructorKind.ZERO_ORDER_HOLD,
) -> DACorrectionInfo:
    """Calculate aperture roll-off at frequency f and required equalizer gain in dB.

    - For ZERO_ORDER_HOLD: H_ZOH(f) = sinc(f / fm).
    - For LINEAR_TRIANGULAR: H_tri(f) = sinc^2(f / fm).
    """
    require_finite("da_reconstruction_compensation", locals())
    require_member(reconstructor, ReconstructorKind, "reconstructor")
    if fm_hz <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "fm must be positive")
    F = f_hz / fm_hz
    sinc_val = sinc(F)

    if reconstructor == ReconstructorKind.ZERO_ORDER_HOLD:
        h_mag = abs(sinc_val)
    elif reconstructor == ReconstructorKind.LINEAR_TRIANGULAR:
        h_mag = sinc_val ** 2
    else:
        h_mag = 1.0  # Ideal sinc reconstructor has flat response

    h_mag = max(1e-12, h_mag)
    roll_off_db = 20.0 * math.log10(h_mag)
    eq_gain_db = -roll_off_db

    return DACorrectionInfo(
        f_hz=f_hz,
        fm_hz=fm_hz,
        reconstructor=reconstructor,
        sinc_roll_off=h_mag,
        roll_off_db=roll_off_db,
        required_equalizer_gain_db=eq_gain_db,
    )


def effective_impulse_duration(
    tau_seconds: float,
    attenuation_ratio: float = 100.0,
) -> float:
    """Compute effective duration t_eff for continuous first-order impulse response h(t) = exp(-t / tau).

    h(t_eff) / h(0) = 1 / attenuation_ratio  ==>  t_eff = tau * ln(attenuation_ratio).
    Example: For attenuation_ratio = 100 (40 dB attenuation), t_eff = tau * ln(100) = 4.605 * tau.
    """
    require_finite("effective_impulse_duration", locals())
    if tau_seconds <= 0.0 or attenuation_ratio <= 1.0:
        raise SignalsError(SignalsStatus.INVALID, "tau must be > 0 and attenuation_ratio > 1")
    return tau_seconds * math.log(attenuation_ratio)
