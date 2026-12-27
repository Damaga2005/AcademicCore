# SPDX-License-Identifier: MIT
"""Un examen oficial entero, del enunciado a la respuesta, por la lectura de enunciados de Física.

Fuente: Universidad Complutense de Madrid, prueba de acceso para mayores de 25 años, Física, modelo del año 2025, con sus «SOLUCIONES».
https://www.ucm.es/data/cont/docs/3-2022-11-05-FISICA%20nuevo.pdf (consultado el 2026-12-25). En el PDF se pierden los exponentes al copiar
(«s-2», «10-11»): aquí van como exponentes.

La prueba solo copia el enunciado común y el apartado, y compara con la solución publicada. Tolerancia del 1 %: la solución redondea a tres
cifras y usa constantes redondeadas (G = 6,67·10⁻¹¹, h = 6,63·10⁻³⁴, c = 3·10⁸). La fracción que
queda se publica con dos cifras (0,28) y se compara a ±0,005. La unidad de la respuesta oficial se pasa con ``convertir``.

Cuenta de los 20 apartados por este camino: 15 resueltos y coincidentes, 0 parciales, 0 que no coincidan y 5 que no se saben hacer. Que esos
15 coincidan no prueba nada de otros enunciados.
"""

from __future__ import annotations

import pytest

from academic_core.application import physics_desk as P
from academic_core.application.physics_phrases import by_topic
from academic_core.domain.circuits.physics.formulas_por_tema import temas
from academic_core.domain.circuits.physics.unidades import convertir

A1 = "En un pequeño planeta esférico de 2200 km de radio, la aceleración de la gravedad en su superficie es 5,2 m s⁻². Calcule: {} Dato: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²."
A2 = ("Una onda se propaga por un alambre en el sentido positivo del eje X de forma que cualquier punto de éste realiza un movimiento armónico simple con una amplitud de 5 cm y una aceleración máxima de 10π² cm s⁻². "
      "Sabiendo que la distancia mínima entre dos puntos del alambre con una diferencia de fase de 2π radianes es de 40 cm, determine: {}")
A3 = ("Dos esferas conductoras de 2 cm de diámetro y 5·10⁻² g de masa se encuentran suspendidas por hilos de 29 cm de longitud. A ambas esferas se les suministra la misma cantidad de carga de forma que ambas se separan un ángulo θ = 5º tal y como indica la figura. "
      "Determine: {} Datos: Constante de Coulomb, K = 9·10⁹ N m² C⁻²; Aceleración de la gravedad, g = 9,8 m s⁻².")
A4 = ("Un rayo de luz tiene una longitud de onda en el vacío de 400 nm. Cuando penetra en un medio material su velocidad se reduce a un 75% de la velocidad de la luz. "
      "Determine: {} Datos: Índice de refracción de la luz en el aire, n₀ = 1; Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹.")
A5 = ("Una cierta célula fotoeléctrica emite electrones con una energía máxima de 2,5 eV al ser iluminada con un haz de luz laser de 350 nm de longitud de onda. Determine: {} "
      "Datos: Constante de Planck, h = 6,63·10⁻³⁴ J s; Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹; Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C.")
B1 = "Dos partículas m₁ = 8 kg y m₂ = 1 kg se encuentran en el vacío separadas 40 cm. {} Dato: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²."
B2 = "Un perro ladra con una potencia de 1 mW a 6 metros de distancia nuestra. Determine: {} Dato: Intensidad umbral de audición, I₀ = 10⁻¹² W m⁻²."
B3 = "Una espira triangular comienza a entrar con una velocidad uniforme de 3 cm s⁻¹ a una región donde existe un campo magnético homogéneo, B₀ Teslas, tal y como se indica en la figura. Determine: {}"
B4 = "Un sistema óptico está formado por dos lentes convergentes separadas 60 cm y cada una con una distancia focal de 15 cm. {}"
B5 = "El ¹³¹I se utiliza en medicina inyectando una pequeña cantidad en los pacientes con objeto de obtener gammagrafías. Sabiendo que el periodo de semidesintegración de este isótopo es de 13,2 h, determine: {}"

