# SPDX-License-Identifier: MIT
"""Operación ``cotas`` (ML-24): desigualdades justificadas con fracciones."""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import calculadoras_cotas_sup_inf  # noqa: F401
from academic_core.domain.circuits.mathlab import contrato as C


def calc(expr, orden=6):
    return C.calcular(C.Peticion("cotas", {"expr": expr, "orden": orden}))


def test_demostrada():
    r = calc("2*sqrt(2) < pi")
    assert r.ok and r.sello.verdict == "verificado"
    assert "demostrada" in r.exacto
    assert any(p.latex for p in r.traza.steps)


def test_falsa_e_indecisa():
    assert "falsa" in calc("pi < 2*sqrt(2)").exacto
    with pytest.raises(Exception):
        calc("sqrt(2) < 14142135/10000000")


def test_e_y_aviso_gamma():
    assert "demostrada" in calc("e < 3").exacto
    assert any("literatura" in a for a in calc("gamma < 1").avisos)


def test_forma_invalida():
    with pytest.raises(Exception):
        C.calcular(C.Peticion("cotas", {"expr": "sin(x)"}))
