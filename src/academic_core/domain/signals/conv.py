"""Canonical conversions and conventions for Signals and Systems.

Adheres strictly to UPC 230913 conventions:
- Ordinary frequency f in Hz
- Normalized discrete frequency F = f / fm (adimensional, periodic in 1)
- DFT bin index k = N * F
- Decibels explicitly declared as amplitude (20*log10) or power (10*log10)
- Convolution boundary tracking
"""

from __future__ import annotations

import math
from typing import Tuple

from academic_core.domain.circuits.mathlab.senales_base import sinc
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


__all__ = [
    "sinc",
    "f_to_F",
    "F_to_f",
    "F_to_k",
    "k_to_F",
    "k_to_f",
    "fold_frequency",
    "apparent_frequency",
    "mag_to_db",
    "db_to_mag",
    "power_to_db",
    "db_to_power",
    "linear_conv_bounds",
]


def f_to_F(f_hz: float, fm_hz: float) -> float:
    """Convert continuous frequency f (Hz) to normalized digital frequency F."""
    require_finite("f_to_F", locals())
    if fm_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Sampling frequency fm must be > 0")
    return float(f_hz) / float(fm_hz)


def F_to_f(F: float, fm_hz: float) -> float:
    """Convert normalized digital frequency F to physical frequency f (Hz)."""
    require_finite("F_to_f", locals())
    if fm_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Sampling frequency fm must be > 0")
    return float(F) * float(fm_hz)


def F_to_k(F: float, N: int) -> float:
    """Convert normalized frequency F to DFT bin index k."""
    require_finite("F_to_k", locals())
    if N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "DFT size N must be positive")
    return float(F) * float(N)


def k_to_F(k: float, N: int) -> float:
    """Convert DFT bin index k to normalized digital frequency F in [0, 1)."""
    if N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "DFT size N must be positive")
    return (float(k) % float(N)) / float(N)


def k_to_f(k: float, N: int, fm_hz: float) -> float:
    """Convert DFT bin index k to physical frequency in Hz."""
    require_finite("k_to_f", locals())
    return F_to_f(k_to_F(k, N), fm_hz)


def fold_frequency(F: float) -> float:
    """Fold normalized digital frequency F into baseband [0, 0.5]."""
    require_finite("fold_frequency", locals())
    F_rem = F % 1.0
    if F_rem < 0:
        F_rem += 1.0
    if F_rem > 0.5:
        return 1.0 - F_rem
    return F_rem


def apparent_frequency(f_hz: float, fm_hz: float) -> float:
    """Compute apparent physical frequency after sampling with fm."""
    require_finite("apparent_frequency", locals())
    F_fold = fold_frequency(f_to_F(f_hz, fm_hz))
    return F_to_f(F_fold, fm_hz)


def mag_to_db(mag: float, href: float = 1.0) -> float:
    """Convert magnitude to amplitude dB: 20 * log10(|H| / Href)."""
    require_finite("mag_to_db", locals())
    if href <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Reference Href must be > 0")
    if mag <= 0:
        return -float("inf")
    return 20.0 * math.log10(float(mag) / float(href))


@fail_closed
def db_to_mag(db: float, href: float = 1.0) -> float:
    """Convert amplitude dB to linear magnitude: Href * 10^(dB / 20)."""
    require_finite("db_to_mag", locals())
    if href <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Reference Href must be > 0")
    return float(href) * (10.0 ** (float(db) / 20.0))


def power_to_db(power: float, pref: float = 1.0) -> float:
    """Convert power to power dB: 10 * log10(P / Pref)."""
    require_finite("power_to_db", locals())
    if pref <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Reference Pref must be > 0")
    if power <= 0:
        return -float("inf")
    return 10.0 * math.log10(float(power) / float(pref))


@engine_entry
def db_to_power(db: float, pref: float = 1.0) -> float:
    """Convert power dB to linear power: Pref * 10^(dB / 10)."""
    if pref <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Reference Pref must be > 0")
    return float(pref) * (10.0 ** (float(db) / 10.0))


def linear_conv_bounds(
    n_x_ini: int, L_x: int, n_h_ini: int, L_h: int
) -> Tuple[int, int, int]:
    """Calculate support bounds for discrete linear convolution.

    Returns (n_y_ini, n_y_fin, L_y) where:
    n_y_ini = n_x_ini + n_h_ini
    L_y = L_x + L_h - 1
    n_y_fin = n_x_fin + n_h_fin = n_y_ini + L_y - 1
    """
    if L_x <= 0 or L_h <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Signal lengths must be >= 1")
    n_y_ini = int(n_x_ini) + int(n_h_ini)
    L_y = int(L_x) + int(L_h) - 1
    n_y_fin = n_y_ini + L_y - 1
    return n_y_ini, n_y_fin, L_y


def analog_conv_bounds(
    t_x_ini: float, T_x: float, t_h_ini: float, T_h: float
) -> Tuple[float, float, float]:
    """Calculate support bounds for continuous analog convolution.

    Returns (t_y_ini, t_y_fin, T_y) where:
    t_y_ini = t_x_ini + t_h_ini
    T_y = T_x + T_h
    t_y_fin = t_x_fin + t_h_fin
    """
    require_finite("analog_conv_bounds", locals())
    if T_x <= 0 or T_h <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Signal durations must be > 0")
    t_y_ini = float(t_x_ini) + float(t_h_ini)
    T_y = float(T_x) + float(T_h)
    t_y_fin = t_y_ini + T_y
    return t_y_ini, t_y_fin, T_y
