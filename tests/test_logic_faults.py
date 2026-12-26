# SPDX-License-Identifier: MIT
"""«Averías» (UI-11): contra el buscador del motor, que razona de otra manera, y contra una simulación fila a fila escrita aquí."""

from __future__ import annotations

import random
from itertools import combinations

import pytest

from academic_core.application import logic_drawing as D
from academic_core.application import logic_faults as L
from academic_core.application.logic_states import failure
from academic_core.domain.digital.testability import atpg
from academic_core.errors import ValidationError


def _out(c: L.Circuit, m: int, f: L.Fault | None) -> tuple[int, ...]:
    """Una fila, puerta a puerta y con números, no con máscaras."""
    v = dict(c.consts)
    for x, b in zip(c.inputs, c.bits(m), strict=True):
        v[x] = f.value if f and f.into is None and f.net == x else int(b)
    for name, kind, ins in c.gates:
        got = [f.value if f and f.into == (name, p) else v[x] for p, x in enumerate(ins)]
        v[name] = {"NOT": lambda: 1 - got[0], "BUF": lambda: got[0], "AND": lambda: min(got), "NAND": lambda: 1 - min(got), "OR": lambda: max(got), "NOR": lambda: 1 - max(got), "XOR": lambda: sum(got) % 2, "XNOR": lambda: 1 - sum(got) % 2}[kind]()
        if f and f.into is None and f.net == name:
            v[name] = f.value
    return tuple(v[x] for _o, x in c.outs)


def _circuits(n: int):
    r = random.Random(12)
    for k in range(n):
        yield L._redundant(r) if k % 5 == 0 else L._some(r)
    yield from (t for _n, t in L.EXAMPLES)
    yield "N1 = A·B·C\nN2 = (A + B + C)'\nF = N1 ⊕ N2 ⊕ A\nG = N1 + D"


def test_every_row():
    for text in _circuits(80):
        s = L.study(L.read(text))
        c = s.circuit
        good = [_out(c, m, None) for m in range(c.rows)]
        words = {f: tuple(_out(c, m, f) for m in range(c.rows)) for f in s.faults}
        assert set(s.hidden) == {f for f, w in words.items() if list(w) == good}, text
        for g in s.groups:
            assert {words[f] for f in g.faults} == {words[g.faults[0]]}
            assert L.rows_of(g.seen) == [m for m in range(c.rows) if words[g.faults[0]][m] != good[m]]
        assert len({words[g.faults[0]] for g in s.groups}) == len(s.groups)
        # las pruebas bastan, y con una menos no
        assert s.least and all(any(g.seen >> m & 1 for m in s.tests) for g in s.groups)
        assert not any(all(any(g.seen >> m & 1 for m in few) for g in s.groups) for few in combinations(range(c.rows), len(s.tests) - 1)) or not s.groups


def test_against_the_engine():
    """El motor busca por equivalencia de circuitos, solo en cables enteros."""
    for text in (t for t in _circuits(25) if "D(" not in t):    # el motor no corta los biestables
        design = D.from_text(text)
        s = L.study(L.from_design(design))
        els, wires = design.datos_planos()
        info = atpg(els, wires)
        mine = [f for f in s.faults if f.into is None]
        assert len(info.fallos) == len(mine) and len(info.redundantes) == sum(f in s.hidden for f in mine), text
        assert {f.nombre.replace(" s-a-", " a ") for f in info.redundantes if f.red in s.circuit.inputs} == {str(f) for f in s.hidden if f.into is None and f.net in s.circuit.inputs}


def test_lines_are_the_same_circuit():
    for text in _circuits(40):
        a = L.read(text)
        b = L.read("\n".join(L.lines(a)))
        assert L.outputs(a) == L.outputs(b)
        assert sorted(b.gates) == sorted(a.gates) and L.study(b).tests == L.study(a).tests


def test_search_finds_it():
    """Siguiendo siempre la medida que aconseja, queda solo la avería que hay, o ninguna."""
    for text in _circuits(25):
        s = L.study(L.read(text))
        for real in (*s.groups, None):
            outs = real.outs if real else s.good
            reads: dict[int, str] = {}
            while (got := L.search(s, reads)).ask is not None:
                reads[got.ask] = "".join(str(o >> got.ask & 1) for o in outs)
                assert len(reads) <= s.circuit.rows
            assert got.left == ((real,) if real else ()) and got.fine == (real is None), text
    # dos averías a la vez pueden no encajar con ninguna
    s = L.study(L.read("F = A·B"))
    got = L.search(s, {0: "1", 3: "0"})
    assert not got.fine and not got.left


def test_told():
    c = L.read(L.EXAMPLES[0][1])
    assert L.told(c, L.Fault("N1", 0), 0b110) == "Con 110: N1 pasa de 1 a 0, F pasa de 1 a 0. Se ve en F."
    assert L.told(c, L.Fault("N1", 0), 0b010) == "Con 010, N1 ya vale 0 sin avería, así que no se nota."
    assert L.told(c, L.Fault("N1", 1), 0b001) == "Con 001: N1 pasa de 0 a 1. No llega a ninguna salida."
    assert L.told(c, L.Fault("B", 1, ("N1", 1)), 0b100) == "Con 100: B pasa de 0 a 1, N1 pasa de 0 a 1, F pasa de 0 a 1. Se ve en F."


