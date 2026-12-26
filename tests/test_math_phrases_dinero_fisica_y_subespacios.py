# SPDX-License-Identifier: MIT
"""Dinero, física de una fórmula, polígonos y álgebra lineal con palabras: lo que contesta el motor contra la cuenta hecha aquí aparte."""

from __future__ import annotations

import math
import random
import re
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.errors import AcademicCoreError


def answer(text: str):
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert r.seal["id"] == "ok", (text, r.seal)
    return r


def rows(text: str) -> dict[str, str]:
    return {x["label"]: x["text"] for x in answer(text).rows}


def number(text: str) -> float:
    r = answer(text)
    t = (r.approx or r.rows[0]["text"]).split("≈")[-1].replace(",", ".").replace("%", "").strip()
    return float(Fraction(t))


def _es(t: str) -> float:
    return float(t.replace(",", ".").replace("%", "").strip())


@pytest.mark.parametrize("text, want", [
    ("energía cinética de 2 kg a 10 m/s", 100), ("energía cinética de un coche de 1000 kg a 72 km/h", 200000), ("fuerza para acelerar 5 kg a 3 m/s^2", 15),
    ("un cuerpo cae desde 20 m, ¿cuánto tarda en llegar al suelo?", math.sqrt(40 / 9.8)), ("una piedra cae desde 45 m, ¿con qué velocidad llega al suelo?", math.sqrt(2 * 9.8 * 45)),
    ("energía potencial de 3 kg a 10 m de altura", 294), ("periodo de un péndulo de 1 m", 2 * math.pi / math.sqrt(9.8)), ("densidad de un cuerpo de 200 g y 50 cm^3", 4000), ("trabajo de una fuerza de 20 N que mueve un cuerpo 5 m", 100),
    ("perímetro de un rectángulo de 3 por 4", 14), ("área de un rectángulo de 3,5 por 4", 14), ("diagonal de un rectángulo de 3 por 4", 5), ("longitud de un arco de 60 grados con radio 5", 5 * math.pi / 3),
    ("área de un sector circular de 90 grados y radio 4", 4 * math.pi), ("ángulos interiores de un pentágono regular", 108), ("¿cuánto suman los ángulos interiores de un pentágono?", 540),
    ("suma de los ángulos interiores de un polígono de 7 lados", 900), ("número de diagonales de un octógono", 20), ("¿cuántas diagonales tiene un hexágono?", 9), ("pasa 3 m^2 a cm^2", 30000),
])
def test_one_formula(text, want):
    assert number(text) == pytest.approx(want, rel=1e-6)


@pytest.mark.parametrize("text", [
    "energía cinética de 2 kg", "fuerza para acelerar 5 kg a 3 m/s", "energía cinética de 2 kg a 10 m/s con rozamiento", "un cuerpo cae desde 20 m con paracaídas, ¿cuánto tarda en llegar al suelo?",
    "un cuerpo cae desde 20 m en la luna, ¿cuánto tarda en llegar al suelo?", "longitud de un arco de 400 grados con radio 5", "f(x,y)=(x^2,y)",
])
def test_what_does_not_fit_is_not_guessed(text):
    assert not detect(text)


def test_mortgage_against_its_own_table():
    r = rows("cuota de una hipoteca de 150000 a 30 años al 3%")
    owed, fee = 150000.0, _es(r["cuota"])
    for _ in range(360):
        owed = owed * (1 + 0.03 / 12) - fee
    assert abs(owed) < 360 * 0.01 * 3 and _es(r["Total pagado"]) == pytest.approx(360 * fee, abs=360 * 0.006)
    assert rows("cuota mensual de un préstamo de 12.000 € al 6% a 5 años")["cuota"] == "231,99"


