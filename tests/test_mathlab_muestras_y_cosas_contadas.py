# SPDX-License-Identifier: MIT
"""Muestras de gente que hace algo bien o mal, paquetes con algo dentro, grupos descritos con una frase y sistemas con cosas que se cuentan.

Las probabilidades se comprueban contra SciPy o cuentas con fracciones hechas aquí; los sistemas, buscando entre todos los enteros.
"""

from __future__ import annotations

import random
from fractions import Fraction

import pytest
from scipy import stats

from academic_core.application import math_detect, math_solver


def solved(text: str):
    guess = math_detect.detect(text)
    assert guess, text
    r = math_solver.solve(guess[0].op, guess[0].entry)
    assert r.seal["id"] == "ok"
    return guess[0], r


def value(text: str) -> float:
    return float(solved(text)[1].approx.replace("·10⁻", "e-").replace(",", "."))


WELL = "El 90 % de los conductores aparca de forma correcta. Se observa a 20 conductores. Halla la probabilidad de que "


@pytest.mark.parametrize("asked, right, low, high", [
    ("al menos 18 aparquen correctamente", True, 18, 20), ("como mucho 2 aparquen mal", False, 0, 2), ("más de 3 no aparquen correctamente", False, 4, 20),
    ("ninguno aparque mal", False, 0, 0), ("exactamente 17 aparquen bien", True, 17, 17), ("alguno aparque incorrectamente", False, 1, 20)])
def test_right_and_wrong(asked, right, low, high):
    law = stats.binom(20, 0.9 if right else 0.1)
    assert value(WELL + asked) == pytest.approx(law.cdf(high) - law.cdf(low - 1), rel=1e-8)


@pytest.mark.parametrize("op, share, sanctioned, low, high", [
    ("superior o igual", 10, "no sean sancionados", 0, 4), ("superior", 10, "no sean sancionados", 0, 5), ("superior", 10, "sean sancionados", 6, 50),
    ("superior o igual", 11, "sean multados", 6, 50), ("superior", 11, "no sean multados", 0, 5)])
def test_a_limit_on_the_share(op, share, sanctioned, low, high):
    text = f"El 85 % de los vecinos recicla de forma adecuada. Se toma una muestra de 50 vecinos y si el porcentaje de vecinos que comete errores es {op} al {share} %, el barrio es {'multado' if 'multad' in sanctioned else 'sancionado'}. Calcula la probabilidad de que {sanctioned}"
    law = stats.binom(50, 0.15)
    assert value(text) == pytest.approx(law.cdf(high) - law.cdf(low - 1), rel=1e-8)


PACK = "Cajas de 20 bombillas. El 5% de las bombillas son defectuosas. "


@pytest.mark.parametrize("asked, expected", [
    ("Halla la probabilidad de que en una caja no haya ninguna defectuosa", stats.binom(20, .05).pmf(0)), ("Halla la probabilidad de que una caja tenga al menos 2 defectuosas", stats.binom(20, .05).sf(1)),
    ("Se compran 8 cajas. Halla la probabilidad de que más de 3 cajas tengan alguna bombilla defectuosa", stats.binom(8, 1 - .95 ** 20).sf(3)),
    ("Se compran 8 cajas. Halla la probabilidad de que al menos el 30 % de las cajas no tenga ninguna bombilla defectuosa", stats.binom(8, .95 ** 20).sf(2))])
def test_packs(asked, expected):
    assert value(PACK + asked) == pytest.approx(expected, rel=1e-8)


GROUPS = "El 70 % de los socios de un club residen en la ciudad y el resto en aldeas cercanas. El 80 % de los socios que vienen de fuera de la ciudad llegan puntuales y el 10 % de los socios que residen en la ciudad llegan tarde. "


@pytest.mark.parametrize("asked, expected", [
    ("Calcula el porcentaje de socios del club que llegan tarde", Fraction(13, 100)), ("Halla la probabilidad de que sea de una aldea si ha llegado tarde", Fraction(6, 13)),
    ("Halla la probabilidad de que sea de la ciudad si se sabe que ha llegado puntual", Fraction(63, 87))])
def test_groups_told_with_a_sentence(asked, expected):
    assert value(GROUPS + asked) == pytest.approx(float(expected), rel=1e-8)


def test_random_shops():
    rng = random.Random(8)
    for _ in range(30):
        a, b, x, y = rng.randint(2, 9), rng.randint(10, 19), rng.randint(1, 30), rng.randint(1, 30)
        text = f"Una tienda vende gorras a {a} € y camisas a {b} €. Ayer se vendieron {x + y} prendas y se ingresaron {a * x + b * y} €. ¿Cuántas gorras y camisas se vendieron?"
        rows = {r["label"]: r["text"] for r in solved(text)[1].rows}
        found = [(i, x + y - i) for i in range(x + y + 1) if a * i + b * (x + y - i) == a * x + b * y]
        assert found == [(int(rows["Gorras"]), int(rows["Camisas"]))]


@pytest.mark.parametrize("text, expected", [
    ("En una granja hay gallinas y conejos. Hay 35 cabezas y 94 patas. ¿Cuántas gallinas y conejos hay?", {"Gallinas": "23", "Conejos": "12"}),
    ("En una clase hay 30 alumnos. Hay 6 chicas más que chicos. ¿Cuántos chicos y chicas hay?", {"Chicos": "12", "Chicas": "18"}),
    ("Hay el triple de perros que de gatos. En total hay 24 animales. Halla el número de perros y gatos", {"Perros": "18", "Gatos": "6"}),
    ("En una hucha hay 30 monedas de 1 € y de 2 €. En total hay 47 €. ¿Cuántas monedas de 1 € y de 2 € hay?", {"Monedas de 1 €": "13", "Monedas de 2 €": "17"}),
    ("Un examen tiene 20 preguntas. Cada acierto suma 3 puntos y cada fallo resta 1 punto. Ha sacado 40 puntos. ¿Cuántos aciertos y fallos ha tenido?", {"Aciertos": "15", "Fallos": "5"})])
def test_things_that_are_counted(text, expected):
    assert {r["label"]: r["text"] for r in solved(text)[1].rows} == expected


def test_what_is_taken_for_granted_is_said():
    r = solved("En una granja hay gallinas y conejos. Hay 35 cabezas y 94 patas. ¿Cuántas gallinas y conejos hay?")[1]
    assert any("4 patas" in str(n) for n in r.notes)
    r = solved("En una clase hay 30 alumnos. Hay 7 chicas más que chicos. ¿Cuántos chicos y chicas hay?")[1]
    assert any("no puede ser" in str(n) for n in r.notes)


@pytest.mark.parametrize("text", [
    "En una clase hay 30 alumnos. Hay 6 chicas más que chicos y 3 zurdos. ¿Cuántos chicos y chicas hay?",               # sobra un dato
    "Un hotel tiene habitaciones dobles y sencillas. En total tiene 50 habitaciones y 87 camas. ¿Cuántas habitaciones dobles y sencillas tiene?",
    "Un bocadillo cuesta 3 € y un refresco 2 €. Se han gastado 24 €. ¿Cuántos bocadillos y refrescos se han comprado?",   # falta uno
    PACK + "Halla la probabilidad de que en una caja haya alguna azul", PACK + "Se compran 8 cajas. Halla la probabilidad de que una caja no tenga más de 3 defectuosas",
    WELL + "al menos 18 lleven gafas", "El 90 % de los conductores aparca de forma correcta. Se observa a 20 peatones. Halla la probabilidad de que al menos 18 aparquen bien"])
def test_what_is_not_understood_is_not_guessed(text):
    assert not math_detect.detect(text)
