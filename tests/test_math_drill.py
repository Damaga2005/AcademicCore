# SPDX-License-Identifier: MIT
"""UI-8: los ejercicios de Matemáticas, sin interfaz (MA-2 y MA-4)."""

from __future__ import annotations

import pytest

from academic_core.application import math_drill as X
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import ejercicios as EJ
from academic_core.domain.circuits.mathlab import ejercicios_formas as F
from academic_core.errors import ValidationError

GRID = [(t, n) for t, _ in X.TOPICS for n, _ in X.LEVELS]


def _as_typed(d):
    rows = X.answer(d)
    return rows[0]["text"] if d.made.tipo in ("matriz", "vector") else "; ".join(r["text"] for r in rows)


@pytest.mark.parametrize("topic, level", GRID)
def test_every_shape_has_a_solution_that_its_own_marker_accepts(topic, level):
    count = len(EJ.formas(topic, level))
    assert count
    seen = set()
    for seed in range(1, 2 * count + 1):
        d = X.make(topic, level, seed)
        seen.add(d.made.id)
        assert d.ask and d.hints and d.write and d.made.dificultad == level
        assert X.check(d, _as_typed(d)).right, (d.made.enunciado, _as_typed(d))
        assert X.steps(d), d.made.enunciado
    assert len(seen) >= count                                # todas las formas salen


@pytest.mark.parametrize("topic", [t for t, _ in X.TOPICS])
def test_the_difficulty_changes_the_exercise(topic):         # MA-2
    said = [{X.make(topic, n, s).made.enunciado for s in range(1, 7)} for n, _ in X.LEVELS]
    assert not said[0] & said[1] and not said[1] & said[2] and not said[0] & said[2]
    assert all(len(s) >= 2 for s in said)


def test_the_same_seed_gives_the_same_and_the_topics_match():
    assert X.make("integrales", "dificil", 7).made == X.make("integrales", "dificil", 7).made
    assert {t for t, _ in X.TOPICS} == set(EJ.TEMAS) == set(F.FORMAS)
    for bad in (("nada", "media", 1), ("limites", "nada", 1)):
        with pytest.raises(ValidationError):
            X.make(*bad)


def _own(tipo, solucion, **kw):
    return X.Drill("limites", "media", 1, "", "", "", [], "", made=EJ.Ejercicio(id="x", tema="limites", asignatura="", tipo=tipo, enunciado="", solucion=solucion, **kw))


@pytest.mark.parametrize("tipo, solution, text, right", [
    ("numero", "3/2", "3/2", True), ("numero", "3/2", "1,5", True), ("numero", "3/2", "x = 1.5", True), ("numero", "3/2", "pi", False), ("numero", "pi", "π", True), ("numero", "sqrt(2)/2", "1/sqrt(2)", True), ("numero", "-2", "−2", True),  # MA-4: pi
    ("expresion", "4*x", "2x+2x", True), ("expresion", "2*x", "x^2", False), ("expresion", "exp(2*x)", "e^(2x)", True), ("expresion", "ln(2)*x", "x·ln(2)", True),
    ("conjunto", ["1", "-2"], "−2; 1", True), ("conjunto", ["1", "-2"], "x = 1, x = −2", True), ("conjunto", ["1", "-2"], "1 y -2", True), ("conjunto", ["1", "-2"], "1", False), ("conjunto", ["ln(2)"], "ln 2", True), ("conjunto", ["1/3"], "1/3; 1/3", True),
    ("vector", [["1", "-1/2", "3"]], "(1, -0.5, 3)", True), ("vector", [["1", "-1/2", "3"]], "1 -1/2 3", True), ("vector", [["1", "-1/2", "3"]], "x = 1, y = -1/2, z = 3", True), ("vector", [["1", "-1/2", "3"]], "1, 2", False),
    ("matriz", [["1", "2"], ["3", "4"]], "1, 2; 3, 4", True), ("matriz", [["1", "2"], ["3", "4"]], "[[1, 2], [3, 4]]", True), ("matriz", [["1", "2"], ["3", "4"]], "1 2\n3 4", True), ("matriz", [["1", "2"], ["3", "4"]], "1, 3; 2, 4", False), ("matriz", [["1", "2"], ["3", "4"]], "(1, 2), (3, 4)", True),
])
def test_reading_what_people_write(tipo, solution, text, right):
    assert X.check(_own(tipo, solution), text).right is right


