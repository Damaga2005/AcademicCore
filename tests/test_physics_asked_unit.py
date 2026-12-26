# SPDX-License-Identifier: MIT
"""La respuesta en la unidad que se pide: «¿cuál es su velocidad en km/h?»."""

from __future__ import annotations

import math

import pytest

from academic_core.application.physics_asked_unit import asked_unit
from academic_core.domain.circuits.physics.unidades import convertir


@pytest.mark.parametrize(("text", "unit"), [
    ("Un corredor hace 100 m en 9,58 s. ¿Cuál es su velocidad en km/h?", "km/h"), ("¿Cuántos gramos de agua se calientan?", "g"), ("¿Cuántos litros ocupan 2 moles?", "L"), ("¿Qué volumen en litros ocupan?", "L"),
    ("¿Cuánto tarda en minutos?", "min"), ("Calcula la presión en atmósferas", "atm"), ("¿Cuánta energía gasta en kWh?", "kWh"), ("¿Cuántos milímetros de mercurio son?", "mmHg"), ("¿Cuántos centímetros cúbicos ocupa?", "cm³"),
    ("¿Cuántos metros recorre en 5 segundos?", "m"),
    # no se pide ninguna, o se piden dos
    ("Un coche va a 90 km/h. ¿Cuánto tarda en recorrer 10 km?", ""), ("¿Qué distancia recorre en un minuto?", ""), ("¿Cuál es la velocidad en m/s y en km/h?", ""), ("¿Cuántos litros por minuto salen?", ""), ("Halla la fuerza en el punto A", ""),
])
def test_the_unit_that_is_asked(text, unit):
    assert asked_unit(text) == unit


@pytest.mark.parametrize(("value", "a", "b", "want"), [
    (1, "rev/s", "rad/s", 2 * math.pi), (1, "rev", "°", 360), (60, "rpm", "Hz", 1), (1, "Hz", "rpm", 60), (2, "rev/s", "Hz", 2), (30, "rev/min", "rad/s", math.pi), (3, "Hz", "kHz", 0.003),
])
def test_turns_are_not_radians(value, a, b, want):
    """1 rev/s se convertía en 1 rad/s, y 60 rpm en 6,28 Hz."""
    assert math.isclose(convertir(value, a, b), want, rel_tol=1e-12)


def test_a_hertz_is_not_a_radian_per_second():
    assert convertir(1, "Hz", "rad/s") is None and convertir(1, "rad/s", "Hz") is None


def test_the_answer_in_the_screen(qapp, tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    from test_qml_sim import _wait

    from academic_core.ui import qml_nav
    from academic_core.ui.qml_physics import PhysicsBridge

    desk = PhysicsBridge(qml_nav.Nav(core=None))
    desk.detect("Un ciclista recorre 45 km en 1 hora y 30 minutos. ¿Cuál es su velocidad media en km/h?")
    desk.accept()
    _wait(desk)
    first = desk.view["kpis"][0]
    assert first["value"] == "30 km/h" and first["note"].endswith("m/s")
    desk.choose("despeje_de_formulas")                      # otra cuenta: la unidad pedida era de aquella
    _wait(desk)
    assert all(not k["note"] for k in desk.view["kpis"])
    desk.leave()
