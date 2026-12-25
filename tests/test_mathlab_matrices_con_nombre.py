# SPDX-License-Identifier: MIT
"""Cuentas y ecuaciones con matrices que tienen nombre, rectas del espacio, áreas y letras por hallar, escritas como en un examen.

Lo que sale se compara con SymPy o SciPy, que no usan nada del motor.
"""

from __future__ import annotations

import random

import pytest
import sympy as sp
from scipy import integrate, stats

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import expresion_matricial as EM
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, rectas_del_espacio
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def pide(texto: str):
    g = math_detect.detect(texto)[0]
    return math_solver.solve(g.op, g.entry)


def filas(texto: str) -> dict[str, str]:
    r = pide(texto)
    assert r.seal["id"] == "ok", r.seal
    return {f["label"]: f["text"] for f in r.rows}


def unica(texto: str) -> str:
    ((k, v),) = filas(texto).items()
    return f"{k}: {v}" if k in ("Sí", "No") else v


def _sy(m) -> sp.Matrix:
    return sp.Matrix([[sp.sympify(mvexpr_presentacion.text(x).replace("^", "**").replace("λ", "la").replace("μ", "mu")) for x in f] for f in m])


def _escrita(m: sp.Matrix) -> str:
    return "[" + "; ".join(", ".join(str(x).replace("**", "^") for x in m.row(i)) for i in range(m.rows)) + "]"


# -- cuentas
@pytest.mark.parametrize("semilla", range(12))
def test_cuentas_al_azar_frente_a_sympy(semilla):
    rng, a = random.Random(semilla), sp.Symbol("a")
    n = rng.choice((2, 3))
    A, B = (sp.Matrix(n, n, lambda i, j: rng.randint(-4, 4) + (a if rng.random() < 0.15 else 0)) for _ in range(2))
    matrices = EM.lee_matrices(f"A = {_escrita(A)}; B = {_escrita(B)}")
    for expr, sale in (("2A - 3B^t", 2 * A - 3 * B.T), ("(A+B)^2 - A·B", (A + B) ** 2 - A * B), ("A^3 + 2I", A ** 3 + 2 * sp.eye(n)), ("|A|·B", A.det() * B), ("tr(AB)·I - A'", (A * B).trace() * sp.eye(n) - A.T)):
        v, _donde = EM.calcula(expr, matrices, Trace())
        assert (_sy(v) - sale).applyfunc(sp.simplify) == sp.zeros(n, n), (expr, A, B)
        assert EM.comprueba(expr, matrices, v)


@pytest.mark.parametrize("semilla", range(15))
def test_ecuaciones_al_azar(semilla):
    """X se pone en la ecuación con SymPy; si se dice que no hay, SymPy tampoco la encuentra."""
    rng = random.Random(100 + semilla)
    n, m = rng.choice(((2, 2), (2, 3), (3, 2)))
    A = sp.Matrix(n, n, lambda i, j: rng.randint(-2, 2))
    C = sp.Matrix(m, m, lambda i, j: rng.randint(-2, 2))
    B = sp.Matrix(n, m, lambda i, j: rng.randint(-5, 5))
    matrices = EM.lee_matrices(f"A = {_escrita(A)}; B = {_escrita(B)}; C = {_escrita(C)}")
    for ec, lado in (("AX = B", lambda X: A * X), ("XC = B", lambda X: X * C), ("AX + X = B", lambda X: A * X + X), ("AXC - 2X = B", lambda X: A * X * C - 2 * X), ("AX + XC = B", lambda X: A * X + X * C)):
        X, _libres, _d = EM.despeja(ec, matrices, Trace())
        if X is not None:
            assert (lado(_sy(X)) - B).applyfunc(sp.expand) == sp.zeros(n, m), (ec, A, B, C)
        else:
            xs = sp.symbols(f"x:{n * m}")
            assert sp.linsolve(list(lado(sp.Matrix(n, m, xs)) - B), xs) == sp.S.EmptySet


def test_no_siempre_se_puede_despejar():
    libres = pide("A = [1,1;1,1], B = [2,0;2,0]. Resuelve AX = B")
    assert "λ" in libres.rows[0]["text"] and any("cualquier número" in n for n in libres.notes)
    assert unica("A = [1,2;2,4], B = [1,0;0,1]. AX = B") == "No hay ninguna matriz X que lo cumpla"
    for ec in ("X^2 = A", "X^-1 = A"):
        with pytest.raises(AcademicCoreError, match="sin cuadrados ni inversas"):
            EM.despeja(ec, EM.lee_matrices("A = [1,2;3,4]"), Trace())


