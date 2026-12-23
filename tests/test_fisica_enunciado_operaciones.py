# SPDX-License-Identifier: MIT
"""Tests del asistente de enunciado sobre operaciones avanzadas. Origen: separados por dominio desde test_fisica_cierre_huecos.py el 2026-12-13."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.enunciado import proponer_borrador


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


@pytest.mark.parametrize("texto,esperado", [
    ("Calcula la magnetizacion superparamagnetica usando la funcion de "
     "Langevin para las particulas.", "magnetizacion_langevin_brillouin"),
    ("Calcula el umbral de produccion relativista para protones sobre "
     "blanco fijo.", "umbral_produccion_relativista"),
])
def test_enunciado_recomienda_operaciones_avanzadas(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado
