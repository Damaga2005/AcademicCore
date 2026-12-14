# SPDX-License-Identifier: MIT
"""Ley de los grandes números (ML-25, ampliada ML-26): cotas clásicas y leyes iid."""

from __future__ import annotations

from fractions import Fraction as F
from math import comb

import pytest

from academic_core.domain.circuits.mathlab import calculadoras_euler_grandes_numeros  # noqa: F401
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import probabilidad_distribuciones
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
    # Poisson ya no está aquí: se acepta de forma parcial y declarada (ver
    # test_poisson_parcial_y_declarado). Sí falla cerrado si el parámetro es malo.
    {"ley": "poisson", "lambda": "0", "n": 10, "eps": "1"},
    {"ley": "geometrica", "p": "3/2", "n": 10, "eps": "1/5"},
    {"ley": "binomial_negativa", "r": 0, "p": "1/2", "n": 10, "eps": "1/5"},
    # Cola con Bin(N,p) de más de BINOM_N_MAX ensayos: se falla cerrado, no se
    # devuelve una fracción sin justificar.
    {"ley": "geometrica", "p": "1/100000", "desde": 0, "n": 2, "eps": "1/10"},
])
def test_limitaciones_declaradas_fallan_cerrado(d):
    with pytest.raises(Exception):
        calc(d)


def test_poisson_parcial_tiene_sello_numerico_y_aviso():
    r = calc({"ley": "poisson", "lambda": "2", "n": 10, "eps": "1"})
    assert r.sello.verdict == V.NUMERIC_ONLY
    assert r.exacto["probabilidad_exacta"] is None
    assert r.avisos


@pytest.mark.parametrize("d", [
    {"ley": "bernoulli", "p": "3/2", "n": 10, "eps": "1/5"},
    {"ley": "bernoulli", "p": "1/2", "n": 0, "eps": "1/5"},
    {"ley": "bernoulli", "p": "1/2", "n": 10, "eps": "0"},
    {"ley": "normal", "media": "0", "varianza": "1", "n": 10, "eps": "1"},
    {"ley": "hipergeometrica", "N": 10, "K": 3, "n": 2, "eps": "1/5"},
    {"raro": 1},
])
def test_entradas_rechazadas(d):
    with pytest.raises(Exception):
        calc(d)


# ---------------------------------------------------------------------------
# ML-26: cotas clásicas
# ---------------------------------------------------------------------------


def test_cantelli_acota_la_cola_derecha_exacta():
    r = calc({"ley": "bernoulli", "p": "1/2", "n": 20, "eps": "1/5"})
    assert r.ok, r.como_texto()
    x = r.exacto
    c = x["cota_cantelli"]
    assert c["disponible"] and c["precision"] == "exacta (Fraction)"
    assert F(c["valor"]) == F(5, 21)                    # (1/4)/(1/4 + 20·(1/5)²)
    assert F(x["cola_superior"]) <= F(c["valor"])       # suceso unilateral que acota


def test_markov_acota_su_propio_suceso_no_el_centrado():
    r = calc({"ley": "bernoulli", "p": "1/2", "n": 20, "eps": "1/5"})
    x = r.exacto
    m = x["cota_markov"]
    assert m["disponible"] and F(m["valor"]) == F(1, 2) / F(1, 5)
    assert "NO es |X̄ₙ − μ| ≥ ε" in m["suceso"]
    # La cola de |X̄ₙ| ≥ ε se recalcula aquí por enumeración independiente.
    n = 20
    cola_abs = sum((F(comb(n, k), 2 ** n) for k in range(n + 1)
                    if abs(F(k, n)) >= F(1, 5)), F(0))
    assert cola_abs <= F(m["valor"])


def test_hoeffding_acota_la_cola_y_es_numerico():
    r = calc({"ley": "bernoulli", "p": "1/2", "n": 20, "eps": "1/5"})
    h = r.exacto["cotas_numericas"]["hoeffding"]
    assert h["disponible"]
    assert h["precision"].startswith("numerica") and h["tolerancia_relativa"] == 1e-12
    assert float(F(r.exacto["probabilidad_exacta"])) <= h["valor"] + 1e-12
    assert h["intervalo"] == [0, 1]

    g = calc({"ley": "geometrica", "p": "1/2", "n": 3, "eps": "1/5"})
    assert not g.exacto["cotas_numericas"]["hoeffding"]["disponible"]


def test_chernoff_acota_ambas_colas_unilaterales():
    r = calc({"ley": "bernoulli", "p": "1/2", "n": 20, "eps": "1/5"})
    c = r.exacto["cotas_numericas"]
    inf, sup = F(r.exacto["cola_inferior"]), F(r.exacto["cola_superior"])
    assert c["chernoff_inferior"]["disponible"]
    assert c["chernoff_superior"]["disponible"]
    assert float(inf) <= c["chernoff_inferior"]["valor"] + 1e-12
    assert float(sup) <= c["chernoff_superior"]["valor"] + 1e-12
    assert c["chernoff_inferior"]["delta"] == "2/5"


def test_chernoff_no_se_afirma_cuando_delta_no_es_valido():
    # ε = 1/5 ≥ μ = 1/10 ⇒ δ = ε/μ ≥ 1: la cota inferior no se garantiza.
    r = calc({"ley": "bernoulli", "p": "1/10", "n": 20, "eps": "1/5"})
    assert r.ok, r.como_texto()
    c = r.exacto["cotas_numericas"]
    assert not c["chernoff_inferior"]["disponible"]
    assert not c["chernoff_superior"]["disponible"]


