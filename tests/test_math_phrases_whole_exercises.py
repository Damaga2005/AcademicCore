# SPDX-License-Identifier: MIT
"""Ejercicios enteros, con sus apartados y con funciones o matrices que ya tienen nombre."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect as D
from academic_core.application import math_solver as M

F = "Sea f(x) = x^2. "
A = "Sean A = [1, 2; 3, 4] y B = [0, 2; 1, 0]. "
C = "Dada la función f(x) = x^3 - 3x, "
FG = "Dadas f(x) = x^2 y g(x) = x+2, "


@pytest.mark.parametrize("texto, sale", [
    (F + "Calcula la integral de f entre 0 y 1", "1/3"),            # antes, la de una letra f: 1/2
    (F + "Halla la derivada de f", "2·x"),
    (A + "Calcula la inversa de A.", "[-2, 1; 3/2, -1/2]"),           # antes solo decía que tiene
    (A + "Halla la matriz inversa de B", "[0, 1; 1/2, 0]"),
    (A + "Calcula el determinante de B.", "-2"),
    (A + "Calcula la traspuesta de A", "[1, 3; 2, 4]"),
    ("Sea A = [2, 0; 0, 3]. ¿Cuáles son los autovalores de A?", "λ = 2, 3"),
    ("Sea A = [2, 1; 0, 3]. Diagonaliza A", "D = diag(2, 3)"),
    (A + "¿Tiene inversa A?", "su determinante es -2"),
    ("Sea A = [1, a; 3, 4]. ¿Para qué valores de a tiene inversa A?", "a ≠ 4/3")])
def test_lo_que_tiene_nombre(texto, sale):
    g = D.detect(texto)[0]
    s = M.solve(g.op, g.entry)
    assert s.rows[0]["text"] == sale and s.seal["id"] == "ok"


@pytest.mark.parametrize("texto, area", [
    (C + "calcula el área encerrada con el eje OX", "9/2"), (C + "calcula el área que encierra con el eje OX.", "9/2"), (C + "calcula el área limitada por su gráfica y el eje OX", "9/2"),
    (FG + "calcula el área de la región limitada por las gráficas de f y g", "9/2"), (FG + "halla el área entre f y g", "9/2"),
    ("Área entre las gráficas de x^2 y x+2", "9/2"), ("Área bajo la gráfica de x^2 de 0 a 3", "9")])
def test_areas(texto, area):
    g = D.detect(texto)[0]
    assert f" = {area}" in M.solve(g.op, g.entry).rows[0]["text"]


def test_un_extremo_con_raices_no_abre_un_tramo_de_anchura_cero():
    texto = M.solve("aplicacion_integral", {"tipo": "area", "f": "x^2", "g": "x+1"}).rows[0]["text"]
    assert texto.count("∫") == 1 and texto.endswith("5/6*sqrt(5) ≈ 1,863389981")


def test_un_apartado_que_no_se_entiende_no_esconde_los_demas():
    t = "Sea f(x) = x^2 - 4. a) Calcula f'(x). b) ¿De qué color es? c) Calcula la integral de f entre 0 y 3."
    found = D.detect(t)
    assert [g.why.split(":")[0] for g in found] == ["Apartado a", "Apartado c"] and D.unread(t, found) == ("b",)
    assert M.solve(found[1].op, found[1].entry).rows[0]["text"] == "-3"


def test_si_se_entienden_todos_no_se_dice_que_falte_ninguno():
    t = A + "a) Calcula A·B. b) Calcula la inversa de A. c) Resuelve A·X = B."
    found = D.detect(t)
    assert [g.why[:10] for g in found] == ["Apartado a", "Apartado b", "Apartado c"] and not D.unread(t, found)
    assert D.detect("a) ¿Qué hay de comer? b) ¿Y de cenar?") == [] and D.unread("a) x b) y", []) == ()
