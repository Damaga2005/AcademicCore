# SPDX-License-Identifier: MIT
"""Constantes planetarias: registro, consistencia con EARTH y escapes conocidos.

Oráculo: velocidades de escape superficiales (ecuador) recomputadas en float
desde μ y radio ecuatorial almacenados, contrastadas con los valores de
referencia conocidos (fichas NASA/JPL, tolerancia amplia documentada)."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.bodies import (
    ALL_BODIES,
    EARTH,
    MOON,
    PLANET_ORDER,
    PLANETS,
    SUN,
    planet_constants,
)

_ESCAPE_KM_S = {
    "Mercury": (4.25, 0.02), "Venus": (10.36, 0.03), "Earth": (11.186, 0.03),
    "Moon": (2.38, 0.02), "Mars": (5.03, 0.03), "Jupiter": (59.5, 0.15),
    "Saturn": (35.5, 0.15), "Uranus": (21.3, 0.1), "Neptune": (23.5, 0.1),
    "Sun": (617.7, 2.0),
}


def test_registro_completo_y_orden():
    assert PLANET_ORDER == ("Mercury", "Venus", "Earth", "Mars",
                            "Jupiter", "Saturn", "Uranus", "Neptune")
    assert set(PLANETS) == set(PLANET_ORDER)
    assert set(ALL_BODIES) == set(PLANET_ORDER) | {"Sun", "Moon"}
    assert PLANETS["Earth"] is planet_constants("earth")
    assert planet_constants("LUNA") is MOON
    assert planet_constants("Sol") is SUN
    with pytest.raises(ControlError):  # Plutón: planeta enano desde 2006, fuera del registro
        planet_constants("Pluto")
    with pytest.raises(ControlError):
        planet_constants("")


def test_tierra_consistente_con_el_repo():
    e = PLANETS["Earth"]
    assert e.mu_m3_s2 == EARTH.mu_m3_s2
    assert e.mass_kg == EARTH.mass_kg
    assert e.mean_radius_m == EARTH.radius_m


def test_escapes_superficiales_conocidos():
    for name, (reference, tol) in _ESCAPE_KM_S.items():
        body = planet_constants(name)
        v_escape = math.sqrt(2 * float(body.mu_m3_s2)
                             / float(body.equatorial_radius_m)) / 1000.0
        assert abs(v_escape - reference) < tol, (name, v_escape, reference)


def test_circular_terrestre_superficie():
    # Velocidad circular en el ecuador terrestre desde las constantes guardadas.
    e = PLANETS["Earth"]
    v_circ = math.sqrt(float(e.mu_m3_s2) / float(e.equatorial_radius_m))
    assert abs(v_circ / 1000.0 - 7.906) < 0.01