# SPDX-License-Identifier: MIT
"""Dos maneras de decir lo mismo dan la misma lectura."""

from __future__ import annotations

import pytest

from academic_core.application.math_detect import detect


@pytest.mark.parametrize("said, known", [
    ("valor de la derivada de x^2 en 3", "derivada de x^2 en x=3"),
    ("¿Cuánto vale la pendiente de la recta tangente a y=x^3 en x=2?", "recta tangente a y=x^3 en x=2"),
    ("polinomio de Taylor de grado 3 de sen(x) en 0", "polinomio de Taylor de sen(x) de grado 3 en 0"),
    ("polinomio de Maclaurin de grado 4 de cos(x)", "polinomio de Taylor de cos(x) de grado 4 en 0"),
    ("regla de L'Hôpital para (e^x-1)/x en 0", "límite de (e^x-1)/x en 0"),
    ("¿para qué valores de k son linealmente dependientes (1,k), (k,4)?", "halla k para que los vectores (1,k) y (k,4) sean linealmente dependientes"),
])
def test_the_same_reading(said, known):
    a, b = detect(said), detect(known)
    assert a and [(g.op, g.entry) for g in a] == [(g.op, g.entry) for g in b]


def test_a_centre_is_not_made_up():
    assert detect("polinomio de Taylor de grado 3 de ln(x)") == []


@pytest.mark.parametrize("broken", [
    "Un grifo llena un depósito en 3 horas y otro en 0, ¿cuánto tardan juntos?",
    "El 1/0% de los pacientes está infectado. El test da positivo en el 98% de los infectados y negativo en el 97% de los sanos. ¿Cuál es la probabilidad de dar positivo?",
    "Bayes: P(E)=0.01/0, P(+|E)=0.00, P(+|no E)=0.05",
    "sacar 2² oros de una baraja de 40",
    "integral de línea de (y,x) por y=x^2 de (0,{0) a (1,2)",
])
def test_a_datum_that_is_not_a_number_is_not_an_error(broken):
    assert detect(broken) == []
