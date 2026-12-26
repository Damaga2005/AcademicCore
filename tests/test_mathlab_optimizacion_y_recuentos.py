# SPDX-License-Identifier: MIT
"""Problemas de máximos y mínimos contados, dos datos y dos cantidades, y «¿de cuántas formas…?».

Los óptimos se comparan con SciPy, que los busca sin derivar; los recuentos, con listas escritas aparte. No hay ejercicio oficial."""

from __future__ import annotations

import itertools
import math
import random

import pytest
from scipy.optimize import minimize_scalar

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser
from academic_core.errors import AcademicCoreError


def solved(text: str):
    g = math_detect.detect(text)
    assert g, f"no se ha entendido «{text}»"
    s = math_solver.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok", (text, s.seal)
    return {r["label"]: r["text"] for r in s.rows}


def number(text: str) -> float:
    return float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(text)), {}))


def best(f, a: float, b: float) -> tuple[float, float]:
    r = minimize_scalar(f, bounds=(a, b), method="bounded", options={"xatol": 1e-11})
    return float(r.x), float(r.fun)


@pytest.mark.parametrize("text, rows", [
    ("halla las dimensiones del rectángulo de área máxima cuyo perímetro es 20 cm", {"Base": "5", "Altura": "5", "Área máxima": "25"}),
    ("De todos los rectángulos de área 36 cm² halla el de perímetro mínimo", {"Base": "6", "Altura": "6", "Perímetro mínimo": "24"}),
    ("de todos los rectángulos inscritos en una circunferencia de radio 5 halla el de área máxima", {"Base": "5·√2", "Altura": "5·√2", "Área máxima": "50"}),
    ("Halla dos números positivos que sumen 20 y cuyo producto sea máximo", {"Un número": "10", "El otro": "10", "Producto máximo": "100"}),
    ("Se quiere construir una caja abierta por arriba de base cuadrada y volumen 32 m³. Calcula las dimensiones para gastar el menor material", {"Lado de la base": "4", "Altura": "2", "Material mínimo": "48"}),
    ("Un granjero tiene 100 m de valla para cercar un campo rectangular junto a un río. Dimensiones para que el área sea máxima", {"Cada lado perpendicular": "25", "Lado paralelo": "50", "Área máxima": "1250"}),
    ("De una hoja de cartón de 16 cm por 10 cm se cortan cuadrados iguales en las esquinas para hacer una caja sin tapa. Halla el lado del cuadrado para que el volumen sea máximo",
     {"Lado que se corta": "2", "Largo de la base": "12", "Ancho de la base": "6", "Volumen máximo": "144"}),
    ("halla el punto de la parábola y=x² más cercano a (3,0)", {"x": "1", "y": "1", "Distancia mínima": "√5"})])
def test_measure_problems(text, rows):
    assert solved(text) == rows


@pytest.mark.parametrize("text, pairs", [
    ("el perímetro de un rectángulo es 20 y su área es 24, halla los lados", {"x = 4, y = 6", "x = 6, y = 4"}), ("la suma de dos números es 10 y su producto es 21", {"x = 3, y = 7", "x = 7, y = 3"}),
    ("la suma de dos números es 10 y su diferencia es 4", {"x = 7", "y = 3"})])
def test_two_data_and_two_quantities(text, pairs):
    g = math_detect.detect(text)[0]
    s = math_solver.solve(g.op, g.entry)
    assert s.seal["id"] == "ok" and {r["text"] for r in s.rows} == pairs


def test_random_measures_against_a_search_without_derivatives():
    rng = random.Random(5)
    for _ in range(12):
        v = rng.randint(2, 900)
        out = solved(f"halla las dimensiones de un cilindro de volumen {v} y superficie mínima")
        r, least = best(lambda r, v=v: 2 * math.pi * r * r + 2 * v / r, 1e-3, 50)
        assert number(out["Radio"]) == pytest.approx(r, rel=1e-5) and number(out["Superficie mínima"]) == pytest.approx(least, rel=1e-9)
        out = solved(f"una caja sin tapa de volumen {v} con base cuadrada, dimensiones para que la superficie sea mínima")
        x, least = best(lambda x, v=v: x * x + 4 * v / x, 1e-3, 100)
        assert number(out["Lado de la base"]) == pytest.approx(x, rel=1e-5) and number(out["Superficie mínima"]) == pytest.approx(least, rel=1e-9)
        a, b = rng.randint(5, 40), rng.randint(5, 40)
        out = solved(f"De una hoja de {a} cm por {b} cm se cortan cuadrados en las esquinas para hacer una caja de volumen máximo")
        x, most = best(lambda x, a=a, b=b: -x * (a - 2 * x) * (b - 2 * x), 0, min(a, b) / 2)
        assert number(out["Lado que se corta"]) == pytest.approx(x, rel=1e-5) and number(out["Volumen máximo"]) == pytest.approx(-most, rel=1e-9)


