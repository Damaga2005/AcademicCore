# SPDX-License-Identifier: MIT
"""Probabilidad de las primeras lecciones y problemas de dos incógnitas contados: del enunciado al resultado.

Los valores esperados son cuentas a mano (o contadas aquí con ``itertools``); no son ejercicios con solución oficial.
"""

from __future__ import annotations

import itertools
from fractions import Fraction
from math import comb

import pytest

from academic_core.application import math_detect as D
from academic_core.application import math_solver as M
from academic_core.domain.circuits.mathlab import casos_favorables as K
from academic_core.domain.circuits.mathlab import dos_sucesos
from academic_core.domain.circuits.mathlab.trace import Trace


def _rows(text: str) -> list[tuple[str, str]]:
    g = D.detect(text)
    assert g, text
    return [(r["label"], r["text"]) for r in M.solve(g[0].op, g[0].entry).rows]


def _first(text: str) -> str:
    return _rows(text)[0][1]


def _binomial(n: int, p: Fraction, good) -> str:
    return str(sum(comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1) if good(k)))


@pytest.mark.parametrize(("text", "value"), [
    ("En una clase de 30 alumnos, 12 son chicos. Se elige uno al azar, ¿cuál es la probabilidad de que sea chica?", "3/5"),
    ("En una clase de 30 alumnos hay 12 chicos. Se elige uno al azar. ¿Cuál es la probabilidad de que no sea chico?", "3/5"),
    ("Un grupo de 40 personas, 25 mujeres. Se elige una al azar. ¿Probabilidad de que sea hombre?", "3/8"),
    ("En una bolsa hay 20 caramelos, 8 son de fresa. Se saca uno. ¿Cuál es la probabilidad de que sea de fresa?", "2/5"),
    ("¿Cuál es la probabilidad de que una carta de una baraja española sea rey sabiendo que es figura?", "1/3"),
    ("Se extrae una carta de una baraja española. Sabiendo que es figura, ¿cuál es la probabilidad de que sea rey?", "1/3"),
    ("¿Cuál es la probabilidad de que una carta sea de copas sabiendo que es un as?", "1/4"),
    ("Se extraen 3 cartas de una baraja española. ¿Probabilidad de que las tres sean oros?", str(Fraction(comb(10, 3), comb(40, 3)))),
    ("En una ruleta de 37 números, ¿cuál es la probabilidad de que salga rojo?", "18/37"),
    ("Halla la probabilidad de que salga impar en la ruleta", "18/37"),
    ("¿Cuántas palabras de 4 letras distintas se pueden hacer con las letras de LIBRO?", "120"),
    ("¿Cuántas palabras de 3 letras, pudiendo repetir, se pueden formar con las letras de LIBRO?", "125"),
    ("¿Cuántos anagramas tiene la palabra MATEMATICAS?", "1663200"),       # 11!/(3!·2!·2!): tres A, dos M y dos T
    ("¿Cuántos números de tres cifras distintas se pueden formar con 1, 2, 3, 4, 5?", "60"),
    ("Se lanza un dado 60 veces. ¿Cuántas veces se espera que salga un 6?", "10"),
    ("Se lanza una moneda 100 veces. ¿Cuántas caras se esperan?", "50"),
    ("La probabilidad de que llueva es 0,3. ¿Cuál es la probabilidad de que llueva exactamente 2 de 5 días?", _binomial(5, Fraction(3, 10), lambda k: k == 2)),
    ("La probabilidad de que un tirador acierte es 0,8. ¿Cuál es la probabilidad de que acierte al menos 4 de 5 tiros?", _binomial(5, Fraction(4, 5), lambda k: k >= 4)),
    ("Una caja tiene 10 bombillas, 3 de ellas fundidas. Si cojo 2, ¿cuál es la probabilidad de que las dos funcionen?", str(Fraction(comb(7, 2), comb(10, 2)))),
    ("Una caja contiene 12 huevos y 2 están rotos. Se cogen 3 al azar. ¿Cuál es la probabilidad de que al menos uno esté roto?", str(1 - Fraction(comb(10, 3), comb(12, 3)))),
    ("Una caja tiene 10 bombillas, 3 fundidas. Se cogen 2 al azar. ¿Cuál es la probabilidad de que ninguna esté fundida?", str(Fraction(comb(7, 2), comb(10, 2)))),
    ("¿Cuál es la probabilidad de que una familia con 3 hijos tenga 2 niñas?", "3/8"),
    ("¿Cuál es la probabilidad de que una familia con 4 hijos tenga al menos una niña?", "15/16"),
    ("Un examen tipo test tiene 10 preguntas con 4 opciones. Si contesto al azar, ¿qué probabilidad tengo de acertar 5 o más?", _binomial(10, Fraction(1, 4), lambda k: k >= 5)),
    ("Se lanzan 3 monedas. ¿Cuál es la probabilidad de sacar 2 caras y una cruz?", "3/8"),
    ("P(A)=0,6 y P(B|A)=0,5. Halla P(A∩B)", "3/10"),
    ("Si A y B son independientes, P(A)=0,3 y P(B)=0,4, halla P(A∪B)", "29/50"),
    ("Si A y B son independientes, P(A)=0,3 y P(A∪B)=0,58, halla P(B)", "2/5"),
    ("La media de 5 números es 8. Si añado un 14, ¿cuál es la nueva media?", "9"),
    ("He pagado 45 € por una camisa con un descuento del 25 %. ¿Cuánto costaba?", "60"),
])
def test_the_first_answer_is_the_one_asked(text, value):
    assert _first(text) == value


