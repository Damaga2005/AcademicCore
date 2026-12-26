# SPDX-License-Identifier: MIT
"""Balancines, momentos, cosas que giran, cuestas, ecos, baterías y gafas, leídos y resueltos por el motor.

Lo que se espera está calculado aquí con las fórmulas de siempre y la biblioteca estándar, sin el motor.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_phrases as Q

g, G = 9.8, 6.67430e-11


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
    ("¿Qué momento hace una fuerza de 20 N a 0,5 m del eje?", "momento_de_una_fuerza", "Momento de la fuerza", 10),
    ("¿Qué momento hace una fuerza de 20 N aplicada a 50 cm del eje con un ángulo de 30°?", "momento_de_una_fuerza", "Momento de la fuerza", 5),
    ("Un niño de 30 kg está a 2 m del eje de un balancín. ¿A qué distancia debe sentarse uno de 40 kg?", "balancin", "Distancia al eje del otro lado", 1.5),
    ("Un niño de 30 kg se sienta en un balancín a 2 m del eje. ¿Qué masa tiene otro que lo equilibra a 1,5 m?", "balancin", "Masa del otro lado", 40),
    ("Un disco de 2 kg y 30 cm de radio gira a 10 rad/s. ¿Cuál es su energía de rotación?", "energia_de_giro", "Energía de rotación", 0.5 * (0.5 * 2 * 0.3 ** 2) * 100),
    ("¿Cuál es la energía de rotación de una esfera maciza de 5 kg y 10 cm de radio que da 2 vueltas por segundo?", "energia_de_giro", "Energía de rotación", 0.5 * (0.4 * 5 * 0.01) * (4 * math.pi) ** 2),
    ("Un patinador gira con los brazos abiertos a 2 rad/s y los cierra. Su momento de inercia pasa de 4 a 1,6 kg·m². ¿A qué velocidad gira?", "giro_que_se_cierra", "Velocidad angular al final", 5),
    ("Un coche eléctrico tiene una batería de 60 kWh y gasta 15 kWh cada 100 km. ¿Cuál es su autonomía?", "autonomia", "Distancia que recorre", 400),
    ("Un coche de 1000 kg sube una cuesta del 10 % a 72 km/h. ¿Qué potencia necesita?", "subir_una_cuesta", "Potencia", 1000 * g * math.sin(math.atan(0.1)) * 20),       # antes salía 196000 W, como si subiera en vertical
    ("Un ciclista de 80 kg sube una pendiente de 5° a 3 m/s. ¿Qué potencia desarrolla?", "subir_una_cuesta", "Potencia", 80 * g * math.sin(math.radians(5)) * 3),
    ("¿Cuánto tarda el eco en volver de una pared a 170 m?", "eco", "Tiempo en ir y volver", 1),
    ("Grito y oigo el eco a los 3 s. ¿A qué distancia está la montaña?", "eco", "Distancia hasta donde rebota", 510),
    ("Una batería de 5000 mAh a 3,7 V. ¿Cuánta energía guarda?", "bateria", "Energía que guarda", 18.5),
    ("¿Cuánto tarda en cargarse un móvil de 4000 mAh con un cargador de 2 A?", "bateria", "Tiempo en cargarse o en gastarse", 2),
    ("Un paracaidista de 80 kg cae a velocidad constante de 5 m/s. ¿Cuál es la fuerza del aire?", "velocidad_limite", "Fuerza del aire", 80 * g),
    ("¿Qué potencia en dioptrías tiene una lente de 25 cm?", "dioptrias", "Potencia, en dioptrías", 4),
    ("Una persona ve bien hasta 50 cm. ¿Qué gafas necesita?", "gafas_de_miope", "Potencia, en dioptrías", -2),
    ("¿Cuántas moléculas hay en 18 g de agua?", "moleculas_de_una_masa", "Moléculas", 18 / 18.015 * 6.02214076e23),
    ("Calcula la velocidad de escape de la Luna", "planeta", "Velocidad de escape", math.sqrt(2 * G * 7.346e22 / 1.7374e6)),
    ("Una pelota de 0,5 kg choca a 4 m/s contra otra igual en reposo y quedan pegadas. ¿Con qué velocidad se mueven?", "choque_pegados", "Velocidad final", 2),
    ("Un transformador tiene 1000 espiras en el primario y 50 en el secundario. Si la entrada es 230 V, ¿cuál es la salida?", "transformador", "Tensión del secundario", 11.5),
    ("¿Cuánto tarda la luz del Sol en llegar a la Tierra?", "mru", "Tiempo", 1.495978707e11 / 299792458),
    ("Calcula el trabajo para subir 10 kg a 3 m de altura", "elevar", "Trabajo", 294),
    # una cuerda sujeta por los extremos vibra con λ = 2L: antes se tomaba λ = L y salía la mitad
    ("Una cuerda de guitarra de 65 cm vibra a 330 Hz. ¿Cuál es la velocidad de la onda?", "cuerda_sujeta", "Velocidad de la onda", 2 * 0.65 * 330),
    ("¿Cuánta masa se convierte en energía para dar 1 kWh?", "masa_energia", "Masa", 3.6e6 / 299792458 ** 2),
    ("¿Qué porcentaje de un iceberg está bajo el agua?", "flotacion", "Parte que queda sumergida", 917 / 1025),
])
def test_leido_y_resuelto(text, topic, name, value):
    case, rows = _read(text)
    assert case == topic
    assert rows[name] == pytest.approx(value, rel=2e-5)


YEAR = 31557600


@pytest.mark.parametrize(("text", "name", "years"), [
    # antes contestaba 16,7 años: ponía en el reloj de la nave lo que se mide en la Tierra
    ("Una nave viaja a 0,8c. ¿Cuánto dura para ella un viaje de 10 años medido en la Tierra?", "Tiempo en el reloj que viaja", 6),
    ("Una nave viaja a 0,8c durante 10 años medidos desde la Tierra. ¿Cuánto tiempo pasa para los tripulantes?", "Tiempo en el reloj que viaja", 6),
    ("Un astronauta viaja a 0,6c durante 4 años según su reloj. ¿Cuánto tiempo pasa en la Tierra?", "Tiempo en el reloj que se queda", 5),
])
def test_el_reloj_que_viaja_marca_menos(text, name, years):
    assert _read(text)[1][name] == pytest.approx(years * YEAR, rel=1e-4)


@pytest.mark.parametrize("text", [
    "Un coche sube una cuesta a 72 km/h. ¿Qué potencia necesita?",                       # sin masa ni pendiente
    "Un coche de 1000 kg sube una cuesta a 72 km/h. ¿Qué potencia necesita?",
    "Un niño de 30 kg está en un balancín. ¿A qué distancia debe sentarse uno de 40 kg?",
    "Una persona ve bien a partir de 1 m. ¿Qué gafas necesita?",                          # eso es otra cosa: no ve de cerca
    "¿Cuántas moléculas hay en 18 g de azúcar?",                                         # la masa molar no se da
])
def test_sin_datos_no_se_inventa(text):
    assert Q.by_topic(text) is None


@pytest.mark.parametrize("topic", ["momento_de_una_fuerza", "balancin", "energia_de_giro", "autonomia", "subir_una_cuesta", "giro_que_se_cierra", "eco", "bateria", "velocidad_limite", "dioptrias", "gafas_de_miope", "moleculas_de_una_masa"])
def test_los_ejemplos_se_resuelven(topic):
    assert P.solve("despeje_de_formulas", P.datos("despeje_de_formulas", topic), topic).seal["id"] == "ok"
