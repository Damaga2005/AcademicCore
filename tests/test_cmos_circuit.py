# SPDX-License-Identifier: MIT
"""Los circuitos CMOS a nivel de transistor. Las redes se comprueban con otro método: buscando caminos en el grafo de transistores."""

from __future__ import annotations

import random
from dataclasses import replace
from fractions import Fraction
from itertools import product

import pytest

from academic_core.application import cmos_circuit as C
from academic_core.domain.digital import redes_cmos as R
from academic_core.errors import ValidationError

DATA = {k: v for k, _l, _u, v in C.DATA}


def _random_net(rnd: random.Random, depth: int = 3) -> tuple:
    if depth == 0 or rnd.random() < 0.3:
        return ("g", rnd.choice("ABCD"))
    return R.plana((rnd.choice("sp"), tuple(_random_net(rnd, depth - 1) for _ in range(rnd.randint(2, 3)))))


def _edges(r: tuple, a: str, b: str, out: list) -> None:
    """La red como grafo: un arco por transistor."""
    if r[0] == "g":
        out.append((a, b, r[1]))
    elif r[0] == "p":
        for x in r[1]:
            _edges(x, a, b, out)
    else:
        mids = [a, *(f"{a}.{b}.{len(out)}.{k}" for k in range(1, len(r[1]))), b]
        for x, p, q in zip(r[1], mids, mids[1:]):
            _edges(x, p, q, out)


def _reaches(edges: list, on) -> bool:
    seen, todo = {"a"}, ["a"]
    while todo:
        x = todo.pop()
        for p, q, g in edges:
            if on(g):
                for y, z in ((p, q), (q, p)):
                    if y == x and z not in seen:
                        seen.add(z)
                        todo.append(z)
    return "b" in seen


def _ohms(edges: list, on) -> Fraction:
    """La resistencia entre los extremos por el método de los nodos, con resistencias de 1."""
    live = [(p, q) for p, q, g in edges if on(g)]
    seen, todo = {"a"}, ["a"]
    while todo:
        x = todo.pop()
        for p, q in live:
            for y, z in ((p, q), (q, p)):
                if y == x and z not in seen:
                    seen.add(z)
                    todo.append(z)
    nodes = sorted(seen - {"b"})
    m = [[Fraction(0)] * (len(nodes) + 1) for _ in nodes]
    for p, q in live:
        if p in seen:
            for y, z in ((p, q), (q, p)):
                if y in nodes:
                    m[nodes.index(y)][nodes.index(y)] += 1
                    if z in nodes:
                        m[nodes.index(y)][nodes.index(z)] -= 1
    m[nodes.index("a")][-1] = Fraction(1)                   # 1 A
    for k in range(len(nodes)):
        r = next(i for i in range(k, len(nodes)) if m[i][k])
        m[k], m[r] = m[r], m[k]
        m[k] = [x / m[k][k] for x in m[k]]
        for i in range(len(nodes)):
            if i != k and m[i][k]:
                m[i] = [x - m[i][k] * y for x, y in zip(m[i], m[k])]
    return m[nodes.index("a")][-1]


@pytest.mark.parametrize("seed", range(40))
def test_a_network_against_its_graph(seed):
    r = _random_net(random.Random(seed))
    d = R.dual(r)
    assert R.dual(d) == r and R.plana(r) == r
    for net, kind in ((r, "n"), (d, "p")):
        edges: list = []
        _edges(net, "a", "b", edges)
        assert len(edges) == sum(1 for _ in R.hojas(net))
        for bits in product((0, 1), repeat=4):
            v = dict(zip("ABCD", bits))
            on = lambda g: v[g] == (kind == "n")  # noqa: E731, B023
            assert (R.conduce(net, v, kind) == 1) == _reaches(edges, on)
            if _reaches(edges, on):
                assert R.cuadros(net, v, kind) == _ohms(edges, on)
                assert {g for _p, g in R.camino(net, v, kind)} <= {g for g in v if on(g)}
    for bits in product((0, 1), repeat=4):                  # la dual conduce justo cuando la otra no
        v = dict(zip("ABCD", bits))
        assert R.conduce(r, v, "n") + R.conduce(d, v, "p") == 1


