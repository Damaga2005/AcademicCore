# SPDX-License-Identifier: MIT
"""CI-16 E10 en la interfaz: «Cancelar» y el plazo en Análisis (`SimulationPanel`) y Laboratorio.

El cálculo se sustituye por un bucle de Python sin fin (`_execute`), para no depender de cuánto tarde
un motor en esta máquina; el mecanismo que lo detiene es el real (`ServiceWorker.limita` →
`application/plazo.py`). El plazo de 60 s se baja a 0,3 s parcheando `MAX_OPERACION_S`.

«Cancelar» va en una fila del cuerpo de la página que solo se ve mientras ejecuta, no en la
cabecera: las acciones de la cabecera las fija §8.3 y las comprueba `test_single_primary.py`.

Qué **no** cubre: la página «Circuitos» (va en `test_circuits_ci16_plazo_circuitos.py`) y la cola
de simulación de CI-6, que tiene su propio plazo cooperativo.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.application import AcademicApp
from academic_core.application import plazo as P
from academic_core.config import Settings


def _sin_fin(*_a, **_k):
    while True:
        try:
            while True:
                sum(range(1000))
        except Exception:  # noqa: BLE001, S112 — como un motor que se traga los fallos y sigue
            continue


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    dialogos = []
    from academic_core.ui import dialogs as ui_dialogs
    monkeypatch.setattr(ui_dialogs, "show_message",
                        lambda parent, level, title, body: dialogos.append((level, body)))
    core._dialogos = dialogos
    return core


def _simulacion(qtbot, app, monkeypatch):
    from academic_core.ui.simulation import SimulationPanel
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    monkeypatch.setattr(panel, "_execute", _sin_fin)
    return panel, panel.btn_run.click


def _laboratorio(qtbot, app, monkeypatch):
    from academic_core.ui.virtual_lab import VirtualLabPanel
    panel = VirtualLabPanel(app)
    qtbot.addWidget(panel)
    monkeypatch.setattr(panel, "_execute", _sin_fin)
    panel.btn_new.click()
    return panel, panel.btn_run.click


PAGINAS = {"analisis": _simulacion, "laboratorio": _laboratorio}


@pytest.mark.parametrize("pagina", sorted(PAGINAS))
def test_cancelar_detiene_y_deja_la_pagina_lista(qtbot, app, monkeypatch, pagina):
    panel, ejecuta = PAGINAS[pagina](qtbot, app, monkeypatch)
    assert not panel.btn_cancelar.isEnabled()
    ejecuta()
    qtbot.waitUntil(lambda: panel.state.value == "RUNNING", timeout=5000)
    assert panel.btn_cancelar.isEnabled() and not panel.btn_run.isEnabled()
    assert panel.fila_cancelar.isVisibleTo(panel)
    panel.btn_cancelar.click()
    qtbot.waitUntil(lambda: panel.state.value != "RUNNING", timeout=5000)
    assert panel.status.text() == "CANCELADO", panel.status.text()
    assert panel.btn_run.isEnabled() and not panel.btn_cancelar.isEnabled()
    assert not panel.fila_cancelar.isVisibleTo(panel)
    assert any("cancelada" in body for _l, body in app._dialogos)


@pytest.mark.parametrize("pagina", sorted(PAGINAS))
def test_el_plazo_detiene_solo(qtbot, app, monkeypatch, pagina):
    monkeypatch.setattr(P, "MAX_OPERACION_S", 0.3)
    panel, ejecuta = PAGINAS[pagina](qtbot, app, monkeypatch)
    ejecuta()
    qtbot.waitUntil(lambda: panel.state.value != "RUNNING", timeout=10000)
    assert panel.status.text() == "TIEMPO AGOTADO", panel.status.text()
    assert any("0.3 s" in body for _l, body in app._dialogos), app._dialogos
    assert panel.btn_run.isEnabled()


def test_el_boton_cancelar_tiene_nombre_accesible(qtbot, app, monkeypatch):
    for fabrica in PAGINAS.values():
        panel, _ = fabrica(qtbot, app, monkeypatch)
        assert panel.btn_cancelar.text() == "Cancelar" and panel.btn_cancelar.toolTip()
        # fuera de la cabecera (§8.3): no es una acción secundaria de la página
        assert panel.btn_cancelar not in panel.page_header.secondaries
        assert not panel.fila_cancelar.isVisibleTo(panel)
