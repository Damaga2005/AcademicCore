# SPDX-License-Identifier: MIT
"""Los pasos de las ecuaciones que no son polinomios: a dónde llegan, qué cuentan y que solo se enseñen si llegan a la respuesta.

También los fallos del resolvedor que salieron al escribirlos (familias repetidas, incompletas o donde la ecuación no existe).
"""

from __future__ import annotations

import math
import random

import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import ecuaciones_casos, mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import pasos_ecuacion as P
from academic_core.domain.circuits.mathlab import pasos_trigonometrica as T
from academic_core.domain.circuits.mathlab.trace import Trace


def _ecuacion(text: str) -> mx.Expr:
    left, right = text.split("=")
    return mx.Sub(mx.parse(left), mx.parse(right))


def _run(modulo, text: str):
    trace = Trace()
    out = modulo.pasos(_ecuacion(text), "x", trace)
    return out, trace.steps


def _rules(steps) -> list[str]:
    return [s.rule.rsplit(".", 1)[1] for s in steps]


@pytest.mark.parametrize("text,want,rules", [
    ("1/(x-1)+2/(x+1)=1", [0, 3], ["fracciones", "prohibidos", "multiplica", "ordena", "comun"]),
    ("x/(x-2)+3/(x+2)=8/(x^2-4)", [-7], ["fracciones", "prohibidos", "multiplica", "ordena", "segundo", "descarta"]),
    ("abs(2*x-3)=5", [-1, 4], ["absoluto", "caso", "primero", "caso", "primero"]),
    ("abs(x^2-4)=3*x", [1, 4], ["absoluto", "caso", "segundo", "caso", "segundo", "descarta", "descarta"]),
    ("abs(x)=-2", [], ["absoluto", "imposible"]),
    ("abs(x-1)=abs(2*x+3)", [-4, -2 / 3], ["absoluto", "caso", "primero", "caso", "primero"]),
    ("abs(x-1)+abs(x+2)=5", [-3, 2], ["trozos", "trozo", "trozo", "trozo"]),
    ("sqrt(x+7)-x=1", [2], ["raiz", "eleva", "segundo", "descarta", "vale"]),
    ("sqrt(x+5)+sqrt(x)=5", [4], ["raiz", "eleva", "raiz", "eleva", "primero", "vale"]),
    ("sqrt(2*x+3)=-1", [], ["raiz", "imposible"]),
    ("cbrt(x+1)=2", [7], ["raiz", "eleva", "primero"]),
    ("e^(2*x)-3*e^x+2=0", [0, math.log(2)], ["exponencial", "cambio", "segundo", "iguala", "toma_ln"]),
    ("4^x-2^x-12=0", [2], ["exponencial", "cambio", "segundo", "descarta", "iguala"]),
    ("2^(x+1)+2^(x-1)=20", [3], ["exponencial", "despeja", "iguala"]),
    ("e^x+1=0", [], ["exponencial", "despeja", "imposible"]),
    ("3^x=5^(x-1)", [math.log(5) / math.log(5 / 3)], ["bases", "toma_ln", "agrupa"]),
    ("ln(x)+ln(x-1)=ln(6)", [3], ["dominio", "junta", "quita_log", "segundo", "descarta"]),
    ("log10(x)+log10(x-3)=1", [5], ["dominio", "junta", "quita_log", "segundo", "descarta"]),
    ("ln(x)^2-3*ln(x)+2=0", [math.e, math.e**2], ["logaritmo", "segundo", "deshace", "deshace"]),
    ("ln(2*x-1)=3", [(math.e**3 + 1) / 2], ["logaritmo", "deshace"]),
])
def test_the_way(text, want, rules):
    out, steps = _run(P, text)
    assert out == pytest.approx(sorted(want), abs=1e-12) and _rules(steps) == rules


def test_what_it_says():
    _out, steps = _run(P, "1/(x-1)+2/(x+1)=1")
    assert steps[1].latex == r"x - 1 \ne 0 \;\Rightarrow\; x \ne 1,\qquad x + 1 \ne 0 \;\Rightarrow\; x \ne -1"
    assert steps[2].latex == r"\text{m.c.m.} = \left(x - 1\right) \cdot \left(x + 1\right):\qquad \left(x + 1\right) + 2\left(x - 1\right) - \left(x^{2} - 1\right) = 0"
    _out, steps = _run(P, "sqrt(x+7)-x=1")
    assert steps[3].latex == r"x = -3:\quad \sqrt{4} \ne -2" and steps[4].latex == r"x = 2:\quad \sqrt{9} = 3"
    _out, steps = _run(P, "3^x=5^(x-1)")
    assert steps[2].latex == r"x = \frac{-\ln 5}{\ln 3 - \ln 5} \approx 3{,}15066"
    _out, steps = _run(T, "sin(3*x)=1/2")
    assert steps[1].latex.endswith(r"x = \frac{\pi}{18} + \frac{2\pi}{3} k,\quad x = \frac{5\pi}{18} + \frac{2\pi}{3} k")
    _out, steps = _run(T, "cos(2*pi*x)=1/2")
    assert steps[1].latex.endswith(r"x = \frac{1}{6} + k,\quad x = -\frac{1}{6} + k")


