# SPDX-License-Identifier: MIT
"""Enunciados que se resuelven con las fórmulas de un tema. Lo esperado se calcula aquí con la fórmula despejada a mano."""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.physics_phrases import by_topic

G, C, H, E, ME, MP, MT, RT = 6.6743e-11, 299792458.0, 6.62607015e-34, 1.602176634e-19, 9.1093837015e-31, 1.67262192369e-27, 5.9722e24, 6.371e6


def _sen(grados):
    return math.sin(math.radians(grados))


def _cos(grados):
    return math.cos(math.radians(grados))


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
    ("Un planeta tiene un diámetro de 12000 km y una densidad de 5 g/cm³. Calcule la gravedad en su superficie.", "planeta", 4 * math.pi * G * 5000 * 6e6 / 3),
    ("Un objeto se coloca a 90 cm de una pantalla. A 60 cm del objeto se sitúa una lente. ¿Cuál es la distancia focal de la lente?", "lente", 0.2),
    ("Se quiere proyectar un objeto sobre una pantalla que está a 4 m del objeto, con una imagen invertida y el triple de grande. ¿A qué distancia del objeto hay que poner la lente?", "lente", 1.0),
    ("Un satélite de 500 kg gira en órbita a 400 km de altura sobre la Tierra. Calcula sus energías cinética y potencial.", "orbita", G * MT * 250 / (RT + 4e5)),
    ("La actividad de una muestra de 2 mg de radio es la que se pide. El periodo de semidesintegración es de 1600 años y la masa molar 226 g/mol. Calcula la actividad.", "actividad", math.log(2) / (1600 * 365.25 * 86400) * 2e-3 / 226 * 6.02214076e23),
    ("Dos lentes convergentes de 10 cm y 20 cm de distancia focal están separadas 50 cm. Se coloca un objeto a 20 cm a la izquierda de la primera. ¿Dónde se forma la imagen final?", "dos_lentes", 0.6),
    ("Un láser de 633 nm emite 3·10¹⁵ fotones por segundo. Calcula su potencia y la energía emitida en 2 minutos.", "haz_de_fotones", 3e15 * H * C / 633e-9),
    ("Las ondas del mar tienen 20 m de longitud de onda y 5 s de periodo. ¿Cuánto tardan en recorrer 400 m?", "onda", 100.0),
    ("Un gas a 27 °C ocupa 3 L a 1 atm. ¿Qué volumen ocupará a 127 °C y 2 atm?", "gas_dos_estados", 0.003 * 400.15 / 300.15 / 2),
    ("Una máquina térmica trabaja entre 500 K y 300 K. Rendimiento máximo", "carnot", 0.4),
    ("Por una tubería de 4 cm de diámetro circula agua a 2 m/s. Si se estrecha a 2 cm, ¿qué velocidad lleva en la parte estrecha?", "caudal", 8.0),
    ("Desde un acantilado de 45 m de altura se lanza horizontalmente una piedra con una velocidad de 15 m/s. ¿A qué distancia de la base cae?", "horizontal", 15 * math.sqrt(90 / 9.8)),
    ("Una pelota rueda por una mesa de 0,8 m de altura y sale horizontalmente a 2 m/s. ¿Con qué velocidad llega al suelo?", "horizontal", math.sqrt(4 + 2 * 9.8 * 0.8)),
    ("Un esquiador baja por una pendiente de 20° con un coeficiente de rozamiento de 0,05. ¿Qué aceleración tiene?", "plano_inclinado", 9.8 * (_sen(20) - 0.05 * _cos(20))),
    ("Una caja desciende por una rampa de 5 m de longitud inclinada 30° sin rozamiento partiendo del reposo. ¿Con qué velocidad llega al final?", "plano_inclinado", 7.0),
    ("Un cuerpo de 3 kg cae desde 10 m. ¿Con qué energía cinética llega al suelo?", "energia_al_caer", 294.0),
    ("Se lanza una pelota hacia arriba a 10 m/s desde un edificio de 30 m. ¿Con qué velocidad llega al suelo?", "energia_al_caer", math.sqrt(100 + 60 * 9.8)),
    ("Una vagoneta de montaña rusa parte del reposo desde 30 m de altura. ¿Qué velocidad lleva cuando está a 10 m del suelo?", "energia_al_caer", math.sqrt(40 * 9.8)),
    ("Dos trenes separados 300 km van uno hacia el otro a 90 km/h y 60 km/h. ¿Cuánto tardan en encontrarse?", "encuentro", 7200.0),
    ("Un coche va a 90 km/h y el conductor tarda 0,5 s en reaccionar antes de frenar a 6 m/s². ¿Qué distancia recorre?", "reaccion_y_frenada", 12.5 + 625 / 12),
    ("Un ascensor de 800 kg sube con aceleración 1 m/s². ¿Qué tensión tiene el cable?", "ascensor", 8640.0),
    ("Una persona de 70 kg está en un ascensor que baja con una aceleración de 2 m/s². ¿Qué marca la báscula?", "ascensor", 546.0),
    ("Un ascensor de 500 kg sube frenando a 1,5 m/s². ¿Cuál es la tensión del cable?", "ascensor", 4150.0),
    ("Un ascensor de 500 kg baja y frena a 1,5 m/s². ¿Cuál es la tensión del cable?", "ascensor", 5650.0),
    ("Una bola de 1 kg a 4 m/s choca elásticamente contra otra de 1 kg que viene en sentido contrario a 2 m/s. ¿Qué velocidad tienen después?", "choque_elastico", -2.0),
    ("De un muelle se cuelga un cuerpo de 500 g y se alarga 10 cm. ¿Cuál es la constante del muelle?", "muelle_colgado", 49.0),
    ("Un corcho de densidad 240 kg/m³ flota en aceite de 900 kg/m³. ¿Qué fracción asoma?", "flotacion", 11 / 15),
    ("Se mezclan 2 kg de agua a 80 °C con 3 kg a 20 °C. ¿Qué temperatura final?", "mezcla", 44.0),
    ("Se echan 200 g de aluminio a 100 °C en 500 g de agua a 20 °C. ¿Cuál es la temperatura de equilibrio?", "mezcla", (0.2 * 897 * 100 + 0.5 * 4180 * 20) / (0.2 * 897 + 0.5 * 4180)),
    ("Un trozo de metal de 100 g a 100 °C se echa en 200 g de agua a 20 °C y la temperatura de equilibrio es 24 °C. ¿Cuál es el calor específico del metal?", "mezcla", 440.0),
    ("Dos resistencias de 3 Ω y 6 Ω en paralelo a 12 V. ¿Qué corriente circula?", "dos_resistencias_paralelo", 6.0),
    ("Dos resistencias de 4 Ω y 12 Ω se conectan en serie a una pila de 8 V. ¿Qué intensidad circula?", "dos_resistencias_serie", 0.5),
    ("Un condensador de 2 µF se carga con una pila de 10 V a través de 1 MΩ. ¿Qué tensión tiene el condensador al cabo de 3 s?", "carga_rc", 10 * (1 - math.exp(-1.5))),
    ("Una espira de 200 cm² está en un campo que pasa de 0,1 T a 0,5 T en 0,2 s. ¿Qué fem se induce?", "induccion_de_a", -0.04),
    ("La luz pasa del aire al agua (n=1,33) con un ángulo de 45°. Ángulo de refracción", "refraccion", math.degrees(math.asin(_sen(45) / 1.33))),
    ("Un rayo pasa del agua al aire con un ángulo de incidencia de 40°. ¿Cuál es el ángulo de refracción?", "refraccion", math.degrees(math.asin(_sen(40) * 1.33))),
    ("Un rayo de luz incide desde el aire sobre un vidrio de índice de refracción 1,5 con un ángulo de incidencia de 30°. Calcula el ángulo de refracción", "refraccion", math.degrees(math.asin(1 / 3))),
    ("Una fibra óptica tiene un núcleo de índice 1,48 y un revestimiento de índice 1,45. ¿Cuál es el ángulo crítico?", "angulo_limite", math.degrees(math.asin(1.45 / 1.48))),
    ("Un objeto de 2 cm está a 30 cm de una lente convergente de 10 cm de focal. ¿Dónde se forma la imagen?", "lente", 0.15),
    ("Una lente divergente de 20 cm de distancia focal tiene un objeto a 30 cm. ¿Dónde se forma la imagen?", "lente", -0.12),
    ("Una ambulancia se acerca a 30 m/s emitiendo a 700 Hz. ¿Qué frecuencia se oye?", "doppler", 700 * 340 / 310),
    ("Un coche de policía se aleja a 90 km/h con una sirena de 1000 Hz. La velocidad del sonido es 343 m/s. ¿Qué frecuencia percibe un observador en reposo?", "doppler", 1000 * 343 / 368),
    ("Un observador se aleja a 10 m/s de una campana en reposo que emite a 440 Hz. ¿Qué frecuencia oye?", "doppler", 440 * 330 / 340),
    ("Un láser de 5 mW emite luz de 633 nm. ¿Cuántos fotones emite por segundo?", "haz_de_fotones", 5e-3 * 633e-9 / (H * C)),
    ("¿Cuánto se tarda en calentar 1 L de agua de 20 °C a 100 °C con 2000 W?", "calor", 167.2),
    # el lado de una espira cuadrada no es su radio
    ("Una espira cuadrada de 10 cm de lado gira a 50 Hz en un campo magnético de 0,2 T. ¿Cuál es la fuerza electromotriz máxima?", "alternador", 0.2 * 0.01 * 100 * math.pi),
    ("Una espira rectangular de 10 cm por 20 cm gira a 50 Hz en un campo magnético de 0,2 T. ¿Cuál es la fuerza electromotriz máxima?", "alternador", 0.2 * 0.02 * 100 * math.pi),
    ("Un conductor cuadrado de 2 mm de lado y 10 m de largo tiene una resistividad de 1,7·10⁻⁸ Ω·m. ¿Qué resistencia tiene?", "hilo_resistivo", 0.0425),
    ("A 10 m de un altavoz el nivel es de 80 dB. ¿Qué nivel hay a 100 m?", "sonidos_iguales", 60),
    ("El nivel de una sirena a 5 m es de 90 dB. ¿A qué distancia baja a 60 dB?", "sonidos_iguales", 5 * 10**1.5),
    ("La actividad de una muestra es de 8000 Bq a las 2 h y de 2000 Bq a las 6 h. ¿Cuál es su periodo de semidesintegración?", "actividad_dos_medidas", 7200),
    ("Un satélite describe una órbita elíptica. En el perigeo está a 7000 km del centro de la Tierra y lleva 9 km/s. ¿Qué velocidad lleva en el apogeo?", "orbita_eliptica", 2 * 6.6743e-11 * 5.9722e24 / (7e6 * 9000) - 9000),
    ("Una lente da de un objeto situado a 20 cm de la lente una imagen a 30 cm. Después el objeto se acerca hasta 15 cm de la lente. ¿Dónde está la imagen ahora?", "lente_dos_posiciones", 0.6),
    ("Un rayo pasa del aire a una lámina de vidrio de índice 1,5 y 4 cm de espesor con un ángulo de incidencia de 45°. ¿Cuánto tarda en atravesarla?", "lamina", 0.04 * 1.5 / math.sqrt(1 - 0.5 / 2.25) / 299792458),
    ("Un tímpano de 0,5 cm² de superficie recibe un sonido de 60 dB. ¿Qué potencia recibe?", "sonido", 5e-11),
    ("A un paciente de 60 kg se le ponen 2 MBq/kg de un isótopo con un periodo de semidesintegración de 6 h. ¿Qué actividad recibe?", "actividad", 1.2e8),
]


