# SPDX-License-Identifier: MIT
"""El camino de las ecuaciones de grado 3 o más: a dónde llega, qué pasos da y que se puedan dibujar."""

from __future__ import annotations

import random
from fractions import Fraction

import numpy as np
import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import pasos_grado_alto as G
from academic_core.domain.circuits.mathlab.trace import Trace


def _run(text: str):
    trace = Trace()
    left, right = text.split("=")
    out = G.pasos(mx.Sub(mx.parse(left), mx.parse(right)), "x", trace)
    return out, trace.steps


def _rules(steps) -> list[str]:
    return [s.rule.rsplit(".", 1)[1] for s in steps][1:]


@pytest.mark.parametrize("text,want,rules", [
    ("x^3-6*x^2+11*x-6=0", [1, 2, 3], ["candidatas", "ruffini", "factores", "segundo"]),
    ("x^4-5*x^2+4=0", [-2, -1, 1, 2], ["cambio", "segundo", "potencia", "potencia"]),
    ("x^4+5*x^2+4=0", [], ["cambio", "segundo", "potencia", "potencia"]),
    ("x^4+x^2+1=0", [], ["cambio", "segundo"]),
    ("x^6-9*x^3+8=0", [1, 2], ["cambio", "segundo", "potencia", "potencia"]),
    ("x^5-x=0", [-1, 0, 1], ["comun", "despeja", "potencia"]),
    ("x^3=8", [2], ["despeja", "potencia"]),
    ("x^3=0", [0], ["potencia"]),
    ("x^3/6-x^2+11*x/6-1=0", [1, 2, 3], ["enteros", "candidatas", "ruffini", "factores", "segundo"]),
    ("(x-1)^2*(x^2-2)=0", [-(2**0.5), 1, 2**0.5], ["primero", "segundo"]),
    ("x^4+x^3-x^2-2*x-2=0", [-(2**0.5), 2**0.5], ["candidatas", "ninguna", "dos_de_segundo", "segundo", "segundo"]),
    ("x^3-3*x+1=0", [-1.879385241571817, 0.3472963553338607, 1.532088886237956], ["candidatas", "ninguna", "discriminante", "cosenos"]),
    ("x^3-x-1=0", [1.324717957244746], ["candidatas", "ninguna", "discriminante", "cardano"]),
])
def test_the_way(text, want, rules):
    out, steps = _run(text)
    assert out == pytest.approx(want, abs=1e-12) and _rules(steps) == rules


def test_ruffini_table():
    _out, steps = _run("x^3-6*x^2+11*x-6=0")
    assert steps[2].latex == r"\begin{matrix}  & 1 & -6 & 11 & -6 \\ 1 &  & 1 & -5 & 6 \\  & 1 & -5 & 6 & 0 \end{matrix}"
    assert steps[3].latex == r"(x - 1) \cdot \left(x^{2} - 5 x + 6\right) = 0"


@pytest.mark.parametrize("text", ["x^5-x-1=0", "x^2-1=0", "sin(x)=0", "x^13=1", "x^3-1000003*x^2+7*x-1000000007=0"])
def test_where_it_does_not_reach(text):
    assert _run(text)[0] is None
    assert math_solver.solve("resolver", text).rows          # y el motor resuelve igual


def _random(rng) -> list[Fraction]:
    """Productos de factores de grado 1, 2 y 3 con coeficientes pequeños, a veces fraccionarios."""
    c = [Fraction(rng.choice([1, 1, 2, -1]), rng.choice([1, 1, 3]))]
    while len(c) < 4 or (len(c) < 7 and rng.random() < 0.4):
        f = [Fraction(rng.randint(-4, 4)) for _ in range(rng.choice([1, 1, 2, 3]))] + [Fraction(rng.choice([1, 1, 2]))]
        c = [sum((c[i] * f[k - i] for i in range(len(c)) if 0 <= k - i < len(f)), Fraction(0)) for k in range(len(c) + len(f) - 1)]
    return c


