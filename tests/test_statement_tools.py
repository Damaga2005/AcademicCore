# SPDX-License-Identifier: MIT
"""Problemas de electrónica contados con palabras que abre una calculadora del motor. Los valores, a mano con la fórmula de cada una."""

import pytest

from academic_core.application import circuit_tools
from academic_core.application.statement_tools import read


@pytest.mark.parametrize("text, tool, key, value", [
    ("Un LED de 2 V y 20 mA se alimenta con 5 V. ¿Qué resistencia hace falta?", "led-serie", "R", "150 Ω"),                       # (5 − 2)/0,02
    ("Quiero encender un LED con una pila de 9 V. La caída del LED es 2,1 V y la corriente 10 mA. ¿Resistencia?", "led-serie", "R", "690 Ω"),
    ("Un zener de 5,1 V con una resistencia de 220 Ω a 12 V. ¿Qué corriente pasa por el zener?", "zener", "Iz", "31,36 mA"),       # 6,9/220
    ("Un zener de 5,1 V, resistencia de 220 Ω, carga de 1 kΩ y entrada de 12 V. ¿Corriente del zener?", "zener", "Iz", "26,26 mA"),
    ("Un transistor NPN con β = 100, RB = 400 kΩ, RC = 2 kΩ y VCC = 12 V. ¿Corriente de colector?", "bjt-polarizacion", "IC", "2,825 mA"),
    ("Un divisor de tensión con 10 kΩ y 20 kΩ a 12 V. ¿Qué tensión hay en la de 20 kΩ?", "divisor", "Vout", "8 V"),
    ("Un divisor de tensión con 10 kΩ y 20 kΩ a 12 V. ¿Qué tensión hay en la de 10 kΩ?", "divisor", "Vout", "4 V"),
    ("Un divisor de tensión con R1 = 10 kΩ, R2 = 20 kΩ, carga de 20 kΩ y Vin = 12 V. ¿Tensión de salida?", "divisor", "Vout", "6 V"),
    ("Tres resistencias de 90 Ω en triángulo. ¿Cuánto valen en estrella?", "delta-y", "Ra", "30 Ω"),
    ("Un 555 en astable con R1 = 10 kΩ, R2 = 47 kΩ y C = 10 nF. ¿Qué frecuencia da?", "oscilador", "f", "1,385 kHz"),            # 1,44/(104k·10n)
    ("Un 555 en monoestable con R = 100 kΩ y C = 10 µF. ¿Cuánto dura el pulso?", "oscilador", "t", "1,1 s"),
    ("Una resistencia tiene las bandas amarillo, violeta, rojo y oro. ¿Cuánto vale?", "colores", "valor_ohm", "4,7 kΩ"),
    ("Un regulador 7805 con entrada de 12 V da 5 V y 0,5 A. ¿Qué potencia disipa?", "regulador-lineal", "Pd", "3,5 W"),
    ("Una carga trifásica en estrella a 400 V de línea y 10 A con factor de potencia 0,9. ¿Qué potencia consume?", "trifasica", "P", "6,235 kW"),
    ("¿Cuál es el valor eficaz de una tensión senoidal de 325 V de pico?", "valor-eficaz", "Vrms", "229,8 V"),
    ("¿Cuál es la constante de tiempo de un circuito RC con R = 10 kΩ y C = 100 nF?", "rc-tau", "tau", "1 ms"),
    ("¿Cuál es el valor comercial E24 más cercano a 4,32 kΩ?", "serie-e", "nominal", "4,3 kΩ"),
    ("Un circuito RLC serie con R = 10 Ω, L = 10 mH y C = 100 µF. ¿Cuál es la frecuencia de resonancia?", "resonancia", "f0", "159,2 Hz"),
    ("Una fuente de 10 V con 5 Ω en serie. ¿Qué resistencia de carga recibe la máxima potencia?", "thevenin-carga", "Pmax", "5 W"),
])
def test_opened_already_filled(text, tool, key, value):
    recipe, values = read(text)
    assert recipe.tool == tool
    out = circuit_tools.run(tool, values)
    assert not out.error and next(v["value"] for v in out.values if v["key"] == key).replace("\u202f", " ") == value


@pytest.mark.parametrize("said, value", [("Una resistencia con bandas roja, violeta, naranja y dorada. ¿Cuánto vale?", "27 kΩ"), ("¿Qué valor tiene una resistencia café, negro, rojo, plateado?", "1 kΩ")])
def test_colours_as_people_say_them(said, value):
    out = circuit_tools.run("colores", read(said)[1])
    assert out.values[0]["value"].replace("\u202f", " ") == value


def test_star_to_delta():
    _r, values = read("Tres resistencias de 30 Ω en estrella. ¿Cuánto valen en triángulo?")
    assert [v["value"].replace("\u202f", " ") for v in circuit_tools.run("delta-y", values).values][:3] == ["90 Ω"] * 3


@pytest.mark.parametrize("text", [
    "Dos LEDs de 2 V y 20 mA en serie a 12 V. ¿Qué resistencia hace falta?",                    # la caída es de los dos
    "Un LED de 2 V se alimenta con 5 V. ¿Qué resistencia hace falta?",                          # falta la corriente
    "Un transistor NPN con β = 100, RB = 100 kΩ y VBB = 5 V. ¿Corriente de colector?",          # la base tiene su propia fuente
    "Un divisor de tensión con 10 kΩ, 20 kΩ y 30 kΩ a 12 V. ¿Tensión de salida?",               # ¿cuál es la salida?
    "Diseña un divisor para obtener 3,3 V con 12 V",
    "Un LED de 2 V, 20 mA y 5 mm se alimenta con 5 V a 25 °C. ¿Qué resistencia hace falta?",     # sobran cantidades
    "Una resistencia de 10 Ω a 5 V. ¿Qué corriente pasa?",
])
def test_not_guessed(text):
    assert read(text) is None


def test_a_missing_value_is_said_by_its_name():
    assert "Falta R1" in circuit_tools.run("oscilador", {"tipo": "555-monoestable", "c": "10u"}).error
