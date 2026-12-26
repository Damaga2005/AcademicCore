# SPDX-License-Identifier: MIT
"""Física no contesta a una red que no es la suya: antes, una mixta salía como toda en paralelo. Valores a mano."""

import pytest

from academic_core.application import physics_desk, physics_detect
from academic_core.application.physics_networks import is_circuit


def values(text: str) -> list[float]:
    """Todos los números de la primera lectura, si está entera."""
    found = physics_detect.detect(text)
    if not found or found[0].missing or found[0].spare or found[0].back:
        return []
    r = found[0]
    out = []
    for row in physics_desk.solve(r.op, r.entry, r.case).rows:
        out += [row.value] if isinstance(row.value, (int, float)) else [x for x in row.value or () if isinstance(x, (int, float))]
    return out


@pytest.mark.parametrize("text", [
    "Una resistencia de 4 Ω está en serie con el paralelo de 6 Ω y 12 Ω, todo conectado a 24 V. Halla la corriente total.",
    "Se conectan en paralelo una resistencia de 20 Ω y otra de 30 Ω, y en serie con ellas una de 8 Ω. La fuente es de 40 V. ¿Qué corriente total circula?",
    "R1 = 5 Ω en paralelo con R2 = 20 Ω, y este conjunto en serie con R3 = 6 Ω. Se aplica una tensión de 30 V. Halla la tensión en R3.",
    "Una fuente de 24 V alimenta tres resistencias: R1 = 2 Ω en serie con R2 = 12 Ω y R3 = 6 Ω en paralelo. Halla la tensión en R3.",
    "Un divisor de tensión tiene R1 = 1 kΩ y R2 = 2 kΩ y se alimenta con 12 V. ¿Qué tensión hay en R2?",
    "En un circuito en serie hay una pila de 12 V, una resistencia de 200 Ω y un LED de 2 V. ¿Qué corriente pasa?",
])
def test_a_mixed_network_goes_to_circuits(text):
    assert physics_detect.detect(text) == [] and is_circuit(text)


@pytest.mark.parametrize("text", [
    "Una resistencia de 2 Ω en serie con una de 6 Ω y en paralelo con otra de 3 Ω, a 12 V. ¿Intensidad total?",
    "Tres resistencias de 10 Ω y 20 Ω en serie conectadas a 12 V. ¿Corriente?",
    "Dos resistencias R1 = 10 Ω y R2 = 20 Ω en serie. La tensión en R2 es de 5 V. ¿Qué corriente circula?",
    "Dos resistencias en serie, de 10 Ω y 20 Ω. En la resistencia de 20 Ω hay 5 V. ¿Qué corriente circula?",
    "Dos resistencias de 100 Ω y 220 Ω en paralelo. Por la de 100 Ω circula una corriente de 20 mA. ¿Qué tensión tiene la fuente?",
])
def test_what_is_not_a_simple_network_gets_no_number(text):
    assert values(text) == [] and not is_circuit(text)
    assert not any(r.back for r in physics_detect.detect(text))


def test_naming_a_resistor_again_does_not_add_another():
    got = values("Tres resistencias de 10 Ω, 20 Ω y 30 Ω en serie se conectan a 12 V. ¿Qué corriente pasa y qué potencia consume la de 20 Ω?")
    assert any(v == pytest.approx(0.2) for v in got) and any(v == pytest.approx(60) for v in got) and not any(v == pytest.approx(80) for v in got)


def test_a_discharging_capacitor():
    text = "Un condensador de 470 µF cargado a 10 V se descarga a través de una resistencia de 1 kΩ. ¿Qué tensión tiene a los 0,5 s?"
    assert physics_detect.detect(text)[0].case == "descarrega"
    assert any(v == pytest.approx(10 * 2.718281828459045 ** (-0.5 / 0.47), rel=1e-4) for v in values(text))


@pytest.mark.parametrize("text", ["Dos resistencias de 3 Ω y 6 Ω en paralelo a 12 V. ¿Qué corriente circula?", "Dos resistencias de 4 Ω y 12 Ω se conectan en serie a una pila de 8 V. ¿Qué intensidad circula?"])
def test_a_simple_one_is_answered_here_too(text):
    assert values(text) and is_circuit(text)


@pytest.mark.parametrize("text", ["Un coche acelera de 0 a 100 km/h en 8 s. ¿Qué aceleración lleva?", "Dos condensadores de 4 y 6 µF en paralelo. ¿Cuál es la capacidad total?", "Una resistencia de 10 Ω"])
def test_what_is_not_a_circuit_is_not_offered(text):
    assert not is_circuit(text)
