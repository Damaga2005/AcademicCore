# SPDX-License-Identifier: MIT
"""Linealizar: las ecuaciones escritas, los equilibrios y el modelo lineal.

Casos con solución publicada (regla 11). El enunciado se transcribe y el motor hace lo demás:

- UNQ: «Problema resuelto de linealización», Control Automático 1, Universidad Nacional de Quilmes, 13-III-2002 (dos tanques
  interconectados; A = 10, As = 1, g = 9,8, Q = 2). La solución está en letras, (4) y (5): se evalúa aquí con los datos del propio
  documento, así que cuenta como **parcial**.
- UVa: práctica 2 de control de procesos, C. de Prada, Universidad de Valladolid, apartados a) y b) (depósito con válvula; S = 400·10⁻² dm²,
  k = 10, q₀ = 5 l/min, h₀ = 4 dm). El punto, u₀ = 25 %, está en números; las derivadas, en letras: **parcial**. El motor admite una sola
  entrada, así que hay que quedarse con la válvula y dar el caudal como dato.
"""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from academic_core.application import control_linearize as C
from academic_core.domain.circuits.control import nonlinear as N
from academic_core.domain.circuits.control_models import operating_point as P
from academic_core.domain.circuits.symbolic.expr import parse


def study(text, point="", jump="", pick="") -> C.Study:
    s = C.study({"text": text, "point": point, "jump": jump, "pick": pick})
    assert not s.error, s.error
    assert all(c["ok"] for c in s.checks)
    return s


def grid(s: C.Study, name: str) -> list[list[float]]:
    return [[float(v) for v in row.split()] for row in s.matrices[name].split(";")]


def close(a, b) -> bool:
    return a == [[pytest.approx(v, rel=1e-9, abs=1e-12) for v in row] for row in b]


def test_two_tanks_of_the_unq():
    s = study("A·h1' = qi − q12\nA·h2' = q12 − qo\nq12 = k·√(h1 − h2)\nqo = k·√h2\nk = As·√(2g)\nA = 10\nAs = 1\ng = 9,8\ny = h2", "qi = 2")
    a, q, k2 = 10, 2, 2 * 9.8                                              # los datos del documento, en su solución (5)
    assert close(grid(s, "a"), [[-k2 / (2 * a * q), k2 / (2 * a * q)], [k2 / (2 * a * q), -k2 / (a * q)]]) and close(grid(s, "b"), [[1 / a], [0]])
    assert s.rests[0]["text"] == "h1 = 0,4082; h2 = 0,2041; qi = 2"        # (4): h2 = (Q/k)², h1 = 2·h2


def test_the_valve_of_the_uva():
    s = study("S·dh/dt = q − u·k/100·√h\nS = 400·10^(−2)\nk = 10\nq = 5", "h = 4")
    assert s.rests == [{"id": "0", "text": "h = 4; u = 25"}]                 # u₀ = 25 %
    size, k, h, u = 4, 10, 4, 25
    assert close(grid(s, "a"), [[-u * k / (100 * 2 * math.sqrt(h)) / size]]) and close(grid(s, "b"), [[-k * math.sqrt(h) / 100 / size]])


def test_a_cart_with_a_pendulum():
    """Las fórmulas del péndulo invertido sobre un carro, con la masa en la punta: m·g/M, (M+m)·g/(M·L), 1/M y 1/(M·L)."""
    s = study(C.EXAMPLES[2][2], "F = 0")
    assert close(grid(s, "a"), [[0, 1, 0, 0], [0, 0, 0.2 * 9.81, 0], [0, 0, 0, 1], [0, 0, 1.2 * 9.81 / 0.5, 0]]) and close(grid(s, "b"), [[0], [1], [0], [2]])
    assert "x puede valer cualquier cosa" in s.notes[0] and s.kpi[0]["value"] == "inestable"


