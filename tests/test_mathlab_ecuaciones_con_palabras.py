# SPDX-License-Identifier: MIT
"""Problemas de ecuaciones contados: números, consecutivos, edades, proporciones y repartos. Cada valor, comprobado a mano sobre el enunciado."""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab.elemental import reparto
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def texts(text: str) -> list[str]:
    g = math_detect.detect(text)
    assert g, f"no se ha entendido «{text}»"
    s = math_solver.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok", (text, s.seal)
    return [r["text"] for r in s.rows]


@pytest.mark.parametrize("text, rows", [
    ("el triple de un número menos 5 es 16, ¿cuál es el número?", ["x = 7"]), ("un número más su mitad es 15", ["x = 10"]), ("el cuadrado de un número menos 3 es 22", ["x = -5", "x = 5"]),
    ("el doble de un número es igual a ese número más 7", ["x = 7"]), ("tres números consecutivos suman 48", ["x = 15"]), ("tres números pares consecutivos suman 48", ["x = 14"]),
    ("el producto de dos números consecutivos es 56", ["x = -8", "x = 7"]), ("el producto de dos números naturales consecutivos es 56", ["x = 7"]), ("la suma de dos números consecutivos es 15", ["x = 7"]),
    ("un padre tiene 40 años y su hijo 10. ¿Dentro de cuántos años la edad del padre será el doble de la del hijo?", ["x = 20"]),
    ("Ana tiene 40 años y Luis 10. ¿Hace cuántos años la edad de Ana era 7 veces la de Luis?", ["x = 5"]), ("la edad de Ana es el doble que la de Luis y juntos suman 36", ["x = 24", "y = 12"]),
    ("si 3 kg cuestan 12 euros, cuánto cuestan 5 kg", ["x = 20"]), ("6 obreros tardan 10 días, cuánto tardan 15 obreros", ["x = 4"]), ("un coche va a 90 km/h, cuánto tarda en recorrer 225 km", ["5/2"]),
    ("un tren va a 90 km/h, cuánto recorre en 2 horas", ["180"]), ("reparte 1000 en partes proporcionales a 2, 3 y 5", ["200", "300", "500"]), ("reparte 310 en partes inversamente proporcionales a 2, 3 y 5", ["150", "100", "60"]),
    ("resto de dividir 7^100 entre 13", [f"7^100 ≡ {pow(7, 100, 13)} (mod 13)"]), ("interpola el polinomio que pasa por (0,1), (1,3) y (2,7)", ["P(x) = x^2 + x + 1"]), ("aumenta 120 un 15%", ["138"]),
    ("rebaja 80 un 25%", ["60"]), ("área lateral de un cono de radio 3 y altura 4", ["15·π"]), ("altura de un triángulo equilátero de lado 6", ["3·√3"]), ("cuántas claves de 4 cifras hay", ["10000"])])
def test_told_problems(text, rows):
    assert texts(text) == rows


@pytest.mark.parametrize("text", [
    "el doble de un número feo más 3 es 11", "un padre tiene 40 años y su hijo 10. ¿Dentro de cuántos años la edad del abuelo será el doble de la del hijo?", "si 3 kg cuestan 12 euros, cuánto cuestan 5 litros",
    "tres números consecutivos suman 48 y su producto es 5", "6 obreros tardan 10 días en hacer 3 casas, cuánto tardan 15 obreros en hacer 9 casas"])
def test_what_is_not_understood_is_not_guessed(text):
    assert math_detect.detect(text) == []


def test_random_shares_add_up_and_keep_the_proportion():
    rng = random.Random(3)
    for _ in range(100):
        total, parts, inverse = rng.randint(1, 5000), [Fraction(rng.randint(1, 20), rng.randint(1, 5)) for _ in range(rng.randint(2, 6))], rng.random() < 0.5
        out = reparto(str(total), [str(p) for p in parts], inverse, Trace())
        assert sum(out) == total and len({q * p if inverse else q / p for p, q in zip(parts, out, strict=True)}) == 1
    with pytest.raises(AcademicCoreError, match="mayores que 0"):
        reparto(10, [1, 0], False, Trace())
