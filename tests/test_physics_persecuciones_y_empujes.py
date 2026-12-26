# SPDX-License-Identifier: MIT
"""Alcanzar al de delante, separarse en dos, cohetes, prensas y otras frases de clase, leídas y resueltas por el motor.

Lo que se espera está calculado aquí con las fórmulas de siempre, sin el motor.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_phrases as Q
from academic_core.application.physics_detect import detect

g = 9.8


def _read(text: str) -> tuple[str, dict[str, float]]:
    r = Q.by_topic(text)
    assert r is not None, text
    s = P.solve(r.op, r.entry, r.case)
    assert s.seal["id"] == "ok"
    out = {}
    for row in s.rows:
        if not row.given and row.name not in out:
            out[row.name] = float(row.text.replace("−", "-").replace("·10", "e").translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻,", "0123456789-.")))
    return r.case, out


@pytest.mark.parametrize(("text", "topic", "name", "value"), [
    ("Un coche va a 100 km/h y otro a 80 km/h, 500 m por delante. ¿Cuánto tarda en alcanzarlo?", "alcanzar", "Tiempo en alcanzarlo", 90),
    ("Una nave de 1000 kg se separa en dos de 400 y 600 kg. Si la primera sale a 30 m/s, ¿a qué velocidad va la otra?", "separarse", "Velocidad de la segunda parte", -20),
    ("Un globo sube a 3 m/s y suelta un saco cuando está a 50 m. ¿Cuánto tarda el saco en llegar al suelo?", "lanzado_desde_una_altura", "Tiempo en llegar al suelo", (3 + (9 + 2 * 9.8 * 50) ** 0.5) / 9.8),
    ("Desde un helicóptero que asciende a 5 m/s se deja caer un paquete cuando se encuentra a 100 m de altura. ¿Con qué velocidad llega al suelo?", "lanzado_desde_una_altura", "Velocidad al llegar al suelo", (25 + 2 * 9.8 * 100) ** 0.5),
    ("Una canica rueda por el suelo a 2 m/s y se para sola en 4 m. ¿Con qué aceleración ha frenado?", "mrua", "Aceleración", -0.5),
    ("Un autobús va a 54 km/h; el conductor pisa el freno y pierde 3 m/s cada segundo. ¿Cuánto tarda en quedarse quieto?", "mrua", "Tiempo", 5),
    ("Un coche parado gana 2 m/s cada segundo. ¿Qué velocidad lleva a los 5 s?", "mrua", "Velocidad final", 10),
    ("¿Cuánto tiempo tarda una moto en alcanzar 30 m/s si acelera a 2 m/s² desde parado?", "mrua", "Tiempo", 15),
    ("Un transformador recibe 220 V en 1000 vueltas y tiene 50 vueltas a la salida. ¿Qué tensión da?", "transformador", "Tensión del secundario", 11),
    ("Un cohete expulsa 100 kg/s de gases a 3000 m/s. ¿Qué empuje tiene?", "cohete", "Empuje", 300000),
    ("Un coche de 800 kg pasa de 10 a 20 m/s. ¿Qué trabajo hace el motor?", "trabajo_que_cambia_la_velocidad", "Trabajo de todas las fuerzas", 120000),
    ("Un tren pasa de 20 m/s a 30 m/s en 200 m. ¿Cuánto tarda?", "mrua", "Tiempo", 8),
    ("Se dispara una bala de 10 g a 400 m/s contra un bloque de 2 kg y se queda dentro. ¿Qué velocidad tiene el bloque?", "choque_pegados", "Velocidad final", 0.01 * 400 / 2.01),
    ("Un muelle se alarga 4 cm con un peso de 200 g. ¿Cuál es su constante?", "muelle_colgado", "Constante del muelle", 0.2 * g / 0.04),
    ("¿Cuánto pesa un astronauta de 80 kg a 400 km de altura?", "gravedad_con_la_altura", "Peso a esa altura", 80 * g * (6371 / 6771) ** 2),
    ("Calcula la masa de la Tierra sabiendo que g = 9,8 y R = 6370 km", "planeta", "Masa del planeta", g * 6.37e6 ** 2 / 6.67430e-11),
    ("El flujo magnético pasa de 0,2 Wb a 0 en 0,1 s. ¿Qué fem se induce?", "induccion_de_a", "Fuerza electromotriz media", 2),
    ("Un rayo entra en un vidrio de índice 1,5 a 45°. ¿Con qué ángulo sale refractado?", "refraccion", "Ángulo de refracción", math.degrees(math.asin(math.sin(math.radians(45)) / 1.5))),
    ("Una lupa de 5 cm de focal tiene un objeto a 3 cm. ¿Cuánto aumenta?", "lente", "Aumento, negativo si está invertida", 2.5),
    ("Se ilumina un metal de 2 eV con luz de 400 nm. ¿Cuál es la energía de los electrones?", "fotoelectrico", "Energía cinética máxima", 6.62607015e-34 * 299792458 / 400e-9 / 1.602176634e-19 - 2),
    ("Una muestra tiene 8000 Bq y al cabo de 6 días 1000 Bq. ¿Cuál es su periodo de semidesintegración?", "actividad_dos_medidas", "Periodo de semidesintegración", 2 * 86400),
    ("En una prensa hidráulica los émbolos son de 10 cm² y 200 cm². Si empujo con 50 N, ¿qué fuerza sale?", "prensa", "Fuerza en el émbolo grande", 1000),
    # antes contestaba 0,5 m/s: ponía la velocidad de antes en la parte estrecha
    ("La tubería pasa de 4 cm a 2 cm de diámetro. Si el agua iba a 2 m/s, ¿a qué velocidad va ahora?", "caudal", "Velocidad en la segunda", 8),
    ("Un ventilador hace 60 dB. ¿Cuántos dB hacen 10 iguales?", "altavoces_a_la_vez", "Nivel de todas a la vez", 70),
    ("Un columpio de 2 m de cuerda, ¿cuánto tarda en ir y volver?", "pendulo", "Periodo", 2 * math.pi * math.sqrt(2 / g)),
    ("Un libro de 2 kg está sobre una mesa. ¿Cuál es la normal?", "apoyado", "Fuerza normal", 2 * g),
    ("¿Qué presión hace una persona de 70 kg sobre 300 cm²?", "apoyado", "Presión que hace", 70 * g / 0.03),
    ("Dos fuerzas perpendiculares de 3 N y 4 N actúan sobre un cuerpo de 2 kg. ¿Qué aceleración tiene?", "fuerzas_en_angulo_recto", "Aceleración", 2.5),
    ("Un arquero tira de la cuerda 60 cm con 200 N. ¿Con qué velocidad sale una flecha de 50 g?", "arco_y_flecha", "Velocidad con que sale", math.sqrt(200 * 0.6 / 0.05)),
    ("¿Qué longitud de onda emite el hidrógeno al pasar del nivel 3 al 2?", "salto_del_hidrogeno", "Longitud de onda", 1 / (10973731.568 * (1 / 4 - 1 / 9))),
    ("Un hombre de 80 kg salta de una barca de 120 kg a 3 m/s. ¿A qué velocidad se mueve la barca?", "separarse", "Velocidad de la segunda parte", -2),
    ("Un trozo de metal de 200 g a 100 °C se echa en 300 g de agua a 20 °C y acaban a 25 °C. ¿Cuál es su calor específico?", "mezcla", "Calor específico del primero", 300 * 4180 * 5 / (200 * 75)),
    ("Un globo ocupa 3 litros a 20 °C. ¿Cuánto ocupa a 60 °C?", "gas_misma_presion", "Volumen final", 0.003 * 333.15 / 293.15),
    ("El oído oye desde 20 Hz. ¿Qué longitud de onda tiene ese sonido?", "onda", "Longitud de onda", 17),
    ("¿Cuál es la longitud de onda de un electrón a 10^6 m/s?", "broglie", "Longitud de onda", 6.62607015e-34 / (9.1093837015e-31 * 1e6)),
    ("Un solenoide de 500 espiras y 25 cm con 2 A, ¿qué campo tiene dentro?", "solenoide", "Campo magnético", 4e-7 * math.pi * 500 * 2 / 0.25),
    ("¿Cuánto tarda la Luna en dar una vuelta a la Tierra si está a 384400 km?", "orbita", "Periodo", 2 * math.pi * math.sqrt(3.844e8 ** 3 / (6.67430e-11 * 5.9722e24))),
    ("Una fuerza de 50 N actúa durante 0,2 s sobre una pelota de 0,5 kg. ¿Qué velocidad adquiere?", "impulso", "Velocidad final", 20),
])
def test_leido_y_resuelto(text, topic, name, value):
    case, rows = _read(text)
    assert case == topic
    assert rows[name] == pytest.approx(value, rel=2e-5)


@pytest.mark.parametrize("text", [
    "Un coche va a 100 km/h y otro a 80 km/h. ¿Cuánto tarda en alcanzarlo?",                              # no se dice la ventaja
    "Un coche parte del reposo con aceleración 2 m/s² y otro va a 20 m/s, 50 m por delante. ¿Cuánto tarda en alcanzarlo?",
    "Una granada de 3 kg estalla en tres trozos iguales. Si dos salen a 30 m/s, ¿a qué velocidad va el otro?",
    "Un cohete expulsa gases a 3000 m/s. ¿Qué empuje tiene?",
    "Un cohete de 1000 kg gasta 800 kg de combustible con gases a 3000 m/s. ¿Qué velocidad final alcanza?",
])
def test_lo_que_falta_o_es_otra_cosa_no_se_contesta(text):
    r = Q.by_topic(text)
    assert r is None or r.case not in ("alcanzar", "separarse", "cohete")


def test_si_va_mas_despacio_no_lo_alcanza():
    r = Q.by_topic("Un coche va a 80 km/h y otro a 100 km/h, 500 m por delante. ¿Cuánto tarda en alcanzarlo?")
    with pytest.raises(Exception, match="no hay solución"):
        P.solve(r.op, r.entry, r.case)


@pytest.mark.parametrize("topic", ["alcanzar", "separarse", "cohete", "trabajo_que_cambia_la_velocidad", "apoyado", "fuerzas_en_angulo_recto", "arco_y_flecha", "salto_del_hidrogeno"])
def test_los_ejemplos_se_resuelven(topic):
    assert P.solve("despeje_de_formulas", P.datos("despeje_de_formulas", topic), topic).seal["id"] == "ok"


def test_no_se_propone_una_calculadora_donde_no_cabe_ningun_dato():
    """Salía la profundidad a la que penetra una onda en un metal, resuelta entera con los datos del ejemplo."""
    assert all(r.taken for r in detect("¿A qué profundidad la presión es de 3 atm?"))
