# SPDX-License-Identifier: MIT
"""Memorias (UI-11): la RAM y la cola contra diccionarios y listas de Python, el mapa contra cada dirección, y ejercicios publicados."""

from __future__ import annotations

import random
from collections import deque
from fractions import Fraction

import pytest

from academic_core.application import logic_memory as L
from academic_core.errors import ValidationError


@pytest.mark.parametrize("kind", ["async", "read", "write"])
def test_ram_against_a_dict(kind):
    r = random.Random(kind)
    for _ in range(60):
        n, w = r.randint(1, 4), r.randint(1, 16)
        steps = tuple(L.Access(f"{r.randrange(1 << n):X}", r.random() < 0.5, f"{r.randrange(1 << w):X}") for _ in range(20))
        mem: dict[int, int] = {}
        for s, seen in zip(steps, L.access(L.Ram(n, w, kind, steps)), strict=True):
            at, old = int(s.where, 16), mem.get(int(s.where, 16))
            if s.write:
                mem[at] = int(s.data, 16)
            assert seen.out == (old if kind == "read" else mem.get(at)) and seen.cells == tuple(mem.get(k) for k in range(1 << n))


def test_queue_against_a_list():
    r = random.Random(3)
    lost = starved = wrapped = 0
    for _ in range(120):
        d = r.randint(2, 7)
        q = L.Queue(d, 8, tuple(L.Move(r.random() < 0.6, r.random() < 0.5, f"{r.randrange(256):X}") for _ in range(30)))
        mine: deque[int] = deque()
        for s, t in zip(q.steps, L.queue(q), strict=True):
            out = mine.popleft() if s.pop and mine else None
            fits = s.push and len(mine) < d
            if fits:
                mine.append(int(s.data, 16))
            assert t.out == out and t.count == len(mine) and t.full == (len(mine) == d) and t.empty == (not mine)
            assert (t.lost is not None) == (s.push and not fits) and t.starved == (s.pop and out is None)
            # lo que hay por dentro, leído desde la marca de salida, es la cola en orden
            assert [t.slots[(t.read + k) % d] for k in range(t.count)] == list(mine) and sum(x is not None for x in t.slots) == t.count
            lost, starved, wrapped = lost + (t.lost is not None), starved + t.starved, wrapped + (t.write < t.read and t.count > 0)
    assert min(lost, starved, wrapped) > 50


def test_depth_against_a_simulation():
    """Se simula en tiempo exacto: el dato i entra en i/fw; el lector acaba uno en cada 1/fr desde el primero."""
    r = random.Random(5)
    for _ in range(300):
        n, fw, fr = r.randint(1, 90), r.randint(1, 60), r.randint(0, 60)
        worst = 0
        for i in range(n):
            taken = 0 if not fr else sum(1 for k in range(1, i + 1) if Fraction(k, fr) <= Fraction(i, fw))
            worst = max(worst, i + 1 - taken)
        got = L.depth(str(n), str(fw), str(fr))
        if fr < fw:
            assert got.words == worst, (n, fw, fr)
        else:
            assert got.words == 1
        assert got.words <= got.round < 2 * got.words or got.words == got.round
    assert (L.depth("120", "80", "50").words, L.depth("120", "80", "50").quick) == (46, 45)


def test_map_against_every_address():
    r = random.Random(8)
    clashes = 0
    for _ in range(60):
        lines = r.randint(6, 10)
        blocks = []
        for k in range(r.randint(1, 4)):
            inner = r.randint(2, lines - 1)
            skip = [x for x in range(inner, lines) if r.random() < 0.2]
            blocks.append((f"M{k}", f"{r.randrange(1 << (lines - inner)) << inner:X}", str(1 << inner), " ".join(f"A{x}" for x in skip)))
        c = L.chart(L.Bus(lines, tuple(blocks)))
        want = {}
        for a in range(1 << lines):
            on = []
            for name, at, size, skip in blocks:
                hidden = sum(1 << int(x[1:]) for x in skip.split())
                if (a & ~hidden) // int(size) == (int(at, 16) & ~hidden) // int(size):
                    on.append(name)
            want[a] = tuple(on)
        assert dict(L.every_address(c)) == want
        assert c.free == sum(not v for v in want.values()) and bool(c.clashes) == any(len(v) > 1 for v in want.values())
        assert all(times * int(size) == sum(name in v for v in want.values()) for (name, _a, _b, _e, times), (_n, _at, size, _s) in zip(c.rows, blocks, strict=True))
        clashes += bool(c.clashes)
    assert clashes > 10


def _bits(eq: str) -> dict[str, int]:
    return {x.rstrip("'"): int(not x.endswith("'")) for x in eq.split("·")}


# Mohammed Amer Arafah, «Memory Interface», CEN433, King Saud University: bus de 20 líneas del 8088.
# Lo publicado: dónde empieza, el tamaño, la última dirección y lo que valen las líneas del selector.
KSU = [
    ("ejemplo 3", ("32K", "10000"), "17FFF", "00010"),
    ("ejemplo 5", ("64K", "F0000"), "FFFFF", "1111"),
    ("ejemplo 8, primero", ("32K", "E8000"), "EFFFF", "11101"),
    ("ejemplo 8, segundo", ("32K", "F0000"), "F7FFF", "11110"),
    ("ejemplo 8, tercero", ("32K", "F8000"), "FFFFF", "11111"),
]