@pytest.mark.parametrize("tipo, solution, text", [("numero", "1", ""), ("numero", "1", "hola"), ("expresion", "x", "x+"), ("conjunto", ["1"], "a; b"), ("vector", [["1", "2"]], "a, b"), ("matriz", [["1"]], "z")])
def test_what_cannot_be_read_is_not_a_mistake(tipo, solution, text):
    with pytest.raises(ValidationError):
        X.check(_own(tipo, solution), text)


@pytest.mark.parametrize("tipo, solution, text, said", [("numero", "2/3", "0,667", "muy cerca"), ("numero", "2/3", "-2/3", "signo"), ("conjunto", ["1", "2"], "1", "falta"), ("conjunto", ["1", "2"], "1; 3", "vale uno de los 2"), ("vector", [["1", "2", "3"]], "1, 2, 4", "3.º"), ("matriz", [["1", "2"], ["3", "4"]], "1, 2; 3, 5", "fila 2, columna 2"), ("matriz", [["1", "2"], ["3", "4"]], "1, 2", "2 × 2")])
def test_the_mark_says_what_is_wrong(tipo, solution, text, said):
    m = X.check(_own(tipo, solution), text)
    assert not m.right and said in m.text


def test_any_antiderivative_is_right():
    d = _own("expresion", "x^3/3", propiedad="primitiva", datos={"expr": "x^2"})
    assert all(X.check(d, t).right for t in ("x^3/3", "x^3/3 + C", "x^3/3 - 7", "(x^3+1)/3"))
    assert not X.check(d, "x^3").right and not X.check(d, "2x").right


def test_any_orthogonal_basis_of_the_same_space_is_right():
    d = _own("matriz", [], propiedad="ortogonal", datos={"vectores": [[1, 1, 0], [1, 0, 0]]})
    assert X.check(d, "1, 0, 0; 0, 5, 0").right and X.check(d, "1, 1, 0; 1, -1, 0").right
    for bad, why in (("1, 0, 0; 0, 0, 1", "subespacio"), ("1, 1, 0; 1, 0, 0", "perpendiculares"), ("1, 0, 0", "2 vectores"), ("0, 0, 0; 1, 0, 0", "nulo")):
        m = X.check(d, bad)
        assert not m.right and why in m.text
    unit = _own("matriz", [], propiedad="ortonormal")
    assert X.check(unit, "1/sqrt(2), 1/sqrt(2); 1/sqrt(2), -1/sqrt(2)").right and not X.check(unit, "1, 1; 1, -1").right


def test_the_same_complex_number_written_otherwise():
    d = _own("expresion", "3/2 + 1/2i", propiedad="complejo")
    assert X.check(d, "(3+i)/2").right and X.check(d, "1,5 + 0,5i").right and not X.check(d, "3/2 - i/2").right


@pytest.mark.parametrize("text, value", [("ln|x|", "1/x"), ("ln|x-1|", "1/(x - 1)"), ("3*ln|x+2|-|x|", None)])
def test_the_engine_reads_the_bars_it_writes(text, value):
    got = C.calcular(C.Peticion("derivar", {"expr": text, "var": "x"})).exacto
    assert value is None or got == value


def test_a_derivative_carries_no_plus_zero():
    assert "+ 0" not in C.calcular(C.Peticion("derivar", {"expr": "ln(x^2+4)/x", "var": "x"})).exacto


@pytest.mark.parametrize("f, rule", [("x*exp(3*x)", "primitiva.partes"), ("ln(x)", "primitiva.partes"), ("6*x*cos(3*x^2)", "primitiva.cambio"), ("ln(x)/x", "primitiva.cambio"), ("5*x^4+5*cos(6*x)", "primitiva.terminos"), ("(x+3)/(x^2-3*x+2)", "primitiva.fracciones_simples")])
def test_an_antiderivative_says_how(f, rule):
    r = C.calcular(C.Peticion("primitiva", {"expr": f}))
    assert rule in [p.rule for p in r.traza.steps] and r.sello.verdict == "verificado"


def test_an_antiderivative_with_letters_is_checked():
    r = C.calcular(C.Peticion("primitiva", {"expr": "a*x^2"}))
    assert r.sello.verdict == "verificado" and "a > 0" in "".join(p.label for p in r.traza.steps)
