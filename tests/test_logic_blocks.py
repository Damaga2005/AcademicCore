# SPDX-License-Identifier: MIT
"""El dibujo con multiplexor, decodificador o memoria (UI-11): se lee el dibujo, y lo leído tiene que dar la tabla."""

from __future__ import annotations

import random
from itertools import product

import pytest

from academic_core.application import logic_blocks as K
from academic_core.application import logic_drawing as D
from academic_core.errors import ValidationError

NAMES = "ABCDE"


def _literal(text, row, n):
    if text in "01":
        return int(text)
    v = row >> n - 1 - NAMES.index(text[0]) & 1
    return 1 - v if text[1:] else v


def _read(kind, items, row, n):
    """Lo que sale, mirando solo textos, cables y puertas."""
    words = [(i["text"], *i["points"][0]) for i in items if i["kind"] == "text"]
    wires = [i for i in items if i["kind"] == "wire"]
    box = next(i for i in items if i["kind"] == "box")
    bit = lambda v: row >> n - 1 - NAMES.index(v) & 1  # noqa: E731
    if kind == "mux":
        under = sorted((x, t) for t, x, y in words if y > box["y"] + box["h"])
        now = int("".join(str(bit(t)) for _x, t in under), 2)
        at = next(y for t, x, y in words if t == str(now) and box["x"] < x < box["x"] + 20)
        return _literal(next(t for t, x, y in words if y == at and x < box["x"]), row, n)
    inputs = [t for _y, t in sorted((y, t) for t, x, y in words if x < box["x"])]
    now = int("".join(str(bit(t)) for t in inputs), 2)
    if kind == "rom":
        return int(next(t for t, *_p in words if t.startswith(f"{now:0{n}b} "))[-1])
    right = box["x"] + box["w"]
    at = next(y for t, x, y in words if t == str(now) and right - 10 < x < right)
    gates = [i for i in items if i["kind"] == "gate"]
    end = next(w["points"][-1] for w in wires if w["points"][0] == [right, at])
    if not gates:
        return int(end[0] - right > 10)
    (g,) = gates
    hit = end[0] == g["x"] and g["y"] < end[1] < g["y"] + g["h"]
    return int(hit) if g["type"] == "OR" else 1 - hit


def _touching(items):
    """Trozos de cables distintos que se pisan o se cruzan."""
    parts = [(w["net"], min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])) for w in items if w["kind"] == "wire" for a, b in zip(w["points"], w["points"][1:])]
    return [(p, q) for i, p in enumerate(parts) for q in parts[:i] if p[0] != q[0] and p[1] <= q[2] and q[1] <= p[2] and p[3] <= q[4] and q[3] <= p[4]]


def _cases():
    for n in (2, 3):
        yield from ("".join(c) for c in product("01X", repeat=1 << n) if {"0", "1"} <= set(c))
    r = random.Random(7)
    for n in (4, 5):
        for k in range(150):
            yield "01" + "".join(r.choices("01X", (1, 1 + k % 9, 0.4), k=(1 << n) - 2))


@pytest.mark.parametrize("kind", K.KINDS)
def test_the_drawing_gives_the_table(kind):
    for values in _cases():
        n = len(values).bit_length() - 1
        p = K.picture(kind, "F", tuple(NAMES[:n]), values)
        for row, v in enumerate(values):
            got = _read(kind, p.items, row, n)
            assert got == p.values(row)["out"] and v in ("X", str(got)), (values, row)
        assert not _touching(p.items), values
        for i in p.items:
            for x, y in i.get("points", [(i.get("x", 0) + i.get("w", 0), i.get("y", 0) + i.get("h", 0))]):
                assert 0 <= x <= p.width and 0 <= y <= p.height, (values, i)


@pytest.mark.parametrize("kind, names, values, says", [("pla", "AB", "0110", "no se dibuja"), ("mux", "A", "01", "de 2 a 5"), ("mux", "ABCDEF", "01" * 32, "de 2 a 5"), ("rom", "AB", "0X00", "constante")])
def test_what_is_not_drawn(kind, names, values, says):
    with pytest.raises(ValidationError, match=says):
        K.picture(kind, "F", tuple(names), values)


@pytest.mark.parametrize("kind", K.KINDS)
def test_the_circuit_gives_the_table(kind):
    """El circuito del logigrama, simulado fila a fila con el motor de señales"""
    r = random.Random(23)
    cases = [v for k, v in enumerate(_cases()) if k % 97 == 0] + ["01" + "".join(r.choices("01X", k=62)) for _ in range(2)]
    for values in cases:
        n = len(values).bit_length() - 1
        names = tuple("ABCDEG"[:n])
        if not K.opens(kind, n):
            with pytest.raises(ValidationError, match="llega a 5"):
                K.design(kind, "F", names, values)
            continue
        d = K.design(kind, "F", names, values)
        facts = D.look(d)
        got = [o for _i, o in facts.rows]
        assert facts.inputs == names and len(got) == 1 << n
        assert all(v in ("X", g) for v, g in zip(values, got, strict=True)), values
        assert {e["componente"] for e in d.elements.values() if e["type"] == "MSI"} == {{"mux": "MUX", "decodificador": "DEC", "rom": "ROM"}[kind]}


def test_an_input_called_like_the_output():
    """Una entrada que se llama como la salida no se pierde."""
    d = K.design("mux", "A", ("A", "x1", "B_2"), "01101001")
    assert [o for _i, o in D.look(d).rows] == list("01101001") and D.look(d).outs == ("Y",)


def test_a_block_is_one_load():
    """Cada entrada de un decodificador de 4 va a una patilla: salía «fan-out 9», que son las puertas de dentro."""
    values = "0000111100010001"
    d = K.design("decodificador", "Y", tuple("ABCD"), values)
    assert not d.drc()
    for k in range(9):                                      # nueve inversores sí son demasiada carga
        n, o = d.add_gate("NOT"), f"Z{k}"
        d.elements[o] = {"type": "OUTPUT", "x": 0, "y": 0}
        d.connect("A", n, 0)
        d.connect(n, o, 0)
    assert [(h.elemento, str(h.mensaje)) for h in d.drc()] == [("A", "fan-out 10 mayor que 8")]