def test_it_arrives_where_the_roots_are():
    """Contra las raíces de NumPy, que van por otro camino (autovalores), con cada raíz hallada sustituida en el polinomio."""
    rng, done = random.Random(12), 0
    for _ in range(400):
        c = _random(rng)
        text = " + ".join(f"({v})*x^{k}" for k, v in enumerate(c))
        out, steps = _run(f"{text}=0")
        if out is None:
            continue
        done += 1
        roots = np.roots([float(v) for v in reversed(c)])
        size = max(abs(float(v)) for v in c)
        for x in out:
            assert abs(sum(float(v) * x**k for k, v in enumerate(c))) < 1e-9 * size * max(1, abs(x)) ** len(c), (c, x)
            assert min(abs(roots - x)) < 2e-2, (c, x)       # las dobles y triples de NumPy se separan
        for z in roots:                                     # y ninguna real se queda fuera
            if abs(z.imag) < 1e-9:
                assert min((abs(x - z.real) for x in out), default=1) < 2e-2, (c, z)
        assert all(s.latex for s in steps)
    assert done > 250


def test_the_engine_says_the_same():
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG
    rng = random.Random(5)
    for _ in range(40):
        text = " + ".join(f"({v})*x^{k}" for k, v in enumerate(_random(rng)))
        out, _steps = _run(f"{text}=0")
        if out is not None:
            theirs = sorted({round(s.valor, 7) for s in EG.resolver(mx.parse(text), "x").soluciones})
            assert out == pytest.approx(theirs, abs=1e-6), text


def test_every_step_can_be_drawn(qapp):
    from academic_core.ui.formula import layout
    rng = random.Random(9)
    texts = [" + ".join(f"({v})*x^{k}" for k, v in enumerate(_random(rng))) + "=0" for _ in range(40)]
    for text in [*texts, "x^3-3*x+1=0", "x^4-10*x^2+1=0", "x^3-x-1=0", "x^5=7"]:
        for s in _run(text)[1]:
            assert layout(s.latex, 18, 0).width > 0, s.latex


def test_huge_numbers_do_not_break_it():
    out = _run(f"x^3-{10**400}*x^2+1=0")[0]
    assert out is None


def test_la_de_grado_cuatro_que_no_se_parte_se_cuenta_con_ferrari():
    """Cientos al azar, con las raíces de NumPy como patrón; y lo que dice el paso de la m se cumple."""
    R, vistas = random.Random(11), 0
    for _ in range(500):
        c = [R.randint(-9, 9) for _ in range(5)]
        if not c[4] or not c[0]:
            continue
        trace = Trace()
        dadas = G.pasos(mx.parse("+".join(f"({k})*x^{i}" if i else f"({k})" for i, k in enumerate(c))), "x", trace)
        assert dadas is not None
        if not any(s.rule.endswith("resolvente") for s in trace.steps):
            continue
        vistas += 1
        patron = sorted(float(z.real) for z in np.roots(c[::-1]) if abs(z.imag) < 1e-7)
        assert dadas == pytest.approx(patron, rel=1e-6, abs=1e-6), c
    assert vistas > 250


def test_los_pasos_de_ferrari():
    assert _run("x^4+x+1=0")[0] == []                       # antes no llegaba: ninguna solución real
    trace = Trace()
    G.pasos(mx.parse("x^4+2*x^3-3*x^2+x-5"), "x", trace)
    dice = {s.rule.rsplit(".", 1)[-1]: s.latex for s in trace.steps}
    assert dice["reducida"].endswith(r"y^{4} - \frac{9}{2} y^{2} + 5 y - \frac{103}{16} = 0")
    assert dice["resolvente"].endswith("8 m^{3} - 36 m^{2} + 92 m - 25 = 0") and r"m \approx 0{,}305857" in dice["resolvente_raiz"]
    assert dice["vuelta"].endswith(r"x \approx -3{,}19182,\quad x \approx 1{,}4097")


def test_la_coma_decimal_no_deja_hueco(qapp):
    from academic_core.ui.formula import layout
    assert layout("0{,}5", 20).width == layout("0.5", 20).width < layout("0, 5", 20).width
