# SPDX-License-Identifier: MIT
"""Caché y memoria virtual (UI-11): contra el motor, contra definiciones escritas de otra forma y contra ejercicios publicados."""

from __future__ import annotations

import random
from dataclasses import replace
from decimal import Decimal
from itertools import product

import pytest

from academic_core.application import logic_cache as C
from academic_core.application import logic_paging as V
from academic_core.domain.digital.jerarquia_memoria import simular_cache, simular_memoria_virtual
from academic_core.errors import ValidationError


def _mixed(r, n, top):
    return tuple((r.random() < 0.3, r.choice((r.randrange(top), r.randrange(64)))) for _ in range(n))


def test_hits_against_the_engine():
    r = random.Random(1)
    for size, line, ways in product((64, 256), (4, 16), (1, 2, 4)):
        for _ in range(8):
            asked = _mixed(r, 60, 1024)
            mine = C.run(C.Cache(size, line, ways, bits=10), asked)
            engine = simular_cache([a for _w, a in asked], size, line, ways, t_hit="2", t_miss="30")
            assert [(t.where, t.index, t.tag, t.hit) for t in mine.turns] == list(engine.traza)
            assert C.average(mine, Decimal(2), Decimal(30)) == pytest.approx(engine.amat)


def test_the_memory_never_loses_a_write():
    """Con datos de verdad: lo que se lee es siempre lo último escrito, y el tráfico es el que se cuenta."""
    r = random.Random(2)
    for policy, write, allocate, ways in product(("lru", "fifo"), ("back", "through"), (True, False), (1, 2, 4)):
        c = C.Cache(64, 8, ways, policy, write, allocate, 8)
        asked = _mixed(r, 200, 256)
        run = C.run(c, asked)
        memory, truth = [0] * 256, [0] * 256
        held: dict[tuple[int, int], list] = {}              # (conjunto, vía) → etiqueta y datos
        fetched = returned = through = 0
        for k, ((w, a), t) in enumerate(zip(asked, run.turns, strict=True), 1):
            slot, base = (t.index, t.way), a & ~7
            assert t.hit == any(v[0] == t.tag for (i, _w), v in held.items() if i == t.index)
            if not t.hit and t.way >= 0:
                if (old := held.get(slot)) and t.back:
                    at = (old[0] * c.sets + t.index) * 8
                    memory[at:at + 8] = old[1]
                    returned += 1
                assert (old[0] if old else None) == t.out
                held[slot] = [t.tag, memory[base:base + 8]]
                fetched += 1
            if w:
                truth[a] = k
                if t.way >= 0:
                    held[slot][1][a - base] = k
                if write == "through" or t.way < 0:
                    memory[a] = k
                    through += 1
            else:
                assert held[slot][1][a - base] == truth[a]
        assert (fetched, returned, through) == (run.fetched, run.returned, run.through)


