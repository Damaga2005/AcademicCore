# SPDX-License-Identifier: MIT
"""Tantos por ciento hacia atrás, el IVA que ya va dentro, ángulos de polígonos y quien alcanza a quien; las respuestas, hechas a mano."""

from __future__ import annotations

import pytest

from academic_core.application import math_solver
from academic_core.application.math_detect import detect


def _say(phrase: str) -> list[str]:
    g = detect(phrase)
    assert g, phrase
    s = math_solver.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok"
    return [r["text"] for r in s.rows]


@pytest.mark.parametrize("phrase", [
    "Un producto cuesta 121 € con IVA del 21 %. ¿Cuánto cuesta sin IVA?",                 # antes sumaba el IVA otra vez: 146,41
    "Un producto cuesta 121 € con el IVA del 21 % incluido. ¿Cuál es su precio sin IVA?",
    "Un producto cuesta 121 € con IVA. Si el IVA es del 21 %, ¿cuánto cuesta sin IVA?",
    "Si el precio con IVA (21 %) es 121 €, ¿cuál es el precio sin IVA?",
    "¿Cuánto cuesta sin IVA un producto de 121 € con IVA del 21 %?",
    "121 € IVA incluido (21 %), ¿base imponible?",
    "Quita el IVA del 21 % a 121 €",
])
def test_quitar_el_iva_es_dividir(phrase):
    assert _say(phrase) == ["100", "21"]


@pytest.mark.parametrize(("phrase", "rows"), [
    ("Un producto cuesta 100 € sin IVA. ¿Cuánto cuesta con un IVA del 21 %?", ["121", "21"]),
    ("Un producto cuesta 100 € sin IVA. ¿Cuánto IVA se paga si es del 21 %?", ["121", "21"]),
    ("Añade el IVA del 10 % a 80 €", ["88", "8"]),
    ("Un libro cuesta 20,80 € con el 4 % de IVA. ¿Cuánto IVA se paga?", ["20", "0,8"]),
    ("Unos zapatos rebajados un 20 % cuestan 40 €. ¿Cuánto costaban antes?", ["50", "10"]),
    ("Unos zapatos cuestan 40 € con un descuento del 20 %. ¿Cuánto costaban sin descuento?", ["50", "10"]),
    ("Tras subir un 10 % el alquiler es de 550 €. ¿Cuánto era antes?", ["500", "50"]),
    ("Un coche que ha perdido el 30 % de su valor vale 14000 €. ¿Cuánto valía nuevo?", ["20000", "6000"]),
    ("Una población tiene 9000 habitantes después de perder un 10 %. ¿Cuántos tenía?", ["10000", "1000"]),
    ("Unos zapatos costaban 50 € y se rebajan un 20 %. ¿Cuánto cuestan?", ["40", "10"]),
    ("Una población de 9000 habitantes crece un 10 %. ¿Cuántos habitantes tendrá?", ["9900", "900"]),
    ("Si 30 es el 15 % de un número, ¿cuál es el número?", ["200"]),
    ("El 20 % de los alumnos son 6. ¿Cuántos alumnos hay?", ["30"]),
    ("En una clase de 30, el 40 % son chicos. ¿Cuántas chicas hay?", ["18"]),
    ("En una clase de 30 alumnos, el 40 % son chicos. ¿Cuántos chicos hay?", ["12"]),
    ("De 50 alumnos han aprobado el 70 %. ¿Cuántos han suspendido?", ["15"]),
    ("¿Cuánto mide cada ángulo de un octógono regular?", ["135"]),
    ("¿Cuánto mide el ángulo central de un hexágono regular?", ["60"]),
    ("¿Cuánto suman los ángulos de un pentágono?", ["540"]),
    ("Un triángulo tiene ángulos de 40° y 65°. ¿Cuánto mide el tercero?", ["75"]),
    ("Un tren sale a las 9:00 a 80 km/h y otro a las 10:00 a 120 km/h en el mismo sentido. ¿Cuándo lo alcanza?", ["2"]),
    ("Dos coches salen del mismo punto, uno hacia el norte a 60 km/h y otro hacia el este a 80 km/h. ¿A qué velocidad se separan?", ["100"]),
])
def test_con_su_respuesta(phrase, rows):
    assert _say(phrase) == rows


def test_la_hora_del_alcance_se_dice():
    assert "a las 12:00" in detect("Un tren sale a las 9:00 a 80 km/h y otro a las 10:00 a 120 km/h en el mismo sentido. ¿Cuándo lo alcanza?")[0].why


def test_un_globo_que_se_aleja_de_quien_lo_mira():
    # d² = 40² + h², así que d·d′ = h·h′: 50·d′ = 30·3
    assert _say("Un globo asciende verticalmente a 3 m/s y un observador está a 40 m del punto de salida. ¿A qué velocidad se aleja el globo del observador cuando está a 30 m de altura?")[0] == "1,8 m/s"


def test_paralelas_con_pregunta():
    assert _say("¿Son paralelas las rectas 2x-3y=1 y 4x-6y=5?")[0] == "rectas paralelas"


@pytest.mark.parametrize("phrase", [
    "Un producto cuesta 100 € sin IVA del 21 %. ¿Cuánto cuesta sin IVA?",                       # ya lo dice
    "Un vendedor gana un 25 % vendiendo a 50 €. ¿Cuánto le costó?",                             # ¿sobre la compra o sobre la venta?
    "En una clase de 31, el 40 % son chicos. ¿Cuántas chicas hay?",                              # 12,4 chicos
    "¿Cuánto mide cada ángulo de un pentágono?",                                                 # si no es regular, no se sabe
    "Un triángulo tiene ángulos de 100° y 95°. ¿Cuánto mide el tercero?",
    "Un tren sale a las 9:00 a 120 km/h y otro a las 10:00 a 80 km/h en el mismo sentido. ¿Cuándo lo alcanza?",
])
def test_no_se_inventa(phrase):
    assert detect(phrase) == []


@pytest.mark.parametrize("text, said", [
    ("¿Cuánto cuesta con un IVA del 21 % un producto que cuesta 100 € sin IVA?", "121"),
    ("¿Cuánto cuesta con un IVA del 21 %? Un producto cuesta 100 € sin IVA.", "121"),
    ("Un producto cuesta 100 € sin IVA. ¿Cuánto cuesta con un IVA del 21 %?", "121"),
    ("¿Cuánto cuesta sin IVA un producto que cuesta 121 € con un IVA del 21 %?", "100"),
    ("¿Cuánto cuesta sin IVA? Un producto cuesta 121 € con un IVA del 21 %.", "100"),
])
def test_the_price_says_of_itself_if_it_carries_vat(text, said):
    from academic_core.application import math_detect, math_solver

    (g, *_others) = math_detect.detect(text)
    assert math_solver.solve(g.op, g.entry).rows[0]["text"] == said