#: apartado, enunciado, {letra del tema: (respuesta oficial, su unidad)}
RESUELTOS = [
    ("A1a", A1.format("La masa del planeta y la velocidad de escape desde su superficie."), {"M": (3.77e23, "kg"), "ve": (4.78e3, "m/s")}),
    ("A1b", A1.format("La altura sobre la superficie a la que debe encontrarse un satélite de 400 kg de masa en una órbita circular para que tarde 24 h en rodear el planeta y el peso del satélite en la superficie del planeta."),
     {"h": (1.46e7, "m"), "P": (2.08e3, "N")}),
    ("A4a", A4.format("La frecuencia y la longitud de onda del rayo de luz en el medio material."), {"f": (7.5e14, "Hz"), "lam": (3e-7, "m")}),
    ("A5a", A5.format("El trabajo de extracción del material de la célula."), {"W": (1.68e-19, "J")}),
    ("A5b", A5.format("El potencial de frenado necesario para detener a los electrones emitidos."), {"V0": (2.5, "V")}),
    ("B2a", B2.format("La intensidad y el nivel de intensidad sonora que mediremos."), {"I": (2.2e-6, "W/m²"), "b": (63.44, "dB")}),
    ("B5a", B5.format("La constante desintegración del ¹³¹I y su vida media. La fracción de isótopo que permanece en el cuerpo del paciente después de 24 horas."), {"k": (5.25e-2, "1/h"), "tau": (19.0, "h"), "x": (0.28, "", 0.005)}),
    ("A2a", A2.format("La velocidad máxima de un punto cualquiera del alambre."), {"vm": (22.21, "cm/s")}),
    ("A2b", A2.format("El periodo, la longitud de onda y la velocidad de propagación de la onda."), {"T": (2 ** 0.5, "s"), "lam": (40.0, "cm"), "v": (28.28, "cm/s")}),
    ("B2b", B2.format("El nivel de intensidad sonora que mediremos si en lugar de un perro hay 6 perros ladrando cada uno con 1 mW de potencia."), {"b": (71.2, "dB")}),
    ("B1a", B1.format("Calcule la energía potencial gravitatoria del sistema y el trabajo realizado por la fuerza gravitatoria al aumentar la distancia entre las dos masas a 80 cm."), {"U1": (-1.334e-9, "J"), "W": (-6.67e-10, "J")}),
    ("B1b", B1.format("Dónde habría que situar otra masa m₃ para que la fuerza sobre ella debida a las masas m₁ y m₂ fuese cero cuando estas están separadas 80 cm."), {"x1": (0.591, "m")}),
    ("B4a", B4.format("Calcule el tamaño de la imagen de un objeto de 10 cm de alto y situado a 30 cm a la izquierda del sistema."), {"y2": (0.10, "m")}),
    ("B5b", B5.format("El tiempo que ha de transcurrir para que la concentración inicial de isótopos se reduzca a la mitad y el tanto por ciento de isótopo que permanece en el cuerpo del paciente después de 24 horas."), {"T": (13.2, "h"), "x": (0.28, "", 0.005)}),
    ("A4b", A4.format("El índice de refracción del medio y si es posible que se produzca reflexión total interna cuando el rayo de luz pasa del vacío al medio."), {"n": (1.33, "")}),
]
PARCIALES: list[tuple] = []
NO_SOPORTADOS = [
    ("A3a", A3.format("La cantidad de carga suministrada a cada esfera y el signo que deben tener ambas.")),
    ("A3b", A3.format("El valor del potencial eléctrico en el punto P de la figura y que se encuentra a la misma distancia de ambas y el valor del campo eléctrico en el interior de las esferas.")),
    ("B3a", B3.format("La fuerza electromotriz inducida en la espira a los 1,5 segundos de haber empezado a entrar en la región donde hay campo magnético.")),
    ("B3b", B3.format("El valor del campo magnético, B₀, si en el instante t = 2 s el valor de la fuerza electromotriz inducida es de 0,2 mV y el valor de la fuerza electromotriz después de t = 2 s.")),
    ("B4b", B4.format("Haga el dibujo del trazado de rayos correspondiente.")),
]


@pytest.mark.parametrize("apartado, enunciado, oficial", RESUELTOS + PARCIALES, ids=lambda x: x if isinstance(x, str) and len(x) == 3 else "")
def test_la_respuesta_oficial(apartado, enunciado, oficial):
    r = by_topic(enunciado)
    assert r is not None
    filas = {f.key: f for f in P.solve(r.op, r.entry, r.case).rows}
    for letra, (valor, unidad, *redondeo) in oficial.items():
        v = next(v for v in temas()[r.case].letras if v.letra == letra)
        x, u = (filas[v.clave].value, filas[v.clave].unit) if v.clave in filas else (r.entry[v.clave], v.unidad)      # la longitud de onda de A2b se lee: es la distancia entre dos puntos en fase
        sale = x if u == unidad else convertir(x, u, unidad)
        assert sale == (pytest.approx(valor, abs=redondeo[0]) if redondeo else pytest.approx(valor, rel=0.01)), (apartado, letra)


@pytest.mark.parametrize("apartado, enunciado", NO_SOPORTADOS, ids=[a for a, _e in NO_SOPORTADOS])
def test_lo_que_no_se_sabe_hacer_no_se_contesta(apartado, enunciado):
    """Cuentan como no resueltos: lo que se comprueba es que no sale una respuesta falsa por este camino."""
    assert by_topic(enunciado) is None


def test_a4b_contesta_reflexion_total():
    enunciado = A4.format("El índice de refracción del medio y si es posible que se produzca reflexión total interna cuando el rayo de luz pasa del vacío al medio.")
    r = by_topic(enunciado)
    assert r is not None
    filas = {f.key: f for f in P.solve(r.op, r.entry, r.case).rows}
    assert "reflexion_total_desde_vacio" in filas
    assert filas["reflexion_total_desde_vacio"].text.lower().startswith("no")


def test_la_cuenta():
    assert (len(RESUELTOS), len(PARCIALES), len(NO_SOPORTADOS)) == (15, 0, 5)
