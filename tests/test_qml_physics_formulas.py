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


@pytest.mark.parametrize("texto, dichos, supuestos", [
    ("Un rayo de luz incide con un ángulo de 50º sobre una cara de un prisma de vidrio de índice 1,66 y ángulo 60º. Calcula el ángulo con que sale por la otra cara.",
     ("angulo_prisma_deg", "angulo_entrada_deg", "indice_prisma"), ("indice_exterior",)),
    ("Una onda transversal de amplitud 4 cm y longitud de onda 0,8 m avanza hacia la izquierda con velocidad de 4 m/s. En t = 0 s el origen tiene elongación nula y velocidad negativa. Calcula la fase inicial.",
     ("sentido", "amplitud_m", "x0_m", "t0_s", "elongacion_0_m", "se_mueve"), ()),
    ("Dos cargas de 3 nC y −2 nC están en los puntos (0, 0) m y (4, 0) m. Calcula el campo eléctrico en el punto (4, 3) m.", ("cargas.0.q", "cargas.1.pos", "punto"), ())])
def test_what_the_statement_says_is_not_shown_as_assumed(desk, texto, dichos, supuestos):
    """«60º», «hacia la izquierda» y las cargas de una lista salían como «se supone»."""
    desk.detect(texto)
    desk.accept()
    f = _fields(desk)
    assert {k: f[k]["note"] for k in (*dichos, *supuestos)} == dict.fromkeys(dichos, "del enunciado") | dict.fromkeys(supuestos, "se supone")
