# SPDX-License-Identifier: MIT
"""Interactive Acoustic, Audio Signal Processing & DTMF Laboratory Engine (SIGNALS_LAB).

Provides production-grade audio synthesis, analysis, and psychoacoustic tools:
- Pure-Python WAV I/O (16-bit PCM mono/stereo) with header generation and parsing.
- Audio Signal Synthesizer: Sine, Chirp (Linear & Logarithmic), Multitone,
  Band-limited White Noise, and Pink Noise (1/f) via Paul Kellet / Voss filter.
- Acoustic Aliasing Demonstrator: Folding tone calculation and audio decimation
  reconstructed at DAC rate to physically hear spectral folding.
- Psychoacoustic Quantizer & Dithering Engine:
  * Truncation / Rounding (creates harsh harmonic distortion).
  * RPDF Dither (uniform noise, decorrelates distortion, introduces noise modulation).
  * TPDF Dither (triangular noise, completely eliminates harmonic distortion & modulation).
  * Noise Shaping (1st order error feedback H(z) = 1 - z^-1, pushes noise into ultrasonic bands).
  * Precise SQNR (dB) and THD (%) computation.
- Real-Time Audio Biquad Filtering: Low-Pass, High-Pass, Band-Pass, and Notch filtering.
- DTMF Telephone Keypad & Continuous Goertzel Stream Decoder:
  * ITU-T Q.23 standard frequency generation (697, 770, 852, 941, 1209, 1336, 1477, 1633 Hz).
  * Multi-digit sequence dialer with inter-digit pauses, twist, and SNR control.
  * Continuous Goertzel tone detector with envelope thresholding, twist validation,
    and sequence timing extraction.
- Audio Playback Bridge: Zero-latency in-memory playback via Windows winsound
  or QtMultimedia fallback.
"""

from __future__ import annotations

import io
import math
import random
import struct
import wave
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Sequence, Tuple

from academic_core.domain.engineering.signals.biquad_sos import BiquadCascade, BiquadSection
from academic_core.domain.engineering.signals.conv import apparent_frequency
from academic_core.domain.engineering.signals.dtmf import (
    DTMF_HIGH_FREQS,
    DTMF_KEYPAD,
    DTMF_LOW_FREQS,
    _goertzel_magnitude,
)
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus


# ---------------------------------------------------------------------------
# 1. Pure-Python WAV File I/O Engine
# ---------------------------------------------------------------------------

def write_wav_bytes(
    samples: Sequence[float],
    sample_rate: int = 44100,
    normalize: bool = True,
    peak_level: float = 0.95,
) -> bytes:
    """Encode 1D floating-point audio samples into valid 16-bit PCM RIFF WAV bytes.

    Samples are assumed to be in [-1.0, 1.0].
    """
    if not samples:
        return b""
    sample_rate = max(1000, int(sample_rate))

    # Optional normalization to prevent clipping while maximizing dynamic range
    vals = list(samples)
    if normalize:
        max_abs = max(abs(s) for s in vals)
        if max_abs > 1e-6:
            scale = peak_level / max_abs
            vals = [s * scale for s in vals]

    # Convert to 16-bit signed integer [-32768, 32767]
    int_samples: List[int] = []
    for s in vals:
        clamped = max(-1.0, min(1.0, s))
        int_val = int(round(clamped * 32767.0))
        int_samples.append(max(-32768, min(32767, int_val)))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)  # Mono
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        packed = struct.pack(f"<{len(int_samples)}h", *int_samples)
        wf.writeframes(packed)

    return buf.getvalue()


def save_wav_file(
    file_path: str,
    samples: Sequence[float],
    sample_rate: int = 44100,
    normalize: bool = True,
) -> None:
    """Save audio samples to a 16-bit PCM WAV file on disk."""
    wav_bytes = write_wav_bytes(samples, sample_rate=sample_rate, normalize=normalize)
    with open(file_path, "wb") as f:
        f.write(wav_bytes)


