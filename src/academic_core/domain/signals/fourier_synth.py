# SPDX-License-Identifier: MIT
"""Interactive Fourier Series Synthesizer, Gibbs Phenomenon & Gabor Time-Frequency Engine (SIGNALS_LAB).

Provides:
- Additive Harmonic Synthesis: Arbitrary periodic signals up to K harmonics.
- Standard Waveform Presets with analytical Fourier series coefficients:
  * Square wave (odd harmonics, 1/k decay)
  * Sawtooth wave (all harmonics, 1/k decay)
  * Triangle wave (odd harmonics, 1/k^2 decay)
  * Half-wave and Full-wave rectified sines
- Rigorous Gibbs Phenomenon Analysis:
  * Wilbraham-Gibbs constant calculation: G = (1/pi) * int_0^pi (sin(t)/t) dt ~ 0.58948987
  * Theoretical peak overshoot = 8.949% above plateau (17.898% total step jump)
  * Exact peak location: t_peak = T0 / (2 * K)
  * Empirical overshoot measurement and error bounds
- Gibbs Mitigation & Harmonic Smoothing:
  * Lanczos sigma-approximation: sigma_k = sinc(k / K)
  * Fejér (Cesàro) arithmetic mean summation
  * Hamming / Hann harmonic windowing
- Psychoacoustic Audio Timbre Generation:
  * Synthesize audible wave audio for synthesized harmonic composite
  * Real-time audible comparison between raw Gibbs ringing and smoothed Lanczos timbre
- Gabor-Heisenberg Time-Frequency Uncertainty Engine:
  * Exact root-mean-square (RMS) time duration Delta_t and bandwidth Delta_f
  * Verification of the uncertainty relation: Delta_t * Delta_f >= 1 / (4 * pi)
  * Gaussian window optimality (Delta_t * Delta_f = 1 / (4 * pi))
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.conv import sinc
from academic_core.domain.signals.errors import SignalsError, SignalsStatus, require_member
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed, require_size


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Wilbraham-Gibbs constant G = (1/pi) * int_0^pi (sin(t)/t) dt
GIBBS_CONSTANT: float = 0.5894898722360936
# Overshoot above the flat top: (G - 0.5) = 0.08948987... (~8.949%)
GIBBS_OVERSHOOT_PERCENT: float = (GIBBS_CONSTANT - 0.5) * 100.0  # 8.948987%
# Total jump overshoot: (2*G - 1) * 100% = 17.89797%


class WaveformPreset(str, Enum):
    """Canonical periodic test waveforms for Fourier synthesis."""

    SQUARE = "square"
    SAWTOOTH = "sawtooth"
    TRIANGLE = "triangle"
    HALF_WAVE_RECTIFIED = "half_wave_rectified"
    FULL_WAVE_RECTIFIED = "full_wave_rectified"
    PULSE_TRAIN = "pulse_train"
    CUSTOM = "custom"


class SmoothingWindow(str, Enum):
    """Smoothing filters to attenuate or eliminate the Gibbs ripple."""

    NONE = "none"
    LANCZOS_SIGMA = "lanczos_sigma"
    FEJER_CESARO = "fejer_cesaro"
    HANN = "hann"
    HAMMING = "hamming"


@dataclass(frozen=True)
class HarmonicComponent:
    """Single harmonic term in Fourier series."""

    k: int  # harmonic index (1, 2, ...)
    freq_hz: float  # k * f0
    a_k: float  # cosine coefficient
    b_k: float  # sine coefficient
    magnitude: float  # sqrt(a_k^2 + b_k^2)
    phase_rad: float  # atan2(a_k, b_k)
    power: float  # (a_k^2 + b_k^2) / 2


@dataclass(frozen=True)
class GibbsAnalysisReport:
    """Detailed mathematical measurement of the Gibbs phenomenon."""

    num_harmonics_K: int
    t0_sec: float
    f0_hz: float
    theoretical_overshoot_pct: float
    theoretical_peak_time_sec: float
    measured_peak_value: float
    measured_overshoot_pct: float
    measured_peak_time_sec: float
    has_gibbs_ripple: bool
    smoothing_applied: SmoothingWindow
    attenuation_at_peak_pct: float
    # Reference levels the overshoot is measured against (SIG-GAP-01: the
    # Gibbs plot draws its theoretical bound at nominal_plateau +
    # theoretical_overshoot_pct/100 * step_jump, not at plateau * 1.0895).
    nominal_plateau: float = 1.0
    step_jump: float = 2.0
    has_discontinuity: bool = True

    @property
    def theoretical_bound_level(self) -> Optional[float]:
        """Level of the Wilbraham-Gibbs bound: plateau + pct/100 * jump.

        Added 2026-12-20 (SIG-GAP-03: the Gibbs plot computed this level by
        hand). ``None`` when the waveform has no discontinuity or a reference
        is not finite (no bound is drawn rather than a wrong one).
        """
        vals = (self.nominal_plateau, self.step_jump, self.theoretical_overshoot_pct)
        if not self.has_discontinuity or not all(math.isfinite(v) for v in vals):
            return None
        return self.nominal_plateau + self.theoretical_overshoot_pct / 100.0 * self.step_jump


# ---------------------------------------------------------------------------
# 1. Fourier Series Synthesizer Engine
# ---------------------------------------------------------------------------

class FourierSeriesSynthesizer:
    """Computes analytical harmonic coefficients, evaluates truncated series, and simulates Gibbs ringing."""

    @staticmethod
    def get_preset_harmonics(
        preset: WaveformPreset,
        f0: float = 440.0,
        max_harmonics_K: int = 15,
        amplitude: float = 1.0,
    ) -> Tuple[float, List[HarmonicComponent]]:
        """Calculate exact theoretical Fourier coefficients (a0, [Harmonics 1..K]) for standard waveforms."""
        require_finite("get_preset_harmonics", locals())
        require_member(preset, WaveformPreset, "preset")
        if isinstance(max_harmonics_K, bool) or not isinstance(max_harmonics_K, int) or not 1 <= max_harmonics_K <= 64:
            raise SignalsError(SignalsStatus.INVALID, f"max_harmonics_K debe ser un entero de 1 a 64 (recibido {max_harmonics_K!r})")
        k_max = max(1, min(64, int(max_harmonics_K)))
        harmonics: List[HarmonicComponent] = []
        a0 = 0.0

        if preset == WaveformPreset.SQUARE:
            # Odd harmonics: b_k = (4 * A) / (pi * k)
            a0 = 0.0
            for k in range(1, k_max + 1):
                if k % 2 == 1:
                    bk = (4.0 * amplitude) / (math.pi * k)
                else:
                    bk = 0.0
                ak = 0.0
                mag = abs(bk)
                harmonics.append(
                    HarmonicComponent(
                        k=k,
                        freq_hz=k * f0,
                        a_k=ak,
                        b_k=bk,
                        magnitude=mag,
                        phase_rad=0.0 if bk >= 0 else math.pi,
                        power=0.5 * mag * mag,
                    )
                )

        elif preset == WaveformPreset.SAWTOOTH:
            # All harmonics: b_k = (2 * A) / (pi * k) * (-1)^(k+1)
            a0 = 0.0
            for k in range(1, k_max + 1):
                sign = 1.0 if (k % 2 == 1) else -1.0
                bk = (2.0 * amplitude / (math.pi * k)) * sign
                ak = 0.0
                mag = abs(bk)
                harmonics.append(
                    HarmonicComponent(
                        k=k,
                        freq_hz=k * f0,
                        a_k=ak,
                        b_k=bk,
                        magnitude=mag,
                        phase_rad=0.0 if bk >= 0 else math.pi,
                        power=0.5 * mag * mag,
                    )
                )

        elif preset == WaveformPreset.TRIANGLE:
            # Odd harmonics: b_k = (8 * A) / (pi^2 * k^2) * (-1)^((k-1)/2)
            a0 = 0.0
            for k in range(1, k_max + 1):
                if k % 2 == 1:
                    m = (k - 1) // 2
                    sign = 1.0 if (m % 2 == 0) else -1.0
                    bk = (8.0 * amplitude / (math.pi * math.pi * k * k)) * sign
                else:
                    bk = 0.0
                ak = 0.0
                mag = abs(bk)
                harmonics.append(
                    HarmonicComponent(
                        k=k,
                        freq_hz=k * f0,
                        a_k=ak,
                        b_k=bk,
                        magnitude=mag,
                        phase_rad=0.0 if bk >= 0 else math.pi,
                        power=0.5 * mag * mag,
                    )
                )

        elif preset == WaveformPreset.HALF_WAVE_RECTIFIED:
            # a0 = A / pi, b1 = A / 2, a_k = (2*A) / (pi * (1 - k^2)) for even k
            a0 = amplitude / math.pi
            for k in range(1, k_max + 1):
                if k == 1:
                    ak = 0.0
                    bk = 0.5 * amplitude
                elif k % 2 == 0:
                    ak = (2.0 * amplitude) / (math.pi * (1.0 - k * k))
                    bk = 0.0
                else:
                    ak, bk = 0.0, 0.0
                mag = math.hypot(ak, bk)
                harmonics.append(
                    HarmonicComponent(
                        k=k,
                        freq_hz=k * f0,
                        a_k=ak,
                        b_k=bk,
                        magnitude=mag,
                        phase_rad=math.atan2(ak, bk) if mag > 1e-9 else 0.0,
                        power=0.5 * mag * mag,
                    )
                )

        elif preset == WaveformPreset.FULL_WAVE_RECTIFIED:
            # a0 = 2*A / pi, a_k = -4*A / (pi * (k^2 - 1)) for even k
            a0 = (2.0 * amplitude) / math.pi
            for k in range(1, k_max + 1):
                if k % 2 == 0:
                    ak = (-4.0 * amplitude) / (math.pi * (k * k - 1.0))
                else:
                    ak = 0.0
                bk = 0.0
                mag = abs(ak)
                harmonics.append(
                    HarmonicComponent(
                        k=k,
                        freq_hz=k * f0,
                        a_k=ak,
                        b_k=bk,
                        magnitude=mag,
                        phase_rad=0.0 if ak >= 0 else math.pi,
                        power=0.5 * mag * mag,
                    )
                )
        else:
            # Default pulse train / custom
            a0 = 0.5 * amplitude
            for k in range(1, k_max + 1):
                bk = (2.0 * amplitude / (math.pi * k)) if k % 2 == 1 else 0.0
                ak = 0.0
                mag = abs(bk)
                harmonics.append(
                    HarmonicComponent(
                        k=k,
                        freq_hz=k * f0,
                        a_k=ak,
                        b_k=bk,
                        magnitude=mag,
                        phase_rad=0.0,
                        power=0.5 * mag * mag,
                    )
                )

        return a0, harmonics

    @staticmethod
    def ideal_waveform(preset: WaveformPreset, f0: float, t_points: Sequence[float], amplitude: float = 1.0) -> List[float]:
        """Exact periodic waveform whose Fourier series ``get_preset_harmonics`` gives.

        With u = (t mod T0)/T0 in [0, 1):
        square  A*sgn(sin) ; sawtooth  rising ramp 2A*u on [0, 1/2), 2A*(u-1) on [1/2, 1)
        (sum of (2A/(pi k))(-1)^(k+1) sin) ; triangle (sine series) 4A*u, 2A-4A*u,
        4A*(u-1) ; half-wave max(0, A sin) ; full-wave |A sin| ; pulse train A on
        [0, 1/2), 0 after (also CUSTOM, which shares its coefficients).
        Added 2026-12-19 (SIG-GAP-03): the Fourier tab drew its own "ideal" curve
        and its sawtooth, triangle and rectified shapes disagreed with the series.
        """
        require_finite("ideal_waveform", locals())
        require_member(preset, WaveformPreset, "preset")
        f0 = float(f0)
        if not math.isfinite(f0) or f0 <= 0.0:
            raise ValueError("f0 must be finite and > 0")
        A = float(amplitude)
        out: List[float] = []
        for t in t_points:
            u = (float(t) * f0) % 1.0
            if preset == WaveformPreset.SQUARE:
                v = A if u < 0.5 else -A
            elif preset == WaveformPreset.SAWTOOTH:
                v = 2.0 * A * u if u < 0.5 else 2.0 * A * (u - 1.0)
            elif preset == WaveformPreset.TRIANGLE:
                if u < 0.25:
                    v = 4.0 * A * u
                elif u < 0.75:
                    v = 2.0 * A - 4.0 * A * u
                else:
                    v = 4.0 * A * (u - 1.0)
            elif preset == WaveformPreset.HALF_WAVE_RECTIFIED:
                v = max(0.0, A * math.sin(2.0 * math.pi * u))
            elif preset == WaveformPreset.FULL_WAVE_RECTIFIED:
                v = abs(A * math.sin(2.0 * math.pi * u))
            else:
                v = A if u < 0.5 else 0.0
            out.append(v)
        return out

    @staticmethod
    @fail_closed
    def period_grid(f0: float, n_periods: float = 2.0, num_points: int = 500) -> Tuple[float, List[float]]:
        """(T0, t) with T0 = 1/f0 and ``num_points + 1`` instants evenly covering
        [0, n_periods·T0] (2026-12-19, SIG-GAP-03: the Fourier tab built it)."""
        f0 = float(f0)
        if not math.isfinite(f0) or f0 <= 0.0 or not (n_periods > 0) or int(num_points) < 1:
            raise ValueError("f0 > 0, n_periods > 0 and num_points >= 1 required")
        t0 = 1.0 / f0
        n = int(num_points)
        require_size("period_grid", n)
        if not math.isfinite(n_periods * t0):
            raise ValueError("n_periods / f0 is not a finite time span")
        return t0, [i * (n_periods * t0) / float(n) for i in range(n + 1)]

    @staticmethod
    def partial_power(a0: float, harmonics: Sequence[HarmonicComponent]) -> float:
        """Parseval truncado: P_K = a0^2 + sum_k (a_k^2 + b_k^2)/2.

        Added 2026-12-19 (SIG-GAP-03: la pestaña Fourier lo sumaba a mano).
        """
        require_finite("partial_power", locals())
        return float(a0) * float(a0) + sum(h.power for h in harmonics)

    @staticmethod
    def get_smoothing_weight(k: int, K: int, window: SmoothingWindow) -> float:
        """Calculate harmonic damping factor w_k for Gibbs ripple smoothing."""
        require_member(window, SmoothingWindow, "window")
        if K <= 0 or window == SmoothingWindow.NONE:
            return 1.0

        if window == SmoothingWindow.LANCZOS_SIGMA:
            # Lanczos sigma: sigma_k = sinc(k / K)
            return sinc(k / float(K))

        elif window == SmoothingWindow.FEJER_CESARO:
            # Fejér arithmetic mean: w_k = 1 - k / K
            return max(0.0, 1.0 - (k / float(K)))

        elif window == SmoothingWindow.HANN:
            # Hann harmonic window: 0.5 * (1 + cos(pi * k / K))
            return 0.5 * (1.0 + math.cos(math.pi * k / float(K)))

        elif window == SmoothingWindow.HAMMING:
            # Hamming harmonic window: 0.54 + 0.46 * cos(pi * k / K)
            return 0.54 + 0.46 * math.cos(math.pi * k / float(K))

        return 1.0

    @classmethod
    @fail_closed
    def evaluate_waveform(
        cls,
        a0: float,
        harmonics: Sequence[HarmonicComponent],
        f0: float,
        t_points: Sequence[float],
        smoothing: SmoothingWindow = SmoothingWindow.NONE,
    ) -> List[float]:
        """Synthesize time-domain curve x(t) = a0 + sum w_k * [a_k*cos(2*pi*k*f0*t) + b_k*sin(2*pi*k*f0*t)]."""
        require_finite("evaluate_waveform", locals())
        K = len(harmonics)
        two_pi_f0 = 2.0 * math.pi * f0
        weights = [cls.get_smoothing_weight(h.k, K, smoothing) for h in harmonics]

        curve: List[float] = []
        for t in t_points:
            val = a0
            for h, w in zip(harmonics, weights):
                omega_k = h.k * two_pi_f0
                val += w * (h.a_k * math.cos(omega_k * t) + h.b_k * math.sin(omega_k * t))
            curve.append(val)
        return curve

    @classmethod
    @fail_closed
    def analyze_gibbs(
        cls,
        preset: WaveformPreset = WaveformPreset.SQUARE,
        f0: float = 440.0,
        num_harmonics_K: int = 15,
        amplitude: float = 1.0,
        smoothing: SmoothingWindow = SmoothingWindow.NONE,
    ) -> GibbsAnalysisReport:
        """Measure the exact Gibbs overshoot, peak location, and mitigation factor."""
        require_finite("analyze_gibbs", locals(), positive=("amplitude", "f0"))
        t0 = 1.0 / f0
        k_max = max(1, num_harmonics_K)

        a0, harmonics = cls.get_preset_harmonics(preset, f0=f0, max_harmonics_K=k_max, amplitude=amplitude)

        # Theoretical peak for square wave occurs at t_peak = T0 / (2 * K)
        # and has theoretical overshoot of ~8.949% above plateau (1.08949 * A)
        theo_t_peak = t0 / (2.0 * k_max)
        theo_overshoot = GIBBS_OVERSHOOT_PERCENT

        # High-resolution numerical search in [0, T0 / 2]
        num_search_pts = 600
        t_eval = [i * (t0 * 0.5) / float(num_search_pts) for i in range(num_search_pts + 1)]
        y_eval = cls.evaluate_waveform(a0, harmonics, f0, t_eval, smoothing=smoothing)

        max_val = max(y_eval)
        max_idx = y_eval.index(max_val)
        meas_t_peak = t_eval[max_idx]

        # Plateau level for standard square wave is +amplitude
        nominal_plateau = amplitude
        if preset in (WaveformPreset.SQUARE, WaveformPreset.SAWTOOTH):
            step_jump = 2.0 * amplitude
            has_discontinuity = True
        elif preset == WaveformPreset.PULSE_TRAIN:
            step_jump = amplitude
            has_discontinuity = True
        else:
            step_jump = amplitude
            has_discontinuity = False

        meas_overshoot = max(0.0, (max_val - nominal_plateau) / step_jump * 100.0) if has_discontinuity else 0.0

        # Baseline unsmoothed series to calculate ripple attenuation
        y_eval_raw = cls.evaluate_waveform(a0, harmonics, f0, t_eval, smoothing=SmoothingWindow.NONE)
        raw_max_val = max(y_eval_raw)
        raw_overshoot = max(0.0, raw_max_val - nominal_plateau)
        curr_overshoot = max(0.0, max_val - nominal_plateau)

        if raw_overshoot > 1e-6 and smoothing != SmoothingWindow.NONE:
            attenuation_pct = max(0.0, min(100.0, (raw_overshoot - curr_overshoot) / raw_overshoot * 100.0))
        else:
            attenuation_pct = 0.0

        has_gibbs = meas_overshoot > 1.0 and has_discontinuity

        return GibbsAnalysisReport(
            num_harmonics_K=k_max,
            t0_sec=t0,
            f0_hz=f0,
            theoretical_overshoot_pct=theo_overshoot,
            theoretical_peak_time_sec=theo_t_peak,
            measured_peak_value=max_val,
            measured_overshoot_pct=meas_overshoot,
            measured_peak_time_sec=meas_t_peak,
            has_gibbs_ripple=has_gibbs,
            smoothing_applied=smoothing,
            attenuation_at_peak_pct=attenuation_pct,
            nominal_plateau=nominal_plateau,
            step_jump=step_jump,
            has_discontinuity=has_discontinuity,
        )

    @classmethod
    @fail_closed
    def synthesize_audio_timbre(
        cls,
        a0: float,
        harmonics: Sequence[HarmonicComponent],
        f0: float = 440.0,
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        smoothing: SmoothingWindow = SmoothingWindow.NONE,
    ) -> List[float]:
        """Synthesize audio samples for harmonic series playback."""
        require_finite("synthesize_audio_timbre", locals(), positive=("sample_rate",))
        n_samples = max(2, int(round(duration_s * sample_rate)))
        t_points = [n / float(sample_rate) for n in range(n_samples)]
        samples = cls.evaluate_waveform(a0, harmonics, f0, t_points, smoothing=smoothing)

        # Normalize to [-0.85, 0.85] peak to prevent clipping
        max_abs = max(abs(s) for s in samples) or 1.0
        scale = 0.85 / max_abs
        return [s * scale for s in samples]


# ---------------------------------------------------------------------------
# 2. Gabor-Heisenberg Time-Frequency Uncertainty Engine
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GaborUncertaintyReport:
    """Exact metrics for Gabor-Heisenberg time-frequency resolution."""

    window_name: str
    num_samples: int
    delta_t_sec: float
    delta_f_hz: float
    uncertainty_product: float  # Delta_t * Delta_f
    theoretical_minimum: float  # 1 / (4 * pi) ~ 0.079577
    relative_efficiency: float  # product / minimum (1.0 = optimal Gaussian)
    is_optimal_gaussian: bool


class GaborUncertaintyEngine:
    """Evaluates the Gabor-Heisenberg time-frequency limit for discrete windows."""

    @staticmethod
    @fail_closed
    def calculate_uncertainty(
        window_samples: Sequence[float], sample_rate: float
    ) -> GaborUncertaintyReport:
        """Compute RMS duration Delta_t, RMS bandwidth Delta_f, and uncertainty product Delta_t * Delta_f."""
        require_finite("calculate_uncertainty", locals(), positive=("sample_rate",))
        N = len(window_samples)
        dt = 1.0 / sample_rate
        total_energy = sum(w * w for w in window_samples)
        if total_energy <= 1e-15 or N < 2:
            return GaborUncertaintyReport("Unknown", N, 0.0, 0.0, 0.0, 1.0 / (4.0 * math.pi), 1.0, False)

        # 1. Center of gravity in time: t_mean
        t_vals = [(n - (N - 1) / 2.0) * dt for n in range(N)]
        # Second central moment in time: (Delta_t)^2 = sum (t - t_mean)^2 * w[n]^2 / E
        delta_t_sq = sum((t ** 2) * (w ** 2) for t, w in zip(t_vals, window_samples)) / total_energy
        delta_t = math.sqrt(max(1e-12, delta_t_sq))

        # 2. Spectral RMS bandwidth Delta_f:
        # By the Fourier derivative theorem: int f^2 |W(f)|^2 df = (1 / 4*pi^2) int |w'(t)|^2 dt
        # Numerical derivative dw/dt:
        dw_dt: List[float] = []
        for i in range(N - 1):
            dw_dt.append((window_samples[i + 1] - window_samples[i]) / dt)

        energy_deriv = sum(d * d for d in dw_dt) * dt
        # Integral of w^2 dt:
        energy_cont = total_energy * dt
        delta_f_sq = energy_deriv / (4.0 * math.pi * math.pi * energy_cont)
        delta_f = math.sqrt(max(1e-12, delta_f_sq))

        product = delta_t * delta_f
        theo_min = 1.0 / (4.0 * math.pi)  # ~ 0.079577

        rel_eff = product / theo_min
        is_gaussian = abs(rel_eff - 1.0) < 0.15

        return GaborUncertaintyReport(
            window_name=f"Ventana N={N}",
            num_samples=N,
            delta_t_sec=delta_t,
            delta_f_hz=delta_f,
            uncertainty_product=product,
            theoretical_minimum=theo_min,
            relative_efficiency=rel_eff,
            is_optimal_gaussian=is_gaussian,
        )
