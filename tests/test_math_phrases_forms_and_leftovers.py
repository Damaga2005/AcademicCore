# SPDX-License-Identifier: MIT
"""Frases corrientes que no se leían (o se leían mal), con el resultado hecho a mano."""

import cmath

import pytest

from academic_core.application import math_detect, math_solver


def first(text: str) -> dict[str, str]:
    guesses = math_detect.detect(text)
    assert guesses, text
    return {r["label"]: r["text"] for r in math_solver.solve(guesses[0].op, guesses[0].entry).rows}


@pytest.mark.parametrize(("text", "label", "value"), [
    ("Halla la razón y la suma de 10 términos de 3, 6, 12, 24", "Suma de los 10 primeros", "3069"),
    ("Halla la razón y la suma de 10 términos de 3, 6, 12, 24", "Razón", "2"),
    ("Un cilindro de 100 cm³ y 10 cm de altura, ¿qué diámetro tiene?", "Diámetro", "2·√(10/π) ≈ 3,56825"),
    ("Un cono de 12 cm de altura y volumen 100π, ¿cuál es su diámetro?", "Diámetro", "10"),
    ("Una esfera de 36π cm³, ¿qué radio tiene?", "Radio", "3"),
    ("Un cuadrado de 50 m², ¿cuánto mide el lado?", "Lado", "5·√2 ≈ 7,07107"),
    ("¿Cuál es el IVA de un producto de 100 € si es del 21 %?", "Diferencia", "21"),
    ("IVA de 200 € al 10 %", "Diferencia", "20"),
    ("Pasa a forma exponencial 1+i", "", "√2·e^(i·(1/4·π))"),
    ("expresa el número complejo 2 - 2i en forma exponencial", "", "2·√2·e^(i·(-1/4·π))"),
    ("forma exponencial de -1+√3i", "", "2·e^(i·(2/3·π))"),
    ("X sigue una N(6, 1,5). ¿Probabilidad de que la media de 9 valores pase de 7?", "P(X>7)", "1 − Φ(2) ≈ 0,02275013195"),
    ("X sigue una N(6; 1,5). Se toman 9 valores. ¿Probabilidad de que su media sea mayor que 7?", "P(X>7)", "1 − Φ(2) ≈ 0,02275013195"),
    ("Simplifica log(1000) + ln(e^2)", "", "5"),
    ("¿Cuánto es 3/4 de 60 más la mitad de 30?", "", "60"),
    ("¿Cuánto es el doble de 15 menos la tercera parte de 12?", "", "26"),
    ("La hipotenusa mide 13 y un cateto 5. ¿Cuánto mide el otro?", "Otro cateto", "12"),
    ("Los catetos miden 6 cm y 8 cm, ¿cuánto mide la hipotenusa?", "Hipotenusa", "10"),
    ("En una clase de 30 alumnos, 18 son chicas. ¿Qué porcentaje son chicos?", "", "40 %"),
    ("De 30 alumnos 18 son chicas, ¿qué porcentaje son chicas?", "", "60 %"),
    ("Comprueba si 97 es primo", "", "97 es primo"),
    ("¿El número 91 es primo?", "", "91 = 7·13"),
])
def test_read_and_solved(text, label, value):
    assert first(text)[label] == value


def test_the_deviation_of_some_data_is_the_one_of_the_sample():
    text = "Intervalo de confianza al 95 % para la media de 100 datos con media 25 y desviación típica 4"
    sample, known = math_detect.detect(text)[:2]
    assert sample.entry["s"] == known.entry["sigma"] == "4"
    # t₀.₉₇₅ con 99 g.l. = 1,98422 (scipy.stats.t.ppf); z = 1,95996
    assert first(text)["Intervalo"] == "24,20631322; 25,79368678"


@pytest.mark.parametrize("text", ["halla la forma exponencial de f(x) = 3", "la suma de 10 términos de 3, 6, 13, 24"])
def test_not_guessed(text):
    assert not [g for g in math_detect.detect(text) if g.op in ("complejo", "discreta")]


def test_the_imaginary_unit_stays_out_of_the_root():
    """√3i se leía como √(3i), otro número."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as ev
    from academic_core.domain.circuits.mathlab import mvexpr_parser as p
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
    assert pres.text(p.parse(p.normaliza_entrada("-1+√3i"))) == "-1 + sqrt(3)*i"
    assert pres.text(p.parse(p.normaliza_entrada("√3x"))) == "sqrt(3*x)" and ev          # con una letra cualquiera, como siempre


def test_forms_of_a_complex_number_in_the_engine():
    """«exponencial», «modulo» y cualquier palabra desconocida devolvían el número tal cual."""
    def form(z, f):
        return math_solver.solve("complejo", {"z": z, "forma": f}).rows[0]["text"]
    assert form("3+4i", "modulo") == "5" and form("2-2i", "modulo") == "2·√2 ≈ 2,828427125"
    assert form("2-2i", "polar") == "2·√2·(cos(-1/4·π) + i·sen(-1/4·π))"
    assert abs(2 * 2 ** .5 * cmath.exp(-1j * cmath.pi / 4) - (2 - 2j)) < 1e-12
    for z, f in (("0", "polar"), ("1", "rara")):
        with pytest.raises(Exception, match="polar"):
            form(z, f)


@pytest.mark.parametrize(("text", "value"), [
    ("¿A qué interés hay que poner 1000 € para tener 1200 en 5 años?", 100 * (1.2 ** 0.2 - 1)),
    ("¿A qué tipo de interés compuesto hay que poner 1000 € para tener 1200 en 5 años?", 100 * (1.2 ** 0.2 - 1)),
    ("En cuántos años 1000 € al 4 % se convierten en 1200 €", cmath.log(1.2).real / cmath.log(1.04).real),
])
def test_rate_and_time_of_some_savings(text, value):
    guess = math_detect.detect(text)[0]
    done = math_solver.solve(guess.op, guess.entry)
    assert float((done.approx or done.rows[0]["text"]).replace(",", ".")) == pytest.approx(value, rel=1e-8)


@pytest.mark.parametrize("text", ["En una clase de 30 alumnos, 18 son rubios. ¿Qué porcentaje son morenos?", "¿A qué interés hay que poner 1000 € para ganar 200 € en 5 años?"])
def test_not_said(text):
    assert not math_detect.detect(text)
