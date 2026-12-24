# SPDX-License-Identifier: MIT
"""El logigrama y lo que se dice de él. Los valores se comparan con una evaluación de las puertas escrita aquí, no con la del motor."""

from __future__ import annotations

import random
from collections import Counter
from itertools import product

import pytest

from academic_core.application import logic_drawing as D
from academic_core.application import logic_parts as P
from academic_core.application import logic_waves as W
from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_galeria import EJEMPLOS, ejemplo
from academic_core.application.logic_netlist import read
from academic_core.errors import ValidationError

GATE = {"NOT": lambda v: 1 - v[0], "AND": all, "OR": any, "XOR": lambda v: sum(v) % 2, "NAND": lambda v: not all(v), "NOR": lambda v: not any(v), "XNOR": lambda v: 1 - sum(v) % 2}


def _by_hand(design: DigitalDesign, values: dict[str, int]) -> dict[str, int]:
    """Cada red de un circuito sin memoria ni buses, puerta a puerta."""
    into = {(d, p): s for s, d, p in design.wires}

    def at(k: str) -> int:
        e = design.elements[k]
        if e["type"] == "INPUT":
            return values[k]
        if e["type"].startswith("CONST"):
            return int(e["type"][-1])
        if e["type"] == "OUTPUT":
            return at(into[k, 0])
        return int(GATE[e["type"]]([at(into[k, p]) for p in range(e["n"])]))
    return {k: at(k) for k in design.elements}


def _random(rnd: random.Random) -> DigitalDesign:
    d = DigitalDesign()
    for k in range(rnd.randint(2, 4)):
        d.rename(d.add_input(), "ABCD"[k])
    for _ in range(rnd.randint(2, 9)):
        kind = rnd.choice(list(GATE))
        sources = [k for k, e in d.elements.items() if e["type"] != "OUTPUT"]
        g = d.add_gate(kind)
        if kind != "NOT":
            d.set_arity(g, rnd.randint(2, 4))
        for p in range(d.elements[g]["n"]):
            d.connect(rnd.choice(sources), g, p)
    used = {s for s, _d, _p in d.wires}
    for k in [k for k, e in d.elements.items() if e["type"] in GATE and k not in used]:
        d.connect(k, d.add_output(), 0)
    return d


def _kinds(elements: dict) -> Counter:
    return Counter(e["type"] for e in elements.values() if e["type"] not in ("INPUT", "OUTPUT"))


@pytest.mark.parametrize("seed", range(40))
def test_a_random_drawing_written_and_read_again(seed):
    """El texto da el mismo circuito: las mismas salidas en todas las filas y, si no había puertas repetidas, las mismas puertas."""
    d = _random(random.Random(seed))
    net = read(D.to_text(d))
    again = D.from_text(D.to_text(d))
    ins = [k for k, e in d.elements.items() if e["type"] == "INPUT"]
    outs = [k for k, e in d.elements.items() if e["type"] == "OUTPUT"]
    for bits in product((0, 1), repeat=len(ins)):
        a, b = (_by_hand(x, dict(zip(ins, bits))) for x in (d, again))
        for o in outs:
            assert a[o] == (b[o] if o in b else b[net.taps[o]]), D.to_text(d)
    pins = Counter((e["type"], tuple(s for s, t, _p in sorted(d.wires, key=lambda w: w[2]) if t == k)) for k, e in d.elements.items() if e["type"] in GATE)
    if max(pins.values()) == 1:
        assert _kinds(again.elements) == _kinds(d.elements)


@pytest.mark.parametrize("seed", range(25))
def test_the_table_and_the_comparison(seed):
    d = _random(random.Random(1000 + seed))
    f = D.look(d)
    assert not f.problem and f.count == dict(_kinds(d.elements))
    for a, z in f.rows:
        got = _by_hand(d, {k: int(v) for k, v in zip(f.inputs, a)})
        assert "".join(str(got[o]) for o in f.outs) == z
    text = D.to_text(d)
    ok, _said, case = D.compare(d, text)
    assert ok and not case
    o = f.outs[0]
    line = next(x for x in text.splitlines() if x.startswith(f"{o} = "))
    ok, said, case = D.compare(d, text.replace(line, f"{o} = ({line.split(' = ', 1)[1]})'"))
    assert not ok and o in said and set(case) == {k for k, e in d.elements.items() if e["type"] == "INPUT"}


