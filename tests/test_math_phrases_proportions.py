# SPDX-License-Identifier: MIT
"""Recetas, mapas, sombras, depósitos a medias y sucesos que se repiten. Resultados a mano."""

import math

import pytest

from academic_core.application import math_detect, math_solver


def rows(text: str) -> list[str]:
    g = math_detect.detect(text)[0]
    return [r["text"].replace("\u202f", "") for r in math_solver.solve(g.op, g.entry).rows]


@pytest.mark.parametrize("text, expected", [
    ("Una receta para 4 personas lleva 300 g de harina. ¿Cuánta harina para 6?", "450"),
    ("Un mapa a escala 1:50000. ¿Cuántos km son 4 cm?", "2"),
    ("Un árbol da una sombra de 6 m y un palo de 1 m da una sombra de 1,5 m. ¿Cuánto mide el árbol?", "4"),
    ("Un depósito está lleno hasta 2/3 y caben 90 litros. ¿Cuántos litros tiene?", "60"),
    ("Un depósito está lleno hasta 2/3 y caben 90 litros. ¿Cuántos litros faltan para llenarlo?", "30"),
    ("Un tren tarda 3 horas a 80 km/h. ¿Cuánto tardaría a 120 km/h?", "2"),
    ("¿Cuántos apretones de manos hay si 8 personas se saludan entre sí?", "28"),
    ("La media de 5 números es 8. Si cuatro son 6, 7, 9 y 10, ¿cuál es el quinto?", "8"),
    ("Una cantidad se reduce a la mitad cada 5 años. ¿Cuánto queda de 80 g a los 20 años?", "5"),
    ("La probabilidad de lluvia es 0,3 cada día. ¿Cuál es la probabilidad de que llueva al menos un día de tres?", "657/1000"),
    ("La probabilidad de lluvia es del 30 % cada día. ¿Cuál es la probabilidad de que llueva los tres días?", "27/1000"),
    ("Un tercio de un número más su mitad es 25. ¿Qué número es?", "x = 30"),
    ("Un triángulo de lados 3, 4 y 5. Halla su perímetro", "12"),
    ("¿Cuál es el dígito de las unidades de 7^2025?", "7^2025 ≡ 7 (mod 10)"),
])
def test_solved(text, expected):
    assert expected in rows(text)


def test_shares_and_areas():
    assert rows("Los ángulos de un triángulo son proporcionales a 1, 2 y 3. ¿Cuánto miden?")[:3] == ["30", "60", "90"]
    assert float(rows("Un triángulo tiene lados 5, 6 y 7. ¿Qué área tiene?")[0].replace(",", ".")) == pytest.approx(6 * math.sqrt(6), rel=1e-5)


@pytest.mark.parametrize("text", [
    "Una receta para 4 personas lleva 300 g de harina. ¿Cuánto azúcar para 6?",                        # no se dice cuánto azúcar
    "Un árbol da una sombra de 6 m y un palo de 1 m da una sombra de 1,5 m. ¿Cuánto mide la torre?",
    "La media de 5 números es 8. Si tres son 6, 7 y 9, ¿cuál es el quinto?",                            # faltan dos
    "Los ángulos de un triángulo son proporcionales a 1 y 2. ¿Cuánto miden?",
    "La probabilidad de lluvia es 3 cada día. ¿Cuál es la probabilidad de que llueva al menos un día de tres?",
])
def test_not_guessed(text):
    assert math_detect.detect(text) == []
