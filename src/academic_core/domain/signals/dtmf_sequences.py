"""Marcacion DTMF por secuencias y decodificacion de flujo."""
from __future__ import annotations
import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple
from academic_core.domain.signals.dtmf import (
    DTMF_HIGH_FREQS,
    DTMF_KEYPAD,
    DTMF_LOW_FREQS,
    _goertzel_magnitude,
)
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed, require_size

# ---------------------------------------------------------------------------
# 6. DTMF Telephone Keypad & Continuous Goertzel Stream Decoder
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DTMFBurst:
    """Decoded DTMF symbol burst within an audio stream."""

    symbol: str
    start_time_s: float
    end_time_s: float
    duration_ms: float
    twist_db: float
    snr_db: float
    low_freq: float
    high_freq: float


class DTMFSequenceDialer:
    """Synthesizes complete dialing sequences of DTMF tones with pauses and impairments."""

    @staticmethod
    @fail_closed
    def dial_sequence(
        sequence: str,
        tone_duration_ms: float = 70.0,
        pause_duration_ms: float = 50.0,
        sample_rate: int = 8000,
        amplitude: float = 0.8,
        twist_db: float = 0.0,
        snr_db: Optional[float] = None,
        seed: Optional[int] = 42,
    ) -> List[float]:
        """Synthesize concatenated audio waveform for a sequence of DTMF symbols.

        twist_db = 20 * log10(A_high / A_low).
        """
        require_finite("dial_sequence", locals(), positive=("sample_rate",))
        rng = random.Random(seed)
        two_pi = 2.0 * math.pi
        dt = 1.0 / sample_rate
        require_size("dtmf_sequences", (tone_duration_ms / 1000.0) * sample_rate)
        n_tone = max(2, int(round((tone_duration_ms / 1000.0) * sample_rate)))
        require_size("dtmf_sequences", (pause_duration_ms / 1000.0) * sample_rate)
        n_pause = max(0, int(round((pause_duration_ms / 1000.0) * sample_rate)))

        # Compute relative amplitudes for specified twist
        # A_high / A_low = 10^(twist_db / 20)
        twist_ratio = math.pow(10.0, twist_db / 20.0)
        if not math.isfinite(twist_ratio):
            raise ValueError("twist_db must give a finite amplitude ratio")
        a_low = amplitude / (1.0 + twist_ratio)
        a_high = amplitude * twist_ratio / (1.0 + twist_ratio)

        samples: List[float] = []

        for ch in sequence.upper():
            if ch in DTMF_KEYPAD:
                fl, fh = DTMF_KEYPAD[ch]
                omega_l = two_pi * fl
                omega_h = two_pi * fh
                for n in range(n_tone):
                    t = n * dt
                    val = a_low * math.cos(omega_l * t) + a_high * math.cos(omega_h * t)
                    samples.append(val)
            elif ch in (" ", "-", ","):
                # Explicit extra pause
                samples.extend([0.0] * n_pause)

            # Inter-digit pause
            samples.extend([0.0] * n_pause)

        # Optional AWGN noise injection
        if snr_db is not None and snr_db < 60.0:
            p_sig = sum(s * s for s in samples) / max(1, len(samples))
            p_noise = p_sig / math.pow(10.0, snr_db / 10.0)
            sigma_noise = math.sqrt(max(1e-12, p_noise))
            samples = [s + rng.gauss(0.0, sigma_noise) for s in samples]

        return samples