@pytest.mark.parametrize("seed", range(25))
def test_a_change_step_by_step(seed):
    """Con retardo 1 en cada puerta: en el instante t, una puerta vale lo que daban sus entradas en t − 1. Se simula aquí y se comparan todos los cambios."""
    rnd = random.Random(2000 + seed)
    d = _random(rnd)
    ins = [k for k, e in d.elements.items() if e["type"] == "INPUT"]
    before = {k: rnd.randint(0, 1) for k in ins}
    after = {**before, (x := rnd.choice(ins)): 1 - before[x]}
    into = {(t, p): s for s, t, p in d.wires}
    now = _by_hand(d, before)
    want = []
    state = dict(now)
    now = {**now, x: after[x]}
    want.append((0, x, state[x], after[x]))
    for t in range(1, 30):
        new = dict(now)
        for k, e in d.elements.items():
            if e["type"] in GATE:
                new[k] = int(GATE[e["type"]]([now[into[k, p]] for p in range(e["n"])]))
        want += [(t, k, now[k], new[k]) for k in new if new[k] != now[k]]
        now = new
    steps = D.spread(d, before, after, state)
    assert sorted((int(s.at), s.net, int(s.before), int(s.after)) for s in steps) == sorted(want)
    assert all(s.path[0] == x and s.net in s.path for s in steps) and steps[0].why == "la cambias tú"


def test_whether_it_can_blink():
    mux = ejemplo("mux2")
    (name, good, text), = D.risks(mux, {"D0": 1, "D1": 1, "S": 0}, {"D0": 1, "D1": 1, "S": 1})
    assert name == "Y" and not good and "quedarse en 1" in text and "S → not1" in text
    (_n, good, text), = D.risks(mux, {"D0": 0, "D1": 1, "S": 0}, {"D0": 0, "D1": 1, "S": 1})
    assert good and text == "Pasa de 0 a 1 de una vez."
    (_n, good, text), = D.risks(mux, {"D0": 0, "D1": 0, "S": 0}, {"D0": 0, "D1": 0, "S": 1})
    assert good and text == "No cambia."
    (_n, good, text), = D.risks(D.from_text("Y = A ⊕ B"), {"A": 0, "B": 1}, {"A": 1, "B": 0})
    assert not good and "varias entradas" in text
    with pytest.raises(ValidationError, match="biestables"):
        D.risks(D.from_text("Q = D(A, CLK)"), {}, {"A": 1})


@pytest.mark.parametrize("e", EJEMPLOS, ids=lambda e: e.id)
def test_the_gallery_as_text(e):
    d = e.construir()
    assert D.compare(d, D.to_text(d))[0]
    assert D.look(d).problem == ""


def test_buses_from_the_heaviest_bit():
    f = D.look(ejemplo("gray4"))
    assert f.inputs == ("B_3", "B_2", "B_1", "B_0") and f.outs == ("G_3", "G_2", "G_1", "G_0")
    assert all(int(z, 2) == int(a, 2) ^ int(a, 2) >> 1 for a, z in f.rows)
    ok, said, case = D.compare(ejemplo("comparador"), "GT = A1 B1'")
    assert not ok and "GT" in said and case["A"] > case["B"]


@pytest.mark.parametrize("name", [t[0] for t in W.EXAMPLES])
def test_the_written_examples_drawn(name):
    text = next(t[1] for t in W.EXAMPLES if t[0] == name)
    a, b = read(text), read(D.to_text(D.from_text(text)))
    assert _kinds(a.elements) == _kinds(b.elements)
    assert {k: (f.kind, f.falling, f.start) for k, f in a.flips.items()} == {k: (f.kind, f.falling, f.start) for k, f in b.flips.items()}


def test_flip_flops_keep_everything():
    text = "entradas: DATO, CLK, RST\nQ = D(DATO, ↓CLK, pre=DATO·RST, clr=RST, ini=1)\nZ = LATCH(Q, CLK', ini=X)"
    d = D.from_text(text)
    q = next(e for e in d.elements.values() if e["type"] == "DFF")
    assert q["flanco"] == "desc" and q["inicial"] == 1 and q["asincronas"] is True
    lines = D.to_text(d).splitlines()
    assert lines[0] == "entradas: CLK, DATO, RST" and "Q = D(DATO, ↓CLK, pre=and1, clr=RST, ini=1)" in lines and "Z = LATCH(Q, CLK', ini=X)" in lines
    d.elements[next(k for k, e in d.elements.items() if e["type"] == "DLATCH")]["flanco"] = "desc"
    z = read(D.to_text(d))                                  # abierto a 0 de un reloj negado: abierto con el reloj a 1
    assert z.elements["Z"]["flanco"] == "asc" and z.pins["Z"] == (("Q",), "CLK")


