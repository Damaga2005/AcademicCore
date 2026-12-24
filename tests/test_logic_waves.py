# SPDX-License-Identifier: MIT
"""UI-11, cronogramas. Los circuitos se comparan con simulaciones escritas aquí, instante a instante o ciclo a ciclo."""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from academic_core.application import logic_waves as W
from academic_core.application.logic_netlist import read
from academic_core.application.logic_table import read as read_table
from academic_core.errors import ValidationError

USUAL = {k: v[1] for k, v in W.TIMES.items()}
IDEAL = USUAL | {"gate": "0", "tcq": "0", "setup": "0", "hold": "0"}


def _sim(text: str, drawn: dict[str, str], **times) -> W.Found:
    return W.simulate(text, drawn, USUAL | times)


# -- leer el circuito

def test_what_is_a_signal_and_what_a_product():
    net = read("Y = AB + EN·load'\nQ1 = D(AB, CLK)")
    assert net.inputs == ("CLK", "AB", "EN", "load")        # AB entra sola en un biestable: es una señal
    assert read("Y = AB + EN").inputs == ("A", "B", "EN") and "A·B" in read("Y = AB + EN").notes[0]
    assert read("bus2 = A1·x_1").inputs == ("A1", "x_1")


@pytest.mark.parametrize(("text", "says"), [
    ("", "al menos una"), ("Y", "una señal por línea"), ("Y = A\nY = B", "Línea 2: «Y» ya está"), ("Y = (A + B", "Línea 1: falta cerrar"), ("Q = D(A)", "falta el reloj"), ("Q = JK(J, CLK)", "JK(j, k, CLK)"),
    ("A = B\nB = A\nC = D", "nadie le da un valor"), ("Q = LATCH(D, ↓E)", "un latch mira el nivel"), ("Q = D(A, CLK, ini=2)", "«ini» es"), ("or = A", "es una operación"), ("Q = T(1, Q)", "ninguna entrada"), ("Y = A +", "Línea 1"), ("Q = D(A, CLK, clr=R, B)", "van al final"),
    ("Y = " + "+".join(f"x{i}" for i in range(17)), "Como mucho 16"), ("\n".join(f"y{i} = A" for i in range(33)), "Como mucho 32"),
])
def test_what_cannot_be_read_is_said(text, says):
    with pytest.raises(ValidationError) as e:
        read(text)
    assert says in W.failure(e.value) and "z1" not in W.failure(e.value)


# -- puertas

def test_gates_against_python():
    """Funciones al azar, con operaciones y paréntesis: el valor asentado es el de Python."""
    rnd = random.Random(4)

    def grow(d):
        if d == 0 or rnd.random() < 0.2:
            n = rnd.choice("ABCE")
            return n, n
        op, sign = rnd.choice([("·", "&"), ("+", "|"), ("⊕", "^")])
        (a, pa), (b, pb) = grow(d - 1), grow(d - 1)
        s, p = f"({a}{op}{b})", f"({pa}{sign}{pb})"
        return (s + "'", f"(1-{p})") if rnd.random() < 0.3 else (s, p)

    for _ in range(60):
        s, p = grow(4)
        net = read(f"Y = {s}")
        n = 1 << len(net.inputs)
        drawn = {x: "".join(str(m >> (len(net.inputs) - 1 - i) & 1) for m in range(n)) for i, x in enumerate(net.inputs)}
        f = _sim(f"Y = {s}", drawn, step="50")
        want = "".join(str(eval(p, {x: int(drawn[x][m]) for x in net.inputs})) for m in range(n))  # noqa: S307
        assert W.expected(f, "Y") == want
        assert all(W.evaluate(net.made["Y"], {x: drawn[x][m] for x in net.inputs}) == want[m] for m in range(n)) if hasattr(net.made["Y"], "args") else True
        text = W.as_function(f, net.inputs, "Y")
        assert "d(" not in text and read_table(text).outs[0][1] == want


def test_many_inputs_are_split_and_still_right():
    names = [f"x{i}" for i in range(12)]
    for op, fn in (("NAND", lambda b: not all(b)), ("NOR", lambda b: not any(b)), ("XNOR", lambda b: not sum(b) % 2)):
        rnd = random.Random(op)
        bits = [[1] * 12, [0] * 12] + [[rnd.randint(0, 1) for _ in names] for _ in range(6)]
        f = _sim(f"Y = {op}({','.join(names)})", {x: "".join(str(b[i]) for b in bits) for i, x in enumerate(names)})
        assert W.expected(f, "Y") == "".join(str(int(fn(b))) for b in bits)


def test_the_false_pulse_has_the_width_of_the_inverter():
    f = _sim("Y = A·S + B·S'", {"A": "1" * 8, "B": "1" * 8, "S": "00110011"}, gate="1,5")
    found = W.blips(f)
    # al bajar S, su AND cae en 1,5 ns y la otra espera además al inversor: 1,5 ns a cero, desde 40 + 3
    assert [(b.time, b.width, b.settled) for b in found] == [(Decimal(40), Decimal("1.5"), True)]
    assert [(e[0], e[2]) for e in f.tracks["Y"].edges] == [(Decimal(43), "0"), (Decimal("44.5"), "1")]
    assert W.blips(_sim("Y = A·S + B·S' + A·B", {"A": "1" * 8, "B": "1" * 8, "S": "00110011"})) == []