def test_the_two_ends_of_a_pendulum():
    text = "θ'' = −(g/L)·sen θ − b·θ' + u\nL = 1\nb = 0,5"
    up, down = study(text, "θ = π"), study(text, "θ = 0")
    assert (up.kpi[0]["value"], down.kpi[0]["value"]) == ("inestable", "estable") and "g: se toma 9,81" in up.notes[0]
    assert close(grid(up, "a"), [[0, 1], [9.81, -0.5]]) and close(grid(down, "a"), [[0, 1], [-9.81, -0.5]])
    many = study(text, "u = 0")
    assert [r["text"].split(";")[0] for r in many.rests[:3]] == ["θ = 0", "θ = π", "θ = −π"] and "puede haber más" in many.notes[1]
    assert study(text, "u = 0", pick="1").matrices == up.matrices and study(text, "u = 0", pick="99").matrices == down.matrices


@pytest.mark.parametrize("seed", range(12))
def test_against_the_exact_one(seed):
    """Con polinomios lo hace también ``nonlinear.linearize``, exacto y sin derivación simbólica."""
    c = [Fraction((seed * 7 + 3 * k * k + k) % 11 - 5, 1 + (seed + k) % 4) for k in range(8)]
    u = Fraction(3 + seed, 2)
    f = {(2, 0, 0): c[0], (1, 1, 0): c[1], (0, 0, 2): c[2], (0, 1, 0): c[3]}
    g = {(3, 0, 0): c[4], (0, 2, 0): c[5], (1, 0, 1): c[6], (1, 0, 0): c[7]}
    x0 = (Fraction(1), Fraction(-2))

    def at(p):
        return sum(v * x0[0] ** i * x0[1] ** j * u ** k for (i, j, k), v in p.items())
    f[0, 0, 0], g[0, 0, 0] = -at(f), -at(g)                                  # para que el punto sea un equilibrio
    exact = N.linearize([N.rational(N.poly_from_dict(p)) for p in (f, g)], x0, (u,))

    def said(p):
        return parse("+".join(f"({v.numerator})/{v.denominator}*x^{i}*y^{j}*u^{k}" for (i, j, k), v in p.items()))
    s = P.Balances(("x", "y"), ("dx", "dy"), "u", (_less("dx", said(f)), _less("dy", said(g))), parse("x"))
    mine = P.linear_at(s, P.rests(s, {"x": 1.0, "y": -2.0, "u": float(u)})[0])
    assert all(abs(a - b) < 1e-10 for m, w in ((mine.a, exact.a), (mine.b, exact.b)) for p, q in zip(m, w, strict=True) for a, b in zip(p, q, strict=True))


def _less(name, e):
    from academic_core.domain.circuits.symbolic.expr import Sub, Sym
    return Sub(Sym(name), e)


def test_the_real_one_in_time():
    """x' = −x² + u desde 1 con u = 4: x = 2·tanh(2t + atanh ½)."""
    s = P.Balances(("x",), ("dx",), "u", (parse("dx+x^2-u"),), parse("x"))
    p = P.follow(s, (1.0,), 4.0, 2.0)
    assert max(abs(y - 2 * math.tanh(2 * t + math.atanh(0.5))) for t, y in zip(p.times, p.output, strict=True)) < 1e-7 and not p.cut
    runaway = P.follow(P.Balances(("x",), ("dx",), "", (parse("dx-x^2"),), parse("x")), (1.0,), 0.0, 2.0)
    assert runaway.cut and 0.99 < runaway.times[-1] <= 1                     # 1/(1 − t)


def test_what_is_free_and_what_only_looks_so():
    assert "infinitos" in study("x' = u", "u = 0").notes[0]
    flat = study("x' = −(x − 1)³ + u", "u = 0")
    assert flat.rests[0]["text"] == "x = 1; u = 0" and flat.matrices["a"] == "0" and not any("infinitos" in n for n in flat.notes)
    assert flat.kpi[0]["value"] == "dudoso" and "no dice" in flat.notes[0]
    root = study("x' = −x + sen 2x + 2·√x·u", "u = 1")                         # en 0 no hay derivada: se toma el siguiente
    assert root.rests[0]["text"].startswith("x = 0;") and root.pick == "1"


