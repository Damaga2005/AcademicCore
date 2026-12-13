# SPDX-License-Identifier: MIT
"""Tests de la simulacion de calor 2D explicita. Origen: separados por dominio desde test_fisica_cierre_huecos.py el 2026-12-13."""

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


def test_calor_2d_centro_y_convergencia():
    r = _calc("simulacion_calor_2d_explicita")
    assert r.ok
    # Bordes 350/250/300/300: el centro estacionario es la media de bordes
    assert r.valores["T_centro_K"] == pytest.approx(300.0, abs=2.0)
    assert r.valores["diferencia_convergencia_K"] < 1.0
    assert r.valores["T_min_K"] >= 250.0 and r.valores["T_max_K"] <= 350.0
