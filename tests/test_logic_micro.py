# SPDX-License-Identifier: MIT
"""El control como microprograma (UI-11): deja lo mismo que la carta, y la memoria, leída bit a bit por una máquina escrita aquí, hace lo mismo."""

from __future__ import annotations

import random

import pytest

from academic_core.application import logic_asmd as D
from academic_core.application import logic_micro as M
from academic_core.errors import ValidationError

PLANS = {n: D.read(t) for n, t in D.EXAMPLES}
HELD = [n for n in PLANS if n != "Intercambiar"]


def _values(p: D.Plan, r: random.Random) -> dict[str, str]:
    return {k: str(r.randrange(1, 1 << min(b, 5))) for k, (b, _v) in p.inputs.items() if k != "s"}


@pytest.mark.parametrize("name", HELD)
def test_same_result(name):
    p, r = PLANS[name], random.Random(2)
    m = M.build(p)
    for _ in range(80):
        over = _values(p, r)
        got = M.compare(p, m, over)
        assert got.same and got.after >= got.before
        assert D.run(m.plan, over).regs == D.run(p, over).regs


def test_random_charts():
    """Cartas al azar, con varias condiciones por estado y cuentas que cambian lo que se mira."""
    r = random.Random(11)
    seen = 0
    for _ in range(300):
        names = ["P", "Q", "R", "Fin"][-r.randint(2, 4):]
        puts = ["A ← A + 1", "B ← B - 1", "A ← B", "B ← A ^ B", "C ← ~C", "B ← A + C"]

        def do(r=r, puts=puts) -> str:
            some = r.sample(puts, r.choice((0, 0, 1, 2)))
            return ", ".join(x for k, x in enumerate(some) if x[0] not in {y[0] for y in some[:k]})
        text = "registros: A 3 = 5, B 3 = 2, C 1\n"
        for s in names[:-1]:
            own = do()
            free = lambda own=own: ", ".join(x for x in do().split(", ") if x and x[0] not in {y[0] for y in own.split(", ") if y})  # noqa: E731
            text += f"{s} / {own}\n"
            for when in r.choice((["A > B, C = 0", "A > B, C = 1", "A ≤ B"], ["C = 0", "C = 1"], ["A = 3, B[0] = 1", "si no"], [""])):
                text += f"  {when} → {r.choice(names)} / {free()}\n"
        p = D.read(text + "Fin\n  → Fin")
        if not D.run(p).rests or D.run(p).state != "Fin":
            continue
        m = M.build(p)
        end = D.run(m.plan)
        if end.rests:                                       # si no, es que con más ciclos no cabe
            seen += 1
            assert M.compare(p, m).same, text
    assert seen > 100


def test_bits_do_it():
    """Se ejecuta solo con los bits de la columna «Palabra», cortados por los anchos que se dicen."""
    p = PLANS["Multiplicar"]
    m = M.build(p)
    _heads, rows, _legend = M.table(m)
    looks = ["", *m.tests]
    for a in range(16):
        for b in (0, 1, 7, 11, 15):
            v = {"C": 0, "A": 0, "Q": 0, "M": 0, "N": 0}
            at, s, k = 0, 1, 0
            while True:
                word = rows[at][-1].replace(" ", "")
                assert len(word) == m.width()
                orders, rest = word[:len(m.orders)], word[len(m.orders):]
                sel, yes, no = int(rest[:m.select], 2), int(rest[m.select:m.select + m.address], 2), int(rest[m.select + m.address:], 2)
                hit = {"": True, "s": s == 1, "Q[0]": v["Q"] & 1 == 1, "N = 1": v["N"] == 1}[looks[sel]]
                on = {o for o, bit in zip(m.orders, orders, strict=True) if bit == "1"}
                if any("M ← a" in o for o in on):
                    v = {"C": 0, "A": 0, "Q": b, "M": a, "N": 4}
                if any("{C, A} ← A + M" in o for o in on):
                    v["C"], v["A"] = divmod(v["A"] + v["M"], 16)
                if any("{C, A, Q} ← {C, A, Q} >> 1" in o for o in on):
                    whole = (v["C"] * 256 + v["A"] * 16 + v["Q"]) // 2
                    v |= {"C": 0, "A": whole // 16, "Q": whole % 16, "N": v["N"] - 1}
                at, s, k = yes if hit else no, 0, k + 1
                if at == 0:
                    break
                assert k < 40
            assert v["A"] * 16 + v["Q"] == a * b


def test_sizes_and_limits():
    m = M.build(PLANS["Multiplicar"])
    assert M.table(m)[2] == ["c1: M ← a, Q ← b, A ← 0, C ← 0, N ← 4", "c2: {C, A} ← A + M", "c3: {C, A, Q} ← {C, A, Q} >> 1, N ← N - 1"]
    assert (len(m.words), m.address, m.select, len(m.orders), m.width()) == (5, 3, 2, 4, 12)
    assert m.packed == 3 and m.width(True) == 11            # cinco juegos de órdenes distintos
    with pytest.raises(ValidationError, match="No se ha podido comprobar"):
        M.build(D.read("registros: A 32\nX\n A = 5 → X\n A ≠ 5 → X"))
    # si una entrada cambia mientras se ejecuta, lo dice
    swap = PLANS["Intercambiar"]
    assert not M.compare(swap, M.build(swap)).same
