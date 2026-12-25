# SPDX-License-Identifier: MIT
"""Enunciados corrientes de máquinas, bombas, muelles que lanzan, poleas, espejos y agua, leídos y resueltos por el motor.

Lo que se espera está calculado aquí con las fórmulas de siempre y la biblioteca estándar, sin el motor.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_phrases as Q
from academic_core.application.physics_detect import detect
from academic_core.domain.circuits.physics.formulas_por_tema import temas

g, R = 9.8, 8.314462618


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


def _well(total: float, c: float) -> float:
    """La profundidad de un pozo por bisección: lo que cae más lo que tarda el sonido."""
    low, high = 0.0, 1000.0
    for _ in range(80):
        h = (low + high) / 2
        low, high = (h, high) if math.sqrt(2 * h / g) + h / c < total else (low, h)
    return low


@pytest.mark.parametrize(("text", "topic", "name", "value"), [
    ("Una máquina absorbe 1000 J y cede 600 J. ¿Qué rendimiento tiene?", "maquina_termica", "Rendimiento", 0.4),
    ("Un motor térmico absorbe 5000 J del foco caliente y tiene un rendimiento del 30 %. ¿Qué trabajo hace y qué calor cede?", "maquina_termica", "Calor que cede, sin signo", 3500),
    ("Un reactor da 3000 J de calor a una máquina que hace 900 J de trabajo. ¿Qué rendimiento tiene?", "maquina_termica", "Rendimiento", 0.3),
    ("Una central térmica trabaja entre 600 °C y 30 °C. ¿Cuál es el rendimiento máximo?", "carnot", "Rendimiento máximo", 1 - 303.15 / 873.15),
    ("Un frigorífico absorbe 300 J del interior con un trabajo de 100 J. ¿Cuál es su eficiencia?", "frigorifico", "Eficiencia como frigorífico", 3),
    ("Una bomba de calor con una eficiencia de 4 consume 500 J. ¿Qué calor cede a la casa?", "frigorifico", "Calor que echa en el lado caliente", 2000),
    ("Una bomba sube 500 litros de agua por minuto a 12 m de altura. ¿Qué potencia necesita?", "bomba_de_agua", "Potencia útil", 500 * g * 12 / 60),
    ("Una bomba con un rendimiento del 70 % sube 20 litros de agua por segundo a 15 m. ¿Qué potencia consume?", "bomba_de_agua", "Potencia que consume", 20 * g * 15 / 0.7),
    ("Un motor de 2 kW sube agua a 20 m de altura con un rendimiento del 80 %. ¿Cuántos litros sube en una hora?", "bomba_de_agua", "Volumen de agua", 1600 * 3600 / (1000 * g * 20)),
    ("Una persona de 60 kg sube 3 pisos de 3 m en 20 s. ¿Qué potencia desarrolla?", "elevar", "Potencia", 60 * g * 9 / 20),
    ("Una escalera mecánica sube 50 personas de 70 kg por minuto a 6 m de altura. ¿Qué potencia necesita?", "elevar", "Potencia", 3500 * g * 6 / 60),
    ("Un trineo de 10 kg baja por una pendiente de 20° sin rozamiento desde 5 m de altura. ¿Con qué velocidad llega abajo?", "bajar_sin_rozamiento", "Velocidad abajo", math.sqrt(2 * g * 5)),
    ("Un esquiador baja por una pendiente de 100 m de longitud y 30° sin rozamiento. ¿Con qué velocidad llega abajo?", "bajar_sin_rozamiento", "Velocidad abajo", math.sqrt(2 * g * 50)),
    ("Un muelle de constante 200 N/m se comprime 10 cm y lanza una bola de 50 g. ¿Con qué velocidad sale?", "muelle_que_lanza", "Velocidad al salir", math.sqrt(200 * 0.01 / 0.05)),
    ("Un muelle comprimido 20 cm lanza una pelota de 100 g a 10 m/s. ¿Cuál es la constante del muelle?", "muelle_que_lanza", "Constante del muelle", 250),
    ("Un péndulo de 1 m se suelta desde 30° con la vertical. ¿Qué velocidad lleva abajo?", "pendulo_que_se_suelta", "Velocidad en el punto más bajo", math.sqrt(2 * g * (1 - math.sqrt(3) / 2))),
    ("Un péndulo de 1 m se suelta desde 10°. ¿Qué velocidad lleva abajo?", "pendulo_que_se_suelta", "Velocidad en el punto más bajo", math.sqrt(2 * g * (1 - math.cos(math.radians(10))))),
    ("Una masa de 2 kg cuelga de un hilo y se suelta desde 90°. ¿Qué tensión hay abajo?", "pendulo_que_se_suelta", "Tensión de la cuerda abajo", 3 * 2 * g),
    ("Un gas ideal de 2 moles se expande isotérmicamente a 300 K de 10 L a 20 L. ¿Qué trabajo hace?", "gas_que_se_expande", "Trabajo que hace el gas", 2 * R * 300 * math.log(2)),
    ("Un gas ideal se comprime isotérmicamente a 400 K desde 30 L hasta 10 L. Hay 3 moles. ¿Qué trabajo se hace?", "gas_que_se_expande", "Trabajo que hace el gas", -3 * R * 400 * math.log(3)),
    ("¿Cuánto calor hay que quitar a 2 kg de agua a 20 °C para convertirla en hielo a 0 °C?", "enfriar_y_congelar", "Calor que hay que quitarle", 2 * (4180 * 20 + 334000)),
    ("¿Qué energía hay que quitar a medio litro de agua a 15 °C para hacer cubitos de hielo?", "enfriar_y_congelar", "Calor que hay que quitarle", 0.5 * (4180 * 15 + 334000)),
    ("Un cubo de hielo de 20 g a 0 °C se echa en 200 g de agua a 25 °C. ¿Cuál es la temperatura final?", "hielo_en_agua", "Temperatura final", (0.2 * 4180 * 25 - 0.02 * 334000) / (0.22 * 4180)),
    ("En un vaso con 250 ml de agua a 22 °C se echan 30 g de hielo a 0 °C. ¿Cuál es la temperatura final?", "hielo_en_agua", "Temperatura final", (0.25 * 4180 * 22 - 0.03 * 334000) / (0.28 * 4180)),
    ("Tres pilas de 1,5 V en serie alimentan una resistencia de 9 Ω. ¿Qué corriente circula?", "pilas_en_serie", "Corriente", 0.5),
    ("Dos pilas de 9 V con resistencia interna de 0,5 Ω cada una se ponen en serie con una bombilla de 17 Ω. ¿Qué intensidad pasa?", "pilas_en_serie", "Corriente", 1),
    ("Un bloque de 3 kg cuelga de una polea unido a otro de 2 kg sobre una mesa lisa. ¿Qué aceleración tienen?", "polea_con_mesa", "Aceleración", 3 * g / 5),
    ("Un cuerpo de 4 kg sobre una mesa con coeficiente de rozamiento 0,2 está unido por una cuerda y una polea a otro de 3 kg que cuelga. Halla la aceleración y la tensión.", "polea_con_mesa", "Tensión de la cuerda", 3 * (g - (3 - 0.8) * g / 7)),
    ("Dos pesos de 2 kg y 6 kg cuelgan de los extremos de una cuerda que pasa por una polea. ¿Cuánto tarda en bajar 2 m el más pesado?", "dos_pesos_en_una_polea", "Tiempo desde que se sueltan", math.sqrt(4 / (g / 2))),
    ("Una carga de -3 nC está en un campo de 2000 N/C. ¿Qué fuerza sufre?", "carga_en_un_campo", "Fuerza (negativa si va en contra del campo)", -6e-6),
    ("Un electrón se acelera con 1000 V. ¿Qué velocidad alcanza?", "campo_uniforme", "Velocidad final, partiendo del reposo", math.sqrt(2 * 1.602176634e-19 * 1000 / 9.1093837e-31)),
    ("Un submarino está a 150 m de profundidad en agua de mar de densidad 1025 kg/m³. ¿Qué fuerza soporta una escotilla de 0,5 m²?", "fuerza_del_agua", "Fuerza del líquido", 1025 * g * 150 * 0.5),
    ("Una pelota se lanza hacia arriba a 15 m/s desde un balcón a 10 m. ¿Cuánto tarda en llegar al suelo?", "lanzado_desde_una_altura", "Tiempo en llegar al suelo", (15 + math.sqrt(225 + 20 * g)) / g),
    ("Se deja caer una piedra en un pozo y se oye el golpe a los 3 s. ¿Qué profundidad tiene el pozo?", "pozo_que_se_oye", "Profundidad del pozo", _well(3, 340)),
    ("¿Cuánto pesa en Marte una persona que en la Tierra pesa 700 N?", "peso_en_otro_sitio", "Peso en el otro sitio", 700 / g * 3.71),
    ("Un barco de 5000 toneladas flota en agua de mar. ¿Qué volumen de agua desplaza?", "agua_que_desplaza", "Volumen de agua que desplaza", 5e6 / 1025),
    ("Una onda en una cuerda de 2 m de longitud fija por los dos extremos tiene una velocidad de 100 m/s. ¿Cuál es la frecuencia fundamental?", "cuerda_sujeta", "Frecuencia fundamental", 25),
    ("Una cuerda de violín de 33 cm vibra con una frecuencia fundamental de 440 Hz. ¿Qué tensión tiene si pesa 0,6 g por metro?", "cuerda_sujeta", "Tensión", 6e-4 * (0.66 * 440) ** 2),
    ("¿A qué velocidad debe ir una barra para que su longitud se reduzca a la mitad?", "relatividad", "Velocidad, en partes de c", math.sqrt(3) / 2),
    ("Un satélite geoestacionario, ¿a qué altura está?", "orbita", "Radio de la órbita", (6.6743e-11 * 5.9722e24 * 86164 ** 2 / (4 * math.pi ** 2)) ** (1 / 3)),
])
def test_se_lee_y_sale_lo_de_la_cuenta_a_mano(text, topic, name, value):
    case, rows = _read(text)
    assert case == topic
    assert rows[name] == pytest.approx(value, rel=2e-5)


# -- espejos: el objeto siempre está delante, y cóncavo y convexo no son lo mismo
@pytest.mark.parametrize(("text", "image", "size"), [
    ("Un espejo cóncavo de 40 cm de radio forma la imagen de un objeto situado a 30 cm. ¿Dónde está la imagen?", 0.6, -2),
    ("Un objeto está a 10 cm de un espejo cóncavo de 15 cm de distancia focal. ¿Dónde se forma la imagen?", -0.3, 3),
    ("Un objeto está a 20 cm de un espejo convexo de 60 cm de radio. Calcula la posición de la imagen.", -0.12, 0.6),
])
def test_un_espejo(text, image, size):
    case, rows = _read(text)
    assert case == "espejo_esferico"
    assert rows["Distancia de la imagen, positiva delante del espejo y negativa detrás"] == pytest.approx(image, rel=1e-5)
    assert rows["Aumento, negativo si está invertida"] == pytest.approx(size, rel=1e-5)


@pytest.mark.parametrize(("text", "radius"), [
    ("Un objeto de 5 cm se pone a 60 cm de un espejo cóncavo de radio de curvatura 40 cm", -0.4),
    ("Un objeto de 5 cm se pone a 60 cm de un espejo convexo de radio de curvatura 40 cm", 0.4),
])
def test_el_espejo_de_la_otra_calculadora_tambien_lleva_sus_signos(text, radius):
    """Un cóncavo se resolvía como convexo: allí las distancias hacia delante son negativas y se ponían en positivo."""
    r = next(x for x in detect(text) if x.case == "espejo")
    assert r.entry["radio_curvatura_R_m"] == pytest.approx(radius) and r.entry["s_objeto_m"] == pytest.approx(-0.6)


@pytest.mark.parametrize("text", [
    "Un muelle lanza una bola de 50 g. ¿Con qué velocidad sale?",
    "Una bomba sube agua a 12 m de altura. ¿Qué potencia necesita?",
    "Un trineo baja por una pendiente de 20° con un coeficiente de rozamiento de 0,1 desde 5 m de altura. ¿Con qué velocidad llega abajo?",
    "Un cubo de hielo de 20 g a -10 °C se echa en 200 g de agua a 25 °C. ¿Cuál es la temperatura final?",
])
def test_si_falta_algo_o_es_otra_cosa_no_se_contesta(text):
    r = Q.by_topic(text)
    assert r is None or r.case not in ("muelle_que_lanza", "bomba_de_agua", "bajar_sin_rozamiento", "hielo_en_agua")


def test_si_el_agua_no_llega_a_fundir_el_hielo_se_dice():
    r = Q.by_topic("Se echan 300 g de hielo a 0 °C en 200 g de agua a 20 °C. ¿Cuál es la temperatura final?")
    with pytest.raises(Exception, match="no hay solución.*el hielo se funde entero"):
        P.solve(r.op, r.entry, r.case)


@pytest.mark.parametrize("topic", ["maquina_termica", "bomba_de_agua", "bajar_sin_rozamiento", "muelle_que_lanza", "pendulo_que_se_suelta", "gas_que_se_expande", "frigorifico", "enfriar_y_congelar",
                                   "pilas_en_serie", "polea_con_mesa", "dos_pesos_en_una_polea", "carga_en_un_campo", "hielo_en_agua", "fuerza_del_agua", "espejo_esferico", "lanzado_desde_una_altura",
                                   "peso_en_otro_sitio", "agua_que_desplaza", "pozo_que_se_oye", "cuerda_sujeta"])
def test_los_ejemplos_se_resuelven(topic):
    assert topic in temas()
    assert P.solve("despeje_de_formulas", P.datos("despeje_de_formulas", topic), topic).seal["id"] == "ok"
