# SPDX-License-Identifier: MIT
"""Validación oficial (Regla 11) para ML-29/ML-31/ML-35 y pruebas de normalización OCR (CI-13/CI-15)."""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.domain.circuits.exercises.enunciado import analiza
from academic_core.domain.circuits.mathlab import algebra_lineal, mvexpr, pruebas
from academic_core.domain.circuits.units import parse_quantity
from academic_core.errors import ValidationError
from academic_core.infrastructure.circuits_enunciado_archivos import _normaliza_ocr_circuitos


# --- ML-31: Autovalores/autovectores irracionales (Strang, Intro. Linear Algebra, 5ª ed. §6.1) ---

def test_regla11_ml31_strang_autovalores_irracionales():
    """Fuente: Gilbert Strang, Introduction to Linear Algebra (5th ed., §6.1).
    Matriz simétrica A = [[1, 1], [1, 2]] -> autovalores exactos (3 ± √5)/2.
    """
    res = algebra_lineal.autovalores([[1, 1], [1, 2]])
    evals = [mvexpr.evaluate(v, {}) for v in res]
    assert all(abs(z.imag) < 1e-12 for z in evals)
    vals = sorted(z.real for z in evals)
    esperados = sorted([(3.0 - math.sqrt(5.0)) / 2.0, (3.0 + math.sqrt(5.0)) / 2.0])
    assert len(vals) == 2
    assert vals[0] == pytest.approx(esperados[0], rel=1e-9)
    assert vals[1] == pytest.approx(esperados[1], rel=1e-9)


# --- ML-29 / ML-35: Demostrador formal (Rosen, Discrete Mathematics, 7ª ed. §1.6 y §5.1) ---

def test_regla11_ml35_rosen_deduccion_proposicional_valida():
    """Fuente: Kenneth H. Rosen, Discrete Mathematics and Its Applications (7th ed., §1.6).
    Modus Tollens (Ej. 6), Silogismo Hipotético (Ej. 7), Contrarrecíproco y De Morgan.
    """
    casos = [
        (["p -> q", "~q"], "~p"),                      # Modus Tollens
        (["p -> q", "q -> r"], "p -> r"),              # Silogismo hipotético
        (["p -> q"], "~q -> ~p"),                      # Contrarrecíproco
        (["~(p | q)"], "~p & ~q"),                     # Ley de De Morgan
        (["p | q", "~p"], "q"),                        # Silogismo disyuntivo
    ]
    for premisas, conclusion in casos:
        res = pruebas.verifica({
            "tesis": "verdadero",
            "pasos": [{
                "regla": "deduccion_proposicional",
                "antes": {"premisas": premisas, "conclusion": conclusion},
                "despues": "verdadero",
            }],
        })
        assert res["verdict"] == "probada"
        assert res["pasos_verificados"] == 1


def test_regla11_ml35_rosen_rechaza_falacia_con_contraejemplo():
    """Fuente: Rosen §1.6 — Falacia de afirmación del consecuente: p -> q, q ⊭ p."""
    with pytest.raises(ValidationError, match="contraejemplo"):
        pruebas.verifica({
            "tesis": "verdadero",
            "pasos": [{
                "regla": "deduccion_proposicional",
                "antes": {"premisas": ["p -> q", "q"], "conclusion": "p"},
                "despues": "verdadero",
            }],
        })


def test_regla11_ml35_rosen_induccion_suma():
    """Fuente: Rosen §5.1 Ejemplo 1 — Σ_{k=1}^n k = n(n+1)/2."""
    res = pruebas.verifica({
        "tesis": "verdadero",
        "pasos": [{
            "regla": "induccion_suma",
            "antes": {
                "var": "n",
                "indice": "k",
                "base": 1,
                "termino": "k",
                "cerrada": "n*(n + 1)/2",
            },
            "despues": "verdadero",
        }],
    })
    assert res["verdict"] == "probada"


# --- CI-13 / CI-15: Normalización OCR de referencias de componentes --------------------------

def test_ci13_normaliza_ocr_rl_a_r1_sin_tocar_RL():
    crudo = "Rl = 4.7 k0hm\nRL = 1 kohm\nCl = 100 nF\nVs = 12 V\nCalcula Vout"
    limpio = _normaliza_ocr_circuitos(crudo)
    assert "R1 = 4.7 kohm" in limpio
    assert "RL = 1 kohm" in limpio
    assert "C1 = 100 nF" in limpio
    borr = analiza(limpio)
    datos = {d.nombre.upper(): d for d in borr.datos}
    assert parse_quantity(datos["R1"].texto).to_base() == Decimal("4700")
    assert parse_quantity(datos["RL"].texto).to_base() == Decimal("1000")
    assert parse_quantity(datos["C1"].texto).to_base() == Decimal("1e-7")
