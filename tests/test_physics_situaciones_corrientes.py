# SPDX-License-Identifier: MIT
"""Las situaciones corrientes de Física, contadas con palabras: se lee el enunciado, lo resuelve el motor y se compara con la cuenta a mano.

La cuenta a mano de cada caso está escrita aquí, con números, sin llamar al motor. No son problemas con solución oficial.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_phrases as Q
from academic_core.domain.circuits.physics.contrato import ValidationError

_S30, _C30 = 0.5, math.sqrt(3) / 2

#: enunciado, tema, dato que se pide y la cuenta a mano
CASES = [
    ("¿Cuánto cuesta tener encendida una bombilla de 60 W durante 5 h si el kWh cuesta 0,15 €?", "consumo", "coste_euros", 0.06 * 5 * 0.15),
    ("Una estufa de 2000 W está encendida 3 horas. ¿Cuántos kWh consume?", "consumo", "energia_kWh", 6),
    ("Un televisor de 150 W funciona 4 horas al día durante 30 días. ¿Cuánto cuesta si el kWh vale 0,2 €?", "consumo", "coste_euros", 0.15 * 4 * 30 * 0.2),
    ("Un ordenador de 200 W funciona 5 horas diarias. ¿Cuánto cuesta al mes si el kWh está a 0,18 €?", "consumo", "coste_euros", 0.2 * 5 * 30 * 0.18),
    ("Un radiador de 1,5 kW ha gastado 6 kWh. ¿Cuánto tiempo ha estado encendido?", "consumo", "tiempo_s", 4 * 3600),
    ("Un tren de 200 m cruza un túnel de 800 m a 72 km/h. ¿Cuánto tarda?", "pasar_por_un_tunel", "tiempo_s", 1000 / 20),
    ("Un tren cruza un puente de 300 m en 25 s a 72 km/h. ¿Cuál es la longitud del tren?", "pasar_por_un_tunel", "longitud_del_tren_m", 25 * 20 - 300),
    ("Una pelota cae desde 2 m y rebota hasta 1,5 m. ¿Con qué velocidad sale del suelo?", "rebote", "velocidad_al_salir_m_s", math.sqrt(2 * 9.8 * 1.5)),
    ("Una pelota de 200 g cae desde 3 m y rebota hasta 2 m. ¿Cuánta energía pierde?", "rebote", "energia_perdida_J", 0.2 * 9.8 * 1),
    ("¿Qué fuerza hay que hacer para subir un cuerpo de 10 kg por un plano de 30° sin rozamiento a velocidad constante?", "subir_por_un_plano", "fuerza_N", 10 * 9.8 * _S30),
    ("¿Qué trabajo cuesta subir una caja de 50 kg por una rampa de 4 m y 30° con coeficiente de rozamiento 0,3 a velocidad constante?", "subir_por_un_plano", "trabajo_J", 50 * 9.8 * (_S30 + 0.3 * _C30) * 4),
    ("Un cuerpo de 2 kg sube por un plano inclinado de 30° con una velocidad inicial de 10 m/s y coeficiente de rozamiento 0,2. ¿Qué distancia recorre?", "lanzado_plano_arriba", "longitud_m", 100 / (2 * 9.8 * (_S30 + 0.2 * _C30))),
    ("Se lanza un bloque hacia arriba por un plano inclinado 25° liso a 6 m/s. ¿Hasta qué altura llega?", "lanzado_plano_arriba", "altura_m", 36 / (2 * 9.8)),
    ("Un coche de 900 kg que va a 20 m/s frena por el rozamiento con coeficiente 0,5. ¿Qué distancia recorre hasta parar?", "parar_por_rozamiento", "distancia_m", 400 / (2 * 0.5 * 9.8)),
    ("Un motor de 5 kW con un rendimiento del 80 % sube 1000 kg a 10 m. ¿Cuánto tarda?", "motor_que_sube", "tiempo_s", 98000 / 4000),
    ("Un barco cruza un río de 100 m de ancho a 4 m/s y la corriente lleva 3 m/s. ¿Cuánto se desvía?", "cruzar_un_rio", "deriva_m", 75),
    ("Tres condensadores iguales de 6 µF se conectan en serie. ¿Qué capacidad equivalente tienen?", "condensadores_iguales_serie", "capacidad_total_F", 2e-6),
    ("Cuatro condensadores de 5 µF en paralelo. ¿Capacidad equivalente?", "condensadores_iguales_paralelo", "capacidad_total_F", 2e-5),
    ("Cuatro bombillas iguales de 100 Ω se conectan en paralelo a 220 V. ¿Qué corriente pasa por cada una?", "resistencias_iguales_paralelo", "corriente_1_A", 2.2),
    ("Tres resistencias de 10, 20 y 30 Ω en paralelo. ¿Cuál es la resistencia equivalente?", "tres_resistencias_paralelo", "resistencia_total_Ohm", 60 / 11),
    ("Tres resistencias de 10, 20 y 30 Ω en serie con una pila de 12 V. ¿Qué corriente circula?", "tres_resistencias_serie", "corriente_A", 0.2),
    ("Un prisma de 60° tiene una desviación mínima de 40°. ¿Cuál es su índice de refracción?", "prisma_desviacion_minima", "indice_prisma", math.sin(math.radians(50)) / 0.5),
    ("Un ascensor hidráulico tiene émbolos de 10 cm² y 200 cm². ¿Qué fuerza hay que hacer para levantar 1000 kg?", "prensa_y_peso", "fuerza_1_N", 490),
    ("Una prensa tiene émbolos de 200 cm² y 10 cm². ¿Qué fuerza hay que hacer para levantar 1000 kg?", "prensa_y_peso", "fuerza_1_N", 490),
    ("¿Cuánto calor hace falta para fundir 500 g de hielo a 0 °C?", "cambio_estado", "calor_J", 167000),
    ("¿Qué energía hace falta para evaporar 2 kg de agua a 100 °C? El calor latente es 2,26·10⁶ J/kg", "cambio_estado", "calor_J", 4.52e6),
    ("La Luna está a 384400 km y tarda 27,3 días en dar una vuelta a la Tierra. ¿Qué masa tiene la Tierra?", "orbita", "masa_central_kg", 4 * math.pi**2 * 3.844e8**3 / (6.6743e-11 * (27.3 * 86400) ** 2)),
    ("Un cable de 3 m lleva 5 A en un campo de 0,2 T perpendicular. ¿Qué fuerza actúa sobre él?", "fuerza_hilo", "fuerza_N", 3),
    ("La semivida del I-131 es 8 días. ¿Qué porcentaje queda a los 24 días?", "radiactividad", "fraccion_que_queda", 0.125),
    ("Un núcleo de uranio-235 se fisiona perdiendo 0,2 u de masa. ¿Cuánta energía libera?", "masa_energia", "energia_J", 0.2 * 1.66053907e-27 * 299792458**2),
]


def _value(reading, key: str) -> float:
    return next(r.value for r in P.solve(reading.op, reading.entry, reading.case).rows if r.key.replace(f"_en_{reading.case}", "") == key)


@pytest.mark.parametrize(("text", "topic", "key", "by_hand"), CASES, ids=[c[1] + str(i) for i, c in enumerate(CASES)])
def test_se_lee_y_sale_lo_de_la_cuenta_a_mano(text, topic, key, by_hand):
    r = Q.by_topic(text)
    assert r is not None and r.case == topic
    assert _value(r, key) == pytest.approx(by_hand, rel=1e-5)


@pytest.mark.parametrize("text", [
    "¿Qué calor hace falta para convertir 1 kg de hielo a 0 °C en vapor a 100 °C?",          # son tres calores, no uno
    "¿Cuánto calor hace falta para fundir 2 kg de hielo a -10 °C?",                          # antes hay que calentarlo
    "¿Cuánto calor hace falta para evaporar 2 kg de agua a 0 °C?",
    "Un tren de 200 m cruza un túnel de 800 m. ¿Cuánto tarda?",                              # falta la velocidad
    "Un barco cruza un río de 100 m a 4 m/s y la corriente lleva 3 m/s. ¿Con qué ángulo debe ir para llegar justo enfrente?",
    "Dos resistencias iguales de 6 Ω en serie con otra en paralelo de 3 Ω. ¿Cuál es la resistencia equivalente?",
    "Una estufa está encendida 3 horas. ¿Cuántos kWh consume?",
])
def test_lo_que_no_es_eso_no_se_contesta(text):
    assert Q.by_topic(text) is None


def test_la_unidad_del_ultimo_vale_para_toda_la_lista():
    assert Q._listed("de 10, 20 y 30 Ω") == "de 10 Ω, 20 Ω y 30 Ω"
    assert Q._listed("de 2,5 y 3 µC") == "de 2,5 µC y 3 µC"
    assert Q._listed("de 2 m y 3 kg") == "de 2 m y 3 kg"
    assert Q._listed("de 2 y 3 veces") == "de 2 y 3 veces"
    assert Q._listed("los apartados 1 y 2 m") == "los apartados 1 y 2 m"


def test_en_la_prensa_el_grande_es_el_mas_grande_se_diga_en_el_orden_que_se_diga():
    a, b = (Q.by_topic(f"Una prensa hidráulica tiene émbolos de {x} cm² y {y} cm². ¿Qué fuerza hay que hacer para levantar 500 kg?") for x, y in ((5, 100), (100, 5)))
    assert a.entry == b.entry


def test_un_prisma_que_no_deja_salir_la_luz_se_dice():
    entry = {"tema": "prisma_desviacion_minima", "indice_prisma": 2.5, "angulo_prisma_deg": 60.0}
    with pytest.raises(ValidationError):
        P.solve("despeje_de_formulas", entry, "prisma_desviacion_minima")
