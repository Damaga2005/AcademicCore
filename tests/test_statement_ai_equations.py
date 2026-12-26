# SPDX-License-Identifier: MIT
"""Lo que escribe el modelo al plantear una ecuación se comprueba antes de resolverla. El modelo es falso: aquí no se mide si acierta (véase docs/ux/LECTURA_CON_IA.md)."""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.application import statement_ai_equations as Q

AGES = "Las edades de Ana y Juan suman 30 y Ana tiene 4 más que Juan. ¿Cuántos años tiene Ana?"
NEXT = "El producto de un número positivo por el siguiente es 132. ¿Cuál es el número?"
WHEELS = "En el parking hay 20 vehículos entre coches y motos y se cuentan 64 ruedas. ¿Cuántas motos hay?"


class Fake:
    def __init__(self, one="", two=()):
        self.one, self.two, self.asked = one, list(two), []

    def __call__(self, system, message, schema):
        self.asked.append(schema)
        return {"x_es": "años de Ana", "ecuacion": self.one} if "ecuacion" in schema["properties"] else {"x_es": "años de Ana", "y_es": "años de Juan", "ecuaciones": self.two}


@pytest.mark.parametrize("equations, text, value", [
    (["x + (x - 4) = 30"], AGES, 17),
    (["x + y = 30", "x = y + 4"], AGES, 17),
    (["x(x + 1) = 132"], NEXT, 11),                         # la otra solución, −12, no vale
    (["x*y = 132", "y = x + 1"], NEXT, 11),
    (["x**2 - x = 72"], "El cuadrado de un número positivo menos ese número es 72. ¿Cuál es?", 9),
    (["4x + 2(20 - x) = 64"], WHEELS, 12),
    (["x*0.85 = 170"], "Una bici rebajada un 15 % cuesta 170 euros. ¿Cuánto costaba antes?", 200),
    (["2x - (20 - x) = 25"], "En un examen de 20 preguntas dan 2 puntos por acierto y quitan 1 por fallo. Contesté todas y saqué 25. ¿Cuántas acerté?", 15),
    (["x - 3/5*x = 80"], "Marta ha leído 3/5 de un libro y le faltan 80 páginas. ¿Cuántas páginas tiene el libro?", 200),
    (["1.5x + 2.25 = 9.75"], "Compré unos pasteles a 1,50 euros y una botella de 2,25 euros, y pagué 9,75 euros. ¿Cuántos pasteles compré?", 5),
])
def test_the_engine_solves_what_was_set_up(equations, text, value):
    assert Q.checked(equations, "x", "lo que sea", text).value == value


@pytest.mark.parametrize("equations", [
    [], [""], ["x + 4"], ["x + (x - 4) = 31"],              # un número que no está
    ["x + x = 30"],                                         # deja un dato sin usar
    ["x = 30/2 + 4/2"],                                     # ya resuelta: la cuenta sería suya
    ["x + y = 30"], ["x + y = 30", "x + y = 4"], ["y + 4 = 30"],
    ["x + (x + 4) = 30 = x"], ["x**4 = 30"], ["2**x + 4 = 30"], ["abs(x - 4) = 30"], ["__import__('os') = x"],
])
def test_what_does_not_hold_is_refused(equations):
    assert Q.checked(equations, "x", "", AGES) is None


def test_a_number_taken_for_granted_is_told():
    assert Q.checked(["4x + 2(20 - x) = 64"], "x", "los coches", WHEELS).why == "x es «los coches»; el 4 no está en el enunciado"


def test_numbers_as_written_in_spanish():
    assert Q.numbers("9.000 €, 1,50 €, 1.234,5 y 0.25") == [9000, Fraction(3, 2), Fraction(2469, 2), Fraction(1, 4)]


def test_both_ways_have_to_agree():
    assert Q.agreed(Fake("x + (x - 4) = 30", ["x + y = 30", "x = y + 4"]), AGES).value == 17
    assert Q.agreed(Fake("x + (x + 4) = 30", ["x + y = 30", "x = y + 4"]), AGES) is None     # una de las dos es la edad de Juan
    assert Q.agreed(Fake("x + (x - 4) = 30", []), AGES) is None
    lost = Fake("")
    assert Q.agreed(lost, AGES) is None and len(lost.asked) == 1


def test_as_a_second_opinion():
    mine = ("resolver", {"ecuaciones": "x + y = 30; x = y + 4"})
    wrong = ("resolver", {"ecuaciones": "x + y = 30; x = y + 8"})
    good = Fake("x + (x - 4) = 30", ["x + y = 30", "x = y + 4"])
    assert Q.second(good, AGES, *mine)[0] == "same" and len(good.asked) == 1
    state, got = Q.second(good, AGES, *wrong)
    assert state == "other" and got.value == 17
    assert Q.second(Fake("x + (x - 4) = 30"), AGES, *wrong)[0] == "none"


@pytest.mark.parametrize("text, worth", [(AGES, True), (NEXT, True), ("derivada de x^2", False), ("¿Cuánto vale la integral ∫ x dx entre 0 y 1?", False), ("Ana tiene más años que Juan, ¿cuántos?", False)])
def test_only_told_problems_are_asked(text, worth):
    assert Q.worth(text) is worth
