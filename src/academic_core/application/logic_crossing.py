# SPDX-License-Identifier: MIT
"""De un reloj a otro (UI-11): qué avisos llegan, cuáles se pierden y cuánto tardan, según cómo se pasen.

Si la señal cambia demasiado cerca del flanco del otro reloj, el primer biestable puede quedarse con lo viejo o con lo nuevo: aquí se siguen
las dos posibilidades siempre. Que tarde más de un ciclo en decidirse es cosa de la probabilidad (``seq.metaestabilidad``), no de este módulo."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from fractions import Fraction
from math import ceil

from academic_core.errors import ValidationError

WAYS = (("pulse", "Un pulso de un ciclo"), ("toggle", "Cambiar de nivel en cada aviso"), ("hand", "Pedir y esperar respuesta"))
MAX_AT, MAX_STATES, MAX_EDGES = 24, 4000, 600


@dataclass(frozen=True)
class Link:
    way: str = "pulse"
    ta: str = "10"                                          # periodo del reloj que avisa
    tb: str = "25"                                          # y del que escucha
    off: str = "4"                                          # primer flanco del que escucha
    setup: str = "1"
    hold: str = "1"
    stages: int = 2
    at: str = "1, 5, 9"                                     # ciclos en que se avisa


def _num(text: str, what: str, zero: bool = True) -> Fraction:
    t = text.strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,7}(\.\d{1,4})?", t) or not zero and not Fraction(t):
        raise ValidationError(f"{what}: escribe un número" + (" mayor que 0." if not zero else "."))
    return Fraction(t)


@dataclass(frozen=True)
class _Data:
    way: str
    ta: Fraction
    tb: Fraction
    off: Fraction
    setup: Fraction
    hold: Fraction
    stages: int
    at: tuple[int, ...]


def read(x: Link) -> _Data:
    d = _Data(x.way, _num(x.ta, "Periodo de A", False), _num(x.tb, "Periodo de B", False), _num(x.off, "Primer flanco de B"), _num(x.setup, "Setup"), _num(x.hold, "Hold"), x.stages, ())
    if d.way not in dict(WAYS):
        raise ValidationError("Esa manera de pasar avisos no está.")
    if d.setup + d.hold >= min(d.ta, d.tb):
        raise ValidationError("Setup y hold juntos tienen que ser menores que los dos periodos.")
    if d.off >= d.tb:
        raise ValidationError("El primer flanco de B cae antes de un periodo suyo.")
    if not 2 <= d.stages <= 4:
        raise ValidationError("El sincronizador tiene de 2 a 4 biestables.")
    parts = [p for p in re.split(r"[\s,;]+", x.at) if p]
    if not parts or not all(re.fullmatch(r"\d{1,3}", p) for p in parts):
        raise ValidationError("Avisos: escribe en qué ciclos de A, como 1, 5, 9.")
    at = tuple(sorted({int(p) for p in parts}))
    if len(at) > MAX_AT:
        raise ValidationError(f"Caben {MAX_AT} avisos.")
    return replace(d, at=at)


@dataclass(frozen=True)
class _State:
    """Lo que hay en los biestables y lo que ha pasado."""

    line: int                                               # la señal que cruza
    moved: Fraction | None                                  # cuándo cambió
    there: tuple[int, ...]                                  # sincronizador de B, el primero delante
    back: tuple[int, ...]                                   # el de la vuelta, en A
    answered: Fraction | None                               # cuándo cambió la respuesta
    sent: tuple[Fraction, ...] = ()
    busy: tuple[Fraction, ...] = ()                         # avisos dados mientras aún esperaba respuesta
    got: tuple[Fraction, ...] = ()


def _seen(d: _Data, value: int, moved: Fraction | None, t: Fraction) -> tuple[int, ...]:
    """Lo que puede quedarse un biestable que mira en ``t``: (lo nuevo, lo viejo) si cambia demasiado cerca."""
    if moved is None or t > moved and t - moved >= d.setup:
        return (value,)
    if t == moved and not d.setup + d.hold:
        return (1 - value,)
    return value, 1 - value


def _after(d: _Data, moved: Fraction, last: Fraction | None) -> bool:
    """La señal cambia en ``moved``, y el otro ha mirado un poco antes, en ``last``: aún puede quedarse con lo nuevo."""
    return last is not None and (moved - last < d.hold or moved == last and d.setup + d.hold > 0)


def _listen(d: _Data, s: _State, t: Fraction, last_a: Fraction | None) -> list[_State]:
    """Flanco de B."""
    out = []
    for v in _seen(d, s.line, s.moved, t):
        there = (v, *s.there[:-1])
        new, old = there[-1], s.there[-1]
        hit = new != old if d.way == "toggle" else new > old
        n = replace(s, there=there, got=(*s.got, t) if hit else s.got)
        if d.way == "hand" and new != old:
            n = replace(n, answered=t)
            out.append(n)
            if t != last_a and _after(d, t, last_a):
                out.append(replace(n, back=(new, *n.back[1:])))
        else:
            out.append(n)
    return out


def _tell(d: _Data, s: _State, k: int, t: Fraction, last_b: Fraction | None) -> list[_State]:
    """Flanco de A número ``k``."""
    ask = k in d.at
    ways = [s]
    line = s.line
    if d.way == "hand":
        seen = s.back[-1]
        ways = [replace(s, back=(v, *s.back[:-1])) for v in _seen(d, s.there[-1], s.answered, t)]
        if ask:
            free = not s.line and not seen
            ways = [replace(x, sent=(*x.sent, t)) if free else replace(x, busy=(*x.busy, t)) for x in ways]
            line = 1 if free else line
        if s.line and seen:
            line = 0
    else:
        if ask:
            ways = [replace(s, sent=(*s.sent, t))]
        line = int(ask) if d.way == "pulse" else s.line ^ ask
    if line == s.line:
        return ways
    out = []
    for x in ways:
        n = replace(x, line=line, moved=t)
        out.append(n)
        if _after(d, t, last_b):
            out.append(replace(n, there=(line, *n.there[1:])))
    return out


def _edges(d: _Data) -> list[tuple[Fraction, int, int]]:
    """Los flancos en orden: (cuándo, 0 si es de B y 1 si es de A, número). Si coinciden, B mira antes de que A cambie."""
    end = (d.at[-1] + 1) * d.ta + (d.stages + 2) * d.tb
    if d.way == "hand":
        end += 2 * (d.stages + 2) * (d.ta + d.tb)
    na, nb = int(end / d.ta) + 1, int((end - d.off) / d.tb) + 1
    if na + nb > MAX_EDGES:
        raise ValidationError("Son demasiados ciclos para dibujarlos: junta los avisos o acerca los periodos.")
    return sorted([(d.off + k * d.tb, 0, k) for k in range(nb)] + [(k * d.ta, 1, k) for k in range(na)])


def _start(d: _Data) -> _State:
    zero = (0,) * d.stages
    return _State(0, None, zero, zero, None)


@dataclass(frozen=True)
class Trace:
    """Lo que pasa si, en la duda, siempre se queda con lo nuevo o siempre con lo viejo."""

    state: _State
    waves: tuple[tuple[str, tuple[tuple[Fraction, int], ...]], ...]     # señal y sus cambios
    doubts: tuple[Fraction, ...]                            # flancos en que no se sabe
    end: Fraction


@dataclass(frozen=True)
class Result:
    data: _Data
    sent: int                                               # avisos que salen
    least: int                                              # los que llegan, en el peor y en el mejor caso
    most: int
    busy: int                                               # los que no salen, a lo más, por estar esperando
    slowest: Fraction | None                                # lo que más tarda uno, si llegan todos
    cases: int
    traces: tuple[Trace, Trace] = field(default=())         # con lo nuevo y con lo viejo


def _trace(d: _Data, edges, new: bool) -> Trace:
    s, last = _start(d), {0: None, 1: None}
    changes: dict[str, list[tuple[Fraction, int]]] = {}
    doubts = []

    def note(name: str, t: Fraction, v: int) -> None:
        row = changes.setdefault(name, [(Fraction(0), 0)])
        if row[-1][1] != v:
            row.append((t, v))
    hits: list[Fraction] = []
    for t, side, k in edges:
        options = _tell(d, s, k, t, last[0]) if side else _listen(d, s, t, last[1])
        if len(options) > 1:
            fresh = t if len({(x.there[0], x.back[0]) for x in options}) > 1 else None
            # si el cambio llega después de mirar, la duda es del flanco anterior
            doubts.append(last[0] if side and options[0].line != s.line and fresh is not None and d.way != "hand" and last[0] is not None else t)
        # en _tell, la primera opción es quedarse con lo que ya había mirado
        s = options[-1] if side and options[0].line != s.line and new else options[0] if new or side and options[0].line != s.line else options[-1]
        last[side] = t
        note("line", t, s.line)
        for i, v in enumerate(s.there):
            note(f"b{i + 1}", t, v)
        for i, v in enumerate(s.back):
            note(f"a{i + 1}", t, v)
        if not side:
            fell = bool(hits) and hits[-1] != t
            if len(s.got) > len(hits):
                hits.append(t)
                note("out", t, 1)
            elif fell:
                note("out", t, 0)
    end = edges[-1][0]
    return Trace(s, tuple((k, tuple(v)) for k, v in changes.items()), tuple(dict.fromkeys(doubts)), end)


def run(x: Link) -> Result:
    d = read(x)
    edges = _edges(d)
    states, last = {_start(d)}, {0: None, 1: None}
    for t, side, k in edges:
        states = {n for s in states for n in (_tell(d, s, k, t, last[0]) if side else _listen(d, s, t, last[1]))}
        last[side] = t
        if len(states) > MAX_STATES:
            raise ValidationError("Hay demasiadas maneras de que acabe: prueba con menos avisos.")
    counts = [len(s.got) for s in states]
    whole = all(len(s.got) == len(s.sent) for s in states)
    slow = max((g - a for s in states for a, g in zip(s.sent, s.got, strict=True)), default=None) if whole else None
    return Result(d, max(len(s.sent) for s in states), min(counts), max(counts), max(len(s.busy) for s in states), slow, len(states), (_trace(d, edges, True), _trace(d, edges, False)))


def hold_for(d: _Data) -> int:
    """Ciclos de A que tiene que aguantar la señal para que B la vea seguro, caiga como caiga."""
    return ceil((d.tb + d.setup + d.hold) / d.ta)


# -- varios bits a la vez -----------------------------------------------------------------------
def gray(n: int) -> int:
    return n ^ n >> 1


def misread(a: int, b: int) -> tuple[int, ...]:
    """Lo que se puede leer mientras un número pasa de ``a`` a ``b``, si cada bit que cambia puede verse ya nuevo o todavía viejo."""
    moving = [k for k in range(max(a, b).bit_length()) if (a ^ b) >> k & 1]
    out = {a}
    for k in moving:
        out |= {v ^ 1 << k for v in out}
    return tuple(sorted(out))


EXAMPLES = (
    ("De rápido a lento", Link()),
    ("Con cambio de nivel", Link(way="toggle")),
    ("Con respuesta", Link(way="hand", at="1, 5, 30")),
    ("De lento a rápido", Link(ta="25", tb="10", off="3", at="1, 2, 4")),
)

__all__ = ["EXAMPLES", "Link", "Result", "Trace", "WAYS", "gray", "hold_for", "misread", "read", "run"]
