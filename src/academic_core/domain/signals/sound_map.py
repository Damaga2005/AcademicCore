# SPDX-License-Identifier: MIT
"""Espectrograma de un sonido, cambio de f_m y teclas de teléfono dentro de una grabación."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from academic_core.domain.signals.dtmf import DTMF_HIGH_FREQS, DTMF_KEYPAD, DTMF_LOW_FREQS, detect_dtmf_key
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.windows import WindowKind, get_window_samples

FLOOR = -120.0                                             # dB por debajo del máximo


def _bad(text: str) -> SignalsError:
    return SignalsError(SignalsStatus.INVALID, text)


@dataclass(frozen=True)
class SoundMap:
    times: np.ndarray                                      # el centro de cada tramo, en segundos
    freqs: np.ndarray
    level: np.ndarray                                      # [tramo, frecuencia], en dB; 0 es un coseno de amplitud 1
    hop: int


def _cut(x: np.ndarray, W: int, hop: int) -> np.ndarray:
    return np.lib.stride_tricks.sliding_window_view(x, W)[::hop]


def sound_map(x, rate: float, W: int, hop: int, kind: WindowKind = WindowKind.HANN) -> SoundMap:
    """|DFT| de cada tramo de W muestras, avanzando ``hop``. Se normaliza por Σw/2: un coseno de amplitud A da 20·log A."""
    x = np.asarray(x, dtype=float)
    if W < 8 or hop < 1 or rate <= 0:
        raise _bad("La ventana necesita al menos 8 muestras")
    if len(x) < W:
        raise _bad(f"El sonido tiene {len(x)} muestras, menos que la ventana ({W})")
    w = np.array(get_window_samples(kind, W))
    size = np.abs(np.fft.rfft(_cut(x, W, hop) * w, axis=1)) * 2 / w.sum()
    size[:, 0] /= 2                                        # en 0 y en f_m/2 no hay pareja
    if W % 2 == 0:
        size[:, -1] /= 2
    return SoundMap((np.arange(len(size)) * hop + W / 2) / rate, np.fft.rfftfreq(W, 1 / rate), 20 * np.log10(np.maximum(size, 10 ** (FLOOR / 20))), hop)


def resample(x, rate: float, to: float) -> np.ndarray:
    """Las mismas muestras a otra f_m, con un filtro ideal: ni añade frecuencias ni deja que se plieguen."""
    x = np.asarray(x, dtype=float)
    N, M = len(x), max(1, round(len(x) * to / rate))
    if N == M:
        return x
    X = np.fft.rfft(x)
    n = min(N, M)
    Y = np.zeros(M // 2 + 1, dtype=complex)
    keep = (n + 1) // 2                                    # sin el de n/2, que no tiene sitio claro
    Y[:keep] = X[:keep]
    return np.fft.irfft(Y, M) * M / N


@dataclass(frozen=True)
class Key:
    key: str
    start: float
    end: float
    low: float
    high: float
    twist: float                                           # dB entre la alta y la baja


def find_keys(x, rate: float, least: float = 0.03) -> list[Key]:
    """Las teclas que suenan, en orden. Vale si más de la mitad de la potencia está en una pareja de tonos y dura ``least``.

    Dos veces la misma tecla sin silencio en medio son una."""
    x = np.asarray(x, dtype=float)
    W, hop = max(16, round(0.025 * rate)), max(1, round(0.005 * rate))
    if rate < 2 * DTMF_HIGH_FREQS[-1] or len(x) < W:
        return []
    w = np.array(get_window_samples(WindowKind.HAMMING, W))
    cut = _cut(x, W, hop) * w
    power = np.sum(cut * cut, axis=1) / np.sum(w * w)
    freqs = np.array(DTMF_LOW_FREQS + DTMF_HIGH_FREQS)
    size = np.abs(cut @ np.exp(-2j * np.pi * np.outer(np.arange(W), freqs) / rate)) * 2 / w.sum()
    low, high = size[:, :4].argmax(axis=1), size[:, 4:].argmax(axis=1)
    rows = np.arange(len(size))
    pair = (size[rows, low] ** 2 + size[rows, 4 + high] ** 2) / 2
    good = (pair > 0.5 * power) & (power > 1e-3 * max(float(power.max()), 1e-12))
    code = np.where(good, low * 4 + high, -1)
    loud = power > 0.1 * float(power.max())
    for i in range(1, len(code) - 1):                      # un bache de ruido con la tecla aún sonando no la parte en dos
        if code[i] < 0 and code[i - 1] >= 0 and loud[i] and code[i - 1] in code[i + 1:i + 6]:
            code[i] = code[i - 1]
    edges = [0, *(np.flatnonzero(np.diff(code)) + 1).tolist(), len(code)]
    names = {pair: key for key, pair in DTMF_KEYPAD.items()}
    out: list[Key] = []
    for a, b in zip(edges, edges[1:], strict=False):
        start, end = a * hop, (b - 1) * hop + W
        if code[a] < 0 or (b - 1 - a) * hop / rate < least - 0.025:
            continue
        want = names[DTMF_LOW_FREQS[code[a] // 4], DTMF_HIGH_FREQS[code[a] % 4]]
        middle = x[start + (end - start) // 4:end - (end - start) // 4][:max(16, round(0.1 * rate))]
        middle = middle / float(np.max(np.abs(middle)))
        found = detect_dtmf_key(Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1 / rate, count=len(middle), unit="s"), values=tuple(middle.tolist()), fm=rate))
        if found.detected_key == want:
            out.append(Key(found.detected_key, start / rate, end / rate, found.detected_low_freq, found.detected_high_freq, found.twist_db))
    return out


def ridge(m: SoundMap) -> np.ndarray:
    """La frecuencia más fuerte de cada tramo, afinada entre dos k con una parábola en dB."""
    k = m.level.argmax(axis=1)
    inner = np.clip(k, 1, m.level.shape[1] - 2)
    rows = np.arange(len(k))
    a, b, c = m.level[rows, inner - 1], m.level[rows, inner], m.level[rows, inner + 1]
    bend = a - 2 * b + c
    shift = np.where((k == inner) & (bend < 0), 0.5 * (a - c) / np.where(bend == 0, 1, bend), 0.0)
    return (k + np.clip(shift, -0.5, 0.5)) * m.freqs[1]


__all__ = ["FLOOR", "Key", "SoundMap", "find_keys", "resample", "ridge", "sound_map"]
