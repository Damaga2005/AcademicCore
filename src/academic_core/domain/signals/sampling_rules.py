# SPDX-License-Identifier: MIT
"""Muestreo de tonos y de bandas: dónde cae cada frecuencia, qué f_m valen y cuánto deforma el convertidor D/A."""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Folded:
    F: Fraction | float                                    # f/f_m
    seen: Fraction | float                                 # entre 0 y 1/2
    turned: bool                                           # el espectro queda del revés: la fase cambia de signo
    folds: int                                             # cuántas veces ha rebotado en 0 o en 1/2


def fold(f, fm) -> Folded:
    F = f / fm
    folds = math.floor(2 * F) if 2 * F != math.floor(2 * F) or not F else math.ceil(2 * F) - 1
    rest = F - math.floor(F)
    turned = rest > Fraction(1, 2)
    return Folded(F, 1 - rest if turned else rest, turned, folds)


def valid_rates(lo: Fraction, hi: Fraction, most: int = 50) -> list[tuple[int, Fraction, Fraction | None]]:
    """(n, f_m desde, hasta) con las que las réplicas de la banda real de lo a hi no se pisan; el último hasta es None, sin límite."""
    out = []
    top = min(most, math.floor(hi / (hi - lo)))
    for n in range(top, 0, -1):
        low, high = 2 * hi / n, 2 * lo / (n - 1) if n > 1 else None
        if high is None or low <= high:
            out.append((n, low, high))
    return out


def droop(f, fm, order: int) -> float:
    """|P(f)|/P(0) del D/A: 0, ideal; 1, retenedor sinc(f/f_m); 2, interpolación lineal sinc²(f/f_m)."""
    v = float(f / fm)
    return abs(1.0 if not v else math.sin(math.pi * v) / (math.pi * v)) ** order


__all__ = ["Folded", "droop", "fold", "valid_rates"]
