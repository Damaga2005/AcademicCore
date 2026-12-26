# SPDX-License-Identifier: MIT
"""Lo que hace una ventana en un espectro, medido sobre ella: lóbulo principal, lóbulos laterales, ruido y pérdida entre bins."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.windows import WindowKind, get_window_samples

#: id, nombre.
WINDOWS = (("rect", "Rectangular"), ("triangular", "Triangular"), ("hann", "Hann"), ("hamming", "Hamming"), ("blackman", "Blackman"), ("harris", "Blackman-Harris"), ("flattop", "Techo plano"), ("kaiser", "Kaiser"))
_KINDS = {"rect": WindowKind.RECTANGULAR, "triangular": WindowKind.TRIANGULAR, "hann": WindowKind.HANN, "hamming": WindowKind.HAMMING, "blackman": WindowKind.BLACKMAN}
_COSINES = {"harris": (0.35875, 0.48829, 0.14128, 0.01168), "flattop": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368)}


def window(name: str, L: int, beta: float = 6.0) -> np.ndarray:
    """Simétrica, de ``L`` muestras. ``beta`` solo cuenta en la de Kaiser."""
    if name not in dict(WINDOWS):
        raise SignalsError(SignalsStatus.INVALID, "No conozco esa ventana")
    if L < 2:
        raise SignalsError(SignalsStatus.INVALID, "Una ventana necesita al menos 2 muestras")
    if name in _COSINES:
        n = 2 * np.pi * np.arange(L) / (L - 1)
        return sum((-1) ** k * a * np.cos(k * n) for k, a in enumerate(_COSINES[name]))
    if name == "kaiser":
        x = 2 * np.arange(L) / (L - 1) - 1
        return np.i0(beta * np.sqrt(np.maximum(0, 1 - x * x))) / np.i0(beta)
    return np.array(get_window_samples(_KINDS[name], L))


@dataclass(frozen=True)
class Shape:
    null: float                                             # del centro al primer nulo, en bins (fm/L)
    half: float                                             # ancho total a −3 dB, en bins
    side: float                                             # lóbulo lateral más alto, en dB bajo el pico (positivo)
    noise: float                                            # ancho de banda equivalente de ruido, en bins
    gain: float                                             # ganancia coherente, Σw/L
    scallop: float                                          # lo que baja un tono a mitad de dos bins, en dB


def response(w: np.ndarray, bins: np.ndarray) -> np.ndarray:
    """|W| sobre su valor en el centro, en ``bins`` de fm/L. Vale para ventanas simétricas."""
    n = np.arange(len(w)) - (len(w) - 1) / 2
    return np.abs(np.cos(2 * np.pi / len(w) * np.outer(np.atleast_1d(bins), n)) @ w) / abs(float(np.sum(w)))


def measure(w: np.ndarray) -> Shape:
    w = np.asarray(w, dtype=float)
    L = len(w)
    pad = max(64, 2 ** 15 // L)
    H = np.abs(np.fft.rfft(w, L * pad)) / abs(float(np.sum(w)))
    turn = np.flatnonzero((H[1:-1] < H[:-2]) & (H[1:-1] <= H[2:])) + 1        # mínimos
    first = int(turn[0]) if len(turn) else len(H) - 1
    side = float(np.max(H[first:])) if len(turn) else 0.0
    i = int(np.argmax(H < np.sqrt(0.5))) if np.any(H < np.sqrt(0.5)) else len(H) - 1
    cut = i - 1 + (H[i - 1] - np.sqrt(0.5)) / (H[i - 1] - H[i]) if i and H[i] < H[i - 1] else float(i)
    return Shape(first / pad, float(2 * cut / pad), float(-20 * np.log10(max(side, 1e-15))), float(L * np.sum(w ** 2) / np.sum(w) ** 2), float(np.sum(w) / L), float(-20 * np.log10(response(w, np.array([0.5]))[0])))


@dataclass(frozen=True)
class Pair:
    seen: bool
    dip: float                                              # cuánto baja el espectro entre los dos picos, desde el pequeño, en dB
    error: tuple[float, float]                              # lo que se equivoca cada amplitud leída en su pico, en dB


def two_tones(w: np.ndarray, f1: float, f2: float, a1: float, a2: float, pad: int = 64) -> tuple[Pair, np.ndarray, np.ndarray]:
    """Dos cosenos vistos con esa ventana: si salen dos picos, y el espectro (F, amplitud). ``f`` en ciclos por muestra.

    Se da por visto si a menos de medio bin de cada frecuencia hay un máximo y entre los dos el espectro baja 1 dB
    por debajo del menor."""
    L = len(w)
    n = np.arange(L)
    x = a1 * np.cos(2 * np.pi * f1 * n + 0.3) + a2 * np.cos(2 * np.pi * f2 * n + 1.9)
    size = L * pad
    X = np.abs(np.fft.rfft(x * w, size)) * 2 / np.sum(w)
    F = np.arange(len(X)) / size
    peaks = np.flatnonzero((X[1:-1] >= X[:-2]) & (X[1:-1] > X[2:])) + 1
    found = []
    for f in (f1, f2):
        near = peaks[np.abs(peaks / size - f) <= 0.5 / L]
        found.append(int(near[np.argmax(X[near])]) if len(near) else None)
    if None in found or found[0] == found[1]:
        return Pair(False, 0.0, (float("nan"), float("nan"))), F, X
    lo, hi = sorted(found)
    low = min(X[lo], X[hi])
    dip = float(20 * np.log10(low / max(float(np.min(X[lo:hi + 1])), 1e-15)))
    # un lóbulo lateral del grande también es un máximo: el pequeño tiene que valer lo suyo, a 3 dB
    wrong = tuple(float(20 * np.log10(X[p] / a)) for p, a in zip(found, (a1, a2), strict=True))
    return Pair(dip >= 1 and max(map(abs, wrong)) <= 3, dip, wrong), F, X


__all__ = ["WINDOWS", "Pair", "Shape", "measure", "response", "two_tones", "window"]
