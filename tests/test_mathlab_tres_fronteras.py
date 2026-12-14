# SPDX-License-Identifier: MIT
"""Las tres fronteras que quedaban, cerradas.

1. ∫√(tan x) (elemental y larga) y ∫sin(eˣ)/x (no elemental: serie de Ei).
2. Grado ≥ 5: raíz exacta como «k-ésima raíz real de P» y certificado de Galois.
3. n·(ln n! − Stirling): la serie de Stirling con su resto acotado.
"""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import galois as GA
from academic_core.domain.circuits.mathlab import integracion_base
from academic_core.domain.circuits.mathlab import integracion_metodos
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import stirling as ST
from academic_core.domain.circuits.mathlab.trace import Trace


def _calc(tipo, entrada):
    return ML.calcular(ML.Peticion(tipo, entrada))


# ---------------------------------------------------------------------------
# 1. integrales
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("f", ["sqrt(tan(x))", "3*sqrt(tan(2*x+1))", "sqrt(cot(x))/2",
                               "sqrt(cos(x)/sin(x))"])
def test_raiz_de_tan_y_cot(f):
    g = mx.parse(f)
    F = integracion_metodos.primitiva(g, "x", Trace())
    assert "Ei" not in mx.text(F) and "suma" not in mx.text(F)
    # derivada numérica frente al integrando donde es real
    for x in (0.2, 0.5, 0.9, 1.3):
        h = 1e-6
        a, b = mx.valor_real(F, {"x": x + h}), mx.valor_real(F, {"x": x - h})
        v = mx.valor_real(g, {"x": x})
        if None in (a, b, v):
            continue
        assert abs((a - b) / (2 * h) - v) < 1e-5 * max(1.0, abs(v))


def test_raiz_de_tan_en_la_calculadora():
    r = _calc("integrar", {"integrando": "sqrt(tan(x))", "var": "x"})
    assert "arctan" in str(r.exacto) and "ln" in str(r.exacto)
    assert r.sello.verdict in ("verificado", "solo_numerico")


@pytest.mark.parametrize("f, cabeza", [
    ("sin(exp(x))/x", "suma("),
    ("exp(e^x)/x", "ln(abs(x)) + suma("),
    ("cos(exp(-x))/x", "ln(abs(x)) + suma("),
    ("sin(2*exp(3*x))/(5*x)", "1/5*suma("),
])
def test_serie_de_ei(f, cabeza):
    g = integracion_base._limpio(mx.parse(f))
    F, _, puntos = integracion_metodos.serie_exponencial(g, "x")
    assert mx.text(F).startswith(cabeza)
    ok, detalle = integracion_metodos.comprueba_serie(F, g, "x", puntos)
    assert ok, detalle


def test_sin_exp_sobre_x_verificada_y_definida():
    r = _calc("integrar", {"integrando": "sin(exp(x))/x", "var": "x"})
    assert r.sello.verdict == "verificado"
    d = _calc("integrar", {"integrando": "sin(exp(x))/x", "var": "x", "desde": "1",
                           "hasta": "2"})
    assert abs(complex(d.aproximado).real - (-0.21876819587)) < 1e-9


def test_serie_de_ei_contra_cuadratura():
    integrate = pytest.importorskip("scipy.integrate")
    g = integracion_base._limpio(mx.parse("sin(exp(x))/x"))
    F, _, _ = integracion_metodos.serie_exponencial(g, "x")
    exacto, _ = integrate.quad(lambda t: math.sin(math.exp(t)) / t, 0.5, 1.5,
                               epsabs=1e-13, epsrel=1e-13)
    assert abs(mx.valor_real(F, {"x": 1.5}) - mx.valor_real(F, {"x": 0.5}) - exacto) < 1e-10


def test_ei_negativo_grande_ya_no_pierde_cifras():
    # antes, la serie alterna daba Ei(−39.9) ≈ 0.019
    assert abs(mx._ei(-5.0) - (-0.001148295591275)) < 1e-15
    assert -1.2e-19 < mx._ei(-39.9) < -1.1e-19
    assert mx._ei(41.0) > mx._ei(40.0) > 0


def test_suma_infinita_y_factorial_en_mx():
    e = mx.parse_calculus("suma(1/factorial(k), k, 0, oo)")
    assert mx.parse_calculus(mx.text(e)) == e
    assert abs(mx.valor_real(e, {}) - math.e) < 1e-14
    assert mx.valor_real(mx.parse_calculus("suma(k, k, 1, 10)"), {}) == 55
    assert mx.evaluate(mx.parse_calculus("suma(k, k, 1, oo)")) is None   # diverge


# ---------------------------------------------------------------------------
# 2. grado ≥ 5
# ---------------------------------------------------------------------------

def test_raiz_real_es_un_nodo_redondo():
    e = mx.parse("raizpol(x^5 - x - 1, x, 1)")
    assert isinstance(e, mx.RealRoot) and mx.parse(mx.text(e)) == e
    assert mx.variables(e) == set()
    assert mx.pretty(e) == "raíz₁(x⁵ - x - 1)"
    assert abs(mx.valor_real(e, {}) - 1.1673039782614187) < 1e-14


