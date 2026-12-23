# SPDX-License-Identifier: MIT
"""Leer una DFT: longitud de la ventana, amplitudes y, si hay un multiplexor delante, la portadora y el tono."""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.windows import WindowKind, get_window_samples

#: Medio lóbulo principal en unidades de 1/L (de 1/(L+1) en la triangular).
FIRST_ZERO = {WindowKind.RECTANGULAR: 1, WindowKind.TRIANGULAR: 2, WindowKind.HANN: 2, WindowKind.HAMMING: 2, WindowKind.BLACKMAN: 3}


def _bad(text: str) -> SignalsError:
    return SignalsError(SignalsStatus.INVALID, text)


def fold(k: int, N: int) -> int:
    k %= N
    return min(k, N - k)


def zero_at(kind: WindowKind, m: int) -> int:
    """El cero número m, en unidades de 1/L: en la rectangular están en m/L, y en las demás el primero se retrasa."""
    return 2 * m if kind == WindowKind.TRIANGULAR else FIRST_ZERO[kind] + m - 1


@dataclass(frozen=True)
class Length:
    dk: int
    L: Fraction                                            # sin redondear
    lo: int                                                # la gráfica solo da el cero a ±1/2 de k
    hi: int


def length(N: int, dk: int, kind: WindowKind = WindowKind.RECTANGULAR, m: int = 1) -> Length:
    """L por la distancia dk de un pico a su cero número m."""
    if N < 2 or dk < 1 or m < 1:
        raise _bad("Hacen falta N, la distancia al cero y su número, positivos")
    c, less = zero_at(kind, m), kind == WindowKind.TRIANGULAR
    def at(d: Fraction) -> Fraction:
        return c * N / d - less
    return Length(dk, at(Fraction(dk)), max(1, math.ceil(at(dk + Fraction(1, 2)))), math.floor(at(dk - Fraction(1, 2))))


def gain(kind: WindowKind, L: int) -> float:
    """Σw[n]: lo que mide el espectro de la ventana en su máximo."""
    return math.fsum(get_window_samples(kind, L))


@dataclass(frozen=True)
class Mix:
    """Un mismo tono en F por todas las entradas de un multiplexor con portadora F1."""

    F: float
    F1: float | None
    rows: tuple[tuple[int, tuple[int, ...], float], ...]    # por entrada: k de sus picos leídos, y por cuánto se divide L (2 o 4)
    unseen: tuple[int, ...]                                 # k que tendrían que verse y no se han leído
    error: float                                            # lo que se aparta el peor pico, en unidades de k


def _lines(kinds: tuple[str, ...], F: float, F1: float | None) -> list[tuple[int, float, int]]:
    out = []
    for i, kind in enumerate(kinds):
        for v in {"base": (F,), "half": (0.5 - F,), "dsb": (F1 - F, F1 + F) if F1 is not None else ()}[kind]:
            v = abs(v) % 1
            out.append((i, min(v, 1 - v), 4 if kind == "dsb" else 2))
    return out


def halves(N: int, peaks: dict[int, float]) -> dict[int, float]:
    """Los picos entre 0 y N/2: k y N − k son el mismo, aunque en la gráfica bailen una muestra. Manda el de la izquierda."""
    out: dict[int, float] = {}
    for k in sorted(peaks, key=lambda k: (k % N > N / 2, k)):
        if all(abs(fold(k, N) - q) > 1 for q in out) or k % N <= N / 2:
            out[fold(k, N)] = peaks[k]
    return dict(sorted(out.items()))


def unmix(N: int, peaks: dict[int, float], kinds: tuple[str, ...], F: float | None = None, slack: float = 1.0) -> list[Mix]:
    """Todas las parejas (tono, portadora) que explican los picos {k: |Y|} con ``slack`` de margen en k. ``F``: el tono, si se sabe.

    Cada pico leído tiene que ser de alguna entrada, cada entrada tiene que tener al menos uno, y los dos de una modulada
    tienen que medir lo mismo (con un 10 % de margen)."""
    if any(k not in ("base", "dsb", "half") for k in kinds) or not kinds:
        raise _bad("Solo sé leer entradas sin modular, × cos(2πF₁n) o × cos(πn)")
    tall = {k / N: v for k, v in halves(N, peaks).items()}
    at = list(tall)
    if not at:
        raise _bad("Falta algún pico")
    moved = "dsb" in kinds
    tones = {F} if F is not None else {v for p in at for v in (p, 0.5 - p)} | {v for p in at for q in at if p < q for v in ((q - p) / 2, (p + q) / 2)}
    found: list[Mix] = []
    for tone in sorted(tones):
        if not 0 < tone < 0.5:
            continue
        carriers: list[float | None] = [None] if not moved else sorted({v for p in at for v in (p + tone, abs(p - tone), 1 - p - tone, *((p + q) / 2 for q in at if q > p)) if 0 < v < 0.5})
        for F1 in carriers:
            lines = _lines(kinds, tone, F1)
            owner: dict[float, int] = {}
            worst = 0.0
            for p in at:
                gap, i = min((abs(p - v) * N, i) for i, v, _d in lines)
                if gap > slack + 1e-6:
                    break
                owner[p] = i
                worst = max(worst, gap)
            else:
                if set(owner.values()) != set(range(len(kinds))):
                    continue
                pairs = [[tall[p] for p, j in owner.items() if j == i] for i in range(len(kinds))]
                if any(len(v) > 2 or min(v) < 0.9 * max(v) for v in pairs):
                    continue
                rows = tuple((i, tuple(sorted(round(p * N) for p, j in owner.items() if j == i)), 4 if kind == "dsb" else 2) for i, kind in enumerate(kinds))
                unseen = tuple(sorted({round(v * N) for _i, v, _d in lines if all(abs(v - p) * N > slack for p in at)}))
                found.append(Mix(tone, F1, rows, unseen, worst))
    # las que son la misma con un margen de una muestra se quedan en la que mejor ajusta
    out: list[Mix] = []
    for m in sorted(found, key=lambda m: (len(m.unseen), m.error)):
        if all(max(abs(m.F - o.F), abs((m.F1 or 0) - (o.F1 or 0))) * N > 2 * slack for o in out):
            out.append(_centred(m, N, kinds))
    return out


def _centred(m: Mix, N: int, kinds: tuple[str, ...]) -> Mix:
    """Con los dos picos de una modulada, F₁ es su punto medio: afina el valor sin fiarse de uno solo."""
    for i, ks, d in m.rows:
        if d == 4 and len(ks) == 2 and m.F1 is not None:
            mid = sum(ks) / 2 / N
            if abs(mid - m.F1) * N <= 2:
                return Mix(m.F, mid, m.rows, m.unseen, m.error)
    return m


__all__ = ["FIRST_ZERO", "Length", "Mix", "fold", "gain", "halves", "length", "unmix", "zero_at"]
