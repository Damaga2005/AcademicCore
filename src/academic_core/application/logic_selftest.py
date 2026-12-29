# SPDX-License-Identifier: MIT
"""El circuito que se prueba solo (BIST, UI-11): un registro realimentado inventa las entradas (LFSR) y otro resume las salidas en una firma (MISR).

El paso de los dos registros es el de ``domain.digital.test_consumo_pipe``. Se sigue cada avería hasta la firma: así se ve cuáles no llega a
descubrir el generador y cuáles sí cambian la salida pero dejan la misma firma."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from academic_core.application import logic_faults as F
from academic_core.domain.digital.test_consumo_pipe import paso_lfsr
from academic_core.errors import ValidationError

MAX_WIDTH, MAX_CYCLES = 12, 2000
SIGNS = (4, 8, 16)
_UP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_DOWN = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


# -- el polinomio: x^n + … ; el término x^i es la toma del bit i --------------------------------
def poly(taps: int, width: int) -> str:
    terms = [f"x{str(i).translate(_UP)}" if i > 1 else "x" if i else "1" for i in range(width, -1, -1) if i == width or taps >> i & 1]
    return " + ".join(terms)


def taps_of(text: str) -> tuple[int, int]:
    """(tomas, bits) de «x^4 + x + 1» o «x⁴ + x + 1»."""
    flat = re.sub(r"[\s^]", "", text.lower().translate(_DOWN))
    powers = []
    for term in flat.split("+"):
        m = re.fullmatch(r"x(\d*)|1", term)
        if m is None:
            raise ValidationError("El polinomio se escribe así: x^4 + x + 1.")
        powers.append(0 if term == "1" else int(m[1] or 1))
    width = max(powers)
    if len(set(powers)) != len(powers):
        raise ValidationError("Hay un término repetido en el polinomio.")
    if not 2 <= width <= 16:
        raise ValidationError("El polinomio va de grado 2 a 16.")
    if 0 not in powers:
        raise ValidationError("Al polinomio le falta el + 1: sin él, el registro se vacía.")
    return sum(1 << p for p in powers if p != width), width


def period(taps: int, width: int, seed: int = 1) -> int:
    seen = {seed}
    s, n = paso_lfsr(seed, taps, width), 1
    limit = 1 << width
    while s != seed and n <= limit:
        if s in seen:
            return 0
        seen.add(s)
        s, n = paso_lfsr(s, taps, width), n + 1
    return n if s == seed else 0


@lru_cache(maxsize=32)
def full(width: int) -> int:
    """Las tomas con menos términos que recorren todos los valores menos el 0."""
    for few in (1, 3, 5):
        for taps in range(1, 1 << width, 2):
            if (taps >> 1).bit_count() == few and period(taps, width) == (1 << width) - 1:
                return taps
    raise ValidationError("No hay polinomio de ese grado.")


# -- el ensayo -------------------------------------------------------------------------------
@dataclass(frozen=True)
class Turn:
    state: int
    row: int                                                # la fila de la tabla que se prueba
    outs: str
    signature: int                                          # tras este ciclo
    new: tuple[F.Group, ...]                                # lo que se nota por primera vez


@dataclass(frozen=True)
class Run:
    width: int
    taps: int
    period: int
    sign: int                                               # bits de la firma
    turns: tuple[Turn, ...]
    signature: int
    missed: tuple[F.Group, ...]                             # nunca cambian la salida en este ensayo
    masked: tuple[F.Group, ...]                             # la cambian, pero la firma acaba igual

    def seen(self) -> list[int]:
        """Cuántas averías se han notado tras cada ciclo."""
        out, total = [], 0
        for t in self.turns:
            total += sum(len(g.faults) for g in t.new)
            out.append(total)
        return out


def usual(s: F.Study) -> dict:
    """Con qué empezar: el generador más corto que llega a todas las entradas y el ciclo entero."""
    width = max(2, len(s.circuit.inputs))
    return {"poly": poly(full(width), width), "seed": "1", "cycles": str(min(MAX_CYCLES, (1 << width) - 1)), "sign": next(x for x in SIGNS if x >= min(16, max(8, len(s.good))))}


def run(s: F.Study, text: str, seed: str, cycles: str, sign: int) -> Run:
    taps, width = taps_of(text)
    n, outs = len(s.circuit.inputs), len(s.good)
    if width < n:
        raise ValidationError(f"El generador tiene que tener al menos {n} bits, uno por entrada: grado {n} o más.")
    if width > MAX_WIDTH:
        raise ValidationError(f"El generador llega hasta grado {MAX_WIDTH}.")
    if not re.fullmatch(r"\s*[01]+\s*", seed) or not 0 < int(seed, 2) < 1 << width:
        raise ValidationError(f"El valor inicial son hasta {width} bits, y no todos 0: del 0 no saldría.")
    if not re.fullmatch(r"\s*\d{1,5}\s*", cycles) or not 1 <= int(cycles) <= MAX_CYCLES:
        raise ValidationError(f"Los ciclos van de 1 a {MAX_CYCLES}.")
    if sign not in SIGNS or sign < outs:
        raise ValidationError(f"La firma tiene que tener al menos {outs} bits, uno por salida.")
    word = lambda o, m: "".join(str(x >> m & 1) for x in o)  # noqa: E731
    key, state, signature, turns = full(sign), int(seed, 2), 0, []
    left = list(s.groups)
    for _ in range(int(cycles)):
        m = state >> (width - n)                            # los primeros bits van a las entradas
        signature = paso_lfsr(signature, key, sign) ^ int(word(s.good, m), 2)
        new = tuple(g for g in left if g.seen >> m & 1)
        left = [g for g in left if not g.seen >> m & 1]
        turns.append(Turn(state, m, word(s.good, m), signature, new))
        state = paso_lfsr(state, taps, width)
    masked = []
    for t in turns:
        for g in t.new:                                     # la firma es lineal: basta seguir la diferencia, que tiene que acabar en 0
            wrong = 0
            for u in turns:
                wrong = paso_lfsr(wrong, key, sign) ^ (int(word(g.outs, u.row), 2) ^ int(u.outs, 2))
            if not wrong:
                masked.append(g)
    return Run(width, taps, period(taps, width, int(seed, 2)), sign, tuple(turns), signature, tuple(left), tuple(masked))


__all__ = ["MAX_CYCLES", "Run", "SIGNS", "Turn", "full", "period", "poly", "run", "taps_of", "usual"]
