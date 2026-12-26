# SPDX-License-Identifier: MIT
"""Cambiar la velocidad de muestreo por L/M: el filtro que hace falta, medido, y las muestras nuevas."""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.window_measure import window

MOST = 60000


@dataclass(frozen=True)
class Change:
    L: int
    M: int
    fast: float                                             # fm·L, donde trabaja el filtro
    keep: float                                             # hasta aquí pasa, en Hz
    stop: float                                             # desde aquí atenúa
    h: np.ndarray                                           # con ganancia L
    beta: float

    def gain(self, f: np.ndarray) -> np.ndarray:
        """|H(f)|/L en las frecuencias dadas."""
        n = np.arange(len(self.h)) - (len(self.h) - 1) / 2
        out = np.empty(len(f))
        for i in range(0, len(f), 64):                      # por tandas, para no llenar la memoria
            out[i:i + 64] = np.abs(np.cos(2 * np.pi / self.fast * np.outer(f[i:i + 64], n)) @ self.h) / self.L
        return out

    def spectrum(self) -> tuple[np.ndarray, np.ndarray]:
        """|H|/L en una rejilla fina, con al menos 8 puntos por lóbulo."""
        size = 8 << len(self.h).bit_length()
        return np.arange(size // 2 + 1) * self.fast / size, np.abs(np.fft.rfft(self.h, size)) / self.L


def ratio(old: float, new: float) -> tuple[int, int]:
    """El L/M más simple que lleva una velocidad a la otra."""
    r = Fraction(str(new)) / Fraction(str(old))
    return r.numerator, r.denominator


def design(fm: float, L: int, M: int, keep: float, atten: float) -> Change:
    """Paso bajo de Kaiser, de fase lineal: pasa hasta ``keep`` y atenúa ``atten`` dB desde la mitad de la velocidad menor."""
    if L < 1 or M < 1:
        raise SignalsError(SignalsStatus.INVALID, "L y M tienen que ser enteros positivos")
    fast, stop = fm * L, min(fm, fm * L / M) / 2
    if not 0 < keep < stop:
        raise SignalsError(SignalsStatus.INVALID, "La banda que se conserva tiene que ser menor que la mitad de la velocidad más baja")
    need = atten + 1.0                                      # la fórmula de Kaiser se queda a veces corta por unas décimas
    beta = 0.1102 * (need - 8.7) if need > 50 else 0.5842 * (need - 21) ** 0.4 + 0.07886 * (need - 21) if need > 21 else 0.0
    half = math.ceil(max(1.0, (need - 7.95) / (2.285 * 2 * math.pi * (stop - keep) / fast)) / 2)
    size = 2 * half + 1
    if size > MOST:
        raise SignalsError(SignalsStatus.INVALID, f"Harían falta {size} coeficientes: deja más sitio entre la banda y la mitad de la velocidad menor, o elige velocidades con un cociente más simple")
    n = np.arange(size) - half
    cut = (keep + stop) / fast
    h = cut * np.sinc(cut * n) * window("kaiser", size, beta)
    return Change(L, M, fast, keep, stop, h * L / np.sum(h), beta)


def resample(x: np.ndarray, c: Change) -> np.ndarray:
    """Solo las cuentas que hacen falta: cada muestra nueva usa una de cada L del filtro. El retardo, descontado."""
    x = np.asarray(x, dtype=float)
    half = (len(c.h) - 1) // 2
    count = -(-len(x) * c.L // c.M)
    reach = half // c.L + 1
    padded = np.concatenate([np.zeros(reach + 1), x, np.zeros(reach + 1)])
    out = np.empty(count)
    for phase in range(min(c.L, count)):                    # las muestras con la misma fase comparten coeficientes
        rows = np.arange(phase, count, c.L)
        at = rows * c.M                                     # en la rejilla rápida
        near = at // c.L
        k = np.arange(-reach, reach + 1)
        tap = half + (at[0] - (near[0] + k) * c.L)
        ok = (tap >= 0) & (tap < len(c.h))
        out[rows] = padded[near[:, None] + k[ok] + reach + 1] @ c.h[tap[ok]]
    return out


def folded(f: float, fm: float) -> float:
    """Dónde aparece una frecuencia al muestrear a ``fm``."""
    r = math.fmod(abs(f), fm)
    return min(r, fm - r)


__all__ = ["Change", "design", "folded", "ratio", "resample"]
