# SPDX-License-Identifier: MIT
"""Pruebas unitarias de Espacios de Hilbert y Aproximación Funcional L²[a, b].

Validación rigurosa contra las notas de clase canónicas de
Equacions Diferencials i Transformades (Josep M. Aroca, ETSETB - UPC, Maig 2023).
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.engineering.mathlab import contract as C
from academic_core.domain.engineering.mathlab import hilbert as HB
from academic_core.domain.engineering.mathlab import verify as V


def test_hilbert_aroca_exemple_6_1():
    """Valida el Exemple 6.1 de Josep M. Aroca (pág. 6-7).

    Aproximar f(x) = e^x en L²[0, 1] mediante polinomios de grado 2:
    - Base ortogonal: {1, x - 1/2, x² - x + 1/6}
    - Normas al cuadrado: {1, 1/12, 1/180}
    - Coeficientes: λ0 = e - 1, λ1 = 18 - 6e, λ2 = 210e - 570
    - Polinomio óptimo: (210e - 570)x² + (588 - 216e)x + (39e - 105)
    - Error cuadrático medio: ~2.78e-5
    - Comparación Taylor: Taylor p2(x) = 1 + x + x²/2 tiene error ~6.35e-3 (~228x mayor).
    """
    r = HB.proyeccion_l2("exp(x)", 0.0, 1.0, grado=2)

    # 1. Comprobar normas cuadradas
    assert abs(r.normas_cuadradas[0] - 1.0) < 1e-6
    assert abs(r.normas_cuadradas[1] - (1.0 / 12.0)) < 1e-6
    assert abs(r.normas_cuadradas[2] - (1.0 / 180.0)) < 1e-6

    # 2. Comprobar coeficientes de Fourier teóricos
    e_val = math.e
    lam0_esperado = e_val - 1.0
    lam1_esperado = 18.0 - 6.0 * e_val
    lam2_esperado = 210.0 * e_val - 570.0
    assert abs(r.coeficientes_fourier[0] - lam0_esperado) < 1e-5
    assert abs(r.coeficientes_fourier[1] - lam1_esperado) < 1e-5
    assert abs(r.coeficientes_fourier[2] - lam2_esperado) < 1e-5

    # 3. Comprobar error cuadrático medio (0.0000278)
    assert abs(r.error_cuadratico_medio - 2.7835e-5) < 1e-6

    # 4. Comprobar error de Taylor (0.006349)
    assert r.error_taylor is not None
    assert abs(r.error_taylor - 6.349e-3) < 1e-4
    assert r.error_taylor > 100 * r.error_cuadratico_medio

    # 5. Sello verificado
    assert r.sello.verdict == V.VERIFIED


def test_hilbert_sin_x_intervalo_pi():
    """Aproximación de sin(x) en [0, pi] con grado 1 (recta de mejor ajuste en L²)."""
    r = HB.proyeccion_l2("sin(x)", 0.0, math.pi, grado=1)
    assert len(r.base_ortogonal) == 2
    assert r.error_cuadratico_medio >= 0.0
    assert r.sello.verdict == V.VERIFIED


def test_hilbert_polinomio_exacto():
    """Si f(x) ya es un polinomio de grado ≤ n, el error L² debe ser 0."""
    r = HB.proyeccion_l2("x^2 + 2*x + 1", -1.0, 1.0, grado=2)
    assert abs(r.error_cuadratico_medio) < 1e-9
    assert r.sello.verdict == V.VERIFIED


def test_hilbert_contrato():
    """Comprueba la llamada a través del despachador central de contratos."""
    pet = C.Peticion("hilbert", {"f": "exp(x)", "a": 0, "b": 1, "grado": 2})
    res = C.calcular(pet)
    assert res.operacion == "hilbert"
    assert res.sello.verdict == V.VERIFIED
    assert "Aproximacion en Espacio de Hilbert" in res.exacto
    assert len(res.traza) > 0