@pytest.mark.parametrize("text,rules", [
    ("2*sin(x)^2-3*sin(x)+1=0", ["forma", "cambio", "segundo", "angulos", "angulos"]),
    ("sin(2*x)=cos(x)", ["forma", "multiple", "junta", "comun", "angulos", "angulos"]),
    ("cos(2*x)+3*sin(x)=2", ["forma", "multiple", "junta", "pitagoras", "cambio", "segundo", "angulos", "angulos"]),
    ("sin(x)=cos(x)", ["forma", "divide", "angulos"]),
    ("sin(x)^2-3*sin(x)*cos(x)+2*cos(x)^2=0", ["forma", "divide", "cambio", "segundo", "angulos", "angulos"]),
    ("3*sin(x)+4*cos(x)=5", ["forma", "onda", "angulos"]),
    ("sqrt(3)*sin(x)+cos(x)=1", ["forma", "onda", "angulos"]),
    ("cos(x)=2", ["forma", "imposible"]),
    ("tan(2*x-1)=2", ["forma", "angulos"]),
    ("cos(2*pi*x)=1/2", ["forma", "angulos"]),
])
def test_the_way_with_angles(text, rules):
    assert _rules(_run(T, text)[1]) == rules


@pytest.mark.parametrize("text", ["e^x+x=3", "x^x=2", "ln(x)=x-2", "sqrt(x)+abs(x)=2", "x^2-1=0", "e^x=2^x+1", "sin(x)=x/2", "sin(x)+ln(x)=0"])
def test_where_they_do_not_reach(text):
    assert _run(P, text)[0] is None and _run(T, text)[0] is None


def _azar(rng) -> str:
    c = lambda a=-5, b=5: rng.choice([v for v in range(a, b + 1) if v])  # noqa: E731
    lin = lambda: rng.choice(["x", f"({c()}*x+{c()})", f"(x+{c()})"])  # noqa: E731
    u = rng.choice(["x", "2*x", "x+pi/3", "x-1", "x/2"])
    f = lambda: rng.choice(["sin", "cos"])  # noqa: E731
    return rng.choice([
        f"{c()}/{lin()}+{c()}*x/{lin()}={c()}", f"{c()}*abs({lin()})+{c()}*abs({lin()})={c()}", f"abs({lin()})={c()}*x+{c()}",
        f"sqrt({lin()})=x+{c()}", f"sqrt({lin()})={c()}+sqrt({lin()})", f"3^(2*x)+{c()}*3^x+{c()}=0", f"2^({lin()})={c(1)}*3^({lin()})",
        f"{c(1, 2)}*ln({lin()})+{c()}*ln({lin()})=ln({c(1, 9)})", f"ln(x)^2+{c()}*ln(x)+{c()}=0",
        f"{c()}*{f()}(2*x)+{c()}*{f()}(x)={rng.choice([0, c()])}", f"{c()}*sin({u})^2+{c()}*sin({u})+{c()}=0",
        f"{c()}*sin({u})^2+{c()}*sin({u})*cos({u})+{c()}*cos({u})^2={rng.choice([0, c()])}", f"{c()}*sin({u})+{c()}*cos({u})={c()}",
        f"{c()}*tan({u})^2+{c()}*tan({u})={c()}", f"{f()}(3*x)*{f()}(x)=0"])


def test_they_arrive_where_the_function_vanishes():
    """Cada solución se sustituye en la ecuación, y entre −8 y 8 no hay ningún cambio de signo que se haya quedado fuera."""
    rng, hechas = random.Random(24), 0
    for _ in range(150):
        text = _azar(rng)
        f = _ecuacion(text)
        y = lambda v: mvexpr_evaluacion_especiales.valor_real(f, {"x": v})  # noqa: B023, E731
        trig = "sin" in text or "cos" in text or "tan" in text
        out, _steps = _run(T if trig else P, text)
        if out is None:
            continue
        hechas += 1
        todas = T.puntos(out, 9.0) if trig else out
        for v in todas:
            assert (w := y(v)) is not None and abs(w) < 1e-6 * max(1.0, abs(v)) ** 2, (text, v, w)
        xs = [-8.0123 + 0.0071 * i for i in range(2257)]
        antes = None
        for x in xs:
            w = y(x) if not trig or abs(x) < 8 else None
            if antes is not None and w is not None and antes[1] * w < 0 and abs(antes[1]) + abs(w) < 1:
                assert any(antes[0] - 1e-6 <= v <= x + 1e-6 for v in todas), (text, x)
            antes = None if w is None else (x, w)
    assert hechas > 120