def test_net_value_and_rate_of_return():
    assert number("VAN de una inversión de 1000 con flujos 500, 400, 300 al 10%") == pytest.approx(-1000 + 500 / 1.1 + 400 / 1.1**2 + 300 / 1.1**3, abs=1e-3)
    i = _es(rows("TIR de -1000, 500, 400, 300")["TIR"])
    assert -1000 + 500 / (1 + i) + 400 / (1 + i) ** 2 + 300 / (1 + i) ** 3 == pytest.approx(0, abs=0.01)
    assert rows("TAE de un 6% nominal mensual")["TAE"].startswith("6,1677")
    assert rows("intereses de 2000 € al 3% simple durante 18 meses")["Intereses"] == "90,00"


def _matrix(text: str) -> list[list[Fraction]]:
    return [[Fraction(c.strip().replace("−", "-")) for c in r.split(",")] for r in text.strip("[]").split(";")]


def _vectors(text: str) -> list[list[Fraction]]:
    return [[Fraction(c) for c in v.replace("−", "-").split(",")] for v in re.findall(r"\(([^()]+)\)", text)]


def test_linear_maps_by_their_formula():
    rnd = random.Random(5)
    for _ in range(25):
        n, m = rnd.choice(((2, 2), (3, 2), (2, 3), (3, 3)))
        a = [[rnd.randint(-2, 2) for _ in range(n)] for _ in range(m)]
        names = "xyz"[:n]
        r = {x["label"]: x["text"] for x in solve("espacios", {"calculo": "aplicacion_formula", "formula": ["+".join(f"({c})*{v}" for c, v in zip(row, names)) for row in a], "vars": list(names)}).rows}
        assert _matrix(r["Matriz"]) == a
        ker = _vectors(r["Núcleo"]) if r["Núcleo"] != "{0}" else []
        assert all(not any(sum(c * x for c, x in zip(row, u)) for row in a) and any(u) for u in ker)
        assert int(r["Dimensión del núcleo"]) + int(r["Dimensión de la imagen"]) == n
        assert r["Inyectiva"].startswith("sí") == (not ker) and r["Suprayectiva"].startswith("sí") == (int(r["Dimensión de la imagen"]) == m)
    for bad in (["x*y", "y"], ["x+1", "y"], ["x^2", "y"], ["sin(x)", "y"]):
        with pytest.raises(AcademicCoreError):
            solve("espacios", {"calculo": "aplicacion_formula", "formula": bad, "vars": ["x", "y"]})


def test_change_of_basis_and_subspace():
    p = _matrix(answer("matriz de cambio de base de {(1,1),(1,-1)} a {(1,0),(1,1)}").rows[0]["text"])
    b1, b2 = [(1, 1), (1, -1)], [(1, 0), (1, 1)]
    for j in range(2):                                       # cada vector de la primera base, montado con los de la segunda
        assert [sum(p[k][j] * b2[k][i] for k in range(2)) for i in range(2)] == list(b1[j])
    assert answer("matriz de cambio de base de {(1,1),(1,-1)} a la canónica").rows[0]["text"] == "[1, 1; 1, -1]"
    r = rows("dimensión del subespacio generado por (1,0,1), (0,1,1), (1,1,2)")
    assert r["Dimensión"] == "2"
    with pytest.raises(AcademicCoreError):
        solve("espacios", {"calculo": "matriz_de_paso", "B1": [[1, 1], [2, 2]], "B2": [[1, 0], [0, 1]]})


def test_systems_by_name_and_letter_power():
    assert [x["text"] for x in answer("resuelve por Cramer 2a+b=5, a-3b=-1").rows] == ["a = 2", "b = 1"]
    assert "(1, 2, 3)" in answer("resuelve por Gauss x+y+z=6, 2x-y+z=3, x+2y-z=2").rows[0]["text"]
    assert answer("calcula A^n si A=[1 1;0 1]").rows[0]["text"] == "[1, n; 0, 1]"


def test_lu_rebuilds_the_matrix():
    r = {k.split(" = ")[0]: _matrix(k.split(" = ")[1]) for k in (x["text"] for x in answer("factorización LU de [2 1;4 5]").rows)}
    mul = lambda a, b: [[sum(x * y for x, y in zip(row, col)) for col in zip(*b)] for row in a]  # noqa: E731
    assert mul(r["L"], r["U"]) == mul(r["P"], [[2, 1], [4, 5]])
