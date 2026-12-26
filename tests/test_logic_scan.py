# SPDX-License-Identifier: MIT
"""Cadena de scan y autoprueba (UI-11): la cadena, contra el circuito con ella puesta; la autoprueba, contra el motor y con cada avería simulada."""

from __future__ import annotations

import random

import pytest

from academic_core.application import logic_drawing as D
from academic_core.application import logic_faults as F
from academic_core.application import logic_playback as P
from academic_core.application import logic_scan as S
from academic_core.application import logic_selftest as B
from academic_core.domain.digital.test_consumo_pipe import ejecutar_bist, simular_scan_chain
from academic_core.errors import ValidationError

MACHINES = ("N1 = Q0'\nN2 = Q1 ⊕ Q0\nQ0 = D(N1, CLK)\nQ1 = D(N2, CLK)\nZ = Q1·Q0",
            "A1 = X·Q0'\nQ0 = D(A1, CLK)\nQ1 = D(X ⊕ Q0, CLK)\nQ2 = D(Q1 + Q0, CLK)\nY = Q2·X + Q1",
            "Q = D(A·B + Q·A', ↓CLK)", "Q1 = D(1, CLK)\nQ2 = D(Q1, CLK)\nF = Q2 ⊕ A", "Q3 = D(SI, CLK)\nQ2 = D(Q3, CLK)\nQ1 = D(Q2, CLK)\nF = Q1·Q2'")


@pytest.mark.parametrize("text", MACHINES)
def test_the_cut_circuit(text):
    """Una fila del circuito cortado es un ciclo del de verdad: mismo estado y entradas, misma salida y siguiente estado."""
    c = F.read(text)
    els, _into, _o = D._simple(D.from_text(text))
    assert len(c.flips) == sum(e["type"] == "DFF" for e in els.values()) and [o for o, _x in c.outs][-len(c.flips):] == [f"{q}+" for q, _x in c.flips]
    assert F.outputs(F.read("\n".join(F.lines(c)))) == F.outputs(c)
    design, r = D.from_text(text), random.Random(4)
    clock = c.clock.lstrip("↓")
    rest, edge = (1, 0) if c.clock.startswith("↓") else (0, 1)
    state, history = "0" * len(c.flips), []
    good = F.outputs(c)
    for _ in range(30):
        pins = "".join(r.choice("01") for _ in c.pins)
        want = "".join(str(o >> int(pins + state, 2) & 1) for o in good)
        for level in (rest, edge):
            history.append({clock: level} | {x: int(b) for x, b in zip(c.pins, pins, strict=True)})
        before = design.evaluar_secuencial(history[:-1])
        assert all(str(before[o]) == want[k] for k, (o, _x) in enumerate(c.outs) if not o.endswith("+"))
        state = want[-len(c.flips):]


@pytest.mark.parametrize("text", MACHINES)
def test_the_chain_on_the_drawing(text):
    """El plan de ciclos, sobre el circuito dibujado con su cadena: por SO sale lo que se dice, ciclo a ciclo."""
    s = F.study(F.read(text))
    p = S.plan(s)
    n = len(s.circuit.flips)
    assert len(p.turns) == S.cycles(n, len(s.tests))
    design = D.from_text(S.with_chain(s.circuit))
    play = P.drawn(design, S.waves(s.circuit, p))
    row = {name: play.line(eid) for name, eid, _k in play.rows}
    so = next(x for x in ("SO", "SO_test") if x in row)
    assert [int(x) for x in row[so][::2]] == [t.so for t in p.turns]
    real = [o for o, _x in s.circuit.outs if not o.endswith("+")]
    for k, t in enumerate(p.turns):
        if not t.shift:
            assert "".join(row[o][2 * k] for o in real) == t.outs
    # y lo que sale por SO en los n ciclos de después de capturar es lo capturado, empezando por el último
    for k, kept in enumerate(p.captured):
        at = (k + 1) * (n + 1)
        assert "".join(str(t.so) for t in p.turns[at:at + n]) == kept[::-1]


def test_the_chain_against_the_engine():
    s = F.study(F.read(MACHINES[1]))
    c, at = s.circuit, len(s.circuit.pins)
    p = S.plan(s)
    for k, m in enumerate(s.tests):
        got = simular_scan_chain([int(b) for b in c.bits(m)[at:]], lambda q, m=m: tuple(int(b) for b in "".join(str(o >> m & 1) for o in s.good)[-3:]))
        load = [t for t in p.turns if t.test == k]
        assert "".join(map(str, got.estado_cargado)) == load[-1].state and "".join(map(str, got.bits_extraidos)) == p.captured[k]


@pytest.mark.parametrize("width", range(2, 13))
def test_generators(width):
    taps = B.full(width)
    assert B.taps_of(B.poly(taps, width)) == (taps, width) == B.taps_of(B.poly(taps, width).replace("⁴", "^4"))
    s, seen = 1, set()
    while s not in seen:
        seen.add(s)
        s = (s >> 1) | ((bin(s & taps).count("1") & 1) << (width - 1))
    assert seen == set(range(1, 1 << width))


