"""Sintesis de audio: tonos, chirps, ruido y aliasing acustico."""
from __future__ import annotations

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple
from academic_core.domain.signals.conv import apparent_frequency
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed, require_size

# ---------------------------------------------------------------------------
# 2. Audio Synthesizer Engine
# ---------------------------------------------------------------------------

class AudioSynthesizer:
    """Generates standard acoustic and test signals for audio DSP laboratory."""

    @staticmethod
    @fail_closed
    def generate_sine(
        freq: float = 440.0,
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        amplitude: float = 0.8,
        phase_rad: float = 0.0,
    ) -> List[float]:
        """Generate pure sine tone."""
        require_finite("generate_sine", locals(), positive=("sample_rate",))
        require_size("audio_synthesis", duration_s * sample_rate)
        n_samples = max(1, int(round(duration_s * sample_rate)))
        two_pi = 2.0 * math.pi
        omega = two_pi * freq / sample_rate
        return [amplitude * math.sin(omega * n + phase_rad) for n in range(n_samples)]

    @staticmethod
    @fail_closed
    def generate_chirp(
        f_start: float = 100.0,
        f_end: float = 10000.0,
        duration_s: float = 1.5,
        sample_rate: int = 44100,
        amplitude: float = 0.8,
        method: str = "linear",
    ) -> List[float]:
        """Generate FM frequency sweep chirp."""
        require_finite("generate_chirp", locals(), positive=("duration_s", "sample_rate"))
        require_size("audio_synthesis", duration_s * sample_rate)
        n_samples = max(1, int(round(duration_s * sample_rate)))
        two_pi = 2.0 * math.pi
        samples: List[float] = []

        if method not in ("linear", "logarithmic"):
            raise SignalsError(SignalsStatus.INVALID, f"method desconocido: {method!r}")
        if method == "logarithmic" and not (f_start > 0 and f_end > 0 and f_start != f_end):
            raise SignalsError(SignalsStatus.INVALID, "Un chirp logaritmico exige f_start y f_end positivas y distintas")
        if method == "logarithmic":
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
    @fail_closed
    def generate_multitone(
        freqs: Sequence[float],
        weights: Optional[Sequence[float]] = None,
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        amplitude: float = 0.8,
    ) -> List[float]:
        """Generate composite harmonic multitone signal."""
        require_finite("generate_multitone", locals(), positive=("sample_rate",))
        require_size("audio_synthesis", duration_s * sample_rate)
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
    @fail_closed
    def generate_white_noise(
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        amplitude: float = 0.5,
        seed: Optional[int] = 42,
    ) -> List[float]:
        """Generate zero-mean uniform white noise."""
        require_finite("generate_white_noise", locals())
        rng = random.Random(seed)
        require_size("audio_synthesis", duration_s * sample_rate)
        n_samples = max(1, int(round(duration_s * sample_rate)))
        return [rng.uniform(-amplitude, amplitude) for _ in range(n_samples)]

    @staticmethod
    @fail_closed
    def generate_pink_noise(
        duration_s: float = 1.0,
        sample_rate: int = 44100,
        amplitude: float = 0.5,
        seed: Optional[int] = 42,
    ) -> List[float]:
        """Generate pink noise (1/f power spectrum) using Paul Kellet's filter method."""
        require_finite("generate_pink_noise", locals())
        rng = random.Random(seed)
        require_size("audio_synthesis", duration_s * sample_rate)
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
    @fail_closed
    def calculate_aliases(f0: float, fs: float, max_order: int = 3) -> Tuple[List[float], float]:
        """Calculate folded alias frequencies |f0 - k*fs| falling in baseband [0, fs/2]."""
        require_finite("calculate_aliases", locals())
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
    @fail_closed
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
        require_finite("simulate_aliasing", locals(), positive=("fs_nominal",))
        nyquist = fs_decimated / 2.0
        has_aliasing = f0 > nyquist

        aliases, dom_alias = cls.calculate_aliases(f0, fs_decimated)

        # 1. Generate nominal reference signal (unaliased)
        orig_samples = AudioSynthesizer.generate_sine(
            freq=f0, duration_s=duration_s, sample_rate=fs_nominal, amplitude=amplitude
        )

        # 2. Sample at fs_decimated: x[m] = A * sin(2*pi*f0 * m / fs_decimated)
        require_size("audio_synthesis", duration_s * fs_decimated)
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


