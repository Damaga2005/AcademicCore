# SPDX-License-Identifier: MIT
"""Notas, repartos, precios que suben y bajan, cortes de rectas, desigualdades y razones trigonométricas contadas con palabras. Resultados a mano."""

import pytest

from academic_core.application import math_detect, math_solver


def answer(text: str) -> list[str]:
    g = math_detect.detect(text)[0]
    s = math_solver.solve(g.op, g.entry)
    return [r["text"].replace("\u202f", "") for r in s.rows]


@pytest.mark.parametrize("text, expected", [
    ("He sacado un 6, un 7 y un 9. ¿Qué media tengo?", "22/3"),
    ("Si el examen vale el 70 % y el trabajo el 30 %, y tengo un 5 y un 9, ¿qué nota me queda?", "31/5"),
    ("Si el examen cuenta un 60 %, las prácticas un 30 % y la asistencia un 10 %, y tengo un 4, un 7 y un 10, ¿qué nota me queda?", "11/2"),
    ("¿Qué nota necesito en el final si vale el 60 % y tengo un 4 en el parcial para aprobar con un 5?", "17/3"),
    ("Un coche hace 100 km en 1 h y luego 50 km en 1 h. ¿Velocidad media?", "75"),
    ("Un coche hace 60 km en 30 min y luego 60 km en 1 h. ¿Qué velocidad media lleva?", "80"),       # no (120 + 60)/2
    ("Subo el precio un 10 % y luego lo bajo un 10 %. ¿Cómo queda?", "variación total -1 %"),
    ("Un padre reparte 100 caramelos entre 3 hijos y sobra 1. ¿Cuántos toca a cada uno?", "33"),
    ("Un rectángulo tiene 24 m de perímetro y mide el doble de largo que de ancho. ¿Qué área tiene?", "32"),
    ("¿Cuánto es 3/4 más 2/5?", "23/20"), ("¿Cuánto es 2 más 3 por 4?", "14"), ("¿Cuánto es 3/4 entre 2/5?", "15/8"),
    ("¿Cuál es la probabilidad de sacar dos ases seguidos de una baraja de 40?", "1/130"),
    ("El seno de un ángulo agudo es 0,6. ¿Cuánto vale el coseno?", "4/5"),
    ("La tangente de un ángulo del tercer cuadrante es 3/4. Halla el coseno", "-4/5"),
    ("El coseno de un ángulo obtuso es -0,6. ¿Cuánto vale la tangente?", "-4/3"),
    ("¿Para qué valores de x es x² - 5x + 6 < 0?", "(2, 3)"),
    ("¿Para qué valores de x es x² - 4 ≥ 0?", "(−∞, -2] ∪ [2, +∞)"),
])
def test_one_answer(text, expected):
    assert answer(text)[0] == expected


@pytest.mark.parametrize("text, expected", [
    ("Tres amigos se reparten 120 € en proporción a 2, 3 y 5. ¿Cuánto le toca a cada uno?", ["24", "36", "60"]),
    ("¿En qué punto se cortan y = 2x + 1 y y = -x + 4?", ["x = 1", "y = 3"]),
    ("Un rectángulo tiene un perímetro de 36 cm y es el doble de largo que de ancho. ¿Cuánto miden sus lados?", ["x = 12", "y = 6"]),
])
def test_several(text, expected):
    assert answer(text)[:len(expected)] == expected


def test_the_next_one():
    assert "37" in answer("¿Cuál es el siguiente número: 2, 5, 10, 17, 26?")


@pytest.mark.parametrize("text", [
    "Si el examen vale el 70 % y el trabajo el 40 %, y tengo un 5 y un 9, ¿qué nota me queda?",      # no suman 100
    "El seno de un ángulo agudo es 1,6. ¿Cuánto vale el coseno?",                                     # no existe
    "El seno de un ángulo del tercer cuadrante es 0,6. ¿Cuánto vale el coseno?",                       # ahí es negativo
    "Dos amigos se reparten 120 € en proporción a 2, 3 y 5. ¿Cuánto le toca a cada uno?",
    "Un padre reparte 100 caramelos entre 3 hijos y sobran 2. ¿Cuántos toca a cada uno?",              # 98 no es múltiplo de 3
])
def test_not_guessed(text):
    assert math_detect.detect(text) == []
