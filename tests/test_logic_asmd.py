# SPDX-License-Identifier: MIT
"""«Control y datos» (UI-11): los algoritmos contra la aritmética de Python, las expresiones contra Python y un ejercicio publicado."""

from __future__ import annotations

import math
import random

import pytest

from academic_core.application import logic_asmd as D
from academic_core.application import logic_asmd_drill as P
from academic_core.application.logic_states import failure
from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError

PLANS = {n: D.read(t) for n, t in D.EXAMPLES}


def _end(name: str, **v) -> dict[str, int]:
    r = D.run(PLANS[name], {k: str(x) for k, x in v.items()})
    assert r.rests
    return r.regs


def test_multiplier_and_divider():
    for a in range(16):
        for b in range(16):
            r = _end("Multiplicar", a=a, b=b)
            assert r["A"] * 16 + r["Q"] == a * b
            if b:
                r = _end("Dividir", a=a, b=b)
                assert (r["Q"], r["R"]) == divmod(a, b)


def test_gcd_and_ones():
    r = random.Random(1)
    for _ in range(80):
        a, b = r.randint(1, 60), r.randint(1, 60)
        assert _end("Máximo común divisor", a=a, b=b)["X"] == math.gcd(a, b)
    for a in range(256):
        assert _end("Contar unos", a=a)["N"] == a.bit_count()
    stuck = D.run(PLANS["Máximo común divisor"], {"a": "5", "b": "0"})      # con un 0 no acaba nunca: resta 0
    assert stuck.rests and stuck.state == "Resta"


def test_expressions_against_python():
    """Expresiones al azar: lo mismo que Python con los operadores en su orden, y los trozos y uniones, a mano."""
    r = random.Random(3)
    wide = {"A": 4, "B": 6, "C": 1}

    def make(n: int) -> str:
        if n == 0:
            return r.choice(("A", "B", "C", str(r.randrange(20)), hex(r.randrange(20)), "A[2]", "B[4:1]", "{A, C}", "{C, B[1:0], 0b10}"))
        op = r.choice(("+", "-", "*", "&", "|", "^"))
        a, b = make(r.randrange(n)), make(r.randrange(n))
        return f"({a} {op} {b})" if r.random() < 0.4 else f"{a} {op} {b}" if r.random() < 0.8 else f"~{a if a.isalnum() else f'({a})'}"
    for _ in range(500):
        text = make(4)
        v = {n: r.randrange(1 << w) for n, w in wide.items()}
        mine = text.replace("A[2]", "(A >> 2 & 1)").replace("B[4:1]", "(B >> 1 & 15)").replace("{A, C}", "(A << 1 | C)").replace("{C, B[1:0], 0b10}", "(C << 4 | (B & 3) << 2 | 2)")
        # en Python | ^ & y los desplazamientos van en el mismo orden que aquí
        e = D.expression(text, wide, "x")
        assert D.value(e, v) == eval(mine, {}, v), text
        assert D.value(D.expression(str(e), wide, "x"), v) == D.value(e, v)


def test_all_at_once():
    p = D.read("registros: A 4 = 1, B 4 = 2, C 4 = 3\nentradas: s = 1 0\nX\n s = 1 → X / A ← B, B ← C, C ← A\n s = 0 → X")
    assert D.run(p).regs == {"A": 2, "B": 3, "C": 1}
    over = D.read("registros: A 4 = 9\nentradas: s = 1 1 0\nX\n s = 1 → X / A ← A + A\n s = 0 → X")
    assert D.run(over).regs == {"A": 4}                                     # 18 → 2 → 4


def test_published_control_and_datapath():
    """D. Llamocca, ECE-378 (Oakland University, invierno de 2015), Homework 4 resuelto, problema 4: la carta y el circuito, tal como están dibujados, y el
    cronograma de 16 ciclos. Lo oficial son los estados, Q, p, z, sclr, E y done."""
    p = D.read("""registros: Q 4
entradas: s = 1 1 1 1 1 1 1 1 0 1 0 0 0 0 0 0, data 4 = 0b0101 0b0101 0b0011 0b0011 0b0011 0b0011 0b0011 0b0011 0b1000
cables:
  z = Q[3] & Q[2] & Q[1] & Q[0]
siempre:
  E = 1, sclr = 1 → Q ← 0
  E = 1, sclr = 0, p = 1 → Q ← data + Q
  E = 1, sclr = 0, p = 0 → Q ← 0b0010 + Q
S1 / E
  s = 0 → S1 / sclr
  s = 1 → S2 / p
S2 / E
  z = 0 → S2
  z = 1 → S3 / sclr
S3 / done
  s = 1 → S3
  s = 0 → S1""")
    seen = D.run(p).cycles[:16]
    assert [c.state for c in seen] == "S1 S2 S2 S2 S2 S2 S2 S3 S3 S1 S2 S2 S2 S2 S2 S2".split()
    assert [format(c.values["Q"], "04b") for c in seen] == "0000 0101 0111 1001 1011 1101 1111 0000 0000 0000 1000 1010 1100 1110 0000 0010".split()
    assert "".join(str(c.values["z"]) for c in seen) == "0000001000000000"
    for name, want in (("p", "1000000001000000"), ("sclr", "0000001000000000"), ("E", "1111111001111111"), ("done", "0000000110000000")):
        assert "".join(str(int(name in c.marks)) for c in seen) == want, name


