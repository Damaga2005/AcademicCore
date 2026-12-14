# SPDX-License-Identifier: MIT
"""Puiseux en puntos finitos y límites laterales (hueco §4 de HUECOS-TEORICOS).

Los valores esperados se derivan con identidades exactas —racionalizar √A−√B—
y se comparan como ``Fraction``; el contraste numérico con mpmath es solo
secundario y se omite si mpmath no está instalado. Ningún valor esperado se
calcula con el motor bajo prueba.
"""
from __future__ import annotations

from fractions import Fraction

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import limites_termino_principal as L
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import ValidationError


def _resolver(expr: str, punto: str, lado: str = "", traza=None):
    return L.limite(mx.parse(expr), "x", punto, lado, traza)


def _exacto(expr: str, punto: str, lado: str = "", traza=None) -> Fraction:
    r = _resolver(expr, punto, lado, traza)
    assert r.expr is not None, r.texto()
    valor = mx.exact_value(r.expr)
    assert valor is not None, r.texto()
    return Fraction(valor)


def _reglas(traza) -> list[str]:
    return [paso.rule for paso in traza.steps]


# ---------------------------------------------------------------------------
# comportamiento previo (0 y ±∞) intacto
# ---------------------------------------------------------------------------


def test_raiz_x_en_cero_por_derecha_no_cambia():
    # √x → 0 por la derecha: el camino de 0 sigue dando el mismo valor exacto.
    assert _exacto("sqrt(x)", "0", "+") == Fraction(0)


def test_raiz_en_infinito_no_cambia():
    # √(x²+x) − x = x(√(1+1/x) − 1) → 1/2: camino de +∞ intacto.
    assert _exacto("sqrt(x^2+x)-x", "oo") == Fraction(1, 2)


# ---------------------------------------------------------------------------
# punto finito, un lado
# ---------------------------------------------------------------------------


def test_raiz_de_x_menos_p_por_derecha():
    assert _exacto("sqrt(x-1)", "1", "+") == Fraction(0)


def test_raiz_de_p_menos_x_por_izquierda():
    assert _exacto("sqrt(1-x)", "1", "-") == Fraction(0)


def test_diferencia_de_raices_misma_rama_por_derecha():
    # √h − √(h+h²) = −h²/(√h+√(h+h²)) → 0 (h = x−1 → 0⁺).
    traza = L.Trace()
    assert _exacto("sqrt(x-1)-sqrt(x-1+(x-1)^2)", "1", "+", traza) == Fraction(0)
    # desde el 2026-12-07 la serie de Puiseux de `limite._laurent` ya no rellena
    # coeficientes y resuelve el caso por el término principal; la sustitución
    # explícita x = p + sᵈ queda como respaldo
    assert {"limite.puiseux", "limite.principal"} & set(_reglas(traza))


def test_diferencia_de_raices_con_escala_da_menos_un_medio():
    # (√h−√(h+h²))/h^{3/2} = −1/(1+√(1+h)) → −1/2.
    assert _exacto(
        "(sqrt(x-1)-sqrt(x-1+(x-1)^2))/(x-1)^(3/2)", "1", "+"
    ) == Fraction(-1, 2)


def test_reciprocos_de_raices_con_escala_da_un_medio():
    # (1/√h−1/√(h+h²))·h^{−1/2} = 1/(√(1+h)(1+√(1+h))) → 1/2.
    assert _exacto(
        "(1/sqrt(x-1)-1/sqrt(x-1+(x-1)^2))*(x-1)^(-1/2)", "1", "+"
    ) == Fraction(1, 2)


def test_rama_izquierda_diferencia_con_escala():
    # h = 1−x → 0⁺: la misma identidad exacta por la izquierda.
    assert _exacto(
        "(sqrt(1-x)-sqrt(1-x+(1-x)^2))/(1-x)^(3/2)", "1", "-"
    ) == Fraction(-1, 2)


def test_rama_izquierda_reciprocos_con_escala():
    assert _exacto(
        "(1/sqrt(1-x)-1/sqrt(1-x+(1-x)^2))*(1-x)^(-1/2)", "1", "-"
    ) == Fraction(1, 2)


def test_punto_racional_no_entero():
    # El punto de rama puede ser racional no entero (x → 1/2⁺).
    assert _exacto(
        "(sqrt(x-1/2)-sqrt(x-1/2+(x-1/2)^2))/(x-1/2)^(3/2)", "1/2", "+"
    ) == Fraction(-1, 2)


def test_raiz_impar_de_un_monomial_negativo():
    # ∛(x−1) − ∛(x−1+(x−1)²) → 0: la rama impar de −sᵈ es real.
    assert _exacto("(x-1)^(1/3)-(x-1+(x-1)^2)^(1/3)", "1", "+") == Fraction(0)


# ---------------------------------------------------------------------------
# dos lados: solo se acepta si coinciden; si no, fail closed
# ---------------------------------------------------------------------------


def test_dos_lados_en_punto_de_rama_coinciden():
    # Ambas sustituciones x = 1 ± s³ dan 0; el límite bilateral se acepta.
    traza = L.Trace()
    assert _exacto("(x-1)^(1/3)-(x-1+(x-1)^2)^(1/3)", "1", "", traza) == Fraction(0)
    etiquetas = [paso.label for paso in traza.steps if paso.rule == "limite.puiseux"]
    assert (any("±" in texto and "ambos lados" in texto for texto in etiquetas)
            or "limite.principal" in _reglas(traza)), etiquetas
    # el bilateral solo vale si los dos laterales coinciden
    assert _exacto("(x-1)^(1/3)-(x-1+(x-1)^2)^(1/3)", "1", "+") == Fraction(0)
    assert _exacto("(x-1)^(1/3)-(x-1+(x-1)^2)^(1/3)", "1", "-") == Fraction(0)


