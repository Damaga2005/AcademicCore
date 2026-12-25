# SPDX-License-Identifier: MIT
"""Estadística escrita como frase; lo que sale, contra `statistics` de Python o una cuenta hecha a mano."""

from __future__ import annotations

import random
import statistics as st
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import variable_discreta
from academic_core.errors import AcademicCoreError


def rows(text: str) -> list[tuple[str, str]]:
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert r.seal["id"] != "bad", text
    return [(x["label"], x["text"]) for x in r.rows]


@pytest.mark.parametrize("text, first", [
    ("media, varianza y desviación típica de 2, 4, 4, 4, 5, 5, 7, 9", ["Media", "Varianza (n)", "Desviación típica (n)"]),
    ("mediana y moda de 3, 1, 4, 1, 5, 9, 2, 6", ["Mediana", "Moda"]),
    ("cuartiles de 1, 2, 3, 4", ["Q1", "Q3"]),
    ("desviación típica muestral de 10, 12, 23", ["Desviación típica (n − 1)"]),
    ("coeficiente de variación de 2, 4, 6", ["Coeficiente de variación"]),
])
def test_what_is_asked_comes_first(text, first):
    assert [k for k, _ in rows(text)][:len(first)] == first


def test_other_means_against_python():
    rnd = random.Random(4)
    for _ in range(25):
        x = [rnd.randint(1, 30) for _ in range(rnd.randint(2, 6))]
        t = ", ".join(map(str, x))
        got = dict(rows(f"media armónica de {t}"))["Media armónica"]
        assert Fraction(got) == len(x) / sum(Fraction(1, v) for v in x)
        geo = dict(rows(f"media geométrica de {t}"))["Media geométrica"].split("≈")[-1].replace(",", ".")
        assert float(Fraction(geo.strip())) == pytest.approx(st.geometric_mean(x), rel=1e-8)
        cv = dict(rows(f"coeficiente de variación de {t}"))["Coeficiente de variación"].split(":")[0].split("≈")[-1].replace(",", ".")
        assert float(Fraction(cv.strip())) == pytest.approx(st.pstdev(x) / st.mean(x), rel=1e-8)
    with pytest.raises(AcademicCoreError):
        solve("estadistica", {"datos": [-1, 2], "pide": "media geométrica"})


def test_a_variable_given_by_its_table():
    got = dict(rows("X toma los valores 1, 2, 3 con probabilidades 0.2, k, 0.3. Calcula P(X>=2)"))
    assert (got["k"], got["P(X>=2)"], got["E[X]"], got["Var X"], got["Desviación típica"]) == ("1/2", "4/5", "21/10", "49/100", "7/10")
    r = variable_discreta.calcula([0, 1, 2], ["k", "2*k", "1/4"], "P(X>=1 | X<=1)")
    assert r["k"] == "1/4" and r["P(X>=1 | X<=1)"] == "2/3"


@pytest.mark.parametrize("x, p", [([1, 2], ["0.2", "0.3"]), ([1, 2], ["1.2", "k"]), ([1, 1], ["1/2", "1/2"]), ([1, 2, 3], ["1/2", "1/2"]), ([1, 2, 3], ["a", "b", "1/2"]), ([1, 2], ["k", "1-k"]), ([1, 2], ["k^2", "k"])])
def test_an_impossible_table_is_refused(x, p):
    with pytest.raises(AcademicCoreError):
        variable_discreta.calcula(x, p)


@pytest.mark.parametrize("text, label, value", [
    ("valor crítico z para 95%", "z", st.NormalDist().inv_cdf(0.975)),
    ("valor crítico z para el 99 % de confianza", "z", st.NormalDist().inv_cdf(0.995)),
    ("P(X<1.5) con X normal N(0,1)", "P(X<1.5)", st.NormalDist().cdf(1.5)),
    ("P(X=3) con X binomial n=10 p=0.5", "P(X=3)", 120 / 1024),
    ("P(X<4) si X es uniforme en [2,8]", "P(X<4)", 1 / 3),
    ("varianza de una uniforme en [2,8]", "Var X", 3),
    ("contraste de hipótesis media 52, mu0 50, sigma 5, n 36 al 5%", "p-valor", 2 * st.NormalDist().cdf(-2.4)),
    ("contraste para la media: H0: mu=50, media muestral 52, s=5, n=25, nivel 1%", "Estadístico", 2),
    ("chi cuadrado de [[10,20],[30,40]]", "Estadístico", 50 / 63),
    ("aproxima binomial n=100 p=0.5 por una normal P(X<=55)", "Normal (con corrección)", st.NormalDist(50, 5).cdf(55.5)),
    ("Bayes: P(A)=0.3, P(B|A)=0.8, P(B|A^c)=0.1", "P(A|B)", 24 / 31),
    ("función de densidad f(x)=k*x en [0,2]", "k", 1 / 2),
    ("f(x)=k*x^2 en [0,3] es una densidad, halla k y la media", "E[X]", 9 / 4),
    ("halla k para que f(x)=k*(1-x^2) sea función de densidad en [-1,1]", "k", 3 / 4),
])
def test_phrases_with_a_number(text, label, value):
    got = dict(rows(text))[label].split("≈")[-1].replace(",", ".").strip()
    assert float(Fraction(got)) == pytest.approx(value, rel=1e-6)


def test_markov_chains():
    assert rows("cadena de Markov con matriz [[0.9,0.1],[0.5,0.5]] distribución estacionaria") == [("", "π = (5/6, 1/6)")]
    assert ("", "p(n) = (11/32, 21/32)") in rows("en una cadena de Markov con P=[[1/2,1/2],[1/4,3/4]], probabilidad tras 3 pasos")


def test_a_loose_pair_is_not_a_decimal_number():
    assert detect("U = [2,3]") == [] and detect("A = {1,2}") == []
    assert rows("x = 2,3") == [("", "x = 23/10")]
