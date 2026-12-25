# SPDX-License-Identifier: MIT
"""Múltiplos entre dos números, días seguidos, tirar hasta que sale, series con puntos suspensivos y la parte entera."""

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


@pytest.mark.parametrize(("d", "a", "b"), [(7, 100, 500), (7, 98, 497), (3, 1, 2), (12, 24, 24), (5, 11, 14)])
def test_multiplos_contados_uno_a_uno(d, a, b):
    assert _say(f"¿Cuántos múltiplos de {d} hay entre {a} y {b}?") == [str(sum(k % d == 0 for k in range(a, b + 1)))]


@pytest.mark.parametrize(("phrase", "answer"), [
    ("¿Cuántos números divisibles por 9 hay de tres cifras?", "100"),
    ("¿Cuántos múltiplos de 5 hay menores que 100?", "19"),
    ("¿Cuántos múltiplos de 5 hay hasta 100?", "20"),
    ("La probabilidad de que llueva es 0,3. ¿Cuál es la probabilidad de que no llueva en 3 días seguidos?", "343/1000"),
    ("La probabilidad de que llueva es del 30 %. ¿Cuál es la probabilidad de que llueva 3 días seguidos?", "27/1000"),
    ("Una moneda se lanza hasta que sale cara. ¿Cuál es la probabilidad de necesitar más de 3 tiradas?", "1/8"),
    ("Se lanza un dado hasta que sale un 6. ¿Probabilidad de que haga falta más de 3 tiradas?", "125/216"),
    ("Se lanza una moneda hasta sacar cara. Probabilidad de que salga en la tercera tirada", "1/8"),
    ("Halla un vector perpendicular a (1,2,3) y (0,1,1)", "u×v = (-1, -1, 1)"),
    ("Calcula el rango de la matriz (1,2,3;2,4,6;1,0,1)", "2"),
    ("Σ 1/2^n desde n=0 hasta infinito", "2"),
    ("¿Dónde es creciente x^2-4x?", "(2, +∞)"),
    ("¿En qué intervalos es cóncava la función x^3-3x^2?", "cóncava hacia arriba (∪) en: (1, +∞)"),
    ("intervalos de concavidad de x^3-3x^2", "cóncava hacia arriba (∪) en: (1, +∞)"),
])
def test_frases_con_su_respuesta(phrase, answer):
    assert _say(phrase)[0] == answer


@pytest.mark.parametrize(("phrase", "total"), [("Calcula la suma de la serie 1+1/2+1/4+1/8+...", "2"), ("1/2+1/4+1/8+…", "1"), ("¿Cuánto vale 1+1/3+1/9+1/27+...?", "3/2")])
def test_suma_sin_fin_geometrica(phrase, total):
    assert total in _say(phrase)


@pytest.mark.parametrize("phrase", [
    "1+1/2+1/3+1/4+...",                             # no es geométrica: no se adivina la regla
    "1+2+4+8+...",                                   # no tiene suma
    "Una empresa fabrica tornillos con media 5 cm y desviación típica 0,1 cm. ¿Qué porcentaje mide entre 4,9 y 5,1?",      # no dice que sea una normal
    "Se lanza un dado hasta que sale cara. ¿Probabilidad de más de 3 tiradas?",
])
def test_no_se_adivina(phrase):
    assert detect(phrase) == []


@pytest.mark.parametrize(("expr", "shown"), [
    ("floor(3.7)", "3"), ("floor(-3.2)", "-4"), ("ceil(-3.2)", "-3"), ("floor(5)", "5"), ("ceil(5)", "5"), ("sign(-3)", "-1"), ("sign(0)", "0"),
    ("floor(sqrt(10))", "3"), ("floor(pi)+ceil(e)", "6"), ("ceil(2.1)+x", "3 + x"), ("floor(x/2)", "⌊x/2⌋"), ("ceil(x/2)", "⌈x/2⌉"),
])
def test_parte_entera(expr, shown):
    assert [r["text"] for r in math_solver.solve("simplificar", expr).rows][0] == shown


def test_en_el_borde_de_un_entero_no_se_redondea():
    # (√2)² es 2 exacto; con decimales saldría 2,0000000000000004 y ⌈…⌉ daría 3
    assert [r["text"] for r in math_solver.solve("simplificar", "ceil(sqrt(2)*sqrt(2))").rows][0] in ("2", "⌈√2·√2⌉", "⌈√2²⌉")
