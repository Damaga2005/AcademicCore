# SPDX-License-Identifier: MIT
"""Programación lineal con dos incógnitas. El oráculo es una malla de fuerza bruta, que no usa vértices ni dualidad."""

from __future__ import annotations

import random
import re
from fractions import Fraction

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import programacion_lineal as PL


def _r(objetivo, restricciones, **mas):
    r = math_solver.solve("programacion_lineal", {"objetivo": objetivo, "restricciones": restricciones, **mas})
    return {f["label"]: f["text"] for f in r.rows}, r


@pytest.mark.parametrize("semilla", range(25))
def test_nadie_mejora_el_optimo_en_una_malla(semilla):
    azar = random.Random(semilla)
    planos = [(azar.randint(1, 6), azar.randint(1, 6), azar.randint(6, 40)) for _ in range(3)]
    texto = "; ".join(f"{a}*x+{b}*y<={c}" for a, b, c in planos) + "; x>=0; y>=0"
    p, q = azar.randint(-5, 5), azar.randint(-5, 5) or 1
    nombres, semiplanos = PL.leer(texto, f"{p}*x+{q}*y")
    r = PL.region(nombres, semiplanos)
    malla = [(Fraction(i, 4), Fraction(j, 4)) for i in range(161) for j in range(161)]
    dentro = [(x, y) for x, y in malla if all(a * x + b * y <= c for a, b, c in planos)]
    enteros = [(x, y) for x, y in dentro if x.denominator == y.denominator == 1]
    f = (Fraction(p), Fraction(q), Fraction(0))
    for mayor, mejor in ((True, max), (False, min)):
        o = PL.optimo(r, f, mayor)
        assert PL.prueba(r, f, o, mayor)
        assert all(a * x + b * y <= c for x, y in o.donde for a, b, c in planos)
        tope = mejor(p * x + q * y for x, y in dentro)
        assert (tope <= o.valor) if mayor else (tope >= o.valor)
        assert PL.enteros(r, f, mayor).valor == mejor(p * x + q * y for x, y in enteros)


def test_enteros_en_una_region_sin_fin():
    filas, _ = _r("30*x+50*y", "2*x+y>=7; x+3*y>=8; x,y>=0", pide="minimo", enteros=True)
    bruta = min((30 * x + 50 * y, x, y) for x in range(30) for y in range(30) if 2 * x + y >= 7 and x + 3 * y >= 8)
    assert filas["Mínimo"] == f"{bruta[0]}, en x = {bruta[1]}, y = {bruta[2]}"


@pytest.mark.parametrize(("objetivo", "restricciones", "etiqueta", "sale"), [
    ("x+y", "x+2*y>=4; x>=0; y>=0", "Máximo", "no hay: la función crece sin límite"),
    ("x+y", "x+y<=4; x>=0; y>=0", "Máximo", "4, en todo el segmento de (4, 0) a (0, 4)"),
    ("x", "x+y>=2; x>=0; y>=0", "Mínimo", "0, en toda la semirrecta que sale de (0, 2) con dirección (0, 1)"),
    ("x+y", "x+y<4; x>=0; y>=0", "Máximo", "no se alcanza: la función se acerca a 4 tanto como se quiera, pero ese borde no entra"),
    ("x+y", "x>=1; x<=0; y>=0", "Región", "vacía: ningún punto cumple todas las restricciones"),
    ("x+y", "x<1; x>=1; y>=0", "Región", "vacía: ningún punto cumple todas las restricciones"),
    ("", "x>=0; y>=0; x+y<=1", "Región", "acotada"),
])
def test_casos_limite(objetivo, restricciones, etiqueta, sale):
    assert _r(objetivo, restricciones)[0][etiqueta] == sale


@pytest.mark.parametrize(("objetivo", "restricciones", "dice"), [
    ("x*y", "x>=0; y<=2", "primer grado"), ("x+y+z", "x>=0; y<=2", "dos incógnitas"), ("x+y", "x>=0; x<=2", "paralelos"), ("x+y", "x+y", "no es una desigualdad"), ("3", "x>=0; y>=0", "siempre lo mismo"),
])
def test_lo_que_no_se_puede_se_dice(objetivo, restricciones, dice):
    with pytest.raises(Exception, match=dice):
        _r(objetivo, restricciones)


@pytest.mark.parametrize(("texto", "entrada"), [
    ("maximiza 3x+2y sujeto a x+y<=4, x>=0, y>=0", ("3x+2y", 3, "maximo")),
    ("máximo de 3x+2y con x+y<=4 y x+3y<=6 y x>=0 y y>=0", ("3x+2y", 4, "maximo")),
    ("minimiza 3 x + 2 y con 2 x + 3 y >= 6, x >= 0, y >= 0", ("3x + 2y", 3, "minimo")),
    ("maximiza 5x+4y con 6x+4y<=24,x+2y<=6,x>=0,y>=0", ("5x+4y", 4, "maximo")),
    ("maximiza la función f(x,y)=0,5x+2y sujeta a: x + y ≤ 4,5; x ≥ 0; y ≥ 0", ("0.5x+2y", 3, "maximo")),
    ("máximo y mínimo de f(x,y)=2x+5y en la región x+y<=10, x>=2, 0<=y<=5", ("2x+5y", 3, None)),
    ("x>=0, y>=0, x+y<=4: halla el máximo de 3x + 2 y", ("3x + 2y", 3, "maximo")),
])
def test_se_lee_escrito_en_una_frase(texto, entrada):
    g = math_detect.detect(texto)[0]
    assert g.op == "programacion_lineal"
    assert (g.entry["objetivo"], len(g.entry["restricciones"].split(";")), g.entry.get("pide")) == entrada


@pytest.mark.parametrize("texto", [
    "máximo de 3x+2y con x+y^2<=4, x>=0, y>=0", "maximiza x+y con x+y<=4, x>=0, y>=0, x²<=3", "área de la región y>=x^2, y<=4", "integral doble de xy en la región x>=0, y>=0, x+y<=1", "minimiza 2 y con x>=4 y x+y>=6",
])
def test_si_una_restriccion_no_se_lee_no_se_propone_nada(texto):
    assert not any(g.op == "programacion_lineal" for g in math_detect.detect(texto))


def test_se_dibuja_la_region_con_sus_vertices():
    _filas, r = _r("x+y", "x+2*y>=4; x>=0; y>=0")
    assert [c[0] for c in r.curves] == ["Región (sigue)", "Vértices"]
    assert all(x + 2 * y >= 4 - 1e-9 and x >= -1e-9 and y >= -1e-9 for x, y in zip(r.curves[0][1], r.curves[0][2]))
    assert any(re.search("sumando", s["title"]) for s in r.steps), "la cota que lo demuestra se enseña"
