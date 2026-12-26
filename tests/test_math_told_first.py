# SPDX-License-Identifier: MIT
"""Primero los datos y luego la pregunta. Lo esperado, hecho a mano."""

import pytest

from academic_core.application import math_detect, math_solver


def _rows(text):
    g = math_detect.detect(text)
    assert g, text
    return math_solver.solve(g[0].op, g[0].entry).rows


@pytest.mark.parametrize("text, said", [
    ("Las notas son 5, 6, 7, 7, 9. Calcula media, mediana, moda y desviación típica", ["34/5", "7", "7", "2·√11/5 ≈ 1,326649916"]),
    ("Las temperaturas de la semana fueron 12,5, 13, 14,5 y 12 grados. ¿Cuál es la media?", ["13"]),
    ("Las notas son 5, 6, 7. Calcula la varianza", ["2/3"]),
    ("Tengo 3 pantalones y 5 camisas. ¿De cuántas maneras me puedo vestir?", ["15"]),
    ("Un menú tiene 3 primeros, 4 segundos y 2 postres. ¿Cuántos menús distintos se pueden hacer?", ["24"]),
    ("La media de 5 números es 12. Si quito uno, la media es 10. ¿Qué número he quitado?", ["20"]),                 # 60 − 40
    ("La media de 4 notas es 6. Si añado otra, la media pasa a ser 6,5. ¿Qué nota he añadido?", ["17/2"]),          # 32,5 − 24
    ("¿Qué número sumado a su quinta parte da 36?", ["x = 30"]),
    ("Un padre tiene 40 años y su hijo 10. ¿Cuándo tendrá el padre el triple que el hijo?", ["x = 5"]),             # 45 y 15
    ("Un depósito tiene 200 litros y se vacía a 5 litros por minuto. ¿Cuánto tarda en vaciarse?", ["40"]),
    ("Suma de los 20 primeros múltiplos de 3", ["630"]),
    ("Una bacteria se divide cada 20 minutos. Si hay 100, ¿cuántas habrá en 3 horas?", ["51200"]),                  # 100·2⁹
    ("Pasa a forma polar 1+i", ["√2·(cos(1/4·π) + i·sen(1/4·π))"]),
    ("Dado f(x)=x^2-4x+3, halla el vértice y los cortes con los ejes", ["eje Y en (0, 3); eje X en (1, 0); eje X en (3, 0)", "mínimo relativo en (2, -1)"]),
    ("Dada la función f(x)=x^3-3x, calcula los máximos y los puntos de inflexión", ["máximo relativo en (-1, 2); mínimo relativo en (1, -2)", "inflexión en (0, 0)"]),
])
def test_told_first(text, said):
    assert [r["text"] for r in _rows(text)][:len(said)] == said


@pytest.mark.parametrize("text", [
    "Las notas son 5, 6, 7 con pesos 2, 3, 5. Calcula la media", "Tengo 3 pantalones y 5 camisas. ¿De cuántas maneras las puedo colocar en fila?",
    "La media de 5 números es 12. Si quito dos, la media es 10. ¿Cuáles he quitado?", "Un padre tiene 40 años y su hijo 10. ¿Cuándo tendrá la madre el triple que el hijo?",
    "Un depósito tiene 200 litros y se vacía a 5 kg por minuto. ¿Cuánto tarda en vaciarse?",
])
def test_other_questions_are_left(text):
    assert not math_detect.detect(text)


@pytest.mark.parametrize("text, data", [
    ("media de 12,5; 13; 14,5; 12", [12.5, 13, 14.5, 12]), ("media de 12,5, 13, 14,5 y 12", [12.5, 13, 14.5, 12]), ("mediana de 12,5, 13 y 14,5", [12.5, 13, 14.5]), ("cuartiles de 1,5; 2,5; 3; 4", [1.5, 2.5, 3, 4]),
    ("Calcula la media de los números 7,5; 8 y 9,25", [7.5, 8, 9.25]), ("desviación típica de 1,5 y 2,5 y 3", [1.5, 2.5, 3]), ("media de 5,6,7", [5, 6, 7]), ("media de 5, 6, 7", [5, 6, 7]),
])
def test_the_comma_of_the_decimals_is_not_another_number(text, data):
    """«media de 12,5; 13; 14,5; 12» se hacía con 12, 5, 13, 14, 5 y 12: salía 10,17 en vez de 13."""
    assert [float(v) for v in math_detect.detect(text)[0].entry["datos"]] == data


@pytest.mark.parametrize("comma, point", [
    ("P(X<=3) con X ~ B(10, 0,3)", "P(X<=3) con X ~ B(10, 0.3)"), ("P(X<=3) con X ~ B(10; 0,3)", "P(X<=3) con X ~ B(10, 0.3)"),
    ("X toma los valores 1, 2, 3 con probabilidades 0,2, k, 0,3. Calcula P(X>=2)", "X toma los valores 1, 2, 3 con probabilidades 0.2, k, 0.3. Calcula P(X>=2)"),
    ("Esperanza de una variable con P(1)=0,2, P(2)=0,5, P(3)=0,3", "Esperanza de una variable con P(1)=0.2, P(2)=0.5, P(3)=0.3"),
    ("cadena de Markov con matriz [[0,9, 0,1],[0,5, 0,5]] distribución estacionaria", "cadena de Markov con matriz [[0.9, 0.1],[0.5, 0.5]] distribución estacionaria"),
    ("entropía de 0,5; 0,25; 0,25", "entropía de 0.5, 0.25, 0.25"),
])
def test_probabilities_with_a_comma(comma, point):
    assert _rows(comma) == _rows(point)
