# SPDX-License-Identifier: MIT
"""Interrupciones (UI-11): contra una simulación tic a tic, contra el motor y contra ejercicios publicados."""

from __future__ import annotations

import random
from dataclasses import replace
from fractions import Fraction as F

import pytest

from academic_core.application import logic_interrupts as I
from academic_core.domain.digital.jerarquia_memoria import simular_interrupciones
from academic_core.errors import ValidationError


def _ticks(sources, asks, nested, until):
    """Tic a tic, con enteros: (quién corre en cada tic, {petición: (cuándo acaba)}, perdidas)."""
    wait, stack, line, ends, lost = {}, [], [], {}, []
    for t in range(until):
        for k, (at, who) in enumerate(asks):
            if at == t:
                if who in wait:
                    lost.append(k)
                else:
                    wait[who] = k
        first = min(wait, key=lambda w: (sources[w][0], w), default=None)
        if first is not None and (not stack or nested and sources[first][0] < sources[stack[-1][0]][0]):
            stack.append([first, sources[first][1], wait.pop(first)])
        line.append(stack[-1][0] if stack else -1)
        if stack:
            stack[-1][1] -= 1
            if not stack[-1][1]:
                _w, _l, k = stack.pop()
                ends[k] = t + 1
    return line, ends, lost


def _random(r, once: bool):
    n = r.randint(2, 5)
    prios = [r.randrange(4) for _ in range(n)] if once else r.sample(range(9), n)
    lasts = [r.randint(1, 5) for _ in range(n)]
    comes = [", ".join(str(x) for x in sorted(r.sample(range(40), r.randint(1, 4)))) if once else f"cada {r.randint(4, 30)} desde {r.randint(0, 9)}" for _ in range(n)]
    return I.Set(tuple(I.Source(f"i{k}", prios[k], str(lasts[k]), comes[k]) for k in range(n)), r.random() < 0.5, "0", "0", "60")


def test_against_a_tick_by_tick_machine():
    r = random.Random(1)
    for k in range(300):
        q = _random(r, k % 2 == 0)
        asks = []
        for w, s in enumerate(q.sources):
            every, first = I.arrivals(s)
            asks += [(int(t), w) for t in first] if every is None else [(t, w) for t in range(int(first[0]), 60, int(every))]
        asks.sort(key=lambda x: (x[0], q.sources[x[1]].prio, x[1]))
        line, ends, lost = _ticks([(s.prio, int(s.lasts)) for s in q.sources], asks, q.nested, 60)
        got = I.play(q)
        assert [p.who for p in got.pieces for _t in range(int(p.start), int(p.end))] == line
        assert {k: c.end for k, c in enumerate(got.calls) if c.end is not None} == ends and [k for k, c in enumerate(got.calls) if c.lost] == lost
        assert sum(e.what == "cut" for e in got.events) == sum(c.cuts for c in got.calls)


def test_against_the_engine():
    """Sin anidar y con lo que cuesta entrar, contra ``simular_interrupciones`` (una petición de cada una: el motor no pierde ninguna)."""
    r = random.Random(2)
    for _ in range(200):
        n, enter = r.randint(1, 6), r.randint(0, 3)
        rows = [(r.randrange(20), k, r.randrange(4), r.randint(1, 8)) for k in range(n)]
        mask = r.randrange(1 << n)
        q = I.Set(tuple(I.Source(f"i{k}", p, str(d), str(t), on=bool(mask >> k & 1)) for t, k, p, d in rows), False, str(enter), "0", "200")
        want = {e.irq: e.ciclo_inicio_isr for e in simular_interrupciones(rows, mask, ciclos_cambio_contexto=enter) if not e.enmascarada}
        assert {c.who: c.start for c in I.play(q).calls} == want


