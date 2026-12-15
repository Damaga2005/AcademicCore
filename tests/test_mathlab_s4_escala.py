# SPDX-License-Identifier: MIT
"""Hueco §4 (escala completa de Puiseux y residuo superexponencial).

Los valores esperados vienen de identidades exactas (u^m·(1+u)^q, exp(ln f),
√(1+u)/(1+u) = u^{1/2}(1−u+u²−…)) y de oráculos numéricos independientes
(mpmath a 60 cifras), nunca del motor bajo prueba. Las regresiones de
0/±∞ y puntos finitos se comprueban sin cambios.
"""
from __future__ import annotations

from fractions import Fraction

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import limites_termino_principal as L
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import ValidationError


def _serie(expr: str, n: int = 8):
    return L._laurent(mx.parse(expr), n)


def _principal(expr: str):
    return L._principal_laurent(mx.parse(expr))


def _limite(expr: str, punto: str = "oo", lado: str = ""):
    return L.limite(mx.parse(expr), "x", punto, lado)


def _exacto(r) -> Fraction:
    assert r.expr is not None, r.texto()
    v = mx.exact_value(r.expr)
    assert v is not None, r.texto()
    return Fraction(v)


# ---------------------------------------------------------------------------
# ITEM 1: la señal de :768 se delega a la sustitución de Puiseux
# ---------------------------------------------------------------------------


def test_puiseux_directo_raiz_de_u():
    # √u = u^{1/2}; con u = 1/w el orden en w es −1/2.
    t = _principal("sqrt(_u)")
    assert t.p == Fraction(-1, 2)
    assert mx.exact_value(t.c) == 1


def test_puiseux_directo_reciproco_de_raiz():
    # 1/√u = u^{−1/2}; en w el orden es +1/2.
    t = _principal("1/sqrt(_u)")
    assert t.p == Fraction(1, 2)
    assert mx.exact_value(t.c) == 1


def test_puiseux_directo_producto_de_fraccionarios():
    # u^{1/2}·u^{1/3} = u^{5/6} (identidad exacta de potencias).
    s = _serie("_u^(1/2)*_u^(1/3)")
    assert s.m == Fraction(5, 6)
    assert [mx.exact_value(c) for c in s.c] == [1, 0, 0, 0, 0, 0, 0, 0]


def test_puiseux_directo_serie_completa_coeficientes():
    # √u/(1+u) = u^{1/2}(1 − u + u² − u³ + …):oráculo = serie geométrica,
    # no el resultado del motor.
    s = _serie("sqrt(_u)/(1+_u)", 5)
    assert s.m == Fraction(1, 2)
    assert [mx.exact_value(c) for c in s.c] == [1, -1, 1, -1, 1]


def test_puiseux_directo_raiz_por_polinomio():
    # √u·(1+u) = u^{1/2} + u^{3/2}: coeficientes [1, 1, 0, 0].
    s = _serie("sqrt(_u)*(1+_u)", 4)
    assert s.m == Fraction(1, 2)
    assert [mx.exact_value(c) for c in s.c] == [1, 1, 0, 0]


def test_puiseux_directo_denominadores_distintos_elige_el_menor():
    # √u + u^{1/3}: como u→0, u^{1/3} domina a u^{1/2}; orden en w = −1/3.
    t = _principal("sqrt(_u)+_u^(1/3)")
    assert t.p == Fraction(-1, 3)
    assert mx.exact_value(t.c) == 1


def test_puiseux_directo_simplificacion_previa():
    # √u·√u = u: la forma limpia ya no tiene exponentes fraccionarios.
    s = _serie("sqrt(_u)*sqrt(_u)")
    assert s.m == 1
    assert mx.exact_value(s.c[0]) == 1


def test_puiseux_directo_raiz_de_un_mas_u_sobre_u():
    # √(1+u)/u = u^{−1}(1 + u/2 − u²/8 + …): orden en w = +1. El 1/2
    # es el coeficiente de la corrección (binomial de (1+u)^{1/2}).
    t = _principal("sqrt(1+_u)/_u")
    assert t.p == Fraction(1)
    assert mx.exact_value(t.c) == 1
    s = _serie("sqrt(1+_u)/_u", 4)
    assert s.m == Fraction(-1)
    assert [mx.exact_value(c) for c in s.c] == [1, Fraction(1, 2), Fraction(-1, 8), Fraction(1, 16)]


@pytest.mark.parametrize("expr,motivo", [
    ("sqrt(-_u)", "signo ambiguo"),
    ("(-_u)^(1/2)", "signo ambiguo"),
])
def test_puiseux_rama_par_negativa_falla_cerrado(expr, motivo):
    with pytest.raises(L.NoSe, match=motivo):
        _serie(expr)


def test_puiseux_exponente_no_racional_falla_cerrado():
    with pytest.raises(L.NoSe, match="exponente no racional"):
        _serie("_u^a")


