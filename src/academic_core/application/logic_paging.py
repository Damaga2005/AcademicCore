# SPDX-License-Identifier: MIT
"""Memoria virtual (UI-11): traducir direcciones con la tabla de páginas y la TLB, y qué página se quita cuando no caben.

La traducción se comprueba contra ``domain.digital.jerarquia_memoria``, que solo tiene TLB en orden de llegada y no quita páginas."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from academic_core.application.logic_cache import number
from academic_core.errors import ValidationError

MAX_REFS, MAX_FRAMES = 64, 10
RULES = (("fifo", "FIFO: la que entró antes"), ("lru", "LRU: la que hace más que no se usa"), ("opt", "Óptimo: la que más tardará en usarse"), ("clock", "Reloj: segunda oportunidad"))


def _power(v: int) -> bool:
    return v > 0 and not v & (v - 1)


# -- qué página se quita -----------------------------------------------------------------------
@dataclass(frozen=True)
class Step:
    page: int
    fault: bool
    frames: tuple[int | None, ...]
    out: int | None                                         # la que se quita
    used: tuple[bool, ...] = ()                             # reloj: el bit de usada
    hand: int = -1                                          # reloj: el marco que se mirará primero la próxima vez


def replace_pages(refs: tuple[int, ...], count: int, rule: str) -> tuple[Step, ...]:
    if not refs or len(refs) > MAX_REFS:
        raise ValidationError(f"Escribe de 1 a {MAX_REFS} páginas, en el orden en que se piden.")
    if not 1 <= count <= MAX_FRAMES:
        raise ValidationError(f"Los marcos van de 1 a {MAX_FRAMES}.")
    frames: list[int | None] = [None] * count
    came, last, used, hand, out = {}, {}, [False] * count, 0, []
    for k, p in enumerate(refs):
        fault, gone = p not in frames, None
        if fault:
            if None in frames:
                at = frames.index(None)
                if rule == "clock":
                    hand = (at + 1) % count
            elif rule == "clock":
                while used[hand]:
                    used[hand] = False
                    hand = (hand + 1) % count
                at, hand = hand, (hand + 1) % count
            else:
                later = refs[k + 1:]
                key = {"fifo": lambda i: came[frames[i]], "lru": lambda i: last[frames[i]],
                       "opt": lambda i: (-(later.index(frames[i]) if frames[i] in later else MAX_REFS), came[frames[i]])}[rule]
                at = min(range(count), key=key)
            gone, frames[at] = frames[at], p
            came[p] = k
        last[p] = k
        used[frames.index(p)] = True
        out.append(Step(p, fault, tuple(frames), gone, tuple(used) if rule == "clock" else (), hand if rule == "clock" else -1))
    return tuple(out)


def faults(refs: tuple[int, ...], count: int, rule: str) -> int:
    return sum(s.fault for s in replace_pages(refs, count, rule))


def compare(refs: tuple[int, ...], most: int = 7) -> list[tuple[int, dict[str, int]]]:
    """Fallos de cada norma según los marcos que haya."""
    top = min(MAX_FRAMES, max(most, 1), len(set(refs)) + 1)
    return [(n, {r: faults(refs, n, r) for r, _t in RULES}) for n in range(1, top + 1)]


def odd(table: list[tuple[int, dict[str, int]]]) -> list[tuple[str, int]]:
    """Con más marcos, más fallos (anomalía de Bélády): la norma y los marcos en que pasa."""
    return [(r, b[0]) for r, _t in RULES for a, b in zip(table, table[1:]) if b[1][r] > a[1][r]]


def pages(text: str) -> tuple[int, ...]:
    out = tuple(number(x) for x in re.split(r"[\s,;]+", text.strip()) if x)
    if not out:
        raise ValidationError("Escribe las páginas en orden, separadas por comas.")
    return out


# -- traducir ------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Space:
    page: int = 4096                                        # direcciones por página
    virtual: int = 16                                       # bits
    physical: int = 15
    table: str = "0→5, 1→2, 3→7, 4→0"
    tlb: int = 2
    policy: str = "lru"

    @property
    def low(self) -> int:
        return self.page.bit_length() - 1


@dataclass(frozen=True)
class Look:
    where: int
    page: int
    low: int
    tlb: bool                                               # estaba en la TLB
    frame: int | None                                       # None: fallo de página
    real: int | None
    held: tuple[tuple[int, int], ...]                       # la TLB después, la que se quitará antes la primera


def table_of(s: Space) -> dict[int, int]:
    """«0→5, 1→2» (también 0:5 o 0-5): página y marco. Las que no salen no están en memoria."""
    out: dict[int, int] = {}
    for x in (x.strip() for x in re.split(r"[,;\n]+", s.table) if x.strip()):
        m = re.fullmatch(r"(\w+)\s*(?:→|->|:|=|-)\s*(\w+)", x)
        if m is None:
            raise ValidationError(f"«{x[:20]}» no se entiende. Se escribe página→marco: 0→5, 1→2.")
        p, f = number(m[1]), number(m[2])
        if p in out:
            raise ValidationError(f"La página {p} está dos veces.")
        if p >> max(0, s.virtual - s.low) or f >> max(0, s.physical - s.low):
            raise ValidationError(f"{x}: las páginas van de 0 a {(1 << s.virtual - s.low) - 1}, y los marcos, de 0 a {(1 << s.physical - s.low) - 1}.")
        out[p] = f
    return out


def check(s: Space) -> Space:
    if not _power(s.page) or s.page < 2:
        raise ValidationError("El tamaño de página tiene que ser una potencia de 2.")
    if not s.low < s.virtual <= 64 or not s.low < s.physical <= 64:
        raise ValidationError(f"Con páginas de {s.page}, las direcciones tienen que tener más de {s.low} bits, y como mucho 64.")
    if not 1 <= s.tlb <= 16:
        raise ValidationError("La TLB tiene de 1 a 16 sitios.")
    return s


def translate(s: Space, wanted: tuple[int, ...]) -> tuple[Look, ...]:
    check(s)
    table, held, out = table_of(s), [], []
    if not wanted or len(wanted) > MAX_REFS:
        raise ValidationError(f"Escribe de 1 a {MAX_REFS} direcciones.")
    for a in wanted:
        if a >> s.virtual:
            raise ValidationError(f"La dirección {a} (0x{a:X}) no cabe en {s.virtual} bits.")
        p, low = divmod(a, s.page)
        got = next((x for x in held if x[0] == p), None)
        if got and s.policy == "lru":
            held.remove(got)
            held.append(got)
        frame = got[1] if got else table.get(p)
        if not got and frame is not None:
            held.append((p, frame))
            del held[:-s.tlb]
        out.append(Look(a, p, low, got is not None, frame, None if frame is None else frame * s.page + low, tuple(held)))
    return tuple(out)


def told(s: Space, k: Look) -> str:
    start = f"0x{k.where:X} es la página {k.page}, posición {k.low}. "
    if k.frame is None:
        return start + "No está en la TLB ni en la tabla: fallo de página. La trae el sistema operativo del disco."
    return start + (f"Está en la TLB: marco {k.frame}." if k.tlb else f"No está en la TLB; la tabla dice marco {k.frame}, y se apunta en la TLB.") + f" Dirección real: {k.frame}·{s.page} + {k.low} = {k.real} (0x{k.real:X})."


def table_size(s: Space, entry: int) -> tuple[int, int]:
    """(entradas, bytes) de una tabla de un solo nivel."""
    n = 1 << s.virtual - s.low
    return n, n * entry


def levels(s: Space, entry: int) -> tuple[int, ...]:
    """Cómo se reparte el número de página en varios niveles si cada trozo de tabla ocupa una página."""
    each = (s.page // entry).bit_length() - 1
    if each < 1:
        raise ValidationError("En una página tienen que caber al menos dos entradas de la tabla.")
    left, out = s.virtual - s.low, []
    while left > 0:
        out.insert(0, min(each, left))
        left -= each
    return tuple(out)


def average(looks: tuple[Look, ...], tlb: Decimal, memory: Decimal, walks: int = 1) -> Decimal | None:
    """Tiempo medio de los accesos que no fallan: la TLB siempre, la memoria una vez y, si no estaba en la TLB, además la tabla."""
    fine = [k for k in looks if k.frame is not None]
    if not fine:
        return None
    return tlb + memory + Decimal(sum(not k.tlb for k in fine)) / len(fine) * walks * memory


STRINGS = (
    ("La del libro", "7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1", 3),
    ("Más marcos, más fallos", "1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5", 3),
    ("Un bucle que no cabe", "1, 2, 3, 4, 1, 2, 3, 4, 1, 2, 3, 4", 3),
    ("De examen", "1, 2, 3, 4, 2, 1, 5, 6, 2, 1, 2, 3, 7, 6, 3, 2, 1, 2, 3, 6", 4),
)
SPACES = (
    ("Páginas de 4 K", Space(), "0x0123, 0x1ABC, 0x0FFF, 0x3010, 0x1000, 0x2004"),
    ("Páginas pequeñas", Space(16, 8, 7, "0→3, 1→1, 2→6, 5→0", 2, "fifo"), "0x05, 0x12, 0x07, 0x2F, 0x51, 0x08, 0x33"),
)

__all__ = ["Look", "MAX_FRAMES", "RULES", "SPACES", "STRINGS", "Space", "Step", "average", "check", "compare", "faults", "levels", "odd", "pages", "replace_pages", "table_of", "table_size", "told", "translate"]