@pytest.mark.parametrize(("text", "point", "a"), [
    ("dx/dt = −x³ + u", "x=1", "-3"), ("ẋ = −2x + u", "u=1", "-2"), ("x' = −k(x − 1) + u\nk = 2", "u=0", "-2"), ("h(t)' = −h(t) + u(t)", "u=1", "-1"), ("x' + x = u", "u=2", "-1"),
    ("θ'' + 0,5θ' + 9,81senθ = u", "θ=0", "0 1; -9.81 -0.5"), ("m x'' = −k x − c x' + F\nm=1\nk=4\nc=0.4", "F=0", "0 1; -4 -0.4"), ("V' = −V/(R·C) + i/C\nR=1e3\nC=1e-6", "i=0,002", "-1000"),
    ("x' = −|x| + u", "x = 1", "-1"), ("x' = −sen^2 x − x + u", "x=0", "-1"), ("d²x/dt² = −4x + u", "u=0", "0 1; -4 0"), ("ω' = (Km·i − B·ω)/J\nKm=0,1\nB=0,01\nJ=0,01", "ω = 20", "-1")])
def test_how_it_can_be_written(text, point, a):
    assert study(text, point).matrices["a"] == a


@pytest.mark.parametrize(("text", "point", "why"), [
    ("", "", "Falta alguna derivada"), ("y = 3", "", "Falta alguna derivada"), ("x' = u", "", "Falta el punto de trabajo"), ("x' = a·x + b·u", "u=0", "Falta el valor de a y b"), ("x' = kx + u", "u=0", "k·x"),
    ("x' = u + sen(t)", "u=0", "depender de t"), ("x'^2 = u", "u=1", "sueltas"), ("x''' = u", "u=0", "segundas"), ("x' = y + u", "u=0", "Falta el valor de y"), ("x' = u\nx' = −x", "u=0", "2 ecuaciones y 1 incógnita"),
    ("a = b\nb = a\nx' = a·x + u", "u=0", "unas con otras"), ("x' = −x + u\nk = 1\nk = 2", "u=0", "dos veces"), ("x' = (x + u", "u=0", "No se entiende"), ("x' = −√x + u", "u = 0", "no hay modelo lineal"),
    ("h' = q − h²", "q = −1", "no se encuentra ningún equilibrio"), ("x' = −x + u", "z = 1", "no se entiende"), ("x' = u + 1/k\nk = 0", "u=0", "división"), ("x' = u\nx = 3", "u=0", "casilla"), ("x' == u", "u=0", "un signo ="),
    ("x' = −x + u", "u = 1; x = 3", "ningún equilibrio")])
def test_what_is_refused(text, point, why):
    s = C.study({"text": text, "point": point})
    if why == "división":
        why = "no da un número" if "número" in s.error else "ningún equilibrio"
    assert why in s.error and not s.plots, s.error


@pytest.mark.parametrize("example", C.EXAMPLES, ids=lambda e: e[0])
def test_the_examples(example):
    s = study(*example[2:5])
    assert s.plots["out"] and s.steps and s.model and s.jump
    real, line = s.plots["out"][0], s.plots["out"][1]
    assert real.y[0] == line.y[0] or example[0] == "oscillator"
    k = 4                                                                   # al empezar, los dos van juntos
    assert abs(real.y[k] - line.y[k]) <= abs(line.y[k] - line.y[0]) / 5 + abs(line.y[0]) / 10 ** 6


def test_a_wrong_jump():
    assert "no es un número" in C.study({"text": "x' = −x + u", "point": "u=1", "jump": "z"}).error
    assert "distinto de cero" in C.study({"text": "x' = −x + u", "point": "u=1", "jump": "0"}).error
