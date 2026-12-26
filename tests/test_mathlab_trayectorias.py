# SPDX-License-Identifier: MIT
"""Pruebas unitarias de Trayectorias Ortogonales en cartesianas y polares.

Validación rigurosa contra las notas de clase canónicas de
Equacions Diferencials i Transformades (Jorge Jiménez Urroz, ETSETB - UPC, Cap. 2.2).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import trayectorias as TR
from academic_core.domain.circuits.mathlab import verify as V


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


@pytest.mark.parametrize("familia, sale", {
    "4*x^2 + y^2 = c": "y = K*x^(1/4)",                      # antes: y = K*x, con el sello de verificado
    "y = c*x^2 + 1": "x^2 + 2*y^2 - 4*y = K",                # antes: la de y = c*x^2
    "r = c*cos(3*theta)": "r = K*raiz(sin(3*θ), 9)",         # antes: r = 2*K*sin(theta)
    "y = c*x^3": "x^2 + 3*y^2 = K",                          # antes: G(x, y, K) = 0
    "x^2 - y^2 = c": "y = K/x",
    "y = c*exp(x)": "2*x + y^2 = K",
    "y = x + c": "x + y = K",
    "y = c": "x = K",
    "r = c*(1 + cos(theta))": "r = K*(1 - cos(θ))",
    "r = c*exp(2*theta)": "r = K*exp(-1/2*θ)",
    "r^2 = c*sin(2*theta)": "r = K*sqrt(cos(2*θ))",
}.items())
def test_cada_familia_con_la_suya(familia, sale):
    r = TR.trayectorias_ortogonales(familia, coord="polares" if familia.startswith("r") else "cartesianas")
    assert r.familia_ortogonal == sale and r.sello.verdict == V.VERIFIED


@pytest.mark.parametrize("familia", ["y = tan(x + c)", "y = c*x + c^2", "y = x^2", "y = a*x + b"])
def test_lo_que_no_se_sabe_no_se_da_por_verificado(familia):
    from academic_core.errors import AcademicCoreError

    with pytest.raises(AcademicCoreError):
        TR.trayectorias_ortogonales(familia)


def test_ninguna_respuesta_se_queda_sin_curva():
    for a in (1, 2, 3):
        for n in (1, 2, 3, -1, -2):
            r = TR.trayectorias_ortogonales(f"{a}*y = c*x^({n})")
            assert "G(" not in r.familia_ortogonal and len(r.puntos_comprobados) >= 5
