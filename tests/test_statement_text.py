# SPDX-License-Identifier: MIT
"""Un enunciado con su «Ejercicio 3.», sus puntos, la pregunta delante o sin «¿?» se contesta igual que sin nada de eso."""

import pytest

from academic_core.application import math_detect, math_solver, physics_desk, physics_detect
from academic_core.application.statement_text import bare_statement

COCHE = "Un coche va a 20 m/s. ¿Qué distancia recorre en 5 s?"


@pytest.mark.parametrize("text, said", [
    ("Ejercicio 3. " + COCHE, COCHE), ("3.- " + COCHE, COCHE), ("Problema 2.1: " + COCHE, COCHE), ("4) " + COCHE, COCHE), (COCHE + " (2,5 puntos)", COCHE), ("[1 punto] " + COCHE, COCHE),
    ("Un coche  va a 20 m/s.\n¿Qué distancia\nrecorre en 5 s?", COCHE), ("Un coche va a 20 m/s. Qué distancia recorre en 5 s", COCHE),
    ("¿Cuánto ocupa a 60 °C? Un globo ocupa 3 litros a 20 °C.", "Un globo ocupa 3 litros a 20 °C. ¿Cuánto ocupa a 60 °C?"),
])
def test_what_is_taken_off(text, said):
    assert bare_statement(text) == said


@pytest.mark.parametrize("text", ["2x + 3 = 5", "3. 5 + 4", "1.5 kg de agua a 20 grados se calientan", "1) Suma 3 y 4. 2) Resta 3 y 4.", "Calcula la masa. Calcula el peso de 3 kg.", "x + y = 3\nx - y = 1",
                                  "Una piedra cae 20 m. ¿Cuánto tarda? Datos: g = 9,8 m/s²."])
def test_what_is_left_as_it_is(text):
    assert bare_statement(text) == text


VARIANTS = [lambda t: "Ejercicio 3. " + t, lambda t: "7.- " + t, lambda t: t + " (1,25 puntos)", lambda t: t.replace(" ", "  "), lambda t: t.replace("¿", "").replace("?", ""), lambda t: t.replace(". ", ".\n"),
            lambda t: " ".join(reversed([p if p[-1] in ".?" else p + "." for p in t.replace("? ", "?|").replace(". ", ".|").split("|")]))]


@pytest.mark.parametrize("text", [
    "La semivida del I-131 es 8 días. ¿Qué porcentaje queda a los 24 días?", "Un globo ocupa 3 litros a 20 °C. ¿Cuánto ocupa a 60 °C?", "Un frigorífico absorbe 300 J del interior con un trabajo de 100 J. ¿Cuál es su eficiencia?",
    "Una persona de 60 kg sube 3 pisos de 3 m en 20 s. ¿Qué potencia desarrolla?", "Un gas a 27 °C ocupa 3 L a 1 atm. ¿Qué volumen ocupará a 127 °C y 2 atm?", "El nivel de una sirena a 5 m es de 90 dB. ¿A qué distancia baja a 60 dB?",
    "Dos cargas de 3 nC y −2 nC están en los puntos (0, 0) m y (4, 0) m. Calcula el campo eléctrico en el punto (4, 3) m.",
])
@pytest.mark.parametrize("change", range(len(VARIANTS)))
def test_physics_answers_the_same(text, change):
    def answer(t):
        r = physics_detect.detect(t)[0]
        asked = r.entry["pide"].split(",") if "pide" in r.entry else []
        return r.op, r.case, [(x.name, x.text) for x in physics_desk.solve(r.op, r.entry, r.case).rows if not asked or x.key in asked]
    assert answer(VARIANTS[change](text)) == answer(text)


@pytest.mark.parametrize("text", [
    "El 1 % de la población tiene una enfermedad. El test da positivo en el 95 % de los enfermos y en el 3 % de los sanos. ¿Cuál es la probabilidad de estar enfermo si da positivo?",
    "A = [1,2;2,4]. ¿A es singular?", "Un producto cuesta 100 € sin IVA. ¿Cuánto cuesta con un IVA del 21 %?",
])
@pytest.mark.parametrize("change", range(len(VARIANTS) - 1))
def test_maths_answers_the_same(text, change):
    def answer(t):
        g = math_detect.detect(t)[0]
        return g.op, [(r["label"], r["text"]) for r in math_solver.solve(g.op, g.entry).rows]
    assert answer(VARIANTS[change](text)) == answer(text)


@pytest.mark.parametrize("text", ["Una muestra radiactiva se reduce de 800 g a 100 g en 15 días. ¿Cuál es su periodo de semidesintegración?", "Una muestra radiactiva se reduce de 0,8 kg a 100 g en 15 días. ¿Cuál es su periodo de semidesintegración?",
                                  "Una muestra radiactiva se reduce de 800 g a 0,1 kg en 15 días. ¿Cuál es su periodo de semidesintegración?", "Una muestra radiactiva se reduce de 800 mg a 0,1 g en 15 días. ¿Cuál es su periodo de semidesintegración?"])
def test_two_masses_of_the_same_sample_in_different_units(text):
    """Se quedaba con los números, 800 y 0,1, sin mirar que una iba en gramos y otra en kilos: salía un día."""
    r = physics_detect.detect(text)[0]
    assert [x.value for x in physics_desk.solve(r.op, r.entry, r.case).rows if x.key in r.entry["pide"].split(",")] == [pytest.approx(5 * 86400)]


@pytest.mark.parametrize("text", ["derivada rara de x^3 en 2", "Un móvil recorre s(t) = t² + 3t metros chunga. ¿Qué velocidad lleva en t = 2?", "RSA con p=61, q=53, e=17, mensaje raro 65",
                                  "¿Qué capital raro hay que poner al 4 % de interés compuesto para tener 6000 € en 5 años?",
                                  "La altura rara en cm de 4 personas es 160, 170, 175, 180 y su peso 55, 65, 70, 80. Halla la recta de regresión de la altura sobre el peso"])
def test_a_word_is_never_a_product_of_letters_nor_ignored(text):
    """«derivada segunda de x^4 en 2» daba 32·e²·a·d²·g·n·s·u: las letras de «segunda», multiplicadas."""
    assert not math_detect.detect(text)
