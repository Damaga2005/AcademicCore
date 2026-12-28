# SPDX-License-Identifier: MIT
"""Pruebas unitarias y contraejemplos para las 3 reglas formales exactas nuevas en mathlab:
- desigualdad_intervalo (Sturm exacto en ℚ[x] sobre [a, b] / (a, b))
- identidad_trigonometrica (sustitución exacta de Weierstrass en ℚ(t))
- reduccion_al_absurdo (insatisfacibilidad exacta de premisas ∧ ¬conclusión)
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import pruebas_verifica as PV
from academic_core.errors import AcademicCoreError


def _prueba(regla: str, antes: dict, despues: object = True) -> dict:
    return {
        "hipotesis": [],
        "pasos": [{"regla": regla, "antes": antes, "despues": despues}],
        "tesis": True,
    }


# -- desigualdad_intervalo -------------------------------------------------------------------------

@pytest.mark.parametrize("antes", [
    {"expr": "x*(1 - x)", "a": 0, "b": 1},
    {"expr": "1 - x^2", "a": -1, "b": 1, "estricta": True, "abierta": True},
    {"expr": "(x - 1/2)^2", "a": 0, "b": 1},
    {"expr": "x^3 - 3*x + 2", "a": 0, "b": 3},  # raíz doble en x=1: no cambia de signo
    {"expr": "x^2 + 1", "a": "-5/2", "b": "7/3", "estricta": True},
])
def test_desigualdad_intervalo_valida(antes):
    res = PV.verifica(_prueba("desigualdad_intervalo", antes))
    assert res["verdict"] == "probada"


@pytest.mark.parametrize("antes", [
    {"expr": "x*(1 - x)", "a": 0, "b": 1, "estricta": True},          # falla en extremos 0 y 1
    {"expr": "x - 1/2", "a": 0, "b": 1},                              # raíz interior x=1/2
    {"expr": "-x^2 - 1", "a": -1, "b": 1},                            # negativa en todo el intervalo
    {"expr": "x^2", "a": 1, "b": 1},                                  # a >= b inválido
    {"expr": "x^2", "a": 0.5, "b": 1},                                # float rechazado
])
def test_desigualdad_intervalo_rechaza_contraejemplos(antes):
    with pytest.raises(AcademicCoreError):
        PV.verifica(_prueba("desigualdad_intervalo", antes))


# -- identidad_trigonometrica ----------------------------------------------------------------------

@pytest.mark.parametrize("lhs,rhs", [
    ("sin(x)^2 + cos(x)^2", "1"),
    ("sin(2*x)", "2*sin(x)*cos(x)"),
    ("cos(2*x)", "2*cos(x)^2 - 1"),
    ("cos(2*x)", "1 - 2*sin(x)^2"),
    ("1 + tan(x)^2", "sec(x)^2"),
    ("(1 - cos(2*x))/2", "sin(x)^2"),
    ("sin(-x)", "-sin(x)"),
    ("cos(-x)", "cos(x)"),
])
def test_identidad_trigonometrica_valida(lhs, rhs):
    res = PV.verifica(_prueba("identidad_trigonometrica", {"lhs": lhs, "rhs": rhs}))
    assert res["verdict"] == "probada"


@pytest.mark.parametrize("lhs,rhs", [
    ("sin(x) + cos(x)", "1"),
    ("sin(2*x)", "sin(x)"),
    ("cos(2*x)", "cos(x)^2 + sin(x)^2"),
    ("sin(3*x)", "3*sin(x) - 4*sin(x)^3"),  # fuera de {±x, ±2x} -> falla cerrado
    ("exp(x)", "1"),                         # función no trigonométrica -> falla cerrado
])
def test_identidad_trigonometrica_rechaza(lhs, rhs):
    with pytest.raises(AcademicCoreError):
        PV.verifica(_prueba("identidad_trigonometrica", {"lhs": lhs, "rhs": rhs}))


# -- reduccion_al_absurdo --------------------------------------------------------------------------

@pytest.mark.parametrize("antes", [
    {"premisas": ["p", "p -> q"], "conclusion": "q"},
    {"premisas": ["p -> q", "q -> r"], "conclusion": "p -> r"},
    {"premisas": ["p | q", "~p"], "conclusion": "q"},
    {"antecedente": "p -> q", "consecuente": "~q -> ~p"},
])
def test_reduccion_al_absurdo_valida(antes):
    res = PV.verifica(_prueba("reduccion_al_absurdo", antes))
    assert res["verdict"] == "probada"


@pytest.mark.parametrize("antes", [
    {"premisas": ["p -> q", "q"], "conclusion": "p"},   # falacia de afirmación del consecuente
    {"premisas": ["p | q"], "conclusion": "p & q"},     # contraejemplo p=T, q=F
    {"premisas": [], "conclusion": "p"},                # premisas vacías
])
def test_reduccion_al_absurdo_rechaza(antes):
    with pytest.raises(AcademicCoreError):
        PV.verifica(_prueba("reduccion_al_absurdo", antes))
