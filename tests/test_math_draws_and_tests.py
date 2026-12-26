# SPDX-License-Identifier: MIT
"""Sorteos y contrastes contados. Lo esperado se cuenta aparte, con combinaciones o con la fórmula del libro escrita aquí."""

from math import comb, erfc, sqrt

import pytest

from academic_core.application import math_detect, math_solver


def _rows(text):
    g = math_detect.detect(text)
    assert g, text
    return {r["label"]: r["text"] for r in math_solver.solve(g[0].op, g[0].entry).rows}


def _number(text):
    text = text.split("≈")[-1].strip().replace(",", ".")
    a, _, b = text.partition("/")
    return float(a) / float(b or 1)


@pytest.mark.parametrize("text, value", [
    ("En una clase hay 12 chicos y 18 chicas. Se eligen 3 al azar. Probabilidad de que haya al menos un chico", 1 - comb(18, 3) / comb(30, 3)),
    ("En una clase hay 12 chicos y 18 chicas. Se eligen 3 al azar. Probabilidad de que todos sean chicas", comb(18, 3) / comb(30, 3)),
    ("De un grupo de 6 hombres y 5 mujeres se eligen 4 al azar. ¿Probabilidad de que haya 2 hombres y 2 mujeres?", comb(6, 2) * comb(5, 2) / comb(11, 4)),
    ("En una caja hay 5 bombillas buenas y 3 fundidas. Se sacan 2. Probabilidad de que ninguna esté fundida", comb(5, 2) / comb(8, 2)),
    ("Se extraen 5 cartas de una baraja española. Probabilidad de que haya exactamente 2 oros", comb(10, 2) * comb(30, 3) / comb(40, 5)),
    ("Se extraen 5 cartas de una baraja francesa. Probabilidad de que haya al menos un as", 1 - comb(48, 5) / comb(52, 5)),
    ("Al sacar dos cartas de una baraja española, ¿cuál es la probabilidad de que alguna sea oros?", 1 - comb(30, 2) / comb(40, 2)),
    ("Al sacar dos cartas de una baraja, ¿cuál es la probabilidad de que las dos sean oros?", comb(10, 2) / comb(40, 2)),
    ("Se saca una carta de una baraja de 52. Probabilidad de que sea un rey", 4 / 52),
    ("Tres amigos aciertan con probabilidad 0,5, 0,6 y 0,8. Probabilidad de que acierte al menos uno", 1 - .5 * .4 * .2),
    ("Tres amigos aciertan con probabilidad 0,5, 0,6 y 0,8. Probabilidad de que acierte solo uno", .5 * .4 * .2 + .5 * .6 * .2 + .5 * .4 * .8),
    ("Dos tiradores aciertan con probabilidades 0,7 y 0,8. ¿Probabilidad de que no acierte ninguno?", .3 * .2),
    ("Dos tiradores aciertan con probabilidades del 70 % y 80 %. ¿Probabilidad de que acierten los dos?", .7 * .8),
    ("La altura de los alumnos es N(170, 8). Se toma una muestra de 16. Probabilidad de que la media muestral pase de 172", erfc(1 / sqrt(2)) / 2),
    ("¿Qué nota hay que sacar para estar en el 10 % mejor si las notas siguen una N(6, 1,5)?", 6 + 1.5 * 1.2815515655446004),
])
def test_one_number(text, value):
    assert _number(next(iter(_rows(text).values()))) == pytest.approx(value, rel=1e-8)


@pytest.mark.parametrize("text, statistic, decision", [
    ("Se quiere contrastar que la media es 100. Con 36 datos la media es 103 y la desviación 9. ¿Se rechaza al 5 %?", 2, "no se rechaza H₀"),                          # t con 35 g.l.: 2 < 2,0301
    ("Se lanza una moneda 100 veces y salen 60 caras. ¿Está trucada al 5 %?", 2, "se rechaza H₀"),                                                                    # 2 > 1,96
    ("Se lanza un dado 60 veces y salen 18 seises. ¿Está cargado?", 8 / sqrt(60 * 5 / 36), "se rechaza H₀"),
    ("Un fabricante dice que la media de sus bombillas es 1000 horas. En una muestra de 25 la media es 980 y la desviación típica 50. ¿Se puede afirmar que la media es menor con un nivel de significación del 1 %?", -2, "no se rechaza H₀"),
])
def test_a_test(text, statistic, decision):
    rows = _rows(text)
    assert _number(rows["Estadístico"]) == pytest.approx(statistic, rel=1e-8) and rows["Decisión"] == decision


def test_x_and_its_probabilities():
    rows = _rows("Calcula la varianza de X si P(X=0)=0,2, P(X=1)=0,5, P(X=2)=0,3")
    assert _number(rows["E[X]"]) == pytest.approx(1.1) and _number(rows["Var X"]) == pytest.approx(0.49)
    assert _rows("Función de distribución de f(x) = 2x en [0,1]")["F"] == "0 en [−∞, 0]; x^2 en [0, 1]; 1 en [1, +∞]"
    assert _number(_rows("Aproxima por una normal la probabilidad de sacar entre 45 y 55 caras en 100 tiradas")["Exacta, en decimales"]) == pytest.approx(sum(comb(100, k) for k in range(45, 56)) / 2**100)
    assert _number(_rows("Tabla de contingencia [[20,30],[25,25]]: ¿son independientes?")["Estadístico"]) == pytest.approx(100 / 99, rel=1e-8)


@pytest.mark.parametrize("text", [
    "En una clase hay 12 chicos y 18 chicas. Se eligen 3 al azar. Probabilidad de que el primero sea chico y el tercero chica",
    "En una clase hay 12 chicos y 18 chicas, 5 con gafas. Se eligen 3 al azar. Probabilidad de que haya al menos un chico",
    "Tres amigos aciertan con probabilidad 0,5 y 0,6. Probabilidad de que acierte al menos uno",
    "Tres amigos aciertan con probabilidad 0,5, 0,6 y 0,8. Si ha acertado alguno, probabilidad de que sea el primero",
    "La media es 100 y la desviación 15. Se toma una muestra de 36 con media 103 y otra de 40 con media 99. ¿Se rechaza?",
])
def test_what_is_not_the_same_question_is_left(text):
    assert not math_detect.detect(text)
