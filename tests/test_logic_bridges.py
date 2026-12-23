# SPDX-License-Identifier: MIT
"""Dos cables que se tocan (UI-11): contra una simulación fila a fila y contra la regla de las averías de un cable."""

from __future__ import annotations

import random
from itertools import combinations, product

import pytest

from academic_core.application import logic_bridges as B
from academic_core.application import logic_faults as F
from academic_core.errors import ValidationError

GATE = {"AND": all, "OR": any, "XOR": lambda v: sum(v) % 2 == 1, "BUF": all}
GATE |= {"NAND": lambda v: not all(v), "NOR": lambda v: not any(v), "XNOR": lambda v: sum(v) % 2 == 0, "NOT": lambda v: not v[0]}


def _circuits(n):
    for seed in range(n):
        r = random.Random(seed)
        yield F.read(F._redundant(r) if seed % 5 == 0 else F._some(r))


def _stable(c: F.Circuit, m: int, b: B.Bridge) -> set[tuple[int, ...]]:
    """Todas las formas de dar valor a los cables que cumplen a la vez cada puerta y el cortocircuito, probándolas todas.
    Cada puerta mira el valor de sus cables; los dos que se tocan valen lo que diga quien gana."""
    names = [n for n, _k, _i in c.gates]
    pins = dict(zip(c.inputs, map(int, c.bits(m)), strict=True))
    free = [n for n in names if n not in (b.a, b.b)]
    out = set()
    for w in (0, 1):
        for vals in product((0, 1), repeat=len(free)):
            v = c.consts | pins | dict(zip(free, vals, strict=True)) | {b.a: w, b.b: w}
            own = {n: int(GATE[k]([v[x] for x in ins])) for n, k, ins in c.gates}
            if any(own[n] != v[n] for n in free):
                continue
            pa, pb = own.get(b.a, pins.get(b.a)), own.get(b.b, pins.get(b.b))
            if w == {"and": min(pa, pb), "or": max(pa, pb), "strong": pa}[b.model]:
                out.add(tuple(v[x] for _o, x in c.outs) + (w,))
    return out


@pytest.mark.parametrize("model", [m for m, _t in B.MODELS])
def test_every_row(model):
    kinds = set()
    for c in _circuits(25):
        s = F.study(c)
        t = B.study(s, model)
        assert len(t.effects) == len(B.nets(c)) * (len(B.nets(c)) - 1) // (1 if model == "strong" else 2)
        for (b, e), m in product(t.effects.items(), range(c.rows)):
            ways = _stable(c, m, b)
            assert (len(ways) == 0, len(ways) == 2) == (bool(e.swings >> m & 1), bool(e.keeps >> m & 1)), (F.lines(c), str(b), m)
            kinds.add(len(ways))
            good = tuple(o >> m & 1 for o in s.good)
            if len(ways) == 1:
                got = next(iter(ways))[:-1]
                assert got == tuple(o >> m & 1 for o in e.outs) and (got != good) == bool(e.seen >> m & 1)
            else:
                assert not e.seen >> m & 1
    assert kinds == {0, 1, 2}


def _above(c: F.Circuit, net: str) -> set[str]:
    by = {n: ins for n, _k, ins in c.gates}
    out, left = set(), [net]
    while left:
        for x in by.get(left.pop(), ()):
            if x not in out:
                out.add(x)
                left.append(x)
    return out


def test_the_rule_of_stuck_wires():
    """Regla de J. Patel, «Stuck-At Fault» (Stanford EE386, lámina 25): si gana el 0, es G a 0 cuando H = 0, o H a 0 cuando G = 0; con el 1, igual.
    Vale cuando ningún cable depende del otro."""
    n = 0
    for c in _circuits(60):
        s = F.study(c)
        base, whole = F.simulate(c), (1 << c.rows) - 1
        seen = {f: (g.seen if (g := s.group(f)) else 0) for f in s.faults if f.into is None}
        for model, bit in (("and", 0), ("or", 1)):
            for b, e in B.study(s, model).effects.items():
                if b.a in _above(c, b.b) or b.b in _above(c, b.a):
                    continue
                at = lambda x, bit=bit, base=base, whole=whole: base[x] if bit else whole ^ base[x]  # noqa: E731
                assert e.seen == at(b.b) & seen[F.Fault(b.a, bit)] | at(b.a) & seen[F.Fault(b.b, bit)]
                assert not e.swings | e.keeps
                n += 1
    assert n > 500


def test_which_tests_are_missing():
    missing = 0
    for c in _circuits(40):
        s = F.study(c)
        for model, _t in B.MODELS:
            t = B.study(s, model)
            have = [*t.tests, *t.extra]
            left = [e.seen for b, e in t.effects.items() if b in t.missed]
            missing += bool(left)
            assert all(any(e.seen >> m & 1 for m in have) for e in t.effects.values() if e.seen)
            assert all(any(e.current >> m & 1 for m in t.supply) for e in t.effects.values() if e.current)
            if t.extra_least and left:
                assert not any(all(any(x >> m & 1 for m in ms) for x in left) for ms in combinations(range(c.rows), len(t.extra) - 1))
            if t.supply_least and c.rows <= 8 and t.supply:
                assert not any(all(any(e.current >> m & 1 for m in ms) for e in t.effects.values() if e.current) for ms in combinations(range(c.rows), len(t.supply) - 1))
    assert missing > 5


def test_what_is_said():
    s = F.study(F.read("N1 = A·B\nN2 = B'·C\nF = N1 + N2"))
    c, B0 = s.circuit, B.Bridge("N1", "N2", "and")
    assert "Se ve en F" in B.told(c, B0, 0b110) and "Valen lo mismo" in B.told(c, B0, 0)
    ring = F.study(F.read("F = (A·B)'"))
    loop = B.Bridge("A", "F", "or")
    assert "oscila" not in B.told(ring.circuit, loop, 0b10)
    assert "oscila" in B.told(ring.circuit, B.Bridge("F", "A", "strong"), 0b01) and "depende" in B.told(F.study(F.read("F = A·B")).circuit, B.Bridge("F", "A", "strong"), 0b11)


def test_what_fits_the_readings():
    for c in _circuits(20):
        s = F.study(c)
        t = B.study(s, "and")
        for b, e in t.effects.items():
            reads = {m: "".join(str(o >> m & 1) for o in e.outs) for m in range(c.rows) if not (e.swings | e.keeps) >> m & 1}
            if e.seen:
                assert b in B.fitting(t, reads)
    assert B.fitting(t, {}) == ()


def test_exercises():
    said = set()
    for seed in range(25):
        t = B.task("short", seed)
        assert t == B.task("short", seed)
        c = t.study.circuit
        for m in range(c.rows):
            ways = _stable(c, m, t.bridge)
            ok = len(ways) == 1 and next(iter(ways))[:-1] != tuple(o >> m & 1 for o in t.study.good)
            assert B.judge(c.bits(m), t)[0] == ok
        said.add(t.text)
        with pytest.raises(ValidationError):
            B.judge("2", t)
    assert len(said) > 15


def test_limits():
    s = F.study(F.read("F = A·B"))
    with pytest.raises(ValidationError):
        B.study(s, "nada")
    long = F.Circuit(("A", "B"), tuple((f"N{k}", "XOR", (f"N{k - 1}" if k else "A", "B")) for k in range(B.MAX_NETS)), (("Z", f"N{B.MAX_NETS - 1}"),), {})
    with pytest.raises(ValidationError, match="cables"):
        B.study(F.study(long), "and")
