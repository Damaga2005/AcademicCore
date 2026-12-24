# SPDX-License-Identifier: MIT
"""Tiempos con latches y varios relojes (UI-11): contra una cuenta ciclo a ciclo y contra ejercicios publicados."""

from __future__ import annotations

import itertools
import random
from fractions import Fraction

import pytest

from academic_core.application import logic_phases as L
from academic_core.application.logic_drawing import from_text
from academic_core.errors import ValidationError


# -- cuenta aparte: se siguen los datos ciclo a ciclo, por todos los caminos uno a uno ---------
LATCH = ("high", "low", "rise", "fall")


def _some(r, pulses=False):
    """Relojes, piezas y bloques al azar. Los bloques van en orden: cada uno solo mira a los de antes."""
    clocks = {}
    for k in range(r.randint(1, 3)):
        T = r.choice((60, 120, 120, 240))
        up = r.randrange(0, T, 10)
        clocks[f"k{k}"] = (T, up, (up + r.randrange(10, T, 10)) % T)
    parts, blocks = {}, {}
    for k in range(r.randint(2, 4)):
        kind = r.choice(("up", "rise", "rise", "fall", "high", "low") if pulses else ("up", "down", "high", "low", "high", "low"))
        cq, dq = r.randint(2, 10), r.randint(2, 10)
        parts[f"R{k}"] = {"kind": kind, "clock": r.choice(list(clocks)), "tpd": cq, "tcd": r.randint(0, cq), "tpdq": dq, "tcdq": r.randint(0, dq), "ts": r.randint(0, 6), "th": r.randint(0, 6), "wide": r.randint(1, 28) if pulses else 0}
    for k in range(r.randint(1, 4)):
        slow = r.randint(2, 60)
        have = [*parts, *blocks]
        blocks[f"C{k}"] = {"tpd": slow, "tcd": r.randint(0, slow), "from": r.sample(have, min(len(have), r.randint(1, 2)))}
    for p in parts.values():
        have = [*parts, *blocks]
        p["from"] = r.sample(have, r.randint(1, 2))
    skew = r.choice((0, 0, 3))
    text = [f"reloj {n} periodo={T} subida={a} bajada={b}" for n, (T, a, b) in clocks.items()] + ([f"incertidumbre {skew}"] if skew else [])
    for n, p in parts.items():
        latch = p["kind"] in LATCH
        extra = f" tcdq={p['tcdq']} tpdq={p['tpdq']}" if latch else ""
        text.append(f"{'latch' if latch else 'ff'} {n} tcd={p['tcd']} tpd={p['tpd']}{extra} ts={p['ts']} th={p['th']} reloj={p['clock']}" + {"down": " flanco=desc", "low": " nivel=bajo", "fall": " nivel=bajo"}.get(p["kind"], "") + (f" pulso={p['wide']}" if p["kind"] in ("rise", "fall") else ""))
    text += [f"comb {n} tcd={b['tcd']} tpd={b['tpd']}" for n, b in blocks.items()]
    text += [f"{x} -> {n}" for n, e in [*parts.items(), *blocks.items()] for x in e["from"]]
    return clocks, parts, blocks, skew, "\n".join(text)


def _routes(parts, blocks, end):
    """Todos los caminos que llegan a ``end``: (de dónde, máximo, mínimo)."""
    out = []

    def back(n, slow, fast):
        for x in (parts.get(n) or blocks[n])["from"] if n == end or n in blocks else ():
            if x in parts:
                out.append((x, slow, fast))
            else:
                back(x, slow + blocks[x]["tpd"], fast + blocks[x]["tcd"])
    back(end, 0, 0)
    return out


