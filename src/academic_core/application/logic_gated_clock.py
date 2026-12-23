# SPDX-License-Identifier: MIT
"""Parar un reloj sin romperlo (UI-11): qué sale de una puerta AND, de una OR o de un latch con una AND según cuándo cambie el permiso."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.errors import ValidationError

GATES = (("and", "Solo una AND"), ("or", "Solo una OR"), ("latch", "Latch y AND"))
MAX_CHANGES, MAX_CYCLES = 24, 40


@dataclass(frozen=True)
class Gated:
    period: Fraction
    end: Fraction
    enable: tuple[tuple[Fraction, int], ...]
    held: tuple[tuple[Fraction, int], ...]                  # lo que guarda el latch
    out: tuple[tuple[Fraction, int], ...]
    whole: int                                              # flancos de subida de pulsos enteros
    cut: tuple[Fraction, ...]                               # subidas o bajadas fuera de sitio
    wanted: int                                             # flancos en que el permiso estaba dado


def _num(text: str, what: str) -> Fraction:
    t = text.strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,6}(\.\d{1,3})?", t):
        raise ValidationError(f"{what}: escribe un número.")
    return Fraction(t)


def _level(changes, t: Fraction) -> int:
    """El valor justo después de ``t``."""
    return next((v for at, v in reversed(changes) if at <= t), 0)


def gated(kind: str, period: str, changes: str) -> Gated:
    """El permiso empieza en 0 y cambia en cada instante de ``changes``. El reloj sube en 0, T, 2T…"""
    if kind not in dict(GATES):
        raise ValidationError("Esa manera de parar el reloj no está.")
    t = _num(period, "Periodo")
    if not t:
        raise ValidationError("Periodo: escribe un número mayor que 0.")
    times = [_num(p, "Cambios del permiso") for p in re.split(r"[;\s]+", changes.strip()) if p]
    if not times or len(times) > MAX_CHANGES:
        raise ValidationError(f"Cambios del permiso: escribe de 1 a {MAX_CHANGES} instantes, como 12; 47; 63.")
    if any(b <= a for a, b in zip(times, times[1:], strict=False)):
        raise ValidationError("Cambios del permiso: van en orden y sin repetir.")
    cycles = int(times[-1] / t) + 3
    if cycles > MAX_CYCLES:
        raise ValidationError(f"Son más de {MAX_CYCLES} ciclos: acerca los cambios o alarga el periodo.")
    end, half = cycles * t, t / 2
    enable = ((Fraction(0), 0), *((at, (k + 1) % 2) for k, at in enumerate(times)))
    clock = lambda at: int(at % t < half)  # noqa: E731
    points = sorted({k * half for k in range(2 * cycles)} | set(times) | {Fraction(0)})
    held, out, now = [(Fraction(0), 0)], [], 0
    for at in points:
        en, ck = _level(enable, at), clock(at)
        if not ck:                                          # el latch deja pasar con el reloj a 0
            now = en
        elif at % t == 0 and at:                            # si el permiso cambia justo en la subida, se queda lo de antes
            now = next((v for x, v in reversed(enable) if x < at), 0)
        if held[-1][1] != now:
            held.append((at, now))
        v = {"and": ck & en, "or": ck | (1 - en), "latch": ck & now}[kind]
        if not out or out[-1][1] != v:
            out.append((at, v))
    # una subida solo vale en un flanco del reloj, y una bajada, medio periodo después
    wrong = tuple(at for at, v in out[1:] if at % t != (0 if v else half))
    ups = [(k, at) for k, (at, v) in enumerate(out) if v and (k or kind != "or")]
    whole = sum(at % t == 0 and (k + 1 == len(out) or out[k + 1][0] % t == half) for k, at in ups)
    wanted = sum(next((v for x, v in reversed(enable) if x < k * t), 0) for k in range(1, cycles))
    return Gated(t, end, enable, tuple(held), tuple(out), whole, wrong, wanted)


__all__ = ["GATES", "Gated", "gated"]
