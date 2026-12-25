# SPDX-License-Identifier: MIT
"""Progresiones, recurrencias, ecuaciones con enteros, curvatura, centro de masas, recorrido y singularidades esenciales: casos con respuesta conocida y comprobaciones por otro camino (fuerza bruta, integrales y puntos de la curva)."""

from __future__ import annotations

import math
import random
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import curvatura, diofantica, mvexpr_evaluacion_especiales, mvexpr_parser, progresiones, recurrencia_general
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def _filas(texto: str) -> dict[str, str]:
    g = detect(texto)
    assert g, f"no se entiende «{texto}»"
    r = solve(g[0].op, g[0].entry)
    assert r.seal["id"] != "bad", (texto, r.seal)
    return {f["label"]: f["text"] for f in r.rows}


def _una(texto: str) -> str:
    return next(iter(_filas(texto).values()))


def _valor(texto: str, **env: float) -> float:
    return mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(texto), env)


# -- progresiones
@pytest.mark.parametrize(("frase", "fila", "valor"), [
    ("suma de los 10 primeros términos de una progresión aritmética con a1=2 y d=3", "Suma de los 10 primeros", "155"),
    ("progresión geométrica a1=3 r=2 término 8", "Término 8", "384"),
    ("progresión aritmética con a3=8 y a7=20", "Diferencia", "3"),
    ("suma de los 20 primeros términos de la progresión aritmética 2, 5, 8", "Suma de los 20 primeros", "610"),
    ("suma de una progresión geométrica de primer término 3 y razón 1/2", "Suma de todos", "6"),
    ("término general de 2,5,8,11", "El siguiente", "14"),
    ("siguiente término de 1, 4, 9, 16", "El siguiente", "25"),
])
def test_progressions_as_they_are_asked(frase, fila, valor):
    assert _filas(frase)[fila] == valor


def test_a_progression_that_is_not_one_is_not_accepted():
    assert not any(g.op == "discreta" for g in detect("suma de los 5 primeros términos de la progresión aritmética 2, 5, 9"))


def test_two_terms_an_even_distance_apart_leave_two_ratios():
    r = progresiones.halla("geometrica", {"lugar": 1, "termino": 2, "lugar2": 3, "termino2": "1/2"}, Trace())
    assert {p.paso for p in r} == {Fraction(1, 2), Fraction(-1, 2)}
    with pytest.raises(AcademicCoreError):
        progresiones.halla("geometrica", {"lugar": 1, "termino": 1, "lugar2": 3, "termino2": -4}, Trace())


def test_the_general_term_gives_back_the_terms_or_says_nothing():
    rnd = random.Random(7)
    for _ in range(60):
        a, b, c = (rnd.randint(-5, 5) for _ in range(3))
        v = [a * n * n + b * n + c for n in range(1, 7)]
        t = str(progresiones.termino_general(v, Trace())["Término general"]).removeprefix("aₙ = ")
        assert [round(_valor(t, n=n)) for n in range(1, 7)] == v
    for lista in ([1, 2, 4], [2, 3, 5]):                   # tres términos que no son ni aritmética ni geométrica no bastan
        if lista == [1, 2, 4]:
            continue
        with pytest.raises(AcademicCoreError):
            progresiones.termino_general(lista, Trace())
    with pytest.raises(AcademicCoreError):
        progresiones.termino_general([1, 1, 2, 3, 5], Trace())          # sin términos de sobra que lo confirmen
    assert progresiones.termino_general([1, 1, 2, 3, 5, 8], Trace())["El siguiente"] == "13"


# -- recurrencias
def test_a_recurrence_formula_against_adding_up():
    rnd = random.Random(3)
    hechas = 0
    for _ in range(80):
        r1, r2 = rnd.randint(-3, 3), rnd.randint(-3, 3)
        c = [r1 + r2, -r1 * r2]
        k, ini = rnd.randint(-2, 2), [rnd.randint(-4, 4), rnd.randint(-4, 4)]
        if not any(c) or not c[1]:
            continue
        e, _lista = recurrencia_general.formula(c, k, ini, 0, Trace())
        a = list(ini)
        while len(a) < 9:
            a.append(c[0] * a[-1] + c[1] * a[-2] + k)
        for n in range(9):
            assert mvexpr_evaluacion_especiales.valor_real(e, {"n": n}) == pytest.approx(a[n], abs=1e-6)
        hechas += 1
    assert hechas > 30


@pytest.mark.parametrize(("frase", "n", "vale"), [
    ("recurrencia a_n = a_{n-1} + a_{n-2}, a_0=0, a_1=1", 10, 55),
    ("a(n+1)=2a(n)+1, a(0)=1", 5, 63),
    ("x_n = 5x_{n-1} - 6x_{n-2}, x_0=1, x_1=0", 4, -114),
    ("u_{n+1} = u_n + 3, u_1 = 5", 4, 14),
])
def test_recurrences_as_they_are_written(frase, n, vale):
    assert _valor(_filas(frase)["aₙ"], n=n) == pytest.approx(vale)


