# SPDX-License-Identifier: MIT
"""Preguntas de clase dichas de otra manera: distancias, divisores, radianes, cartas, mapas y litros. Cada respuesta, hecha a mano."""

from __future__ import annotations

import pytest

from academic_core.application import math_solver
from academic_core.application.math_detect import detect


@pytest.mark.parametrize(("phrase", "answer"), [
    ("¿A qué distancia está el punto (1,2) de la recta 3x+4y-5=0?", "6/5"),                      # |3 + 8 − 5|/5
    ("¿A qué distancia está el punto (1,2,3) del plano x+2y+2z-5=0?", "2"),                      # |1 + 4 + 6 − 5|/3
    ("¿Dónde es continua 1/x?", "x = 0 (infinita (asíntota vertical))"),
    ("suma infinita de 1/2^n", "1"),                                                             # 1/2 + 1/4 + …
    ("¿Qué números son divisores de 36?", "1, 2, 3, 4, 6, 9, 12, 18, 36"),
    ("Expresa 75° en radianes", "5/12·π"),
    ("¿Cuál es la probabilidad de sacar dos ases seguidos de una baraja española?", "1/130"),    # 4/40 · 3/39
    ("¿Cuál es la probabilidad de sacar dos ases seguidos de una baraja española con reemplazamiento?", "1/100"),    # 4/40 · 4/40
    ("¿Cuál es la probabilidad de sacar tres copas de una baraja española?", "3/247"),           # 10·9·8 / (40·39·38)
    ("Un mapa está a escala 1:50000. ¿Cuánto son 4 cm?", "2"),                                   # km
    ("En un mapa a escala 1:200000, ¿qué distancia real representan 3,5 cm?", "7"),
    ("En un plano a escala 1:100, ¿a cuánto equivalen 3 cm?", "3"),                              # metros
    ("¿Cuántos litros caben en una piscina de 10 m por 5 m por 2 m?", "100000"),
    ("¿Cuántos litros caben en un depósito de 1,5 m x 2 m x 0,8 m?", "2400"),
    ("En una clase el 60% aprueba mates, el 70% lengua y el 50% las dos. ¿Qué porcentaje no aprueba ninguna?", "20"),              # 100 − (60 + 70 − 50)
    ("El 40 % de los jóvenes juega al fútbol, el 30 % al tenis y el 10 % a los dos. ¿Qué porcentaje no juega a ninguno?", "40"),
    ("[[1,2],[3,4]]*[[0,1],[1,0]]", "[2, 1; 4, 3]"),                    # se leía como una matriz de cuatro filas
    ("[[1,2],[3,4]]+[[0,1],[1,0]]", "[1, 3; 4, 4]"),
    ("[[1,2],[3,4]]-[[0,1],[1,0]]", "[1, 1; 2, 4]"),
    ("Calcula el producto de matrices [[1,2],[3,4]] por [[0,1],[1,0]]", "[2, 1; 4, 3]"),
    ("[[1,2],[3,4]]*(1,2)", "[5; 11]"),
    ("Coeficiente de x^3 en (2+x)^7", "560"),                           # 35·2⁴
    ("coeficiente de x^2 en (1-3x)^5", "90"),                           # 10·9
    ("¿Cuántos subconjuntos tiene un conjunto de 5 elementos?", "32"),
    ("Suma los números del 1 al 100 que son múltiplos de 3", "1683"),   # 3·(33·34/2)
    ("suma de los múltiplos de 5 menores que 20", "30"),                # 5 + 10 + 15, sin el 20
    ("Poisson de media 4, probabilidad de 2", "8*e^(-4)"),
    ("Probabilidad de 3 aciertos en 10 intentos con p=0.2", "393216/1953125"),        # 120·2³·8⁷/10¹⁰
    ("Esperanza de una variable con P(1)=0.2, P(2)=0.5, P(3)=0.3", "21/10"),
    ("Halla dy/dx si x^2+y^2=25", "-x/y"),
    ("¿En qué punto la recta y=2x+1 corta a y=x^2-2?", "x = -1, y = -1"),
    ("¿Es definida positiva [[2,1],[1,2]]?", "definida positiva"),
    ("¿Es definida positiva [[1,2],[2,1]]?", "indefinida"),             # autovalores 3 y −1
    ("¿Es singular [[1,2],[2,4]]?", "no (determinante 0)"),
    ("Un tren sale a las 10:15 y llega a las 13:05. ¿Cuánto tarda?", "2 h 50 min"),
    ("¿Cuántos segundos hay en 2 horas y media?", "9000"),
    ("Un triángulo tiene lados 7, 8 y 9. ¿Cuál es su área?", "26,8328"),               # √720
    ("Un triángulo tiene lados 5 y 7 y el ángulo que forman es 60°. Halla el tercer lado", "c = 6,245"),       # √39
    ("Un número y su inverso suman 5/2. ¿Cuál es?", "x = 1/2"),
    ("Pon en notación científica 0,00045", "4,5·10⁻⁴"),
    ("¿Es par o impar x^3-x?", "impar: f(−x) = −f(x), simétrica respecto del origen"),
    ("Término 20 de la sucesión 3, 7, 11, ...", "79"),
    ("Término 5 de la sucesión 2, 6, 18, ...", "162"),
    ("Suma infinita de 1, 1/2, 1/4, ...", "2"),
    ("suma de los 10 primeros términos de la progresión 2, 5, 8", "155"),
    ("¿En cuántos años se duplica un capital al 7%?", "ln(2)/ln(1,07) ≈ 10,244768"),
])
def test_dicho_de_otra_manera(phrase, answer):
    g = detect(phrase)
    assert g, phrase
    s = math_solver.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok"
    assert s.rows[0]["text"] == answer


def test_para_que_valores_hay_infinitas_soluciones():
    g = detect("¿Para qué valores de k tiene el sistema x+ky=1, kx+y=1 infinitas soluciones?")[0]
    rows = {r["label"]: r["text"] for r in math_solver.solve(g.op, g.entry).rows}
    assert rows["Si k = 1"].startswith("compatible indeterminado") and rows["Si k = -1"].startswith("incompatible")


@pytest.mark.parametrize("phrase", [
    "Un tren sale a las 23:15 y llega a las 13:05. ¿Cuánto tarda?",      # no se sabe si es al día siguiente
    "Término 20 de la sucesión 3, 7, 12, ...",                           # no es una progresión
    "El 40 % de los alumnos estudia inglés y el 20 % de los que estudian inglés estudia francés. ¿Qué porcentaje estudia los dos?",      # el 20 % no es del total
    "¿Cuántos litros caben en una piscina de 10 m por 5 m?",                                                 # falta la profundidad
    "un padre tiene 40 años y su hijo 10. ¿Dentro de cuántos años la edad del abuelo será el doble de la del hijo?",      # del abuelo no se dice nada
])
def test_no_se_adivina(phrase):
    assert detect(phrase) == []
