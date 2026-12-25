# SPDX-License-Identifier: MIT
"""Rebajas, cosas que pierden valor, coincidencias, números de dos cifras, edades y restos de polinomios: la cuenta hecha aparte."""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from academic_core.application import math_solver
from academic_core.application.math_detect import detect


def _rows(text: str) -> list[str]:
    g = detect(text)[0]
    s = math_solver.solve(g.op, g.entry)
    assert s.seal["id"] == "ok"
    return [r["text"] for r in s.rows]


@pytest.mark.parametrize(("text", "out"), [
    ("Un artículo cuesta 80 euros y se rebaja un 25 %. ¿Cuál es el precio final?", "60"),
    ("Tengo un abrigo de 120 euros con un descuento del 30 %. ¿Cuánto hay que pagar?", "84"),
    ("Tras una subida del 20 % un producto cuesta 60 euros. ¿Cuánto costaba antes?", "50"),
    ("Un móvil cuesta 242 euros con el 21 % de IVA incluido. ¿Cuánto costaba sin IVA?", "200"),
    ("Una camisa sube un 10 % y luego baja un 10 %. ¿Cuánto cuesta si valía 50 euros?", "49,5"),
    ("Un libro costaba 25 euros y ahora cuesta 20 euros. ¿Qué descuento tiene?", "-20 %"),
    ("Dos autobuses salen cada 12 y 18 minutos. Si coinciden a las 8:00, ¿cuándo vuelven a coincidir?", str(math.lcm(12, 18))),
    ("Ana va a la biblioteca cada 6 días y Luis cada 8 días. Hoy coinciden. ¿Dentro de cuántos días volverán a coincidir?", str(math.lcm(6, 8))),
    ("Una madre tiene 35 años y su hija 5. ¿Dentro de cuántos años tendrá el doble que su hija?", "x = 25"),
    ("Un padre tiene 40 años y su hijo 10. ¿Dentro de cuántos años la edad del padre será el triple?", "x = 5"),
    ("Halla el valor de k para que el polinomio x^3+kx^2-5x+6 sea divisible por x-1", "k = -2"),
    ("Halla a para que el resto de dividir x^3-ax+2 entre x-2 sea 4", "a = 3"),
    ("Calcula m para que x+2 sea factor de x^2+mx+6", "m = 5"),
])
def test_una_respuesta(text, out):
    got = _rows(text)[0]
    assert got == out


@pytest.mark.parametrize(("text", "value"), [
    ("Un coche se deprecia un 15 % cada año. Si costó 20000 euros, ¿cuánto vale a los 4 años?", 20000 * 0.85 ** 4),
    ("Un pueblo de 8000 habitantes aumenta un 2 % anual. ¿Cuántos tendrá dentro de 10 años?", 8000 * 1.02 ** 10),
])
def test_cada_año_lo_mismo(text, value):
    assert float(_rows(text)[0].strip("≈ ").replace(",", ".")) == pytest.approx(value, rel=1e-6)


@pytest.mark.parametrize(("text", "total", "step"), [
    ("Un número de dos cifras suma 9 y si se invierte aumenta en 27. ¿Cuál es?", 9, 27),
    ("Las cifras de un número de dos cifras suman 11 y al invertirlo disminuye en 9. Hállalo", 11, -9),
])
def test_un_numero_de_dos_cifras(text, total, step):
    only = [10 * x + y for x in range(1, 10) for y in range(10) if x + y == total and 10 * y + x == 10 * x + y + step]
    assert len(only) == 1 and str(only[0]) in _rows(text)


@pytest.mark.parametrize("text", [
    "Un artículo de 80 euros tiene un margen del 25 %. ¿Cuál es el precio de venta?",      # sobre el coste o sobre la venta: no se dice
    "Un artículo cuesta 80 euros y se rebaja un 125 %. ¿Cuál es el precio final?",
    "Un artículo cuesta 80 euros y varía un 25 %. ¿Cuál es el precio final?",
    "Un padre tiene 40 años y su hijo 10. ¿Dentro de cuántos años sumarán el triple?",
])
def test_lo_que_no_esta_claro_no_se_contesta(text):
    assert not detect(text)


def test_un_precio_va_con_decimales_y_dice_los_pasos():
    s = math_solver.solve("porcentajes", {"calculo": "precio", "precio": "50", "porcentajes": ["10", "-10"], "antes": False})
    assert {r["label"]: r["text"] for r in s.rows} == {"El precio final": "49,5", "Diferencia": "0,5", "En total cambia": "-1 %"}
    back = math_solver.solve("porcentajes", {"calculo": "precio", "precio": "49.5", "porcentajes": ["10", "-10"], "antes": True})
    assert back.rows[0]["text"] == "50"


@pytest.mark.parametrize("entry", [{"precio": "50", "porcentajes": ["-100"]}, {"precio": "0", "porcentajes": ["10"]}, {"precio": "50", "porcentajes": []}, {"precio": "x", "porcentajes": ["10"]}])
def test_un_precio_imposible(entry):
    with pytest.raises(Exception, match="BAD_INPUT|DOMAIN"):
        math_solver.solve("porcentajes", {"calculo": "precio", **entry})