def test_the_worst_case_is_the_worst():
    """Lo calculado se alcanza: anidando, cuando piden todas a la vez; sin anidar, cuando justo antes ha entrado la más larga de las que mandan menos."""
    r = random.Random(3)
    seen = 0
    for _ in range(400):
        n = r.randint(2, 4)
        rows = [(k, r.randint(1, 5), r.randint(6, 40)) for k in range(n)]
        nested = r.random() < 0.5
        q = I.Set(tuple(I.Source(f"i{k}", k, str(c), f"cada {t}") for k, c, t in rows), nested, "0", "0", "60")
        for w in I.worst(q):
            if w.time is None:
                break                                       # si una pierde peticiones, lo de las siguientes es solo un tope
            k = w.who
            low = [] if nested else sorted(rows[k + 1:], key=lambda x: -x[1])[:1]
            tiny = 100                                      # un tic, la centésima parte
            asks = [(1 + m * t * tiny, j) for j, _c, t in rows[:k + 1] for m in range(12)] + [(0, j) for j, _c, _t in low]
            _line, ends, lost = _ticks([(p, c * tiny) for p, c, _t in rows], asks, nested, 12 * rows[k][2] * tiny)
            mine = [F(ends[x] - at, tiny) for x, (at, j) in enumerate(asks) if j == k and x in ends]
            assert not [x for x in lost if asks[x][1] == k]
            assert max(mine) == w.time - (F(1, tiny) if low else 0), (rows, nested, k)
            seen += 1
    assert seen > 300


def test_a_later_one_can_be_worse():
    """Sin anidar, el primer aviso no es siempre el peor (Davis, Burns, Bril y Lukkien, 2007): lo dice y lo cuenta."""
    q = I.Set((I.Source("a", 0, "2", "cada 5"), I.Source("b", 1, "2", "cada 7"), I.Source("c", 2, "2", "cada 7")), False)
    found = 0
    r = random.Random(4)
    for _ in range(3000):
        rows = [(r.randint(1, 5), r.randint(4, 14)) for _ in range(3)]
        w = I.worst(replace(q, sources=tuple(I.Source(f"i{k}", k, str(c), f"cada {t}") for k, (c, t) in enumerate(rows))))
        found += any("Pero una petición posterior" in x for y in w for x in y.steps)
    assert found


def test_details():
    show = I.play(I.Set((I.Source("a", 0, "2", "cada 10"),), True, "0,5", "1", "10"))
    assert (show.calls[0].start, show.calls[0].end) == (F(1, 2), F(7, 2)) and [(p.who, p.end) for p in show.pieces] == [(0, F(7, 2)), (-1, 10)]
    assert I.arrivals(I.Source("a", 0, "1", "2,5, 3"))[1] == (F(5, 2), 3) and I.arrivals(I.Source("a", 0, "1", "3,12,30"))[1] == (3, 12, 30) and I.arrivals(I.Source("a", 0, "1", "7; 2,5"))[1] == (F(5, 2), 7)
    q = I.by_limit(I.Set((I.Source("a", 0, "1", "cada 30"), I.Source("b", 1, "1", "cada 40", "5"), I.Source("c", 2, "1", "cada 20"))))
    assert [s.prio for s in q.sources] == [2, 0, 1]
    assert I.load(q) == F(1, 30) + F(1, 40) + F(1, 20)


@pytest.mark.parametrize("s, says", [(I.Source("", 0, "1", "1"), "nombre"), (I.Source("a", -1, "1", "1"), "0 a 99"), (I.Source("a", 0, "0", "1"), "mayor que 0"), (I.Source("a", 0, "1", ""), "cuándo llega"), (I.Source("a", 0, "1", "cada 0"), "mayor que 0"), (I.Source("a", 0, "1", "cada 0,01"), "acorta"), (I.Source("a", 0, "x", "1"), "número")])
def test_wrong_ones(s, says):
    with pytest.raises(ValidationError, match=says):
        I.play(I.Set((s,)))