def test_why_it_misses():
    """Primera vez: nunca pedida. Con todas las vías no hay choques. Con LRU, los fallos sin conjuntos son los de primera vez y los de no caber."""
    r = random.Random(3)
    for _ in range(40):
        asked = tuple((False, r.randrange(256)) for _ in range(80))
        c = C.Cache(64, 8, 1, bits=8)
        run, whole = C.run(c, asked), C.run(replace(c, ways=8), asked)
        assert sum(t.why == "cold" for t in run.turns) == len({a // 8 for _w, a in asked})
        assert not any(t.why == "clash" for t in whole.turns)
        assert all((t.why == "clash") == (not t.hit and w.hit) for t, w in zip(run.turns, whole.turns, strict=True))


def test_split():
    c = C.Cache(32 * 1024, 64, 1, bits=32)
    assert C.split(c, 0x12345678) == ("00010010001101000", "101011001", "111000")
    assert C.Cache(1024, 16, 2, bits=10, unit=4).fields == (3, 5, 2)
    for a in range(256):
        c = C.Cache(64, 8, 2, bits=8)
        t = C.run(c, ((False, a),)).turns[0]
        assert "".join(C.split(c, a)) == f"{a:08b}" and tuple(int(x or "0", 2) for x in C.split(c, a)) == (t.tag, t.index, t.low)
    data, total = C.storage(C.Cache(16 * 1024, 16, 1, "lru", "through", True, 32))      # 1024 líneas de 128 + 18 + 1 bits
    assert (data, total) == (131072, 1024 * 147)


def test_reading_the_accesses():
    assert C.read("0x40, E 0x44 w12; L 8 10h 0b11") == ((False, 64), (True, 68), (True, 12), (False, 8), (False, 16), (False, 3))
    for bad in ("", "hola", "E", "1.5"):
        with pytest.raises(ValidationError):
            C.read(bad)


@pytest.mark.parametrize("c, says", [(C.Cache(100), "potencias de 2"), (C.Cache(64, 128), "más grande"), (C.Cache(64, 16, 8), "vías van de 1 a 4"), (C.Cache(64, 16, 3), "vías"), (C.Cache(64, 16, 1, bits=5), "entre 6"), (C.Cache(1 << 20, 16), "Aquí caben"), (C.Cache(64, 2, 1, unit=4), "caber")])
def test_wrong_caches(c, says):
    with pytest.raises(ValidationError, match=says):
        C.run(c, ((False, 0),))


# -- páginas -------------------------------------------------------------------------------------
def _best(refs, count):
    """El mínimo de fallos, probando todo lo que se puede quitar."""
    states = {frozenset(): 0}
    for p in refs:
        new: dict[frozenset, int] = {}
        for s, n in states.items():
            options = [(s, n)] if p in s else [(s | {p}, n + 1)] if len(s) < count else [(s - {x} | {p}, n + 1) for x in s]
            for t, m in options:
                new[t] = min(m, new.get(t, 999))
        states = new
    return min(states.values())


def test_replacing_pages():
    r = random.Random(5)
    for _ in range(60):
        refs, count = tuple(r.randrange(6) for _ in range(18)), r.randint(1, 4)
        assert V.faults(refs, count, "opt") == _best(refs, count) <= min(V.faults(refs, count, x) for x in ("fifo", "lru", "clock"))
        # LRU: están las ``count`` últimas distintas; FIFO: las ``count`` últimas que han entrado
        came: list[int] = []
        for k, (a, b, c) in enumerate(zip(*(V.replace_pages(refs, count, x) for x in ("lru", "fifo", "clock")), strict=True)):
            recent = list(dict.fromkeys(reversed(refs[:k + 1])))[:count]
            assert {x for x in a.frames if x is not None} == set(recent)
            if b.fault:
                came = [*came, refs[k]][-count:]
            assert {x for x in b.frames if x is not None} == set(came)
            assert refs[k] in c.frames
        assert not [x for x in V.odd(V.compare(refs)) if x[0] in ("lru", "opt")]    # estas dos nunca empeoran con más marcos


def test_second_chance():
    """Con todas usadas da la vuelta entera y quita la primera, como FIFO; la que se ha vuelto a usar se salva."""
    s = V.replace_pages((1, 2, 3, 4, 2, 5), 3, "clock")
    assert [x.frames for x in s[2:]] == [(1, 2, 3), (4, 2, 3), (4, 2, 3), (4, 2, 5)] and [x.out for x in s] == [None, None, None, 1, None, 3]


def test_belady():
    refs = V.pages(V.STRINGS[1][1])
    assert [V.faults(refs, n, "fifo") for n in (3, 4)] == [9, 10] and V.odd(V.compare(refs)) == [("fifo", 4), ("clock", 4)]
    assert [V.faults(V.pages(V.STRINGS[0][1]), 3, x) for x in ("fifo", "lru", "opt")] == [15, 12, 9]


def test_translation_against_the_engine():
    r = random.Random(6)
    for _ in range(60):
        table = {p: r.randrange(16) for p in r.sample(range(16), 9)}
        s = V.Space(16, 8, 8, ", ".join(f"{p}→{f}" for p, f in table.items()), r.randint(1, 4), "fifo")
        asked = tuple(r.randrange(256) for _ in range(30))
        engine = simular_memoria_virtual(asked, 16, table, tam_tlb=s.tlb)
        assert [(k.where, k.real, k.tlb, k.frame is None) for k in V.translate(s, asked)] == list(engine.traducciones)
    lru = V.translate(V.Space(16, 8, 8, "0→1, 1→2, 2→3", 2, "lru"), (0, 16, 1, 32, 2, 17))
    assert [k.tlb for k in lru] == [False, False, True, False, True, False]


def test_table_sizes():
    s = V.Space(4096, 32, 32, "", 4)
    assert V.table_size(s, 4) == (1 << 20, 4 << 20) and V.levels(s, 4) == (10, 10)
    assert V.levels(V.Space(4096, 48, 40, "", 4), 8) == (9, 9, 9, 9) and V.levels(V.Space(8192, 32, 32, "", 4), 4) == (8, 11)


@pytest.mark.parametrize("s, says", [(V.Space(100), "potencia de 2"), (V.Space(4096, 12), "más de 12 bits"), (V.Space(table="0→5, 0→6"), "dos veces"), (V.Space(table="99→1"), "van de 0 a 15"), (V.Space(table="hola"), "no se entiende"), (V.Space(tlb=0), "TLB")])
def test_wrong_spaces(s, says):
    with pytest.raises(ValidationError, match=says):
        V.translate(s, (0,))


# -- ejercicios publicados ----------------------------------------------------------------------
MIT = "0x110, 0x136, 0x202, 0x1A3, 0x102, 0x361, 0x204, 0x114, 0x1A4, 0x177, 0x301, 0x206, 0x135"


@pytest.mark.parametrize("ways, policy, answer, misses", [(1, "lru", "nnnnnnnyynnny", 10), (4, "lru", "nnnnnnyyynnyy", 8), (4, "fifo", "nnnnnnyyynnny", 9)])
def test_mit_m31c(ways, policy, answer, misses):
    """MIT 6.5900, PSet 3, solución de M3.1.C."""
    r = C.run(C.Cache(128, 16, ways, policy), C.read(MIT))
    assert "".join("ny"[t.hit] for t in r.turns) == answer and (r.misses, len(r.turns)) == (misses, 13)


def test_mit_m31d():
    """Tiempo medio: 17,38 y 15,31 ciclos, redondeado a dos decimales como en la solución."""
    for ways, hit, answer in ((1, 2, "17.38"), (4, 3, "15.31")):
        assert C.average(C.run(C.Cache(128, 16, ways), C.read(MIT)), Decimal(hit), Decimal(20)).quantize(Decimal("0.01")) == Decimal(answer)


def test_colorado_cs270():
    """CS270, hoja de cachés, ejercicio 2 (a, b, c, d, e, g, h)."""
    c = C.Cache(32 * 1024, 64, 1, bits=32)
    assert c.fields == (17, 9, 6)
    t = C.run(c, C.read("0xFA86A3D7")).turns[0]
    assert t.index == 143 and C.split(c, 0xFA86A3D7)[0] == "11111010100001101"
    assert replace(c, ways=2).fields[1] == 8 and replace(c, ways=512).fields[1] == 0


UCSD = "220, 1054, 2320, 4441, 1220, 2321, 5764, 5944, 3200, 10, 11, 2090"


@pytest.mark.parametrize("rule, frames, total, answer", [("opt", 3, 7, "FFFF--F-FF--"), ("opt", 4, 6, "FFFF--F-F---"), ("lru", 3, 8, "FFFF--F-FF-F"), ("lru", 4, 7, "FFFF--F-FF--"), ("fifo", 3, 8, "FFFF--F-FF-F"), ("fifo", 4, 8, "FFFF--F-FF-F")])
def test_ucsd_cse120(rule, frames, total, answer):
    """CSE 120, otoño de 2007, tarea 3, ejercicio 1: las páginas salen de las direcciones."""
    asked = tuple(k.page for k in V.translate(V.Space(1024, 13, 13, ""), V.pages(UCSD)))
    steps = V.replace_pages(asked, frames, rule)
    assert "".join("-F"[s.fault] for s in steps) == answer and sum(s.fault for s in steps) == total


CHALMERS = {
    "lru": ("FFFF--FF---FFF--F---", "1... 12.. 123. 1234 1234 1234 1254 1256 1256 1256 1256 1236 1237 6237 6237 6237 6231 6231 6231 6231"),
    "opt": ("FFFF--FF----F---F---", "1... 12.. 123. 1234 1234 1234 1235 1236 1236 1236 1236 1236 7236 7236 7236 7236 1236 1236 1236 1236"),
    "fifo": ("FFFF--FFFF-FFF-FF-F-", "1... 12.. 123. 1234 1234 1234 5234 5634 5624 5621 5621 3621 3721 3761 3761 3762 1762 1762 1362 1362"),
}


@pytest.mark.parametrize("rule", CHALMERS)
def test_chalmers_eda092(rule):
    """EDA092, 2011, cuestión 5: 4 marcos, con lo que hay en ellos en cada paso."""
    steps = V.replace_pages(V.pages("1,2,3,4,2,1,5,6,2,1,2,3,7,6,3,2,1,2,3,6"), 4, rule)
    marks, held = CHALMERS[rule]
    assert "".join("-F"[s.fault] for s in steps) == marks
    assert ["".join("." if x is None else str(x) for x in s.frames) for s in steps] == held.split()


# -- practicar ------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["fields", "trace", "time", "translate", "faults", "table"])
def test_exercises(kind):
    """La respuesta se rehace leyendo el enunciado, y cada equivocación prevista se corrige como error."""
    import re

    from academic_core.application import logic_cache_drill as T
    large = lambda x: int(re.sub(r"[KM]", "", x)) << (20 if "M" in x else 10 if "K" in x else 0)  # noqa: E731
    for seed in range(40):
        t = T.task(kind, seed)
        if kind == "fields":
            size, line = re.search(r"de (\S+) bytes con líneas de (\d+)", t.text).groups()
            ways = int(m[1]) if (m := re.search(r"de (\d+) vías", t.text)) else 1
            a, b, c = map(int, t.answer.split())
            assert a + b + c == 32 and 1 << c == int(line) and (1 << b) * ways * int(line) == large(size)
        elif kind == "trace":
            ways = int(m[1]) if (m := re.search(r"de (\d+) vías", t.text)) else 1
            asked = [int(x, 16) for x in t.given[0].split(", ")]
            held: dict[int, list[int]] = {}
            word = ""
            for a in asked:
                k = a // 16
                q = held.setdefault(k % (4 // ways), [])
                word += "FA"[k in q]
                if k in q and "FIFO" not in t.text:
                    q.remove(k)
                if k not in q:
                    q.append(k)
                del q[:-ways]
            assert word == t.answer
        elif kind == "time":
            hit, miss, rate = map(int, re.search(r"cuesta (\d+) .* añade (\d+) .* el (\d+) %", t.text).groups())
            assert Decimal(t.answer.replace(",", ".")) == hit + Decimal(rate * miss) / 100
        elif kind == "translate":
            page, where = large(re.search(r"tienen (\S+) bytes", t.text)[1]), int(re.search(r"0x(\w+)\?", t.text)[1], 16)
            table = dict(tuple(map(int, x.split("→"))) for x in t.given[0].split(": ")[1].split(", "))
            assert int(t.answer, 16) == table[where // page] * page + where % page
        elif kind == "faults":
            assert int(t.answer) == V.faults(V.pages(t.given[0]), 3, "opt" if "óptimo" in t.text else "lru" if "LRU" in t.text else "fifo") == sum("fallo" in x for x in t.steps)
        else:
            bits, page, entry = re.search(r"de (\d+) bits, páginas de (\S+) bytes y (\d+)", t.text).groups()
            assert int(t.answer) == (1 << int(bits)) // large(page) * int(entry)
        assert T.judge(t.answer, t) == (True, "Correcto.")
        for wrong, said in t.slips:
            assert T.judge(wrong, t) == (False, said)
        for bad in ("", "¿?"):
            with pytest.raises(ValidationError):
                T.judge(bad, t)
    if kind == "table":
        assert T.judge(f"{int(t.answer) >> 10}K", t)[0]