@pytest.mark.parametrize("text", ["e^(2*x)-3*e^x+2=0", "1/(x-1)+2/(x+1)=1", "abs(2*x-3)=5", "sqrt(x+7)-x=1", "ln(x)+ln(x-1)=ln(6)", "2*sin(x)^2-3*sin(x)+1=0", "cos(x)=2"])
def test_on_the_screen_there_is_one_story(text):
    s = math_solver.solve("resolver", {"ecuacion": text})
    rules = [p["rule"] for p in s.steps]
    assert any(r.startswith(("ecuacion.camino.", "ecuacion.trig.")) for r in rules)
    assert not {"resolver.familia", "resolver.estrategia", "ecuacion.ceros", "ecuacion.cambio_exp", "ecuacion.logs", "ecuacion.radicales"} & set(rules)
    assert "u__" not in str(s.steps) and s.seal["id"] == "ok"


@pytest.mark.parametrize("text,rows", [
    ("sin(x)+sin(2*x)=0", ["x = π·k,  k ∈ ℤ", "x = 2/3·π + 2·π·k,  k ∈ ℤ", "x = -2/3·π + 2·π·k,  k ∈ ℤ"]),    # x = π salía suelta y con arcotangentes
    ("3*sin(x)+4*cos(x)=5", ["x = 1/2·π - arctan(4/3) + 2·π·k,  k ∈ ℤ"]),                                   # repetida
    ("sqrt(3)*sin(x)+cos(x)=1", ["x = 2·π·k,  k ∈ ℤ", "x = 2/3·π + 2·π·k,  k ∈ ℤ"]),                       # 2,094… en vez de 2π/3
    ("sin(x)^2-3*sin(x)*cos(x)+2*cos(x)^2=0", ["x = 1/4·π + π·k,  k ∈ ℤ", "x = arctan(2) + π·k,  k ∈ ℤ"]),     # 1,107… en vez de arctan 2
    ("cos(x)^2-2*cos(x)+1=0", ["x = 2·π·k,  k ∈ ℤ"]),                                                       # añadía x ≈ 0,0001
    ("sin(x/2)=cos(x)", ["x = 1/3·π + 4·π·k,  k ∈ ℤ", "x = 5/3·π + 4·π·k,  k ∈ ℤ", "x = 3·π + 4·π·k,  k ∈ ℤ"]),   # 9,42477797… en vez de 3π
    ("cos(x)=2", ["sin solución"]),
    ("3*sin(2*pi*x)+4*cos(2*pi*x)=5", ["x = (1/2·π - arctan(4/3))/(2·π) + k,  k ∈ ℤ"]),                       # «… − 0)/(2π) + 2π/(2π)·k»
    ("sin(x)/tan(x)=1", ["sin solución"]),                                                                  # daba x ≈ −1,7·10⁻⁸, donde no existe
    ("sin(x)/tan(x)=0", ["sin solución"]),
])
def test_what_the_solver_got_wrong(text, rows):
    assert [r["text"] for r in math_solver.solve("resolver", {"ecuacion": text}).rows] == rows


def test_two_close_solutions_are_not_taken_for_one():
    """El arreglo de cos²x − 2cos x + 1 no puede comerse soluciones de verdad que estén muy juntas."""
    assert len(ecuaciones_casos.resolver("sin(x)*(sin(x)-1/1000)=0").familias) == 4


def test_a_family_is_drawn_as_a_formula():
    s = math_solver.solve("resolver", {"ecuacion": "sin(x)=-1/2"})
    assert [r["tex"] for r in s.rows] == [r"x = -\frac{\pi}{6} + 2 \pi k,\quad k \in \mathbb{Z}", r"x = \frac{7 \pi}{6} + 2 \pi k,\quad k \in \mathbb{Z}"]
    assert not s.hypotheses                                  # las condiciones del motor repetían los pasos
    assert math_solver.solve("resolver", {"ecuacion": "e^x+x^2=3"}).rows[0]["text"].startswith("x ≈ -1,67")


def test_all_the_steps_can_be_drawn(qapp):
    from academic_core.ui import formula

    rng = random.Random(5)
    for _ in range(60):
        text = _azar(rng)
        for modulo in (P, T):
            for step in _run(modulo, text)[1]:
                assert not step.latex or formula.layout(step.latex, 20, 300).width > 0, (text, step.latex)


