# SPDX-License-Identifier: MIT
"""Frenos, lupas, condensadores, tubos, hielo, átomos y cosas que giran, leídos y resueltos por el motor. Lo que se espera está hecho aquí, sin el motor."""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D

g = 9.8


def _answer(text: str) -> tuple[str, float]:
    """El caso leído en primer lugar y el valor de lo que se pide."""
    r = D.detect(text)[0]
    s = P.solve(r.op, r.entry, r.case)
    asked = str(r.entry.get("pide", "")).split(",")[0]
    return r.case, next(row.value for row in s.rows if row.key == asked)


@pytest.mark.parametrize(("text", "case", "value"), [
    # lo que daba mal: se leía al revés, o una vuelta en vez de 300
    ("Agua pasa por una tubería de 4 cm de diámetro a 2 m/s y se estrecha a 2 cm. ¿A qué velocidad sale?", "caudal", 8),
    ("Una tubería de sección 20 cm² con agua a 3 m/s se estrecha a 5 cm². ¿Qué velocidad lleva?", "caudal", 12),
    ("Una tubería de 10 cm² con agua a 3 m/s se ensancha a 30 cm². ¿Qué velocidad lleva?", "caudal", 1),
    ("Una tubería de 20 cm² se estrecha a 5 cm² y ahí el agua va a 12 m/s. ¿A qué velocidad entra?", "caudal", 3),
    ("Una rueda da 300 vueltas en 1 minuto. ¿Cuál es su velocidad angular?", "circular", 10 * math.pi),
    ("Un disco da 10 vueltas en 5 s. ¿Qué frecuencia tiene?", "circular", 2),
    ("Un disco tarda 5 s en dar 10 vueltas. ¿Cuál es su periodo?", "circular", 0.5),
    ("Una noria de 20 m de radio da 3 vueltas en 2 minutos. ¿A qué velocidad va una cabina?", "circular", math.pi),
    ("Un objeto está a 20 cm de una lente divergente de 10 cm. ¿Dónde está la imagen?", "lente", -1 / 15),
    # lo que no se leía
    ("¿Cuál es la longitud de onda de una onda de 100 MHz?", "onda", 2.99792458),
    ("El sonido tarda 3 s en llegar. ¿A qué distancia cayó el rayo?", "mru", 1020),
    ("Lanzo una piedra hacia arriba a 20 m/s. ¿Qué altura alcanza?", "subida", 400 / (2 * g)),
    ("Un avión despega a 80 m/s tras recorrer 1200 m. ¿Cuál fue su aceleración?", "mrua", 80 ** 2 / 2400),
    ("¿A qué distancia del Sol tarda un planeta 8 años en dar la vuelta?", "orbita", 4 * 1.496e11),              # tercera ley: 8^(2/3) = 4 unidades astronómicas
    ("Un barco de 2000 kg flota en el mar. ¿Qué volumen está sumergido?", "agua_que_desplaza", 2000 / 1025),
    ("Una cuerda de 2 m y 10 g está tensa con 50 N. ¿A qué velocidad viaja una onda?", "cuerda_sujeta", 100),
    ("Un coche de 1200 kg frena de 90 km/h a 0 en 50 m. ¿Qué fuerza hacen los frenos?", "atravesar_y_frenar", 1200 * 25 ** 2 / 100),
    ("Un camión de 10 t que va a 72 km/h se detiene en 5 s. ¿Qué fuerza media ejercen los frenos?", "atravesar_y_frenar", 40000),
    ("Una lupa de 5 cm de focal. Pongo un sello a 3 cm. ¿Cuánto aumenta?", "lupa", 2.5),
    ("¿Cuánto aumenta una lupa de 20 dioptrías?", "lupa", 5),
    ("Dos condensadores de 4 y 6 µF en serie. ¿Cuál es la capacidad total?", "dos_condensadores_serie", 2.4e-6),
    ("Dos condensadores de 4 y 6 µF en paralelo. ¿Cuál es la capacidad total?", "dos_condensadores_paralelo", 1e-5),
    ("En una prensa hidráulica los radios son 2 cm y 20 cm. ¿Qué fuerza levanta 1000 kg?", "prensa_y_peso", 98),
    ("Una prensa hidráulica tiene émbolos de 4 cm y 40 cm de diámetro. ¿Qué fuerza hace falta para levantar 1000 kg?", "prensa_y_peso", 98),
    ("Un patinador gira a 2 vueltas por segundo con los brazos abiertos e inercia 4 kg·m². Al cerrarlos la inercia baja a 1,6. ¿A qué velocidad gira?", "giro_que_se_cierra", 10 * math.pi),
    ("Un motor pasa de 0 a 10 rev/s en 5 s. ¿Cuál es su aceleración angular?", "rueda_que_acelera", 4 * math.pi),
    ("Un disco gira a 2 rev/s y tiene 10 cm de radio. ¿Qué velocidad lleva un punto del borde?", "circular", 0.4 * math.pi),
    ("Una rueda da 300 vueltas completas en 1 minuto. ¿Cuál es su velocidad angular?", "circular", 10 * math.pi),
    ("Una escalera mecánica sube 50 personas de 70000 g por minuto a 6 m de altura. ¿Qué potencia necesita?", "elevar", 50 * 70 * g * 6 / 60),
    ("Un prisma de 60° de vidrio de índice 1,5 está sumergido en agua. Un rayo incide con 40°. ¿Con qué ángulo sale?", "prisma",
     math.degrees(math.asin(1.5 / 1.33 * math.sin(math.radians(60) - math.asin(1.33 / 1.5 * math.sin(math.radians(40))))))),
    ("Un volante gira a 20 rad/s y frena a 2 rad/s². ¿Cuánto tarda en pararse?", "rueda_que_acelera", 10),
    ("Una rueda que gira a 10 rad/s se detiene en 5 s. ¿Cuántas vueltas da?", "rueda_que_acelera", 25 / (2 * math.pi)),
    ("Un volante de 5 kg·m² gira a 300 rpm. ¿Qué energía tiene?", "energia_de_giro", 2.5 * (10 * math.pi) ** 2),
    ("Una cuerda tira de un trineo de 30 kg con 100 N formando 30° con la horizontal. ¿Qué aceleración lleva sin rozamiento?", "tirar_en_angulo", 100 * math.sqrt(3) / 60),
    ("Tiro de una caja de 20 kg con 80 N y un ángulo de 30° con la horizontal. El coeficiente de rozamiento es 0,2. ¿Qué aceleración lleva?", "tirar_en_angulo", (40 * math.sqrt(3) - 0.2 * (20 * g - 40)) / 20),
    ("Un microondas de 800 W calienta 250 g de agua durante 1 minuto. ¿Cuánto sube la temperatura?", "calor", 48000 / (0.25 * 4180)),
    ("¿Cuánto calor hace falta para convertir 500 g de hielo a -5 °C en agua a 10 °C?", "hielo_a_agua", 0.5 * (2090 * 5 + 334000 + 4180 * 10)),
    ("Un gas recibe 300 J de calor y su energía interna aumenta 100 J. ¿Qué trabajo realiza?", "primer_principio", 200),
    ("Un frigorífico tiene un COP de 3 y consume 200 W. ¿Cuánto calor extrae por hora?", "frigorifico", 3 * 200 * 3600),
    ("Luz de 600 nm pasa por dos rendijas separadas 0,2 mm y la pantalla está a 1 m. ¿Qué separación hay entre franjas?", "franjas_de_dos_rendijas", 3e-3),
    ("¿Cuál es el índice de refracción de un medio en el que la luz va a 2·10^8 m/s?", "luz_en_un_medio", 1.49896229),
    ("¿Qué frecuencia tiene un tubo abierto de 1 m en su modo fundamental?", "tubo_abierto", 170),
    ("Un tubo cerrado por un extremo mide 50 cm. ¿Cuál es su frecuencia fundamental?", "tubo_cerrado", 170),
    ("¿Cuántos átomos hay en 10 g de carbono-12?", "atomos_de_un_elemento", 10 / 12 * 6.02214076e23),
    ("Un globo de helio de 2 m³ ¿qué masa puede levantar?", "globo_que_levanta", 2 * (1.2 - 0.166)),
    ("¿Cuál es el peso de un litro de agua?", "peso_de_un_volumen", g),
    ("¿Qué trabajo cuesta mover una carga de 3 µC entre dos puntos con 100 V de diferencia?", "mover_una_carga", 3e-4),
    ("Una columna de mercurio de 76 cm ¿qué presión hace?", "presion_liquido", 13595 * g * 0.76),
])
def test_what_is_asked(text, case, value):
    read, got = _answer(text)
    assert read == case
    assert math.isclose(got, value, rel_tol=2e-3)