@pytest.mark.parametrize("name, given, last, select", KSU, ids=[k[0] for k in KSU])
def test_published_address_decoding(name, given, last, select):
    size, start = given
    _n, _a, end, eq, _t = L.chart(L.Bus(20, (("M", start, size, ""),))).rows[0]
    assert L.hexa(end, 20) == last
    assert _bits(eq) == {f"A{19 - k}": int(b) for k, b in enumerate(select)}


# Parciales: el enunciado da los chips y aquí se escribe ya el tamaño del banco en bytes.
PARTIAL = [
    ("Texas A&M, lección 16, ejemplo 1", 24, "480000", "128K", "49FFFF"),
    ("Texas A&M, lección 16, ejemplo 2, EPROM", 24, "600000", "32K", "607FFF"),
    ("Texas A&M, lección 16, ejemplo 2, RAM", 24, "700000", "32K", "707FFF"),
]


@pytest.mark.parametrize("name, lines, start, size, last", PARTIAL, ids=[p[0] for p in PARTIAL])
def test_published_partial(name, lines, start, size, last):
    assert L.hexa(L.chart(L.Bus(lines, (("M", start, size, ""),))).rows[0][2], lines) == last


def test_who_answers():
    c = L.chart(L.BUSES[0][1])
    assert L.who(c, "4010") == "En 4010 contesta Periféricos (su posición 10)." and L.who(c, "5000") == "En 5000 no contesta nadie."
    assert "chocan" in L.who(L.chart(L.BUSES[3][1]), "7000")


@pytest.mark.parametrize("bus, says", [
    (L.Bus(16, (("M", "1000", "8K", ""),)), "0 o 2000"), (L.Bus(16, (("M", "0", "3000", ""),)), "potencia de dos"), (L.Bus(16, (("M", "0", "ocho", ""),)), "8K o 1M"),
    (L.Bus(16, (("M", "0", "8K", "A3"),)), "van de A13 a A15"), (L.Bus(10, (("M", "0", "8K", ""),)), "no caben"), (L.Bus(16, ()), "Añade"), (L.Bus(30, (("M", "0", "8K", ""),)), "4 a 24"),
    (L.Bus(16, (("M", "0", "8K", ""), ("M", "8000", "8K", ""))), "se llaman M"), (L.Bus(16, (("M", "1FFFF", "8K", ""),)), "no cabe"), (L.Bus(24, (("M", "0", "16", ""),)), "más pequeña"), (L.Bus(8, (("M", "0", "256", "A7"),)), "ocupa todo"),
])
def test_wrong_maps(bus, says):
    with pytest.raises(ValidationError) as e:
        L.chart(bus)
    assert says in L.failure(e.value)


def test_wrong_numbers():
    assert (L.value("0b101", 7, "x"), L.value("0d10", 15, "x"), L.value("0x1f", 255, "x"), L.value("a", 15, "x")) == (5, 10, 31, 10)
    for text, top, says in (("", 1, "falta"), ("G", 9, "hexadecimal"), ("10", 15, "como mucho, F"), ("-1", 9, "no cabe")):
        with pytest.raises(ValidationError, match=says):
            L.value(text, top, "x")
    for bad in (("0", "8", "5"), ("2,5", "8", "5"), ("10", "0", "5"), ("10", "x", "5")):
        with pytest.raises(ValidationError):
            L.depth(*bad)
    for bad in (L.Ram(9), L.Ram(2, 40), L.Ram(2, 4, "read", (L.Access("4"),))):
        with pytest.raises(ValidationError):
            L.access(bad)
    with pytest.raises(ValidationError):
        L.queue(L.Queue(1))


def test_waves_cover_everything():
    pairs = [L.ram_waves(r, L.access(r)) for _n, r in L.RAMS] + [L.queue_waves(q, L.queue(q)) for _n, q in L.QUEUES]
    for w in pairs:
        for row in w["rows"]:
            assert row["runs"][0][0] == 0 and row["runs"][-1][1] == w["end"] and all(a[1] == b[0] for a, b in zip(row["runs"], row["runs"][1:], strict=False)), row
    assert L.ram_waves(L.Ram(), ()) == {} == L.queue_waves(L.Queue(), ())


@pytest.mark.parametrize("kind", [k for k, _t in L.TASKS])
def test_exercises(kind):
    trapped = 0
    for seed in range(60):
        t = L.task(kind, seed)
        assert L.judge(t.answer, t) == (True, "Correcto.")
        for v, why in t.traps:
            ok, said = L.judge(v, t)
            assert not ok and said == why
        trapped += len(t.traps)
        if kind == "read":
            assert L.hexa(L.access(t.model)[-1].out, 8) == t.answer
        if kind == "queue":
            assert L.hexa(L.queue(t.model)[-1].out, 8) == t.answer
    assert trapped > 100
    with pytest.raises(ValidationError):
        L.judge(" ", L.task(kind, 0))


def test_equivalent_answers():
    t = L.task("select", 0)
    assert L.judge("CS = " + "·".join(reversed(t.answer.split("·"))), t)[0]
    with pytest.raises(ValidationError, match="línea de dirección"):
        L.judge("B1", t)
    r = L.task("range", 0)
    assert L.judge("0x" + r.answer.lower(), r)[0]
