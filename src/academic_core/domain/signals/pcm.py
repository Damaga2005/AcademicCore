# SPDX-License-Identifier: MIT
"""Cuantificar con escalón uniforme o con las leyes µ y A (PCM), con el ruido que predice la teoría."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from academic_core.domain.signals.errors import SignalsError, SignalsStatus

#: id, nombre. ``rise``: el cero cae entre dos niveles. ``tread``: el cero es un nivel.
LAWS = (("rise", "Uniforme, cero entre niveles"), ("tread", "Uniforme, con nivel cero"), ("mu", "Ley µ (255)"), ("a", "Ley A (87,6)"))
MU, A = 255.0, 87.6


def compress(x: np.ndarray, law: str) -> np.ndarray:
    """De [−1, 1] a [−1, 1], con las curvas continuas (no las de tramos rectos de G.711)."""
    x = np.asarray(x, dtype=float)
    m = np.abs(x)
    if law == "mu":
        return np.sign(x) * np.log1p(MU * m) / math.log1p(MU)
    if law == "a":
        k = 1 + math.log(A)
        return np.sign(x) * np.where(m < 1 / A, A * m / k, (1 + np.log(np.maximum(A * m, 1e-300))) / k)
    return x


def expand(y: np.ndarray, law: str) -> np.ndarray:
    y = np.asarray(y, dtype=float)
    m = np.abs(y)
    if law == "mu":
        return np.sign(y) * np.expm1(m * math.log1p(MU)) / MU
    if law == "a":
        k = 1 + math.log(A)
        return np.sign(y) * np.where(m < 1 / k, m * k / A, np.exp(m * k - 1) / A)
    return y


def slope(x: np.ndarray, law: str) -> np.ndarray:
    """Cuánto comprime la ley en cada punto: el escalón allí es Δ entre esto."""
    m = np.abs(np.asarray(x, dtype=float))
    if law == "mu":
        return MU / math.log1p(MU) / (1 + MU * m)
    if law == "a":
        return np.where(m < 1 / A, A, 1 / np.maximum(m, 1e-300)) / (1 + math.log(A))
    return np.ones_like(m)


@dataclass(frozen=True)
class Coded:
    index: np.ndarray                                       # el código de cada muestra, de 0 a 2^B − 1
    values: np.ndarray                                      # lo que se reconstruye
    step: float                                             # Δ: el escalón uniforme, o el de la señal comprimida por medio fondo de escala
    clipped: int                                            # muestras fuera del margen
    predicted: float                                        # potencia de ruido que predice la teoría, sin saturar


def quantize(x: np.ndarray, bits: int, low: float, high: float, law: str = "rise") -> Coded:
    if law not in dict(LAWS):
        raise SignalsError(SignalsStatus.INVALID, "No conozco esa ley")
    if not 1 <= bits <= 24:
        raise SignalsError(SignalsStatus.INVALID, "Los bits van de 1 a 24")
    if not low < high:
        raise SignalsError(SignalsStatus.INVALID, "El margen va de menos a más")
    x = np.asarray(x, dtype=float)
    centre, half, count = (low + high) / 2, (high - low) / 2, 1 << bits
    step = 2 / count
    y = compress(np.clip((x - centre) / half, -1, 1), law)
    if law == "tread":                                      # como un conversor en complemento a dos: de −1 a 1 − Δ
        index = np.clip(np.floor(y / step + 0.5) + count // 2, 0, count - 1)
        level = (index - count // 2) * step
    else:
        index = np.clip(np.floor((y + 1) / step), 0, count - 1)
        level = -1 + (index + 0.5) * step
    values = centre + half * expand(level, law)
    local = step * half / slope(np.clip((x - centre) / half, -1, 1), law)
    return Coded(index.astype(int), values, step * half, int(np.sum((x < low) | (x > high))), float(np.mean(local ** 2)) / 12)


__all__ = ["LAWS", "Coded", "compress", "expand", "quantize", "slope"]
