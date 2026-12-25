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
    ("¿Cuál es la probabilidad de sacar tres copas de una baraja española?", "3/247"),           # 10·9·8 / (40·39·38)
    ("Un mapa está a escala 1:50000. ¿Cuánto son 4 cm?", "2"),                                   # km
    ("En un mapa a escala 1:200000, ¿qué distancia real representan 3,5 cm?", "7"),
    ("En un plano a escala 1:100, ¿a cuánto equivalen 3 cm?", "3"),                              # metros
    ("¿Cuántos litros caben en una piscina de 10 m por 5 m por 2 m?", "100000"),
    ("¿Cuántos litros caben en un depósito de 1,5 m x 2 m x 0,8 m?", "2400"),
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
    "¿Cuál es la probabilidad de sacar dos ases seguidos de una baraja española con reemplazamiento?",       # es otra cuenta
    "¿Cuántos litros caben en una piscina de 10 m por 5 m?",                                                 # falta la profundidad
    "un padre tiene 40 años y su hijo 10. ¿Dentro de cuántos años la edad del abuelo será el doble de la del hijo?",      # del abuelo no se dice nada
])
def test_no_se_adivina(phrase):
    assert detect(phrase) == []