def test_a_recurrence_with_a_cubic_or_other_shape_is_refused():
    with pytest.raises(AcademicCoreError):
        recurrencia_general.formula([0, 0, 2], 0, [1, 0, 1], 0, Trace())
    assert not any(g.op == "discreta" for g in detect("a_n = n*a_{n-1}, a_0=1"))
    assert not any(g.op == "discreta" for g in detect("a_n = a_{n-1}^2, a_0=1"))


# -- enteros
def test_integer_solutions_against_trying_them_all():
    rnd = random.Random(5)
    for _ in range(150):
        a, b, c = (rnd.choice([-1, 1]) * rnd.randint(1, 9) for _ in range(3))
        fuerza = {(x, y) for x in range(-30, 31) for y in range(-60, 61) if a * x + b * y == c}
        r = diofantica.resuelve(a, b, c, Trace())
        if r.get("Soluciones enteras") == "ninguna":
            assert not fuerza
            continue
        x, y = (r[k].replace("−", "-").replace("·", "*") for k in ("x", "y"))
        vistas = {(round(_valor(x, t=t)), round(_valor(y, t=t))) for t in range(-80, 81)}
        assert fuerza <= vistas
        assert all(a * u + b * v == c for u, v in vistas)


@pytest.mark.parametrize(("frase", "valor"), [
    ("x ≡ 2 mod 3, x ≡ 3 mod 5", "x ≡ 8 (mod 15)"), ("17 mod 5", "17 ≡ 2 (mod 5)"), ("-7 mod 3", "-7 ≡ 2 (mod 3)"), ("euler phi de 36", "φ(36) = 12"),
    ("101101 en decimal", "101101 en base 2 es 45 en base 10"), ("FF en decimal", "FF en base 16 es 255 en base 10"), ("es 91 primo", "91 = 7·13"),
    ("de cuántas formas se pueden ordenar 5 libros", "120"), ("formas de elegir 3 personas de un grupo de 10", "120"), ("permutaciones con repetición de AABBC", "30"),
])
def test_counting_and_integers_as_they_are_asked(frase, valor):
    assert _una(frase) == valor


@pytest.mark.parametrize(("frase", "fila", "valor"), [
    ("probabilidad de sacar 2 ases de una baraja de 40 al sacar 2 cartas", "P(X=2)", Fraction(1, 130)),
    ("distribución binomial n=10 p=0.5 P(X=5)", "P(X=5)", Fraction(63, 256)),
    ("esperanza de una exponencial de lambda 2", "E[X]", Fraction(1, 2)),
    ("varianza de una uniforme entre 0 y 4", "Var X", Fraction(4, 3)),
    ("Poisson de media 3, P(X=2)", "E[X]", Fraction(3)),
])
def test_laws_of_probability_as_they_are_asked(frase, fila, valor):
    assert Fraction(_filas(frase)[fila]) == valor


def test_a_truth_table_shows_the_table():
    f = _filas("tabla de verdad p -> q")
    assert [f[k] for k in ("p = V, q = V", "p = V, q = F", "p = F, q = V", "p = F, q = F")] == ["verdadera", "falsa", "verdadera", "verdadera"]
    assert "tautología" in _filas("tabla de verdad p o no p")["Es"]
    assert "contradicción" in _filas("tabla de verdad p y no p")["Es"]


# -- curvas
@pytest.mark.parametrize(("curva", "t0"), [(["t", "t^2"], "1"), (["t", "sin(t)"], "pi/3"), (["2*cos(t)", "sin(t)"], "pi/4"), (["cos(t)", "sin(t)", "t"], "1"), (["t", "t^2", "t^3"], "1/2"), (["exp(t)", "t"], "0")])
def test_curvature_against_the_circle_through_three_points(curva, t0):
    r = [mvexpr_parser.parse(c) for c in curva]
    p = mvexpr_parser.parse(t0)
    k = curvatura.calcula(r, "t", p, Trace())["Curvatura"]
    x = mvexpr_evaluacion_especiales.valor_real(p, {})
    assert mvexpr_evaluacion_especiales.valor_real(k, {}) == pytest.approx(curvatura.por_puntos(r, "t", x), rel=1e-4)


def test_curvature_of_a_circle_and_of_a_cusp():
    assert _una("curvatura de (3*cos(t), 3*sin(t))") == "1/3"
    f = _filas("curvatura de y=x^2 en x=1")
    assert f["Centro de curvatura"] == "(-4, 7/2)"
    with pytest.raises(AcademicCoreError):
        curvatura.calcula([mvexpr_parser.parse("t^2"), mvexpr_parser.parse("t^3")], "t", mvexpr_parser.parse("0"), Trace())


def test_the_arc_of_half_a_circle_is_not_53():
    """Con la tangente vertical en los bordes, Simpson daba 53,34 en lugar de 2π."""
    r = solve("aplicacion_integral", {"tipo": "longitud", "f": "sqrt(4-x^2)", "a": "-2", "b": "2"})
    assert r.seal["id"] == "ok" and "= 2*pi" in r.rows[0]["text"]
    assert solve("aplicacion_integral", {"tipo": "area", "f": "sqrt(4-x^2)", "a": "-2", "b": "2"}).seal["id"] == "ok"
    assert "ln(" in _una("longitud de arco de ln(cos(x)) entre 0 y pi/4")


