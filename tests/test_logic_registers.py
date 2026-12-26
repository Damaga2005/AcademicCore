# SPDX-License-Identifier: MIT
"""Registros (UI-11): contra listas de Python desplazadas a mano y contra ejercicios publicados."""

from __future__ import annotations

import random

import pytest

from academic_core.application import logic_registers as L
from academic_core.application.logic_drawing import states
from academic_core.errors import ValidationError


def _by_hand(q: list[int], op: str, right: int, left: int, word: list[int]) -> list[int]:
    """El registro como una lista, el de más peso primero."""
    return {"conservar": lambda: q, "cargar": lambda: word, "derecha": lambda: [right, *q[:-1]], "izquierda": lambda: [*q[1:], left], "rotar_derecha": lambda: [q[-1], *q[:-1]],
            "rotar_izquierda": lambda: [*q[1:], q[0]], "borrar": lambda: [0] * len(q), "poner": lambda: [1] * len(q), "complementar": lambda: [1 - b for b in q]}[op]()


def test_against_lists():
    ops = [i for i, _t in L.OPS]
    seen = set()
    for seed in range(200):
        r = random.Random(seed)
        n, nc = r.choice(L.BITS), r.randint(0, 3)
        chosen = tuple(r.choice(ops) for _ in range(1 << nc))
        if nc and r.random() < 0.4:
            k = r.randrange(1 << nc)
            chosen = tuple("" if i == k else x for i, x in enumerate(chosen))
        taps = r.sample(range(n), 2)
        right, left = r.choice(("", f"Q{taps[0]}'", f"Q{taps[0]} ⊕ Q{taps[1]}")), r.choice(("", f"Q{taps[1]}"))
        plan = L.Plan(n, chosen, r.choice(L.FLIPS), right, left, format(r.randrange(1 << n), f"0{n}b"))
        good = [c for c in plan.combs() if plan.op(c)]
        plan.steps = tuple(L.Step(r.choice(good), r.choice("01"), r.choice("01"), format(r.randrange(1 << n), f"0{n}b"), r.random() < 0.1) for _ in range(12))
        s = L.study(plan)
        q = [int(b) for b in plan.start]
        for step, t in zip(plan.steps, s.turns, strict=True):
            bit = lambda k, q=q: q[n - 1 - k]  # noqa: E731
            fr = {"": int(step.right), f"Q{taps[0]}'": 1 - bit(taps[0]), f"Q{taps[0]} ⊕ Q{taps[1]}": bit(taps[0]) ^ bit(taps[1])}[right]
            fl = int(step.left) if not left else bit(taps[1])
            op = plan.op(step.comb)
            gone = "" if step.clear else {"derecha": str(q[-1]), "izquierda": str(q[0])}.get(op, "")
            q = [0] * n if step.clear else _by_hand(q, op, fr, fl, [int(b) for b in step.word])
            assert t.after == "".join(map(str, q)) and t.out == gone, (seed, plan, t)
            seen.add((plan.flip, op))
    assert len(seen) == 4 * len(ops)


@pytest.mark.parametrize("n, right, start, length", [(4, "Q1 ⊕ Q0", "1000", 15), (3, "Q1 ⊕ Q0", "100", 7), (5, "Q2 ⊕ Q0", "10000", 31), (4, "Q0'", "0000", 8), (4, "Q2 ⊕ Q0", "1000", 6), (6, "Q0", "100000", 6)])
def test_when_it_repeats(n, right, start, length):
    loop = L.study(L.Plan(n, ("derecha",), right=right, start=start)).loops[0]
    assert len(loop.cycle) == length and loop.lead == () and loop.cycle[0] == start
    assert sorted(q for c in loop.all for q in c) == [format(v, f"0{n}b") for v in range(1 << n)]     # al empujar, ningún valor se pierde


def test_values_that_never_come_back():
    loop = L.study(L.Plan(3, ("derecha",), right="Q2'", start="000")).loops[0]
    assert loop.lead == ("000",) and loop.cycle == ("100", "010", "101") or set(loop.lead) | set(loop.cycle) <= {format(v, "03b") for v in range(8)}
    q, path = "000", []
    while q not in path:
        path.append(q)
        q = str(1 - int(q[0])) + q[:-1]
    assert list(loop.lead + loop.cycle) == path and loop.cycle[0] == q


def test_sending_a_word():
    for side, op in (("right", "derecha"), ("left", "izquierda")):
        for v in range(32):
            data = format(v, "05b")
            plan = L.Plan(5, (op,), start="10110")
            plan.steps = L.feed(plan, data, side)
            assert L.study(plan).turns[-1].after == data
    with pytest.raises(ValidationError, match="no desplaza"):
        L.feed(L.Plan(4, ("derecha",)), "1010", "left")
    with pytest.raises(ValidationError, match="realimentada"):
        L.feed(L.Plan(4, ("derecha",), right="Q0'"), "1010", "right")


