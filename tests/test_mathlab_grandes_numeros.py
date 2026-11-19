# SPDX-License-Identifier: MIT
"""Ley de los grandes números (ML-25): media muestral Bernoulli y cota de Chebyshev."""

from __future__ import annotations

from fractions import Fraction as F
from math import comb

import pytest

from academic_core.domain.circuits.mathlab import calculadoras_ml25  # noqa: F401
from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import verify as V


def calc(d):
    return C.calcular(C.Peticion("grandes_numeros", d))


def test_media_varianza_y_cota_exactas():
    r = calc({"ley": "bernoulli", "p": "1/2", "n": 20, "eps": "1/5"})
    assert r.ok, r.como_texto()
    assert r.sello.verdict == V.VERIFIED
    x = r.exacto
    assert x["media"] == "1/2"
    assert x["varianza"] == "1/4"
    assert F(x["varianza_media"]) == F(1, 80)
    assert F(x["cota"]) == F(5, 16)
    assert F(x["probabilidad_exacta"]) <= F(x["cota"])
    assert C.validar_forma(r) == []


def test_probabilidad_exacta_contra_enumeracion_independiente():
    n, eps = 20, F(1, 5)
    esperado = sum((F(comb(n, k), 2 ** n)
                    for k in range(n + 1) if abs(F(k, n) - F(1, 2)) >= eps), F(0))
    r = calc({"ley": "bernoulli", "p": "1/2", "n": n, "eps": "1/5"})
    assert F(r.exacto["probabilidad_exacta"]) == esperado


def test_la_cota_decrece_con_n():
    a = calc({"ley": "bernoulli", "p": "1/2", "n": 10, "eps": "1/5"})
    b = calc({"ley": "bernoulli", "p": "1/2", "n": 100, "eps": "1/5"})
    assert F(b.exacto["cota"]) < F(a.exacto["cota"])
    assert F(b.exacto["probabilidad_exacta"]) <= F(a.exacto["probabilidad_exacta"])


def test_simulacion_con_semilla_es_reproducible():
    peticion = {"ley": "bernoulli", "p": "1/3", "n": 12,
                "eps": "1/4", "muestras": 2000, "semilla": 7}
    a, b = calc(peticion), calc(peticion)
    assert a.exacto["probabilidad_simulada"] == b.exacto["probabilidad_simulada"]
    assert a.exacto["semilla"] == 7


def test_uniforme_discreta_convolucion_exacta():
    a, b, n, eps = 0, 5, 2, F(1, 4)
    dist = {0: F(1)}
    for _ in range(n):
        nuevo = {}
        for s, prob in dist.items():
            for k in range(a, b + 1):
                nuevo[s + k] = nuevo.get(s + k, F(0)) + prob / (b - a + 1)
        dist = nuevo
    esperado = sum((prob for s, prob in dist.items()
                    if abs(F(s, n) - F(a + b, 2)) >= eps), F(0))
    r = calc({"ley": "uniforme_discreta", "a": a, "b": b, "n": n, "eps": "1/4"})
    assert r.ok, r.como_texto()
    assert F(r.exacto["media"]) == F(5, 2)
    assert F(r.exacto["probabilidad_exacta"]) == esperado
    assert F(r.exacto["probabilidad_exacta"]) <= F(r.exacto["cota"])


def test_binomial_con_ensayos_por_extraccion():
    r = calc({"ley": "binomial", "ensayos": 2, "p": "1/2", "n": 10, "eps": "1/5"})
    assert r.ok, r.como_texto()
    assert F(r.exacto["media"]) == 1
    assert F(r.exacto["varianza"]) == F(1, 2)
    esperado = sum((F(comb(20, k), 2 ** 20)
                    for k in range(21) if abs(F(k, 10) - 1) >= F(1, 5)), F(0))
    assert F(r.exacto["probabilidad_exacta"]) == esperado


def test_semilla_de_la_peticion_cuando_no_viene_en_la_entrada():
    peticion = {"ley": "bernoulli", "p": "1/3", "n": 12, "eps": "1/4", "muestras": 1000}
    a = C.calcular(C.Peticion("grandes_numeros", peticion, semilla=11))
    b = C.calcular(C.Peticion("grandes_numeros", peticion, semilla=12))
    assert a.exacto["semilla"] == 11 and b.exacto["semilla"] == 12
    assert a.exacto["probabilidad_simulada"] != b.exacto["probabilidad_simulada"]


def test_n_1000_sin_enumeracion_por_pmf():
    r = calc({"ley": "bernoulli", "p": "1/2", "n": 1000, "eps": "1/10", "muestras": 100})
    assert r.ok, r.como_texto()
    assert F(r.exacto["cota"]) == F(1, 40)


@pytest.mark.parametrize("d", [
    {"ley": "bernoulli", "p": "1/2", "n": 2001, "eps": "1/5"},
    {"ley": "bernoulli", "p": "1/2", "n": 2000, "eps": "1/5", "muestras": 2000},
    {"ley": "uniforme_discreta", "a": 0, "b": 100, "n": 100, "eps": "1/5"},
    {"ley": "poisson", "lambda": "2", "n": 10, "eps": "1"},
])
def test_limitaciones_declaradas_fallan_cerrado(d):
    with pytest.raises(Exception):
        calc(d)


@pytest.mark.parametrize("d", [
    {"ley": "bernoulli", "p": "3/2", "n": 10, "eps": "1/5"},
    {"ley": "bernoulli", "p": "1/2", "n": 0, "eps": "1/5"},
    {"ley": "bernoulli", "p": "1/2", "n": 10, "eps": "0"},
    {"ley": "normal", "media": "0", "varianza": "1", "n": 10, "eps": "1"},
    {"raro": 1},
])
def test_entradas_rechazadas(d):
    with pytest.raises(Exception):
        calc(d)
