# SPDX-License-Identifier: MIT
"""Preguntas de una línea y dos lecturas que daban mal. Lo esperado, hecho a mano."""

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application.physics_asked_unit import asked_unit
from academic_core.application.physics_phrases import by_topic
from academic_core.domain.circuits.physics.unidades import convertir

C = 299792458.0


@pytest.mark.parametrize("text, topic, value", [
    ("Dos coches chocan y quedan unidos: 1000 kg a 20 m/s y 1500 kg en reposo. ¿Velocidad final?", "choque_pegados", 8),              # daba 20: tomaba la velocidad para los dos
    ("Dos coches de 1000 kg a 20 m/s chocan de frente y quedan pegados. ¿Qué velocidad final tienen?", "choque_pegados", 0),
    ("Una caja de 20 kg se arrastra con 100 N sobre un suelo con μ = 0,3. ¿Qué aceleración tiene?", "rozamiento", 5 - 0.3 * 9.8),       # daba 5: no contaba el rozamiento
    ("Un coche a 90 km/h frena en 50 m. ¿Qué aceleración tiene?", "mrua", -6.25), ("Un gas ocupa 3 L a 27 °C. ¿Qué volumen tendrá a 127 °C?", "gas_misma_presion", 0.003 * 400.15 / 300.15),
    ("¿Qué fuerza se ejercen dos cargas de 1 μC separadas 10 cm?", "coulomb", 8.9875517923e9 * 1e-12 / 0.01), ("Dos resistencias de 4 Ω y 6 Ω en paralelo. ¿Cuál es la equivalente?", "dos_resistencias_paralelo", 2.4),
    ("El periodo de semidesintegración del C-14 es 5730 años. ¿Qué queda tras 10000 años?", "radiactividad", 0.5 ** (10000 / 5730)),
    ("Un transformador tiene 1000 espiras en el primario y 50 en el secundario. Si entran 230 V, ¿cuánto sale?", "transformador", 11.5),
    ("Una cuerda de 1 m vibra con 2 vientres a 100 Hz. ¿Velocidad de la onda?", "cuerda_sujeta", 100), ("Un hilo tiene μ = 0,01 kg/m y una tensión de 100 N. ¿A qué velocidad va la onda?", "cuerda_sujeta", 100),
    ("Una bala de 10 g a 400 m/s atraviesa una tabla y sale a 200 m/s. ¿Qué energía pierde?", "atravesar_y_frenar", 600), ("Un hornillo de 1000 W funciona 10 minutos. ¿Qué calor produce?", "calor", 6e5),
    ("Una espira de 100 cm² está perpendicular a un campo de 0,5 T. ¿Qué flujo la atraviesa?", "flujo_magnetico", 0.005), ("Una espira de 100 cm² está en un campo de 0,5 T. ¿Qué flujo la atraviesa?", "flujo_magnetico", 0.005),
    ("¿Qué periodo tiene un planeta a 5,2 UA del Sol?", "orbita", 2 * math.pi * math.sqrt((5.2 * 149597870700) ** 3 / (6.6743e-11 * 1.989e30))),
    ("¿Qué energía equivale a 1 g de materia?", "relatividad", 0.001 * C**2), ("Una nave viaja a 0,8c. Si en la nave pasan 3 años, ¿cuántos pasan en la Tierra?", "relatividad", 5 * 31557600),
    ("Una nave viaja a 0,8c. Si en la Tierra pasan 5 años, ¿cuántos años pasan en la nave?", "relatividad", 3 * 31557600), ("Un barco de 50 toneladas flota. ¿Qué volumen de agua desaloja?", "densidad", 50),
    ("Un ciclista va a 10 m/s y otro sale 5 s después a 15 m/s. ¿Cuándo lo alcanza?", "alcanzar_al_que_salio_antes", 10),
    ("Un coche sale a 72 km/h y otro sale 10 minutos después a 90 km/h. ¿A qué distancia lo alcanza?", "alcanzar_al_que_salio_antes", 60000),
])
def test_short_questions(text, topic, value):
    r = by_topic(text)
    assert r and r.case == topic, text
    assert P.solve(r.op, r.entry, r.case).kpis[0].value == pytest.approx(value, rel=2e-4, abs=1e-9)


def test_years_and_astronomical_units():
    """«UA» se tomaba por microamperio, y los años no se podían pedir."""
    assert convertir(1.0, "UA", "m") == pytest.approx(149597870700)
    assert convertir(1.0, "UA", "A") is None and convertir(1.0, "uA", "A") == pytest.approx(1e-6)
    assert convertir(31557600.0, "s", "años") == pytest.approx(1)
    assert asked_unit("Una nave viaja a 0,8c. Si en la nave pasan 3 años, ¿cuántos pasan en la Tierra?") == "años"
    assert asked_unit("Si en la nave pasan 3 años y 2 días, ¿cuántos pasan en la Tierra?") == ""


@pytest.mark.parametrize("text", ["Un barco de 50 toneladas flota. ¿Cuánta carga admite antes de hundirse?", "Una espira de 100 cm² gira en un campo de 0,5 T. ¿Cómo varía el flujo?"])
def test_these_ask_something_else(text):
    assert by_topic(text) is None
