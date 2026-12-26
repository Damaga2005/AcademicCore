# SPDX-License-Identifier: MIT
"""Cartas ASM (UI-11): leer, dibujar y volver a leer, contra tablas al azar, y ejercicios publicados."""

from __future__ import annotations

import random

import pytest

from academic_core.application import logic_asm as A
from academic_core.application import logic_states as S
from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError


def _random(r: random.Random) -> F.FSM:
    n, z, k = r.randint(0, 3), r.randint(0, 3), r.randint(1, 5)
    kind = "mealy" if n and r.random() < 0.6 else "moore"
    names = [f"E{i}" for i in range(k)]
    out = lambda: "".join(r.choice("01") for _ in range(z))  # noqa: E731
    pool = [(r.choice(names), out()) for _ in range(2)]                     # pocas parejas: salen rombos de menos
    rows = {e: [r.choice(pool) if r.random() < 0.8 else (r.choice(names), out()) for _ in range(1 << n)] for e in names}
    return F.desde_tabla(kind, [f"X{i}" for i in range(n)], [f"Z{i}" for i in range(z)], names, r.choice(names), {e: [t for t, _o in v] for e, v in rows.items()}, {e: [o for _t, o in v] if kind == "mealy" else v[0][1] for e, v in rows.items()})


def _out(m: F.FSM, e: str, c: int) -> str:
    return m.salida[e] if m.tipo == "moore" else m.salida[(e, c)]


def test_written_and_read_again():
    r = random.Random(1)
    for _ in range(300):
        m = _random(r)
        back = A.read(A.written(m))
        assert (back.entradas, back.salidas, back.inicial, back.estados) == (m.entradas, m.salidas, m.inicial, m.estados)
        assert back.siguiente == m.siguiente
        assert all(_out(back, e, c) == _out(m, e, c) for e in m.estados for c in range(m.n_comb))
        assert (back.tipo == "moore") == all(len({_out(m, e, c) for c in range(m.n_comb)}) == 1 for e in m.estados) == A.steady(m)


def test_the_drawing_says_the_same():
    """Se baja por el dibujo con cada entrada: lo que se lee por el camino es la tabla."""
    r = random.Random(2)
    for _ in range(200):
        m = _random(r)
        for p, e in zip(A.picture(m), m.estados, strict=True):
            spots = {(s["x"], s["y"]): s for s in p["shapes"]}
            assert len(spots) == len(p["shapes"]) and p["start"] == (e == m.inicial)
            for c in range(m.n_comb):
                v = dict(zip(m.entradas, m.texto_comb(c), strict=True)) if m.entradas else {}
                at, got = (p["shapes"][0]["x"], 0), set(p["shapes"][0]["text"].split())
                while spots[at]["kind"] != "go":
                    assert c in spots[at]["combs"]
                    ways = [x for x in p["lines"] if tuple(x["from"]) == at]
                    if spots[at]["kind"] == "ask":
                        ways = [x for x in ways if x["text"] == v[spots[at]["text"]]]
                    assert len(ways) == 1 and c in ways[0]["combs"]
                    at = tuple(ways[0]["to"])
                    got |= set(spots[at]["text"].split()) if spots[at]["kind"] == "out" else set()
                assert spots[at]["text"] == m.siguiente[(e, c)] and got == {z for z, b in zip(m.salidas, _out(m, e, c), strict=True) if b == "1"}


def test_fewest_questions():
    def least(m, e, combs) -> int:
        """A fuerza bruta: el árbol más corto que separa lo que hay que separar."""
        if len({(m.siguiente[(e, c)], _out(m, e, c)) for c in combs}) == 1:
            return 0
        n = len(m.entradas)
        halves = [([c for c in combs if not c >> k & 1], [c for c in combs if c >> k & 1]) for k in range(n)]
        return min(1 + least(m, e, a) + least(m, e, b) for a, b in halves if a and b)
    r = random.Random(4)
    for _ in range(150):
        m = _random(r)
        for p, e in zip(A.picture(m), m.estados, strict=True):
            assert sum(s["kind"] == "ask" for s in p["shapes"]) == least(m, e, list(range(m.n_comb)))


@pytest.mark.parametrize("text, says", [
    ("", "Escribe un estado"), ("X = 1 → A", "antes de los caminos"), ("A\nX = 1", "falta a dónde va"), ("A\nX = 1 → A", "falta a dónde va con X = 0"), ("A", "Falta a dónde va A"),
    ("A\nX = 1 → A\nX = 1 → A\nX = 0 → A", "con X = 1 hay dos caminos"), ("A\n→ B", "no está en la carta"), ("A\n→ A\n→ A", "sin condición"), ("A\nsi no → A\nsi no → A", "más de un"), ("A\nX = 2 → A", "no entiendo"),
    ("A\nX = 1, X = 0 → A", "0 y 1 a la vez"), ("A\n→ A\nA\n→ A", "ya está puesto"), ("A / X\nX = 0 → A\nX = 1 → A", "entrada y salida"), ("entradas: Y\nA\nX = 0 → A\nX = 1 → A", "no está entre las entradas"),
    ("inicial: C\nA\n→ A", "no está en la carta"), ("A\n→ A → A", "más de una flecha"), ("A\n→", "falta a dónde va"), ("A / 1Z\n→ A", "no vale como nombre"), ("entradas: a b c d e\nA\n→ A", "Aquí caben"),
])
def test_wrong_charts(text, says):
    with pytest.raises(ValidationError) as e:
        A.read(text)
    assert says in S.failure(e.value)


