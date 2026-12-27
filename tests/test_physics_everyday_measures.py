# SPDX-License-Identifier: MIT
"""Problemas corrientes de Física que se contestaban mal o no se entendían. Los valores esperados, a mano con la fórmula de al lado."""

import math

import pytest

from academic_core.application import physics_desk, physics_detect

G = 9.8


def solved(text: str) -> dict[str, float]:
    r = physics_detect.detect(text)[0]
    assert not r.missing, r
    asked = r.entry["pide"].split(",")
    return {row.key: row.value for row in physics_desk.solve(r.op, r.entry, r.case).rows if row.key in asked}


@pytest.mark.parametrize("text, expected", [
    # daba 162,8 m/s: el radio de la órbita tomado por la vuelta entera
    ("La Luna tarda 27,3 días en dar una vuelta a 384000 km. ¿A qué velocidad va?", 2 * math.pi * 3.84e8 / (27.3 * 86400)),
    ("La Tierra tarda 365 días en dar una vuelta alrededor del Sol, a 150 millones de km. ¿A qué velocidad va?", 2 * math.pi * 1.5e11 / (365 * 86400)),
    ("Un atleta da una vuelta a una pista circular de 50 m de radio en 50 s. ¿A qué velocidad corre?", 2 * math.pi),
    ("Un atleta da una vuelta a una pista de 400 m en 50 s. ¿A qué velocidad corre?", 8),
    # daba 0,1 Hz: los 10 s tomados por el periodo
    ("Un cuerpo hace 20 oscilaciones en 10 segundos. ¿Qué frecuencia tiene?", 2),
    ("Un cuerpo hace 20 oscilaciones en 10 segundos. ¿Qué periodo tiene?", 0.5),
    ("Un péndulo hace 20 oscilaciones en 40 segundos. ¿Cuál es su longitud?", G / math.pi ** 2),
    ("Una masa de 500 g unida a un muelle hace 20 oscilaciones en 10 s. ¿Qué constante elástica tiene?", 0.5 * (4 * math.pi) ** 2),
    # la masa supuesta de la Tierra chocaba con el redondeo de los datos
    ("Un satélite da una vuelta a la Tierra a 400 km de altura cada 92 min. ¿A qué velocidad va?", 2 * math.pi * 6.771e6 / 5520),
    ("Un ciclista sube un puerto de 12 km en 3/4 de hora. ¿Qué velocidad media lleva?", 12000 / 2700),
    ("Un corredor hace 42,195 km en 2 h 5 min 30 s. ¿Velocidad media?", 42195 / 7530),
    ("Un ascensor de 500 kg sube 20 m en 15 s. ¿Potencia?", 500 * G * 20 / 15),
    ("Un barco recorre 120 millas náuticas en 8 horas. ¿Cuál es su velocidad?", 120 * 1852 / 28800),
    ("Una nevera de 150 W funciona 8 horas al día. ¿Cuánta energía consume en un mes de 30 días?", 36),
    ("¿Qué presión ejerce una persona de 70 kg sobre dos pies de 200 cm² cada uno?", 70 * G / 0.04),
    ("Una mesa de 40 kg tiene cuatro patas de 5 cm² cada una. ¿Qué presión hace sobre el suelo?", 40 * G / 0.002),
    ("Un cubo de hierro de 10 cm de lado y densidad 7800 kg/m³. ¿Qué masa tiene?", 7.8),
    ("Dos trenes separados 300 km van uno hacia otro a 80 km/h y 120 km/h. ¿Cuánto tardan en encontrarse?", 5400),
    ("Un coche de policía a 120 km/h persigue a otro a 100 km/h que le lleva 500 m. ¿Cuánto tarda en alcanzarlo?", 90),
    ("Una señal de radio tarda 1,28 s en llegar a la Luna. ¿A qué distancia está?", 299792458 * 1.28),
    ("Un disco duro gira a 7200 rpm. ¿Cuánto tarda en dar una vuelta?", 1 / 120),
    ("Un ciclista de 70 kg sube un desnivel de 500 m en 40 min. ¿Qué potencia desarrolla?", 70 * G * 500 / 2400),
    ("Un ciclista de 70 kg sube con su bici de 10 kg un desnivel de 500 m en 40 min. ¿Qué potencia desarrolla?", 80 * G * 500 / 2400),   # las dos masas suben juntas
    ("Una piedra de 2 kg y volumen 0,8 L se sumerge en agua. ¿Qué empuje recibe?", 0.8 * G),
    ("Un globo con 2 m³ de helio. ¿Qué empuje recibe del aire?", 1.2 * G * 2),
    ("Un golfista golpea una bola de 45 g que sale a 70 m/s. Si el contacto dura 0,5 ms, ¿qué fuerza media hizo?", 6300),
    ("Un salto de agua de 80 m con un caudal de 50 m³/s. ¿Qué potencia tiene?", 1000 * 50 * G * 80),
    ("Un microondas de 800 W calienta 250 ml de agua de 20 a 90 °C. ¿Cuánto tarda?", 0.25 * 4180 * 70 / 800),
    ("¿Cuánto pesaría una persona de 70 kg en Marte, donde g = 3,7 m/s²?", 259),
])
def test_solved(text, expected):
    assert list(solved(text).values()) == [pytest.approx(expected, rel=1e-6)]


@pytest.mark.parametrize("text", [
    "Un coche hace 100 km en 1 h y luego 50 km en 1 h. ¿Velocidad media?",                                                # dos tramos: no es este tema
])
def test_not_answered_by_half(text):
    assert not any(r.op == "despeje_de_formulas" for r in physics_detect.detect(text))
