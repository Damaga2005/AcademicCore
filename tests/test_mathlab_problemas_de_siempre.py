# SPDX-License-Identifier: MIT
"""Los problemas de siempre, escritos como en clase: animales, grifos, trenes, mezclas, sombras, rebajas, redondeos."""

from __future__ import annotations

import random
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab.decimales_escritura import redondeo
from academic_core.domain.circuits.mathlab.trace import Trace

CASES = {
    "gallinas y conejos: 35 cabezas y 94 patas, ¿cuántos hay de cada uno?": ("Gallinas", "23"),
    "En un aparcamiento hay coches y motos, en total 40 vehículos y 130 ruedas": ("Coches", "25"),
    "Un grifo llena un depósito en 3 horas y otro en 6, ¿cuánto tardan juntos?": ("Horas", "2"),
    "Un grifo llena un depósito en 3 horas, otro en 4 y el desagüe lo vacía en 6. ¿Cuánto tarda en llenarse con todos abiertos los tres?": ("Horas", "12/5"),
    "Un tren sale a 80 km/h y otro 2 horas después a 120 km/h, ¿cuándo lo alcanza?": ("Horas desde que sale el segundo", "4"),
    "Dos trenes separados 300 km salen a la vez uno hacia otro a 80 km/h y 70 km/h, ¿cuándo se encuentran?": ("Horas", "2"),
    "mezcla de 10 litros al 30% y 20 litros al 60%": ("Concentración (%)", "50"),
    "¿Cuántos litros al 60% hay que añadir a 10 litros al 30% para obtener una mezcla al 40%?": ("Hay que añadir", "5"),
    "sombra de 10 m con el sol a 30 grados, ¿altura del árbol?": ("", "10/3·√3"),
    "El radio de un círculo se duplica, ¿qué le pasa al área?": ("", "4"),
    "Rebaja del 20% y luego del 10%, ¿descuento total?": ("", "variación total -28 %"),
    "¿Cuántos términos de 1+3+5+... hay que sumar para obtener 400?": ("Términos", "20"),
    "Un número de tres cifras suma 6, la cifra de las decenas es el doble que la de las unidades y al invertirlo disminuye 198": ("Centenas", "3"),
    "trabajo para estirar un muelle de k=200 N/m 0.1 m": ("", "1"),
    "suma 1/2+1/3+1/6": ("", "1"),
    "valor de log2(32)": ("", "5"),
    "Compré un libro por 18 euros después de una rebaja del 10%. ¿Cuánto costaba?": ("", "20"),
    "Juan tiene el triple de dinero que Ana y entre los dos suman 80 euros": ("Juan", "60"),
    "Un ascensor sube del sótano 3 al piso 7, ¿cuántos pisos ha subido?": ("", "10"),
    "suma 2h 45min + 1h 30min": ("Tiempo", "4 h 15 min"),
    "resta 3h 20min - 1h 45min": ("Tiempo", "1 h 35 min"),
    "pasa 5 km/h^2 a m/s^2": ("", "1/2592"),
    "en una clase de 30 alumnos el 40% son chicos, ¿cuántas chicas hay?": ("", "18"),
    "la edad de un padre es 4 veces la de su hijo y dentro de 20 años será el doble": ("Padre", "40"),
    "un móvil sale con velocidad inicial 10 m/s y aceleración 2 m/s², ¿qué distancia recorre en 5 s?": ("", "75"),
    "se lanza una piedra hacia arriba a 20 m/s, ¿qué altura máxima alcanza?": ("", "1000/49"),
    "término general de 2; 2,5; 3; 3,5": ("Término general", "aₙ = 1/2·n + 3/2"),
    "cos(15 grados) exacto": ("", "(√6 + √2)/4"),
    "números primos entre 10 y 30": ("Primos entre 10 y 30", "11, 13, 17, 19, 23, 29"),
    "redondea 3.14159 a las centésimas": ("Redondeado", "3,14"),
    "redondea 2345 a las centenas": ("Redondeado", "2300"),
    "trunca 2,71828 a 3 decimales": ("Truncado", "2,718"),
    "Se mezclan 20 litros de aceite de 4 euros el litro con otros 10 litros de otro aceite y sale a 5 euros el litro. ¿A cuánto está el litro del segundo?": ("Precio de la otra parte", "7"),
    "Mezclo 5 kg de té de 8 euros el kg con 5 kg de otro té y la mezcla sale a 7 euros el kg. ¿Cuánto cuesta el kg del otro?": ("Precio de la otra parte", "6"),
    "Se mezclan 2 litros de una disolución al 10 % con 3 litros de otra y se obtiene una mezcla al 25 %. ¿Qué concentración tenía la segunda?": ("Concentración (%) de la otra parte", "35"),
}


@pytest.mark.parametrize("text, first", CASES.items())
def test_the_problem_as_written(text, first):
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert (r.rows[0]["label"], r.rows[0]["text"]) == first and r.seal["id"] == "ok"


@pytest.mark.parametrize("text", [
    "gallinas y conejos: 35 cabezas, 94 patas y 3 perros",
    "un coche frena a 20 m/s con aceleración de 2 m/s2, ¿qué distancia recorre en 5 s?",
    "Un ascensor baja del piso 3 al piso 7, ¿cuántos pisos ha bajado?",
    "Dos trenes separados 300 km salen a la vez en el mismo sentido a 80 km/h y 70 km/h, ¿cuándo se encuentran?",
    "Un tren sale a 120 km/h y otro 2 horas después a 80 km/h, ¿cuándo lo alcanza?",
    "Un grifo llena un depósito en 3 horas y otro en 20 minutos, ¿cuánto tardan juntos?",
    "¿Cuántos litros al 60% hay que añadir a 10 litros al 30% para obtener una mezcla al 80%?",
])
def test_what_does_not_fit_is_not_answered(text):
    assert detect(text) == []


def test_a_three_digit_number_that_cannot_be_says_so():
    g = detect("Un número de tres cifras suma 12, la cifra de las decenas es el doble que la de las unidades y al invertirlo aumenta 99")[0]
    assert any("no puede ser" in str(n) for n in solve(g.op, g.entry).notes)


def test_rounding_agrees_with_decimal():
    rng = random.Random(7)
    for _ in range(400):
        d = Decimal(rng.randint(-10**7, 10**7)).scaleb(-rng.randint(0, 9))
        k = rng.randint(-3, 7)
        ours = redondeo(format(d, "f"), Trace(), decimales=k)["Redondeado"].replace(",", ".").replace("−", "-")
        assert Fraction(ours) == Fraction(d.quantize(Decimal(1).scaleb(-k), ROUND_HALF_UP)), (d, k)
    assert redondeo("0.0996", Trace(), significativas=2)["Redondeado"] == "0,10"
    assert redondeo("-2.5", Trace(), decimales=0)["Redondeado"] == "−3"
