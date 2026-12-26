# SPDX-License-Identifier: MIT
"""Contadores de rizado (``application.logic_ripple``, UI-11).

Oráculos: la cuenta y los retardos de un rizado binario por fórmula cerrada, un simulador de paso
fijo escrito aparte, y problemas con respuesta publicada (Maini y Kuphaldt), transcritos y comparados."""

from __future__ import annotations

import random
from decimal import Decimal as D

import pytest

from academic_core.application import logic_ripple as L
from academic_core.application.logic_drawing import from_text
from academic_core.errors import ValidationError


# -- fórmula cerrada --------------------------------------------------------------------------
@pytest.mark.parametrize("flip", L.FLIPS)
@pytest.mark.parametrize("edge", ["asc", "desc"])
@pytest.mark.parametrize("up", [True, False])
@pytest.mark.parametrize("n", [1, 2, 3, 5])
def test_binary_ripple_by_formula(flip, edge, up, n):
    s = L.study(L.wire(L.Plan(n, flip, edge, up)), "7", "3", "1000")
    size = 1 << n
    want = [(k if up else -k) % size for k in range(size)]
    assert [L.value(c) for c in s.cycle] == want and s.lost == () and not s.misread
    for x, a, b in zip(s.steps, want, [*want[1:], want[0]], strict=True):
        moved = (a ^ b).bit_length()                        # los bits que cambian van seguidos desde Q0
        assert x.settle == 7 * moved and (L.value(x.start), L.value(x.end)) == (a, b)
        assert [L.value(c) for c, _t, _w in x.via] == [a ^ ((1 << k) - 1) for k in range(1, moved)]
        assert [(t, w) for _c, t, w in x.via] == [(7 * k, 7) for k in range(1, moved)]
    assert s.settle == 7 * n and {q: v.periodo for q, v in s.splits.items()} == {f"Q{k}": 2 << k for k in range(n)}


@pytest.mark.parametrize("n,count", [(3, 5), (3, 6), (4, 10), (4, 12), (5, 17)])
def test_cut_short(n, count):
    s = L.study(L.wire(L.Plan(n, count=count)), "10", "4", "1000")
    assert [L.value(c) for c in s.cycle] == list(range(count)) and s.lost == ()
    assert L.value(s.steps[-1].via[-1][0]) == count and s.steps[-1].via[-1][2] == 4     # el que dispara dura lo que el borrado
    assert {w for _n, _k, w in s.pulses} == {4} and L.fulfils(L.Plan(n, count=count), s) == ""


def test_the_period_that_is_too_short_misreads_exactly_the_slow_steps():
    text = L.wire(L.Plan(4))
    for period in (12, 25, 39, 41):
        s = L.study(text, "10", "10", str(period))
        slow = {(x.start, x.end) for x in s.steps if x.settle > period}
        wrong = {(a, b) for a, b, _c in s.misread}
        assert (wrong == slow if period > 20 else wrong > slow) and (period >= s.least) == (not s.misread)
    late = L.study(text, "10", "10", "45", "10")            # da tiempo a contar, pero no a leerlo
    assert late.least == 50 and [(a, b) for a, b, _c in late.misread] == [("0111", "1000"), ("1111", "0000")]


# -- contra un simulador de paso fijo ---------------------------------------------------------
def _ticks(parts, clear, rise, fall, code, clock_edges, end):
    """Un tic cada vez. ``parts``: (tipo, reloj, si es de bajada, datos, borrado) del de menos peso al de más."""
    q = list(code)
    pending = [None] * len(q)                               # (cuándo, valor) del último flanco
    held = [None] * len(q)
    clk = 0
    seen = [(0, tuple(q))]

    def on(term):
        return term is not None and all(q[i] == v for i, v in term)
    for i, p in enumerate(parts):
        held[i] = 0 if on(p[4]) else None
    for t in range(1, end):
        old, was = list(q), clk
        clk ^= t in clock_edges
        for i in range(len(q)):
            if held[i] is not None and t - held[i] >= clear:
                q[i], pending[i] = 0, None if pending[i] and pending[i][0] <= t else pending[i]
            elif pending[i] and pending[i][0] == t:
                q[i], pending[i] = pending[i][1], None
        for i, (kind, source, down, data, _c) in enumerate(parts):
            a, b = (was, clk) if source is None else (old[source[0]] ^ source[1], q[source[0]] ^ source[1])
            if held[i] is None and (a, b) == ((1, 0) if down else (0, 1)):
                x = [old[k] ^ no for k, no in data]
                new = {"D": lambda: x[0], "T": lambda: old[i] ^ x[0], "JK": lambda: (x[0] & (1 - old[i])) | ((1 - x[1]) & old[i])}[kind]()
                pending[i] = (t + (rise if new else fall), new)
        for i, p in enumerate(parts):
            held[i] = None if not on(p[4]) else t if held[i] is None else held[i]
        if q != old:
            seen.append((t, tuple(q)))
    return seen