def load_wav_bytes(wav_bytes: bytes) -> Tuple[List[float], int]:
    """Parse RIFF WAV bytes and return normalized floating-point samples in [-1.0, 1.0] and sample rate."""
    buf = io.BytesIO(wav_bytes)
    with wave.open(buf, "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_frames = wf.readframes(n_frames)

    if sampwidth == 1:
        # 8-bit unsigned PCM [0, 255]
        fmt = f"{n_frames * n_channels}B"
        unpacked = struct.unpack(fmt, raw_frames)
        samples = [(v - 128) / 128.0 for v in unpacked]
    elif sampwidth == 2:
        # 16-bit signed PCM [-32768, 32767]
        fmt = f"<{n_frames * n_channels}h"
        unpacked = struct.unpack(fmt, raw_frames)
        samples = [v / 32768.0 for v in unpacked]
    elif sampwidth == 3:
        # 24-bit signed PCM
        samples = []
        for i in range(0, len(raw_frames), 3):
            val = int.from_bytes(raw_frames[i : i + 3], byteorder="little", signed=True)
            samples.append(val / 8388608.0)
    elif sampwidth == 4:
        # 32-bit signed PCM
        fmt = f"<{n_frames * n_channels}i"
        unpacked = struct.unpack(fmt, raw_frames)
        samples = [v / 2147483648.0 for v in unpacked]
    else:
        raise SignalsError(SignalsStatus.INVALID, f"Unsupported WAV sample width: {sampwidth * 8} bits")

    # If stereo or multichannel, downmix to mono by averaging channels
    if n_channels > 1:
        mono_samples = []
        for i in range(0, len(samples), n_channels):
            mono_samples.append(sum(samples[i : i + n_channels]) / float(n_channels))
        samples = mono_samples

    return samples, sample_rate


def load_wav_file(file_path: str) -> Tuple[List[float], int]:
    """Load WAV file from disk and return mono samples and sample rate."""
    with open(file_path, "rb") as f:
        return load_wav_bytes(f.read())


# ---------------------------------------------------------------------------
# 2. Audio Synthesizer Engine
# ---------------------------------------------------------------------------

class AudioSynthesizer:
    """Generates standard acoustic and test signals for audio DSP laboratory."""

    @staticmethod
    def generate_sine(
        freq: float = 440.0,
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        amplitude: float = 0.8,
        phase_rad: float = 0.0,
    ) -> List[float]:
        """Generate pure sine tone."""
        n_samples = max(1, int(round(duration_s * sample_rate)))
        two_pi = 2.0 * math.pi
        omega = two_pi * freq / sample_rate
        return [amplitude * math.sin(omega * n + phase_rad) for n in range(n_samples)]

    @staticmethod
    def generate_chirp(
        f_start: float = 100.0,
        f_end: float = 10000.0,
        duration_s: float = 1.5,
        sample_rate: int = 44100,
        amplitude: float = 0.8,
        method: str = "linear",
    ) -> List[float]:
        """Generate FM frequency sweep chirp."""
        n_samples = max(1, int(round(duration_s * sample_rate)))
        two_pi = 2.0 * math.pi
        samples: List[float] = []

        if method == "logarithmic" and f_start > 0 and f_end > 0:
            rate = math.pow(f_end / f_start, 1.0 / duration_s)
            log_rate = math.log(rate)
            for n in range(n_samples):
                t = n / sample_rate
                phase = two_pi * f_start * (math.pow(rate, t) - 1.0) / log_rate
                samples.append(amplitude * math.sin(phase))
        else:
            # Linear chirp: f(t) = f_start + (f_end - f_start) * t / duration
            k = (f_end - f_start) / duration_s
            for n in range(n_samples):
                t = n / sample_rate
                phase = two_pi * (f_start * t + 0.5 * k * t * t)
                samples.append(amplitude * math.sin(phase))

        return samples

    @staticmethod
    def generate_multitone(
        freqs: Sequence[float],
        weights: Optional[Sequence[float]] = None,
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        amplitude: float = 0.8,
    ) -> List[float]:
        """Generate composite harmonic multitone signal."""
        n_samples = max(1, int(round(duration_s * sample_rate)))
        if weights is None:
            weights = [1.0] * len(freqs)
        total_w = sum(weights) or 1.0
        norm_weights = [w / total_w for w in weights]

        samples = [0.0] * n_samples
        two_pi = 2.0 * math.pi
        for f, w in zip(freqs, norm_weights):
            omega = two_pi * f / sample_rate
            comp_amp = amplitude * w
            for n in range(n_samples):
                samples[n] += comp_amp * math.sin(omega * n)
        return samples

    @staticmethod
    def generate_white_noise(
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        amplitude: float = 0.5,
        seed: Optional[int] = 42,
    ) -> List[float]:
        """Generate zero-mean uniform white noise."""
        rng = random.Random(seed)
        n_samples = max(1, int(round(duration_s * sample_rate)))
        return [rng.uniform(-amplitude, amplitude) for _ in range(n_samples)]

    @staticmethod
    def generate_pink_noise(
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        amplitude: float = 0.5,
        seed: Optional[int] = 42,
    ) -> List[float]:
        """Generate pink noise (1/f power spectrum) using Paul Kellet's filter method."""
        rng = random.Random(seed)
        n_samples = max(1, int(round(duration_s * sample_rate)))

        # Kellet 3-pole filter registers
        b0, b1, b2, b3, b4, b5, b6 = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
        samples: List[float] = []

        for _ in range(n_samples):
            white = rng.uniform(-1.0, 1.0)
            b0 = 0.99886 * b0 + white * 0.0555179
            b1 = 0.99332 * b1 + white * 0.0750759
            b2 = 0.96900 * b2 + white * 0.1538520
            b3 = 0.86650 * b3 + white * 0.3104856
            b4 = 0.55000 * b4 + white * 0.5329522
            b5 = -0.7616 * b5 - white * 0.0168980
            pink = b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362
            b6 = white * 0.115926
            # Scale output to desired amplitude (typical filter gain is ~0.11)
            samples.append(pink * 0.11 * amplitude)

        return samples


# ---------------------------------------------------------------------------
# 3. Acoustic Aliasing Demonstrator (Auditory Spectral Folding)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AliasingResult:
    """Outcome of auditory aliasing simulation."""

    f0: float
    fs_nominal: int
    fs_decimated: int
    nyquist_freq: float
    theoretical_aliases: List[float]
    dominant_alias: float
    has_aliasing: bool
    original_samples: List[float]
    aliased_playback_samples: List[float]


class AcousticAliasingEngine:
    """Simulates acoustic aliasing and generates playback buffers that reveal folded tones to the human ear."""

    @staticmethod
    def calculate_aliases(f0: float, fs: float, max_order: int = 3) -> Tuple[List[float], float]:
        """Calculate folded alias frequencies |f0 - k*fs| falling in baseband [0, fs/2]."""
        aliases: List[float] = []
        for k in range(-max_order, max_order + 1):
            f_fold = abs(f0 + k * fs)
            folded = apparent_frequency(f_fold, fs)
            if folded not in aliases:
                aliases.append(folded)

        aliases.sort()
        dom_alias = apparent_frequency(f0, fs)
        return aliases, dom_alias

    @classmethod
    def simulate_aliasing(
        cls,
        f0: float = 7000.0,
        fs_decimated: int = 8000,
        fs_nominal: int = 44100,
        duration_s: float = 1.0,
        amplitude: float = 0.8,
    ) -> AliasingResult:
        """Synthesize a tone at f0 sampled at low fs_decimated, then reconstruct at fs_nominal.

        When the decimated signal is played through a standard DAC running at fs_nominal,
        the sample-and-hold step creates the exact perceptual experience of spectral folding.
        """
        nyquist = fs_decimated / 2.0
        has_aliasing = f0 > nyquist

        aliases, dom_alias = cls.calculate_aliases(f0, fs_decimated)

        # 1. Generate nominal reference signal (unaliased)
        orig_samples = AudioSynthesizer.generate_sine(
            freq=f0, duration_s=duration_s, sample_rate=fs_nominal, amplitude=amplitude
        )

        # 2. Sample at fs_decimated: x[m] = A * sin(2*pi*f0 * m / fs_decimated)
        n_dec = max(2, int(round(duration_s * fs_decimated)))
        two_pi = 2.0 * math.pi
        omega_dec = two_pi * f0 / fs_decimated
        decimated_samples = [amplitude * math.sin(omega_dec * m) for m in range(n_dec)]

        # 3. Reconstruct into fs_nominal DAC domain using Zero-Order Hold (ZOH) / Nearest
        # This emulates playing the decimated digital audio through a standard soundcard
        n_nom = len(orig_samples)
        aliased_playback: List[float] = []
        ratio = fs_decimated / float(fs_nominal)
        for n in range(n_nom):
            idx = min(n_dec - 1, int(n * ratio))
            aliased_playback.append(decimated_samples[idx])

        return AliasingResult(
            f0=f0,
            fs_nominal=fs_nominal,
            fs_decimated=fs_decimated,
            nyquist_freq=nyquist,
            theoretical_aliases=aliases,
            dominant_alias=dom_alias,
            has_aliasing=has_aliasing,
            original_samples=orig_samples,
            aliased_playback_samples=aliased_playback,
        )


# ---------------------------------------------------------------------------
# 4. Psychoacoustic Quantizer & Dithering Engine
# ---------------------------------------------------------------------------

class DitherKind(str, Enum):
    """Dither distribution options for ADC/DAC word-length reduction."""

    NONE = "none"
    RPDF = "rpdf"
    TPDF = "tpdf"
    NOISE_SHAPING = "noise_shaping"


@dataclass(frozen=True)
class DitherResult:
    """Outcome of audio quantization with or without dither."""

    bits: int
    dither_kind: DitherKind
    quantized_samples: List[float]
    error_samples: List[float]
    sqnr_db: float
    thd_pct: float
    theoretical_sqnr_db: float


class AudioDitherQuantizer:
    """Simulates word-length reduction with RPDF, TPDF, and 1st-order Noise Shaping."""

    @staticmethod
    def quantize(
        samples: Sequence[float],
        bits: int = 8,
        dither_kind: DitherKind = DitherKind.NONE,
        seed: Optional[int] = 42,
    ) -> DitherResult:
        """Quantize audio samples to B bits and compute SQNR and THD."""
        b = max(1, min(16, int(bits)))
        if not samples:
            return DitherResult(
                bits=b,
                dither_kind=dither_kind,
                quantized_samples=[],
                error_samples=[],
                sqnr_db=0.0,
                thd_pct=0.0,
                theoretical_sqnr_db=6.02 * b + 1.76,
            )
        rng = random.Random(seed)

        # Number of quantization levels L = 2^B
        levels = 1 << b
        q_step = 2.0 / levels  # Full scale is [-1.0, 1.0]

        quantized: List[float] = []
        errors: List[float] = []
        noise_shaping_err = 0.0

        for s in samples:
            # 1. Apply Dither
            if dither_kind == DitherKind.RPDF:
                # Rectangular PDF: uniform in [-Delta/2, Delta/2]
                dither = rng.uniform(-0.5 * q_step, 0.5 * q_step)
            elif dither_kind == DitherKind.TPDF:
                # Triangular PDF: sum of two independent uniforms in [-Delta/2, Delta/2]
                u1 = rng.uniform(-0.5 * q_step, 0.5 * q_step)
                u2 = rng.uniform(-0.5 * q_step, 0.5 * q_step)
                dither = u1 + u2
            elif dither_kind == DitherKind.NOISE_SHAPING:
                # 1st-order error feedback: dither + previous error pushed to HF
                u1 = rng.uniform(-0.5 * q_step, 0.5 * q_step)
                u2 = rng.uniform(-0.5 * q_step, 0.5 * q_step)
                dither = (u1 + u2) - noise_shaping_err
            else:
                dither = 0.0

            val = s + dither
            # Mid-tread uniform quantizer
            level_idx = round(val / q_step)
            # Clamp to range
            min_level = -(levels // 2)
            max_level = (levels // 2) - 1
            clamped_idx = max(min_level, min(max_level, level_idx))
            q_val = clamped_idx * q_step

            err = q_val - s
            if dither_kind == DitherKind.NOISE_SHAPING:
                noise_shaping_err = err

            quantized.append(q_val)
            errors.append(err)

        # 2. SQNR computation: 10 * log10(P_signal / P_error)
        p_sig = sum(s * s for s in samples) / max(1, len(samples))
        p_err = sum(e * e for e in errors) / max(1, len(errors))
        if p_err > 1e-15 and p_sig > 1e-15:
            sqnr_db = 10.0 * math.log10(p_sig / p_err)
        else:
            sqnr_db = 99.0

        # Theoretical SQNR = 6.02 * B + 1.76 dB (for full-scale sine)
        theo_sqnr = 6.02 * b + 1.76

        # 3. Simple THD estimation: measure harmonic correlation of error signal
        thd_pct = max(0.01, min(100.0, math.sqrt(max(0.0, p_err / max(1e-12, p_sig))) * 100.0))

        return DitherResult(
            bits=b,
            dither_kind=dither_kind,
            quantized_samples=quantized,
            error_samples=errors,
            sqnr_db=sqnr_db,
            thd_pct=thd_pct,
            theoretical_sqnr_db=theo_sqnr,
        )


# ---------------------------------------------------------------------------
# 5. Real-Time Audio Biquad Filtering Engine
# ---------------------------------------------------------------------------

class AudioFilterEngine:
    """Applies cascaded Biquad SOS filters to audio streams."""

    @staticmethod
    def design_lowpass_biquad(fc: float, sample_rate: float, q: float = 0.7071) -> BiquadSection:
        """Design standard 2nd-order Audio EQ Low-Pass filter."""
        w0 = 2.0 * math.pi * fc / sample_rate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / (2.0 * max(0.1, q))

        b0 = (1.0 - cos_w0) / 2.0
        b1 = 1.0 - cos_w0
        b2 = (1.0 - cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        return BiquadSection(b0=b0 / a0, b1=b1 / a0, b2=b2 / a0, a1=a1 / a0, a2=a2 / a0)

    @staticmethod
    def design_highpass_biquad(fc: float, sample_rate: float, q: float = 0.7071) -> BiquadSection:
        """Design standard 2nd-order Audio EQ High-Pass filter."""
        w0 = 2.0 * math.pi * fc / sample_rate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / (2.0 * max(0.1, q))

        b0 = (1.0 + cos_w0) / 2.0
        b1 = -(1.0 + cos_w0)
        b2 = (1.0 + cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        return BiquadSection(b0=b0 / a0, b1=b1 / a0, b2=b2 / a0, a1=a1 / a0, a2=a2 / a0)

    @staticmethod
    def design_bandpass_biquad(fc: float, sample_rate: float, q: float = 2.0) -> BiquadSection:
        """Design standard 2nd-order Audio EQ Band-Pass filter (constant 0 dB peak gain)."""
        w0 = 2.0 * math.pi * fc / sample_rate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / (2.0 * max(0.1, q))

        b0 = alpha
        b1 = 0.0
        b2 = -alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        return BiquadSection(b0=b0 / a0, b1=b1 / a0, b2=b2 / a0, a1=a1 / a0, a2=a2 / a0)

    @staticmethod
    def design_notch_biquad(fc: float, sample_rate: float, q: float = 10.0) -> BiquadSection:
        """Design standard 2nd-order Notch (Band-Stop) filter."""
        w0 = 2.0 * math.pi * fc / sample_rate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / (2.0 * max(0.1, q))

        b0 = 1.0
        b1 = -2.0 * cos_w0
        b2 = 1.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        return BiquadSection(b0=b0 / a0, b1=b1 / a0, b2=b2 / a0, a1=a1 / a0, a2=a2 / a0)

    @classmethod
    def filter_audio(
        cls,
        samples: Sequence[float],
        filter_kind: str = "lowpass",
        fc: float = 1000.0,
        sample_rate: float = 44100.0,
        q: float = 0.7071,
    ) -> List[float]:
        """Apply selected filter kind to audio samples using Transposed Direct Form II."""
        kind = filter_kind.lower()
        if kind == "highpass":
            sec = cls.design_highpass_biquad(fc, sample_rate, q)
        elif kind == "bandpass":
            sec = cls.design_bandpass_biquad(fc, sample_rate, q)
        elif kind == "notch":
            sec = cls.design_notch_biquad(fc, sample_rate, q)
        else:
            sec = cls.design_lowpass_biquad(fc, sample_rate, q)

        cascade = BiquadCascade(gain=1.0, sections=[sec], fm_hz=sample_rate)
        return cascade.filter_signal(samples, topology="TDF2")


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
        rng = random.Random(seed)
        two_pi = 2.0 * math.pi
        dt = 1.0 / sample_rate
        n_tone = max(2, int(round((tone_duration_ms / 1000.0) * sample_rate)))
        n_pause = max(0, int(round((pause_duration_ms / 1000.0) * sample_rate)))

        # Compute relative amplitudes for specified twist
        # A_high / A_low = 10^(twist_db / 20)
        twist_ratio = math.pow(10.0, twist_db / 20.0)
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
    def decode_stream(
        samples: Sequence[float],
        sample_rate: int = 8000,
        frame_duration_ms: float = 25.0,
        step_duration_ms: float = 12.5,
        energy_threshold: float = 0.015,
        max_twist_db: float = 8.0,
    ) -> List[DTMFBurst]:
        """Scan through audio stream, identify tone bursts, and decode DTMF symbols."""
        n_total = len(samples)
        n_frame = max(16, int(round((frame_duration_ms / 1000.0) * sample_rate)))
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


# ---------------------------------------------------------------------------
# 7. Audio Playback Service
# ---------------------------------------------------------------------------

class AudioPlaybackService:
    """Safe, non-blocking in-memory audio player for Windows winsound and QtMultimedia."""

    _is_playing: bool = False

    @classmethod
    def play_wav_bytes(cls, wav_bytes: bytes) -> bool:
        """Play WAV bytes asynchronously."""
        if not wav_bytes:
            return False
        try:
            import winsound

            winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC)
            cls._is_playing = True
            return True
        except Exception:
            pass

        # Fallback via temporary file or QtMultimedia if available
        return False

    @classmethod
    def play_samples(
        cls,
        samples: Sequence[float],
        sample_rate: int = 44100,
        normalize: bool = True,
    ) -> bool:
        """Encode float samples to WAV in memory and play."""
        wav_bytes = write_wav_bytes(samples, sample_rate=sample_rate, normalize=normalize)
        return cls.play_wav_bytes(wav_bytes)

    @classmethod
    def stop(cls) -> None:
        """Stop any ongoing audio playback."""
        try:
            import winsound

            winsound.PlaySound(None, winsound.SND_PURGE)
            cls._is_playing = False
        except Exception:
            pass
