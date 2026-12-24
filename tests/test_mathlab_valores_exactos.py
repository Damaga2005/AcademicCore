"""Raíces con el cuadrado fuera, ángulos de 15°, 18° y 22,5°, soluciones complejas, derivada de orden n e independencia de vectores."""

import cmath
import math
import random
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits import mathlab as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as VAL
from academic_core.domain.circuits.mathlab import raices_complejas, valores_exactos
from academic_core.errors import AcademicCoreError


def calc(op, entrada):
    r = C.calcular(C.Peticion(op, entrada))
    assert r.sello.verdict == "verificado", (op, entrada, r.sello)
    return r.exacto


@pytest.mark.parametrize("n", [5, 8, 10, 12])
def test_todos_los_angulos_de_la_tabla(n):
    """En las tres primeras vueltas, y hacia atrás: seno, coseno y tangente contra los de Python."""
    for k in range(-2 * n, 6 * n + 1):
        for f, g in (("sin", math.sin), ("cos", math.cos), ("tan", math.tan)):
            v = valores_exactos._angulo(f, F(k, n))
            if v is not None:
                assert VAL.valor_real(v, {}) == pytest.approx(g(math.pi * k / n), abs=1e-9), (f, k, n)


@pytest.mark.parametrize(("escrito", "sale"), [
    ("sqrt(50)", "5·√2"), ("sqrt(1/2)", "√2/2"), ("root(54,3)", "3·raiz(2, 3)"), ("root(-54,3)", "-3·raiz(2, 3)"), ("sin(5*pi/12)", "(√6 + √2)/4"), ("cos(pi/5)", "(√5 + 1)/4"),
    ("abs(3+4*i)", "5"), ("log10(1000)", "3"), ("log10(1/100)", "-2"), ("sqrt(3+2*sqrt(2))", "√2 + 1"), ("sqrt(7-4*sqrt(3))", "2 - √3"),
    ("sqrt(2+sqrt(2))", "√(2 + √2)"), ("sqrt(x^2+8)", "√(x² + 8)"), ("sin(pi/7)", "sen(π/7)"), ("log10(20)", "log₁₀(20)"),
])
def test_simplificar_da_el_valor_exacto(escrito, sale):
    assert str(calc("simplificar", escrito)) == sale


@pytest.mark.parametrize("semilla", range(60))
def test_raices_al_azar(semilla):
    g = random.Random(semilla)
    n, q = g.choice([2, 2, 3, 4]), F(g.randint(1, 5000), g.randint(1, 60))
    v = VAL.valor_real(valores_exactos.exactos(mx.Root(n, mx.Num(q))), {})
    assert v == pytest.approx(float(q) ** (1 / n), rel=1e-12)
    a, b, r = g.randint(1, 30), g.randint(-9, 9), g.choice([2, 3, 5, 6, 7])
    if a + b * math.sqrt(r) > 0 and b:
        e = mx.parse(f"sqrt({a}+({b})*sqrt({r}))")
        assert VAL.valor_real(valores_exactos.exactos(e), {}) == pytest.approx(math.sqrt(a + b * math.sqrt(r)), rel=1e-9)


@pytest.mark.parametrize("semilla", range(80))
def test_soluciones_complejas_al_azar(semilla):
    """Se monta el polinomio con factores conocidos: tienen que salir sus raíces y no otras."""
    g = random.Random(semilla)
    p, raices = [F(g.choice([1, 2, -3]))], []
    for _ in range(g.randint(1, 3)):
        if g.random() < 0.4:
            a = F(g.randint(-6, 6), g.randint(1, 3))
            f = [-a, F(1)]
            raices.append(complex(a))
        else:
            a, b = g.randint(-4, 4), g.randint(1, 5)
            f = [F(a * a + b), F(-2 * a), F(1)]
            raices += [complex(a, math.sqrt(b)), complex(a, -math.sqrt(b))]
        q = [F(0)] * (len(p) + len(f) - 1)
        for i, x in enumerate(p):
            for j, y in enumerate(f):
                q[i + j] += x * y
        p = q
    halladas = [r.valor for r in raices_complejas.todas(p) for _ in range(r.veces)]
    assert len(halladas) == len(raices)
    for r in raices:
        cerca = min(halladas, key=lambda z: abs(z - r))
        assert abs(cerca - r) < 1e-6
        halladas.remove(cerca)