def test_cotas_numericas_nunca_se_dicen_exactas():
    r = calc({"ley": "binomial", "ensayos": 2, "p": "1/2", "n": 10, "eps": "1/5"})
    c = r.exacto["cotas_numericas"]
    assert "NO probabilidades racionales exactas" in c["nota"]
    for clave, valor in c.items():
        if clave == "nota":
            continue
        if valor["disponible"]:
            assert valor["precision"] == "numerica (math.exp)"
            assert isinstance(valor["valor"], float)


# ---------------------------------------------------------------------------
# ML-26: leyes nuevas con cola exacta racional
# ---------------------------------------------------------------------------


def _cola_por_convolucion(ley, params, desde, n, mu, eps, K=40):
    """Oráculo independiente: convolución de la pmf truncada en K.

    Devuelve ``(cola_truncada, holgura)``. La masa omitida por variable es
    ``1 − F(K)`` (exacta); por una cota de unión, cambiar una sola X más allá
    de K altera el suceso a lo sumo en esa masa, así que la cola exacta está
    entre ``cola_truncada`` y ``cola_truncada + n·(1 − F(K))``.
    """
    d = probabilidad_distribuciones.distribucion(ley, params)
    dist = {0: F(1)}
    for _ in range(n):
        nuevo = {}
        for s, prob in dist.items():
            for k in range(desde, K + 1):
                pk = F(d.pmf_exacta(k))
                if pk:
                    nuevo[s + k] = nuevo.get(s + k, F(0)) + prob * pk
        dist = nuevo
    cola = sum((prob for s, prob in dist.items()
                if abs(F(s, n) - mu) >= eps), F(0))
    return cola, n * (1 - F(d.F_exacta(K)))


def test_geometrica_convolucion_independiente():
    p, desde, n, eps = F(1, 2), 1, 3, F(1, 5)
    r = calc({"ley": "geometrica", "p": str(p), "desde": desde, "n": n, "eps": str(eps)})
    assert r.ok, r.como_texto()
    assert F(r.exacto["media"]) == 1 / p
    cola = F(r.exacto["probabilidad_exacta"])
    truncada, holgura = _cola_por_convolucion("geometrica", {"p": p, "desde": desde},
                                              desde, n, 1 / p, eps, K=40)
    assert truncada <= cola <= truncada + holgura
    assert cola <= F(r.exacto["cota"])


def test_binomial_negativa_convolucion_independiente():
    p, r_param, n, eps = F(1, 2), 2, 2, F(1, 5)
    r = calc({"ley": "binomial_negativa", "r": r_param, "p": str(p),
              "n": n, "eps": str(eps)})
    assert r.ok, r.como_texto()
    assert F(r.exacto["media"]) == r_param / p
    cola = F(r.exacto["probabilidad_exacta"])
    truncada, holgura = _cola_por_convolucion("binomial_negativa",
                                              {"r": r_param, "p": p}, r_param,
                                              n, r_param / p, eps, K=40)
    assert truncada <= cola <= truncada + holgura
    assert cola <= F(r.exacto["cota"])


def test_geometrica_desde_cero_tambien_es_exacta():
    r = calc({"ley": "geometrica", "p": "1/2", "desde": 0, "n": 3, "eps": "1/5"})
    assert r.ok, r.como_texto()
    assert F(r.exacto["media"]) == 1
    # S ~ BinNeg(3, 1/2): |S/3 − 1| ≥ 1/5 ⇔ S ≥ 4 o S ≤ 2.
    # Colas de BinNeg en forma de CDF binomial, escritas aquí a mano:
    #   P(M ≥ 4) = P(Bin(6, 1/2) ≤ 2),  P(M ≤ 2) = P(Bin(5, 1/2) ≥ 3).
    esperado = (sum((F(comb(6, j), 64) for j in range(3)), F(0))
                + 1 - sum((F(comb(5, j), 32) for j in range(3)), F(0)))
    assert esperado == F(27, 32)
    assert F(r.exacto["probabilidad_exacta"]) == esperado


def test_poisson_parcial_y_declarado():
    r = calc({"ley": "poisson", "lambda": "2", "n": 10, "eps": "1"})
    assert r.ok, r.como_texto()
    x = r.exacto
    assert x["probabilidad_exacta_disponible"] is False
    assert x["probabilidad_exacta"] is None
    assert any("pmf" in a and "exp" in a for a in x["avisos"])
    assert not x["cota_markov"]["disponible"]         # E|X| no sale de una pmf simbólica
    assert not x["cota_cantelli"]["disponible"]
    assert F(x["cota"]) == F(1, 5)                    # Chebyshev sí es exacta


def test_suceso_complementario_dentro_2026_12_07() -> None:
    """``cota_inferior_dentro`` = máx(0, 1 − cota) y ``probabilidad_dentro`` = 1 − cola,
    ambas exactas. Con n pequeño la cota de Chebyshev supera 1 y la cota inferior es 0
    (nunca negativa). Oráculo: la enumeración binomial escrita aquí."""
    from fractions import Fraction
    from math import comb

    from academic_core.domain.circuits.mathlab import contrato as C
    r = C.calcular(C.Peticion("grandes_numeros",
                              {"ley": "bernoulli", "p": "1/2", "n": 4, "eps": "1/10"})).exacto
    assert Fraction(r["cota"]) > 1
    assert r["cota_inferior_dentro"] == "0"
    # |k/4 − 1/2| < 1/10 ⇔ k = 2
    assert Fraction(r["probabilidad_dentro"]) == Fraction(comb(4, 2), 16)