@pytest.mark.parametrize("texto, sale", [
    ("A = [1 2; 3 4]; B = [0 1; 1 0]; A*B", "[2, 1; 4, 3]"), ("Dadas A = [[1,0],[2,1]] y B = [[3,1],[0,2]], resuelve la ecuación matricial XA + B = 2I", "[1, -1; 0, 0]"),
    ("A = [1,2;3,4]. ¿Es A invertible?", "Sí: su determinante es -2"), ("A = [1,2;2,4]. ¿A es singular?", "Sí: su determinante es 0"), ("A = [1,2;2,4]. ¿Es A simétrica?", "Sí"), ("A=[0,1;-1,0]. ¿es A²=-I?", "Sí"),
    ("A=[0,1;-1,0]. ¿es A²=I?", "No"), ("A = [1,a;a,4]. ¿Para qué valores de a es singular A?", "a = -2 o a = 2"), ("A = [1,2;3,4]. Calcula A^2 - 5A - 2I", "[0, 0; 0, 0]"),
])
def test_maneras_de_pedirlo(texto, sale):
    assert unica(texto) == sale


def test_lo_que_no_cuadra_se_dice():
    with pytest.raises(AcademicCoreError, match="en ese orden"):
        pide("A=[1,2;3,4], B=[1;1]. Calcula B·A")
    with pytest.raises(AcademicCoreError, match="falta la identidad"):
        EM.calcula("A + 1", EM.lee_matrices("A = [1,2;3,4]"), Trace())
    with pytest.raises(AcademicCoreError, match="no tiene inversa"):
        EM.calcula("A^-1", EM.lee_matrices("A = [1,2;2,4]"), Trace())
    assert not math_detect.detect("A = [1,2;3,4], cuéntame algo de A")


# -- rectas del espacio
@pytest.mark.parametrize("texto", ["(x,y,z) = (1+2t, 3t, -1-t)", "x = 1+2t, y = 3t, z = -1-t", "(1,0,-1) + t(2,3,-1)", "(x-1)/2 = y/3 = (z+1)/(-1)", "3x - 2y = 3, x + 2z = -1", "3x - 2y = 3 y x + 2z = -1", "-2z - x = 1; 2y = 3x - 3", "A(1,0,-1) y B(3,3,-2)", "r: (1+2s, 3s, -1-s)"])
def test_la_misma_recta_escrita_de_varias_maneras(texto):
    p, v = rectas_del_espacio.lee(texto)
    assert sp.Matrix(v).cross(sp.Matrix([2, 3, -1])) == sp.zeros(3, 1)
    assert (sp.Matrix(p) - sp.Matrix([1, 0, -1])).cross(sp.Matrix([2, 3, -1])) == sp.zeros(3, 1)


@pytest.mark.parametrize("texto", ["(1, 2, 3)", "x + y + z = 1", "x + y = 1, 2x + 2y = 5", "(t², 1, 0)", "(1+t, s, 0)", "hola"])
def test_lo_que_no_es_una_recta(texto):
    with pytest.raises(AcademicCoreError):
        rectas_del_espacio.lee(texto)


def test_punto_y_recta_al_azar_frente_a_sympy():
    rng = random.Random(8)
    for _ in range(25):
        p, a, v = ([rng.randint(-5, 5) for _ in range(3)] for _ in range(3))
        if not any(v):
            continue
        d = sp.Line3D(sp.Point3D(*a), sp.Point3D(*(x + y for x, y in zip(a, v)))).distance(sp.Point3D(*p))
        r = math_solver.solve("geometria", {"calculo": "punto_recta_espacio", "P": p, "recta": f"({a[0]}, {a[1]}, {a[2]}) + t({v[0]}, {v[1]}, {v[2]})"})
        texto = r.rows[0]["text"].split(" ≈ ")[0]
        assert sp.simplify(sp.sympify(texto.replace("√", "sqrt ").replace("·", "*").replace("sqrt ", "sqrt(", 1).replace("/", ")/", 1) if "√" in texto and "/" in texto else texto.replace("·", "*").replace("√", "sqrt(") + (")" if "√" in texto else "")) - d) == 0


