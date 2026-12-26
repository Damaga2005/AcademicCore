# SPDX-License-Identifier: MIT
"""Otros dos exámenes oficiales de acceso a la universidad de Madrid, del enunciado a la respuesta, por la lectura de enunciados de Física.

Fuente: Universidades Públicas de la Comunidad de Madrid, prueba de acceso, materia Física, con sus «SOLUCIONES» publicadas por la UCM
(consultados el 2026-12-25; en los PDF se pierden los exponentes al copiar, aquí van como exponentes):

- curso 2022-23: https://www.ucm.es/file/fisica-9
- curso 2024-25: https://www.ucm.es/file/fisica-19

Se pasaron primero sin tocar nada: de 39 apartados salió bien 1 y mal 1, y en 2 se dijo «no hay solución» sin ser verdad. Las reglas se
ampliaron después mirándolos, así que lo que coincide aquí no dice cuántos enunciados nuevos se leerían. Mismas normas y misma tolerancia
(1 %) que en ``test_physics_validacion_oficial_evau_madrid.py``; donde es otra se dice por qué.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application.physics_phrases import by_topic
from academic_core.domain.circuits.physics.formulas_por_tema import temas
from academic_core.domain.circuits.physics.unidades import convertir
from academic_core.errors import ValidationError

CURSO_2022_23 = {
    "A1": ("El astronauta Rocannon se ha situado en una órbita circular de 4,36 h de período alrededor de Fomalhaut II, un planeta de 4·10²³ kg de masa y 5000 km de radio. {} Dato: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻².",
           "Obtenga la altura de la órbita sobre la superficie de Fomalhaut II.",
           "Rocannon dispone de 1,5·10¹⁰ J para escapar de Fomalhaut II desde la órbita en que se halla. Determine el valor máximo que puede tener la masa conjunta de Rocannon y su nave para lograr escapar con esa energía."),
    "A2": ("Una onda armónica transversal se propaga en una cuerda tensa en el sentido positivo del eje x, con una velocidad de 20 m s⁻¹. Sabiendo que el punto situado en x = 0,5 m oscila siguiendo la ley y(t) = 2,5 cos(10πt) cm, donde t está en s, determine: {}",
           "La longitud de onda y el desfase inicial.",
           "La velocidad y aceleración máximas de oscilación de un punto cualquiera de la cuerda."),
    "A3": ("Una espira cuadrada gira con un período de 0,5 s en presencia de un campo magnético uniforme de 400 mT perpendicular al eje de giro. Sabiendo que en el instante inicial su flujo magnético es máximo e igual a 1,6·10⁻² T m², determine: {}",
           "La longitud del lado de la espira y la expresión del flujo magnético que atraviesa la espira en función del tiempo.",
           "La expresión de la fuerza electromotriz (fem) inducida en función del tiempo y su valor en t = 1 s."),
    "A4": ("A una distancia de 3 cm a la izquierda de una lente se sitúa un objeto de 2 cm de altura. La imagen es virtual, derecha y tiene una altura de 3 cm (situación A). A continuación, se aleja el objeto de la lente hasta colocarse a 18 cm a la izquierda de la lente, formando una imagen invertida (situación B). {}",
           "Calcule la distancia focal de la lente y dibuje el esquema de rayos en la situación A.",
           "Halle el aumento lateral de la imagen en la situación B y dibuje el esquema de rayos en dicha situación."),
    "A5": ("Una célula fotoeléctrica de magnesio, cuya longitud de onda umbral es de 339 nm, se ilumina con un haz de luz de frecuencia 1,0·10¹⁵ Hz. {} Datos: Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹; Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C; Constante de Planck, h = 6,63·10⁻³⁴ J s; Masa del electrón, m = 9,1·10⁻³¹ kg.",
           "Calcule la energía cinética máxima de los electrones emitidos expresada en eV.",
           "A continuación, la célula se ilumina con un haz de luz de frecuencia desconocida, de manera que los electrones emitidos con la energía cinética máxima tienen una longitud de onda de de Broglie de 0,87 nm. Halle la frecuencia de este segundo haz de luz."),
    "B1": ("Una partícula de masa de 5·10⁴ kg se encuentra fija en el punto (6, 8) cm del plano xy. {} Dato: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻².",
           "Calcule el campo gravitatorio que dicha partícula genera en el origen de coordenadas.",
           "Desde el origen de coordenadas lanzamos una segunda partícula de masa 25 mg con una velocidad de 5 mm s⁻¹ según la dirección que une ambas partículas alejándola de la primera. Obtenga la distancia máxima a la que llegará la segunda partícula con respecto a la primera."),
    "B2": ("Un coro está formado por 12 cantantes, que están dispuestos en una semicircunferencia de radio R. Cada uno de los miembros del coro canta con un mismo nivel de intensidad de 90 dB medido a la distancia de 1 m. Sabiendo que cuando canta el coro entero el nivel de intensidad en el centro de la semicircunferencia es de 88,72 dB, calcule: {} Dato: Intensidad umbral, I₀ = 10⁻¹² W m⁻².",
           "La potencia sonora emitida por cada uno de los cantantes.", "El radio de la semicircunferencia, R."),
    "B3": ("Dos cargas puntuales de -3 µC y +2 µC están situadas en los puntos (-2, 0) m y (3, 0) m del plano xy, respectivamente. Calcule: {} Dato: Constante de Coulomb, K = 9·10⁹ N m² C⁻².",
           "El trabajo que realiza el campo eléctrico para traer una carga de +4 µC desde el infinito al punto (0, 4) m del plano xy.",
           "La fuerza total sobre la carga situada en el punto (0, 4) m ejercida por las otras dos."),
    "B4": ("Un rayo de luz incide horizontalmente desde el aire sobre la cara de un prisma de vidrio con índice de refracción de 1,33. El prisma tiene forma de triángulo rectángulo, con ángulos de 30º y de 60º (ver figura). Determine: {} Dato: Índice de refracción del aire, n_aire = 1.",
           "El ángulo de refracción del rayo del aire al vidrio.", "El ángulo de refracción del vidrio al aire en la cara posterior del prisma."),
    "B5": ("El isótopo del gas noble Radón-222 (²²²Rn) es radiactivo y tiene un período de semidesintegración de 3,82 días. La legislación ambiental limita la radiactividad causada por el ²²²Rn a 300 Bq por metro cúbico. {} Datos: Masa atómica del ²²²Rn, M_222-Rn = 222 u; Número de Avogadro, N_A = 6,02·10²³ mol⁻¹.",
           "Calcule la constante de desintegración del isótopo ²²²Rn y la actividad inicial de 1 mg de ²²²Rn.",
           "Determine la masa máxima de ²²²Rn que puede haber en una habitación de 20 m³ para que no se sobrepase el límite máximo legal de radiactividad."),
}

CURSO_2024_25 = {
    "1": ("La medicina nuclear utiliza diferentes tipos de isótopos para sus aplicaciones diagnósticas y terapéuticas. La elección de los mismos está condicionada por la necesidad de que no sean tóxicos, tengan un tipo de emisión radiactiva idónea, baja energía y período de semidesintegración corto, para que la dosis absorbida sea pequeña. El isótopo más ampliamente utilizado actualmente en los servicios de medicina nuclear es el tecnecio-99, ⁹⁹Tc. Como medida de seguridad, se mide la actividad de una dosis aleatoria de cada lote cada cierto tiempo desde su preparación hasta el momento de inyectársela a un paciente, obteniéndose las siguientes lecturas: Tiempo transcurrido desde la creación de la muestra (h): 4, 16. Actividad (Bq): 3,62·10¹³, 4,90·10¹². {} Datos: Masa atómica del ⁹⁹Tc, M_99Tc = 98,9 u; Número de Avogadro, N_A = 6,02·10²³ mol⁻¹.",
          "Determine el periodo de semidesintegración del isótopo ⁹⁹Tc y la actividad inicial de la muestra.", "Calcule la masa de isótopo presente en la muestra en el instante en que se preparó."),
    "2A": ("Un satélite de masa 300 kg describe una órbita elíptica alrededor de la Tierra. En el punto más cercano de su trayectoria el satélite dista 7000 km de la superficie de la Tierra y lleva una velocidad de 6000 m s⁻¹, con lo que el satélite tiene un periodo de 3,43 horas, calcule: {} Datos: Constante de la Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²; Masa de la Tierra, M_T = 5,97·10²⁴ kg; Radio de la Tierra, R_T = 6,37·10⁶ m.",
           "La energía del satélite y su momento angular.", "La máxima distancia entre el satélite y la Tierra y su velocidad en dicho punto.", "El trabajo que realiza la fuerza gravitatoria cuando el satélite pasa del apogeo al perigeo."),
    "2B": ("Dos partículas puntuales A y B con masas m_A = 5 kg y m_B = 20 kg se encuentran situadas en el origen de coordenadas y en el punto (6, 0) m respectivamente. Si ambas partículas están en reposo, determine: {} Dato: Constante de la Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻².",
           "El campo gravitatorio en el punto (1, 0) m debido a las partículas A y B.", "El punto de equilibrio situado entre las partículas A y B.", "El trabajo realizado por la fuerza gravitatoria para desplazar una partícula de 100 g de masa desde el punto (1, 0) m hasta el punto (2, 0) m."),
    "3A": ("Sean dos cargas puntuales fijas q₁ = 1 µC y q₂ de valor desconocido situadas en los puntos (-2, 0) m y (4, 0) m, respectivamente. {} Dato: Constante de la ley de Coulomb, K = 9·10⁹ N m² C⁻².",
           "Determine el valor de la carga q₂ sabiendo que el campo eléctrico generado por ambas cargas en el punto (0, 2) m únicamente tiene componente según el eje x.", "Calcule el campo eléctrico total en el punto (0, 2) m.", "Si la carga q₂ se deja libre, calcule la velocidad que llevará cuando pase por el origen de coordenadas, si su masa es de 1 g."),
    "3B": ("Una bobina cuadrada formada por 10 espiras de 10 cm de lado posee una resistencia total de 20 Ω. La bobina se coloca perpendicularmente a un campo variable de módulo B(t) = B₀ e^(−t/τ) T (B₀ = 0,5 T, τ = 1 ms). {} Dato: Permeabilidad magnética del vacío, µ₀ = 4π·10⁻⁷ T m A⁻¹.",
           "Calcule para t = 2 ms el flujo magnético que atraviesa la bobina, la fuerza electromotriz inducida y la intensidad que circula por ella.", "A partir de t = 3 ms el campo magnético permanece constante y la bobina comienza a rotar con una velocidad angular ω. Calcule el valor de ω necesario para que la intensidad de corriente máxima que circula por la bobina sea de 5 mA."),
    "4A": ("A 1500 m de la casa de Juan hay una mina a cielo abierto donde se utilizan explosiones para extraer mármol. Con la ayuda de un sonómetro Juan mide el nivel de intensidad sonora de una de estas explosiones, arrojando una lectura de 20 dB. Si consideramos que todas las explosiones son idénticas, determine: {} Dato: Intensidad umbral, I₀ = 1·10⁻¹² W m⁻².",
           "La potencia de dichas explosiones.", "Si el micrófono del sonómetro encargado de medir la onda sonora tiene una superficie de 2 cm², calcule la potencia que ha detectado el micrófono.", "La normativa legal impide que se sobrepasen los 55 dB en las poblaciones urbanas. Sabiendo que la casa más cercana al punto donde se están generando las explosiones está a 50 metros, calcule el número máximo de explosiones que podrían producirse simultáneamente sin sobrepasar el límite legal."),
    "4B": ("Una lámina de vidrio de espesor d y con índice de refracción n_vidrio = 1,55 flota sobre una capa de agua con índice de refracción n_agua = 1,33. Por encima de la lámina de vidrio se encuentra el aire. Cuando un rayo de luz monocromática de frecuencia f = 7·10¹⁴ Hz incide desde el agua hacia la lámina de vidrio con un ángulo de incidencia α = 40° se observa que entre el punto de entrada a la lámina (A) y el de salida (B) hay una distancia horizontal de 2 cm (ver figura). {} Datos: Índice refracción del aire, n_aire = 1; Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹.",
           "Determine las longitudes de onda del rayo en el agua y en el vidrio.", "Halle el espesor del vidrio, d, y el tiempo que tarda el rayo en atravesarlo.", "Calcule el ángulo de incidencia mínimo del rayo sobre la superficie de la interfase agua-vidrio para que la luz no salga al aire."),
}

EXAMENES = {"2022-23": CURSO_2022_23, "2024-25": CURSO_2024_25}

#: (curso, apartado) → {letra del tema o clave: (respuesta oficial, su unidad[, tolerancia relativa])}; de una función del tiempo, su amplitud y el resto
RESUELTOS = {
    ("2022-23", "A1a"): {"h": (501e3, "m")},
    ("2022-23", "A1b"): {"m": (6186.0, "kg")},
    ("2022-23", "A2a"): {"longitud_onda_m": (4.0, "m"), "fase_inicial_rad": (3 * math.pi / 4, "rad")},     # con el seno; con el coseno da la solución π/4, que es la misma onda
    ("2022-23", "A2b"): {"velocidad_transversal_maxima_m_s": (0.79, "m/s"), "aceleracion_transversal_maxima_m_s2": (24.67, "m/s²")},
    ("2022-23", "A3a"): {"l": (0.20, "m"), "flujo_segun_el_tiempo": (0.016, "cos(4π·t) Wb")},
    ("2022-23", "A3b"): {"fem_segun_el_tiempo": (0.2, "sen(4π·t) V"), "e": (0.0, "V")},
    # la solución resta dos energías ya redondeadas (6,63·10⁻¹⁹ − 5,87·10⁻¹⁹ J) y corta en 0,47 eV; sin redondear antes sale 0,478
    ("2022-23", "A5a"): {"Ec": (0.47, "eV", 0.02)},
    ("2022-23", "A5b"): {"f": (1.37e15, "Hz")},
    ("2022-23", "B1a"): {"gravedad_vector_m_s2": ((2.00e-4, 2.67e-4, 0.0), "m/s²")},
    ("2022-23", "B1b"): {"distancia_maxima_m": (0.16, "m")},
    ("2022-23", "B2a"): {"P1": (1.26e-2, "W")},
    ("2022-23", "B2b"): {"r": (4.0, "m")},
    ("2022-23", "B3a"): {"trabajo_del_campo_J": (9.75e-3, "J")},
    ("2022-23", "B5a"): {"k": (2.1e-6, "1/s"), "A": (5.69e12, "Bq")},
    ("2022-23", "B5b"): {"m": (1.05e-15, "kg")},
    ("2024-25", "1a"): {"T": (14.97e3, "s"), "A0": (7.05e13, "Bq")},
    ("2024-25", "1b"): {"m0": (2.50e-7, "kg")},
    ("2024-25", "2Ba"): {"gravedad_vector_m_s2": ((-2.80e-10, 0.0, 0.0), "m/s²")},
    ("2024-25", "2Bb"): {"punto_de_equilibrio_m": ((2.0, 0.0, 0.0), "m")},
    ("2024-25", "2Bc"): {"trabajo_del_campo_J": (-1.00e-11, "J")},
    ("2024-25", "3Aa"): {"carga_desconocida_C": (-3.95e-6, "C")},
    ("2024-25", "3Ba"): {"F": (6.77e-3, "Wb"), "e": (6.77, "V"), "I": (0.34, "A")},
    ("2024-25", "3Bb"): {"w": (40.17, "rad/s")},
    ("2024-25", "4Aa"): {"P": (2.83e-3, "W")},
    ("2024-25", "4Ab"): {"Pr": (2.0e-14, "W")},
    ("2024-25", "4Ac"): {"N": (3.50, ""), "cuantas_enteras": (3, "")},
    ("2024-25", "4Ba"): {"lam1": (322.23, "nm"), "lam2": (276.50, "nm")},
    ("2024-25", "4Bb"): {"d": (0.0302, "m"), "t": (1.88e-10, "s")},
    ("2024-25", "4Bc"): {"iL": (48.75, "°")},
}
#: se pide también dibujar la marcha de los rayos, y no la dibuja
PARCIALES = {
    ("2022-23", "A4a"): {"f": (0.09, "m")},
    ("2022-23", "A4b"): {"M2": (-1.0, "")},
}
#: el periodo del enunciado (3,43 h) no es el que tiene esa órbita con los otros datos (unas 6 h): la solución no lo usa, y la app avisa de que se contradicen
SE_CONTRADICEN = [("2024-25", "2Aa"), ("2024-25", "2Ab"), ("2024-25", "2Ac")]


def _enunciados() -> dict[tuple[str, str], str]:
    return {(curso, p + letra): comun.format(a) for curso, examen in EXAMENES.items() for p, (comun, *apartados) in examen.items() for letra, a in zip("abc", apartados)}


ENUNCIADOS = _enunciados()
NO_SOPORTADOS = [k for k in ENUNCIADOS if k not in RESUELTOS and k not in PARCIALES and k not in SE_CONTRADICEN]


def _numero(x: str) -> float:
    """«1,72796·10⁷» y «−0,5» como números."""
    base, _, exp = x.replace("−", "-").replace(",", ".").partition("·10")
    return float(base) * 10.0 ** int(exp.translate(str.maketrans("⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "-0123456789")) or 0)


@pytest.mark.parametrize("cual", [*RESUELTOS, *PARCIALES], ids=" ".join)
def test_la_respuesta_oficial(cual):
    r = by_topic(ENUNCIADOS[cual])
    assert r is not None
    filas = {f.key: f for f in P.solve(r.op, r.entry, r.case).rows}
    for letra, oficial in (RESUELTOS | PARCIALES)[cual].items():
        f = filas[letra if letra in filas else next(v.clave for v in temas()[r.case].letras if v.letra == letra)]
        if letra.endswith("_segun_el_tiempo"):
            amplitud, resto = f.text.split(" = ")[1].split("·", 1)
            assert _numero(amplitud) == pytest.approx(oficial[0], rel=0.01) and resto == oficial[1]
            continue
        valor, unidad, *otra = oficial
        if isinstance(valor, tuple):
            componentes = [_numero(x) for x in f.text.strip("()").split("; ")]
            assert componentes == pytest.approx(list(valor), rel=0.01, abs=1e-6 * max(map(abs, valor))), (cual, letra)
            assert f.unit == unidad
            continue
        sale = f.value if f.unit == unidad else convertir(f.value, f.unit, unidad)
        assert sale == pytest.approx(valor, rel=otra[0] if otra else 0.01, abs=1e-12 if not valor else None), (cual, letra)


@pytest.mark.parametrize("cual", SE_CONTRADICEN, ids=" ".join)
def test_si_los_datos_del_enunciado_se_contradicen_se_dice(cual):
    r = by_topic(ENUNCIADOS[cual])
    assert r is not None
    with pytest.raises(ValidationError, match="Los datos se contradicen: sale si se deja en blanco .*«periodo»"):
        P.solve(r.op, r.entry, r.case)


@pytest.mark.parametrize("cual", NO_SOPORTADOS, ids=" ".join)
def test_lo_que_no_se_sabe_hacer_no_se_contesta(cual):
    """Cuentan como no resueltos: lo que se comprueba es que no sale una respuesta falsa por este camino."""
    assert by_topic(ENUNCIADOS[cual]) is None


def test_la_cuenta():
    assert (len(ENUNCIADOS), len(RESUELTOS), len(PARCIALES), len(SE_CONTRADICEN), len(NO_SOPORTADOS)) == (39, 29, 2, 3, 5)
    assert set(NO_SOPORTADOS) == {("2022-23", "B3b"), ("2022-23", "B4a"), ("2022-23", "B4b"), ("2024-25", "3Ab"), ("2024-25", "3Ac")}
