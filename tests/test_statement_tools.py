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
    ("Un transformador ideal de 230 V a 12 V alimenta una carga de 6 Ω. ¿Qué corriente hay en el primario?", "trafo", "I1", "104,3 mA"),       # 24 W/230 V
    ("Un transformador de 1000 espiras en el primario y 50 en el secundario se conecta a 230 V y alimenta 8 Ω. ¿Qué corriente hay en el secundario?", "trafo", "I2", "1,438 A"),
    ("Un puente de Wheatstone con R1 = 100 Ω, R2 = 200 Ω, R3 = 150 Ω. ¿Qué R4 lo equilibra?", "wheatstone", "R4_equilibrio", "300 Ω"),
    ("Un amplificador operacional inversor con R1 = 1 kΩ y R2 = 10 kΩ. ¿Qué ganancia tiene?", "opamp", "Av", "−10"),
    ("Un amplificador no inversor con R1 = 1 kΩ y R2 = 9 kΩ. ¿Qué ganancia tiene?", "opamp", "Av", "10"),
    ("Un motor de 2 kW con factor de potencia 0,8 a 230 V. ¿Qué corriente absorbe?", "potencia-ac", "I", "10,87 A"),              # 2000/(230·0,8)
    ("¿Qué capacidad hace falta para corregir el factor de potencia de 0,7 a 0,95 de una carga de 5 kW a 230 V y 50 Hz?", "potencia-ac", "C", "208,1 µF"),
    ("Una carga de 230 V consume 10 A con factor de potencia 0,8. ¿Qué potencia reactiva tiene?", "potencia-ac", "Q", "1380 var"),
    ("Una pila de 12 V y resistencia interna 0,5 Ω. ¿Cuál es la corriente de cortocircuito?", "ohm-potencia", "I", "24 A"),
    ("¿Cuál es la reactancia de una bobina de 10 mH a 50 Hz?", "impedancia", "Z_mod", "3,142 Ω"),
    ("Un condensador de 100 nF y una bobina de 10 mH. ¿Frecuencia de resonancia?", "resonancia", "f0", "5,033 kHz"),
    ("Un filtro paso alto con R = 10 kΩ y C = 10 nF. ¿Frecuencia de corte?", "filtro-rc", "fc", "1,592 kHz"),
    ("Un ADC de 10 bits con referencia de 5 V. ¿Cuál es su resolución?", "adc", "LSB", "4,883 mV"),                               # 5/1024
    ("Un PWM con ciclo de trabajo del 25 % y 12 V. ¿Cuál es la tensión media?", "valor-eficaz", "Vmed", "3 V"),
    ("¿Cuántos dB son una ganancia de tensión de 100?", "db", "nivel", "40 dB"),
    ("¿Cuántos dBm son 100 mW?", "db", "nivel_dbm", "20 dBm"),
    ("¿Cuántos mW son −10 dBm?", "db", "potencia", "100 µW"),
    ("Un transistor NPN con β = 100, RB = 100 kΩ, VBB = 3 V, RC = 2 kΩ y VCC = 12 V. ¿Corriente de colector?", "bjt-polarizacion", "IC", "2,3 mA"),
    ("Un disparador de Schmitt inversor con R1 = 10 kΩ, R2 = 47 kΩ y saturación de 13 V. ¿Cuáles son los umbrales?", "schmitt", "Vth", "2,281 V"),
    ("Un transistor disipa 5 W con una resistencia térmica de 10 °C/W y 25 °C de ambiente. ¿Qué temperatura alcanza la unión?", "termica", "Tj", "75 °C"),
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
    "¿Qué ganancia son 40 dB?",                                                                 # ¿de tensión o de potencia?
    "Un transformador de 230 V a 12 V con un rendimiento del 90 % alimenta 6 Ω. ¿Corriente del primario?",
    "Diseña un divisor para obtener 3,3 V con 12 V",
    "Un LED de 2 V, 20 mA y 5 mm se alimenta con 5 V a 25 °C. ¿Qué resistencia hace falta?",     # sobran cantidades
    "Una resistencia de 10 Ω a 5 V. ¿Qué corriente pasa?",
])
def test_not_guessed(text):
    assert read(text) is None


def test_a_missing_value_is_said_by_its_name():
    assert "Falta R1" in circuit_tools.run("oscilador", {"tipo": "555-monoestable", "c": "10u"}).error


@pytest.mark.parametrize("text, tool, key, value", [
    ("Relación señal ruido de un cuantificador de 12 bits", "adc", "SQNR_dB", "74 dB"),                                                          # 6,02·12 + 1,76
    ("Un DAC de 8 bits con 5 V de referencia y entrada 128, ¿qué salida da?", "dac", "Vo_magnitud", "2,5 V"),                                     # 5·128/256
    ("Un convertidor buck de 12 V a 5 V con L = 47 µH, C = 100 µF, R = 5 Ω y f = 100 kHz. ¿Qué ciclo de trabajo tiene?", "dcdc", "D", "0,4167"),
    ("Un filtro paso bajo Butterworth con Ap = 1 dB a 1 kHz y As = 40 dB a 2 kHz. ¿Qué orden hace falta?", "orden-filtro", "N", "8"),
    ("Un filtro Sallen-Key a 1 kHz con C = 10 nF y Q = 0,7071. ¿Qué resistencias hacen falta?", "sallen-key", "R", "15,92 kΩ"),
    ("Un inversor CMOS con capacidad de carga 50 fF a 1,8 V y 1 GHz. ¿Qué potencia dinámica disipa?", "inversor-energia", "P", "162 µW"),
    ("Un convertidor buck de 24 V a 6 V, ¿qué ciclo de trabajo tiene?", "dcdc", "D", "0,25"),
    ("Un convertidor boost de 5 V a 20 V, ¿qué ciclo de trabajo tiene?", "dcdc", "D", "0,75"),
    ("Una línea de transmisión de Z0 = 50 Ω terminada en una carga RL = 100 Ω. ¿Cuál es el coeficiente de reflexión?", "rebotes", "Gamma_L", "0,3333"),
    ("Un MOSFET NMOS con K = 1 mA/V², Vth = 2 V, VDD = 12 V, R1 = 200 kΩ, R2 = 100 kΩ y RD = 2 kΩ. ¿Qué corriente ID circula?", "mos-q", "ID", "4 mA"),
    ("Un ADC de 8 bits con fondo de escala 5 V recibe una entrada de 2,5 V. ¿Qué código digital devuelve?", "adc", "codigo", "128"),
    ("Un cable de cobre de 28 m y sección 2,5 mm² lleva 10 A a 230 V. ¿Cuál es la caída de tensión?", "caida-cable", "dU", "4 V"),
])
def test_converters(text, tool, key, value):
    r, values = read(text)
    assert r.tool == tool and next(v["value"] for v in circuit_tools.run(tool, values).values if v["key"] == key).replace("\u202f", " ") == value