@pytest.mark.parametrize("text", [
    "rectángulo de perímetro 20 m y área máxima en cm", "un bote cilíndrico de 1 litro, dimensiones para que la superficie sea mínima", "rectángulo con perímetro 20 y área 24 y diagonal máxima",
    "dos números cuya suma es 20 y el producto de uno por el cuadrado del otro es máximo", "Un granjero tiene 100 m de valla para cercar un campo rectangular dividido en dos zonas. Dimensiones para que el área sea máxima",
    "halla las dimensiones del rectángulo de perímetro 20 y área máxima inscrito en un triángulo", "cuántos números de 3 cifras mayores que 500 hay",
    "¿De cuántas formas se puede elegir un comité de 3 personas entre 10 si Ana tiene que estar?"])
def test_what_is_not_understood_is_not_guessed(text):
    assert math_detect.detect(text) == []


@pytest.mark.parametrize("entry", [
    {"expr": "x*y", "sujeto": "2x + 2y = 20", "busca": "mínimo"}, {"expr": "x^2 + y^2", "sujeto": "x + y = 20", "busca": "máximo"}, {"expr": "x^3 - 3x", "sujeto": "", "busca": "máximo"}])
def test_when_there_is_no_best_it_is_said(entry):
    with pytest.raises(AcademicCoreError, match="no hay (?:máximo|mínimo)"):
        math_solver.solve("multivar", {"calculo": "optimiza", **entry})


def test_the_data_must_leave_one_letter_free():
    with pytest.raises(AcademicCoreError, match="una letra más que datos"):
        math_solver.solve("multivar", {"calculo": "optimiza", "expr": "x + y + z", "sujeto": "x*y = 4", "busca": "mínimo"})


@pytest.mark.parametrize("text, many", [
    ("de cuántas formas se pueden sentar 6 personas en una mesa redonda", 120), ("de cuántas formas se puede elegir un comité de 3 personas entre 10", 120),
    ("en una carrera de 8 corredores, de cuántas formas se pueden repartir oro, plata y bronce", 336), ("¿De cuántas formas se pueden elegir presidente, secretario y tesorero entre 12 personas?", 1320),
    ("cuántos números de 3 cifras hay", 900), ("¿Cuántos números pares de 4 cifras distintas hay?", sum(1 for n in range(1000, 10000, 2) if len(set(str(n))) == 4)),
    ("cuántos números de 3 cifras distintas se pueden formar con las cifras 1,2,3,4,5", 60), ("¿Cuántos números de 3 cifras se pueden formar con las cifras 0,1,2,3 sin repetir?", 18),
    ("cuántos números de cuatro cifras múltiplos de 5 se pueden formar con las cifras del 1 al 6", 216)])
def test_counting(text, many):
    assert next(iter(solved(text).values())) == str(many)


def test_random_numbers_with_some_digits():
    rng = random.Random(9)
    for _ in range(60):
        digits, size, twice, ends = rng.sample(range(10), rng.randint(1, 7)), rng.randint(1, 4), rng.random() < 0.5, rng.choice(["", "pares", "impares", "múltiplos de 5"])
        s = math_solver.solve("probabilidad", {"calculo": "numeros", "cifras": digits, "largo": size, "repite": twice, "condicion_final": ends})
        texts = {"".join(map(str, c)) for c in itertools.product(digits, repeat=size)}
        good = [w for w in texts if (size == 1 or w[0] != "0") and (twice or len(set(w)) == size) and {"": True, "pares": int(w) % 2 == 0, "impares": int(w) % 2 == 1, "múltiplos de 5": int(w) % 5 == 0}[ends]]
        assert s.rows[0]["text"] == str(len(good)), (digits, size, twice, ends)