def test_known_polynomials():
    """x⁴ + x + 1 es primitivo; x⁴ + x³ + x² + x + 1 es irreducible, pero solo da 5; x⁴ + x² + 1 no lo es: 6 o 3 según dónde empiece."""
    assert [B.period(*B.taps_of(x)) for x in ("x^4 + x + 1", "x^4+x^3+1", "x^4+x^3+x^2+x+1", "x^4+x^2+1", "x^3+x+1")] == [15, 15, 5, 6, 7]
    assert B.period(*B.taps_of("x^4+x^2+1"), 0b1011) == 3


@pytest.mark.parametrize("text", [t for _n, t in F.EXAMPLES] + list(MACHINES[:2]))
@pytest.mark.parametrize("sign", [4, 8])
def test_selftest(text, sign):
    s = F.study(F.read(text))
    u = B.usual(s)
    sign = max(sign, u["sign"]) if len(s.good) > sign else sign
    r = B.run(s, u["poly"], u["seed"], u["cycles"], sign)
    c, n = s.circuit, len(s.circuit.inputs)
    everything = (1 << c.rows) - 2                          # todas las filas menos la 0
    assert {t.row for t in r.turns} == set(range(1, c.rows)) and r.period == len(r.turns)
    assert set(r.missed) == {g for g in s.groups if not g.seen & everything}
    # la firma de cada avería, simulando el registro entero y no solo la diferencia
    def signature(outs):
        v = 0
        for t in r.turns:
            v = (v >> 1 | (bin(v & B.full(sign)).count("1") & 1) << (sign - 1)) ^ int("".join(str(o >> t.row & 1) for o in outs), 2)
        return v
    assert r.signature == signature(s.good) and set(r.masked) == {g for g in s.groups if g not in r.missed and signature(g.outs) == r.signature}
    assert r.seen()[-1] == sum(len(g.faults) for g in s.groups if g not in r.missed) and n == r.width


def test_selftest_against_the_engine():
    s = F.study(F.read("N1 = A·B\nN2 = C ⊕ E\nF = N1 + N2\nG = N1·N2"))
    taps = B.full(4)
    r = B.run(s, B.poly(taps, 4), "1001", "40", 4)
    engine = ejecutar_bist(taps, 0b1001, 4, 40, lambda v: int("".join(str(o >> v & 1) for o in s.good), 2))
    assert engine.firma_misr == r.signature and engine.vectores_generados == tuple(t.state for t in r.turns)


@pytest.mark.parametrize("args, says", [(("x^2 + x + 1", "1", "3", 8), "al menos 3 bits"), (("x^3 + x", "1", "3", 8), r"le falta el \+ 1"), (("hola", "1", "3", 8), "x\\^4"), (("x^3 + x + 1", "000", "3", 8), "del 0 no saldría"),
                                        (("x^3 + x + 1", "1", "0", 8), "de 1 a"), (("x^3 + x + x + 1", "1", "3", 8), "repetido"), (("x^13 + x + 1", "1", "3", 8), "hasta grado"), (("x^3 + x + 1", "1", "3", 3), "firma")])
def test_wrong(args, says):
    with pytest.raises(ValidationError, match=says):
        B.run(F.study(F.read(F.EXAMPLES[0][1])), *args)


@pytest.mark.parametrize("text, says", [("Q = T(A, CLK)", "tipo D"), ("Q = D(A, CLK, clr=R)", "sin borrado"), ("Q = D(A, CLK)\nP = D(A, ↓CLK)", "mismo reloj"), ("Q = D(A, B·C)", "mismo reloj"), ("Q = D(A, CLK)\nF = CLK·A", "El reloj")])
def test_what_does_not_fit(text, says):
    with pytest.raises(ValidationError, match=says):
        F.read(text)


@pytest.mark.parametrize("kind", ["chain", "time", "lfsr", "sign"])
def test_exercises(kind):
    """La respuesta, rehecha aquí a mano; y cada equivocación prevista se corrige como error."""
    import re

    from academic_core.application import logic_test_drill as T
    for seed in range(40):
        t = T.task(kind, seed)
        if kind == "chain":
            want = re.search(r"= (\d+)\?", t.text)[1]
            state = [None] * len(want)
            for b in t.answer:
                state = [b, *state[:-1]]
            assert "".join(state) == want
        elif kind == "time":
            n, k = map(int, re.search(r"tiene (\d+) .* pasan (\d+) ", t.text).groups())
            assert int(t.answer) == sum(1 for _ in range(k) for _ in range(n + 1)) + n
        else:
            powers = [0 if x == "1" else int(x[1:].translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")) or 1) for x in re.search(r"marca (x.*?)(?::|\))", t.text)[1].split(" + ")]
            width, taps = powers[0], powers[1:]
            def go(s, taps=taps, width=width):
                return str(sum(int(s[width - 1 - i]) for i in taps) % 2) + s[:-1]
            if kind == "lfsr":
                s = re.search(r"Empieza en (\d+)", t.text)[1]
                for _ in range(3):
                    s = go(s)
            else:
                s = "0" * width
                for w in re.findall(r"[01]+", t.given[0]):
                    s = "".join(str(int(a) ^ int(b)) for a, b in zip(go(s), w, strict=True))
            assert s == t.answer
        assert T.judge(t.answer, t) == (True, "Correcto.")
        for wrong, said in t.slips:
            assert T.judge(wrong, t) == (False, said)
        with pytest.raises(ValidationError):
            T.judge("?", t)
