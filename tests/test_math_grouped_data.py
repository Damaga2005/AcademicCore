# SPDX-License-Identifier: MIT
"""Tablas con intervalos, tipificar, cambiar de escala y muestras, dichas con palabras. Los números, contra numpy."""

import random

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.application.math_phrases_grouped_data import grouped_data
from academic_core.errors import AcademicCoreError

np = pytest.importorskip("numpy")


def value(text):
    top, _slash, low = text.replace("−", "-").replace(",", ".").replace("≈", "").strip().partition("/")
    return float(top) / float(low or 1)


def rows(entry):
    return {r["label"]: r["text"] for r in math_solver.solve("estadistica", entry).rows}


def test_grouped_against_numpy_at_random():
    r = random.Random(3)
    for _ in range(60):
        n = r.randint(3, 7)
        edges = [r.randint(-20, 50)]
        same = r.choice([0, 5, 10])
        for _k in range(n):
            edges.append(edges[-1] + (same or r.randint(2, 15)))
        f = [r.randint(1, 40) for _ in range(n)]
        p = r.randint(1, 99)
        got = rows({"clases": [[str(a), str(b)] for a, b in zip(edges, edges[1:], strict=False)], "frecuencias": [str(v) for v in f], "pide": [f"percentil {p}"]})
        mid = (np.array(edges[1:]) + np.array(edges[:-1])) / 2
        mean = np.average(mid, weights=f)
        assert value(got["Media"]) == pytest.approx(mean, rel=1e-5, abs=1e-5)
        assert value(got["Varianza"]) == pytest.approx(np.average((mid - mean) ** 2, weights=f), rel=1e-5, abs=1e-5)
        below = np.concatenate([[0], np.cumsum(f)]) / sum(f)
        for label, q in (("Mediana", 0.5), ("Q1", 0.25), ("Q3", 0.75), (f"Percentil {p}", p / 100)):
            assert value(got[label]) == pytest.approx(np.interp(q, below, edges), rel=1e-5, abs=1e-5)
        high = np.array(f) / np.diff(edges)
        at = got["Moda"].split("; ")[0] if ";" in got["Moda"] and "en [" not in got["Moda"].split(";")[0] else got["Moda"]
        if list(high).count(high.max()) == 1:
            k = int(high.argmax())
            assert edges[k] <= value(at.replace("≈", "").split(", en")[0].strip()) <= edges[k + 1]


def test_mode_by_the_usual_formula():
    """170 + (42 − 18)/((42 − 18) + (42 − 27))·10, a mano."""
    got = rows({"clases": [[150, 160], [160, 170], [170, 180], [180, 190], [190, 200]], "frecuencias": [5, 18, 42, 27, 8], "pide": ["moda"]})
    assert value(got["Moda"].split(", en")[0]) == pytest.approx(170 + 24 / 39 * 10, rel=1e-5)


def test_scale_and_z_against_numpy():
    r = random.Random(4)
    for _ in range(30):
        x = np.array([r.randint(-9, 30) for _ in range(6)], float)
        by, plus = r.choice([-3, -1, 2, 5]), r.randint(-9, 9)
        got = rows({"cambio": {"media": repr(float(x.mean())), "varianza": repr(float(x.var())), "por": by, "mas": plus}})
        assert value(got["Media nueva"]) == pytest.approx((by * x + plus).mean(), rel=1e-4, abs=1e-4)
        assert value(got["Desviación típica nueva"]) == pytest.approx((by * x + plus).std(), rel=1e-4, abs=1e-4)


ASKED = {
    "Media de una tabla de frecuencias: xi 1 2 3 4, fi 5 8 4 3": ("Media", "9/4"),
    "Dada la tabla xi: 2, 3, 4, 5 y ni: 3, 7, 8, 2, halla la mediana": ("Mediana", "7/2"),
    "Intervalos [0,10), [10,20), [20,30) con frecuencias 5, 12, 3. Calcula la media y la desviación típica": ("Media", "14"),
    "Clases 0-10, 10-20, 20-30 y frecuencias 4, 10, 6. Halla la mediana y la moda": ("Mediana", "16"),
    "La media de cinco números es 8. Si añadimos el 14, ¿cuál es la nueva media?": ("", "9"),
    "La media de 4 números es 6 y si añadimos otro la media es 7. ¿Qué número se ha añadido?": ("", "11"),
    "Estimador de máxima verosimilitud de la exponencial con datos 2, 3, 5, 6": ("MV λ", "1/4"),
    "Estimador por el método de los momentos de una uniforme (0, θ) con datos 1, 4, 5, 2": ("Momentos θ", "6"),
    "De 200 encuestados, 120 votan sí. Intervalo de confianza del 90 % para la proporción": ("Intervalo", "0,5430205989; 0,6569794011"),
    "En una muestra de 500 piezas hay 20 defectuosas. Halla el intervalo de confianza al 95 % para la proporción de defectuosas": ("Intervalo", "0,02282373622; 0,05717626378"),
    "Tengo un conjunto de datos de media 5 y desviación típica 2. Si multiplico todos por 3, ¿cuáles son la nueva media y desviación?": ("Media nueva", "15"),
    "Tipifica la nota 7 si la media es 5 y la desviación típica 1,5": ("z", "4/3"),
    "¿Qué nota es mejor, un 7 con media 6 y desviación 2 o un 6 con media 5 y desviación 0,5?": ("Mejor dentro de su grupo", "6 (media 5, desviación 0,5)"),
    "Datos atípicos de 3, 5, 7, 8, 9, 11, 25": ("Atípicos", "25"),
    "Desviación media de 2, 4, 6, 8": ("Desviación media", "2"),
}


@pytest.mark.parametrize("text", ASKED)
def test_said_with_words(text):
    (g, *_others) = math_detect.detect(text)
    first = math_solver.solve(g.op, g.entry).rows[0]
    assert (first["label"], first["text"]) == ASKED[text]


@pytest.mark.parametrize("text", [
    "Intervalos [0,10), [10,20) con frecuencias 5, 12, 3. Calcula la media",
    "Si sumo 3 a todos los datos y los multiplico por 2, ¿cuál es la nueva media si era 5?",
    "De 200 encuestados, 120 votan sí y 30 no saben. Intervalo de confianza del 90 % para la proporción",
    "Estimador insesgado de la exponencial con datos 2, 3, 5",
    "La media de cinco números es 8. Si añadimos el 14 y el 3, ¿cuál es la nueva media?",
])
def test_if_something_does_not_fit_it_is_not_read(text):
    assert grouped_data(text) == []


@pytest.mark.parametrize("entry, said", [
    ({"clases": [[0, 10], [5, 20]], "frecuencias": [1, 2]}, "sin pisarse"),
    ({"clases": [[0, 10], [10, 20]], "frecuencias": [1]}, "una por intervalo"),
    ({"clases": [[0, 10]], "frecuencias": [0]}, "ni todas 0"),
    ({"tipificar": [[7, 5, 0]]}, "mayor que 0"),
])
def test_what_cannot_be_done_is_said(entry, said):
    with pytest.raises(AcademicCoreError, match=said):
        math_solver.solve("estadistica", entry)