def _by_hand(clocks, parts, blocks, skew, scale):
    """Margen de setup y de hold de cada pareja y préstamo de cada latch, contando desde el arranque; None si se va retrasando sin fin."""
    big = 240 * scale

    def window(n, k):
        T, up, down = (x * scale for x in clocks[parts[n]["clock"]])
        kind = parts[n]["kind"]
        opens = up if kind in ("up", "high", "rise") else down
        if kind in ("rise", "fall"):
            return opens + k * T, opens + k * T + parts[n]["wide"]
        shuts = opens if kind in ("up", "down") else down if kind == "high" else up
        return opens + k * T, shuts + k * T + (T if kind in ("high", "low") and shuts < opens else 0)
    routes = {n: _routes(parts, blocks, n) for n in parts}
    laps = 26
    turns = {n: range(0, int(laps * big / (clocks[p["clock"]][0] * scale))) for n, p in parts.items()}
    opens = sorted((window(n, k)[0], n, k) for n in parts for k in turns[n])
    leaves = {(n, k): o + parts[n]["tpd"] for o, n, k in opens}
    come: dict = {}

    def target(o, j):                                       # el primer cierre después de salir
        T = clocks[parts[j]["clock"]][0] * scale
        k = int(o / T) - 3
        while window(j, k)[parts[j]["kind"] not in ("rise", "fall")] <= o:     # el de pulso, el que se abre después
            k += 1
        return k
    goal = {(o, j): target(o, j) for o, _n, _k in opens for j in parts}
    for _ in range(len(opens) + 2):
        moved = False
        come = {}
        for o, n, k in opens:
            for j in parts:
                for i, slow, _f in routes[j]:
                    if i == n:
                        at = (j, goal[(o, j)])
                        come[at] = max(come.get(at, -10**9), leaves[(n, k)] + slow)
        for (j, k), t in come.items():
            if parts[j]["kind"] in LATCH and (j, k) in leaves and t + parts[j]["tpdq"] > leaves[(j, k)]:
                leaves[(j, k)], moved = t + parts[j]["tpdq"], True
        if not moved:
            break
    else:
        return None                                         # da vueltas dentro de la misma ventana
    late = lambda lap: {(n, k): leaves[(n, k)] - o for o, n, k in opens if lap * big <= o - window(n, 0)[0] < (lap + 1) * big}  # noqa: E731
    size = lambda lap: sorted((n, v) for (n, _k), v in late(lap).items())  # noqa: E731
    if any(size(k) != size(laps - 6) for k in range(12, laps - 5)):      # un lazo puede abarcar varias vueltas
        return None
    setup, hold, loan = {}, {}, {n: 0 for n, p in parts.items() if p["kind"] in LATCH}
    lap = laps - 6
    for o, n, k in opens:
        if not lap * big <= o - window(n, 0)[0] < (lap + 1) * big:
            continue
        for j in parts:
            g = goal[(o, j)]
            shut, before = window(j, g)[1], window(j, g - 1)[1]
            u = skew if j != n else 0
            for i, slow, fast in routes[j]:
                if i != n:
                    continue
                q = parts[n]["tcd"] if parts[n]["kind"] in ("up", "down") else min(parts[n]["tcd"], parts[n]["tcdq"])
                setup[(n, j)] = min(setup.get((n, j), 10**9), shut - parts[j]["ts"] - u - leaves[(n, k)] - slow)
                hold[(n, j)] = min(hold.get((n, j), 10**9), o + q + fast - before - parts[j]["th"] - u)
                if j in loan:
                    loan[j] = max(loan[j], leaves[(n, k)] + slow - window(j, g)[0])
    return setup, hold, {n: max(0, v) for n, v in loan.items()}