def test_no_worst_case():
    a, b = I.Source("a", 0, "3", "cada 5"), I.Source("b", 1, "3", "cada 6")
    assert I.worst(I.Set((a, b)))[1].time is None and not I.worst(I.Set((a, b)))[1].fits
    for bad, says in ((replace(b, prio=0), "su propia prioridad"), (replace(b, comes="1, 2"), "periodos"), (replace(b, limit="9"), "no puede pasar de 6")):
        with pytest.raises(ValidationError, match=says):
            I.worst(I.Set((a, bad)))


# -- ejercicios publicados ----------------------------------------------------------------------
@pytest.mark.parametrize("rows, answer", [
    ((("P1", 0, "13", "50"), ("P2", 1, "6,5", "50"), ("P3", 3, "6,5", "80"), ("P4", 2, "19,5", "60")), ("13", "19.5", "45.5", "39")),   # Linköping TDDD07
    ((("a", 0, "3", "7"), ("b", 1, "3", "12"), ("c", 2, "5", "20")), ("3", "6", "20")),                                                  # Padua, conjunto D
    ((("a", 2, "40", "80"), ("b", 1, "10", "40"), ("c", 0, "5", "20")), ("80", "15", "5"))])                                             # Padua, conjunto C
def test_published(rows, answer):
    got = I.worst(I.Set(tuple(I.Source(n, p, c, f"cada {t}") for n, p, c, t in rows)))
    assert [w.time for w in got] == [F(x) for x in answer] and all(w.fits for w in got)


def test_published_steps_and_load():
    """Padua: 5, 11, 14, 17, 20, 20; ocupación de A, 0,82, y de C, 1. Linköping: 0,79625."""
    d = I.Set((I.Source("a", 0, "3", "cada 7"), I.Source("b", 1, "3", "cada 12"), I.Source("c", 2, "5", "cada 20")))
    assert [x.split()[-1] for x in I.worst(d)[2].steps] == ["5", "11", "14", "17", "20", "20"]
    of = lambda *x: I.load(I.Set(tuple(I.Source(f"{k}", k, c, f"cada {t}") for k, (c, t) in enumerate(x))))  # noqa: E731
    assert round(of(("12", 50), ("10", 40), ("10", 30)), 2) == F("0.82") and of(("40", 80), ("10", 40), ("5", 20)) == 1
    assert of(("13", 50), ("6,5", 50), ("6,5", 80), ("19,5", 60)) == F("0.79625")


# -- practicar ------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["end", "wait", "worst", "load"])
def test_exercises(kind):
    """La respuesta se vuelve a sacar del enunciado con la máquina tic a tic."""
    import re

    from academic_core.application import logic_interrupts_drill as T
    for seed in range(40):
        t = T.task(kind, seed)
        rows = [(int(p), int(c), int(at)) for p, c, at in (re.search(r"prioridad (\d+), dura (\d+), (?:llega en|cada) (\d+)", x).groups() for x in t.given)]
        got = F(t.answer.replace(",", "."))
        if kind in ("end", "wait"):
            who = "ABC".index(re.search(r"rutina de ([ABC])|espera ([ABC])", t.text)[0][-1])
            line, ends, _lost = _ticks([(p, c) for p, c, _a in rows], [(at, k) for k, (_p, _c, at) in enumerate(rows)], "corta a la que" in t.text, 60)
            assert got == (ends[who] if kind == "end" else line.index(who) - rows[who][2])
        elif kind == "worst":
            asks = [(m * every, k) for k, (_p, _c, every) in enumerate(rows) for m in range(9)]
            _line, ends, _lost = _ticks([(p, c) for p, c, _a in rows], asks, True, 9 * 40)
            assert got == ends[asks.index((0, 2))]
        else:
            assert got == sum(F(100 * c, every) for _p, c, every in rows)
        assert T.judge(t.answer, t) == (True, "Correcto.")
        for wrong, said in t.slips:
            assert T.judge(wrong, t) == (False, said)
        for bad in ("", "¿?", "nan"):
            with pytest.raises(ValidationError):
                T.judge(bad, t)