@pytest.mark.parametrize(("text", "values"), [
    ("Dos números suman 35 y se diferencian en 7. ¿Cuáles son?", {"Uno": "21", "El otro": "14"}),
    ("Dos números suman 40 y uno es el triple del otro. ¿Cuáles son?", {"Uno": "30", "El otro": "10"}),
    ("La edad de un padre es el triple que la de su hijo y entre los dos suman 48 años. ¿Qué edad tiene cada uno?", {"Padre": "36", "Hijo": "12"}),
    ("Un rectángulo tiene 30 cm de perímetro y mide 3 cm más de largo que de ancho. Halla sus dimensiones.", {"Largo": "9", "Ancho": "6"}),
    ("El largo de un rectángulo es el doble que el ancho y su perímetro es 36 cm. Halla sus dimensiones", {"Largo": "12", "Ancho": "6"}),
])
def test_two_unknowns(text, values):
    assert dict(_rows(text)) == values


def test_compound_interest_told():
    assert "1159,27" in _first("Un inversor pone 1000 € al 3 % de interés compuesto anual. ¿Cuánto tendrá en 5 años?")


def test_density_gives_its_distribution_function():
    assert "x^2 en [0, 1]" in _first("Una variable tiene función de densidad f(x)=2x en [0,1]. Halla su función de distribución.")


def test_normal_percentage_above():
    assert _rows("Una variable normal tiene media 100 y desviación típica 15. ¿Qué porcentaje supera 130?")[0][0] == "P(X>130)"


@pytest.mark.parametrize("text", [
    "En una clase de 30 alumnos, 12 son rubios. Se elige uno al azar, ¿cuál es la probabilidad de que sea chica?", "En una clase hay 30 alumnos. 12 son chicos y 5 llevan gafas. ¿Cuál es la probabilidad de que un chico lleve gafas?",
    "¿Cuántas palabras de 3 letras se pueden formar con las letras de CASA?", "¿Cuál es la probabilidad de que salga el 17 en la ruleta dos veces seguidas?", "¿Cuál es la probabilidad de sacar un oro sabiendo que no es figura?",
    "Ingreso 2000 € al 4 % durante 3 años. ¿Cuánto tendré?", "La probabilidad de que llueva es 0,3. ¿Cuál es la probabilidad de que nieve exactamente 2 de 5 días?", "Se lanzan 4 monedas. ¿Cuál es la probabilidad de sacar 2 caras y una cruz?",
    "Dos números suman 35 y uno es par. ¿Cuáles son?"])
def test_what_is_not_said_is_not_made_up(text):
    assert D.detect(text) == []


@pytest.mark.parametrize(("dice", "values"), [(3, [9, 10]), (2, [7, 8]), (2, [6, 8]), (3, [4, 11, 17])])
def test_likelier_sum_against_counting(dice, values):
    out = K.mas_probable(dice, "suma", values, Trace())
    count = {v: sum(sum(t) == v for t in itertools.product(range(1, 7), repeat=dice)) for v in values}
    best = [str(v) for v in values if count[v] == max(count.values())]
    assert out["Más probable"] == ("los dos igual" if len(best) == len(values) else best[0])
    for v in values:
        assert out[f"P({v})"].startswith(str(Fraction(count[v], 6**dice)))


@pytest.mark.parametrize(("thing", "n", "first", "last"), [("monedas", 3, "CCC", "XXX"), ("dados", 2, "(1, 1)", "(6, 6)"), ("dados", 1, "1", "6"), ("monedas", 1, "C", "X")])
def test_sample_space(thing, n, first, last):
    out = K.espacio_muestral(thing, n, Trace())
    assert out["E"].startswith("{" + first) and out["E"].endswith(last + "}") and out["Cuántos resultados"] == str((2 if thing == "monedas" else 6) ** n)


@pytest.mark.parametrize("bad", [("monedas", 7), ("monedas", 0), ("dados", 4), ("ruletas", 1)])
def test_sample_space_limits(bad):
    with pytest.raises(ValueError):
        K.espacio_muestral(*bad, Trace())


def test_a_known_card_that_cannot_be():
    with pytest.raises(ValueError, match="ninguna carta"):
        K.carta(40, ["rey"], "y", Trace(), ["oros", "copas"])


def test_independence_must_fit_the_data():
    with pytest.raises(ValueError, match="no cuadran"):
        dos_sucesos.calcula({"A": "0.3", "B": "0.4", "A∩B": "0.2"}, Trace(), "", True)


def test_two_data_are_enough_only_for_what_comes_out():
    assert dos_sucesos.calcula({"A": "0.6", "B|A": "0.5"}, Trace(), "A∩B")["P(A∩B)"] == "3/10"
    for asked in ("A∪B", "", "B", "independientes"):
        with pytest.raises(ValueError, match="no basta"):
            dos_sucesos.calcula({"A": "0.6", "B|A": "0.5"}, Trace(), asked)