@pytest.mark.parametrize("frase, tema, valor", FRASES)
def test_se_contesta_lo_que_se_pregunta(frase, tema, valor):
    r = by_topic(frase)
    assert r and r.case == tema and not r.missing and not r.spare
    s = P.solve(r.op, r.entry, r.case)
    fila = next(x for x in s.rows if x.key == r.entry["pide"].split(",")[0])
    assert fila.value == pytest.approx(valor, rel=2e-5) and s.seal["id"] == "ok"
    assert (r.op, r.case) in {(x.op, x.case) for x in D.detect(frase)[:2]}      # delante, o detrás de otra que dice lo mismo


@pytest.mark.parametrize("frase", [
    "Un fotón tiene una longitud de onda de 500 nm. Calcula su energía y la masa del electrón que arranca.",       # lo segundo no se sabe
    "Un péndulo de 1 m se suelta desde 10°. ¿Qué velocidad lleva abajo?",
    "Un tren de 200 m cruza un túnel de 800 m a 72 km/h. ¿Cuánto tiempo está completamente dentro del túnel?",
    "Un coche de 900 kg que va a 20 m/s frena por el rozamiento al subir una cuesta con coeficiente 0,5. ¿Qué distancia recorre hasta parar?",
    "El oído recibe 60 dB de una máquina. ¿Cuántos dB hay con dos máquinas iguales?",
    "Una lente forma una imagen a 60 cm de un objeto situado a 20 cm de la lente. ¿Cuál es la distancia focal?",
    "Un coche sube una cuesta de 10° a 20 m/s con el motor apagado. ¿Qué distancia recorre?",
    "¿Qué fuerza hay que hacer para subir un cuerpo de 10 kg por un plano de 30° sin rozamiento?",
    "Una ambulancia que emite a 700 Hz se acerca a 30 m/s y luego se aleja. ¿Qué frecuencia se oye?",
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


def test_si_se_piden_dos_cosas_van_las_dos_delante():
    r = by_topic("Un cuerpo de 4 kg se desliza por un plano inclinado de 25° con coeficiente de rozamiento 0,1. Calcula la fuerza normal y la fuerza de rozamiento")
    assert [k.name for k in P.solve(r.op, r.entry, r.case).kpis][:2] == ["Fuerza normal", "Fuerza de rozamiento"]


def test_un_resultado_igual_a_un_dato_se_ve():
    """Dos bolas iguales se cambian las velocidades: los resultados valen lo mismo que los datos y desaparecían de la respuesta."""
    r = by_topic("Una bola de 1 kg a 4 m/s choca elásticamente contra otra de 1 kg que va a 2 m/s. ¿Qué velocidad tienen después?")
    assert [k.value for k in P.solve(r.op, r.entry, r.case).kpis] == [2.0, 4.0]


def test_un_dato_que_no_es_del_tema_se_deja_y_se_dice():
    r = by_topic("Una cuerda de 3 kg vibra con una onda de 20 Hz y 2 m de longitud de onda. Calcula la velocidad de la onda.")
    assert r.case == "onda" and r.spare == ("3 kg",)


def test_los_datos_del_final_no_son_la_pregunta():
    r = by_topic("Un satélite de 150 kg está en una órbita a 1200 km de altura sobre la Tierra. Determine: La energía cinética. Datos: Masa de la Tierra, M_T = 5,97·10²⁴ kg; Radio de la Tierra, R_T = 6,37·10⁶ m.")
    assert r.entry["pide"] == "energia_cinetica_J" and 6.37e6 in [t.value for t in r.taken]


@pytest.mark.parametrize("texto, valores", [
    ("una pulsación de π/2 rad s⁻¹", [(1.5707963, "rad/s")]), ("ω = 3π/2 rad/s", [(4.712389, "rad/s")]), ("k = π m⁻¹", [(3.1415927, "1/m")]), ("4 pi rad/s", [(12.566371, "rad/s")]),
    ("μ₀ = 4π·10⁻⁷ N A⁻²", [(1.2566371e-6, "N/A²")]), ("A = π·r² con r = 2 m", [(2.0, "m")])])
def test_los_numeros_con_pi(texto, valores):
    """«π/2 rad/s» se leía como 2 rad/s."""
    assert [(a.value, a.unit) for a in D.amounts(texto)] == [(pytest.approx(x), u) for x, u in valores]


@pytest.mark.parametrize("texto, sale", [
    ("un plano inclinado 30º", "un plano inclinado 30°"), ("agua a 20 ºC", "agua a 20 °C"), ("está a 30 º C", "está a 30 °C"), ("un ángulo de 5º", "un ángulo de 5°"),
    ("el 2º objeto de 3 kg", "el 2º objeto de 3 kg"), ("en el 3º segundo", "en el 3º segundo")])
def test_los_grados_escritos_con_la_letra_volada(texto, sale):
    assert D.degrees(texto) == sale


def test_un_solenoide_de_tantos_centimetros():
    r = by_topic("Un solenoide de 20 cm tiene 400 vueltas. ¿Qué intensidad hace falta para tener un campo de 5 mT?")
    assert P.solve(r.op, r.entry, r.case).kpis[0].value == pytest.approx(5e-3 * 0.2 / (4e-7 * 3.14159265 * 400), rel=1e-6)


@pytest.mark.parametrize("texto, primero", [
    ("Un rayo de luz incide con un ángulo de 50º sobre una cara de un prisma de vidrio de índice 1,66 y ángulo 60º. Calcula el ángulo con que sale por la otra cara.", 63.17),
    ("Un prisma de 45° tiene un índice de refracción de 1,5. Un rayo entra desde el aire con un ángulo de incidencia de 30°. ¿Con qué ángulo emerge?", 40.27),
    ("Un prisma de 60° e índice 1,66 está en el aire. ¿Con qué ángulo debe incidir el rayo para que no salga por la otra cara?", 40.35)])
def test_prismas(texto, primero):
    r = by_topic(texto)
    assert P.solve(r.op, r.entry, r.case).kpis[0].value == pytest.approx(primero, abs=0.01)


@pytest.mark.parametrize("texto", ["Un prisma de ángulo 60° sumergido en agua tiene una desviación mínima de 20°. ¿Cuál es su índice?",
                                   "Un prisma de 60° de vidrio de índice 1,5 está sumergido en agua. Un rayo incide con 40°. ¿Con qué ángulo sale?"])
def test_prismas_que_no_son_de_este_tema(texto):
    assert by_topic(texto) is None


def test_si_el_rayo_no_sale_del_prisma_se_dice():
    r = by_topic("Un rayo incide perpendicularmente a la cara de un prisma de índice 2,5 cuyo ángulo es de 30°. ¿Con qué ángulo sale?")
    with pytest.raises(ValueError, match="no sale por la segunda cara, se refleja entero"):
        P.solve(r.op, r.entry, r.case)