@pytest.mark.parametrize("ecuacion, esperado", [
    ("x^5 - x - 1 = 0", ["raizpol(x^5 - x - 1, x, 1) ≈ 1.16730397826"]),
    ("x^5 - 4*x + 2 = 0", [f"raizpol(x^5 - 4*x + 2, x, {k})" for k in (1, 2, 3)]),
    ("(x^2-2)*(x^5-x-1) = 0", ["-sqrt(2)", "raizpol(x^5 - x - 1, x, 1)", "sqrt(2)"]),
    ("x^5 = 2", ["raiz(2, 5)"]),
    ("x^6 - 2 = 0", ["-raiz(2, 6)", "raiz(2, 6)"]),
    ("x^3 - 3*x + 1 = 0", ["2*cos(-10/9*pi)", "2*cos(-4/9*pi)", "2*cos(2/9*pi)"]),
])
def test_resolver_exacto(ecuacion, esperado):
    r = _calc("resolver", {"ecuacion": ecuacion, "var": "x"})
    assert r.sello.verdict == "verificado"
    assert len(r.exacto) == len(esperado)
    for dado, quiero in zip(r.exacto, esperado):
        assert dado.startswith(quiero)


@pytest.mark.parametrize("coefs, resoluble", [
    ([-1, -1, 0, 0, 0, 1], False),        # x⁵ − x − 1: S₅
    ([2, -4, 0, 0, 0, 1], False),         # x⁵ − 4x + 2: S₅
    ([1, -1, 0, 0, 0, 0, 1], False),      # x⁶ − x + 1: S₆
    ([-1, 0, 0, 0, 0, 0, 1, 1], False),   # x⁷ + x⁶ − 1
    ([12, -5, 0, 0, 0, 1], None),         # x⁵ − 5x + 12: D₅, resoluble
    ([-2, 0, 0, 0, 0, 1], None),          # x⁵ − 2: F₂₀, resoluble
])
def test_certificado_de_galois(coefs, resoluble):
    c = GA.certifica([Fraction(v) for v in coefs])
    assert c.resoluble is resoluble
    if resoluble is None:
        assert "F₂₀" in c.texto or "no se decide" in c.texto


def test_tipos_modulo_p():
    assert GA.tipo_modulo([1, 0, 0, 0, 1], 3) == [2, 2]        # x⁴ + 1
    assert GA.tipo_modulo([-2, 0, 0, 1], 7) == [3]             # 2 no es cubo mód 7
    assert GA.tipo_modulo([1, 1, 0, 0, 0, 1], 2) == [3, 2]
    assert GA.tipo_modulo([1, 2, 1], 5) is None                # (x + 1)²


def test_tipos_contra_sympy():
    sp = pytest.importorskip("sympy")
    x = sp.Symbol("x")
    P = x**7 - 3 * x**4 + 2 * x - 5
    enteros = [int(c) for c in reversed(sp.Poly(P, x).all_coeffs())]
    for p in (3, 5, 11, 13, 101):
        t = GA.tipo_modulo(enteros, p)
        if t is None:
            continue
        grados = sorted((sp.degree(f, x) for f, _ in
                         sp.factor_list(P, modulus=p)[1] for _ in range(_)), reverse=True)
        assert t == grados


# ---------------------------------------------------------------------------
# 3. Stirling con resto
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("expr, valor", [
    ("n*(ln(n!) - (n*ln(n) - n + ln(2*pi*n)/2))", Fraction(1, 12)),
    ("n^3*(ln(n!) - n*ln(n) + n - ln(2*pi*n)/2 - 1/(12*n))", Fraction(-1, 360)),
    ("ln((2*n)!) - 2*ln(n!) - 2*n*ln(2) + ln(pi*n)/2", Fraction(0)),
])
def test_stirling_finito(expr, valor):
    r = _calc("limite", {"expr": expr, "punto": "oo"})
    assert r.sello.verdict == "verificado"
    assert abs(mx.valor_real(mx.parse(str(r.exacto)), {}) - float(valor)) < 1e-15


@pytest.mark.parametrize("expr, valor", [
    ("ln(n!) - n*ln(n)", "−∞"),
    ("ln(n!) - n*ln(n) + n", "+∞"),
])
def test_stirling_infinito(expr, valor):
    r = _calc("limite", {"expr": expr, "punto": "oo"})
    assert str(r.exacto) == valor and r.sello.verdict == "verificado"


def test_stirling_sube_terminos_hasta_acotar_el_resto():
    assert ST.limite("n*(ln(n!) - (n*ln(n) - n + ln(2*pi*n)/2))").m == 1
    assert ST.limite("n^3*(ln(n!) - n*ln(n) + n - ln(2*pi*n)/2 - 1/(12*n))").m == 2


def test_stirling_niega_lo_que_no_es_afin():
    # 2026-10-13: (ln n!)² ya NO se niega (la expresión polinómica en ln(k!) está
    # implantada y probada en test_mathlab_stirling_polinomico.py); lo que no es
    # polinómico en ln(k!) se sigue negando
    with pytest.raises(ST.NoAplica):
        ST.limite("n! - n")
    with pytest.raises(ST.NoAplica):
        ST.limite("sqrt(ln(n!)) - n")
    with pytest.raises(ST.NoAplica):
        ST.limite("ln(n! + 1) - n")


def test_de_moivre_sigue_igual():
    r = _calc("limite", {"expr": "3^n*n!/n^n", "punto": "oo"})
    assert str(r.exacto) == "+∞"
