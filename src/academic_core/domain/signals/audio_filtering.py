"""Filtrado de audio con biquads de diseno directo."""
from __future__ import annotations

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
import math
from typing import List, Sequence
from academic_core.domain.signals.biquad_sos import BiquadCascade, BiquadSection
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed

def _check_biquad(fc: float, sample_rate: float, q: float) -> None:
    """Domain of the RBJ designs.  Until 2026-12-22 Q below 0.1 was raised to 0.1 without saying so and a
    cut-off above Nyquist was accepted."""
    if not (math.isfinite(sample_rate) and math.isfinite(fc) and math.isfinite(q)
            and sample_rate > 0 and 0.0 < fc < sample_rate / 2.0 and q > 0):
        raise SignalsError(SignalsStatus.INVALID,
                           f"se requiere 0 < fc < fs/2 y Q > 0 (fc={fc!r}, fs={sample_rate!r}, Q={q!r})")

# ---------------------------------------------------------------------------
# 5. Real-Time Audio Biquad Filtering Engine
# ---------------------------------------------------------------------------

class AudioFilterEngine:
    """Applies cascaded Biquad SOS filters to audio streams."""

    @staticmethod
    @engine_entry
    def design_lowpass_biquad(fc: float, sample_rate: float, q: float = 0.7071) -> BiquadSection:
        """Design standard 2nd-order Audio EQ Low-Pass filter."""
        _check_biquad(fc, sample_rate, q)
        w0 = 2.0 * math.pi * fc / sample_rate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / (2.0 * q)

        b0 = (1.0 - cos_w0) / 2.0
        b1 = 1.0 - cos_w0
        b2 = (1.0 - cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        return BiquadSection(b0=b0 / a0, b1=b1 / a0, b2=b2 / a0, a1=a1 / a0, a2=a2 / a0)

    @staticmethod
    @engine_entry
    def design_highpass_biquad(fc: float, sample_rate: float, q: float = 0.7071) -> BiquadSection:
        """Design standard 2nd-order Audio EQ High-Pass filter."""
        _check_biquad(fc, sample_rate, q)
        w0 = 2.0 * math.pi * fc / sample_rate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / (2.0 * q)

        b0 = (1.0 + cos_w0) / 2.0
        b1 = -(1.0 + cos_w0)
        b2 = (1.0 + cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        return BiquadSection(b0=b0 / a0, b1=b1 / a0, b2=b2 / a0, a1=a1 / a0, a2=a2 / a0)

    @staticmethod
    @engine_entry
    def design_bandpass_biquad(fc: float, sample_rate: float, q: float = 2.0) -> BiquadSection:
        """Design standard 2nd-order Audio EQ Band-Pass filter (constant 0 dB peak gain)."""
        _check_biquad(fc, sample_rate, q)
        w0 = 2.0 * math.pi * fc / sample_rate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / (2.0 * q)

        b0 = alpha
        b1 = 0.0
        b2 = -alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        return BiquadSection(b0=b0 / a0, b1=b1 / a0, b2=b2 / a0, a1=a1 / a0, a2=a2 / a0)

    @staticmethod
    @engine_entry
    def design_notch_biquad(fc: float, sample_rate: float, q: float = 10.0) -> BiquadSection:
        """Design standard 2nd-order Notch (Band-Stop) filter."""
        _check_biquad(fc, sample_rate, q)
        w0 = 2.0 * math.pi * fc / sample_rate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / (2.0 * q)

        b0 = 1.0
        b1 = -2.0 * cos_w0
        b2 = 1.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        return BiquadSection(b0=b0 / a0, b1=b1 / a0, b2=b2 / a0, a1=a1 / a0, a2=a2 / a0)

    @classmethod
    @fail_closed
    def filter_audio(
        cls,
        samples: Sequence[float],
        filter_kind: str = "lowpass",
        fc: float = 1000.0,
        sample_rate: float = 44100.0,
        q: float = 0.7071,
    ) -> List[float]:
        """Apply selected filter kind to audio samples using Transposed Direct Form II."""
        require_finite("filter_audio", locals())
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