@pytest.mark.parametrize("seed", range(40))
def test_every_way_of_building_a_function(seed):
    rnd = random.Random(seed)
    n = rnd.randint(2, 4)
    ones = rnd.sample(range(1 << n), rnd.randint(1, (1 << n) - 1))
    text = "Y = " + " + ".join("·".join(x + ("" if m >> (n - 1 - i) & 1 else "'") for i, x in enumerate("ABCD"[:n])) for m in ones)
    name, names, ways = C.synthesize(text)
    assert name == "Y" and names == tuple("ABCD"[:n]) and ways
    assert "Una puerta" in {w.title for w in ways}
    assert [w.transistors for w in ways] == sorted(w.transistors for w in ways)
    for w in ways:
        again = C.read(w.text).circuit
        assert again.transistores == w.transistors
        for m, r in enumerate(R.tabla(R.Circuito(names, again.elementos))):
            assert r.valores["Y"] == int(m in ones) and set(r.estados.values()) == {"ok"}


@pytest.mark.parametrize(("text", "count"), [("(A·B)'", 4), ("A·B", 6), ("(A+B+C)'", 6), ("(A·B + C·D)'", 8), ("A ⊕ B", 12), ("A·B + A·C", 8), ("A'", 2), ("((A+B)·C)'", 6)])
def test_known_counts(text, count):
    """Los de cualquier libro: 2 por entrada, y 2 más por inversor."""
    assert C.synthesize(text)[2][0].transistors == count


def test_factoring_takes_out_what_repeats():
    r = R.factoriza([frozenset("AB"), frozenset("AC"), frozenset("AD"), frozenset("E")])
    assert C.said(r) == "A·(B + C + D) + E"
    assert C.said(R.factoriza([frozenset("A"), frozenset("AB")])) == "A"


def test_what_each_line_means():
    w = C.read("F = A·B + C'")
    assert w.circuit.transistores == 10 and "siempre niega" in w.notes[0] and w.outs == ("F",)
    assert C.read("nA = A'\nF = (A'·B)'").circuit.nodos == ("nA", "F")                     # aprovecha el inversor escrito
    w = C.read("entradas: DATO\nF = DATO' [WN=1.5, W_P = 3 C=20 fF]")
    assert w.circuit.entradas == ("DATO",) and dict(w.circuit.elementos[0].medidas) == {"wn": Fraction(3, 2), "wp": 3} and w.loads == {"F": Fraction(20, 10**15)}
    w = C.read("F = AB'")
    assert [r.valores["F"] for r in R.tabla(w.circuit)] == [0, 0, 1, 0]                     # A·B', no (A·B)'
    w = C.read("F = (A·(B + C)')'")
    assert [r.valores["F"] for r in R.tabla(w.circuit)] == [1, 1, 1, 1, 0, 1, 1, 1]
    for k in (2, 3, 4):
        for op, parity in (("⊕", 1), ("⊙", 0)):
            if op == "⊙" and k > 2:
                continue
            w = C.read("F = " + f" {op} ".join("ABCD"[:k]))
            assert [r.valores["F"] for r in R.tabla(w.circuit)] == [int(m.bit_count() % 2 == parity) for m in range(1 << k)]


@pytest.mark.parametrize(("text", "word"), [("", "al menos una puerta"), ("F", "Línea 1"), ("F = A'\nF = B'", "ya está"), ("F = 1", "constante"), ("F = (A·1)'", "constante"), ("OR = A'", "operación"),
                                            ("F = A' [Q=2]", "corchetes"), ("F = A' [WN=0]", "mayor que cero"), ("F = A' [C=x]", "carga de F"), ("F = PASO(A)", "PASO\\(entrada"), ("F = PASO(A·B, C)", "no una expresión"),
                                            ("F = N(A⊕B) P(A)", "solo van señales"), ("F = (A+B+C+D+E+G+H)'", "6 entradas"), ("F = (A +)'", "Línea 1"), ("entradas: F\nF = A'", "está definida")])
def test_what_does_not_make_sense(text, word):
    with pytest.raises(ValidationError, match=word):
        C.read(text)


def test_pass_transistors_and_memory():
    c = C.read("a = PASO(D, CLK)\nb = a'\nQ = b'").circuit
    assert c.con_memoria
    v = R.evaluar(c, {"D": 1, "CLK": 1})
    assert v.valores["Q"] == 1 and v.estados["a"] == "debil1"
    kept = R.evaluar(c, {"D": 0, "CLK": 0}, v.valores)
    assert kept.valores["Q"] == 1 and kept.estados["a"] == "flotante"
    assert R.evaluar(c, {"D": 0, "CLK": 1}, kept.valores).valores["Q"] == 0
    p = C.read("a = PASOP(D, EN)").circuit
    assert [(r.valores["a"], r.estados["a"]) for r in R.tabla(p)] == [(0, "debil0"), ("Z", "flotante"), (1, "ok"), ("Z", "flotante")]
    t = C.read("a = TG(D, EN)").circuit
    assert t.transistores == 4 and [(r.valores["a"], r.estados["a"]) for r in R.tabla(t)] == [("Z", "flotante"), (0, "ok"), ("Z", "flotante"), (1, "ok")]