def test_the_length_of_a_pendulum():
    r = D.detect("Un péndulo tiene un periodo de 2 s. ¿Cuál es su longitud?")[0]
    assert r.back and math.isclose(r.back.found[0], g / math.pi ** 2, rel_tol=2e-3)


def test_a_diverging_lens_has_a_negative_focal_length():
    """Con el tamaño del objeto y sin la palabra «focal» se resolvía como si fuera convergente: la imagen salía al otro lado, e invertida."""
    text = "Un objeto de 4 cm está a 20 cm de una lente divergente de 10 cm. ¿Dónde está la imagen y qué tamaño tiene?"
    for r in D.detect(text):
        if r.op == "calculadora_lents_primes_i_dioptres":
            assert r.entry["distancia_focal_f_m"] == -0.1
            break
    else:
        pytest.fail("no se lee")


def test_speeding_up_is_not_a_steady_turn():
    """20 vueltas en 4 s partiendo del reposo: 20 = ω·t/2 en vueltas, no 5 vueltas por segundo todo el rato."""
    case, got = _answer("Una rueda da 20 vueltas en 4 s partiendo del reposo. ¿Cuál es su velocidad angular al final?")
    assert case == "rueda_que_acelera" and math.isclose(got, 20 * math.pi, rel_tol=1e-6)


def test_the_direction_is_not_guessed():
    found = D.detect("Lanzo una pelota a 20 m/s. ¿Qué altura alcanza?")      # no dice hacia dónde
    assert not found or found[0].missing
