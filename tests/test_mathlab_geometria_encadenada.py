# SPDX-License-Identifier: MIT
"""Puntos, rectas y planos con nombre y construcciones encadenadas, contra la geometría de SymPy."""

from __future__ import annotations

import random
import re
from fractions import Fraction

import pytest
import sympy as sp

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab.geometria_encadenada import encadena
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def rows(text: str) -> dict[str, str]:
    g = math_detect.detect(text)
    assert g, f"no se ha entendido «{text}»"
    s = math_solver.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok", s.seal
    return {r["label"]: r["text"] for r in s.rows}


def point(text: str) -> tuple:
    return tuple(sp.Rational(v) for v in re.findall(r"-?\d+(?:/\d+)?", text))


@pytest.mark.parametrize("text, label, value", [
    ("Sean A(1,0,0), B(0,1,0) y C(0,0,1). Halla el plano que pasa por A, B y C", "Plano", "x + y + z - 1 = 0"), ("Sean A(1,0,0), B(0,1,0) y C(0,0,1). Halla el área del triángulo ABC", "Área", "√3/2"),
    ("Dados los puntos A(1,0,0), B(0,1,0), C(0,0,1) y D(1,1,1), calcula el volumen del tetraedro ABCD", "Volumen", "1/3"), ("Sea r: (1+t, 2t, 3) y π: x+y+z=1. Halla el punto de corte de r y π", "Punto", "(0, -2, 3)"),
    ("Sean P(1,2,1) y π: 2x-2y+z=1. Halla el simétrico de P respecto de π", "Punto", "(17/9, 10/9, 13/9)"), ("Sean r: x-1=y=z y A(1,1,1). Halla el plano perpendicular a r que pasa por A", "Plano", "x + y + z - 3 = 0"),
    ("Sean A(0,0,0) y B(2,4,6). Sea M el punto medio de A y B. Halla la distancia entre M y A", "Distancia", "√14")])
def test_named_statements(text, label, value):
    assert rows(text)[label].startswith(value)


@pytest.mark.parametrize("text", [
    "Sea a un número real", "Sea r: (1+t, 2t, 3) y π: x+y+z=1. Halla el simétrico de A respecto de π", "Sean A(1,0,0) y B(0,1,0). Halla la recta bonita que pasa por A y B",
    "Sean A(1,0,0) y A(0,1,0). Halla la recta que pasa por A y A"])
def test_what_is_not_understood_is_not_guessed(text):
    assert math_detect.detect(text) == []


def test_random_chains_against_sympy():
    rng = random.Random(21)
    seen = 0
    for _ in range(60):
        a, b, c, d = (tuple(rng.randint(-5, 5) for _ in range(3)) for _ in range(4))
        pa, pb, pc, pd = map(sp.Point3D, (a, b, c, d))
        if len({a, b, c, d}) < 4 or sp.Point3D.is_collinear(pa, pb, pc):
            continue
        objects = [f"A = {a}", f"B = {b}", f"C = {c}", f"D = {d}", "r = recta(A, B)", "α = plano(A, B, C)", "s = recta_paralela(D, r)"]
        plane, line = sp.Plane(pa, pb, pc), sp.Line3D(pa, pb)
        ask = lambda what: next(iter(encadena(objects, what, Trace()).values()))  # noqa: B023, E731
        assert sp.Point3D(*point(ask("proyeccion(D, α)"))) == plane.projection(pd)
        assert sp.Point3D(*point(ask("proyeccion(C, r)"))) == line.projection(pc)
        assert sp.Point3D(*point(ask("simetrico(D, medio(A, B))"))) == sp.Point3D(*(x + y - z for x, y, z in zip(a, b, d, strict=True)))
        cut = plane.intersection(sp.Line3D(pd, direction_ratio=plane.normal_vector))[0]
        assert sp.Point3D(*point(ask("corte(recta_perpendicular(D, α), α)"))) == cut
        far = encadena(objects, "distancia(r, s)", Trace())["Distancia"]
        assert float(sp.N(line.distance(pd))) == pytest.approx(float(far.split("≈")[-1].replace(",", ".")) if "≈" in far else float(sp.sympify(far.replace("√", "sqrt(").replace("/", ")/") if "√" in far and "/" in far else far.replace("√", "sqrt(") + (")" if "√" in far else ""))), rel=1e-6)
        seen += 1
    assert seen > 40


@pytest.mark.parametrize("ask, why", [
    ("recta(A, A)", "dos puntos iguales"), ("plano(A, B, medio(A, B))", "en línea"), ("recta_paralela(A, π)", "necesita un punto y una recta"), ("corte(r, π)", "paralela al plano"), ("giro(A, r)", "no sé construir")])
def test_impossible_constructions_say_why(ask, why):
    with pytest.raises(AcademicCoreError, match=why):
        encadena(["A = (1, 0, 0)", "B = (0, 1, 0)", "π = z = 4", "r = recta(A, B)"], ask, Trace())


def test_values_stay_exact():
    assert encadena(["A = (1/3, 0, 0)", "B = (0, 1/7, 2)"], "medio(A, B)", Trace()) == {"Punto": f"({Fraction(1, 6)}, {Fraction(1, 14)}, 1)"}


def test_random_cubes_and_right_triangles():
    rng = random.Random(4)
    seen = 0
    for _ in range(40):
        p, n, d = (tuple(rng.randint(-4, 4) for _ in range(3)) for _ in range(3))
        if any(n) and sum(a * b for a, b in zip(p, n, strict=True)) != d[0]:
            r = rows(f"Halla el volumen del cubo con una cara en el plano {n[0]}x+({n[1]})y+({n[2]})z={d[0]} y un vértice en P{p}")
            plane = sp.Plane(sp.Point3D(*sp.Matrix(n) * sp.Rational(d[0], sum(c * c for c in n))), normal_vector=n)
            side = plane.distance(sp.Point3D(*p))
            assert float(r["Volumen"].split("≈")[-1].replace(",", ".")) == pytest.approx(float(side ** 3), rel=1e-6) if "≈" in r["Volumen"] else sp.Rational(r["Volumen"]) == side ** 3
            assert sp.Point3D(*point(r["Otro vértice"])) == plane.projection(sp.Point3D(*p))
            seen += 1
    assert seen > 30
    s = math_solver.solve("geometria", {"calculo": "triangulo_rectangulo", "cateto": "(0, 0, 0) + t(1, 2, 2)", "hipotenusa": "(0, 0, 0) + t(0, 3, 4)", "longitud_hipotenusa": "5"})
    # por (0, 3, 4), con dirección (14, 1, −8): 14·1 + 1·2 − 8·2 = 0
    assert s.rows[1]["text"] == "x = 14·t, y = 3 + t, z = 4 - 8·t" and s.seal["id"] == "ok"


@pytest.mark.parametrize("entry, why", [
    ({"calculo": "cubo", "P": [1, 0, 0], "plano": "x+y+z=1"}, "está en el plano"), ({"calculo": "triangulo_rectangulo", "cateto": "(t, 0, 0)", "hipotenusa": "(0, t, 0)", "longitud_hipotenusa": "1"}, "perpendiculares"),
    ({"calculo": "triangulo_rectangulo", "cateto": "(t, 0, 0)", "hipotenusa": "(t, 1, 1)", "longitud_hipotenusa": "1"}, "no se cortan")])
def test_figures_that_cannot_be_built(entry, why):
    with pytest.raises(AcademicCoreError, match=why):
        math_solver.solve("geometria", entry)
