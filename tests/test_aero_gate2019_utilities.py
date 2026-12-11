# SPDX-License-Identifier: MIT
"""Utilidades ORACULO derivadas de enunciados GATE 2019 localizados por OCR.

SIN clave oficial accesible (portal 2019 caído por DNS; el archivo del portal
2026 no guarda claves 2019 y DDG solo devuelve secundarios): estos tests son
de consistencia interna (fórmula cerrada / linealidad GF(2) / expresión
analítica), **no** validación oficial. Registro en
``docs/labs/AEROSPACE_VALIDACION_OFICIAL_GATE2019.md``."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.rocket import delta_v_from_burnout_mass
from academic_core.domain.circuits.satcom.link_problems import (
    linear_codeword_from_examples,
)


def test_delta_v_desde_masa_al_quemado():
    # GATE 2019 AE Q46 (localizado por OCR, sin clave oficial accesible):
    # Ve = 3000 m/s, masa al quemado 1000 kg, propelente consumido 720 kg.
    dv = delta_v_from_burnout_mass(burnout_mass_kg=D(1000),
                                   propellant_consumed_kg=D(720),
                                   exhaust_velocity_m_s=D(3000))
    assert abs(float(dv) / (3000.0 * math.log(1.72)) - 1) < 1e-12


def test_codigo_lineal_desde_ejemplos():
    # GATE 2019 EC Q7 (localizado por OCR, sin clave oficial accesible):
    # 0001 -> 0000111, 0011 -> 1100110; por linealidad 0010 -> XOR de ambas.
    examples = (("0001", "0000111"), ("0011", "1100110"))
    assert linear_codeword_from_examples("0011", examples) == "1100110"
    assert linear_codeword_from_examples("0010", examples) == "1100001"
    assert linear_codeword_from_examples("0000", examples) == "0000000"
    with pytest.raises(ControlError):  # fuera del span: no determinado
        linear_codeword_from_examples("1000", examples)
    with pytest.raises(ControlError):  # ejemplos inconsistentes
        linear_codeword_from_examples("0010", (("0000", "0000001"),))


def test_dv_escape_circular_4000km():
    # GATE 2019 AE Q42 (localizado por OCR, sin clave oficial accesible):
    # Δv mínima desde circular a 4000 km para escapar: (√2−1)·√(μ/r).
    oc = P.orbita_circular(mu="3.986e14 m^3/s^2", altitude="4000 km",
                           body_radius="6371 km")
    expected = (math.sqrt(2) - 1) * math.sqrt(3.986e14 / 10371000.0) / 1000.0
    assert abs(float(oc.dv_to_escape_km_s) / expected - 1) < 1e-9