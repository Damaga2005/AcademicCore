# SPDX-License-Identifier: MIT
"""Códigos de línea: de los bits a los niveles, su espectro con bits al azar y el reloj.

Cada bit son dos medios bits, que es lo que distingue a todos los códigos de aquí. El espectro sale exacto para los que
no tienen memoria larga; HDB3 no lo tiene escrito y se estima."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from academic_core.domain.signals.errors import SignalsError, SignalsStatus

#: id, nombre.
CODES = (("nrz_unipolar", "NRZ unipolar"), ("nrz_polar", "NRZ polar"), ("nrzi", "NRZI"), ("rz_unipolar", "RZ unipolar"), ("rz_polar", "RZ polar"), ("ami", "AMI (bipolar NRZ)"), ("ami_rz", "AMI con retorno a cero"),
         ("hdb3", "HDB3"), ("manchester", "Manchester"), ("manchester_diff", "Manchester diferencial"))
_NAMES = dict(CODES)


def hdb3(bits: Sequence[int]) -> list[int]:
    """AMI en el que cuatro ceros seguidos se cambian por 000V o B00V, con las violaciones alternando de signo."""
    out: list[int] = []
    last, zeros, since = -1, 0, 0                           # último pulso, ceros seguidos y pulsos desde la última violación
    for b in bits:
        if b:
            last = -last
            out.append(last)
            zeros, since = 0, since + 1
            continue
        out.append(0)
        zeros += 1
        if zeros == 4:
            if since % 2:                                   # impar: 000V, con el signo del último pulso
                out[-1] = last
            else:                                           # par: B00V
                last = -last
                out[-4] = out[-1] = last
            zeros = since = 0
    return out


def undo_hdb3(levels: Sequence[int]) -> list[int]:
    out, last, where = [], 0, -9
    for n, v in enumerate(levels):
        out.append(1 if v else 0)
        if v and v == last:                                 # violación: ella y el pulso de tres antes, si lo hay, eran ceros
            out[n] = 0
            if where == n - 3:
                out[n - 3] = 0
        if v:
            last, where = v, n
    return out


def halves(bits: Sequence[int], code: str) -> np.ndarray:
    """Los niveles de cada medio bit, para A = 1."""
    if code not in _NAMES:
        raise SignalsError(SignalsStatus.INVALID, "No conozco ese código de línea")
    if any(b not in (0, 1) for b in bits):
        raise SignalsError(SignalsStatus.INVALID, "Los bits son ceros y unos")
    b = np.array(list(bits), dtype=int)
    n = len(b)
    out = np.zeros(2 * n)
    if code == "nrz_unipolar":
        out[:] = np.repeat(b, 2)
    elif code == "nrz_polar":
        out[:] = np.repeat(2 * b - 1, 2)
    elif code == "nrzi":                                    # el 1 cambia de nivel, el 0 no; se parte de −A
        out[:] = np.repeat(-np.cumprod(1 - 2 * b), 2)
    elif code == "rz_unipolar":
        out[::2] = b
    elif code == "rz_polar":
        out[::2] = 2 * b - 1
    elif code in ("ami", "ami_rz"):
        signs = b * -np.cumprod(1 - 2 * b)                  # el primer 1, positivo
        out[::2] = signs
        if code == "ami":
            out[1::2] = signs
    elif code == "hdb3":
        out[:] = np.repeat(hdb3(b.tolist()), 2)
    elif code == "manchester":                              # IEEE 802.3: el 1 sube a mitad de bit y el 0 baja
        out[::2], out[1::2] = 1 - 2 * b, 2 * b - 1
    else:                                                   # diferencial: siempre cambia a mitad, y al principio solo con el 0
        level = -1
        for i, v in enumerate(b.tolist()):
            level = level if v else -level
            out[2 * i] = level
            level = -level
            out[2 * i + 1] = level
    return out


@dataclass(frozen=True)
class Spectrum:
    f: np.ndarray                                           # en múltiplos de Rb
    density: np.ndarray                                     # S(f)·Rb/A², a los dos lados de f = 0
    lines: tuple[tuple[float, float], ...]                  # (f/Rb ≥ 0, potencia de esa raya y su simétrica, sobre A²)
    exact: bool


def spectrum(code: str, f: np.ndarray) -> Spectrum:
    """Con bits independientes y tan probables el 0 como el 1."""
    f = np.asarray(f, dtype=float)
    whole, half = np.sinc(f) ** 2, np.sinc(f / 2) ** 2
    swing = np.sin(np.pi * f) ** 2
    lines: tuple[tuple[float, float], ...] = ()
    top = float(np.max(np.abs(f))) if f.size else 0.0
    if code == "nrz_unipolar":
        s, lines = whole / 4, ((0.0, 0.25),)
    elif code in ("nrz_polar", "nrzi"):
        s = whole
    elif code == "rz_unipolar":
        s = half / 16
        lines = ((0.0, 1 / 16), *((float(n), float(np.sinc(n / 2) ** 2) / 8) for n in range(1, int(top) + 1, 2)))
    elif code == "rz_polar":
        s = half / 4
        # media nula: sin rayas
    elif code == "ami":
        s = whole * swing
    elif code == "ami_rz":
        s = half * swing / 4
    elif code in ("manchester", "manchester_diff"):
        s = half * np.sin(np.pi * f / 2) ** 2
    elif code == "hdb3":
        return Spectrum(f, _estimated(code, f), (), False)
    else:
        raise SignalsError(SignalsStatus.INVALID, "No conozco ese código de línea")
    return Spectrum(f, s, lines, True)


def _estimated(code: str, f: np.ndarray, blocks: int = 1500, size: int = 64, seed: int = 7) -> np.ndarray:
    """Promedio de |X(f)|² de muchos trozos de una secuencia al azar, siempre la misma."""
    bits = np.random.default_rng(seed).integers(0, 2, blocks * size)
    levels = halves(bits, code).reshape(blocks, 2 * size)
    kernel = np.exp(-2j * np.pi * np.outer(f, (np.arange(2 * size) + 0.5) / 2))
    X = np.sinc(f / 2)[:, None] / 2 * (kernel @ levels.T)
    return np.mean(np.abs(X) ** 2, axis=1) / size


def longest_still(levels: np.ndarray) -> float:
    """Los bits seguidos que pasan como mucho sin un cambio de nivel, que es con lo que se engancha el reloj."""
    where = np.flatnonzero(np.diff(levels)) + 1
    ends = np.concatenate([[0], where, [len(levels)]])
    return float(np.max(np.diff(ends))) / 2


__all__ = ["CODES", "Spectrum", "halves", "hdb3", "longest_still", "spectrum", "undo_hdb3"]
