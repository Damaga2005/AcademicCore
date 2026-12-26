# SPDX-License-Identifier: MIT
"""Tonos a sonido: un WAV mono con las frecuencias que se pueden oír."""

from __future__ import annotations

import math

import numpy as np

from academic_core.domain.signals.audio_wav_io import write_wav_bytes

RATE = 48000
LOW, HIGH = 20.0, 20000.0


def audible(tones) -> bool:
    """¿Hay algún tono entre 20 Hz y 20 kHz? ``tones``: (amplitud, hercios, fase)."""
    return any(LOW <= f <= HIGH and a > 0 for a, f, _p in tones)


def render(tones, full: float, seconds: float = 1.5) -> bytes:
    """El WAV, con ``full`` como amplitud máxima, para que dos sonidos se comparen con el mismo volumen. Vacío si no se oiría."""
    if not audible(tones):
        return b""
    t = np.arange(int(seconds * RATE)) / RATE
    y = sum(a * np.cos(2 * math.pi * f * t + p) for a, f, p in tones if LOW <= f <= HIGH)
    fade = np.clip(np.minimum(t, t[-1] - t) / 0.02, 0, 1)                   # sin chasquidos
    top = max(full, float(np.max(np.abs(y))))
    return write_wav_bytes((0.6 * y * fade / top).tolist(), sample_rate=RATE, normalize=False)


__all__ = ["HIGH", "LOW", "RATE", "audible", "render"]
