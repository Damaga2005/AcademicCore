# SPDX-License-Identifier: MIT
"""Hueco §4: ln de una suma con un exponencial de crecimiento intermedio.

``exp(√x)`` no tiene término principal en la escala de cuatro dimensiones
(crece más que toda potencia y menos que toda ``e^(qx)``), así que la suma
``exp(√x) + 1`` no se podía comparar y ``(exp(√x)+1)/exp(x)`` fallaba cerrado.
Lasolución acepta ``ln(f)`` cuando hay un sumando dominante único ``g`` y el
resto ``h`` satisface ``h/g → 0`` por comparación exacta de escalas:
``ln(f) = ln(g) + ln(1 + h/g)`` con ``ln(1 + h/g) → 0``.

Los valores esperados vienen de oráculos independientes: identidades exactas
y muestreo con ``decimal`` a 60 cifras, nunca del motor bajo prueba.
"""
from __future__ import annotations

from decimal import Decimal, localcontext

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import limites_termino_principal as L
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import ValidationError


def _limite(expr: str, punto: str = "oo", lado: str = ""):
    return L.limite(mx.parse(expr), "x", punto, lado)


def _exacto(r) -> Decimal | int:
    assert r.expr is not None, r.texto()
    v = mx.exact_value(r.expr)
    assert v is not None, r.texto()
    return v


# ---------------------------------------------------------------------------
# 1. los dos rechazos concretos
# ---------------------------------------------------------------------------


def test_ln_suma_intermedia_cociente_da_cero():
    # (exp(√x)+1)/exp(x) = exp(√x−x)+exp(−x) → 0.
    r = _limite("(exp(sqrt(x))+1)/exp(x)")
    assert r.valor == "0", r.texto()
    assert _exacto(r) == 0


def test_ln_suma_intermedia_forma_distribuida_da_cero():
    # La forma distribuida del mismo límite antes también fallaba cerrado.
    r = _limite("exp(sqrt(x)-x)+exp(-x)")
    assert r.valor == "0", r.texto()
    assert _exacto(r) == 0


# ---------------------------------------------------------------------------
# 2. el cociente recíproco y el análogo x² vs exp(x)
# ---------------------------------------------------------------------------


def test_ln_suma_cociente_reciproco_da_uno():
    r = _limite("exp(x)/(exp(x)+1)")
    assert _exacto(r) == 1


@pytest.mark.parametrize("expr,esperado", [
    ("(x^2+1)/exp(x)", "0"),
    ("exp(x)/(x^2+1)", "+∞"),
    ("(exp(x)+x^2)/exp(x)", "1"),
    ("(x^2+exp(sqrt(x)))/exp(x)", "0"),
    ("(exp(x)+exp(sqrt(x))+1)/x^100", "+∞"),
])
def test_ln_suma_potencia_contra_exponencial(expr, esperado):
    assert _limite(expr).valor == esperado


# ---------------------------------------------------------------------------
# 3. ln(exp(g)) y ln de suma con dominante único
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("expr,esperado", [
    ("ln(exp(x))", "+∞"),
    ("ln(exp(-x))", "−∞"),
    ("ln(exp(x^2))", "+∞"),
    ("ln(exp(x)+1)", "+∞"),  # camino directo, no la nueva regla
    ("ln(x^2+1)", "+∞"),
    ("ln(exp(sqrt(x))+1)", "+∞"),  # sí usa la nueva regla
    ("ln(exp(sqrt(x))+x^100)", "+∞"),
])
def test_ln_de_suma_con_dominante_unico(expr, esperado):
    assert _limite(expr).valor == esperado


def test_traza_nombra_dominante_y_resto():
    traza = L.Trace()
    L.limite(mx.parse("(exp(sqrt(x))+1)/exp(x)"), "x", "oo", "", traza)
    pasos = [p for p in traza.steps if p.rule == "limite.ln_suma_dominante"]
    assert pasos, [p.rule for p in traza.steps]
    etiqueta = pasos[0].label
    assert "dominante" in etiqueta and "exp(sqrt(" in etiqueta
    assert "resto" in etiqueta and "despreciable" in etiqueta
    assert pasos[0].why


