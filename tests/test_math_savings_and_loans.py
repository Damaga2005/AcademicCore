# SPDX-License-Identifier: MIT
"""Ahorros y préstamos en cualquier orden, y varias formas corrientes de pedir algo que ya se sabía hacer. Lo esperado sale de la fórmula escrita aquí."""

from math import log

import pytest

from academic_core.application import math_detect, math_solver


def _first(text):
    g = math_detect.detect(text)
    assert g, text
    s = math_solver.solve(g[0].op, g[0].entry)
    return s, s.rows


@pytest.mark.parametrize("text, value", [
    ("Un capital de 5000 € al 3 % de interés compuesto durante 4 años. ¿Cuánto se obtiene?", 5000 * 1.03**4),
    ("¿Cuánto tendré si invierto 5.000 € durante 4 años a interés compuesto del 3 %?", 5000 * 1.03**4),
    ("Invierto 2000 € a interés simple del 3 % durante 18 meses. ¿Cuánto tendré?", 2000 * (1 + .03 * 1.5)),
    ("Pido un préstamo de 12.000 € al 5 % anual a devolver en 3 años con cuotas mensuales. ¿Cuánto pago al mes?", 12000 * (.05 / 12) / (1 - (1 + .05 / 12)**-36)),
])
def test_money(text, value):
    assert float(_first(text)[1][0]["text"].split("=")[-1].replace(",", ".")) == pytest.approx(value, abs=0.006)


@pytest.mark.parametrize("text, value", [
    ("Una cuenta tiene 1000 € y crece un 5 % cada año. ¿Cuándo se duplica?", log(2) / log(1.05)),
    ("La población de una ciudad crece un 2 % anual. ¿Cuándo se triplicará?", log(3) / log(1.02)),
    ("¿Qué capital hay que poner al 4 % de interés compuesto para tener 6000 € en 5 años?", 6000 / 1.04**5),
    ("¿Qué capital hay que poner al 4 % de interés simple para tener 6000 € en 5 años?", 5000),
    ("¿A qué interés compuesto hay que poner 1000 € para tener 1200 € en 5 años?", 100 * (1.2**.2 - 1)),
    ("Una escalera de 5 m está apoyada en una pared y su base dista 3 m de ella. ¿A qué altura llega?", 4),
])
def test_one_number(text, value):
    s, rows = _first(text)
    shown = float((s.approx or rows[0]["text"]).replace(",", ".").lstrip("≈ "))
    assert shown == pytest.approx(value, rel=1e-6)


@pytest.mark.parametrize("text", [
    "Meto 2000 € al 3 % durante 2 años. ¿Cuánto tendré?",                                          # ¿simple o compuesto?
    "Ahorro 100 € cada mes al 3 % de interés compuesto durante 2 años. ¿Cuánto tendré?",           # son muchos ingresos, no uno
    "Un capital de 1000 € ha producido 300 € de intereses en 5 años. ¿A qué tipo de interés simple estaba?",
    "Un coche vale 20000 € y pierde un 15 % cada año. ¿Cuándo se duplica?",
    "Pido un préstamo de 12000 € al 5 % a 3 años. ¿Cuánto pago?",                                  # ¿al mes, al año, en total?
])
def test_what_is_not_said_is_not_guessed(text):
    assert not math_detect.detect(text)


@pytest.mark.parametrize("text, rows", [
    ("Descompón x^2-4 en factores", ["(x - 2)·(x + 2)"]), ("Descompón en factores x^2-4", ["(x - 2)·(x + 2)"]),
    ("Halla los puntos críticos de f(x,y)=x^3+y^3-3xy", ["(0, 0): punto de silla", "(1, 1): mínimo"]), ("Halla los extremos relativos de f(x, y) = x^2+y^2-2x", ["(1, 0): mínimo"]),
    ("Un rectángulo tiene perímetro 40. ¿Qué dimensiones hacen máxima el área?", ["10", "10", "100"]),
])
def test_said_the_other_way_round(text, rows):
    assert [r["text"] for r in _first(text)[1]] == rows
