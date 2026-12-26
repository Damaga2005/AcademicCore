# SPDX-License-Identifier: MIT
"""Problemas de todos los días: figuras con «3 cm de radio», compras, mapas, notas. Lo esperado, hecho a mano."""

import math

import pytest

from academic_core.application import math_detect, math_solver


def _rows(text):
    g = math_detect.detect(text)
    assert g, text
    return math_solver.solve(g[0].op, g[0].entry).rows


@pytest.mark.parametrize("text, value", [
    ("¿Cuál es el volumen de una esfera de 3 cm de radio?", 36 * math.pi), ("Volumen de un cilindro de 3 cm de radio y 10 cm de altura", 90 * math.pi),
    ("Volumen de un cilindro de 6 cm de diámetro y 10 cm de altura", 90 * math.pi), ("Volumen de un cono de 3 cm de radio y 4 cm de altura", 12 * math.pi), ("Volumen de un cubo de 5 cm de lado", 125),
    ("Perímetro de un hexágono de 4 cm de lado", 24), ("Longitud de una circunferencia de 5 m de radio", 10 * math.pi), ("Diagonal de un cuadrado de 5 cm de lado", 5 * math.sqrt(2)),
    ("Volumen de una pirámide de base cuadrada de 6 cm de lado y 10 cm de altura", 120), ("Área lateral de un cilindro de 3 cm de radio y 10 cm de altura", 60 * math.pi),
    ("Altura de un triángulo equilátero de 6 cm de lado", 3 * math.sqrt(3)), ("Área de un rectángulo de 6 cm de largo y 4 cm de ancho", 24),
    ("Área de un triángulo de 6 cm de base y 4 cm de altura", 12), ("Área de un trapecio con bases de 8 y 5 cm y altura 4 cm", 26),
    ("Volumen de una esfera de 288π. Halla su radio", 6), ("Un cilindro tiene un volumen de 100 cm³ y 3 cm de radio. Halla su altura", 100 / (9 * math.pi)),
])
def test_the_measure_goes_with_the_word_after_it(text, value):
    """«Volumen de una esfera de 3 cm de radio» tomaba el 3 como volumen y daba un radio de 0,89."""
    shown = _rows(text)[0]["text"]
    got = float(shown.split("≈")[-1].replace(",", ".")) if "≈" in shown else None
    assert got == pytest.approx(value, rel=1e-4) if got is not None else shown == str(round(value))


@pytest.mark.parametrize("text, said", [
    ("El perímetro de un rectángulo es 40 cm y la base mide el triple que la altura. ¿Cuánto mide cada lado?", ["x = 15", "y = 5"]),
    ("Una escalera de 5 m se apoya en una pared a 3 m del suelo. ¿A qué distancia está el pie?", ["4"]),
    ("En una clase de 30 hay 18 chicas. Si elijo dos alumnos al azar, ¿qué probabilidad hay de que sean dos chicas?", ["51/145"]),      # 18·17/(30·29)
    ("¿Cuánto suman los números del 1 al 100?", ["5050"]), ("Suma de los números impares del 1 al 99", ["2500"]),
    ("¿Qué hora es 3,75 horas en horas y minutos?", ["3 h 45 min"]), ("Pasa 135 minutos a horas y minutos", ["2 h 15 min"]),
    ("Desarrolla en serie de Taylor e^x hasta orden 4", ["1 + x + 1/2·x² + 1/6·x³ + 1/24·x⁴"]),
    ("¿Para qué valor de k tiene x^2 + kx + 9 = 0 solución única?", ["k² - 36", "k = -6 o k = 6"]),
    ("Los 3/4 de un número son 21. ¿Qué número es?", ["x = 28"]), ("Tres cuartos de los alumnos aprueban. Si aprueban 21, ¿cuántos alumnos hay?", ["x = 28"]),
    ("Si gasto 2/5 de mi dinero y me quedan 30 €, ¿cuánto tenía?", ["x = 50"]), ("Con 12 litros un coche recorre 200 km. ¿Cuántos litros necesita para 350 km?", ["x = 21"]),
    ("Se han vendido 100 entradas a 8 € y a 5 € por 680 €. ¿Cuántas de cada?", ["60", "40"]),
    ("Una entrada de adulto cuesta 8 € y la de niño 5 €. Se venden 100 entradas por 680 €. ¿Cuántas de cada?", ["60", "40"]),
    ("Dos bolígrafos y un cuaderno cuestan 5 €, y un bolígrafo y tres cuadernos cuestan 10 €. ¿Cuánto cuesta cada cosa?", ["1", "3"]),
    ("Compro 3 camisetas a 12 € y 2 pantalones a 25 €. ¿Cuánto pago?", ["86"]), ("Compro 2 kg de tomates a 1,5 €/kg y pago con 10 €. ¿Cuánto me devuelven?", ["7"]),
    ("Una rueda de 30 cm de radio da 100 vueltas. ¿Qué distancia recorre?", ["188,4955592"]),                                            # 60π
    ("Un jardín rectangular de 20 m por 15 m se rodea con un camino de 1 m. ¿Qué área tiene el camino?", ["74"]),                         # 22·17 − 300
    ("¿Cuántas baldosas de 20 cm de lado hacen falta para cubrir un suelo de 4 m por 3 m?", ["300"]),
    ("Una piscina de 10 m de largo, 5 m de ancho y 2 m de profundidad, ¿cuántos litros caben?", ["100000"]),
    ("Un mapa a escala 1:50000 marca 4 cm. ¿Qué distancia real es?", ["2"]), ("En un mapa a escala 1:25000, ¿a cuántos cm equivalen 5 km?", ["20"]),
    ("Con notas 7 (peso 40%) y 5 (peso 60%), ¿qué media tengo?", ["29/5"]), ("¿Qué nota necesito en el segundo examen para que la media sea 6 si en el primero saqué 4,5?", ["x = 15/2"]),
    ("¿De cuántas formas puedo elegir 6 números de 49?", ["13983816"]), ("¿Cuántas matrículas hay con 4 números y 3 letras?", ["196830000"]),           # 10⁴·27³
    ("Racionaliza 5/raiz(3)", ["5·√3/3"]), ("Determina el dominio de raiz(x-3)/(x-5)", ["[3, 5) ∪ (5, +∞)"]),
])
def test_daily_problems(text, said):
    assert [r["text"] for r in _rows(text)][:len(said)] == said


@pytest.mark.parametrize("text", [
    "¿Cuántas baldosas de 30 cm de lado hacen falta para cubrir un suelo de 4 m por 3 m?", "Compro 3 camisetas a 12 € y 2 pantalones a 25 € con un 10% de descuento. ¿Cuánto pago?",
    "Con notas 7 (peso 40%) y 5 (peso 60%), ¿qué nota necesito en el tercer examen?", "Un triángulo tiene lados 1, 2 y 7. Halla sus ángulos",
    "¿Cuántas contraseñas hay con 4 cifras y 2 letras distintas?", "Un cilindro tiene 3 cm de radio y su altura es el doble. Halla su volumen", "Volumen de media esfera de 3 cm de radio",
    "Un cilindro de 100 cm³ de volumen y 10 cm de altura. ¿Qué diámetro tiene?", "He gastado 2/5 de mi dinero y luego 1/3 del resto y me quedan 30 €. ¿Cuánto tenía?",
    "En una clase de 30 hay 18 chicas. Si elijo dos alumnos al azar, ¿qué probabilidad hay de que una sea chica?",
])
def test_what_changes_the_sum_is_left(text):
    assert not math_detect.detect(text)