def test_a_loop_with_memory_and_one_that_never_settles():
    latch = C.read("Q = (S·P)'\nP = (R·Q)'").circuit
    set_ = R.evaluar(latch, {"S": 0, "R": 1})
    assert (set_.valores["Q"], set_.valores["P"]) == (1, 0) and R.evaluar(latch, {"S": 1, "R": 1}, set_.valores).valores["Q"] == 1
    ring = C.read("A = (E·C)'\nB = A'\nC = B'").circuit
    assert R.evaluar(ring, {"E": 0}).estable and not R.evaluar(ring, {"E": 1}, R.evaluar(ring, {"E": 0}).valores).estable


def test_capacitance_delay_and_power_by_hand():
    """Un inversor que ataca a otro: C_X = C_ox·(W_N·L_N + W_P·L_P) = 2f·(2 + 4) = 12 fF; R_N = 10k/2, R_P = 20k/4."""
    w = C.read("X = A'\nF = X' [C=100f WN=4]")
    d = C.values(DATA | {"wn": "2", "wp": "4"}, w.loads)
    x = R.capacidad(w.circuit, d, "X")
    assert x.total == Fraction(2, 10**15) * (4 + 4) and R.capacidad(w.circuit, d, "F").total == Fraction(100, 10**15)
    t = R.retardo(w.circuit, d, {"A": 0}, {"A": 1})
    assert t.salto("X").hasta == 5000 * x.total and t.salto("F").hasta == 5000 * x.total + Fraction(5000 * 100, 10**15)
    assert C.formula(w.circuit, t, "F") == "R_N·C_X + R_P·C_F" and t.salto("F").causa == "X"
    assert C.formula(w.circuit, R.retardo(w.circuit, d, {"A": 1}, {"A": 0}), "F") == "R_P·C_X + R_N,F·C_F"
    g = {x.nodo: x for x in R.consumo(w.circuit, d, [{"A": 0}, {"A": 1}], Fraction(10**8))}
    assert g["F"].potencia == Fraction(100, 10**15) * 25 * 10**8 and g["X"].subidas == 1
    assert R.area(w.circuit, d) == 2 + 4 + 4 + 4
    twice = R.consumo(w.circuit, d, [{"A": 0}, {"A": 1}, {"A": 0}, {"A": 1}], Fraction(10**8))
    assert {x.nodo: x.subidas for x in twice} == {"X": 2, "F": 2}


@pytest.mark.parametrize("text", ["F = (A·B)' [C=50f]", "F = (C + A·B)' [C=50f]", "X = (A + B)'\nF = (A·B + X)' [C=50f]"])
def test_sizing_makes_both_edges_equal(text):
    w = C.read(text)
    d = C.values(DATA, w.loads)
    s = R.dimensionar(w.circuit, d, "F")
    c = R.con_medidas(w.circuit, "F", wp=s.wp)
    e = next(e for e in c.elementos if e.salida == "F")
    assert s.serie_n * R.resistencia(e, d, "n") == s.serie_p * R.resistencia(e, d, "p")
    c = R.con_medidas(w.circuit, "F", wn=s.como_inversor[0], wp=s.como_inversor[1])
    e = next(e for e in c.elementos if e.salida == "F")
    assert s.serie_n * R.resistencia(e, d, "n") == s.serie_p * R.resistencia(e, d, "p") == d.rsn * d.ln / d.wn


def test_a_node_nobody_moves_has_no_delay():
    c = C.read("nA = A'\nnE = E'\nF = N(nA·E) P(nA·nE)").circuit
    d = C.values(DATA, {})
    t = R.retardo(c, d, {"A": 1, "E": 0}, {"A": 1, "E": 1})
    assert t.salto("F").por_que == "valor" and t.antes.valores["F"] == "Z" and t.ahora.valores["F"] == 1
    t = R.retardo(c, d, {"A": 1, "E": 1}, {"A": 1, "E": 0})
    assert t.salto("F") is None                             # se queda como estaba, con su carga


