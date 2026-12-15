# SPDX-License-Identifier: MIT
"""Operación ``sup_inf`` (ML-24): supremo e ínfimo exactos."""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import calculadoras_cotas_sup_inf  # noqa: F401
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.errors import UnsupportedError


def calc(d):
    return C.calcular(C.Peticion("sup_inf", d))


def test_finito():
    r = calc({"valores": ["1/2", "sqrt(2)", "3"]})
    assert r.ok
    assert "sup = 3" in r.exacto and "inf = 1/2" in r.exacto


def test_intervalo_abierto():
    r = calc({"a": "0", "b": "1", "abierto_a": True, "abierto_b": True})
    assert "sup = 1" in r.exacto and "inf = 0" in r.exacto
    assert "no se alcanza" in r.exacto


def test_sucesion_creciente():
    r = calc({"expr": "1-1/n", "var": "n", "desde": 1, "orden": "creciente"})
    assert "sup = 1" in r.exacto and "no se alcanza" in r.exacto
    assert "inf = 0" in r.exacto


def test_sucesion_auto():
    r = calc({"expr": "1-1/n", "var": "n", "desde": 1})
    assert "sup = 1" in r.exacto and "inf = 0" in r.exacto


def test_union_y_seminfinito():
    r = calc({"union": [{"a": "0", "b": "1"}, {"a": "2", "b": "3"}]})
    assert "sup = 3" in r.exacto and "inf = 0" in r.exacto
    assert "oo" in calc({"a": "0", "hasta": "oo"}).exacto


def test_forma_invalida():
    with pytest.raises(Exception):
        calc({"raro": 1})


# ---- imagen {f(x) : x ∈ I} (2026-12-07, validación oficial MIT 18.100B PS2 P3)

def _imagen(**e):
    from academic_core.domain.circuits.mathlab import contrato as C
    return C.calcular(C.Peticion("sup_inf", e)).exacto


def test_imagen_intervalo_cerrado_alcanza_ambos() -> None:
    # x + 1/x en [1/2, 2]: los extremos dan 5/2 (alcanzado) y x = 1 da 2
    assert _imagen(imagen="x + 1/x", a="1/2", b="2") == \
        "sup = 5/2 (se alcanza); inf = 2 (se alcanza)"


def test_imagen_cuadratica_minimo_interior() -> None:
    # x² − 2x en (0, 3): mínimo −1 en x = 1; sup 3 en x→3 no alcanzado; x→0 da 0
    assert _imagen(imagen="x^2 - 2*x", a="0", b="3", abierto_a=True, abierto_b=True) == \
        "sup = 3 (no se alcanza); inf = -1 (se alcanza)"


def test_imagen_limite_igual_a_valor_alcanzado_cuenta_como_alcanzado() -> None:
    # 1 − x² en (−1, 1]: f(1) = 0 alcanzado aunque x→−1 también tienda a 0
    assert _imagen(imagen="1 - x^2", a="-1", b="1", abierto_a=True) == \
        "sup = 1 (se alcanza); inf = 0 (se alcanza)"


def test_imagen_polo_dentro_falla_cerrado() -> None:
    with pytest.raises(UnsupportedError):
        _imagen(imagen="1/x", a="-1", b="1")


def test_imagen_funcion_fuera_de_alcance_falla_cerrado() -> None:
    with pytest.raises(UnsupportedError):
        _imagen(imagen="sin(x)")


def test_imagen_con_parametro_falla_cerrado() -> None:
    with pytest.raises(UnsupportedError):
        _imagen(imagen="a*x", a="0", b="1")


def test_imagen_critico_irracional_falla_cerrado() -> None:
    # x³ − 6x: críticos ±√2, fuera de la aritmética racional de esta forma
    with pytest.raises(UnsupportedError):
        _imagen(imagen="x^3 - 6*x", a="-2", b="2")