# ---------------------------------------------------------------------------
# regresiones: 0 / ±∞ / punto finito intactas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("expr,punto,lado,esperado", [
    ("sqrt(x)", "0", "+", Fraction(0)),
    ("sqrt(x^2+x)-x", "oo", "", Fraction(1, 2)),
    ("sqrt(x-1)", "1", "+", Fraction(0)),
    ("(sqrt(x-1)-sqrt(x-1+(x-1)^2))/(x-1)^(3/2)", "1", "+", Fraction(-1, 2)),
])
def test_regresiones_puiseux_existentes(expr, punto, lado, esperado):
    assert _exacto(_limite(expr, punto, lado)) == esperado


# ---------------------------------------------------------------------------
# ITEM 2: residuo superexponencial con signo oscilante
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("expr", [
    "exp(-sqrt(x))*sin(x)",
    "sin(x)*exp(-sqrt(x))",
    "exp(-sqrt(x))*cos(x)",
    "exp(-sqrt(x))*(2+sin(x))",
    "exp(-sqrt(x))*(1+sin(x))",
])
def test_exp_superexponencial_signo_oscilante_da_cero(expr):
    traza = L.Trace()
    r = L.limite(mx.parse(expr), "x", "oo", "", traza)
    assert r.valor == "0", r.texto()
    assert mx.exact_value(r.expr) == 0
    assert any(p.rule == "limite.por_ln" for p in traza.steps)


@pytest.mark.parametrize("expr,esperado", [
    ("exp(sqrt(x))/x^100", "+∞"),
    ("x^100/exp(sqrt(x))", "0"),
    ("exp(sqrt(x))/exp(x)", "0"),
    ("exp(-sqrt(x))", "0"),
    ("exp(sqrt(x))", "+∞"),
    ("exp(-ln(x)^2)", "0"),
])
def test_exp_superexponencial_signo_fijo_no_cambia(expr, esperado):
    assert _limite(expr).valor == esperado


@pytest.mark.parametrize("expr", [
    "exp(sqrt(x))*sin(x)/x",   # |f| → ∞ y el signo oscila: no hay límite
    "exp(sqrt(x))*sin(x)",     # ídem
])
def test_exp_superexponencial_signo_indeciso_falla_cerrado(expr):
    with pytest.raises((L.NoSe, ValidationError)):
        _limite(expr)


# ---------------------------------------------------------------------------
# contrato de calculadora
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("expr,punto,lado,exacto", [
    ("exp(-sqrt(x))*sin(x)", "oo", "", "0"),
    ("exp(-sqrt(x))*(2+sin(x))", "oo", "", "0"),
    ("exp(sqrt(x))/x^100", "oo", "", "+∞"),
    ("x^100/exp(sqrt(x))", "oo", "", "0"),
    ("sqrt(x^2+x)-x", "oo", "", "1/2"),
    ("(sqrt(x-1)-sqrt(x-1+(x-1)^2))/(x-1)^(3/2)", "1", "+", "-1/2"),
])
def test_calculadora_cumple_el_contrato(expr, punto, lado, exacto):
    r = ML.calcular(ML.Peticion("limite", {"expr": expr, "punto": punto, "lado": lado}))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    assert r.exacto == exacto, r.exacto


# ---------------------------------------------------------------------------
# oráculo numérico independiente (mpmath a 60 cifras)
# ---------------------------------------------------------------------------


def test_oraculo_numerico_signo_oscilante():
    # Oráculo independiente con decimal a 60 cifras: |exp(−√x)·sin x| ≤ exp(−√x)
    # porque |sin| ≤ 1. No usa la serie del motor.
    from decimal import Decimal, localcontext

    with localcontext() as ctx:
        ctx.prec = 60
        for k in (4, 8, 16):
            x = Decimal(10) ** k
            cota = (-x.sqrt()).exp()           # exp(−√x)
            assert cota < Decimal("1e-10"), (k, cota)
    # el límite es 0; el motor debe dar exactamente 0
    assert mx.exact_value(_limite("exp(-sqrt(x))*sin(x)").expr) == 0


def test_oraculo_numerico_serie_puiseux():
    # Oráculo independiente con decimal a 60 cifras: √u/(1+u) frente a
    # u^{1/2}(1 − u + u² − u³ + u⁴). La diferencia es O(u^5).
    from decimal import Decimal, localcontext

    with localcontext() as ctx:
        ctx.prec = 60
        for e in (4, 6):
            u = Decimal(1).scaleb(-e)
            real = u.sqrt() / (1 + u)
            serie = u.sqrt() * (1 - u + u ** 2 - u ** 3 + u ** 4)
            assert abs(real - serie) < u ** 4, (e, real, serie)
    s = _serie("sqrt(_u)/(1+_u)", 5)
    assert [mx.exact_value(c) for c in s.c] == [1, -1, 1, -1, 1]
