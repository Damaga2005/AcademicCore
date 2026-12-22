"""Filtrado de audio con biquads de diseno directo."""
from __future__ import annotations

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
import math
from typing import List, Sequence
from academic_core.domain.signals.biquad_sos import BiquadCascade, BiquadSection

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
        elif kind == "lowpass":
            sec = cls.design_lowpass_biquad(fc, sample_rate, q)
        else:
            raise SignalsError(SignalsStatus.INVALID, f"filter_kind desconocido: {filter_kind!r}")

        cascade = BiquadCascade(gain=1.0, sections=[sec], fm_hz=sample_rate)
        return cascade.filter_signal(samples, topology="TDF2")