def test_state_tables():
    s = D.states(D.from_text("Q0 = T(1, CLK)\nQ1 = T(Q0, CLK)\nQ2 = T(Q0·Q1, CLK)"))
    assert s.flips == ("Q2", "Q1", "Q0") and [(int(a, 2), int(c, 2)) for a, _x, c, _z in s.rows] == [(k, (k + 1) % 8) for k in range(8)]
    s = D.states(D.from_text("Q1 = D(X, CLK)\nQ2 = D(Q1, CLK)\nP = Q1·Q2'"))
    assert s.outs == ("P",) and {(q, x): (n, p) for q, x, n, p in s.rows} == {(f"{a}{b}", str(x)): (f"{b}{x}", str(b & (1 - a))) for a, b, x in product((0, 1), repeat=3)}
    s = D.states(D.from_text("Q0 = D(Q1', CLK)\nQ1 = D(Q0, CLK)"))
    assert [r[0] for r in s.rows] == ["00", "01", "10", "11"]
    for text, word in (("Q = LATCH(D, E)", "latch"), ("Q = T(1, CLK)\nR = T(1, Q)", "mismo flanco"), ("Q = D(A, CLK, clr=R)", "borrado"), ("Q = D(A, CLK, ini=X)", "empieza")):
        with pytest.raises(ValidationError, match=word):
            D.states(D.from_text(text))


def test_what_is_missing_is_said():
    d = DigitalDesign()
    d.add_input()
    g = d.add_gate("AND")
    assert D.look(d).problem == f"A «{g}» le falta algo por conectar."
    d.connect("in1", g, 0)
    d.connect("in1", g, 1)
    assert "salida" in D.look(d).problem
    assert "lazo" in D.look(D.from_text("Q = (S'·Qn)'\nQn = (R'·Q)'")).problem
    with pytest.raises(ValidationError, match="al menos una puerta"):
        D.to_text(DigitalDesign())
    bus = DigitalDesign()
    bus.add_input()
    b = bus.add_gate("BUFIF1")
    bus.connect("in1", b, 0)
    bus.connect("in1", b, 1)
    bus.connect(b, bus.add_output(), 0)
    assert D.look(bus).kind == "bus"
    with pytest.raises(ValidationError, match="tres estados"):
        D.to_text(bus)
    mux = ejemplo("mux2")
    for text, word in (("Z = A", "Z"), ("Y = A", "entrada A"), ("Y = D0 +", "Línea"), ("Y = Y D0", "sí misma")):
        with pytest.raises(ValidationError, match=word):
            D.compare(mux, text)
    with pytest.raises(ValidationError, match="qué salida"):
        D.compare(ejemplo("semisumador"), "A·B")
    assert D.compare(mux, "D0 S' + D1 S")[0]


def test_declared_inputs():
    net = read("entradas: DATO, B\nY = DATO·B")
    assert net.inputs == ("DATO", "B") and not net.notes
    assert read("Y = DATO·B").inputs == ("D", "A", "T", "O", "B")
    for text, word in (("entradas: 2A\nY = B", "no sirve"), ("entradas: Y\nY = B", "está definida"), ("entradas: AND\nY = B", "no sirve")):
        with pytest.raises(ValidationError, match=word):
            read(text)


@pytest.mark.parametrize("kind", [k for _g, rows in P.GROUPS for k, _n in rows if k.startswith("=")])
def test_every_block_can_be_placed_and_changed(kind):
    d = DigitalDesign()
    eid = d.add_msi(kind[1:], P.M.PLANTILLAS.get(kind[1:], {}))
    params = {**P.M.PLANTILLAS.get(kind[1:], {})}
    for f in P.block_fields(kind[1:], params):
        text = ("1" if f["value"] else "0") if f["kind"] == "bool" else f["value"]
        assert P.block_value(params[f["id"]], text) == params[f["id"]], f
        for option in f["options"]:
            d.set_msi(eid, {**params, f["id"]: option})


def test_every_block_of_the_engine_is_listed():
    assert {k[1:] for _g, rows in P.GROUPS for k, _n in rows if k.startswith("=")} == set(P.M.CATALOGO)
    with pytest.raises(ValidationError, match="entero"):
        P.block_value(4, "x")
    with pytest.raises(ValidationError, match="corchetes"):
        P.block_value([1], "1, 2")