# -- biestables, contra una máquina escrita aquí

def _next(kind: str, q: int, a: int, b: int) -> int | None:
    return {"D": a, "T": q ^ a, "JK": {(0, 0): q, (0, 1): 0, (1, 0): 1, (1, 1): 1 - q}[a, b], "SR": {(0, 0): q, (0, 1): 0, (1, 0): 1}.get((a, b))}[kind]


@pytest.mark.parametrize("kind", ["D", "T", "JK", "SR"])
@pytest.mark.parametrize("edge", ["", "↓"])
def test_flip_flops_cycle_by_cycle(kind, edge):
    rnd = random.Random(f"{kind}{edge}")
    for _ in range(25):
        n = 32
        # los datos cambian lejos del flanco activo; CLK: 0 1 0 1…, sube en los impares
        still = (lambda k: k % 2 == 0) if not edge else (lambda k: k % 2 == 1)
        a, b, r = [0] * n, [0] * n, [0] * n
        for row, share in ((a, 0.5), (b, 0.5), (r, 0.15)):
            for k in range(n):
                row[k] = int(rnd.random() < share) if k == 0 or still(k) else row[k - 1]
        if kind == "SR":
            b = [y & (1 - x) for x, y in zip(a, b)]
        data = "A, B" if kind in ("JK", "SR") else "A"
        text = f"Q = {kind}({data}, {edge}CLK, clr=R, ini=1)" + ("" if "B" in data else "\nZ = B")
        f = _sim(text, {"CLK": "01" * (n // 2), "A": "".join(map(str, a)), "B": "".join(map(str, b)), "R": "".join(map(str, r))})
        q, want = 1, ""
        for k in range(n):
            if k and k % 2 == (0 if edge else 1):
                q = _next(kind, q, a[k - 1], b[k - 1])
            if r[k]:
                q = 0
            want += str(q)
        assert W.expected(f, "Q") == want and not f.lates


def test_a_latch_follows_while_open():
    rnd = random.Random(8)
    for _ in range(40):
        d, e = [0] * 24, [0] * 24
        for k in range(1, 24):                              # el dato y la habilitación, nunca a la vez
            d[k], e[k] = (rnd.randint(0, 1), e[k - 1]) if k % 2 else (d[k - 1], rnd.randint(0, 1))
        q, want = 0, ""
        for x, y in zip(d, e):
            q = x if y else q
            want += str(q)
        assert W.expected(_sim("Q = LATCH(D, E)", {"D": "".join(map(str, d)), "E": "".join(map(str, e))}), "Q") == want


def test_counters_count():
    f = _sim("Q0 = T(1, CLK)\nQ1 = T(Q0, CLK)\nQ2 = T(Q0·Q1, CLK)", {"CLK": "01" * 12})
    assert list(f.buses) == ["Q[2:0]"] and [r[2] for r in W.bus(f, f.buses["Q[2:0]"], "dec")] == [str(k % 8) for k in range(13)]
    ripple = _sim("Q0 = T(1, ↓CLK)\nQ1 = T(1, ↓Q0)\nQ2 = T(1, ↓Q1)", {"CLK": "01" * 12})
    shown = [int(r[2]) for r in W.bus(ripple, ripple.buses["Q[2:0]"], "dec")]
    assert shown[:7] == [0, 1, 0, 2, 3, 2, 0] and shown[7] == 4          # de 3 a 4 pasa por 2 y por 0
    # el último bit va tres biestables por detrás del reloj
    assert [e[0] for e in ripple.tracks["Q2"].edges] == [Decimal(86), Decimal(166)]


def test_late_data():
    f = _sim("Q = D(D, CLK)", {"D": "0011100000", "CLK": "0101010101"})
    assert [(x.time, x.kind, x.slack) for x in f.lates] == [(Decimal(50), "setup", Decimal(-2))] and W.expected(f, "Q")[5] == "X"
    assert "cambia justo en el flanco" in W.because(f, "Q", 5)
    # un camino de tres puertas (3 ns) entre biestables, con el reloj a 5 ns: 5 − 2 − 3 = 0 de margen
    text = "A1 = D(A1', CLK)\nB1 = D(((A1'·X)'·X)', CLK)"
    drawn = {"CLK": "01" * 6, "X": "1" * 12}
    assert {(x.kind, x.slack) for x in _sim(text, drawn, step="2.5").lates} == {("setup", Decimal(-2))}
    assert _sim(text, drawn, step="3.5").lates == ()
    # el dato sale 2 ns después del flanco: aguanta un hold de 2 pero no de 2,5
    shift = "A1 = D(SI, CLK)\nB1 = D(A1, CLK)"
    drawn = {"CLK": "01" * 6, "SI": "001100110011"}
    assert _sim(shift, drawn, hold="2").lates == ()
    assert {(x.name, x.kind, x.slack) for x in _sim(shift, drawn, hold="2,5").lates} == {("B1", "hold", Decimal("-0.5"))}


def test_loops():
    f = _sim("Q = NAND(S', Qn)\nQn = NAND(R', Q)", {"S": "10000010", "R": "00010000"})
    assert W.expected(f, "Q") == "11100011" and f.net.looped
    ring = _sim("Y = (Y·EN)'", {"EN": "00001111"})
    assert len(ring.tracks["Y"].edges) >= 38                             # oscila cada nanosegundo
    with pytest.raises(Exception) as e:
        _sim("Y = (Y·EN)'", {"EN": "00001111"}, gate="0")
    assert "lazo" in W.failure(e.value)


# -- dibujar

def test_drawing():
    d = {"A": "0" * 8, "B": "0" * 8}
    assert W.painted(d, ["A", "B"], 0, 7, "count", 2) == {"A": "00001111", "B": "00110011"}
    assert W.painted(d, ["A"], 2, 5, "clock")["A"] == "00010100" and W.painted({"A": "0101"}, ["A"], 1, 2, "flip")["A"] == "0011"
    net = read("Q = D(A, CLK)")
    assert W.fitted({"A": "01", "CLK": "01"}, net, 6) == {"CLK": "010101", "A": "011111"} and W.fitted({"A": "010101"}, net, 3)["A"] == "010"


def test_grading():
    f = _sim("Q = D(D, CLK)", {"D": "00111100", "CLK": "01010101"})
    m = W.marked(f, "Q", "0001?111")
    assert (m.right, m.asked, m.total, m.wrong) == (6, 7, 8, (7,)) and m.why == ("Flanco de subida en 70 ns con D = 0 → Q = 0",)


# -- ficheros y medidas

def test_files_there_and_back():
    f = _sim("Q0 = T(1, CLK)\nY = Q0·CLK", {"CLK": "01" * 8})
    g = W.capture(W.as_csv(f))
    assert {n: t.runs for n, t in g.tracks.items()} == {n: t.runs for n, t in f.tracks.items()}
    # el VCD, leído aquí a mano
    text = W.as_vcd(f)
    ids = {line.split()[3]: line.split()[4] for line in text.splitlines() if line.startswith("$var")}
    got, t = {n: [] for n in ids.values()}, 0
    for line in text.split("$enddefinitions $end")[1].splitlines():
        if line.startswith("#"):
            t = int(line[1:])
        elif line[:1] in "01x" and line[1:] in ids:
            got[ids[line[1:]]].append((t, line[0]))
    assert got["Q0"] == [(int(r[0]), r[2]) for r in f.tracks["Q0"].runs]


def test_captures():
    text = "Time [us],D1,D0,EN\n5,0,0,1\n6,0,1,1\n7,1,0,X\n9,1,0,0\n"
    f = W.capture(text)
    assert W.unit_of(text) == "µs" and f.end == 4000 and f.notes and W.bus(f, f.buses["D[1:0]"], "dec")[-1] == (Decimal(2000), Decimal(4000), "2")
    for bad, says in (("t,A\n0,0\n1,2\n", "nivel «2»"), ("t,A\n1,0\n0,1\n", "no puede bajar"), ("hola", "cabecera"), ("t,A,A\n0,0,0\n1,1,1", "repetidos"), ("t,A\n0,0\n0,1\n", "mismo tiempo")):
        with pytest.raises(ValidationError) as e:
            W.capture(bad)
        assert says in W.failure(e.value)


def test_a_capture_that_is_not_combinational():
    f = _sim("Q = D(D, CLK)\nY = D·CLK", {"D": "00110011", "CLK": "01010101"})
    assert W.as_function(f, ("CLK", "D"), "Y") == "F(A,B) = Σm(3)" and W.letters(("A1", "B")) == ["A1", "B"]
    with pytest.raises(ValidationError, match="no depende solo"):
        W.as_function(f, ("CLK", "D"), "Q")


def test_measures():
    f = _sim("Y = CLK'", {"CLK": "0111" * 4})
    m = W.measures(f)[0]
    assert (m["period"], m["rate"], m["duty"], m["least"]) == ("40 ns", "25 MHz", "75 %", "10 ns")
    assert W.say_time(Decimal("0.5")) == "500 ps" and W.say_time(Decimal(1500)) == "1,5 µs" and W.say_rate(Decimal(3)) == "333,333 MHz"
    assert [W.number(13, 4, r) for r in W.RADIX] == ["D", "13", "−3", "1101"]


@pytest.mark.parametrize("i", range(len(W.EXAMPLES)))
def test_the_examples(i):
    _name, text, given = W.EXAMPLES[i]
    net = read(text)
    for n in W.SLOTS:
        f = _sim(text, W.usual(net, n, given))
        assert bool(f.lates) == ("tarde" in W.EXAMPLES[i][0])
        for name in net.made:
            assert ("X" in W.expected(f, name)) == bool(f.lates)
            assert all(W.because(f, name, k) for k in range(n))
