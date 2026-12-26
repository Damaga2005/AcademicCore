# SPDX-License-Identifier: MIT
"""Probabilidad contada en corto y cónicas por sus focos."""

from __future__ import annotations

import math
import random
import re
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import coincidencias, geometria_analitica
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

BAYES = ("P(enfermo | da positivo)", "1/6")


@pytest.mark.parametrize("text, first", {
    "el 2% de las piezas son defectuosas, probabilidad de que en 50 haya exactamente 1": ("P(X=1)", "0,3716017144"),
    "una máquina produce 5% de tornillos defectuosos. En una caja de 20, ¿cuál es la probabilidad de que haya como mucho 1 defectuoso?": ("P(X<=1)", "0,7358395249"),
    "una centralita recibe 3 llamadas por minuto, probabilidad de recibir 5 en un minuto": ("P(X=5)", "81/40*e^(-3)"),
    "llegan 4 clientes por hora, probabilidad de que no llegue ninguno en 30 minutos": ("P(X=0)", "e^(-2)"),
    "Una prueba detecta la enfermedad el 99% de las veces, falsos positivos 5%, la padece el 1%. Si da positivo, ¿probabilidad de tenerla?": BAYES,
    "Bayes: P(E)=0.01, P(+|E)=0.99, P(+|no E)=0.05": ("P(E | +)", "1/6"),
    "de 10 personas, ¿cuántos comités de 4?": ("", "210"),
    "probabilidad de que dos personas de 23 cumplan años el mismo día": ("Al menos dos coinciden", "≈ 0,5072972343"),
    "ecuación de la elipse con focos (3,0) y (-3,0) y semieje mayor 5": ("Ecuación", "16·x² + 25·y² - 400 = 0"),
    "hipérbola con focos (5,0) y (-5,0) y vértices (3,0) y (-3,0)": ("Ecuación", "16·x² - 9·y² - 144 = 0"),
    "elipse con centro (1,2) y semiejes 5 y 3": ("Tipo", "elipse"),
}.items())
def test_the_problem_as_written(text, first):
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert (r.rows[0]["label"], r.rows[0]["text"]) == first and r.seal["id"] == "ok"


@pytest.mark.parametrize("text", [
    "el 2% de las piezas son defectuosas, probabilidad de que en 50 las 2 primeras no lo sean",
    "El 5% de las bombillas son defectuosas. Probabilidad de que en 20 haya alguna azul",
    "llegan 4 clientes por hora, probabilidad de que en una hora haya 2 perros",
    "elipse con focos (3,0) y (-3,0) y semieje mayor 2",                         # más corto que la distancia al foco
    "elipse con focos (3,0) y (-3,0) y vértices (0,4) y (0,-4)",                 # son los del eje menor
    "de 10 personas, ¿cuántos comités de 4 con al menos 2 mujeres?",
])
def test_what_is_not_clear_is_not_answered(text):
    assert detect(text) == []


def test_the_curve_goes_through_points_measured_with_the_distances():
    rng = random.Random(3)
    for _ in range(60):
        f, g = ([Fraction(rng.randint(-6, 6)) for _ in range(2)] for _ in range(2))
        c = math.dist(f, g) / 2
        if not c:
            continue
        ellipse = rng.random() < 0.5
        a2 = Fraction(c * c).limit_denominator(4) + rng.randint(1, 9) if ellipse else Fraction(c * c).limit_denominator(4) / rng.randint(2, 5)
        a, turn = math.sqrt(a2), math.atan2(f[1] - g[1], f[0] - g[0])
        b = math.sqrt(abs(c * c - a * a))
        eq = geometria_analitica.dos_focos(tuple(f), tuple(g), 4 * a2, Trace()).removesuffix(" = 0")
        code = re.sub(r"(\d)\s*(?=[xy])", r"\1*", eq.replace("^", "**").replace("·", "*"))
        for k in range(8):
            t = 0.3 + 0.7 * k
            u, v = (a * math.cos(t), b * math.sin(t)) if ellipse else (a / math.cos(t), b * math.tan(t))
            x, y = (float(f[0] + g[0]) / 2 + u * math.cos(turn) - v * math.sin(turn), float(f[1] + g[1]) / 2 + u * math.sin(turn) + v * math.cos(turn))
            size = eval(re.sub(r"(?<![*(])-", "+", code), {"x": abs(x), "y": abs(y)})  # noqa: S307
            assert abs(eval(code, {"x": x, "y": y})) < 1e-9 * (1 + abs(size)), (f, g, a2, eq)  # noqa: S307


def test_impossible_foci_are_refused():
    for a2 in (0, 36):
        with pytest.raises(AcademicCoreError):
            geometria_analitica.dos_focos((Fraction(3), Fraction(0)), (Fraction(-3), Fraction(0)), Fraction(a2), Trace())


def test_coincidences_in_a_small_year_by_listing_them_all():
    import itertools

    for d in range(1, 5):
        for n in range(1, 6):
            hits = sum(len(set(v)) < n for v in itertools.product(range(d), repeat=n))
            assert Fraction(coincidencias.calcula(n, d, Trace())["Al menos dos coinciden"]) == Fraction(hits, d**n)
    assert coincidencias.calcula(23, 365, Trace())["Con más de la mitad de probabilidad, desde"] == "23 personas"
