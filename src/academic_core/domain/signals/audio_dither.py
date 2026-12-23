"""Cuantizacion de audio con dither."""
from __future__ import annotations
import math
import random
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Sequence

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_member
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed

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
    """Simulates word-length reduction with RPDF, TPDF, and 1st-order Noise Shaping (error feedback 1 - z^-1)."""

    @staticmethod
    @fail_closed
    def quantize(
        samples: Sequence[float],
        bits: int = 8,
        dither_kind: DitherKind = DitherKind.NONE,
        seed: Optional[int] = 42,
    ) -> DitherResult:
        """Quantize audio samples to B bits (1 a 16) and compute SQNR and THD.

        ``bits`` fuera de 1..16 o no entero se rechaza (antes se recortaba en silencio a
        [1, 16]; corregido el 2026-12-20, auditoría de bordes SIG-GAP-04).
        """
        require_finite("quantize", locals())
        require_member(dither_kind, DitherKind, "dither_kind")
        if isinstance(bits, bool) or not isinstance(bits, int) or not 1 <= bits <= 16:
            raise SignalsError(SignalsStatus.INVALID, f"bits debe ser un entero en [1, 16] (recibido {bits!r})")
        b = bits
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
                # 1st-order error feedback with TPDF dither: v[n] = s[n] - e_q[n-1] is
                # quantized with dither and e_q[n] = q[n] - v[n] (the quantizer's own error,
                # dither included).  The total error is q - s = e_q[n] - e_q[n-1], i.e. white
                # e_q shaped by (1 - z^-1): PSD 4 sin^2(w/2) * (D^2/12 + D^2/6).
                # Fixed 2026-12-20 (SIG-GAP-04 residual): the total error q - s was fed back,
                # which gives E(z)(1 + z^-1) = white noise, a pole at Nyquist, and an error that
                # grew like a random walk (variance ~1e4 D^2/12 after 1e5 samples).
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
                noise_shaping_err = q_val - (s - noise_shaping_err)

            quantized.append(q_val)
            errors.append(err)

        # 2. SQNR computation: 10 * log10(P_signal / P_error)
        p_sig = sum(s * s for s in samples) / max(1, len(samples))
        p_err = sum(e * e for e in errors) / max(1, len(errors))
        # Sin señal no hay relación que medir (nan); sin error la SQNR es infinita.  Hasta 2026-12-22
        # ambos casos daban 99 dB y el THD se recortaba a [0.01, 100] %, así que con 16 bits se
        # informaba 0.01 % en lugar de ~0.001 %.
        if p_sig == 0.0:
            sqnr_db = thd_pct = math.nan
        elif p_err == 0.0:
            sqnr_db, thd_pct = math.inf, 0.0
        else:
            sqnr_db = 10.0 * math.log10(p_sig / p_err)
            thd_pct = math.sqrt(p_err / p_sig) * 100.0

        # Theoretical SQNR = 6.02 * B + 1.76 dB (for full-scale sine)
        theo_sqnr = 6.02 * b + 1.76

        # 3. Simple THD estimation: measure harmonic correlation of error signal

        return DitherResult(
            bits=b,
            dither_kind=dither_kind,
            quantized_samples=quantized,
            error_samples=errors,
            sqnr_db=sqnr_db,
            thd_pct=thd_pct,
            theoretical_sqnr_db=theo_sqnr,
        )


