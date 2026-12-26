# SPDX-License-Identifier: MIT
"""El test de una enfermedad, contado de varias maneras, y otras frases de probabilidad. Lo esperado, a mano con Bayes."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect, math_solver


def _primera(texto):
    g = math_detect.detect(texto)
    assert g, texto
    f = math_solver.solve(g[0].op, g[0].entry).rows[0]
    return f["label"], f["text"]


@pytest.mark.parametrize(("texto", "pide", "sale"), [
    ("El 1% de la población tiene una enfermedad. El test acierta el 99% de los enfermos y da falso positivo en el 5%. ¿Probabilidad de estar enfermo si da positivo?", "P(enfermo | da positivo)", "1/6"),
    ("Una enfermedad afecta al 1% de la población. Un test da positivo en el 99% de los enfermos y en el 5% de los sanos. Si da positivo, ¿cuál es la probabilidad de estar enfermo?", "P(enfermo | da positivo)", "1/6"),
    ("Una enfermedad afecta al 2% de la población. La prueba tiene una sensibilidad del 95% y una especificidad del 90%. ¿Cuál es la probabilidad de que una persona esté sana si da negativo?", "P(sano | da negativo)", "882/883"),
    ("El 5% de los pacientes está infectado. El test da positivo en el 98% de los infectados y negativo en el 97% de los sanos. ¿Cuál es la probabilidad de dar positivo?", "P(da positivo)", "31/400"),
    ("Un 3% de la población tiene el virus. Un test da falso negativo en el 4% de los casos y falso positivo en el 6%. ¿Cuál es la probabilidad de que tenga el virus si ha dado negativo?", "P(enfermo | da negativo)", "6/4565"),
])
def test_bayes_con_un_test(texto, pide, sale):
    assert _primera(texto) == (pide, sale)


@pytest.mark.parametrize("texto", [
    "El 1% de la población tiene una enfermedad. El test acierta el 99% de los enfermos. ¿Probabilidad de estar enfermo si da positivo?",                                  # falta qué hace con los sanos
    "El 1% de la población tiene una enfermedad. El test acierta el 99% de los enfermos y el 98% de los enfermos graves. ¿Probabilidad de estar enfermo si da positivo?",      # dos veces los enfermos
    "El 1% de la población tiene una enfermedad. El test acierta el 99% de los enfermos y falla en el 5%. ¿Probabilidad de estar enfermo si da positivo?",                     # ¿el 5 % de quién?
])
def test_si_no_se_sabe_de_quien_habla_no_se_propone(texto):
    assert not [g for g in math_detect.detect(texto) if g.entry and isinstance(g.entry, dict) and g.entry.get("calculo") == "bayes"]


@pytest.mark.parametrize(("texto", "sale"), [
    ("P(X<=2) con X binomial(10,0.3)", ("P(X<=2)", "478478483/1250000000")), ("P(X=3) siendo X Poisson(2)", ("P(X=3)", "4/3*e^(-2)")),
    ("intervalo de confianza 95% media 50 desviación 10 n 100", ("Intervalo", "48,04003602; 51,95996398")), ("tamaño de muestra para un error de 2 con desviación 10 al 95%", ("Tamaño de la muestra", "97")),
])
def test_frases_de_probabilidad(texto, sale):
    assert _primera(texto) == sale


@pytest.mark.parametrize("text", [
    "Una prueba detecta la enfermedad en el 95 % de los enfermos y da positivo en el 3 % de los sanos. El 1 % está enfermo. Si da positivo, ¿cuál es la probabilidad de estar enfermo?",
    "Un test da negativo en el 97 % de los sanos y positivo en el 95 % de los enfermos. La enfermedad afecta al 1 % de la población. ¿Cuál es la probabilidad de estar enfermo si el test da positivo?",
    "El 1 % de la población tiene una enfermedad. El test da positivo en el 95 % de los enfermos y en el 3 % de los sanos. ¿Cuál es la probabilidad de estar enfermo si da positivo?",
    "Un análisis detecta el virus en el 95 % de los infectados, pero da positivo en el 3 % de los no infectados. Hay un 1 % de infectados. Probabilidad de estar infectado si da positivo",
])
def test_the_ill_can_be_told_first_or_last(text):
    """0,95·0,01 / (0,95·0,01 + 0,03·0,99) = 95/392, se diga en el orden que se diga. Antes el primer porcentaje era siempre el de enfermos."""
    (g, *_others) = math_detect.detect(text)
    assert math_solver.solve(g.op, g.entry).rows[0]["text"] == "95/392"
