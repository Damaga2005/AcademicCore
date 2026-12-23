# SPDX-License-Identifier: MIT
"""«Varias a la vez» (UI-11): lo que se dice de esperas y choques, contra la clausura de todas las parejas hecha aquí de otra manera."""

from __future__ import annotations

import random
from itertools import product

import pytest

from academic_core.application import logic_concurrent as C
from academic_core.application import logic_concurrent_drill as P
from academic_core.application.logic_states import failure
from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError

SYSTEMS = {n: C.read(t) for n, t in C.EXAMPLES}


def _random(r: random.Random) -> tuple[str, list[dict]]:
    """Dos o tres máquinas de salidas en el estado; el texto y sus tablas, para no depender de cómo se lee."""
    n = r.randint(2, 3)
    outs = ["x", "y", "z"][:n]
    text, tables = [], []
    for i in range(n):
        states = [f"{'ABC'[i]}{k}" for k in range(r.randint(2, 4))]
        looks = r.sample([o for o in outs if o != outs[i]] + ["e"], r.randint(1, 2))
        t = {"start": states[0], "out": outs[i], "looks": looks, "on": {}, "next": {}}
        text.append(f"máquina M{i}")
        for k, s in enumerate(states):
            t["on"][s] = int(k == 0) if k < 2 else r.randint(0, 1)          # las dos salen, así la señal existe
            text.append(s + (f" / {outs[i]}" if t["on"][s] else ""))
            for bits in product((0, 1), repeat=len(looks)):
                t["next"][s, bits] = s if r.random() < 0.45 else r.choice(states)
                text.append("  " + ", ".join(f"{x} = {b}" for x, b in zip(looks, bits, strict=True)) + f" → {t['next'][s, bits]}")
        tables.append(t)
    return "\n".join(text), tables


def test_reports_against_a_closure():
    r = random.Random(4)
    dead = parked = clash = 0
    for _ in range(150):
        text, tables = _random(r)
        pair = [f"M{i}.{r.choice(list(t['on']))}" for i, t in enumerate(tables)][:2]
        s = C.read(text + f"\nnunca: {', '.join(pair)}")
        got = C.explore(s)
        every = list(product(*(t["on"] for t in tables)))

        def go(at, e, tables=tables):
            v = {t["out"]: t["on"][x] for t, x in zip(tables, at, strict=True)} | {"e": e}
            return tuple(t["next"][x, tuple(v[y] for y in t["looks"])] for t, x in zip(tables, at, strict=True))
        reach = {a: {a} for a in every}                     # a dónde se llega desde cada una, a fuerza de repetir
        while True:
            new = {a: b | {go(x, e) for x in b for e in (0, 1)} for a, b in reach.items()}
            if new == reach:
                break
            reach = new
        start = tuple(t["start"] for t in tables)
        uses_e = any("e" in t["looks"] for t in tables)
        assert uses_e == ("e" in s.outside)
        assert set(got.order) == reach[start] and got.whole == len(every)
        stays = {(f"M{i}", a[i]) for a in reach[start] for i in range(len(tables)) if all(b[i] == a[i] for b in reach[a])}
        assert {(n, x) for n, x, _f in got.parked} == stays
        ends = {a for a in reach[start] if reach[a] == {a}}
        assert (got.dead is not None) == bool(ends) and (got.dead is None or got.dead.at in ends)
        names = [x.split(".")[1] for x in pair]
        found = got.broken[0][1]
        assert (found is not None) == any(a[0] == names[0] and a[1] == names[1] for a in reach[start])
        for f in [f for _n, _x, f in got.parked] + ([got.dead] if got.dead else []):    # el camino lleva de verdad
            at = start
            for v in f.way:
                at = go(at, v.get("e", 0))
            assert at == f.at
        dead, parked, clash = dead + bool(ends), parked + bool(stays), clash + (found is not None)
        if s.signals and got.count <= 32:                   # como una sola máquina, lo mismo que juntas
            m = C.single(s, got)
            seq = [r.randint(0, 1) for _ in range(20)]
            path, _end = F.simular(m, seq if uses_e else [0] * 20)
            at = start
            for q, e in zip(path, seq, strict=True):
                assert q.estado == ".".join(at)
                at = go(at, e)
    assert 10 < dead < 140 and 10 < parked < 150 and 10 < clash < 150


def test_examples():
    r = {n: C.explore(s) for n, s in SYSTEMS.items()}
    assert r["Se esperan para siempre"].dead.at == ("TieneA", "TieneB")
    for n in ("Petición y acuse", "Árbitro", "El mismo orden"):
        assert r[n].dead is None and not r[n].parked
    assert all(f is None for x in r.values() for _s, f in x.broken)
    # el protocolo de cuatro pasos: req y ack suben y bajan por turno
    seen = [(c.signals["req"], c.signals["ack"]) for c in C.run(SYSTEMS["Petición y acuse"]).cycles]
    steps = [a for k, a in enumerate(seen) if k == 0 or a != seen[k - 1]]
    assert steps[:9] == [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]