# ---------------------------------------------------------------------------
# 4. fail cerrado: dominantes comparables y signo no fijo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("expr", [
    "exp(sqrt(x))+exp(sqrt(x))",
    "2*exp(sqrt(x))+exp(sqrt(x))",
    "exp(sqrt(x))-exp(sqrt(x))",
])
def test_ln_suma_dos_dominantes_comparables_falla_cerrado(expr):
    with pytest.raises((L.NoSe, ValidationError)):
        _limite(expr)


@pytest.mark.parametrize("expr", [
    "-exp(sqrt(x))+1",
    "-exp(sqrt(x))+exp(x)",
    "exp(sqrt(x))*sin(x)",   # regresión: signo oscilante sin socio que lo anule
])
def test_ln_suma_signo_no_fijo_falla_cerrado(expr):
    with pytest.raises((L.NoSe, ValidationError)):
        _limite(expr)


# ---------------------------------------------------------------------------
# 5. regresiones 0 / ±∞ / finito y Puiseux intactas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("expr,punto,lado,esperado", [
    ("sqrt(x)", "0", "+", 0),
    ("exp(-sqrt(x))", "oo", "", 0),
    ("exp(sqrt(x))/x^100", "oo", "", "+∞"),
    ("x^100/exp(sqrt(x))", "oo", "", "0"),
])
def test_regresiones_no_cambian(expr, punto, lado, esperado):
    r = _limite(expr, punto, lado)
    if isinstance(esperado, str):
        assert r.valor == esperado
    else:
        assert _exacto(r) == esperado


def test_regresion_puiseux_exacta():
    r = _limite("sqrt(x^2+x)-x")
    assert _exacto(r) == 1 / 2


# ---------------------------------------------------------------------------
# 6. contrato de calculadora
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("expr,exacto", [
    ("(exp(sqrt(x))+1)/exp(x)", "0"),
    ("exp(sqrt(x)-x)+exp(-x)", "0"),
    ("exp(x)/(exp(x)+1)", "1"),
    ("(x^2+1)/exp(x)", "0"),
    ("exp(x)/(x^2+1)", "+∞"),
])
def test_calculadora_cumple_el_contrato(expr, exacto):
    r = ML.calcular(ML.Peticion("limite", {"expr": expr, "punto": "oo", "lado": ""}))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    assert r.exacto == exacto, r.exacto


# ---------------------------------------------------------------------------
# 7. oráculo independiente: decimal a 60 cifras e identidades exactas
# ---------------------------------------------------------------------------


def test_oraculo_decimal_identidad_y_decaimiento():
    # (e^√x + 1)/e^x = e^(√x−x) + e^(−x): identidad algebraica exacta,
    # comprobada con decimal (no con el motor). Además ambas formas decaen.
    with localcontext() as ctx:
        ctx.prec = 60
        anteriores = []
        for k in (4, 5, 6):
            x = Decimal(10) ** k
            raiz = x.sqrt()
            forma1 = (raiz.exp() + 1) / x.exp()
            forma2 = (raiz - x).exp() + (-x).exp()
            # La identidad es exacta; decimal redondea a 60 cifras, así que se
            # compara con tolerancia relativa (no se reutiliza el motor).
            assert abs(forma1 - forma2) <= abs(forma1) * Decimal("1e-30"), (k, forma1, forma2)
            assert forma1 < Decimal("1e-10"), (k, forma1)
            anteriores.append(forma1)
        assert anteriores[0] > anteriores[1] > anteriores[2] > 0


def test_oraculo_decimal_reciproco():
    # e^x/(e^x+1) = 1/(1 + e^(−x)) → 1: identidad exacta + muestreo decimal.
    with localcontext() as ctx:
        ctx.prec = 60
        for k in (4, 6):
            x = Decimal(10) ** k
            a = x.exp() / (x.exp() + 1)
            b = 1 / (1 + (-x).exp())
            assert abs(a - b) <= abs(b) * Decimal("1e-30"), (k, a, b)
            assert abs(a - 1) < Decimal("1e-10"), (k, a)
    assert _exacto(_limite("exp(x)/(exp(x)+1)")) == 1