def test_dos_lados_en_punto_de_rama_falla_cerrado():
    # √h−√(h+h²) solo existe por la derecha: por la izquierda el radicando es
    # negativo y el motor rechaza; nunca se devuelve un valor inventado.
    with pytest.raises((L.NoSe, ValidationError)):
        _resolver("sqrt(x-1)-sqrt(x-1+(x-1)^2)", "1", "")


def test_rama_par_de_negativo_se_rechaza_en_la_sustitucion():
    # Guarda explícita de rama: √(x−1) en 1⁻ → √(p−sᵈ) cambiaría de rama.
    a = mx.Num(Fraction(1))
    with pytest.raises(L.NoSe, match="signo ambiguo"):
        L._sustituye_finito(mx.parse("sqrt(x-1)"), "x", a, -1, 2, "_s")
    # La raíz impar de −sᵈ sí se reescribe con su signo.
    reescrita = L._sustituye_finito(mx.parse("(x-1)^(1/3)"), "x", a, -1, 3, "_s")
    assert mx.text(reescrita) == "-_s^1"


# ---------------------------------------------------------------------------
# casos donde Puiseux no hace falta / singularidades
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "expr,punto,lado,esperado",
    [
        ("(x^2-1)/(x-1)", "1", "", Fraction(2)),
        ("(x^3-8)/(x-2)", "2", "", Fraction(12)),
        ("1/x", "0", "+", None),  # +∞: se comprueba por texto, abajo
    ],
)
def test_funcion_racional_no_necesita_puiseux(expr, punto, lado, esperado):
    traza = L.Trace()
    r = _resolver(expr, punto, lado, traza)
    assert "limite.puiseux" not in _reglas(traza)
    if esperado is None:
        assert r.valor == "+∞"
    else:
        assert Fraction(mx.exact_value(r.expr)) == esperado


@pytest.mark.parametrize(
    "expr,punto,lado",
    [
        ("1/(x-1)^2", "1", ""),
        ("sqrt((x-1)^3+x-1)/(x-1)", "1", "+"),
    ],
)
def test_singularidades_se_deciden_sin_puiseux(expr, punto, lado):
    traza = L.Trace()
    r = _resolver(expr, punto, lado, traza)
    assert r.valor == "+∞", r.texto()
    assert "limite.puiseux" not in _reglas(traza)


# ---------------------------------------------------------------------------
# contrato (§5.9) y traza
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "expr,punto,lado,exacto",
    [
        ("sqrt(x-1)-sqrt(x-1+(x-1)^2)", "1", "+", "0"),
        ("(sqrt(x-1)-sqrt(x-1+(x-1)^2))/(x-1)^(3/2)", "1", "+", "-1/2"),
        ("(1/sqrt(x-1)-1/sqrt(x-1+(x-1)^2))*(x-1)^(-1/2)", "1", "+", "1/2"),
        ("(1/sqrt(1-x)-1/sqrt(1-x+(1-x)^2))*(1-x)^(-1/2)", "1", "-", "1/2"),
        ("(x-1)^(1/3)-(x-1+(x-1)^2)^(1/3)", "1", "", "0"),
    ],
)
def test_calculadora_cumple_el_contrato(expr, punto, lado, exacto):
    r = ML.calcular(ML.Peticion("limite", {"expr": expr, "punto": punto, "lado": lado}))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    assert r.exacto == exacto, r.exacto


def test_traza_puiseux_finito_sobrevive_a_serializar():
    traza = L.Trace()
    _resolver("(sqrt(x-1)-sqrt(x-1+(x-1)^2))/(x-1)^(3/2)", "1", "+", traza)
    texto = traza.to_text()
    assert L.Trace.from_text(texto).to_text() == texto
    assert any(paso.rule in ("limite.puiseux", "limite.principal") for paso in traza.steps)


# ---------------------------------------------------------------------------
# contraste numérico secundario (solo si mpmath está disponible)
# ---------------------------------------------------------------------------


def test_contraste_secundario_con_mpmath():
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 60
    # Valor exacto 1/2 de la forma racionalizada; mpmath solo confirma la tendencia.
    # A h finito la expresión vale (1 − (1+h)^(−1/2))/h = 1/2 − 3h/8 + 5h²/16 − …, así que
    # su distancia a 1/2 es ≈ 3h/8 y no puede bajar de un umbral fijo como 1e-20 (con
    # h = 1e-8 es 3,75e-9: el test anterior no podía pasar). Se exige la convergencia
    # de orden 1 y su coeficiente: |v − 1/2| < h y (v − 1/2)/h → −3/8.
    for k in (8, 16, 24):
        h = mp.mpf(10) ** (-k)
        valor = (1 / mp.sqrt(h) - 1 / mp.sqrt(h + h ** 2)) / mp.sqrt(h)
        error = valor - mp.mpf(1) / 2
        assert abs(error) < h, (k, valor)
        assert abs(error / h + mp.mpf(3) / 8) < mp.mpf("1e-6"), (k, error / h)
