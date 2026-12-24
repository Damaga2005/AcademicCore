# SPDX-License-Identifier: MIT
"""Reparto de bandas al multiplexar en frecuencia: qué ocupa cada señal, la f_m mínima, los márgenes y cómo se recupera.

Todo son intervalos con extremos racionales en la circunferencia de longitud f_m. Un canal puede llevar portadora fija en
hercios, fija en F = f/f_m, o quedar libre para que el reparto lo coloque. Que dos bandas se toquen no es solapamiento.

Si la portadora cae justo en f_m/2, cos(2πf₀n/f_m) = cos(πn): las copias de +f₀ y de −f₀ son la misma y no se pisan."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations

from academic_core.domain.signals.errors import SignalsError, SignalsStatus

#: base: sin modular; half: × cos(πn); dsb: × cos; am: con portadora; usb y lsb: una sola banda lateral.
KINDS = ("base", "dsb", "half", "am", "usb", "lsb")
MOVED = ("dsb", "am", "usb", "lsb")
MOST = 6
ZERO = Fraction(0)


def _bad(text: str) -> SignalsError:
    return SignalsError(SignalsStatus.INVALID, text)


@dataclass(frozen=True)
class Channel:
    B: Fraction
    kind: str = "base"
    carrier: Fraction | None = None                       # en hercios, o en F si ``relative``; None: donde quepa
    relative: bool = False

    @property
    def below(self) -> Fraction:
        return ZERO if self.kind == "usb" else self.B

    @property
    def above(self) -> Fraction:
        return ZERO if self.kind == "lsb" else self.B

    @property
    def width(self) -> Fraction:
        """Lo que ocupa entre 0 y f_m/2."""
        return self.B if self.kind in ("base", "half") else self.below + self.above


@dataclass(frozen=True)
class Overlap:
    first: int
    second: int                                            # el mismo índice si es consigo mismo
    lo: Fraction
    hi: Fraction


@dataclass(frozen=True)
class Plan:
    carriers: tuple[Fraction, ...]                         # en hercios; 0 en banda base y f_m/2 con cos(πn)
    overlaps: tuple[Overlap, ...]
    room: tuple[tuple[Fraction, Fraction] | None, ...]     # de dónde a dónde puede ir cada portadora con las demás quietas
    placed: bool                                           # ¿han cabido las libres?


def _check(channels: tuple[Channel, ...]) -> None:
    if not channels:
        raise _bad("Falta al menos una señal")
    if len(channels) > MOST:
        raise _bad(f"Como mucho {MOST} señales")
    for c in channels:
        if c.kind not in KINDS:
            raise _bad(f"No conozco la modulación «{c.kind}»")
        if c.B <= 0:
            raise _bad("El ancho de banda tiene que ser positivo")
        if c.carrier is not None and c.carrier < 0:
            raise _bad("La portadora no puede ser negativa")


def _place(c: Channel, fm: Fraction) -> Fraction | None:
    if c.kind == "base":
        return ZERO
    if c.kind == "half":
        return fm / 2
    return None if c.carrier is None else c.carrier * fm if c.relative else c.carrier


def _side(c: Channel, at: Fraction, fm: Fraction | None = None) -> tuple[Fraction, Fraction]:
    """Lo que ocupa en frecuencias de 0 a f_m/2."""
    if fm is not None and 2 * at == fm and c.kind in MOVED:
        return at - c.B, at
    if c.kind == "base":
        return ZERO, c.B
    if c.kind == "half":
        return at - c.B, at
    return at - c.below, at + c.above


def _packed(channels: tuple[Channel, ...], fm: Fraction, guard: Fraction) -> tuple[list[Fraction], bool]:
    """Coloca las libres, cada una en el primer hueco; si en el orden escrito no caben, en otro."""
    fixed = [_place(c, fm) for c in channels]
    loose = [i for i, p in enumerate(fixed) if p is None]
    taken = sorted(_side(c, p, fm) for c, p in zip(channels, fixed, strict=True) if p is not None)
    gaps, at = [], ZERO
    for lo, hi in taken:
        if lo > at:
            gaps.append((at, lo - guard))
        at = max(at, hi + guard)
    gaps.append((at, fm / 2))
    if not any(c.kind == "half" for c in channels):
        gaps[-1] = (at, fm / 2)
    first: list[Fraction] | None = None
    for order in permutations(loose):
        left, out, fits = [list(g) for g in gaps], list(fixed), True
        for i in order:
            c = channels[i]
            hole = next((g for g in left if g[1] - g[0] >= c.width), None)
            if hole is None:
                fits = False
                hole = left[-1]
            out[i] = hole[0] + c.below
            hole[0] += c.width + guard
        if fits:
            return out, True                               # type: ignore[return-value]
        first = first or out                               # type: ignore[assignment]
    return first or list(fixed), not loose                 # type: ignore[return-value,arg-type]


def pieces(c: Channel, at: Fraction, fm: Fraction | None) -> list[tuple[Fraction, Fraction]]:
    """Las bandas del canal en todo el eje, una por réplica de X(f) desplazada. Sin f_m, solo ±portadora."""
    if c.kind == "base":
        return [(-c.B, c.B)]
    if c.kind == "half" or c.kind in ("dsb", "am") and fm is not None and 2 * at == fm:
        return [(at - c.B, at + c.B)]
    return [(at - c.below, at + c.above), (-at - c.above, -at + c.below)]


def _wrapped(rows, fm: Fraction | None) -> list[tuple[Fraction, Fraction, int, int]]:
    """Con las réplicas cada f_m que asoman entre −f_m/2 y f_m/2."""
    if fm is None:
        return [(lo, hi, i, j) for i, j, lo, hi in rows]
    out = []
    for i, j, lo, hi in rows:
        first, last = -((hi + fm / 2) // fm), -((lo - fm / 2) // fm)
        if last - first > 200:
            raise _bad("La banda es demasiado ancha para esa frecuencia de muestreo")
        for k in range(int(first), int(last) + 1):
            if lo + k * fm < fm / 2 and hi + k * fm > -fm / 2:
                out.append((lo + k * fm, hi + k * fm, i, j * 1000 + k + 500))
    return out


def clashes(channels: tuple[Channel, ...], carriers, fm: Fraction | None) -> tuple[Overlap, ...]:
    """Dónde se pisan, entre −f_m/2 y f_m/2 (o en todo el eje si no se muestrea)."""
    rows = [(i, j, lo, hi) for i, (c, at) in enumerate(zip(channels, carriers, strict=True)) for j, (lo, hi) in enumerate(pieces(c, at, fm))]
    seen = _wrapped(rows, fm)
    found: dict[tuple[int, int], list[tuple[Fraction, Fraction]]] = {}
    for n, (a, b, i, r) in enumerate(seen):
        for c, d, j, s in seen[n + 1:]:
            lo, hi = max(a, c), min(b, d)
            if fm is not None:
                lo, hi = max(lo, -fm / 2), min(hi, fm / 2)
            if lo < hi and (i, r) != (j, s):
                found.setdefault((min(i, j), max(i, j)), []).append((lo, hi))
    out = []
    for (i, j), spans in sorted(found.items()):
        for lo, hi in _joined(spans):
            out.append(Overlap(i, j, lo, hi))
    return tuple(out)


def _joined(spans) -> list[tuple[Fraction, Fraction]]:
    out: list[tuple[Fraction, Fraction]] = []
    for lo, hi in sorted(spans):
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def plan(channels: tuple[Channel, ...], fm: Fraction, guard: Fraction = ZERO) -> Plan:
    _check(channels)
    if fm <= 0:
        raise _bad("La frecuencia de muestreo tiene que ser positiva")
    if any(c.kind in MOVED and c.carrier is not None and _place(c, fm) > fm / 2 for c in channels):        # type: ignore[operator]
        raise _bad("Una portadora pasa de f_m/2: en discreto equivale a f_m menos ella. Escríbela por debajo de f_m/2")
    carriers, placed = _packed(channels, fm, guard)
    sides = [_side(c, p, fm) for c, p in zip(channels, carriers, strict=True)]
    room: list = []
    for i, c in enumerate(channels):
        if c.kind not in MOVED:
            room.append(None)
            continue
        mid = (sides[i][0] + sides[i][1]) / 2
        others = [s for j, s in enumerate(sides) if j != i]
        lo = max([s[1] + guard for s in others if (s[0] + s[1]) / 2 <= mid], default=ZERO)
        hi = min([s[0] - guard for s in others if (s[0] + s[1]) / 2 > mid], default=fm / 2)
        room.append((lo + c.below, hi - c.above) if hi - lo >= c.width else None)
    return Plan(tuple(carriers), clashes(channels, carriers, fm), tuple(room), placed)


def works(channels: tuple[Channel, ...], fm: Fraction, guard: Fraction = ZERO) -> bool:
    if sum(c.B if 2 * (_place(c, fm) or 0) == fm else c.width for c in channels) + (len(channels) - 1) * guard > fm / 2:
        return False
    try:
        p = plan(channels, fm, guard)
    except SignalsError:
        return False
    if not p.placed or p.overlaps:
        return False
    sides = sorted(_side(c, a, fm) for c, a in zip(channels, p.carriers, strict=True))
    return all(b[0] - a[1] >= guard for a, b in zip(sides, sides[1:], strict=False))


def rates(channels: tuple[Channel, ...], guard: Fraction = ZERO) -> tuple[Fraction | None, Fraction | None]:
    """La f_m más baja con la que ninguna se pisa, y desde cuál valen todas; None si no las hay. Solo se separan si con la
    primera alguna portadora cae justo en f_m/2: un poco por encima ya se pisa.

    Los bordes son rectas en f_m; la mínima está donde el hueco entre dos bordes es justo lo que ocupan algunas libres."""
    _check(channels)
    if sum(c.kind == "base" for c in channels) > 1 or sum(c.kind == "half" for c in channels) > 1:
        return None, None
    channels = tuple(Channel(c.B, "half") if c.relative and c.carrier == Fraction(1, 2) and c.kind in MOVED else c for c in channels)
    rights, lefts, loose = [(ZERO, ZERO)], [(Fraction(1, 2), guard)], []        # (pendiente, valor) de cada borde
    for c in channels:
        if c.kind == "base":
            rights.append((ZERO, c.B + guard))
            lefts.append((ZERO, -c.B))
        elif c.kind == "half":
            lefts.append((Fraction(1, 2), -c.B))
        elif c.carrier is None:
            loose.append(c.width + guard)
        else:
            a, b = (c.carrier, ZERO) if c.relative else (ZERO, c.carrier)
            lefts.append((a, b - c.below))
            rights.append((a, b + c.above + guard))
    sums = {ZERO}
    for w in loose:
        sums |= {s + w for s in sums}
    tries = set()
    for a, b in rights:
        for p, q in lefts:
            if p != a:
                tries |= {(b + s - q) / (p - a) for s in sums}
    tries |= {2 * c.carrier for c in channels if c.carrier is not None and not c.relative}
    first = None
    for fm in sorted(t for t in tries if t > 0):
        if works(channels, fm, guard):
            first = first or fm
            if works(channels, fm * Fraction(1000001, 1000000), guard):
                return first, fm
    return first, None


def least_rate(channels: tuple[Channel, ...], guard: Fraction = ZERO) -> Fraction | None:
    return rates(channels, guard)[0]


def widest(channels: tuple[Channel, ...], fm: Fraction, guard: Fraction = ZERO) -> Fraction | None:
    """El mayor ancho al que recortar todas (las más estrechas se quedan igual) para que quepan con esa f_m."""
    def cut(B: Fraction) -> tuple[Channel, ...]:
        return tuple(Channel(min(c.B, B), c.kind, c.carrier, c.relative) for c in channels)
    top = max(c.B for c in channels)
    if works(channels, fm, guard):
        return top
    lo, hi = ZERO, top
    if not works(cut(top / 2 ** 20), fm, guard):
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if works(cut(mid), fm, guard) else (lo, mid)
    near = (lo + hi) / 2
    short = near.limit_denominator(10 ** 6)
    return short if abs(short - near) < Fraction(1, 10 ** 12) * top and works(cut(short), fm, guard) else lo


@dataclass(frozen=True)
class Recovery:
    """Multiplicar por ``cos`` a la portadora, ganancia y filtro paso bajo hasta ``pass_to``, con lo demás desde ``stop_from``."""

    gain: int
    pass_to: Fraction
    stop_from: Fraction | None                             # None: no queda nada que quitar
    alone: Fraction | None = None                          # lo mismo si antes un paso banda deja solo ese canal


def recovery(channels: tuple[Channel, ...], carriers, i: int, fm: Fraction | None) -> Recovery:
    c, at = channels[i], carriers[i]
    still = c.kind == "half" or c.kind != "base" and (not at or fm is not None and 2 * at == fm)       # cos(πn) y cos(0) no reparten en dos
    moves = (ZERO,) if c.kind == "base" or still else (at, -at)
    turn = at if still else ZERO
    rows = []
    for j, (d, p) in enumerate(zip(channels, carriers, strict=True)):
        for q, (lo, hi) in enumerate(pieces(d, p, fm)):
            for by in moves:
                rows.append((j * 10 + q, int(by > 0), lo + by - turn, hi + by - turn))
    near = {False: None, True: None}
    wanted = [ZERO - c.B, c.B] if c.kind not in ("usb", "lsb") else None
    for lo, hi, j, _r in _wrapped(rows, fm):
        own = j // 10 == i and (lo == wanted[0] and hi == wanted[1] if wanted else (lo, hi) in ((ZERO, c.B), (-c.B, ZERO)))
        if own:
            continue
        edge = ZERO if lo < 0 < hi else min(abs(lo), abs(hi))
        for mine in {False, j // 10 == i}:
            near[mine] = edge if near[mine] is None else min(near[mine], edge)
    if fm is not None:
        near = {k: None if v is not None and v >= fm / 2 else v for k, v in near.items()}
    if still:
        return Recovery(1 if c.kind not in ("usb", "lsb") else 2, c.B, near[False], near[True])
    return Recovery({"base": 1, "half": 1, "dsb": 2, "am": 2, "usb": 4, "lsb": 4}[c.kind], c.B, near[False], near[True])


__all__ = ["KINDS", "MOST", "MOVED", "Channel", "Overlap", "Plan", "Recovery", "clashes", "least_rate", "pieces", "plan", "rates", "recovery", "widest", "works"]
