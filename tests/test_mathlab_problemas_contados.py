# SPDX-License-Identifier: MIT
"""Problemas contados que se resuelven con una fórmula, áreas con una sola recta vertical, grados y mcd con mcm.

El valor bueno se calcula aquí aparte, con fracciones, ``math`` o contando de uno en uno.
"""

from __future__ import annotations

import math

import pytest
import sympy as sp

from academic_core.application import math_solver
from academic_core.application.math_detect import detect
from academic_core.application.math_text import pretty
from academic_core.errors import AcademicCoreError


def _pide(texto):
    g = detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok", (texto, r.seal)
    return r, [f["text"] for f in r.rows]


def _num(t):
    return float(sp.N(sp.sympify(t.replace("·", "*").replace("π", "pi").replace("√", "sqrt").replace("sqrt3", "sqrt(3)"))))


_LLENADO = next(t / 1000 for t in range(1, 10000) if t / 3000 + t / 6000 >= 1)
_DIAGONALES = sum(1 for i in range(8) for j in range(i + 1, 8) if (j - i) % 8 not in (1, 7))


@pytest.mark.parametrize(("texto", "bueno"), [
    ("un grifo llena un depósito en 3 horas y otro en 6 horas, ¿cuánto tardan los dos juntos?", _LLENADO),
    ("dos coches salen a la vez de dos ciudades separadas 300 km, uno a 80 km/h y otro a 70 km/h, ¿cuándo se encuentran?", 300 / 150),
    ("mezclo 10 kg de café de 8 €/kg con 5 kg de 11 €/kg, ¿a qué precio sale la mezcla?", (80 + 55) / 15),
    ("¿cuál es el precio original si tras un 20% de descuento cuesta 80 €?", 100),
    ("precio sin IVA si con el 21% de IVA cuesta 121 €", 100),
    ("un artículo de 50 € tiene un 21% de IVA, ¿cuánto cuesta?", 60.5),
    ("la suma de los ángulos de un polígono de 7 lados", 900),
    ("¿cuánto mide el ángulo interior de un hexágono regular?", 120),
    ("¿cuántas diagonales tiene un polígono de 8 lados?", _DIAGONALES),
    ("desde un punto a 20 m de un árbol se ve la punta con un ángulo de 40 grados, ¿qué altura tiene?", 20 * math.tan(math.radians(40))),
    ("la sombra de un poste mide 4 m cuando el sol está a 60 grados, ¿cuánto mide el poste?", 4 * math.tan(math.radians(60))),
    ("una escalera de 5 m se apoya en una pared a 3 m de la base, ¿a qué altura llega?", 4),
    ("interpola x=1.5 entre (1,2) y (2,5)", 3.5),
    ("interpolación lineal de (1,2) y (2,5) en 1.5", 3.5),
    ("suma de los infinitos términos de 1, 1/2, 1/4", sum(0.5**k for k in range(60))),
    ("error relativo de aproximar pi por 3.14", abs(math.pi - 3.14) / math.pi),
    ("error absoluto de aproximar 2/3 por 0.67", 0.67 - 2 / 3),
    ("halla la razón de semejanza de dos cuadrados de áreas 4 y 25", 2.5),
    ("razón de semejanza de dos esferas de volúmenes 8 y 27", 1.5),
])
def test_una_formula(texto, bueno):
    assert _num(_pide(texto)[1][0]) == pytest.approx(bueno, rel=1e-3 if bueno == _LLENADO else 1e-9)


def test_edades_con_la_suma():
    _r, filas = _pide("la suma de las edades de un padre y su hijo es 50 y dentro de 5 años el padre tendrá el triple que el hijo")
    assert filas == ["x = 40", "y = 10"] and 40 + 5 == 3 * (10 + 5)
    _r, filas = _pide("la suma de las edades de Ana y Luis es 30 y hace 5 años Luis tenía el triple que Ana")
    assert filas == ["x = 10", "y = 20"]
    assert not detect("la suma de las edades de Ana y Luis es 30 y hace 5 años Pedro tenía el triple que Ana")


@pytest.mark.parametrize("texto", [
    "suma de los infinitos términos de 1, 2, 4", "suma de los infinitos términos de 1, 1/2, 1/3",
    "una escalera de 5 m se apoya en una pared a 30 cm de la base, ¿a qué altura llega?",
    "un grifo llena un depósito en 3 horas y otro en 40 minutos, ¿cuánto tardan los dos juntos?",
])
def test_lo_que_no_se_puede_leer_no_se_propone(texto):
    assert not detect(texto)


def test_parabola_por_el_vertice():
    _r, filas = _pide("halla la ecuación de la parábola con vértice (1,2) que pasa por (3,6)")
    y = lambda x: _num(filas[0].replace("²", "**2").replace("x", f"({x})"))  # noqa: E731
    assert y(3) == 6 and y(1) == 2 and y(0) == y(2) == 3


def test_mcd_y_mcm():
    _r, filas = _pide("mcd y mcm de 24 y 36")
    assert filas[0].startswith("mcd(24, 36) = 12") and filas[1] == f"mcm(24, 36) = {math.lcm(24, 36)}"
    assert "Cuántos" in {f["label"] for f in _pide("¿cuántos divisores tiene 360?")[0].rows}


def test_area_con_una_sola_recta_vertical():
    for texto, bueno in (("área limitada por y=ln x, y=0 y x=e", 1), ("halla el área entre ln x, el eje x y x=e", 1), ("área limitada por y=x³, y=0 y x=-2", 4)):
        r, _f = _pide(texto)
        assert r.approx.replace(",", ".") == "" and bueno == 1 or float((r.approx or str(bueno)).replace(",", ".")) == pytest.approx(bueno)
        assert f"= {bueno}" in r.rows[0]["text"]
    with pytest.raises(AcademicCoreError):                      # dos cortes: no se sabe qué recinto es
        math_solver.solve("aplicacion_integral", {"tipo": "area", "f": "x^2", "g": "x", "b": "3"})


@pytest.mark.parametrize(("texto", "n"), [("resuelve 2 sen²x - 1 = 0 entre 0 y 360 grados", 4), ("resuelve sen x = 1/2 en [0º, 360º]", 2)])
def test_ecuaciones_en_grados(texto, n):
    assert len(_pide(texto)[1]) == n


def test_las_raices_cubicas_se_leen():
    assert (pretty("raiz(2, 3)"), pretty("2*raiz(x+1, 3)"), pretty("raiz(2, 5)"), pretty("raiz(5, 4)")) == ("∛2", "2·∛(x+1)", "raiz(2, 5)", "∜5")