@pytest.mark.parametrize("text", ["ln(x)-ln(2*x)", "sqrt(x)^2", "ln(x)^2", "sqrt(x)*sqrt(x+1)", "asin(x-5)*0+x"])
def test_an_integral_where_there_is_no_function(text):
    """Con x < 0 los complejos se cancelan y salía un número «verificado»: −ln 2, −3/2…"""
    s = math_solver.solve("integrar", {"expr": text, "a": "-3", "b": "-2"})
    assert s.seal["id"] != "ok" and s.rows[0]["text"] == "No se puede calcular"


@pytest.mark.parametrize("text,x,want", [("ln(x)^2", -1, None), ("ln(x)-ln(2*x)", -1, None), ("ln(-x)-ln(-2*x)", -1, -math.log(2)), ("asin(x)^2", 2, None), ("cbrt(x)", -8, -2), ("ln(x)^2", math.e, 1)])
def test_a_real_value_has_real_parts(text, x, want):
    got = mvexpr_evaluacion_especiales.valor_real(mx.parse(text), {"x": x})
    assert got is None if want is None else got == pytest.approx(want)


def test_the_domain_of_a_squared_logarithm():
    s = math_solver.solve("estudio", {"expr": "ln(x)^2"})
    assert next(r["text"] for r in s.rows if r["label"] == "Dominio") == "(0, +∞)"          # salía (−∞, 0) ∪ (0, +∞)


@pytest.mark.parametrize("text,rows,path", [
    ("1/cos(x) = 2", ["x = 1/3·π + 2·π·k,  k ∈ ℤ", "x = -1/3·π + 2·π·k,  k ∈ ℤ"], ["divisor", "forma", "angulos"]),
    ("tan(x) = sin(x)", ["x = π·k,  k ∈ ℤ"], ["divisor", "forma", "comun", "angulos", "angulos"]),
    ("sin(x)/(1+cos(x)) = 1", ["x = 1/2·π + 2·π·k,  k ∈ ℤ"], ["divisor", "forma", "onda", "angulos", "agujeros"]),
    ("sin(x)*cot(x) = 1", ["sin solución"], ["divisor", "forma", "comun", "angulos", "angulos", "agujeros"]),
])
def test_what_divides(text, rows, path):
    s = math_solver.solve("resolver", {"ecuacion": text})
    assert [r["text"] for r in s.rows] == rows and s.seal["id"] == "ok" and not s.notes
    assert [x["rule"].removeprefix("ecuacion.trig.") for x in s.steps[:-1]] == path


@pytest.mark.parametrize("text", ["cos(x)/tan(x) = 0", "sin(x)*cot(x) = 1", "(1-cos(x))/sin(x) = 0"])
def test_there_is_no_tangent_there(text):
    """cos x/tg x = 0 daba π/2 + πk con el sello «Verificado», y en π/2 no existe la tangente."""
    s = math_solver.solve("resolver", {"ecuacion": text})
    assert [r["text"] for r in s.rows] == ["sin solución"] and s.seal["id"] == "ok"


def test_dividing_at_random():
    """Un cociente de senos y cosenos al azar: las familias de los pasos, contra los cambios de signo del numerador donde el divisor no es 0."""
    rng = random.Random(41)
    ups = ["1", "sin(x)", "cos(x)", "tan(x)", "(1-2*sin(x))", "cos(2*x)", "sin(2*x)", "2*cos(x)"]
    seen = 0
    for _ in range(60):
        a, b, c = rng.choice(ups), rng.choice(["sin(x)", "cos(x)", "tan(x)", "(2+sin(x))", "(1+2*cos(x))"]), rng.choice(["1", "2", "sin(x)", "cos(x)"])
        f = mx.parse(f"{a}/{b} - {c}")
        got = T.pasos(f, "x", Trace())
        if got is None:
            continue
        seen += 1
        val = lambda x, f=f: mvexpr_evaluacion_especiales.valor_real(f, {"x": x})  # noqa: E731
        assert all(abs(val(x)) < 1e-6 for x in T.puntos(got)), (a, b, c)
        xs = [-6.2 + 0.0031 * k for k in range(4000)]
        ys = [val(x) for x in xs]
        for x, u, v in zip(xs, ys, ys[1:]):
            if u is not None and v is not None and u * v < 0 and abs(u) + abs(v) < 0.2:
                hueco = any(abs(math.sin(x + d)) < 1e-6 or abs(math.cos(x + d)) < 1e-6 for d in [k * 0.0031 / 3100 for k in range(3101)]) and "tan" in a + b
                assert hueco or min(abs(x + 0.0015 - y) for y in T.puntos(got)) < 0.003, (a, b, c, x)
    assert seen > 40