def test_the_centre_of_a_plate():
    assert list(_filas("centro de masas de y=x^2 en [0,1]").values())[:3] == ["3/4", "3/10", "1/3"]
    f = solve("aplicacion_integral", {"tipo": "centroide", "f": "sqrt(4-x^2)", "a": "-2", "b": "2"}).rows
    assert [r["text"] for r in f[:2]] == ["0", "8/(3·π)"]
    al_reves, bien = (solve("aplicacion_integral", {"tipo": "centroide", "f": f, "g": g, "a": "0", "b": "1"}).rows for f, g in (("x^2", "x"), ("x", "x^2")))
    assert [r["text"] for r in al_reves] == [r["text"] for r in bien] == ["1/2", "2/5", "1/6"]      # da igual cuál se escriba primero


@pytest.mark.parametrize(("f", "recorrido"), [
    ("x^2-4x+3", "[-1, +∞)"), ("1/(x-1)", "(−∞, 0) ∪ (0, +∞)"), ("sqrt(4-x^2)", "[0, 2]"), ("sin(x)+cos(x)", "[-√2, √2]"), ("tan(x)", "ℝ"), ("1/sin(x)", "(−∞, -1] ∪ [1, +∞)"),
    ("e^(-x^2)", "(0, 1]"), ("(x^2-1)/(x-1)", "(−∞, 2) ∪ (2, +∞)"), ("x^3", "ℝ"), ("sqrt(x-1)", "[0, +∞)"), ("ln(x)", "ℝ"),
])
def test_the_range_of_a_function(f, recorrido):
    assert _filas(f"rango de {f}")["Recorrido"] == recorrido


def test_what_is_asked_of_a_function_comes_first():
    for frase, fila in (("asíntotas de (x^2+1)/(x-1)", "Asíntotas"), ("imagen de x^2+1", "Recorrido"), ("máximos y mínimos de x^4-2x^2", "Extremos relativos"), ("desviación típica de 2,4,4,5,7", "Desviación típica (n)")):
        assert next(iter(_filas(frase))) == fila, frase


def test_the_domain_of_a_periodic_function_has_its_zero():
    assert _filas("dominio de sin(x)")["Dominio"] == "ℝ"
    assert _filas("dominio de tan(x)")["Dominio"].startswith("[0, 1/2·π) ∪ (1/2·π, π)")


# -- complejos
def test_the_logarithm_of_a_negative_number_goes_up():
    for t in ("ln(-1)", "ln(0-1)"):
        assert mvexpr_evaluacion_especiales.evaluate(mvexpr_parser.parse(t)) == pytest.approx(1j * math.pi)


@pytest.mark.parametrize(("f", "polo", "residuo"), [("z^2*e^(1/z)", "0", "1/6"), ("e^(1/z)", "0", "1"), ("z*cos(1/(z-1))", "1", "-1/2"), ("z^2*sin(2/z)", "0", "-4/3"), ("e^(1/z^2)", "0", "0")])
def test_an_essential_singularity(f, polo, residuo):
    r = solve("residuo", {"expr": f, "polo": polo})
    assert r.rows[0]["text"] == residuo and r.seal["id"] == "ok"


def test_a_laurent_series_is_written_as_by_hand():
    assert _una("serie de laurent de 1/(z(z-1)) en 0") == "-1/z - 1 - z - z² - z³"
    assert _una("laurent de 1/(2z(z+1)) en -1").startswith("-1/(2·(z + 1)) - 1/2 - ")


# -- escribir como en la pizarra
def test_a_letter_times_a_bracket_with_itself_inside():
    assert _valor("2x(x+1)", x=3) == 24
    assert _valor("n(n+1)(2n+1)/6", n=10) == 385
    for t in ("f(x+1)", "x(t+1)", "f(x)", "x(x)"):         # eso sería adivinar: puede ser una función
        with pytest.raises(AcademicCoreError):
            mvexpr_parser.parse(t)
    assert "C*x" in _una("xy'=y").replace("·", "*")


@pytest.mark.parametrize(("frase", "fila", "valor"), [
    ("ecuación de la recta que pasa por (1,2) con pendiente 3", "Recta", "y = 3·x - 1"),
    ("volumen del tetraedro (0,0,0),(1,0,0),(0,1,0),(0,0,1)", "Volumen", "1/6"),
    ("parte real de e^(1+i)", "Parte real", "cos(1)·e"),
])
def test_other_things_asked_in_words(frase, fila, valor):
    assert _filas(frase)[fila] == valor


def test_work_along_a_segment_and_around_a_circle():
    assert solve(*(lambda g: (g.op, g.entry))(detect("trabajo de F=(y,x) de (0,0) a (1,1)")[0])).rows[0]["text"] == "1"
    assert "-2·π" in _una("integral de línea de (y,-x) por la circunferencia unidad").replace("*", "·").replace("pi", "π")
