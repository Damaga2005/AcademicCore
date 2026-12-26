# SPDX-License-Identifier: MIT
"""Raíces y teorema de Bolzano en funciones a trozos, y tangentes con una pendiente cuando la función lleva letras. El oráculo es SymPy, tramo a tramo."""

from __future__ import annotations

import random

import pytest
import sympy as sp

from academic_core.application import math_solver
from academic_core.application.math_detect import detect
from academic_core.errors import AcademicCoreError

x, b = sp.symbols("x b", real=True)


def _resuelve(texto):
    g = detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    return r, {f["label"]: f["text"] for f in r.rows}


@pytest.mark.parametrize("semilla", range(25))
def test_las_raices_son_las_de_cada_tramo(semilla):
    azar = random.Random(semilla)
    corte = azar.randint(-3, 3)
    hechas = []
    for _ in range(2):
        r1, r2, k = azar.randint(-6, 6), azar.randint(-6, 6), azar.choice([-2, -1, 1, 3])
        hechas.append(azar.choice([k * x - k * r1, sp.expand(k * (x - r1) * (x - r2)), x**2 + 1 + r1**2]))
    esperadas = {s for f, dentro in zip(hechas, (lambda v: v < corte, lambda v: v >= corte), strict=True) for s in sp.Poly(f, x).real_roots() if dentro(s)}
    _r, filas = _resuelve(f"f(x) = {{{str(hechas[0]).replace('**', '^')} si x<{corte}; {str(hechas[1]).replace('**', '^')} si x>={corte}}}, halla los ceros")
    dice = filas["Dónde vale 0"]
    assert (set() if dice == "en ningún punto" else {sp.Rational(t.split("= ")[1]) for t in dice.split("; ")}) == esperadas
    assert (filas.get("Cuántas veces") == ("una sola" if len(esperadas) == 1 else str(len(esperadas)))) == bool(esperadas)


@pytest.mark.parametrize(("texto", "donde"), [
    ("f(x) = {x²-1 si x<0; x+5 si x>=0}, calcula las raíces en [-3, 0)", "x = -1"),
    ("f(x) = {x²-1 si x<0; x si x>=0}, calcula las raíces en [-3, 0]", "x = -1; x = 0"),       # el borde cuenta con corchete…
    ("f(x) = {x²-1 si x<0; x si x>=0}, calcula las raíces en (-1, 0)", "en ningún punto"),      # …y no con paréntesis
    ("f(x) = {5 si x=1; x²-x si x≠1}, halla los ceros", "x = 0"),                               # en x = 1 vale 5
    ("f(x) = {e^x si x<0; cos(x) si 0<=x<=7}, halla los ceros", "x = π/2; x = 3·π/2"),
    ("f(x) = {x-1 si x<2; a·x si x>=2}, halla a para que sea continua y calcula sus raíces", "x = 1"),
])
def test_bordes_puntos_sueltos_e_intervalos(texto, donde):
    r, filas = _resuelve(texto)
    assert filas["Dónde vale 0"] == donde and r.seal["id"] == "ok"


@pytest.mark.parametrize("texto", ["f(x) = {0 si x<0; x-1 si x>=0}, halla los ceros", "f(x) = {e^x si x<0; cos(x) si x>=0}, halla los ceros"])
def test_con_infinitas_raices_se_dice(texto):
    with pytest.raises(AcademicCoreError):
        _resuelve(texto)


@pytest.mark.parametrize(("texto", "empieza"), [
    ("f(x) = {x-1 si x<2; x²-3 si x>=2}, comprueba el teorema de Bolzano en [0, 5]", "se cumplen las hipótesis"),
    ("f(x) = {x-1 si x<2; x²-9 si x>=2}, comprueba el teorema de Bolzano en [0, 5]", "no se cumplen las hipótesis: no es continua en x = 2"),
    ("f(x) = {x-1 si x<2; x²-3 si x>=2}, comprueba el teorema de Bolzano en [2, 5]", "no se cumplen las hipótesis: es continua en [2, 5], pero"),
    ("f(x) = {x-1 si 0<x<2; x²-3 si 2<=x<=5}, comprueba el teorema de Bolzano en [0, 5]", "no se puede usar: la función no está definida"),
    ("f(x) = {x-1 si x<2; x²-3 si x>=2}, comprueba el teorema de Bolzano en [1, 5]", "no se cumplen las hipótesis: es continua en [1, 5], pero"),      # f(1) = 0
])
def test_bolzano_mira_todas_las_hipotesis(texto, empieza):
    assert _resuelve(texto)[1]["Teorema de Bolzano"].startswith(empieza)


def test_la_pendiente_de_e_elevado_a_x_en_0_es_1():
    assert "pendientes 1 y 1" in _resuelve("f(x) = {e^x si x<0; x+1 si x>=0}, es derivable")[1]["En x = 0"]


@pytest.mark.parametrize(("f", "m", "siempre"), [
    (x**2 + b * x, 1, True), (x**2 + b * x + b**2, -3, True), (b * x**2 + x, 3, False), (x**3 + b * x, 1, False), (2 * x**2 - b, 0, True),
])
def test_tangente_paralela_con_una_letra(f, m, siempre):
    texto = str(f).replace("**", "^")
    r, filas = _resuelve(f"Sea la función f(x) = {texto}. ¿Es cierto que para cualquier valor de b existe una recta tangente a la gráfica de la función f(x) que sea paralela a la recta y = {m}*x - 1?")
    dice = filas.pop("¿Hay siempre, para cualquier valor de b?")
    assert dice.startswith("Sí" if siempre else "No: solo si") and r.seal["id"] == "ok"
    hallados = {sp.sympify(k.split(" = ")[1].replace("·", "*").replace("²", "**2").replace("√", "sqrt"), locals={"b": b}) for k in filas}
    for v in (-5, sp.Rational(-1, 2)):
        assert {sp.nsimplify(p.subs(b, v)) for p in hallados} == set(sp.solve(sp.Eq(sp.diff(f, x), m).subs(b, v), x))


def test_puntos_con_pendiente_escritos_al_reves():
    assert set(_resuelve("puntos en los que la tangente a x³ tiene pendiente 3")[1]) == {"(-1, -1)", "(1, 1)"}
    assert set(_resuelve("en qué puntos la recta tangente a x³-3x es horizontal")[1]) == {"(-1, 2)", "(1, -2)"}
