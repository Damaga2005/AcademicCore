# SPDX-License-Identifier: MIT
"""Operación ``sup_inf`` (ML-24): supremo e ínfimo exactos."""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import calculadoras_ml24  # noqa: F401
from academic_core.domain.circuits.mathlab import contract as C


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
