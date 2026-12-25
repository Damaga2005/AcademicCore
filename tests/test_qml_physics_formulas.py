# SPDX-License-Identifier: MIT
"""La calculadora por temas en la pantalla de Física: del enunciado a las casillas, con las que faltan en blanco."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6.QtQuickWidgets")

from academic_core.application.physics_terms import BY_TOPIC
from academic_core.ui.qml_physics import PhysicsBridge


@pytest.fixture
def desk(qtbot):
    from academic_core.ui.qml_nav import Nav

    return PhysicsBridge(Nav(core=None))


def _fields(desk):
    return {f["path"]: f for g in desk.ask["groups"] for f in g["fields"]}


def test_a_statement_fills_what_it_says_and_leaves_the_rest_blank(desk, qtbot):
    desk.detect("Un coche que va a 90 km/h frena con una aceleración de 5 m/s². ¿Qué distancia recorre hasta pararse?")
    assert not desk.guess["missing"] and not desk.guess["spare"]
    desk.accept()
    assert desk.ask["op"] == BY_TOPIC and desk.ask["blanks"] and desk.ask["case"] == "mrua"
    f = _fields(desk)
    assert (f["espacio_m"]["value"], f["tiempo_s"]["value"]) == ("", "")
    assert (f["velocidad_inicial_m_s"]["note"], f["velocidad_final_m_s"]["note"]) == ("del enunciado", "se supone")
    qtbot.waitUntil(lambda: desk.view["ready"] and not desk.view["working"], timeout=20000)
    assert desk.view["kpis"][0]["value"].startswith("62,5")


def test_other_operations_do_not_offer_blanks(desk):
    assert not desk.ask["blanks"]