@pytest.mark.parametrize("texto, clave, sale", [
    ("punto de corte de la recta (t,t,2t) con el plano x+y+z=8", "Punto de corte", "(2, 2, 4)"), ("posición relativa de la recta x=1+t, y=2-t, z=3 y el plano x+y+z=3", "Posición", "la recta es paralela al plano"),
    ("posición relativa de las rectas (t,0,0) y (1,2t,0)", "Posición", "se cortan"), ("posición relativa de las rectas (t,0,0) y (t,1,0)", "Posición", "paralelas"), ("distancia entre los planos x+y+z=1 y x+y+z=3", "Posición", "planos paralelos"),
    ("posición relativa de las rectas y=2x+1 e y=-x+4", "Punto de corte", "(1, 3)"),
])
def test_rectas_y_planos_con_palabras(texto, clave, sale):
    assert filas(texto)[clave] == sale


# -- áreas
@pytest.mark.parametrize("texto, f, a, b", [
    ("área entre x²-4 y el eje x entre x=0 y x=2", lambda x: abs(x * x - 4), 0, 2), ("área entre x²-4 y el eje x", lambda x: abs(x * x - 4), -2, 2), ("área bajo la curva x² entre 0 y 3", lambda x: x * x, 0, 3),
    ("área limitada por y=x² y las rectas x=1, x=2", lambda x: x * x, 1, 2), ("área entre x³ y el eje de abscisas, desde x=-1 hasta x=2", lambda x: abs(x ** 3), -1, 2),
    ("calcula el área de la región plana limitada por las gráficas de las funciones f(x)=x²-1 y g(x)=x+1", lambda x: abs(x * x - x - 2), -1, 2),
])
def test_areas_frente_a_scipy(texto, f, a, b):
    esperado = integrate.quad(f, a, b, points=[c for c in (0, 2) if a < c < b])[0]
    assert float(sp.sympify(next(iter(filas(texto).values())).split(" = ")[-1].split(" ≈ ")[0])) == pytest.approx(esperado, rel=1e-9)


@pytest.mark.parametrize("texto", ["área de un triángulo de base 3 y altura 4", "área del círculo de radio 3"])
def test_las_areas_de_figuras_siguen_igual(texto):
    assert pide(texto).rows[0]["text"] == {"t": "6", "c": "9·π"}["t" if "triángulo" in texto else "c"]


# -- una letra por hallar
@pytest.mark.parametrize("texto, sale", [
    ("halla el valor de a para que la integral de 0 a 1 de a·x² sea 5", ["a = 15"]), ("calcula k para que ∫ x² dx entre 0 y k valga 9", ["k = 3"]), ("halla a tal que la integral de 1/x entre 1 y a es 2", ["a = e^2"]),
])
def test_letra_en_una_integral(texto, sale):
    assert [r["text"] if not r["label"] else f"{r['label']} = {r['text']}" for r in pide(texto).rows] == sale


def test_letra_en_una_tangente():
    assert filas("halla m para que la recta y=mx sea tangente a la curva y=e^x") == {"m = e": "se tocan en (1, e)"}
    assert filas("halla k para que y=2x+k sea tangente a y=x³-x") == {"k = 2": "se tocan en (-1, 0)", "k = -2": "se tocan en (1, 0)"}
    assert pide("halla k para que y=2x+k sea tangente a y=5x").rows[0]["text"] == "Ningún valor de k"


# -- sucesos y la aproximación por la normal
def test_dos_sucesos():
    r = filas("P(A)=0.4, P(A∪B)=0.7, P(B|A)=0.5. Halla P(B)")
    assert r["P(B)"] == "1/2" and r["P(no A|B)"] == "3/5" and r["P(A|no B)"] == "2/5" and r["P(no A∩no B)"] == "3/10"


@pytest.mark.parametrize("texto", ["aproxima por la normal P(X>180) con X~B(200, 0.85)", "P(X>180) con X~B(200, 0.85) usando la aproximación normal", "X sigue una B(200, 0.85). Calcula P(X>180) aproximando por la normal"])
def test_binomial_por_la_normal(texto):
    r = pide(texto)
    assert float(r.approx.replace(",", ".")) == pytest.approx(stats.norm.sf((180.5 - 170) / 25.5 ** 0.5), rel=1e-8)
    assert float(r.rows[0]["text"].replace(",", ".")) == pytest.approx(stats.binom.sf(180, 200, 0.85), rel=1e-8)


# -- a trozos, con la pregunta detrás
def test_a_trozos_con_la_pregunta_detras():
    assert filas("f(x) = x+a si x<1, x² si x≥1, halla a para que sea continua")["Continua con"] == "a = 0"
    assert filas("f(x) = ln(x²+1)/x si x≠0, 0 si x=0, es continua")["Continua"] == "en todo su dominio"