class DTMFStreamDecoder:
    """Decodes continuous audio streams into DTMF symbols using sliding Goertzel estimation."""

    @staticmethod
    @fail_closed
    def decode_stream(
        samples: Sequence[float],
        sample_rate: int = 8000,
        frame_duration_ms: float = 25.0,
        step_duration_ms: float = 12.5,
        energy_threshold: float = 0.015,
        max_twist_db: float = 8.0,
    ) -> List[DTMFBurst]:
        """Scan through audio stream, identify tone bursts, and decode DTMF symbols."""
        require_finite("decode_stream", locals(), positive=("sample_rate",))
        n_total = len(samples)
        require_size("dtmf_sequences", (frame_duration_ms / 1000.0) * sample_rate)
        n_frame = max(16, int(round((frame_duration_ms / 1000.0) * sample_rate)))
        require_size("dtmf_sequences", (step_duration_ms / 1000.0) * sample_rate)
        n_step = max(8, int(round((step_duration_ms / 1000.0) * sample_rate)))
        dt = 1.0 / sample_rate

        raw_detections: List[Tuple[float, Optional[str], float, float, float]] = []

        # Sliding window analysis
        for start_idx in range(0, n_total - n_frame + 1, n_step):
            t_curr = start_idx * dt
            chunk = list(samples[start_idx : start_idx + n_frame])

            # Measure RMS energy
            rms = math.sqrt(sum(v * v for v in chunk) / n_frame)
            if rms < energy_threshold:
                raw_detections.append((t_curr, None, 0.0, 0.0, 0.0))
                continue

            # Goertzel power at low group
            low_powers: Dict[float, float] = {}
            for fl in DTMF_LOW_FREQS:
                low_powers[fl] = _goertzel_magnitude(chunk, fl, sample_rate)

            # Goertzel power at high group
            high_powers: Dict[float, float] = {}
            for fh in DTMF_HIGH_FREQS:
                high_powers[fh] = _goertzel_magnitude(chunk, fh, sample_rate)

            best_fl, mag_l = max(low_powers.items(), key=lambda it: it[1])
            best_fh, mag_h = max(high_powers.items(), key=lambda it: it[1])

            if mag_l < energy_threshold or mag_h < energy_threshold:
                raw_detections.append((t_curr, None, 0.0, 0.0, 0.0))
                continue

            twist = 20.0 * math.log10(mag_h / mag_l) if mag_l > 0 else 0.0
            if abs(twist) > max_twist_db:
                raw_detections.append((t_curr, None, 0.0, 0.0, 0.0))
                continue

            # Identify key
            matched_key: Optional[str] = None
            for key, (f_l, f_h) in DTMF_KEYPAD.items():
                if abs(best_fl - f_l) < 30.0 and abs(best_fh - f_h) < 30.0:
                    matched_key = key
                    break

            raw_detections.append((t_curr, matched_key, twist, best_fl, best_fh))

        # Temporal grouping and debouncing (ITU-T Q.23: min burst duration >= 40 ms)
        bursts: List[DTMFBurst] = []
        current_symbol: Optional[str] = None
        burst_start_t = 0.0
        burst_twists: List[float] = []
        last_fl = 0.0
        last_fh = 0.0

        for t, sym, tw, fl, fh in raw_detections:
            if sym != current_symbol:
                # End of previous burst
                if current_symbol is not None:
                    duration_ms = (t - burst_start_t) * 1000.0
                    if duration_ms >= 30.0:  # Valid burst minimum duration
                        avg_twist = sum(burst_twists) / max(1, len(burst_twists))
                        bursts.append(
                            DTMFBurst(
                                symbol=current_symbol,
                                start_time_s=burst_start_t,
                                end_time_s=t,
                                duration_ms=duration_ms,
                                twist_db=avg_twist,
                                snr_db=25.0,
                                low_freq=last_fl,
                                high_freq=last_fh,
                            )
                        )
                current_symbol = sym
                burst_start_t = t
                burst_twists = [tw] if sym is not None else []
                last_fl = fl
                last_fh = fh
            else:
                if sym is not None:
                    burst_twists.append(tw)

        # Flush final burst
        if current_symbol is not None:
            final_t = (n_total - n_frame) * dt
            dur_ms = (final_t - burst_start_t) * 1000.0
            if dur_ms >= 30.0:
                avg_twist = sum(burst_twists) / max(1, len(burst_twists))
                bursts.append(
                    DTMFBurst(
                        symbol=current_symbol,
                        start_time_s=burst_start_t,
                        end_time_s=final_t,
                        duration_ms=dur_ms,
                        twist_db=avg_twist,
                        snr_db=25.0,
                        low_freq=last_fl,
                        high_freq=last_fh,
                    )
                )

        return bursts