@pytest.mark.parametrize("text, says", [
    ("", ""), ("F = T(A, CLK)", "biestables"), ("\n".join(f"N{k} = A{k}·B{k}" for k in range(6)) + "\nF = N0 + N1 + N2 + N3 + N4 + N5", "de 1 a 10 entradas"), ("F = A·(", ""),
])
def test_wrong(text, says):
    with pytest.raises(ValidationError) as e:
        L.read(text)
    assert says in failure(e.value)


def test_names_of_a_fault():
    s = L.study(L.read(L.EXAMPLES[0][1]))
    assert L.fault_of(s, " n1 a 0") == L.Fault("N1", 0) == L.fault_of(s, "N1/0") == L.fault_of(s, "N1 s-a-0")
    assert L.fault_of(s, "B a 1 en N1") == L.Fault("B", 1, ("N1", 1)) == L.fault_of(s, "B a 1 en la entrada de N1")
    for bad in ("N1", "N9 a 0", "N1 a 2", "A a 0 en N1"):
        with pytest.raises(ValidationError):
            L.fault_of(s, bad)


@pytest.mark.parametrize("kind", [k for k, _t in L.TASKS])
def test_exercises(kind):
    for seed in range(40):
        t = L.task(kind, seed)
        s, c = t.study, t.study.circuit
        good = [_out(c, m, None) for m in range(c.rows)]
        if kind == "test":
            for m in range(c.rows):
                assert L.judge(c.bits(m), t)[0] == (_out(c, m, t.fault) != good[m])
        else:
            for f in s.faults:
                same = all(_out(c, m, f) == (good[m] if kind == "hidden" else _out(c, m, t.fault)) for m in range(c.rows))
                text = f"{f.net} a {f.value}" + (f" en {f.into[0]}" if f.into else "")
                if L.fault_of(s, text) == f:                # el mismo cable en dos entradas de una puerta se escribe igual
                    assert L.judge(text, t)[0] == same
        with pytest.raises(ValidationError):
            L.judge("", t)


# -- ejercicios publicados: J.-H. R. Jiang, «Testing», EDA (National Taiwan University, primavera de 2014), lec07.pdf; el número es el de la lámina
def _seen(s: L.Study, name: str) -> set[str]:
    g = s.group(L.fault_of(s, name))
    return {s.circuit.bits(m) for m in L.rows_of(g.seen)} if g else set()


def test_published_detects():
    s = L.study(L.read("Z1 = X1·X2\nZ2 = X2·X3"))                           # 28
    assert "100" in _seen(s, "X2 a 1 en Z1") and L.told(s.circuit, L.fault_of(s, "X2 a 1 en Z1"), 0b100).endswith("Z1 pasa de 0 a 1. Se ve en Z1.")
    s = L.study(L.read("G1 = X1 + X2\nG3 = G1·X3\nG2 = X3'\nG4 = G2·X4\nZ = G3·G4"))   # 30
    assert "1011" in _seen(s, "G2 a 1") and "Z pasa de 0 a 1" in L.told(s.circuit, L.fault_of(s, "G2 a 1"), 0b1011)


def test_published_undetectable():
    s = L.study(L.read("G1 = A·B\nG2 = B·C'\nG3 = A·C\nZ = G1 + G2 + G3"))  # 32
    assert L.fault_of(s, "G1 a 0") in s.hidden


def test_published_stem_and_branch():
    s = L.study(L.read("P = C·D\nQ = C·E\nZ = P ⊕ Q"))                      # 41, en el orden C, D, E
    assert _seen(s, "C a 1 en P") == {"010", "011"}                         # C = 0, D = 1
    assert _seen(s, "C a 1") == {"010", "001"}


def test_published_gate():
    s = L.study(L.read("C = A·B"))                                          # 42
    assert {frozenset(map(str, g.faults)) for g in s.groups if len(g.faults) > 1} == {frozenset(("A a 0", "B a 0", "C a 0"))}
    assert (_seen(s, "A a 1"), _seen(s, "B a 1"), _seen(s, "C a 1"), _seen(s, "C a 0")) == ({"01"}, {"10"}, {"00", "01", "10"}, {"11"})


def test_published_three_faults():
    s = L.study(L.read("G = A·B\nE = B'\nH = E·F\nJ = G + H"))              # 65 a 68, en el orden A, B, F
    assert [f for f in ("B a 1", "F a 0", "J a 0") if "101" in _seen(s, f)] == ["F a 0", "J a 0"]
    assert [f for f in ("B a 1", "F a 0", "J a 0") if "001" in _seen(s, f)] == ["B a 1", "F a 0", "J a 0"]
