# SPDX-License-Identifier: MIT
"""Problemas cortos que no se leían, con el resultado hecho a mano (g = 9,8 m/s²)."""

import math

import pytest

from academic_core.application import physics_desk, physics_detect

G = 9.8


def solve(text: str) -> tuple[physics_detect.Reading, dict[str, float]]:
    found = physics_detect.detect(text)
    assert found, text
    r = found[0]
    assert not r.missing and not r.spare, (r.missing, r.spare)
    asked = str(r.entry["pide"]).split(",")
    return r, {x.key: x.value for x in physics_desk.solve(r.op, r.entry, r.case).rows if x.key in asked}


@pytest.mark.parametrize(("text", "values"), [
    ("¿Qué resistencia equivalente tienen 6 Ω y 3 Ω en paralelo?", [2.0]),
    ("¿Qué resistencia equivalente tienen 6 Ω y 3 Ω en serie?", [9.0]),
    ("Calcula la resistencia equivalente de 6 Ω y 3 Ω en paralelo", [2.0]),
    ("Un transformador de 1000 y 50 espiras se conecta a 230 V. ¿Qué tensión sale?", [11.5]),
    ("¿Cuánto calor hace falta para calentar 2 litros de agua de 20 a 100 grados?", [2 * 4180 * 80]),
    ("Una bicicleta con ruedas de 70 cm de diámetro va a 5 m/s. ¿Cuántas vueltas por minuto dan?", [5 / (math.pi * 0.7)]),
    ("Una rueda de 35 cm de radio va a 5 m/s, ¿a cuántas rpm gira?", [5 / (math.pi * 0.7)]),
    ("Prensa hidráulica con émbolos de 10 cm² y 200 cm²; se aplican 50 N", [1000.0]),
    ("Un disco de 2 kg y 30 cm de radio gira a 120 rpm. ¿Qué energía cinética tiene?", [0.25 * 2 * 0.09 * (4 * math.pi) ** 2]),
    ("¿Qué ángulo de peralte necesita una curva de 100 m de radio a 72 km/h sin rozamiento?", [math.degrees(math.atan(400 / (100 * G)))]),
    ("¿A qué velocidad se puede tomar una curva de 80 m de radio con peralte de 15° sin rozamiento?", [math.sqrt(80 * G * math.tan(math.radians(15)))]),
    ("Un foco de 100 W emite en todas direcciones. ¿Qué intensidad hay a 5 m?", [100 / (100 * math.pi)]),
    ("Un objeto pesa 50 N en el aire y 30 N en el agua. ¿Qué volumen y densidad tiene?", [20 / (1000 * G), 2500.0]),
    ("Una onda y = 0,02 sen(10x - 200t). Halla la longitud de onda, la frecuencia y la velocidad", [2 * math.pi / 10, 100 / math.pi, 20.0]),
])
def test_solved(text, values):
    assert sorted(solve(text)[1].values()) == pytest.approx(sorted(values), rel=1e-6)


def test_the_loose_masses_are_not_the_one_of_the_nucleus():
    """El motor usa sus masas del protón y del neutrón, con más cifras: 7,075 MeV y no los 7,10 de las redondeadas."""
    text = "¿Cuál es la energía de enlace por nucleón del helio-4? Masa del núcleo 4,0015 u, protón 1,0073 u, neutrón 1,0087 u"
    assert next(iter(solve(text)[1].values())) == pytest.approx(7.075, abs=2e-3)


def test_degrees_of_an_angle_are_still_an_angle():
    assert "°C" not in physics_detect.degrees("Un plano inclinado 30 grados que se calienta por el rozamiento")
    assert physics_detect.degrees("agua de 20 a 100 grados para calentar") == "agua de 20 a 100 °C para calentar"


@pytest.mark.parametrize("text", ["¿Qué ángulo de peralte necesita una curva de 100 m de radio a 72 km/h con coeficiente de rozamiento 0,2?"])
def test_banked_curve_with_friction_is_another_problem(text):
    assert not [r for r in physics_detect.detect(text) if r.case == "curva_con_peralte"]
