# SPDX-License-Identifier: MIT
"""Cajas, hipotenusa contada, horas de salida y llegada, y unidades que no son del sistema métrico. A mano, con las definiciones exactas de cada unidad."""

import math

import pytest

from academic_core.application import math_detect, math_solver


def value(text: str) -> float:
    g = math_detect.detect(text)[0]
    s = math_solver.solve(g.op, g.entry)
    said = (s.approx or s.rows[0]["text"]).replace("\u202f", "").replace(" ", "").replace(",", ".")
    return float(said)


@pytest.mark.parametrize("text, expected", [
    ("Una caja de 20 cm x 30 cm x 40 cm. ¿Qué volumen tiene?", 24000),
    ("¿Cuántos litros caben en un depósito de 2 m x 1 m x 50 cm?", 1000),
    ("Una caja mide 3 x 4 x 12 cm. ¿Cuál es su diagonal?", 13),
    ("Halla la superficie de una caja de 2 m x 3 m x 4 m", 52),
    ("La hipotenusa de un triángulo de catetos 3 cm y 4 cm", 5),
    ("Los catetos de un triángulo rectángulo miden 5 cm y 12 cm. ¿Cuánto mide la hipotenusa?", 13),
    ("Un tren sale a las 10:30 h a 90 km/h y llega a las 12:00 h. ¿Qué distancia recorre?", 135),
    ("Un autobús sale a las 9:15 y llega a las 11:45 tras recorrer 200 km. ¿Qué velocidad media lleva?", 80),
    ("Pasa 5 millas a km", 8.04672), ("¿Cuántas pulgadas son 10 cm?", 10 / 2.54), ("Pasa 3 kg a libras", 3 / 0.45359237), ("Pasa 2 nudos a km/h", 3.704),
    ("Convierte 3 atm a pascales", 303975), ("Convierte 750 mmHg a atm", 750 / 760), ("Convierte 1 kWh a julios", 3.6e6), ("Convierte 60 CV a kW", 44.129925),
    ("Convierte 25 °C a kelvin", 298.15), ("Pasa 300 K a °C", 26.85), ("¿Cuánto son 20 °C en Fahrenheit?", 68), ("¿Cuántos segundos hay en un día?", 86400),
])
def test_solved(text, expected):
    assert math.isclose(value(text), expected, rel_tol=1e-8)


@pytest.mark.parametrize("text", [
    "Un tren sale a las 23:00 y llega a las 1:00 a 90 km/h. ¿Qué distancia recorre?",      # ¿del día siguiente?
    "Pasa 5 MPa a bar",                                                                    # sin mayúsculas, mega y mili se confunden
    "Pasa 5 kg a metros",
])
def test_not_guessed(text):
    assert math_detect.detect(text) == []