def test_removing_the_turn_breaks_it():
    """Sin mirar quién está pidiendo, los dos pueden coger A en el mismo ciclo, y se dice cómo."""
    text = C.EXAMPLES[3][1].replace("a1 = 0, pa = 0 → TieneA", "a1 = 0 → TieneA")
    s = C.read(text)
    r = C.explore(s)
    f = dict(r.broken)["a1", "a2"]
    assert f is not None
    run = C.run(s, C.feed_of(s, f))
    assert any(c.signals["a1"] and c.signals["a2"] for c in run.cycles)


def test_mealy_and_loops():
    """Una salida del camino se ve en la otra máquina en el mismo ciclo; si se cierran en círculo, se avisa."""
    s = C.read("fuera: e = 1 0\nmáquina Uno\nA\n e = 1 → A / x\n e = 0 → A\nmáquina Dos\nP\n x = 1 → Q / y\n x = 0 → P\nQ\n → Q")
    first = C.run(s).cycles[0]
    assert first.signals == {"e": 1, "x": 1, "y": 1} and first.to == ("A", "Q")
    loop = C.read("máquina Uno\nA\n y = 1 → A / x\n y = 0 → A\nmáquina Dos\nP\n x = 0 → P / y\n x = 1 → P")
    with pytest.raises(ValidationError, match="lazo sin biestables"):
        C.run(loop)
    with pytest.raises(ValidationError, match="lazo sin biestables"):
        C.explore(loop)
    # parece un círculo, pero en estos estados x no depende de y
    fine = C.read("máquina Uno\nA / x\n → B\nB\n y = 1 → A / x\n y = 0 → B\nmáquina Dos\nP\n x = 1 → R\n x = 0 → P\nR / y\n → P")
    assert C.run(fine).cycles[0].signals == {"x": 1, "y": 0}


@pytest.mark.parametrize("text, says", [
    ("", "al menos una máquina"), ("A\n → A", "antes va «máquina»"), ("máquina Uno\nA\n x = 1 → A", "Máquina Uno. A: falta a dónde va con x = 0"), ("máquina Uno\nA / x\n → A\nmáquina Dos\nB / x\n → B", "x la da Dos, y también la máquina Uno"),
    ("fuera: x = 1\nmáquina Uno\nA / x\n → A", "también viene de fuera"), ("fuera: q = 1\nmáquina Uno\nA\n → A", "ninguna máquina la mira"), ("fuera: q = 2\nmáquina Uno\nA\n → A", "no se entiende"), ("nunca: Uno.Z\nmáquina Uno\nA\n → A", "no es un estado"),
    ("nunca:\nmáquina Uno\nA\n → A", "di qué no puede"), ("máquina Uno\nA\n → A\nmáquina Uno\nB\n → B", "ya hay una"), ("máquina\nA\n → A", "falta el nombre"), ("\n".join(f"máquina M{k}\nA\n → A" for k in range(5)), "caben 4"),
])
def test_wrong(text, says):
    with pytest.raises(ValidationError) as e:
        C.read(text)
    assert says in failure(e.value)


def test_too_many_is_said():
    ring = lambda n, k, x: f"máquina {n}\n" + "\n".join(f"{n}{i}{f' / {x}' if i == 0 else ''}\n → {n}{(i + 1) % k}" for i in range(k))  # noqa: E731
    big = C.read("\n".join(ring(n, k, x) for n, k, x in (("A", 31, "x"), ("B", 29, "y"), ("C", 23, "z"))))
    with pytest.raises(ValidationError, match="no se han mirado todas"):
        C.explore(big)
    assert C.run(big).back is None


@pytest.mark.parametrize("kind", [k for k, _t in P.TASKS])
def test_exercises(kind):
    answers = set()
    for seed in range(60):
        t = P.task(kind, seed)
        s = C.read("\n".join(t.given))
        at, path = s.start, [s.start]                       # se sigue aquí, sin la simulación
        while True:
            at = C.step(s, at, {})[1]
            if at in path:
                break
            path.append(at)
        if kind == "count":
            assert t.answer == str(len(path))
        elif kind == "stop":
            assert t.answer == (str(len(path)) if at == path[-1] else "no")
        else:
            assert t.answer == " ".join(path[int(t.text.split("en el ciclo ")[1].split("?")[0]) - 1])
        assert P.judge(t.answer.lower(), t) == (True, "Correcto.")
        for v, why in t.traps:
            assert P.judge(v, t) == (False, why)
        answers.add(t.answer)
    assert len(answers) > 2
    with pytest.raises(ValidationError):
        P.judge(" ", t)