@pytest.mark.parametrize("pulses, enough", [(False, 150), (True, 120)])
def test_against_following_every_cycle(pulses, enough):
    kinds, done = set(), 0
    for seed in range(600):
        r = random.Random(seed)
        clocks, parts, blocks, skew, text = _some(r, pulses)
        scale = r.choice((1, 1, 2, Fraction(1, 2)))
        first = next(iter(clocks.values()))[0]
        s = L.study(L.read(text), str(first * scale if scale != Fraction(1, 2) else first // 2))
        mine = _by_hand(clocks, parts, blocks, skew, scale)
        assert (mine is not None) == s.settles, (seed, text)
        kinds.add((s.settles, s.good))
        if mine is None:
            assert not s.pairs and not s.margins
            continue
        in_time = min(mine[0].values()) >= 0
        assert s.in_time is in_time and (s.margins != ()) == (in_time and bool(blocks))
        setup, hold, loan = mine
        assert {(p.start, p.end): p.setup for p in s.pairs} == setup, (seed, text)
        assert {(p.start, p.end): p.hold for p in s.pairs} == hold, (seed, text)
        assert {x.name: x.borrowed for x in s.loans} == loan, (seed, text)
        for p in s.pairs:                                   # la cuenta que se enseña da lo mismo
            assert p.close - sum(v for _n, v in p.setup_terms) == p.setup
            assert sum(v for _n, v in p.hold_terms) - p.held == p.hold
            assert p.late + s.red.elementos[p.end].ts + (skew if p.start != p.end else 0) == sum(v for _n, v in p.setup_terms)
        for n, more in s.margins:                           # con lo que sobra vale, y con algo más, no
            fits = []
            for extra in (0, Fraction(1, 1000)):
                other = {k: dict(b) for k, b in blocks.items()}
                other[n]["tpd"] += (more if more is not None else 10**5) + extra
                got = _by_hand(clocks, parts, other, skew, scale)
                fits.append(got is not None and min(got[0].values()) >= 0)
            assert fits == [True, more is None], (seed, text, n, more)
        done += 1
    assert done > enough and kinds == {(True, True), (True, False), (False, False)}


def test_the_least_period_is_the_least():
    for _name, text in L.EXAMPLES:
        net = L.read(text)
        s = L.study(net)
        assert s.good and s.most is None
        assert L.study(net, str(float(s.least))).good and not L.study(net, str(float(s.least) - 0.01)).good


# -- respuestas publicadas --------------------------------------------------------------------
# N. Weste y D. Harris, «CMOS VLSI Design», 4.ª ed., cap. 10; soluciones impares del autor.
TABLE = {"ff": "tcd=35 tpd=50 ts=65 th=30", "latch": "tcd=35 tpd=50 tcdq=35 tpdq=40 ts=25 th=30"}     # tabla 10.5
FREE = {"ff": "tcd=0 tpd=0 ts=65 th=30", "latch": "tcd=0 tpd=0 tcdq=0 tpdq=0 ts=25 th=30"}             # «the latch delays are accounted for in the propagation delay»


def _path(delays, more="", skew=""):
    """Figuras 10.54 y 10.55."""
    lines = ["reloj clk periodo=1000 subida=0 bajada=500", skew, f"ff F {FREE['ff']} reloj=clk"]
    lines += [f"latch L{k} {FREE['latch']} reloj=clk{' nivel=bajo' if k % 2 else ''}" for k in (1, 2, 3, 4)]
    lines += [f"comb D{k} tcd={d} tpd={d}" for k, d in enumerate(delays, 1)]
    return L.read("\n".join([*lines, "entradas: D", "D -> F", "F -> D1", "D1 -> L1", "L1 -> D2", "D2 -> L2", "L2 -> D3", "D3 -> L3", "L3 -> D4", "D4 -> L4", "L4 -> D1", more]))


@pytest.mark.parametrize("delays, period, borrowed, missed", [
    ((550, 580, 450, 200), "1200", [], None), ((550, 580, 450, 200), "1000", [("L1", 50), ("L2", 130), ("L3", 80)], None), ((550, 580, 450, 200), "800", [("L1", 150), ("L2", 330)], "L3"),
    ((300, 600, 400, 550), "1200", [], None), ((300, 600, 400, 550), "1000", [("L2", 100), ("L4", 50)], None), ((300, 600, 400, 550), "800", [("L2", 200), ("L3", 200), ("L4", 350), ("L1", 250)], "L2")])
def test_weste_harris_10_9(delays, period, borrowed, missed):
    s = L.study(_path(delays), period)
    trip = L.follow(s, "F")
    late = [x for x in trip if x.late]
    assert [x.name for x in late] == ([missed] if missed else [])
    assert list(dict.fromkeys((x.name, x.borrowed) for x in trip if x.borrowed and not x.late)) == borrowed
    assert s.good is (missed is None)
    if s.good:
        assert [(x.name, x.borrowed) for x in s.loans if x.borrowed] == borrowed


@pytest.mark.parametrize("delays, least", [((300, 400, 200, 350), 700), ((300, 400, 400, 550), 825), ((300, 900, 200, 350), 1200)])
def test_weste_harris_10_11(delays, least):
    assert L.study(_path(delays, "L2 -> D1", "incertidumbre 100")).least == least


def test_weste_harris_10_5():
    """Apartado b: cuánto puede tomar prestado, como mucho, con dos fases al 50 %."""
    net = "latch A {0} reloj=x\nlatch B {0} reloj=y\nA -> B\nB -> A"
    half = L.study(L.read("reloj x periodo=500 subida=0 bajada=250\nreloj y periodo=500 subida=250 bajada=0\n" + net.format(TABLE["latch"])))
    assert {x.most for x in half.loans} == {225}


PULSE = TABLE["latch"] + " pulso=80"


def _loop(kind, period=500, tcd=0):
    """Un solo elemento y la lógica, de la que se pregunta cuánto puede o tiene que tardar: ella sola, sin retardo."""
    return L.study(L.read(f"reloj x periodo={period} subida=0 bajada=250\n{kind} reloj=x\ncomb C tcd={tcd} tpd={tcd}\nA -> C\nC -> A"))


def test_weste_harris_10_1_and_10_3():
    """10.1 a y c, y 10.3 a, b y d: lo que puede tardar la lógica, y lo que tiene que tardar como poco."""
    flop, pulse = _loop(f"ff A {TABLE['ff']}"), _loop(f"latch A {PULSE}")
    assert (dict(flop.margins)["C"], dict(pulse.margins)["C"]) == (385, 460)
    half = L.study(L.read(f"reloj x periodo=500 subida=0 bajada=250\nlatch A {TABLE['latch']} reloj=x\nlatch B {TABLE['latch']} reloj=x nivel=bajo\nA -> B\nB -> A"))
    assert (flop.pairs[0].needs, {p.needs for p in half.pairs}, pulse.pairs[0].needs) == (0, {0}, 75)


def test_weste_harris_10_5_pulse():
    """Apartado d."""
    assert _loop(f"latch A {PULSE}").loans[0].most == 55


def test_pulse_latches():
    slow = "reloj x periodo={0} subida=0 bajada=250\nlatch A " + PULSE + " reloj=x\ncomb C tcd=100 tpd=300\nA -> C\nC -> A"
    s = L.study(L.read(slow.format(500)))
    assert s.good and s.least == 340 and s.most is None
    for bad in ("reloj x periodo=70 subida=0 bajada=35", "reloj x periodo=500 subida=0 bajada=250"):
        with pytest.raises(ValidationError, match="pulso"):
            L.study(L.read(slow.format(500).replace("reloj x periodo=500 subida=0 bajada=250", bad).replace("pulso=80", "pulso=0" if "500" in bad else "pulso=80")))
    with pytest.raises(ValidationError, match="dura más"):
        L.study(L.read(slow.format(500)), "70")
    wide = L.study(L.read(slow.format(500).replace("tpd=300", "tpd=100").replace("pulso=80", "pulso=300").replace("tcd=100", "tcd=100")))
    assert wide.least is None                               # el hold no depende del periodo
    # con lógica lenta de sobra para el hold y corta de vuelta, manda que el pulso quepa
    fits = L.study(L.read("reloj x periodo=500 subida=0 bajada=250\nlatch A tcd=5 tpd=5 tcdq=5 tpdq=5 ts=0 th=0 reloj=x pulso=90\ncomb C tcd=85 tpd=85\nentradas: D\nD -> C\nC -> A"))
    assert fits.least == 90 and L.read(fits.net.text()) == fits.net


def test_latches_open_at_once_race():
    """Dos latches abiertos a la vez dan la vuelta sin parar, a cualquier periodo."""
    s = L.study(L.read(f"reloj x periodo=500 subida=0 bajada=80\nlatch A {TABLE['latch']} reloj=x\ncomb C tcd=100 tpd=200\nA -> C\nC -> A"))
    assert not s.settles and s.races and s.least is None
    slow = L.study(L.read(L.EXAMPLES[1][1]), "500")
    assert not slow.settles and not slow.races and slow.least == 900


# -- lo demás ---------------------------------------------------------------------------------
def test_text_and_boxes_say_the_same():
    text = "reloj a periodo=10 subida=0 bajada=5\nreloj b periodo=5 subida=1 bajada=3\nincertidumbre 0.2\nff F tcd=1 tpd=2 ts=1 th=0.5 reloj=a flanco=desc\nff G tcd=1 tpd=1.5 ts=1 th=0.5 reloj=a\nlatch L tcd=1 tpd=2 tcdq=1 tpdq=2 ts=1 th=0.5 reloj=b nivel=bajo\ncomb C tcd=0.5 tpd=1\nentrada E reloj=a min=1 max=2 flanco=desc\nsalida S reloj=b max=1 min=-0.5\nE -> C\nC -> F\nF -> L\nL -> G\nG -> S"
    net = L.read(text)
    assert L.read(net.text()) == net and net.own == {"G": ["1", "1,5", "1", "0,5"]} and net.outs == [["S", "G", "b", "up", "−0,5", "1"]] or net.outs[0][4] == "-0,5"
    s = L.study(net)
    assert {(p.start, p.end) for p in s.pairs} == {("E", "F"), ("F", "L"), ("L", "G"), ("G", "S")}
    for p in s.pairs:
        assert L.total(p, "setup", "ns") and L.total(p, "hold", "ns")
        for what in ("setup", "hold"):
            assert L.pair_waves(s, p, what)["rows"]
    assert L.drawing(s)["nodes"]


@pytest.mark.parametrize("change, said", [
    (lambda n: n.clocks.clear(), "al menos un reloj"), (lambda n: n.parts.clear(), "biestable o un latch"), (lambda n: n.parts.__setitem__(1, ["L1", "C1", "low", "otro"]), "L1: no hay ningún reloj que se llame otro"),
    (lambda n: n.logic.append(["L1", "F", "1", "2"]), "dos cosas que se llaman L1"), (lambda n: n.logic[0].__setitem__(1, ""), "de dónde le llega la señal a C1"), (lambda n: n.logic[0].__setitem__(1, "clk"), "clk es un reloj"),
    (lambda n: n.logic[0].__setitem__(2, "700"), ""), (lambda n: n.clocks[0].__setitem__(1, "x"), ""), (lambda n: n.logic[0].__setitem__(1, "C1"), "")])
def test_what_is_wrong_is_said(change, said):
    net = L.read(L.EXAMPLES[0][1])
    change(net)
    with pytest.raises(ValidationError) as err:
        L.study(net)
    text = L.failure(err.value)
    assert said in text and "línea" not in text and text[0].isupper()


def test_from_the_drawing():
    net = L.from_design(from_text("Q0 = D(A·Q1', CLK)\nQ1 = D(Q0 + B, CLK)"), "10", "1")
    s = L.study(net)
    assert s.good and {r[0] for r in net.parts} == {"FD1", "FD2"} and sorted(net.free()) == ["A", "B"]
    assert {x.elemento for x in s.risky} == {"FD1", "FD2"}


def test_a_two_stage_synchroniser_is_seen():
    s = L.study(L.read("reloj c periodo=10 subida=0 bajada=5\nff A tcd=1 tpd=1 ts=1 th=0 reloj=c\nff B tcd=1 tpd=1 ts=1 th=0 reloj=c\nentradas: X\nX -> A\nA -> B"))
    assert [(x.elemento, x.sincronizador) for x in s.risky] == [("A", True)]


@pytest.mark.parametrize("kind", [k for k, _t in L.TASKS])
def test_exercises(kind):
    seen = set()
    for seed in range(25):
        t = L.task(kind, seed)
        assert t == L.task(kind, seed) and t.answer >= 0 and t.steps
        assert L.judge(L.show(t.answer), t) == (True, "Correcto.")
        assert t.answer not in [v for v, _w in t.traps] and len({v for v, _w in t.traps}) == len(t.traps)
        for v, why in t.traps:
            assert L.judge(L.show(v), t) == (False, why)
        seen.add(t.answer)
    assert len(seen) > 5


def test_exercise_answers_by_another_way():
    """La respuesta puesta en el circuito es justo la que vale: con ella se cumple y con algo más (o menos), no."""
    for seed, (kind, block) in itertools.product(range(12), (("edges", "C"), ("clocks", "C"), ("gap", "C1"))):
        t = L.task(kind, seed)
        for off, good in ((0, True), (1 if kind != "gap" else -1, False)):
            net = t.net.copy()
            row = next(r for r in net.logic if r[0] == block)
            if kind == "gap":
                row[2] = L.show(t.answer + off)
                pair = next(p for p in L.study(net).pairs if p.start == "L1")
                assert (pair.hold >= 0) is good
            else:
                row[2], row[3] = "0", L.show(t.answer + off)
                assert (min(p.setup for p in L.study(net).pairs if p.start == "A") >= 0) is good
    most = set()
    for seed in range(30):
        t = L.task("pulse", seed)
        most.add("como mucho" in t.text)
        for off, good in ((0, True), (1 if "como mucho" in t.text else -1, False)):
            net = t.net.copy()
            net.logic[0][2:] = [L.show(t.answer + off)] * 2
            s = L.study(net)
            assert (s.in_time if "como mucho" in t.text else s.pairs[0].hold >= 0) is good
    assert most == {True, False}
    for seed in range(12):
        t = L.task("loop", seed)
        assert L.study(t.net, L.show(t.answer)).settles and not L.study(t.net, L.show(t.answer - 1)).settles
        loan = L.task("loan", seed)
        assert L.follow(L.study(loan.net), "F")[1].borrowed == loan.answer