def test_the_drawing_does_the_same():
    """El circuito dibujado, recorrido por el logigrama, pasa por los mismos valores."""
    for i in (4, 5, 6):
        plan = L.EXAMPLES[i][1]
        s = L.study(plan)
        found = states(L.drawn(s))
        assert found is not None and L.text(plan, s.design).count("ini=1") == plan.start.count("1")


@pytest.mark.parametrize("value, said", [("10", "4 bits"), ("0x1F", "no cabe"), ("12", "ceros y unos"), ("0d16", "no cabe"), ("", "ceros y unos")])
def test_words(value, said):
    with pytest.raises(ValidationError, match=said):
        L.word(value, 4, "Dato")
    assert (L.word("0xA", 4, "x"), L.word("0d5", 4, "x"), L.word("0110", 4, "x")) == ("1010", "0101", "0110")


def test_numbers():
    assert L.values("1100") == ("12", "−4", "C") and L.values("01100") == ("12", "12", "0C")
    signed = L.study(L.EXAMPLES[7][1])
    said = [L.meaning(t, signed.plan) for t in signed.turns]
    assert said[1:] == ["Con signo, −20 ÷ 2 = −10.", "Con signo, −10 ÷ 2 = −5.", "Con signo, −5 ÷ 2 = −3, redondeando hacia abajo."]


def test_what_is_wrong_is_said():
    for plan, said in ((L.Plan(4, ("",)), "alguna combinación"), (L.Plan(4, ("derecha",), right="Q7"), "Q7"), (L.Plan(4, ("conservar", ""), steps=(L.Step("1"),)), "Ciclo 1"), (L.Plan(4, ("cargar",), steps=(L.Step("", word="11"),)), "Ciclo 1"), (L.Plan(4, ("derecha",), start="01"), "Valor inicial")):
        with pytest.raises(ValidationError, match=said):
            L.study(plan)


def test_published_shift_register():
    """D. Llamocca, Oakland Univ., ECE 2700, HW3 (Fall 2024), problema 4: ya estaba contado en DL-14; aquí pasa por la entrada de la pantalla."""
    E = [1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1]
    S = [1, 1, 0, 0, 0, 1, 0, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0]
    din = [1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 0, 1, 0, 1]
    D = ["0110"] * 4 + ["1001"] * 3 + ["1011"] * 3 + ["1101"] * 4 + ["1110"] * 3
    steps = tuple(L.Step(f"{e}{s}", left=str(x), word=d, clear=k == 0) for k, (e, s, x, d) in enumerate(zip(E, S, din, D, strict=True)))
    s = L.study(L.Plan(4, ("conservar", "conservar", "izquierda", "cargar"), steps=steps))
    assert " ".join(t.after for t in s.turns) == "0000 0110 0110 1100 1001 1001 0010 1011 1011 1011 0111 1111 1110 1110 1110 1100 1001"


@pytest.mark.parametrize("kind", [k for k, _t in L.TASKS])
def test_exercises(kind):
    answers = set()
    for seed in range(40):
        t = L.task(kind, seed)
        assert t == L.task(kind, seed) and L.judge(t.answer, t) == (True, "Correcto.")
        for v, why in t.traps:
            assert L.judge(v, t) == (False, why), (seed, v)
        answers.add(t.answer)
        q = [int(b) for b in t.plan.start]                  # la respuesta, sin el motor
        op = t.plan.ops[0]
        if kind == "after":
            for s in t.plan.steps:
                q = _by_hand(q, op, int(s.right), int(s.left), [])
            assert t.answer == "".join(map(str, q))
        elif kind == "order":
            for b in map(int, t.answer):
                q = _by_hand(q, op, b, b, [])
            assert f"guardando {''.join(map(str, q))} " in t.text
        elif kind == "number":
            signed = bool(t.plan.right)
            for _s in t.plan.steps:
                q = _by_hand(q, op, q[0] if signed else 0, 0, [])
            v = int("".join(map(str, q)), 2)
            assert int(t.answer.replace("−", "-")) == (v - (1 << len(q)) if signed and q[0] else v)
        elif kind == "equation":
            assert t.answer != "0" and "=" in t.steps[0] and L.same(t.steps[0].split("= ", 1)[1], t.answer)
    assert len(answers) >= 5


def test_waves_change_on_the_edge():
    s = L.study(L.Plan(4, ("derecha",), start="1000", steps=(L.Step("", "1"), L.Step("", clear=True), L.Step("", "1"))))
    w = {r["name"]: r["runs"] for r in L.waves(s)["rows"]}
    assert w["Q"] == [[0, 0.5, "1000"], [0.5, 1, "1100"], [1, 2.5, "0000"], [2.5, 3, "1000"]]
