# SPDX-License-Identifier: MIT
"""Enunciados que se resuelven con las fórmulas de un tema. Lo esperado se calcula aquí con la fórmula despejada a mano."""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.physics_phrases import by_topic

G, C, H, E, ME, MP, MT, RT = 6.6743e-11, 299792458.0, 6.62607015e-34, 1.602176634e-19, 9.1093837015e-31, 1.67262192369e-27, 5.9722e24, 6.371e6

FRASES = [
    ("Un coche que va a 90 km/h frena con una aceleración de 5 m/s². ¿Qué distancia recorre hasta pararse?", "mrua", 62.5),
    ("Un coche pasa de 36 km/h a 108 km/h en 5 s. ¿Cuál es su aceleración?", "mrua", 4.0),
    ("Un tren tarda 2 h en recorrer 180 km. ¿Cuál es su velocidad media?", "mru", 25.0),
    ("La luz del Sol tarda 500 s en llegar a la Tierra. ¿A qué distancia está?", "mru", 500 * C),
    ("Desde una torre de 45 m se deja caer una piedra. ¿Con qué velocidad llega al suelo?", "caida", math.sqrt(2 * 9.8 * 45)),
    ("¿Con qué ángulo hay que lanzar un proyectil a 50 m/s para que el alcance sea 200 m?", "parabolico", math.degrees(math.asin(200 * 9.8 / 2500)) / 2),
    ("Un coche de 1000 kg toma una curva de 50 m de radio a 72 km/h. ¿Qué fuerza centrípeta actúa?", "circular", 8000.0),
    ("Una rueda de 30 cm de radio gira a 120 rpm. ¿Cuál es la velocidad de un punto del borde?", "circular", 1.2 * math.pi),
    ("Un cuerpo de 2 kg a 3 m/s choca y se queda pegado a otro de 4 kg en reposo. Velocidad final", "choque_pegados", 1.0),
    ("Dos bolas de 1 kg y 3 kg van a 8 m/s y 2 m/s en sentidos opuestos, chocan y quedan unidas. ¿Cuál es la velocidad después del choque?", "choque_pegados", 0.5),
    ("Una pelota de 200 g llega a la pared a 15 m/s y rebota a 10 m/s. ¿Qué impulso recibe?", "impulso", -5.0),
    ("Una fuerza de 200 N arrastra una caja de 30 kg a velocidad constante. ¿Cuál es el coeficiente de rozamiento?", "rozamiento", 200 / (30 * 9.8)),
    ("¿Cuánto pesa en la Luna una persona de 70 kg?", "peso", 113.4),
    ("¿Qué longitud debe tener un péndulo para que su periodo sea de 2 s?", "pendulo", 9.8 / math.pi**2),
    ("Un satélite de 500 kg gira alrededor de la Tierra en una órbita de radio 7000 km. Calcula su velocidad", "orbita", math.sqrt(G * MT / 7e6)),
    ("La estación espacial orbita a 400 km de altura. ¿Cuánto tarda en dar una vuelta?", "orbita", 2 * math.pi * math.sqrt((RT + 4e5) ** 3 / (G * MT))),
    ("La gravedad en la superficie de un planeta de 4000 km de radio es 6 m/s². ¿Cuál es su masa?", "planeta", 6 * 16e12 / G),
    ("Calcula la fuerza con que se atraen dos masas de 1000 kg separadas 2 m", "atraccion", G * 1e6 / 4),
    ("Dos cargas de 2 µC y -3 µC están separadas 10 cm. Calcula la fuerza entre ellas", "coulomb", -8.9875517923e9 * 6e-10),
    ("Una bombilla de 60 W se conecta a 230 V. ¿Qué intensidad circula?", "ohm", 60 / 230),
    ("Calcula el campo magnético a 5 cm de un hilo recto por el que pasan 10 A", "hilo_campo", 4e-5),
    ("Un protón entra con una velocidad de 10^6 m/s perpendicular a un campo magnético de 0,2 T. Radio de la trayectoria", "giro_magnetico", MP * 1e6 / (E * 0.2)),
    ("El trabajo de extracción de un metal es 4 eV. ¿Cuál es la longitud de onda umbral?", "fotoelectrico", H * C / (4 * E) * 1e9),
    ("¿Qué longitud de onda de De Broglie tiene un electrón a 10^6 m/s?", "broglie", H / (ME * 1e6)),
    ("Un tren viaja a 0,8c. ¿Cuánto mide para un observador en reposo si su longitud propia es 100 m?", "relatividad", 60.0),
    ("Una nave viaja a 0,6c. Si para sus tripulantes pasan 4 años, ¿cuánto tiempo pasa en la Tierra?", "relatividad", 5 * 365.25 * 86400),
    ("La semivida del carbono 14 es 5730 años. ¿Qué edad tiene una muestra con el 25% del carbono inicial?", "radiactividad", 11460 * 365.25 * 86400),
    ("Una muestra radiactiva se reduce de 800 g a 100 g en 15 días. ¿Cuál es su periodo de semidesintegración?", "radiactividad", 5 * 86400.0),
    ("La constante de desintegración de un isótopo es 0,1 1/día. ¿Cuál es su vida media?", "radiactividad", 864000.0),
    ("Un sonido tiene una intensidad de 10^-5 W/m². ¿Cuántos decibelios son?", "sonido", 70.0),
    ("¿Cuánto calor hace falta para calentar 2 kg de agua de 20 a 80 °C?", "calor", 2 * 4180 * 60),
    ("Un microondas de 800 W calienta 200 g de agua de 20 °C a 100 °C. ¿Cuánto tarda?", "calor", 0.2 * 4180 * 80 / 800),
    ("Un gas a 1 atm ocupa 5 L. ¿Qué presión tendrá si se comprime hasta 2 L a temperatura constante?", "gas_misma_temperatura", 2.5 * 101325),
    ("Un neumático tiene una presión de 2 atm a 20 °C. ¿Qué presión tendrá a 50 °C si no cambia de volumen?", "gas_mismo_volumen", 202650 * 323.15 / 293.15),
    ("Un gas a 27 °C ocupa 3 L a 1 atm. ¿Qué volumen ocupará a 127 °C y 2 atm?", "gas_dos_estados", 0.003 * 400.15 / 300.15 / 2),
    ("Una máquina térmica trabaja entre 500 K y 300 K. Rendimiento máximo", "carnot", 0.4),
    ("Por una tubería de 4 cm de diámetro circula agua a 2 m/s. Si se estrecha a 2 cm, ¿qué velocidad lleva en la parte estrecha?", "caudal", 8.0),
]