@pytest.mark.parametrize("p", [[1, 0, 0, 0, 1], [-1, 0, 0, 0, 0, 1], [2, 0, 4, 0, 1], [5, 0, 2, 0, 1], [1, 1, 0, 1], [3, 1, 0, 0, 0, 1], [-1, 0, 0, 0, 0, 0, 0, 1]])
def test_lo_escrito_es_la_raiz(p):
    """El texto, leído otra vez, tiene que cumplir la ecuación."""
    for r in raices_complejas.todas([F(c) for c in p]):
        t = r.texto.removeprefix("≈ ").replace(",", ".") if not r.exacta else r.texto.replace("√(", "R(").replace("·", "*")
        import re

        t = re.sub(r"√(\d+)", r"R(\1)", t)
        t = re.sub(r"(\d(?:\.\d+)?|\d)i\b", r"\1*1j", t)
        t = re.sub(r"(?<![A-Za-z\d.])i\b", "1j", t)
        z = complex(eval(t, {"R": cmath.sqrt}))
        assert abs(sum(c * z**k for k, c in enumerate(p))) < 1e-6, r.texto


def test_sin_solucion_real_dice_las_complejas():
    r = C.calcular(C.Peticion("resolver", "x^2 + 2*x + 5 = 0"))
    assert str(r.exacto[0]) == "sin solución" and any("-1 ± 2i" in a for a in r.avisos)
    assert not C.calcular(C.Peticion("resolver", "x^2 = 2")).avisos


@pytest.mark.parametrize(("f", "g"), [
    ("exp(2*x)", lambda n, x: 2**n * math.exp(2 * x)), ("1/(1-x)", lambda n, x: math.factorial(n) / (1 - x) ** (n + 1)), ("ln(x)", lambda n, x: (-1) ** (n - 1) * math.factorial(n - 1) / x**n),
    ("x*exp(x)", lambda n, x: (x + n) * math.exp(x)), ("sin(3*x+1)", lambda n, x: 3**n * math.sin(3 * x + 1 + n * math.pi / 2)), ("2^x", lambda n, x: math.log(2) ** n * 2**x),
    ("1/(x^2-1)", lambda n, x: (-1) ** n * math.factorial(n) / 2 * (1 / (x - 1) ** (n + 1) - 1 / (x + 1) ** (n + 1))),
    ("x^2*exp(3*x)", lambda n, x: 3**n * math.exp(3 * x) * (x * x + 2 * n * x / 3 + n * (n - 1) / 9)),
])
def test_derivada_de_orden_n(f, g):
    e = mx.parse(str(calc("derivar", {"expr": f, "var": "x", "orden": "n"})["Derivada de orden n"]))
    for n in (1, 2, 5, 8):
        for x in (0.3, 1.7):
            assert VAL.valor_real(e, {"n": float(n), "x": x}) == pytest.approx(g(n, x), rel=1e-9)


def test_derivada_de_orden_n_sin_formula():
    assert calc("derivar", {"expr": "x^3 - 2*x", "var": "x", "orden": "n"})["Vale para"] == "n ≥ 4"
    for f in ("tan(x)", "1/(x^2+1)", "sin(x)^2"):
        with pytest.raises(AcademicCoreError):
            calc("derivar", {"expr": f, "var": "x", "orden": "n"})


def test_independencia_y_base_ortonormal():
    r = calc("lineal", {"calculo": "independencia", "vectores": [[1, 2, 3], [4, 5, 6], [7, 8, 9]]})
    assert r["Respuesta"] == "linealmente dependientes" and r["Relación"] == "v₁ - 2·v₂ + v₃ = 0"
    assert calc("lineal", {"calculo": "independencia", "vectores": [[1, 2], [3, 4]]}) == {"Respuesta": "linealmente independientes", "Rango": "2 de 2 vectores"}
    assert calc("lineal", {"calculo": "base_ortonormal", "vectores": [[1, 1, 0], [1, 0, 1]]})["Base ortonormal"] == "(√2/2, √2/2, 0), (√6/6, -√6/6, √6/3)"
    assert calc("lineal", {"calculo": "base_ortonormal", "vectores": [[1, 2], [2, 4]]})["Sin dividir"] == "(1, 2)"


def test_matriz_por_un_numero_y_resta():
    assert calc("matriz", {"calculo": "escalar", "matriz": [[1, 2], [3, 4]], "k": "-1/2"}) == "[-1/2, -1; -3/2, -2]"
    assert calc("matriz", {"calculo": "resta", "matriz": [[1, 2], [3, "a"]], "b": [[1, 0], [0, 1]]}) == "[0, 2; 3, a - 1]"


def test_el_enunciado_de_la_derivada_de_orden_n():
    from academic_core.application import math_solver

    assert r"\mathrm{d}^{n}" in math_solver.solve("derivar", {"expr": "ln(x)", "var": "x", "orden": "n"}).statement