def _some(r):
    n = r.randint(2, 4)
    down = r.random() < 0.5
    term = tuple((i, 1) for i in sorted(r.sample(range(n), r.randint(1, n)))) if r.random() < 0.6 else None
    parts, lines = [], []
    for i in range(n):
        kind = r.choice(("T", "JK", "D"))
        own = r.random() < 0.7
        data = [(i, 1)] if kind == "D" and own else [(r.randrange(n), r.randint(0, 1)) for _ in range(2 if kind == "JK" else 1)]
        source = None if i == 0 or r.random() < 0.15 else (i - 1, r.randint(0, 1))
        d = down if source is None else r.random() < 0.5
        gone = term if r.random() < 0.8 else None
        parts.append((kind, source, d, data, gone))
        name = lambda k, no: f"Q{k}" + ("'" if no else "")  # noqa: E731
        lines.append(f"Q{i} = {kind}({', '.join(name(*x) for x in data)}, {'↓' if d else ''}{'CLK' if source is None else name(*source)}" + (f", clr={'·'.join(name(k, not v) for k, v in gone)}" if gone else "") + ")")
    return parts, "\n".join(lines), down


def test_against_a_fixed_step_simulator():
    done = 0
    for seed in range(400):
        r = random.Random(seed)
        parts, text, down = _some(r)
        fall, clear = r.randint(2, 9), r.randint(2, 9)
        rise = r.choice((None, r.randint(2, 9)))
        s = L.study(text, str(fall), str(clear), "1000", "0", "", str(rise or ""))
        calm = 2 * (4 * len(parts) + 4) * max(fall, clear, rise or 0)
        turns = len(s.before) + len(s.cycle)
        edges = {calm * k // 2 for k in range(1, 2 * turns + 1)}
        seen = _ticks(parts, clear, rise or fall, fall, [0] * len(parts), edges, calm * (turns + 1) + (0 if down else -calm // 2))
        at = [calm * k if down else calm * k - calm // 2 for k in range(1, turns + 2)]
        code = lambda q: "".join(str(b) for b in reversed(q))  # noqa: E731
        mine = []
        for k in range(turns):
            before = code([q for t, q in seen if t < at[k]][-1])
            inside = [(t - at[k], code(q)) for t, q in seen if at[k] <= t < at[k + 1]]
            mine.append((before, inside[-1][1] if inside else before, [c for _t, c in inside[:-1]], inside[-1][0] if inside else 0))
        assert [m[0] for m in mine] == [*s.before, *s.cycle], (seed, text, fall, clear, rise)
        assert mine[len(s.before):] == [(x.start, x.end, [c for c, _t, _w in x.via], x.settle) for x in s.steps], (seed, text, fall, clear, rise)
        done += 1
    assert done == 400


# -- respuestas publicadas --------------------------------------------------------------------
# A. K. Maini, «Digital Electronics: Principles, Devices and Applications», Wiley, 2007, cap. 11.
MAINI_3 = "Q0 = JK(1, 1, ↓CLK, clr=Q3·Q2)\nQ1 = JK(1, 1, ↓Q0, clr=Q3·Q2)\nQ2 = JK(1, 1, ↓Q1, clr=Q3·Q2)\nQ3 = JK(1, 1, ↓Q2, clr=Q3·Q2)"
MAINI_4 = "QA = JK(1, 1, ↓CLK, pre=QA·QB'·QC')\nQB = JK(1, 1, ↓QA, pre=QA·QB'·QC')\nQC = JK(1, 1, ↓QB, pre=QA·QB'·QC')"
MAINI_5 = "Q0 = JK(1, 1, ↓CLK)\nQ1 = JK(1, 1, ↓Q0')\nQ2 = JK(1, 1, ↓Q1')\nQ3 = JK(1, 1, ↓Q2')"
MAINI_P6 = "A = JK(1, 1, CLK, clr=A·B·C)\nB = JK(1, 1, A', clr=A·B·C)\nC = JK(1, 1, B')"
MAINI_P7 = "A = JK(1, 1, ↓CLK, clr=A·B)\nB = JK(1, 1, ↓A, clr=A·B)\nC = JK(1, 1, ↓B)"
MAINI_P10 = "A = JK(C', C', ↓CLK)\nB = JK(1, 1, ↓A)\nC = JK(A·B, B', ↓CLK)"


def _rate(s, q):
    """La frecuencia de una salida, como la da la pantalla."""
    from academic_core.ui.qml_logic_ripple import rate
    return rate(s, q)


def test_published_answers():
    pytest.importorskip("PySide6")
    mod12 = L.study(MAINI_3, period="833.3333333333333333333333333")          # 1,2 MHz
    assert (len(mod12.cycle), mod12.cycle[-1], _rate(mod12, "Q3")) == (12, "1011", "100 kHz")
    skips = L.study(MAINI_4)
    assert skips.cycle == ("000", "111") and {v.periodo for v in skips.splits.values()} == {2}
    down = L.study(MAINI_5)
    assert [*down.cycle, down.cycle[0]] == "0000 1111 1110 1101 1100 1011 1010 1001 1000 0111 0110 0101 0100 0011 0010 0001 0000".split()
    assert L.say_rate(L.study(L.wire(L.Plan(4)), "25", "25").least) == "10 MHz"        # § 11.1.1, LSTTL de 4 bits
    held = "\n".join(f"Q{i} = T(1, ↓{f'Q{i - 1}' if i else 'CLK'}{', ini=1' if i < 7 else ''})" for i in range(8))
    assert L.after(L.study(held), "135") == "00000110"                          # problema 3
    assert L.say_rate(L.study(L.wire(L.Plan(4)), "25", "25", rise="10").least) == "10 MHz"      # problema 5: 25 ns al bajar, 10 al subir
    assert L.study(MAINI_P6).cycle == tuple("000 001 010 011 100 101 110".split())
    ten = L.study(MAINI_P10)
    assert ten.cycle == tuple("000 001 010 011 100".split()) and ten.lost            # «not self starting»


def test_published_answer_that_does_not_fit_its_figure():
    """Problema 7 (fig. 11.56): «3; 200 kHz; 0 %». La B sale; el módulo y el ciclo de C, no: con el
    borrado de C al aire, como está dibujado, C cambia cada vez que se borra B (6 estados, 50 %)."""
    pytest.importorskip("PySide6")
    s = L.study(MAINI_P7, period="1666.666666666666666666666667")                # 600 kHz
    assert _rate(s, "B") == "200 kHz"
    assert (len(s.cycle), s.splits["C"].ciclo_trabajo) != (3, 0)
    assert (len(s.cycle), float(s.splits["C"].ciclo_trabajo)) == (6, 0.5)


def test_published_senses():
    """Kuphaldt, «Counters», 3, 32 y 33, y Mudawar, COE 202, diap. 17 a 19."""
    text = lambda n, flip, source: "\n".join(f"Q{i} = {flip}, {source}{f'Q{i - 1}' if i else 'CLK'})" for i in range(n))  # noqa: E731
    assert L.study(text(2, "JK(1, 1", "")).way == "down" and L.study(text(2, "JK(1, 1", "↓")).way == "up" and L.study(text(3, "JK(1, 1", "")).way == "down"
    up = "Q0 = D(Q0', CLK)\nQ1 = D(Q1', Q0')\nQ2 = D(Q2', Q1')\nQ3 = D(Q3', Q2')"
    s = L.study(up, "1", "1")
    assert s.way == "up" and [x.settle for x in s.steps if x.end in ("0001", "0010", "0100", "1000")] == [1, 2, 3, 4]
    assert L.study(up.replace("0')", "0)").replace("1')", "1)").replace("2')", "2)")).way == "down"


# -- lo demás ---------------------------------------------------------------------------------
def test_reading_what_is_written():
    s = L.study("a = X\nX = T(1, ↓CLK')\nY = D(Y', b)\nb = X'")     # reloj negado y con otro nombre
    assert s.names == ("Y", "X") and s.edge == "asc" and s.way == "up"
    assert L.study("Q0 = T(1, ↓reloj)").clock == "reloj"
    for text, why in (("", "al menos una señal"), ("Y = A", "un biestable por línea"), ("Q0 = T(E, CLK)", "viene de fuera"), ("Q0 = T(1, CLK)\nQ1 = T(1, CK)", "2 relojes"), ("Q0 = T(1, Q1)\nQ1 = T(1, Q0)", "Falta el reloj"),
                      ("Q0 = T(1, CLK)\nQ1 = T(1, Q0·CLK)", "sin puertas"), ("Q0 = T(1, CLK)\nQ1 = T(1, ↓CLK)", "mismo flanco"), ("\n".join(f"Q{i} = T(1, {f'Q{i - 1}' if i else 'CLK'})" for i in range(9)), "caben 8")):
        with pytest.raises(ValidationError, match=why):
            L.study(text)
    for bad in ({"delay": "0"}, {"period": "0"}, {"need": "-1"}, {"narrow": "0"}, {"rise": "0"}, {"clear": "x"}):
        with pytest.raises(ValidationError):
            L.study(L.wire(L.Plan()), **bad)
    for plan in (L.Plan(0), L.Plan(9), L.Plan(3, count=9), L.Plan(3, count=1)):
        with pytest.raises(ValidationError):
            L.wire(plan)


@pytest.mark.parametrize("plan", [L.Plan(3), L.Plan(4, "JK", "asc", False), L.Plan(4, "D", "desc", True, 10), L.Plan(4, "T", "desc", False, 6)])
def test_there_and_back_through_the_drawing(plan):
    text = L.wire(plan)
    assert L.study(L.from_design(from_text(text))).steps == L.study(text).steps


def test_a_down_counter_that_cannot_be_cut():
    plan = L.Plan(4, up=False, count=13)
    assert "no cuenta los 13" in L.fulfils(plan, L.study(L.wire(plan)))


def test_a_clear_too_short_is_not_taken_for_granted():
    text = L.wire(L.Plan(4, count=10))
    sure = L.study(text, "10", "10", narrow="10")
    risky = L.study(text, "10", "10", narrow="11")
    assert sure.maybe == () and len(risky.maybe) > 1 and "0000" in risky.maybe and risky.maybe_from == "1001"


def test_decoding_peaks():
    s = L.study(L.wire(L.Plan(3)))
    assert L.aim(s, "4") == L.aim(s, "100") == "100"
    assert [(g["from"], g["to"], g["at"], g["width"]) for g in L.glitches(s, "100")] == [("101", "110", 10, 10), ("111", "000", 20, 10)]
    assert L.glitches(s, "111") == []
    for bad in ("8", "-1", "x", ""):
        with pytest.raises(ValidationError):
            L.aim(s, bad)
    with pytest.raises(ValidationError):
        L.after(s, "1,5")


def test_waves_tell_the_same():
    s = L.study(L.wire(L.Plan(3)), "10", "10", "100")
    whole, near = L.waves(s), L.waves(s, 3)
    assert [r["name"] for r in whole["rows"]] == ["CLK", "Q0", "Q1", "Q2", "Cuenta"] and whole["lines"][:2] == [100.0, 200.0]
    assert [v for a, b, v in whole["rows"][-1]["runs"] if b - a >= 60] == ["0", "1", "2", "3", "4", "5", "6", "7", "0"]
    assert [r[2] for r in near["rows"][-1]["runs"]] == ["3", "2", "0", "4"]


@pytest.mark.parametrize("kind", [k for k, _t in L.TASKS])
def test_exercises(kind):
    for seed in range(25):
        t = L.task(kind, seed)
        assert t == L.task(kind, seed) and L.judge(t.answer, t)[0]
        for wrong, why in t.traps:
            assert L.judge(wrong, t) == (False, why)
        s = L.study(t.circuit, t.delay, t.delay)
        if kind == "speed":
            need = D(t.text.split("hacen falta ")[1].split()[0]) if "hacen falta" in t.text else 0
            assert abs(D(t.answer.replace(",", ".")) - 1000 / (D(t.delay) * len(s.parts) + need)) < D("0.01")
        if kind == "clear":
            assert int(t.answer) == len(s.cycle)
        with pytest.raises(ValidationError):
            L.judge("", t)