@pytest.mark.parametrize("frase, tema, valor", FRASES)
def test_se_contesta_lo_que_se_pregunta(frase, tema, valor):
    r = by_topic(frase)
    assert r and r.case == tema and not r.missing and not r.spare
    s = P.solve(r.op, r.entry, r.case)
    fila = next(x for x in s.rows if x.key == r.entry["pide"])
    assert fila.value == pytest.approx(valor, rel=2e-5) and s.seal["id"] == "ok"
    assert (r.op, r.case) in {(x.op, x.case) for x in D.detect(frase)[:2]}      # delante, o detrás de otra que dice lo mismo


@pytest.mark.parametrize("frase", [
    "Se lanza horizontalmente una pelota a 10 m/s desde 20 m de altura. ¿Cuánto tarda en caer?",
    "Se lanza una pelota hacia arriba a 10 m/s desde un edificio de 30 m. ¿Con qué velocidad llega al suelo?",
    "Un ascensor de 800 kg sube con aceleración 1 m/s². ¿Qué tensión tiene el cable?",
    "Dos resistencias de 3 Ω y 6 Ω en paralelo a 12 V. ¿Qué corriente circula?",
    "Se mezclan 2 kg de agua a 80 °C con 3 kg a 20 °C. ¿Qué temperatura final?",
    "Un coche va a 100 km/h y el conductor tarda 0,5 s en reaccionar antes de frenar a 6 m/s². ¿Qué distancia recorre?",
    "Un tren de 200 m cruza un túnel de 800 m a 72 km/h. ¿Cuánto tarda?",
    "Un coche de 900 kg que va a 20 m/s frena por el rozamiento con coeficiente 0,5. ¿Qué distancia recorre hasta parar?",
    "El oído recibe 60 dB de una máquina. ¿Cuántos dB hay con dos máquinas iguales?",
    "Un cuerpo de 3 kg cae desde 10 m. ¿Con qué energía cinética llega al suelo?",
    "Un coche acelera. ¿Qué distancia recorre?", "Un péndulo de 1 m", "¿Qué hay de comer?", ""])
def test_si_no_basta_con_esas_formulas_no_se_propone(frase):
    assert by_topic(frase) is None


def test_lo_que_se_supone_se_dice():
    r = by_topic("Se deja caer una piedra desde 80 m. ¿Cuánto tarda en llegar al suelo?")
    assert {t.text for t in r.taken} == {"80 m", "se deja caer", "la gravedad en la Tierra"}


def test_unos_datos_imposibles_llegan_al_motor_para_que_lo_diga():
    r = by_topic("¿Con qué ángulo hay que lanzar un proyectil a 20 m/s para que el alcance sea 60 m?")
    with pytest.raises(ValueError, match="ningún valor de ángulo"):
        P.solve(r.op, r.entry, r.case)


@pytest.mark.parametrize("texto, valores", [
    ("a 10^6 m/s", [(1e6, "m/s")]), ("de 10⁻⁵ W/m²", [(1e-5, "W/m²")]), ("de 20 a 80 °C", [(20, "°C"), (80, "°C")]),
    ("de 10, 20 y 30 Ω", [(10, "Ω"), (20, "Ω"), (30, "Ω")]), ("rozamiento 0,2 y 5 kg", [(0.2, ""), (5, "kg")])])
def test_las_cantidades(texto, valores):
    assert [(a.value, a.unit) for a in D.amounts(texto)] == [(pytest.approx(x), u) for x, u in valores]
