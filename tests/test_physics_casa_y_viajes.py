# SPDX-License-Identifier: MIT
"""Viajes, gasolina, calorías, placas solares, rayos y cosas que cuelgan, leídos y resueltos por el motor. Lo que se espera está hecho aquí, sin el motor."""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_phrases as Q

g = 9.8


def _read(text: str) -> tuple[str, dict[str, str]]:
    r = Q.by_topic(text)
    assert r is not None, text
    s = P.solve(r.op, r.entry, r.case)
    assert s.seal["id"] == "ok"
    out = {}
    for row in s.rows:
        if not row.given and row.name not in out:
            out[row.name] = row.text
    return r.case, out


def _number(text: str) -> float:
    return float(text.replace("−", "-").replace("·10", "e").translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻,", "0123456789-.")))


@pytest.mark.parametrize(("text", "topic", "name", "value"), [
    ("Un coche consume 6 litros cada 100 km. ¿Cuánto gasta en 350 km?", "gasolina", "Combustible que gasta", 21),
    ("Un coche gasta 7 litros a los 100 km y la gasolina cuesta 1,6 €/l. ¿Cuánto cuesta un viaje de 500 km?", "gasolina", "Lo que cuesta, en euros", 56),
    ("Un ciclista recorre 30 km a 20 km/h y vuelve a 30 km/h. ¿Cuál es su velocidad media?", "ir_y_volver", "Velocidad media, contando el camino", 24 / 3.6),      # 60 km en 2,5 h: no es 25
    ("Un tren tarda 2 h 30 min en recorrer 200 km. ¿Cuál es su velocidad media?", "mru", "Velocidad", 80 / 3.6),
    ("Dos trenes salen a la vez de dos ciudades separadas 300 km a 80 y 70 km/h. ¿Cuándo se cruzan?", "encuentro", "Tiempo hasta que se encuentran", 7200),
    ("Una bala atraviesa una tabla de 5 cm y pasa de 400 a 200 m/s. ¿Qué fuerza sufre si pesa 10 g?", "atravesar_y_frenar", "Fuerza media que lo frena", 0.005 * (400 ** 2 - 200 ** 2) / 0.05),
    ("Un cuerpo de 3 kg cuelga de dos cuerdas a 45°. ¿Qué tensión tiene cada una?", "dos_cuerdas", "Tensión de cada cuerda", 3 * g / math.sqrt(2)),
    ("Un cuerpo de 3 kg cuelga de dos cuerdas que forman 30° con el techo. ¿Qué tensión tiene cada una?", "dos_cuerdas", "Tensión de cada cuerda", 3 * g),
    ("Un cuerpo de 3 kg cuelga de dos cuerdas que forman 30° con la vertical. ¿Qué tensión tiene cada una?", "dos_cuerdas", "Tensión de cada cuerda", 3 * g / math.sqrt(3)),
    ("Una lámpara de 2 kg cuelga del techo. ¿Qué tensión tiene la cuerda?", "ascensor", "Tensión del cable, o lo que marca la báscula", 2 * g),
    ("Un muelle de 300 N/m se estira 5 cm. ¿Qué energía guarda?", "muelle", "Energía elástica", 0.375),
    ("Una bobina de 0,2 H lleva 3 A. ¿Qué energía almacena?", "iman_de_corriente", "Energía que guarda", 0.9),
    ("Un condensador de 100 µF se descarga por una resistencia de 10 kΩ. ¿Cuál es la constante de tiempo?", "carga_rc", "Constante de tiempo", 1),
    ("Una habitación de 5 x 4 x 3 m, ¿cuánto pesa el aire que contiene?", "aire_de_una_habitacion", "Masa", 72),
    ("¿Cuántos julios son 250 kcal?", "calorias", "Energía en julios", 250 * 4184),
    ("¿Cuántas kcal son 1000 kJ?", "calorias", "Energía en kilocalorías", 1e6 / 4184),
    ("¿A qué distancia se ve un rayo si el trueno tarda 6 s?", "mru", "Distancia recorrida", 2040),
    ("Una placa solar de 300 W recibe 5 horas de sol al día. ¿Cuánta energía da en un mes?", "consumo", "Energía", 45),
    ("Una central hidroeléctrica turbina 50 m³/s desde 100 m de altura. ¿Qué potencia da?", "central_hidroelectrica", "Potencia que pierde el agua", 4.9e7),
    ("Una central hidroeléctrica turbina 50 m³/s desde 100 m de altura con un rendimiento del 90 %. ¿Qué potencia da?", "central_hidroelectrica", "Potencia eléctrica", 4.41e7),
    ("Un aerogenerador de 2 MW funciona 2000 horas al año. ¿Cuánta energía produce?", "ohm", "Energía", 2e6 * 2000 * 3600),
    ("Dos fuerzas perpendiculares de 3 N y 4 N. ¿Qué ángulo forma la resultante con la primera?", "fuerzas_en_angulo_recto", "Ángulo con la primera fuerza", math.degrees(math.atan2(4, 3))),
    ("Una bola de billar de 200 g a 3 m/s choca contra otra igual parada y se para. ¿A qué velocidad sale la otra?", "choque_en_recta", "Velocidad del segundo, después", 3),
    ("Una bola a 3 m/s choca contra otra igual parada y se para. ¿A qué velocidad sale la otra?", "choque_de_iguales", "Velocidad del que estaba quieto, después", 3),
    ("Un carrito de 2 kg a 3 m/s choca contra otro de 4 kg parado y sigue a 1 m/s. ¿Qué velocidad tiene el otro?", "choque_en_recta", "Velocidad del segundo, después", 1),
    ("Un saltador de 70 kg se tira desde 10 m al agua. ¿A qué velocidad llega?", "caida", "Velocidad final", 14),
    ("Una resistencia de 20 Ω a 220 V calienta 1 litro de agua de 20 a 100 °C. ¿Cuánto tarda?", "resistencia_que_calienta", "Tiempo", 4180 * 80 / 2420),
    ("Una muestra tiene 1000 núcleos. ¿Cuántos quedan después de 3 semividas?", "radiactividad", "Cantidad que queda", 125),
    ("Una onda tiene ecuación y=0,1sen(2x-10t). ¿Cuál es su velocidad?", "escrita", "Velocidad de propagación", 5),
    ("Un neumático tiene 2 atm a 20 °C. ¿Qué presión tiene a 50 °C?", "gas_mismo_volumen", "Presión final", 2 * 101325 * 323.15 / 293.15),
    ("Un gas ocupa 2 l a 1 atm. ¿Qué volumen ocupa a 4 atm?", "gas_misma_temperatura", "Volumen final", 0.0005),
    ("Un péndulo cónico de 1 m gira formando 30° con la vertical. ¿Cuál es su periodo?", "pendulo_conico", "Tiempo de una vuelta", 2 * math.pi * math.sqrt(math.cos(math.pi / 6) / g)),
    ("¿Cuánto calor hay que quitar a 2 kg de agua a 20 °C para hacer hielo a 0 °C?", "enfriar_y_congelar", "Calor que hay que quitarle", 2 * (4180 * 20 + 334000)),
    ("Un cubo de 10 cm de lado y 800 g, ¿flota en agua?", "flota_o_se_hunde", "Densidad del cuerpo entre la del líquido (flota si es menor que 1)", 0.8),
    ("Un cuerpo de 3 kg ocupa 2 litros. ¿Se hunde en agua?", "flota_o_se_hunde", "Densidad del cuerpo entre la del líquido (flota si es menor que 1)", 1.5),
    ("¿Con qué fuerza se atraen la Tierra y la Luna?", "atraccion", "Fuerza", 6.6743e-11 * 5.972e24 * 7.342e22 / 3.844e8 ** 2),
    ("Una rueda pasa de 0 a 300 rpm en 5 s. ¿Qué aceleración angular tiene?", "rueda_que_acelera", "Aceleración angular, negativa si frena", 2 * math.pi),
    ("Un disco gira a 1200 rpm y se para en 20 s. ¿Cuántas vueltas da?", "rueda_que_acelera", "Vueltas que da", 200),       # 20 por segundo de media 10: no son 400
    ("Un patinador de 60 kg empuja a otro de 80 kg que sale a 1,5 m/s. ¿Con qué velocidad retrocede?", "empujarse", "Velocidad con que sale el primero", 2),
    ("Un cañón de 1000 kg dispara un proyectil de 5 kg a 400 m/s. ¿Con qué velocidad retrocede?", "empujarse", "Velocidad con que sale el primero", 2),
    ("Una fuente emite 60 W. ¿Qué intensidad llega a 5 m?", "fuente_que_emite", "Intensidad que llega", 60 / (100 * math.pi)),
    ("Un globo aerostático de 500 m³ con aire caliente de 0,9 kg/m³. ¿Qué masa puede levantar?", "globo_que_levanta", "Lo que puede levantar, con la tela y la cesta", 150),        # daba 450, la masa del aire caliente
    ("Por una manguera de 2 cm de diámetro sale agua a 3 m/s. ¿Cuántos litros por minuto salen?", "manguera", "Litros por minuto", 18 * math.pi),
    ("Un transformador pasa de 230 V a 12 V. Si el primario tiene 1000 espiras, ¿cuántas tiene el secundario?", "transformador", "Espiras del secundario", 12000 / 230),
    ("Un gas a 300 K se calienta hasta 450 K a presión constante. Si ocupaba 2 litros, ¿cuánto ocupa?", "gas_misma_presion", "Volumen final", 0.003),
    ("¿Qué energía se obtiene al convertir 1 g de masa?", "masa_energia", "Energía", 1e-3 * 299792458 ** 2),
    ("Una muestra tiene 800 Bq y a las 6 horas 100 Bq. ¿Cuál es su semivida?", "actividad_dos_medidas", "Periodo de semidesintegración", 7200),        # tres mitades en 6 h
    ("Un planeta tiene el doble de masa que la Tierra y el mismo radio. ¿Cuánto vale la gravedad?", "gravedad_comparada", "Gravedad en el planeta", 19.6),
    ("Un planeta tiene la mitad de masa que la Tierra y la mitad de radio. ¿Cuánto vale la gravedad en su superficie?", "gravedad_comparada", "Gravedad en el planeta", 19.6),
    ("¿Qué velocidad de escape tiene la Luna?", "planeta", "Velocidad de escape", math.sqrt(2 * 6.6743e-11 * 7.346e22 / 1.7374e6)),
    ("Quedan 1000 núcleos tras 2 semividas. ¿Cuántos núcleos había al principio?", "radiactividad", "Cantidad al principio (núcleos, masa o actividad)", 4000),      # tomaba los 1000 como iniciales
    ("De una muestra quedan 50 g después de 3 semividas. ¿Cuántos gramos tenía al principio?", "radiactividad", "Cantidad al principio (núcleos, masa o actividad)", 400),
    ("¿A qué profundidad bajo el agua la presión absoluta es de 3 atm?", "presion_absoluta_liquido", "Profundidad", 2 * 101325 / 9800),
    ("¿Cuál es la presión absoluta a 30 m de profundidad en el mar?", "presion_absoluta_liquido", "Presión total", 101325 + 1025 * g * 30),
    ("Un buzo está a 20 m en agua dulce. La presión atmosférica es de 100 kPa. ¿Qué presión total soporta?", "presion_absoluta_liquido", "Presión total", 296000),
    ("Un globo de helio de 5 m3 tiene una masa de 1 kg sin contar el gas. ¿Qué peso puede levantar?", "globo_con_cesta", "Lo que puede levantar además", 5 * (1.2 - 0.17) - 1),      # daba 9,8 N, lo que pesa el globo
    ("Un globo aerostático de 800 m3 lleva aire caliente de densidad 0,95 kg/m3. La cesta y la tela tienen una masa de 150 kg. ¿Con qué aceleración sube?", "globo_con_cesta", "Aceleración con la que sale", 50 * g / (150 + 760)),
])
def test_leido_y_resuelto(text, topic, name, value):
    case, rows = _read(text)
    assert case == topic
    assert _number(rows[name]) == pytest.approx(value, rel=2e-5)


@pytest.mark.parametrize("text", [
    "Un planeta tiene el triple de masa que la Tierra. ¿Cuánto vale la gravedad?",              # falta el radio
    "Un cuerpo de 3 kg cuelga de dos cuerdas a 30°. ¿Qué tensión tiene cada una?",               # ¿con el techo o con la vertical?
    "Un cuerpo de 3 kg cuelga de dos cuerdas a 30° y 60°. ¿Qué tensión tiene cada una?",
    "Un coche consume 6 litros cada 100 km. ¿Cuánto gasta?",
    "¿A qué profundidad la presión es de 3 atm?",                                                # ¿en qué líquido?, ¿con el aire o sin él?
    "¿A qué profundidad en mercurio la presión absoluta es 3 atm?",
    "Un globo lleno de helio pesa 2 kg. ¿Qué carga puede levantar?",                              # falta el volumen
    "Dos trenes salen de dos ciudades separadas 300 km. ¿Cuándo se cruzan?",
    "Una habitación de 5 x 4 m, ¿cuánto pesa el aire que contiene?",
])
def test_si_falta_algo_no_se_contesta(text):
    assert Q.by_topic(text) is None


@pytest.mark.parametrize("topic", ["globo_con_cesta", "presion_absoluta_liquido", "ir_y_volver", "gasolina", "aire_de_una_habitacion", "calorias", "central_hidroelectrica", "dos_cuerdas", "atravesar_y_frenar", "iman_de_corriente", "resistencia_que_calienta", "flota_o_se_hunde", "fuente_que_emite", "pendulo_conico", "rueda_que_acelera", "empujarse", "choque_de_iguales", "choque_en_recta", "globo_que_levanta", "manguera", "gravedad_comparada"])
def test_los_ejemplos_se_resuelven(topic):
    assert P.solve("despeje_de_formulas", P.datos("despeje_de_formulas", topic), topic).seal["id"] == "ok"
