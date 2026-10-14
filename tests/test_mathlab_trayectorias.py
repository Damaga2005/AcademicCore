# SPDX-License-Identifier: MIT
"""Pruebas unitarias de Trayectorias Ortogonales en cartesianas y polares.

Validación rigurosa contra las notas de clase canónicas de
Equacions Diferencials i Transformades (Jorge Jiménez Urroz, ETSETB - UPC, Cap. 2.2).
"""

from __future__ import annotations

import pytest

from academic_core.domain.engineering.mathlab import contract as C
from academic_core.domain.engineering.mathlab import trayectorias as TR
from academic_core.domain.engineering.mathlab import verify as V


def test_trayectorias_circulos_tangentes_jimenez_urroz():
    """Valida el ejemplo de circunferencias tangentes al eje Y (Jiménez Urroz p. 14).

    Familia original: x² + y² = 2cx
    EDO original: y' = (y² - x²) / (2xy)
    EDO ortogonal: y' = 2xy / (x² - y²)
    Familia ortogonal: x² + y² = 2Ky (círculos tangentes al eje X en el origen).
    """
    r = TR.trayectorias_ortogonales("x^2 + y^2 = 2*c*x")
    assert r.familia_ortogonal == "x^2 + y^2 = 2*K*y"
    assert "2*x*y" in r.edo_ortogonal
    assert r.sello.verdict == V.VERIFIED
    assert len(r.puntos_comprobados) >= 2
    for p in r.puntos_comprobados:
        assert abs(p["prod"] - (-1.0)) < 1e-6


def test_trayectorias_circulos_concentricos():
    """Circunferencias concéntricas x² + y² = c² -> rectas y = Kx."""
    r = TR.trayectorias_ortogonales("x^2 + y^2 = c^2")
    assert r.familia_ortogonal == "y = K*x"
    assert r.sello.verdict == V.VERIFIED
    for p in r.puntos_comprobados:
        assert abs(p["prod"] - (-1.0)) < 1e-6


def test_trayectorias_parabolas_elipses():
    """Parábolas y = c x² -> elipses x² + 2y² = K."""
    r = TR.trayectorias_ortogonales("y = c*x^2")
    assert r.familia_ortogonal == "x^2 + 2*y^2 = K"
    assert r.sello.verdict == V.VERIFIED
    for p in r.puntos_comprobados:
        assert abs(p["prod"] - (-1.0)) < 1e-6


def test_trayectorias_hiperbolas():
    """Hipérbolas x y = c -> hipérbolas equiláteras x² - y² = K."""
    r = TR.trayectorias_ortogonales("x*y = c")
    assert r.familia_ortogonal == "x^2 - y^2 = K"
    assert r.sello.verdict == V.VERIFIED


def test_trayectorias_polar_jimenez_urroz():
    """Valida el ejemplo en coordenadas polares de Jiménez Urroz (p. 14).

    Familia original: r = 2c cos(θ)
    Familia ortogonal: r = 2K sin(θ).
    """
    r = TR.trayectorias_ortogonales("r = 2*c*cos(theta)", coord="polares")
    assert "sin" in r.familia_ortogonal
    assert r.sello.verdict == V.VERIFIED


def test_trayectorias_contrato():
    """Comprueba el contrato unificado con C.calcular."""
    pet = C.Peticion("trayectorias_ortogonales", {"ecuacion": "x^2 + y^2 = 2*c*x"})
    res = C.calcular(pet)
    assert res.operacion == "trayectorias_ortogonales"
    assert res.sello.verdict == V.VERIFIED
    assert "x^2 + y^2 = 2*K*y" in res.exacto
