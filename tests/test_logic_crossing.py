# SPDX-License-Identifier: MIT
"""De un reloj a otro (UI-11): contra las formas de onda escritas aparte, contra el motor y con lo que no puede pasar nunca."""

from __future__ import annotations

import random
from dataclasses import replace
from fractions import Fraction as F
from itertools import product

import pytest

from academic_core.application import logic_crossing as X
from academic_core.domain.digital.test_consumo_pipe import simular_cruce_dominios
from academic_core.errors import ValidationError


def _random(r, way):
    ta, tb = r.randint(4, 30), r.randint(4, 30)
    return X.Link(way, str(ta), str(tb), str(r.randrange(tb)), str(r.randint(0, 1)), str(r.randint(0, 1)), r.randint(2, 3), ", ".join(str(k) for k in sorted(r.sample(range(12), r.randint(1, 4)))))


def _by_hand(x):
    """Los avisos que se pueden ver: la onda entera primero, y luego se mira en cada flanco de B, con todas las dudas."""
    ta, tb, off, su, ho = (int(v) for v in (x.ta, x.tb, x.off, x.setup, x.hold))
    at = [int(k) for k in x.at.split(", ")]
    level, changes = 0, []
    for k in range(14):
        new = int(k in at) if x.way == "pulse" else level ^ (k in at)
        if new != level:
            changes.append(k * ta)
            level = new
    looks = []
    for t in range(off, 14 * ta + 3 * tb, tb):
        now = sum(c < t for c in changes) % 2               # justo antes del flanco
        near = any(t - su < c < t + ho or c == t and su + ho for c in changes)
        looks.append((0, 1) if near else (now,))
    if sum(len(o) > 1 for o in looks) > 9:
        return None
    counts = set()
    for seen in product(*looks):
        steps = list(zip((0, *seen), seen))
        counts.add(sum(a != b if x.way == "toggle" else b > a for a, b in steps))
    return min(counts), max(counts)


def test_against_the_waveforms():
    r, n = random.Random(1), 0
    for k in range(400):
        x = _random(r, ("pulse", "toggle")[k % 2])
        want = _by_hand(x)
        if want is None:
            continue
        got = X.run(x)
        assert (got.least, got.most) == want, x
        assert all(got.least <= len(t.state.got) <= got.most for t in got.traces)
        n += 1
    assert n > 300


def test_against_the_engine():
    """Un pulso: el motor lo da por perdido si ningún flanco cae dentro. Con un margen mínimo, son los casos en que aquí se puede perder."""
    r = random.Random(2)
    for _ in range(200):
        ta, tb, k = r.randint(2, 20), r.randint(2, 20), r.randrange(8)
        lost = simular_cruce_dominios(str(ta), str(tb), str(k * ta)).pulso_perdido
        assert (X.run(X.Link("pulse", str(ta), str(tb), "0", "0,001", "0,001", 2, str(k))).least == 0) == lost


def test_a_long_enough_signal_always_arrives():
    """Aguantando los ciclos que se dicen llega siempre; con uno menos, hay un desfase con el que se pierde."""
    for ta, tb, su, ho in product((3, 7, 10), (5, 8, 20, 31), (0, 1), (0, 1)):
        n = X.hold_for(X.read(X.Link(ta=str(ta), tb=str(tb), off="0", setup=str(su), hold=str(ho))))
        def least(cycles):
            return min(X.run(X.Link("pulse", str(ta), str(tb), str(off).replace(".", ","), str(su), str(ho), 2, ", ".join(str(k) for k in range(1, 1 + cycles)))).least for off in (x / 2 for x in range(2 * tb)))  # noqa: B023
        assert least(n) == 1
        if n > 1:
            assert least(n - 1) == 0


def test_the_answered_one_never_loses():
    """Pidiendo y esperando respuesta llega todo lo que sale, una vez y en orden, con cualquier par de relojes."""
    r = random.Random(3)
    for _ in range(200):
        x = _random(r, "hand")
        got = X.run(x)
        assert got.slowest is not None                      # en todos los finales, tantos como salen
        for t in got.traces:
            s = t.state
            assert len(s.sent) == len(s.got) and all(a < b for a, b in zip(s.sent, s.got)) and all(b < c for b, c in zip(s.got, s.sent[1:]))
            assert len(s.sent) + len(s.busy) == len(x.at.split(",")) and s.line == 0


