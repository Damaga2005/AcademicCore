# SPDX-License-Identifier: MIT
"""BER exacta de M-QAM cuadrada y M-PSK con etiquetas Gray, en ruido blanco gaussiano y decidiendo el punto más cercano.

La fórmula habitual, SER/log₂M, supone que cada símbolo falla en un solo bit. Con poca señal no es así: en 64-QAM a 4 dB
se queda un 20 % corta. Aquí se suma la probabilidad de caer en cada región por los bits que cambian."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np


def _q(x: float) -> float:
    return 0.5 * math.erfc(x / math.sqrt(2))


def _different(i: int, j: int) -> int:
    """Bits distintos entre dos etiquetas Gray."""
    return ((i ^ (i >> 1)) ^ (j ^ (j >> 1))).bit_count()


def qam_ber(M: int, eb_n0: float) -> float:
    """``eb_n0`` en veces, no en dB. Cada eje es una PAM de √M niveles por su cuenta."""
    side = math.isqrt(M)
    if side * side != M or side & (side - 1) or side < 2:
        raise ValueError("M tiene que ser 4, 16, 64, 256…")
    if eb_n0 < 0:
        raise ValueError("Eb/N0 no puede ser negativa")
    k = int(math.log2(side))
    step = math.sqrt(6 * k / (M - 1) * eb_n0)                # media distancia entre niveles, en desviaciones típicas: d²=3kE_b/(M−1)·2/N0
    edges = [2 * i + 1 for i in range(side - 1)]             # umbrales con el nivel i en 2i
    total = 0.0
    for i in range(side):
        below = 0.0                                          # P(r < umbral)
        for j in range(side):
            upto = _q((2 * i - edges[j]) * step) if j < side - 1 else 1.0
            if j != i:
                total += (upto - below) * _different(i, j)
            below = upto
    return total / (side * k)


@lru_cache(maxsize=64)
def _nodes() -> tuple[np.ndarray, np.ndarray]:
    return np.polynomial.legendre.leggauss(200)


def psk_ber(M: int, eb_n0: float) -> float:
    """La fase recibida, integrada sector a sector."""
    if M < 2 or M & (M - 1):
        raise ValueError("M tiene que ser una potencia de dos")
    if eb_n0 < 0:
        raise ValueError("Eb/N0 no puede ser negativa")
    k = int(math.log2(M))
    g = k * eb_n0                                            # E_s/N0
    x, w = _nodes()

    def density(a: np.ndarray) -> np.ndarray:
        """La de la fase de 1 + ruido complejo."""
        c = math.sqrt(g) * np.cos(a)
        return math.exp(-g) / (2 * np.pi) + c / (2 * math.sqrt(np.pi)) * np.exp(-g * np.sin(a) ** 2) * (1 + np.vectorize(math.erf)(c))
    total = 0.0
    for j in range(1, M // 2 + 1):                           # a los dos lados por igual
        lo, hi = (2 * j - 1) * math.pi / M, min((2 * j + 1) * math.pi / M, math.pi)
        p = float(np.sum(w * density((hi - lo) / 2 * x + (hi + lo) / 2)) * (hi - lo) / 2)
        # con Gray los bits que cambian dependen del punto de partida: se promedia, a un lado y a otro
        bits = sum(_different(i, (i + j) % M) + _different(i, (i - j) % M) for i in range(M)) / M
        total += p * bits
    return total / k


def points(kind: str, M: int) -> tuple[np.ndarray, np.ndarray]:
    """Los símbolos, con energía media 1, y su etiqueta Gray. ``kind``: psk o qam."""
    gray = np.arange(M) ^ (np.arange(M) >> 1)
    if kind == "psk":
        turn = 0 if M == 2 else np.pi / M if M == 4 else 0
        return np.exp(1j * (2 * np.pi * np.arange(M) / M + turn)), gray
    side = math.isqrt(M)
    level = 2 * np.arange(side) - side + 1
    c = (level[:, None] + 1j * level[None, :]).ravel()
    return c / math.sqrt(2 * (M - 1) / 3), ((gray[:side, None] << int(math.log2(side))) | gray[None, :side]).ravel()


__all__ = ["points", "psk_ber", "qam_ber"]