def test_control_does_the_same():
    """El control por separado, movido con lo que mira en cada ciclo, pasa por los mismos estados y da las mismas órdenes."""
    r = random.Random(6)
    for name, p in PLANS.items():
        m, legend = D.control(p)
        what = dict(legend)
        for _ in range(12):
            run = D.run(p, {k: str(r.randrange(1, 1 << b)) for k, (b, _v) in p.inputs.items() if k != "s"})
            seq = []
            for c in run.cycles:
                bits = ""
                for x in m.entradas:
                    text = what.get(x, x)
                    t = D._tests(text if any(o in text for o in "=<>") else f"{text} = 1", {n: 8 for n in c.values}, "x")[0]
                    bits += str(int(t.holds(c.values)))
                seq.append(int(bits, 2))
            path, _end_ = F.simular(m, seq)
            for c, q in zip(run.cycles, path, strict=True):
                on = {n for n, b in zip(m.salidas, q.salida, strict=True) if b == "1"}
                assert q.estado == c.state and q.siguiente == c.to, name
                own = {x for n in on - set(p.marks) for x in what[n].split(", ")}
                fired = {x for put, _g in c.puts if not p.always for x in str(put).split(", ")}
                assert on & set(p.marks) == set(c.marks) and own == fired, name


def test_hardware():
    hw = D.hardware(PLANS["Multiplicar"])
    assert dict((n, src) for n, _b, src in hw.regs)["N"] == ("4", "N - 1") and hw.units == (("Sumar y restar", ("A + M", "N - 1"), 1),) and hw.status == ("s", "Q[0]", "N = 1")
    both = D.hardware(D.read("registros: A 4, B 4\nX / A ← A + 1, B ← B - 1\n → X"))
    assert both.units == (("Sumar y restar", ("A + 1", "B - 1"), 2),)


@pytest.mark.parametrize("text, says", [
    ("", "Escribe los registros"), ("registros: A 4\nX / A ← B\n → X", "B no es un registro"), ("registros: A 4\nX / A ← A[4]\n → X", "de A[3] a A[0]"), ("registros: A 4\nX\n A = 1 → X", "Estado X: falta a dónde va con A = 0"),
    ("registros: A 4\nX\n A > 1 → X\n A < 3 → X", "hay dos caminos con A = 2"), ("registros: A 40\nX\n → X", "de 1 a 32"), ("registros: A 4 = 16\nX\n → X", "no cabe en 4 bits"), ("registros: A 4\nentradas: A\nX\n → X", "entrada y registro"),
    ("registros: A 4\nX / A\n → X", "A ← valor"), ("registros: A 4\nX / {A, 0b1} ← 3\n → X", "registro entero"), ("registros: A 4\nX / A ← {A, 3}\n → X", "0b"), ("registros: A 4\nX\n → Y", "no es un estado"), ("registros: A 4\nX", "Falta a dónde va"),
    ("registros: A 4\nX / A ← A +\n → X", "a medias"), ("registros: A 4\nX / A ← (A\n → X", "falta «)»"), ("registros: A 4\nX\n A → X", "comparar dos cosas"), ("registros: A 4\nX\n A - 1 = 0 → X\n A - 1 ≠ 0 → X", "negativo"), ("registros: A 4\nX / A ← 2 $ 3\n → X", "no entiendo"),
])
def test_wrong_plans(text, says):
    with pytest.raises(ValidationError) as e:
        D.read(text)
    assert says in failure(e.value)


def test_wrong_runs():
    p = D.read("registros: A 4\nX / A ← 1, A ← 2\n → X")
    with pytest.raises(ValidationError, match="dos veces a la vez"):
        D.run(p)
    with pytest.raises(ValidationError, match="no cabe"):
        D.run(PLANS["Multiplicar"], {"a": "16"})
    forever = D.run(D.read("registros: A 4\nX / A ← A + 1\n → X"))
    assert not forever.rests and len(forever.cycles) == D.MAX_CYCLES
    big = D.read("registros: A 32\nX\n A = 5 → X\n A ≠ 5 → X")               # demasiados valores: se dice, no se da por bueno
    assert big.unproven == ("X",)
    with pytest.raises(ValidationError, match="No se ha podido comprobar"):
        D.control(big)


def test_order_is_enough():
    """Con registros que solo se comparan entre ellos basta mirar el orden: lo mismo que mirando todos los valores."""
    r = random.Random(9)
    ops = ("=", "≠", "<", "≤", ">", "≥")
    bad = 0
    for _ in range(150):
        a, b = r.choice(ops), r.choice(ops)
        whole = all((D.Test(D.E("num", (str(x),)), a, D.E("num", (str(y),))).holds({}) + D.Test(D.E("num", (str(x),)), b, D.E("num", (str(y),))).holds({})) == 1 for x in range(8) for y in range(4))
        try:
            D.read(f"registros: A 3, B 2\nX\n A {a} B → X\n A {b} B → X")
            fine = True
        except ValidationError:
            fine = False
        assert fine == whole, (a, b)
        bad += not fine
    assert 0 < bad < 150


@pytest.mark.parametrize("kind", [k for k, _t in P.TASKS])
def test_exercises(kind):
    for seed in range(60):
        t = P.task(kind, seed)
        assert P.judge(str(t.answer), t) == (True, "Correcto.") and P.judge(hex(t.answer), t)[0]
        for v, why in t.traps:
            assert P.judge(str(v), t) == (False, why)
        assert not t.chart or D.run(D.read(t.chart)).rests
    with pytest.raises(ValidationError):
        P.judge("", P.task(kind, 0))


def test_edge_exercise_by_hand():
    """Las tres variables y las operaciones se vuelven a leer del enunciado y se hacen con Python."""
    for seed in range(60):
        t = P.task("edge", seed)
        v = {x.split(" = ")[0]: int(x.split(" = ")[1]) for x in t.given[0].split(", ")}
        ask = t.given[-1][0]
        assert t.answer == eval(t.given[-1].split("←")[1], {}, v) % 16 and f"¿Cuánto vale {ask}" in t.text