def test_spaced_changes_never_lose():
    """Cambiando de nivel, basta con separar los avisos lo que se dice."""
    r = random.Random(4)
    for _ in range(100):
        x = _random(r, "toggle")
        n = X.hold_for(X.read(x))
        got = X.run(replace(x, at=f"1, {1 + n}, {1 + 2 * n}"))
        assert (got.least, got.most) == (3, 3) and got.slowest <= F(x.tb) * x.stages + int(x.setup) + int(x.hold) + (F(x.tb) if int(x.setup) + int(x.hold) else 0)


def test_the_default_example():
    """10 ns de pulso y un flanco cada 25, desde 4: 4, 29, 54, 79, 104… Los pulsos van de 10 a 20, de 50 a 60 y de 90 a 100: solo cae el 54."""
    got = X.run(X.Link())
    assert (got.sent, got.least, got.most) == (3, 1, 1) and got.traces[0].state.got == (79,)
    waves = dict(got.traces[0].waves)
    assert waves["b1"] == ((0, 0), (54, 1), (79, 0)) and waves["b2"] == ((0, 0), (79, 1), (104, 0)) and waves["out"] == ((0, 0), (79, 1), (104, 0))
    both = X.run(X.Link(at="3", off="5", hold="0"))          # el flanco de 30 cae justo cuando sube
    assert [len(t.state.got) for t in both.traces] == [1, 0] and [t.doubts for t in both.traces] == [(30,), (30,)]


def test_many_bits():
    assert [X.gray(k) for k in range(8)] == [0, 1, 3, 2, 6, 7, 5, 4]
    assert X.misread(7, 8) == tuple(range(16)) and X.misread(5, 6) == (4, 5, 6, 7)
    for n in range(1, 6):
        for k in range(1 << n):
            a, b = X.gray(k), X.gray((k + 1) % (1 << n))
            assert X.misread(a, b) == tuple(sorted((a, b)))


@pytest.mark.parametrize("kw, says", [({"ta": "0"}, "Periodo de A"), ({"tb": "x"}, "Periodo de B"), ({"off": "25"}, "antes de un periodo"), ({"setup": "9"}, "Setup y hold juntos"), ({"at": ""}, "Avisos"), ({"at": "1, x"}, "Avisos"), ({"stages": 1}, "de 2 a 4"), ({"way": "?"}, "no está"), ({"at": "900", "ta": "1", "setup": "0", "hold": "0"}, "demasiados ciclos")])
def test_wrong_ones(kw, says):
    with pytest.raises(ValidationError, match=says):
        X.run(replace(X.Link(), **kw))


# -- practicar ------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["count", "when", "hold", "gray"])
def test_exercises(kind):
    """La respuesta se vuelve a sacar de los números del enunciado, por otro camino."""
    import re

    from academic_core.application import logic_crossing_drill as T
    for seed in range(40):
        t = T.task(kind, seed)
        n = [int(v) for v in re.findall(r"\d+", " ".join(t.given).replace("desde el 0", ""))]
        if kind == "count":
            ta, tb, off, *at = n
            assert int(t.answer) == sum(any(k * ta < off + m * tb < (k + 1) * ta for m in range(200)) for k in at)
        elif kind == "when":
            ta, tb, off, stages, k = n
            first = next(off + m * tb for m in range(200) if off + m * tb > k * ta)
            assert int(t.answer) == first + (stages - 1) * tb
        elif kind == "hold":
            ta, tb, su, ho = n
            c = int(t.answer)
            assert c * ta >= tb + su + ho > (c - 1) * ta
        else:
            bits = format(n[0], f"0{len(t.answer)}b")
            assert t.answer == bits[0] + "".join(str(int(a != b)) for a, b in zip(bits, bits[1:]))
        assert T.judge(t.answer, t) == (True, "Correcto.")
        for wrong, said in t.slips:
            assert T.judge(wrong, t) == (False, said)
        for bad in ("", "¿?", "nan"):
            with pytest.raises(ValidationError):
                T.judge(bad, t)
