# SPDX-License-Identifier: MIT
"""One visible primary per page and the §8.3 PageHeader actions (spec §6.4, D16).

Phase 5a covers the three circuit routes below; the other routes join this list in
phases 5b-5d (they still show more than one primary today, see the spec's registry).
Offscreen render at 1440×900 under the app QSS.
"""

from __future__ import annotations

import os

import pytest

PHASE_5A = {
    "engineering/lab": ("Añadir y ejecutar",
                        ["Nueva sesión", "Cargar…", "Guardar…", "Repetir el último"], [], "LISTO"),
    "engineering/analysis": ("Ejecutar", ["Encolar"], ["Cancelar", "Reanudar", "Arreglar"], "LISTO"),
    "engineering/digital-logic": ("Capturar", ["Verificar repetición", "Repetir traza"],
                                  ["Guardar traza…", "Cargar traza…"], "EN ESPERA"),
    # phase 5b
    "engineering/circuits": ("Calcular…",
                             ["Nuevo circuito", "Añadir componente", "Análisis", "Dispositivos",
                              "Importar"],
                             ["Ejercicios…", "Estado de los motores", "Módulos de circuitos…"],
                             "EN ESPERA"),
    "engineering/aerospace": ("Calcular órbita", ["Repetir"], [], "EN ESPERA"),
}


@pytest.fixture(scope="module")
def win(qapp, tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    w.resize(1440, 900)
    w.show()
    qapp.processEvents()
    yield w
    w.close()


def _visible_primaries(win, page):
    from PySide6.QtWidgets import QPushButton
    found = [b for b in page.findChildren(QPushButton) if b.property("class") == "primary" and b.isVisible()]
    if win.page_header.isVisible():
        found += [b for b in win.page_header.findChildren(QPushButton)
                  if b.property("class") == "primary" and b.isVisible()]
    return found


@pytest.mark.parametrize("route_id", sorted(PHASE_5A))
def test_one_visible_primary_and_the_spec_actions(win, qapp, route_id):
    from academic_core.ui import routes
    primary, secondaries, overflow, pill = PHASE_5A[route_id]
    win.navigate_to(route_id)
    qapp.processEvents()
    page = win._pages[routes.resolve(route_id).target]
    hdr = page.page_header
    assert not win.page_header.isVisible()  # the page's own header replaces the shell one
    assert [b.text().replace("&", "") for b in _visible_primaries(win, page)] == [primary]
    assert hdr.primary.text().replace("&", "") == primary
    assert [b.text().replace("&", "") for b in hdr.secondaries] == secondaries
    assert hdr.hidden_secondaries() == []  # all fit at 1440
    hdr._sync_overflow()
    assert [a.text() for a in hdr.overflow_menu.actions()] == overflow
    assert hdr.status.text() == pill and hdr.status.isVisible()
    assert hdr.crumb_texts[-1] == routes.resolve(route_id).label
    assert hdr.height() <= 80
    for b in [hdr.primary, *hdr.secondaries]:  # 32 high in a 32 row: never clipped
        assert b.height() == 32, b.text()
    pill = hdr.status.geometry()
    assert pill.top() >= 0 and pill.bottom() < hdr.status.parentWidget().height()


def test_overflow_actions_follow_the_queue_enabling(win, qapp):
    win.navigate_to("engineering/analysis")
    qapp.processEvents()
    cola = win.simulation_panel.cola
    hdr = win.simulation_panel.page_header
    hdr._sync_overflow()
    acts = {a.text(): a for a in hdr.overflow_menu.actions()}
    assert acts["Cancelar"].isEnabled() == cola.btn_cancelar.isEnabled()
    cola.btn_arreglar.setEnabled(True)
    hdr._sync_overflow()
    assert acts["Arreglar"].isEnabled()
    cola.btn_arreglar.setEnabled(False)
    hdr._sync_overflow()
    assert not acts["Arreglar"].isEnabled()


def test_lab_empty_state_action_is_secondary_next_to_the_header_primary(win, qapp):
    from academic_core.ui.workspace import EmptyState
    win.navigate_to("engineering/analysis")
    qapp.processEvents()
    states = [e for e in win.simulation_panel.findChildren(EmptyState) if e.isVisible() and e.action.isVisible()]
    assert states, "the analysis page shows its «Ejecutar análisis» empty state before a run"
    assert all(e.action.property("class") != "primary" for e in states)


def test_digital_logic_circuit_selector_lives_in_configuration(win):
    from academic_core.ui.workspace import Panel, Tabs
    lp = win.logic_analyzer_panel
    panel = lp.demo.parent()
    assert isinstance(panel, Panel) and panel.title_label.text() == "Configuración"
    assert lp.context_label.parent() is panel
    assert isinstance(lp.tabs, Tabs)
    assert [lp.tabs.tabText(i) for i in range(lp.tabs.count())] == ["Captura", "Editor de circuito"]