def test_ways_of_writing():
    a = A.read("A\n X=1,Y=0 -> B / Z\n si no => A\nB / W   # comentario\n -> A")
    assert a.entradas == ("X", "Y") and a.salidas == ("Z", "W") and [a.siguiente[("A", c)] for c in range(4)] == ["A", "A", "B", "A"] and a.salida[("A", 2)] == "10" and a.salida[("B", 0)] == "01"
    assert A.looks("A\n→ A") and not A.looks("A | B | 0") and not A.looks("D0 = X")


# Daniel Llamocca, ECE-378 (Oakland University, invierno de 2015), Homework 4 resuelto. De las figuras: el valor de cada entrada en cada ciclo y, en
# azul, los estados y las salidas. El primer ciclo es el que sigue al reset.
def _run(m: F.FSM, **wires: str) -> tuple[list[str], dict[str, str]]:
    seq = [int("".join(wires[x][k] for x in m.entradas), 2) for k in range(len(next(iter(wires.values()))))]
    path = S.waves(m, seq)["path"]
    return [p["at"] for p in path], {z: "".join(p["out"][i] for p in path) for i, z in enumerate(m.salidas)}


def test_published_chart_timing():
    """Problema 3, primera parte: el cronograma de una carta ASM."""
    m = A.read("S1 / sclr\n s = 0 → S1\n s = 1 → S2\nS2\n z = 0 → S2 / E\n z = 1 → S3 / sclr\nS3 / wt\n z = 1 → S3\n z = 0 → S4\nS4 / done\n s = 1 → S4\n s = 0 → S1")
    states, outs = _run(m, s="0101111011111", z="0000100000010")
    assert states == "S1 S1 S2 S2 S2 S3 S4 S4 S1 S2 S2 S2 S3".split()
    assert outs == {"sclr": "1100100010010", "E": "0011000001100", "wt": "0000010000001", "done": "0000001100000"}


def test_published_chart_from_code():
    """Problema 3, tercera parte: la carta y el cronograma. El código VHDL se transcribe línea a línea, no lo lee el motor: parcial."""
    m = A.read("entradas: a b\nsalidas: x w z\nS1\n a = 1, b = 1 → S3\n a = 1, b = 0 → S1\n a = 0 → S2 / z\nS2 / w\n a = 1 → S3\n a = 0 → S2\nS3\n b = 1 → S1 / x\n b = 0 → S3")
    states, outs = _run(m, a="0010011111001111", b="1101011011100011")
    assert states == "S1 S2 S2 S3 S1 S2 S3 S1 S1 S3 S1 S2 S2 S3 S3 S1".split()
    assert outs == {"x": "0001001001000010", "z": "1000100000100000", "w": "0110010000011000"}
    # la carta oficial: primero «a» y, solo con a = 1, «b»; z va en el camino de a = 0
    tree = A.blocks(m)[0].tree
    assert (tree.ask, tree.zero.outs, tree.zero.to, tree.one.ask, tree.one.zero.to, tree.one.one.to) == ("a", ("z",), "S2", "b", "S1", "S3")
    assert [(b.outs, b.tree.ask) for b in A.blocks(m)[1:]] == [(("w",), "a"), ((), "b")] and A.blocks(m)[2].tree.one.outs == ("x",)


def test_published_moore_or_mealy():
    """Problema 3, segunda parte: el diagrama está dibujado como Mealy y la salida no depende de x."""
    m = S.read("tipo: mealy\nentradas: x\nsalidas: z\ninicial: S1\nS1 | S2 S1 | 1 1\nS2 | S3 S1 | 0 0\nS3 | S3 S4 | 1 1\nS4 | S2 S1 | 0 0")
    assert A.steady(m)
    states, outs = _run(m, x="100110110")
    assert states == "S1 S1 S2 S3 S4 S1 S2 S1 S1".split() and outs == {"z": "110101011"}


def test_published_detector():
    """Problema 2: el detector de 00110101 con solapamiento. El motor lo hace del enunciado; la solución es la carta de la derecha."""
    mine = S.detector("00110101", True, "mealy")
    official = "S1\n x = 1 → S1\n x = 0 → S2\nS2\n x = 1 → S1\n x = 0 → S3\nS3\n x = 0 → S3\n x = 1 → S4\nS4\n x = 0 → S2\n x = 1 → S5\nS5\n x = 1 → S1\n x = 0 → S6\nS6\n x = 0 → S3\n x = 1 → S7\nS7\n x = 1 → S1\n x = 0 → S8\nS8\n x = 0 → S3\n x = 1 → S1 / z"
    book = A.read(official)
    assert F.distinguir(mine, book) is None and len(mine.estados) == len(book.estados) == 8
    name = dict(zip(mine.estados, book.estados, strict=True))
    assert {(name[b.name], b.tree.zero.to and name[b.tree.zero.to], name[b.tree.one.to], len(b.tree.one.outs)) for b in A.blocks(mine)} == {(b.name, b.tree.zero.to, b.tree.one.to, len(b.tree.one.outs)) for b in A.blocks(book)}


@pytest.mark.parametrize("kind", ["asm", "chart"])
def test_exercises(kind):
    for seed in range(40):
        t = S.task(kind, seed)
        assert S.judge(S.solution(t), t.machine)["good"]
        assert S.judge(A.written(t.machine), t.machine)["good"]             # vale contestar de las dos formas
        e = t.machine.inicial
        wrong = F.desde_tabla("mealy", t.machine.entradas, t.machine.salidas, t.machine.estados, e, {s: [t.machine.siguiente[(s, c)] for c in range(t.machine.n_comb)] for s in t.machine.estados},
                              {s: [_out(t.machine, s, c)[::-1] if s == e and c == 0 else _out(t.machine, s, c) for c in range(t.machine.n_comb)] for s in t.machine.estados})
        if _out(wrong, e, 0) != _out(t.machine, e, 0):
            v = S.judge(A.written(wrong), t.machine)
            assert not v["good"] and v["path"]