def test_a_network_by_hand():
    c = C.read("F = (C + A·B)'").circuit
    good = C.judge(c, "F", "p", C.network("C·(A + B)", c))
    assert good == (True, "Correcta en todas las combinaciones.", -1)
    assert C.judge(c, "F", "p", C.network("C·A + C·B", c)) == (True, "Correcta en todas las combinaciones, aunque se puede hacer con 3 transistores en vez de 4.", -1)
    ok, said, row = C.judge(c, "F", "p", C.network("C + A·B", c))
    assert not ok and "cortocircuito" in said and row == 3 and "C = 0, A = 1, B = 1" in said
    ok, said, _row = C.judge(c, "F", "n", C.network("A·B", c))
    assert not ok and "se queda en el aire" in said
    with pytest.raises(ValidationError, match="no está en el circuito"):
        C.network("Z·A", c)
    with pytest.raises(ValidationError, match="solo van"):
        C.network("(A·B)'", c)


@pytest.mark.parametrize("e", C.EXAMPLES, ids=lambda e: e[0])
def test_the_examples(e):
    w = C.read(e[1])
    d = C.values(DATA, w.loads)
    if e[0] == "Anillo":                                    # con EN = 1 no hay estado quieto
        assert [R.oscila(w.circuit, d, {"EN": x}) is not None for x in (0, 1)] == [False, True]
        return
    for s in R.tabla(w.circuit):
        assert "corto" not in s.estados.values() and ("X" not in s.valores.values() or "flotante" in s.estados.values())
    for o in w.outs:
        assert R.peor_retardo(w.circuit, d, o) and R.peor_consumo(w.circuit, d, Fraction(1000))[0] > 0


# --------------------------------------------------------------------------- lazos que oscilan

def _ring(stages: int, start: str = "V{n}'"):
    lines = ["V1 = " + start.format(n=stages)] + [f"V{k} = V{k - 1}'" for k in range(2, stages + 1)]
    w = C.read("\n".join(lines))
    return w.circuit, C.values({k: v for k, _l, _u, v in C.DATA}, w.loads)


@pytest.mark.parametrize("n", [3, 5, 7])
def test_a_ring_against_the_closed_formula(n):
    """T = N·(t_PHL + t_PLH), con los retardos de un inversor que mueve a otro igual, calculados a mano."""
    c, d = _ring(n)
    q = d.cox * (d.wn * d.ln + d.wp * d.lp)
    o = R.oscila(c, d, {})
    assert o.periodo == n * q * (d.rsn * d.ln / d.wn + d.rsp * d.lp / d.wp)
    assert len(o.cambios) == 2 * n and sum(x[3] for x in o.cambios) == o.periodo


def test_an_even_ring_and_a_stopped_one_are_quiet():
    c, d = _ring(4)
    assert R.oscila(c, d, {}) is None
    c, d = _ring(3, "(EN·V{n})'")
    assert R.oscila(c, d, {"EN": 0}) is None and R.oscila(c, d, {"EN": 1}) is not None
    w = C.read("Q = (S·P)'\nP = (R·Q)'")                   # un latch: dos estados quietos
    assert all(R.oscila(w.circuit, d, w.circuit.vector(m)) is None for m in range(4))
    w = C.read("a = PASO(b, EN)\nb = a'")                   # con transistor de paso no se asegura nada
    assert R.oscila(w.circuit, d, {"EN": 1}) is None


def test_a_ring_against_a_step_by_step_simulation():
    """Anillo con NAND y una carga: contra una simulación de paso fijo escrita aquí."""
    c, d = _ring(3, "(EN·V{n})'")
    d = replace(d, cargas={"V2": Fraction("3e-15")})
    q = {k: float(R.capacidad(c, d, k).total) for k in c.nodos}
    rn, rp = float(d.rsn * d.ln / d.wn), float(d.rsp * d.lp / d.wp)
    v, count, ups, dt = {"V1": 1, "V2": 0, "V3": 0}, dict.fromkeys(c.nodos, 0), [], 2e-15
    late = {k: (int(round((2 * rn if k == "V1" else rn) * q[k] / dt)), int(round(rp * q[k] / dt))) for k in c.nodos}
    for step in range(2_000_000):
        want = {"V1": 1 - v["V3"], "V2": 1 - v["V1"], "V3": 1 - v["V2"]}
        for k in c.nodos:
            count[k] = count[k] + 1 if want[k] != v[k] else 0
        for k in c.nodos:
            if count[k] and count[k] >= late[k][want[k]]:
                v[k], count[k] = want[k], 0
                if k == "V1" and v[k]:
                    ups.append(step)
        if len(ups) == 6:
            break
    assert (ups[-1] - ups[-2]) * dt == pytest.approx(float(R.oscila(c, d, {"EN": 1}).periodo), rel=0.01)
