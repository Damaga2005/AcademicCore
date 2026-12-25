# SPDX-License-Identifier: MIT
"""Poner números en orden, decir de qué tipo es un triángulo, medidas positivas y sombras. Lo esperado, a mano."""

from __future__ import annotations

import random

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.errors import AcademicCoreError


def _ordena(numeros, **mas):
    return {f["label"]: f["text"] for f in math_solver.solve("evaluar", {"calculo": "ordenar", "numeros": numeros} | mas).rows}


def _propuesta(texto):
    g = math_detect.detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok"
    return r


@pytest.mark.parametrize(("numeros", "sale"), [
    (["1/2", "2/3", "3/5"], "1/2 < 3/5 < 2/3"),               # 15/30, 20/30, 18/30
    (["pi", "22/7", "sqrt(10)"], "π < 22/7 < √10"),
    (["-1/2", "-2/3"], "-2/3 < -1/2"),
    (["sqrt(8)", "2*sqrt(2)", "3"], "√8 = 2·√2 < 3"),          # iguales, y se dice
])
def test_en_orden(numeros, sale):
    assert _ordena(numeros)["De menor a mayor"] == sale


def test_en_orden_contra_python():
    from fractions import Fraction

    azar = random.Random(7)
    for _ in range(25):
        ns = {Fraction(azar.randint(-40, 40), azar.randint(1, 15)) for _ in range(6)}
        sale = _ordena([str(n) for n in ns], mayor_primero=True)["De mayor a menor"]
        assert [Fraction(x) for x in sale.split(" > ")] == sorted(ns, reverse=True)


@pytest.mark.parametrize("numeros", [["x", "1"], ["1/0", "2"], ["1"], "1/2", ["sqrt(-1)", "2"]])
def test_lo_que_no_se_puede_ordenar_se_dice(numeros):
    with pytest.raises(AcademicCoreError):
        _ordena(numeros)


def test_ordenar_escrito():
    assert _propuesta("Ordena de mayor a menor 1/2, 2/3 y 3/5").rows[0]["text"] == "2/3 > 3/5 > 1/2"
    assert _propuesta("¿Qué fracción es mayor, 3/7 o 4/9?").rows[0]["text"] == "3/7 < 4/9"       # 27/63 y 28/63
    assert math_detect.detect("Ordena de menor a mayor x, 2") == []


@pytest.mark.parametrize(("datos", "clase"), [
    ({"a": 3, "b": 4, "c": 5}, "rectángulo y escaleno"), ({"a": 2, "b": 2, "c": 2}, "acutángulo y equilátero"),
    ({"a": 5, "b": 5, "C": 90}, "rectángulo e isósceles"), ({"a": 2, "b": 3, "c": 4}, "obtusángulo y escaleno"),
    ({"a": "0.3", "b": "0.4", "c": "0.5"}, "rectángulo y escaleno"),                             # con decimales exactos
    ({"a": 3000, "b": 4000, "c": "5000.001"}, "obtusángulo y escaleno"),                          # casi, pero no
])
def test_de_que_tipo_es_un_triangulo(datos, clase):
    assert math_solver.solve("triangulo", datos).notes == [f"Es un triángulo {clase}"]


def test_es_rectangulo_escrito():
    assert "rectángulo" in _propuesta("¿Es rectángulo el triángulo de lados 3, 4 y 5?").notes[0]
    assert "acutángulo" in _propuesta("Un triángulo tiene lados 5, 6 y 7. ¿Es rectángulo?").notes[0]      # 25 + 36 > 49


def test_las_medidas_negativas_no_salen():
    r = _propuesta("El área de un triángulo es 24 y la base mide 2 más que la altura. Halla la base y la altura")
    assert {f["label"]: f["text"] for f in r.rows} == {"Base": "8", "Altura": "6"}               # la otra solución es −6 y −8
    with pytest.raises(AcademicCoreError):
        math_solver.solve("resolver", {"ecuaciones": "x + y = -3; x - y = 1", "positivas": True})


@pytest.mark.parametrize(("texto", "sale"), [
    ("La sombra de un árbol mide 12 m y la de un palo de 2 m mide 3 m. ¿Cuánto mide el árbol?", "8"),                    # 12·2/3
    ("Halla la altura de un edificio si su sombra mide 20 m y el ángulo de elevación del sol es 45°", "20"),
    ("Desde un punto a 50 m de una torre se ve la parte más alta con un ángulo de 30°. ¿Cuánto mide la torre?", "50/3·√3"),
    ("¿Cuánto suman los ángulos interiores de un hexágono?", "720"),
    ("Halla el volumen de una caja de 2 x 3 x 4", "24"),
    ("Un padre tiene 40 años y su hijo 10. ¿Dentro de cuántos años tendrá el doble que su hijo?", "x = 20"),              # 60 y 30
])
def test_problemas_de_medir(texto, sale):
    assert _propuesta(texto).rows[0]["text"] == sale


def test_vallar_y_acercarse_al_origen():
    campo = {f["label"]: f["text"] for f in _propuesta("Se quiere vallar un campo rectangular de 100 m² con el mínimo de valla").rows}
    assert (campo["Un lado"], campo["Valla mínima"]) == ("10", "40")
    punto = {f["label"]: f["text"] for f in _propuesta("Halla el punto de la recta y = 2x + 1 más cercano al origen").rows}
    assert (punto["x"], punto["y"]) == ("-2/5", "1/5")                                             # perpendicular: y = −x/2


def test_una_raiz_abajo_se_quita_al_multiplicar():
    assert math_solver.solve("simplificar", "50*(1/sqrt(3))").rows[0]["text"] == "50/3·√3"        # antes, 50·1/√3
