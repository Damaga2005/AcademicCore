# SPDX-License-Identifier: MIT
"""Interrupciones (UI-11): quién se atiende en cada momento, lo que espera cada una y lo peor que puede llegar a esperar.

El motor (``jerarquia_memoria.simular_interrupciones``) solo tiene el caso sin anidar; las pruebas comparan los dos. Los tiempos son fracciones exactas."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from fractions import Fraction
from math import ceil, floor

from academic_core.errors import ValidationError

MAX_SOURCES, MAX_CALLS = 8, 300


@dataclass(frozen=True)
class Source:
    name: str
    prio: int                                               # 0 es la que más manda
    lasts: str                                              # lo que tarda su rutina
    comes: str                                              # «cada 20», «cada 20 desde 5» o «3, 12, 30»
    limit: str = ""                                         # plazo; vacío, el periodo
    on: bool = True


@dataclass(frozen=True)
class Set:
    sources: tuple[Source, ...]
    nested: bool = True                                     # una más prioritaria corta a la que se atiende
    enter: str = "0"                                        # guardar el estado
    leave: str = "0"                                        # y recuperarlo
    until: str = "60"


def number(text: str, what: str, zero: bool = True) -> Fraction:
    t = text.strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,9}(\.\d{1,6})?", t) or not zero and not Fraction(t):
        raise ValidationError(f"{what}: escribe un número" + (" mayor que 0." if not zero else ", como 5 o 2,5."))
    return Fraction(t)


def arrivals(s: Source) -> tuple[Fraction | None, tuple[Fraction, ...]]:
    """(periodo, primeras llegadas)."""
    where = f"Llegadas de {s.name}"
    if m := re.fullmatch(r"\s*cada\s+(\S+)(?:\s+desde\s+(\S+))?\s*", s.comes, re.I):
        return number(m[1], where, zero=False), (number(m[2], where) if m[2] else Fraction(0),)
    # «2,5» es un número y «3, 12» son dos; «3,12,30», tres
    parts = [y for x in re.split(r"[;\s]+", re.sub(r",(\s|$)", " ", s.comes)) for y in (x.split(",") if x.count(",") > 1 else [x]) if y]
    if not parts:
        raise ValidationError(f"{where}: escribe cuándo llega, como 3; 12; 30, o cada 20.")
    return None, tuple(sorted({number(x, where) for x in parts}))


def check(q: Set) -> None:
    names = [s.name.strip() for s in q.sources]
    if not names or len(names) > MAX_SOURCES:
        raise ValidationError(f"Tiene que haber de 1 a {MAX_SOURCES} interrupciones.")
    if "" in names or len(set(names)) != len(names):
        raise ValidationError("Cada interrupción necesita un nombre distinto.")
    for s in q.sources:
        if not 0 <= s.prio <= 99:
            raise ValidationError(f"Prioridad de {s.name}: va de 0 a 99, y la 0 es la que más manda.")


def _times(q: Set) -> tuple[Fraction, Fraction]:
    return number(q.enter, "Al entrar"), number(q.leave, "Al salir")


@dataclass(frozen=True)
class Piece:
    """Un rato seguido de CPU."""

    who: int                                                # −1, el programa principal
    start: Fraction
    end: Fraction


@dataclass(frozen=True)
class Call:
    who: int
    asked: Fraction
    start: Fraction | None = None                           # cuando empieza la rutina, ya guardado el estado
    end: Fraction | None = None                             # cuando se vuelve; None si no acaba a tiempo de verse
    lost: bool = False                                      # llegó con otra igual todavía esperando
    cuts: int = 0                                           # veces que la cortan


@dataclass(frozen=True)
class Event:
    at: Fraction
    what: str                                               # ask, lost, start, cut, back o end
    who: int
    other: int = -1                                         # a quién corta, o quién sigue mandando


@dataclass(frozen=True)
class Show:
    pieces: tuple[Piece, ...]
    calls: tuple[Call, ...]
    events: tuple[Event, ...]
    until: Fraction


def play(q: Set) -> Show:
    """Lo que pasa de 0 a ``until``. Cada interrupción tiene un solo aviso: si vuelve a pedir antes de que la atiendan, esa petición se pierde."""
    check(q)
    into, out = _times(q)
    until = number(q.until, "Hasta", zero=False)
    asks: list[tuple[Fraction, int]] = []
    long = [number(s.lasts, f"Duración de {s.name}", zero=False) for s in q.sources]
    for i, s in enumerate(q.sources):
        every, first = arrivals(s)
        if not s.on:
            continue
        if every is None:
            asks += [(t, i) for t in first if t < until]
        else:
            n = ceil((until - first[0]) / every)
            if n > MAX_CALLS:
                raise ValidationError(f"{s.name} llega {n} veces: acorta hasta cuándo se mira.")
            asks += [(first[0] + k * every, i) for k in range(max(0, n))]
    if len(asks) > MAX_CALLS:
        raise ValidationError(f"Son {len(asks)} llegadas y caben {MAX_CALLS}: acorta hasta cuándo se mira.")
    asks.sort(key=lambda x: (x[0], q.sources[x[1]].prio, x[1]))
    calls = [Call(i, t) for t, i in asks]
    rank = lambda k: (q.sources[calls[k].who].prio, calls[k].who)  # noqa: E731
    waits: list[int] = []
    stack: list[list] = []                                  # [llamada, lo que le queda]
    pieces: list[Piece] = []
    events: list[Event] = []
    now, k = Fraction(0), 0
    while now < until:
        while k < len(calls) and calls[k].asked <= now:
            c = calls[k]
            if any(calls[w].who == c.who for w in waits):
                calls[k] = replace(c, lost=True)
                events.append(Event(c.asked, "lost", c.who))
            else:
                waits.append(k)
                events.append(Event(c.asked, "ask", c.who, calls[stack[-1][0]].who if stack else -1))
            k += 1
        best = min(waits, key=rank, default=None)
        if best is not None and (not stack or q.nested and q.sources[calls[best].who].prio < q.sources[calls[stack[-1][0]].who].prio):
            waits.remove(best)
            if stack:
                cut = stack[-1][0]
                calls[cut] = replace(calls[cut], cuts=calls[cut].cuts + 1)
            events.append(Event(now, "cut" if stack else "start", calls[best].who, calls[stack[-1][0]].who if stack else -1))
            stack.append([best, into + long[calls[best].who] + out])
        soon = calls[k].asked if k < len(calls) else until
        if not stack:
            nxt = min(soon, until)
            pieces.append(Piece(-1, now, nxt))
        else:
            c, left = stack[-1]
            nxt = min(soon, until, now + left)
            done = into + long[calls[c].who] + out - left
            if calls[c].start is None and done + nxt - now >= into:
                calls[c] = replace(calls[c], start=now + into - done)
            pieces.append(Piece(calls[c].who, now, nxt))
            stack[-1][1] -= nxt - now
            if not stack[-1][1]:
                stack.pop()
                calls[c] = replace(calls[c], end=nxt)
                events.append(Event(nxt, "end", calls[c].who, calls[stack[-1][0]].who if stack else -1))
        now = nxt
    joined: list[Piece] = []
    for p in pieces:
        if joined and joined[-1].who == p.who and joined[-1].end == p.start and not any(e.at == p.start and e.what in ("start", "cut", "end") for e in events):
            joined[-1] = replace(joined[-1], end=p.end)
        elif p.end > p.start:
            joined.append(p)
    return Show(tuple(joined), tuple(calls), tuple(events), until)


# -- lo peor que puede pasar -------------------------------------------------------------------
@dataclass(frozen=True)
class Worst:
    who: int
    time: Fraction | None                                   # desde que pide hasta que acaba; None si puede no haber acabado cuando vuelve a pedir
    limit: Fraction
    fits: bool
    block: Fraction                                         # lo que puede estorbar una menos prioritaria
    steps: tuple[str, ...]


def said(v: Fraction | int, digits: int = 3) -> str:
    text = f"{float(v):.{digits}f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


def worst(q: Set) -> tuple[Worst, ...]:
    """Tiempo de respuesta en el peor caso, con todas periódicas y cada una con su prioridad.

    Anidando: R = C + Σ ⌈R/T⌉·C de las más prioritarias. Sin anidar, primero hay que dejar acabar a la que esté."""
    check(q)
    into, out = _times(q)
    live = [i for i, s in enumerate(q.sources) if s.on]
    every, cost, limit = {}, {}, {}
    for i in live:
        s = q.sources[i]
        t, _first = arrivals(s)
        if t is None:
            raise ValidationError(f"{s.name} no llega cada cierto tiempo: para el peor caso hacen falta los periodos.")
        every[i], cost[i] = t, number(s.lasts, f"Duración de {s.name}", zero=False) + into + out
        limit[i] = number(s.limit, f"Plazo de {s.name}", zero=False) if s.limit.strip() else t
        if limit[i] > t:
            raise ValidationError(f"Plazo de {s.name}: no puede pasar de {said(t)}, que es cuando vuelve a pedir.")
    if len({q.sources[i].prio for i in live}) != len(live):
        raise ValidationError("Para el peor caso, cada interrupción necesita su propia prioridad.")
    out_: list[Worst] = []
    for i in live:
        over = [k for k in live if q.sources[k].prio < q.sources[i].prio]
        block = Fraction(0) if q.nested else max((cost[k] for k in live if q.sources[k].prio > q.sources[i].prio), default=Fraction(0))
        if sum(cost[k] / every[k] for k in (*over, i)) > 1:
            out_.append(Worst(i, None, limit[i], False, block, ("Entre ella y las que mandan más piden más tiempo del que hay.",)))
            continue
        # sin anidar, la que estorba entró un instante antes: la que llega justo al quedar libre ya no se adelanta
        up = q.nested or block > 0
        name = "R" if q.nested else "Espera"
        base = cost[i] if q.nested else block
        w, steps = base if q.nested else base + sum(cost[k] for k in over), []
        head = said(base)
        steps.append(f"{name} = {said(w)}" + ("" if q.nested else f": {said(block)} de la que ya esté y una de cada más prioritaria" if over else ": lo que le quede a la que ya esté"))
        while True:
            times = {k: _before(w, every[k], up) for k in over}
            new = base + sum(times[k] * cost[k] for k in over)
            if over:
                parts = " + ".join((f"⌈{said(w)}/{said(every[k])}⌉" if up else f"(⌊{said(w)}/{said(every[k])}⌋ + 1)") + f"·{said(cost[k])}" for k in over)
                steps.append(f"{name} = {head} + {parts} = {said(new)}")
            if new == w or new + (0 if q.nested else cost[i]) > every[i]:
                w = new
                break
            w = new
        total: Fraction | None = w if q.nested else w + cost[i]
        if not q.nested:
            steps.append(f"R = {said(w)} + {said(cost[i])} = {said(total)}")
            whole = _later(i, over, block, every, cost) if total <= every[i] else total
            if whole != total:
                steps.append("Pero una petición posterior puede tardar más" + ("." if whole is None else f": {said(whole)}."))
            total = whole
        if total is None or total > every[i]:
            total = None
            steps.append(f"Puede seguir sin acabar cuando vuelve a pedir, a los {said(every[i])}.")
        out_.append(Worst(i, total, limit[i], total is not None and total <= limit[i], block, tuple(steps)))
    return tuple(out_)


def _before(w: Fraction, t: Fraction, up: bool) -> int:
    """Peticiones hasta ``w`` de una que llega cada ``t``. Con ``up``, la que cae justo en ``w`` no cuenta."""
    return ceil(w / t) if up else floor(w / t) + 1


def _later(i: int, over: list[int], block: Fraction, every: dict, cost: dict) -> Fraction | None:
    """Sin anidar, la primera petición no es siempre la peor: se miran todas las del rato en que la CPU no para. None si ese rato puede no acabar."""
    if sum(cost[k] / every[k] for k in (*over, i)) >= 1:
        return None
    busy = block + cost[i]
    while (new := block + sum(ceil(busy / every[k]) * cost[k] for k in (*over, i))) != busy:
        busy = new
        if busy > 500 * every[i]:
            return None
    best = Fraction(0)
    for n in range(ceil(busy / every[i])):
        w = block + n * cost[i]
        while (new := block + n * cost[i] + sum(_before(w, every[k], block > 0) * cost[k] for k in over)) != w:
            w = new
        best = max(best, w + cost[i] - n * every[i])
    return best


def load(q: Set) -> Fraction | None:
    """Parte de la CPU que piden, si todas son periódicas."""
    into, out = _times(q)
    total = Fraction(0)
    for s in q.sources:
        if s.on:
            t, _f = arrivals(s)
            if t is None:
                return None
            total += (number(s.lasts, f"Duración de {s.name}", zero=False) + into + out) / t
    return total


def by_limit(q: Set) -> Set:
    """Las prioridades según el plazo: la que menos puede esperar, la que más manda."""
    def key(i: int) -> tuple:
        s = q.sources[i]
        t, _f = arrivals(s)
        if t is None and not s.limit.strip():
            raise ValidationError(f"{s.name} no tiene plazo ni periodo.")
        return (number(s.limit, f"Plazo de {s.name}", zero=False) if s.limit.strip() else t), i
    order = sorted(range(len(q.sources)), key=key)
    return replace(q, sources=tuple(replace(s, prio=order.index(i)) for i, s in enumerate(q.sources)))


EXAMPLES = (
    ("Tres que se cortan", Set((Source("impresora", 3, "10", "10"), Source("comunicación", 1, "10", "15"), Source("disco", 2, "10", "20")), True, "0", "0", "50")),
    ("Periódicas", Set((Source("muestreo", 0, "3", "cada 7"), Source("control", 1, "3", "cada 12"), Source("pantalla", 2, "5", "cada 20")), True, "0", "0", "60")),
    ("Una rápida y una larga", Set((Source("puerto serie", 0, "2", "cada 10 desde 1"), Source("registro", 1, "14", "cada 60")), False, "0,5", "0,5", "60")),
)

__all__ = ["Call", "EXAMPLES", "Event", "MAX_SOURCES", "Piece", "Set", "Show", "Source", "Worst", "arrivals", "by_limit", "load", "number", "play", "said", "worst"]
