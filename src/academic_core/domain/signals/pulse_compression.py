# SPDX-License-Identifier: MIT
"""Encontrar un pulso conocido entre ruido con el filtro adaptado: qué forma conviene y cuántas veces se acierta."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from academic_core.domain.signals.errors import SignalsError, SignalsStatus

#: id, nombre.
PULSES = (("rect", "Rectangular"), ("barker", "Barker de 13"), ("mls", "Pseudoaleatoria de 31"), ("chirp", "Barrido (chirp)"))
_BARKER = (1, 1, 1, 1, 1, -1, -1, 1, 1, -1, 1, -1, 1)


def _mls() -> list[int]:
    """Registro de 5 etapas, x⁵ + x² + 1."""
    state, out = [1, 0, 0, 0, 0], []
    for _ in range(31):
        out.append(1 - 2 * state[-1])
        state = [state[4] ^ state[1], *state[:-1]]
    return out


def pulse(name: str, size: int) -> np.ndarray:
    """De unas ``size`` muestras y amplitud 1: las codificadas repiten cada chip un número entero de veces."""
    if name not in dict(PULSES):
        raise SignalsError(SignalsStatus.INVALID, "No conozco ese pulso")
    if not 2 <= size <= 4096:
        raise SignalsError(SignalsStatus.INVALID, "El pulso va de 2 a 4096 muestras")
    if name == "rect":
        return np.ones(size)
    if name == "chirp":                                     # de 0 a fm/4
        n = np.arange(size)
        return np.cos(np.pi * 0.25 * n * n / size)
    code = _BARKER if name == "barker" else _mls()
    return np.repeat(np.array(code, dtype=float), max(1, round(size / len(code))))


@dataclass(frozen=True)
class Shape:
    energy: float
    width: float                                            # ancho del pico a mitad de altura, en muestras
    side: float                                             # el lóbulo lateral más alto, en dB bajo el pico


def measure(s: np.ndarray) -> Shape:
    r = np.correlate(s, s, "full")
    mid = len(s) - 1
    a = np.abs(r[mid:]) / r[mid]
    i = int(np.argmax(a < 0.5)) if np.any(a < 0.5) else len(a)
    half = i - 1 + (a[i - 1] - 0.5) / (a[i - 1] - a[i]) if i < len(a) else float(len(a)) - 0.5 / max(a[-1], 1e-12)
    turn = np.flatnonzero((a[1:-1] <= a[:-2]) & (a[1:-1] < a[2:])) + 1
    side = float(np.max(a[turn[0]:])) if len(turn) else 0.0
    return Shape(float(np.sum(s * s)), float(2 * half), float(-20 * np.log10(side)) if side > 0 else float("inf"))


def correlate(received: np.ndarray, s: np.ndarray) -> np.ndarray:
    """La salida del filtro adaptado, con el índice puesto en el retardo."""
    size = 1 << (len(received) + len(s)).bit_length()
    return np.fft.irfft(np.fft.rfft(received, size) * np.conj(np.fft.rfft(s, size)), size)[:len(received) - len(s) + 1]


def hits(s: np.ndarray, delay: int, room: int, sigma: float, near: int, runs: int = 400, seed: int = 3) -> tuple[float, float]:
    """De cada 1, cuántas veces el máximo cae a ``near`` muestras o menos: con el filtro adaptado y mirando la mayor muestra."""
    rng = np.random.default_rng(seed)
    y = rng.normal(0, sigma, (runs, room))
    y[:, delay:delay + len(s)] += s
    size = 1 << (room + len(s)).bit_length()
    z = np.fft.irfft(np.fft.rfft(y, size, axis=1) * np.conj(np.fft.rfft(s, size)), size, axis=1)[:, :room - len(s) + 1]
    raw = np.argmax(np.abs(y), axis=1)
    return float(np.mean(np.abs(np.argmax(z, axis=1) - delay) <= near)), float(np.mean((raw >= delay) & (raw < delay + len(s))))


__all__ = ["PULSES", "Shape", "correlate", "hits", "measure", "pulse"]
