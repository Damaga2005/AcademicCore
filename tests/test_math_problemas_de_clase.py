# SPDX-License-Identifier: MIT
"""Problemas cortos de clase. Lo esperado, hecho a mano."""

import pytest

from academic_core.application import math_detect as D
from academic_core.application import math_solver as S


def first(text):
    g = D.detect(text)
    assert g, text
    return S.solve(g[0].op, g[0].entry)


@pytest.mark.parametrize("text, want", [
    ("¿Cuál es el 20% del 50% de 300?", 30), ("Si a un número le quito el 30% queda 140. ¿Qué número es?", 200), ("¿Cuánto es 2 1/2 más 3/4?", 3.25),
    ("El área de un triángulo es 24 y la base mide 8. ¿Cuánto mide la altura?", 6), ("La diagonal de un rectángulo mide 13 y un lado 5. Halla el área", 60),
    ("Un sector circular de radio 6 cm y ángulo 60°. Halla su área", 18.849556), ("Un arco de 45° en una circunferencia de 8 cm de radio. ¿Cuánto mide?", 6.283185),
    ("Halla el volumen de un ortoedro de 3, 4 y 5 cm", 60), ("Una pelota cae desde 10 m y rebota la mitad cada vez. ¿Qué distancia recorre en total?", 30),
    ("Una pelota se deja caer desde 2 m y en cada bote sube el 80%. ¿Qué distancia recorre en total?", 18), ("¿Cuál es el menor número que dividido entre 4, 5 y 6 da resto 1?", 61),
    ("Tengo 24 caramelos y 36 chicles. ¿Cuántas bolsas iguales puedo hacer como máximo?", 12),
])
def test_numbers(text, want):
    from sympy import N, sympify

    r = first(text)
    said = r.rows[0]["text"].replace("x = ", "").replace("π", "pi").replace("·", "*").replace("√", "sqrt").split("≈")[0]
    assert float(N(sympify(said))) == pytest.approx(want, rel=1e-6)


@pytest.mark.parametrize("text, piece", [
    ("Ordena de menor a mayor 1/2, 2/3, 3/5", "1/2 < 3/5 < 2/3"),                       # los tomaba por funciones que crecen igual: «1/2 ~ 2/3 ~ 3/5»
    ("Ordena de menor a mayor 0,5; 2/3; 0,6", "1/2 < 3/5 < 2/3"), ("En una progresión aritmética a1 = 3 y d = 4. Halla a20", "79"),        # daba el término general y no el que se pide
    ("¿En qué cifra acaba 7^2023?", "≡ 3 (mod 10)"), ("Resto de 7^2023 entre 10", "≡ 3 (mod 10)"), ("Resto de dividir 2^100 entre 7", "≡ 2 (mod 7)"),
    ("Tres autobuses salen cada 12, 15 y 20 minutos. Si salen juntos a las 8:00, ¿a qué hora vuelven a coincidir?", "9 h"), ("Con 100 m de valla quiero cercar el mayor rectángulo posible. ¿Qué medidas?", "(25, 625)"),
    ("Un cohete sigue h(t) = 40t - 5t^2. ¿Cuál es la altura máxima?", "(4, 80)"), ("¿Para qué valor de a es continua f(x) = x+1 si x<2, ax si x>=2?", "a = 3/2"),
    ("Estudia la continuidad de f(x) = x+1 si x<2, a*x si x>=2 según a", "a = 3/2"), ("Halla la probabilidad de que salga cara al menos una vez en 5 lanzamientos", "31/32"),
])
def test_said(text, piece):
    r = first(text)
    assert piece in " | ".join(x["text"] for x in r.rows), text


@pytest.mark.parametrize("text", [
    "Con 100 m de valla quiero cercar el mayor rectángulo posible junto a un río. ¿Qué medidas?",        # el río no lleva valla: es otro problema
    "Una enfermedad afecta al 1% y la prueba acierta el 95%. Si da positivo, ¿qué probabilidad hay de estar enfermo?",        # no dice los falsos positivos
    "La diagonal de un rectángulo mide 5 y un lado 13. Halla el área", "¿Cuál es el menor número que dividido entre 4, 5 y 6 da resto 5?",
])
def test_left_unread(text):
    assert not D.detect(text)


def test_growth_still_orders_functions():
    g = D.detect("Ordena de menor a mayor crecimiento n^2, n·log n, 2^n")
    assert g and g[0].entry.get("calculo") == "complejidad"
