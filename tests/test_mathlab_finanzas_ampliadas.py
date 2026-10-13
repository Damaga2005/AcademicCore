# SPDX-License-Identifier: MIT
"""Black-Scholes con dividendos y Markowitz sin ventas en corto."""

import math
import random
from fractions import Fraction

import pytest

from academic_core.domain.engineering.mathlab import contract as C
from academic_core.domain.engineering.mathlab import finanzas as F
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.errors import ValidationError

MU = ["0.10", "0.15", "0.05"]
SIGMA = [["0.04", "0.006", "0.002"], ["0.006", "0.09", "0.001"], ["0.002", "0.001", "0.01"]]


def test_bs_sin_dividendos_no_cambia():
    assert F.black_scholes(100, 100, 0.05, 0.2, 1)["precio"] == pytest.approx(10.4505836, abs=1e-6)


def test_bs_q_continua_equivale_a_subyacente_descontado():
    con_q = F.black_scholes(100, 100, 0.05, 0.2, 1, q=0.03)["precio"]
    # Merton: C(S, q) = C_BS(S·e^{−qT}) con r − q en la deriva: misma fórmula
    S = 100 * math.exp(-0.03)
    d1 = (math.log(S / 100) + (0.05 + 0.02) * 1) / 0.2
    d2 = d1 - 0.2
    phi = lambda x: 0.5 * math.erfc(-x / math.sqrt(2))  # noqa: E731
    assert con_q == pytest.approx(S * phi(d1) - 100 * math.exp(-0.05) * phi(d2), rel=1e-9)
    assert con_q < 10.4505836


def test_bs_dividendos_discretos_y_paridad_put_call():
    divs = [(2 / 12, 0.5), (5 / 12, 0.5), (2.0, 9.0)]   # el último cae después de T: no cuenta
    c = F.black_scholes(40, 40, 0.09, 0.3, 0.5, "call", dividendos=divs)["precio"]
    p = F.black_scholes(40, 40, 0.09, 0.3, 0.5, "put", dividendos=divs)["precio"]
    S_star = 40 - 0.5 * math.exp(-0.09 * 2 / 12) - 0.5 * math.exp(-0.09 * 5 / 12)
    assert c - p == pytest.approx(S_star - 40 * math.exp(-0.09 * 0.5), abs=1e-9)


@pytest.mark.parametrize("kw", [{"q": -0.1}, {"dividendos": [(0.1, 200)]},
                                {"dividendos": [(0.1,)]}])
def test_bs_dividendos_invalidos(kw):
    with pytest.raises(ValidationError):
        F.black_scholes(100, 100, 0.05, 0.2, 1, **kw)


def _var(w, S):
    S = [[Fraction(x) for x in f] for f in S]
    return sum(w[i] * S[i][j] * w[j] for i in range(len(w)) for j in range(len(w)))


def test_sin_cortos_coincide_con_cortos_si_ya_es_positiva():
    con = F.markowitz(MU, SIGMA)["w"]
    sin = F.markowitz_sin_cortos(MU, SIGMA)["w"]
    assert con == sin and all(v >= 0 for v in sin)


def test_sin_cortos_con_retorno_objetivo_es_optimo():
    r = F.markowitz_sin_cortos(MU, SIGMA, "0.14")
    w = r["w"]
    assert all(v >= 0 for v in w) and sum(w) == 1
    assert sum(a * Fraction(b) for a, b in zip(w, MU)) == Fraction(14, 100)
    # con cortos el óptimo tiene un peso negativo
    assert min(F.markowitz(MU, SIGMA, "0.14")["w"]) < 0
    # ninguna cartera factible aleatoria tiene menos varianza
    g = random.Random(5)
    best = _var(w, SIGMA)
    for _ in range(3000):
        a = Fraction(g.randint(0, 1000), 1000)
        # w = (a, b, c) con 0.10a + 0.15b + 0.05c = 0.14, a + b + c = 1, todos ≥ 0
        b = (Fraction(9, 100) - Fraction(5, 100) * a) / Fraction(10, 100)
        c = 1 - a - b
        if b < 0 or c < 0:
            continue
        assert _var([a, b, c], SIGMA) >= best


def test_sin_cortos_retorno_inalcanzable():
    with pytest.raises(ValidationError):
        F.markowitz_sin_cortos(MU, SIGMA, "0.20")


def test_calculadora_finanzas():
    r = C.calcular(C.peticion("finanzas", {"calculo": "markowitz", "mu": MU, "Sigma": SIGMA,
                                           "m": "0.14", "cortos": False}))
    assert r.sello.verdict == V.VERIFIED and "1/5" in r.exacto
    r = C.calcular(C.peticion("finanzas", {"calculo": "black_scholes", "S0": 100, "K": 100,
                                           "r": "0.05", "sigma": "0.2", "T": 1, "q": "0.03"}))
    assert r.sello.verdict == V.VERIFIED
