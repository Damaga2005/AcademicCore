# SPDX-License-Identifier: MIT
"""Ejercicios de interrupciones, con las equivocaciones de siempre (UI-11)."""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from academic_core.application import logic_interrupts as I
from academic_core.errors import ValidationError

TASKS = (("end", "Cuándo acaba"), ("wait", "Cuánto espera"), ("worst", "El peor caso"), ("load", "Ocupación"))
HINTS = {"end": "25", "wait": "8", "worst": "20", "load": "75"}


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    slips: tuple[tuple[str, str], ...]
    steps: tuple[str, ...]
    set: I.Set


def _slips(answer: str, pairs: list[tuple[object, str]]) -> tuple[tuple[str, str], ...]:
    out: dict[str, str] = {}
    for v, t in pairs:
        if v is not None and I.said(v) != answer:
            out.setdefault(I.said(v), t)
    return tuple(out.items())


def _once(r) -> I.Set:
    lasts, comes, prios = [r.randint(3, 12) for _ in range(3)], sorted(r.sample(range(16), 3)), r.sample((1, 2, 3), 3)
    return I.Set(tuple(I.Source(n, p, str(c), str(t)) for n, p, c, t in zip("ABC", prios, lasts, comes, strict=True)), r.random() < 0.6, "0", "0", "60")


def _given(q: I.Set, period: bool = False) -> tuple[str, ...]:
    return tuple(f"{s.name}: prioridad {s.prio}, dura {s.lasts}, " + (s.comes if period else f"llega en {s.comes}") for s in q.sources)


def _rule(q: I.Set) -> str:
    return "Una más prioritaria corta a la que se esté atendiendo" if q.nested else "La que se atiende no se corta"


def _story(q: I.Set) -> tuple[str, ...]:
    return tuple(f"De {I.said(p.start)} a {I.said(p.end)}: {q.sources[p.who].name if p.who >= 0 else 'el programa principal'}" for p in I.play(q).pieces)


def _pick(r):
    while True:
        q = _once(r)
        show = {n: I.play(replace(q, nested=n)) for n in (True, False)}
        calls = {n: {c.who: c for c in s.calls} for n, s in show.items()}
        who = r.randrange(3)
        if calls[True][who].end != calls[False][who].end:
            return q, who, calls


def _back(q: I.Set, who: int) -> Fraction | None:
    """Como si mandara el número más alto."""
    return next(c.end for c in I.play(replace(q, sources=tuple(replace(s, prio=9 - s.prio) for s in q.sources))).calls if c.who == who)


def _end(r) -> Task:
    q, who, calls = _pick(r)
    s = q.sources[who]
    right = I.said(calls[q.nested][who].end)
    return Task("end", f"La prioridad 1 es la que más manda. {_rule(q)}. ¿En qué instante acaba la rutina de {s.name}?", _given(q), right,
                _slips(right, [(calls[not q.nested][who].end, "Eso sale " + ("sin cortar" if q.nested else "cortando") + " a la que se atiende."), (_back(q, who), "Has tomado el número más alto como el que más manda."), (int(s.comes) + int(s.lasts), "Eso sería si la atendieran nada más llegar y sin cortarla."), (calls[q.nested][who].end - int(s.comes), "Eso es lo que tarda desde que llega, no el instante.")]),
                _story(q), q)


def _wait(r) -> Task:
    while True:
        q, who, calls = _pick(r)
        c = calls[q.nested][who]
        if c.start > c.asked:
            break
    s, other = q.sources[who], calls[not q.nested][who]
    right = I.said(c.start - c.asked)
    return Task("wait", f"La prioridad 1 es la que más manda. {_rule(q)}. ¿Cuánto espera {s.name} desde que llega hasta que empieza su rutina?", _given(q), right,
                _slips(right, [(other.start - other.asked, "Eso sale " + ("sin cortar" if q.nested else "cortando") + " a la que se atiende."), (c.start, "Ese es el instante en que empieza. La espera cuenta desde que llega."), (c.end - c.asked, "Eso es hasta que acaba, no hasta que empieza.")]),
                (*_story(q), f"{I.said(c.start)} − {s.comes} = {right}"), q)


def _periodic(r) -> I.Set:
    while True:
        lasts, every = [r.randint(1, 6) for _ in range(3)], sorted(r.sample(range(6, 40), 3))
        q = I.Set(tuple(I.Source(n, k + 1, str(c), f"cada {t}") for k, (n, c, t) in enumerate(zip("ABC", lasts, every, strict=True))), True, "0", "0", "60")
        w = I.worst(q)[2]
        if w.time is not None and len(w.steps) >= 4:
            return q


def _worst(r) -> Task:
    q = _periodic(r)
    w = I.worst(q)[2]
    right, lasts = I.said(w.time), [int(s.lasts) for s in q.sources]
    first = lasts[2] + sum(I.ceil(Fraction(lasts[2]) / I.arrivals(s)[0]) * c for s, c in zip(q.sources[:2], lasts, strict=False))
    return Task("worst", "La prioridad 1 es la que más manda, y corta a las demás. En el peor caso, ¿cuánto tarda C desde que llega hasta que acaba?", _given(q, True), right,
                _slips(right, [(first if first != w.time else None, "Esa es la primera vuelta: con más tiempo caben más llegadas de las otras. Hay que repetir hasta que no cambie."), (sum(lasts), "Mientras C está a medias, las otras pueden volver a llegar."), (lasts[2], "Eso es lo que dura sin que la corten.")]), w.steps, q)


def _load(r) -> Task:
    lasts, every = [r.randint(1, 5) for _ in range(3)], r.sample((10, 20, 25, 40, 50), 3)
    q = I.Set(tuple(I.Source(n, k + 1, str(c), f"cada {t}") for k, (n, c, t) in enumerate(zip("ABC", lasts, every, strict=True))), True, "0", "0", "100")
    total = I.load(q) * 100
    right = I.said(total)
    return Task("load", "¿Qué porcentaje del tiempo se va en atender interrupciones?", _given(q, True), right,
                _slips(right, [(100 - total, "Eso es lo que le queda al programa principal."), (total / 100, "Falta pasarlo a porcentaje.")]), (" + ".join(f"{c}/{t}" for c, t in zip(lasts, every, strict=True)) + f" = {right} %",), q)


def task(kind: str, seed: int) -> Task:
    return {"end": _end, "wait": _wait, "worst": _worst, "load": _load}[kind](random.Random(f"irq-{kind}-{seed}"))


def judge(text: str, t: Task) -> tuple[bool, str]:
    try:
        v = Decimal(text.strip().rstrip("%").strip().replace(",", "."))
    except InvalidOperation:
        raise ValidationError("Escribe un número.") from None
    if not v.is_finite() or abs(v) > 10**9:
        raise ValidationError("Escribe un número.")
    if Fraction(v) == Fraction(t.answer.replace(",", ".")):
        return True, "Correcto."
    return False, dict(t.slips).get(I.said(Fraction(v)), "No es eso.")


__all__ = ["HINTS", "TASKS", "Task", "judge", "task"]
