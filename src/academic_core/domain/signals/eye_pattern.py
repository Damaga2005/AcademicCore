# SPDX-License-Identifier: MIT
"""El diagrama de ojo de una PAM de varios niveles con pulsos en coseno alzado, medido sobre las trazas."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def raised_cosine(t: np.ndarray, alpha: float) -> np.ndarray:
    """p(t) con T = 1, con sus dos límites escritos."""
    t = np.asarray(t, dtype=float)
    den = 1 - (2 * alpha * t) ** 2
    edge = np.abs(den) < 1e-9
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.sinc(t) * np.cos(np.pi * alpha * t) / den
    return np.where(edge, np.pi / 4 * np.sinc(1 / (2 * alpha)) if alpha else 0.0, p)


@dataclass(frozen=True)
class Eye:
    t: np.ndarray                                           # de −1 a 1, en símbolos
    traces: np.ndarray                                      # una por fila
    levels: np.ndarray
    opening: float                                          # el hueco vertical más pequeño en t = 0, sobre la distancia entre niveles
    width: float                                            # del último cruce antes de t = 0 al primero después, en símbolos, en el ojo más estrecho


def eye(count: int, alpha: float, noise: float = 0.0, traces: int = 120, seed: int = 5, span: int = 24) -> Eye:
    """``noise``: desviación típica, con los niveles a distancia 2."""
    if count < 2 or not 0 <= alpha <= 1:
        raise ValueError("Hacen falta dos niveles y α entre 0 y 1")
    rng = np.random.default_rng(seed)
    levels = 2.0 * np.arange(count) - count + 1
    a = levels[rng.integers(0, count, traces + 2 * span)]
    t = np.linspace(-1, 1, 81)
    shift = np.arange(-span, span + 1)
    pulse = raised_cosine(t[None, :] - shift[:, None], alpha)
    rows = np.stack([a[k:k + 2 * span + 1] @ pulse for k in range(traces)])
    if noise:
        # el ruido también pasa por el filtro del receptor: una muestra por símbolo, unidas con el mismo pulso
        w = rng.normal(0, noise, traces + 2 * span)
        rows = rows + np.stack([w[k:k + 2 * span + 1] @ pulse for k in range(traces)])
    sent = a[span:span + traces]
    middle = rows[:, 40]
    gaps = []
    for low, high in zip(levels, levels[1:], strict=False):
        under, over = middle[sent == low], middle[sent == high]
        if len(under) and len(over):
            gaps.append(float(over.min() - under.max()) / 2)
    before, after = -1.0, 1.0
    for cut in (levels[:-1] + levels[1:]) / 2:
        r, c = np.nonzero(((rows[:, :-1] - cut) * (rows[:, 1:] - cut) <= 0) & (rows[:, :-1] != rows[:, 1:]))
        y0, y1 = rows[r, c] - cut, rows[r, c + 1] - cut
        x = t[c] + (t[c + 1] - t[c]) * y0 / (y0 - y1)
        before, after = max(before, float(np.max(x[x < 0], initial=-1.0))), min(after, float(np.min(x[x > 0], initial=1.0)))
    return Eye(t, rows, levels, min(gaps, default=0.0), max(0.0, after - before))


__all__ = ["Eye", "eye", "raised_cosine"]
