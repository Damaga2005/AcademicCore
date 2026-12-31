# SPDX-License-Identifier: MIT
"""One visible primary per page and the §8.3 PageHeader actions (spec §6.4, D16).

Phases 5a-5c: the circuit routes in ``PHASE_5A``; phase 5d: Asignaturas, Practicar and the
rule itself on all 20 routes (``test_at_most_one_enabled_primary_on_every_route``).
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
                             ["Ejercicios…", "Estado de los motores", "Tutorial", "Módulos de circuitos…"],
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
    assert [lp.tabs.tabText(i) for i in range(lp.tabs.count())] == ["Captura", "Editor de circuito", "Tabla de verdad", "Álgebra", "Karnaugh y síntesis", "Comprobación", "Paso a paso", "Calculadoras", "Secuencial", "Importar / Exportar", "Desde imagen", "Ejercicios y proyectos", "Avanzado (DL-14…22)", "Placa DE2"]


def test_digital_logic_synthesis_opens_in_the_circuit_editor(win, qapp):
    """DL-2: «Abrir en el editor» lleva la red sintetizada a la pestaña del editor."""
    lp = win.logic_analyzer_panel
    k = lp.karnaugh
    k.entrada.setText("A'B + AB'")
    k.objetivo.setCurrentIndex(k.objetivo.findData("nand"))
    k.btn_sint.click()
    qapp.processEvents()
    k.btn_editor.click()
    qapp.processEvents()
    assert lp.tabs.currentWidget() is lp.editor
    kinds = {e["type"] for e in lp.editor.canvas.design.elements.values()}
    assert kinds == {"INPUT", "NAND"}
    lp.tabs.setCurrentIndex(0)


# -- phase 5d: Asignaturas, Practicar, Ajustes; the rule on all 21 routes -----------------------

PHASE_5D = {  # route: (primary or None, secondaries, «…» entries, pill or None)
    "learn/subject/summary": ("Crear asignatura…", [], [], None),  # D-11: nothing to add from a summary
    "learn/subject/activities": ("Crear asignatura…", ["Nuevo", "Registrar nota"], [], None),
    "learn/subject/grades": ("Crear asignatura…", ["Nuevo", "Registrar nota"], [], None),
    "learn/subject/planning": ("Crear asignatura…", ["Nuevo", "Registrar nota"], [], None),
    "learn/mastery": (None, ["Recalcular desde la evidencia"], [], None),
    "learn/library": ("Importar archivo…", ["Reindexar"],
                      ["Importar carpeta…", "Leer PDF escaneados", "Generar documento", "Exportar MD", "Exportar HTML", "Exportar Word",
                       "Exportar PDF"], None),
    "learn/documents": ("Guardar (nueva versión)", ["Nuevo…", "Abrir"],
                        ["Validar", "Vincular…", "Ciclo de vida…", "Exportar MD", "Exportar HTML"], None),
    "practice/exercises": ("Resolver", ["Explicar", "Paso a paso"], [], "LISTO"),
    "practice/sessions": ("Empezar intento", ["Entregar intento", "Importar banco…", "Cargar ejemplo"],
                          [], "LISTO"),
    "practice/plan": ("Crear plan", ["Practicar estas"], [], None),
}


def _header_of(win, route_id):
    from academic_core.ui import routes
    route = routes.resolve(route_id)
    page = win._pages[route.target]
    own = getattr(page, "page_header", None)
    if own is not None:
        return page, own
    return page, (win.subject_header if route.needs_subject else win.page_header)


@pytest.mark.parametrize("route_id", sorted(PHASE_5D))
def test_phase_5d_page_headers(win, qapp, route_id):
    from academic_core.ui import routes
    primary, secondaries, overflow, pill = PHASE_5D[route_id]
    win.navigate_to(route_id)
    for _ in range(4):
        qapp.processEvents()
    page, hdr = _header_of(win, route_id)
    assert hdr.isVisible() and (hdr is win.page_header or not win.page_header.isVisible())
    assert (hdr.primary.text().replace("&", "") if hdr.primary else None) == primary
    shown = [b.text().replace("&", "") for b in hdr.secondaries if b.isVisible()]
    assert shown == secondaries
    hdr._sync_overflow()
    assert [a.text() for a in hdr.overflow_menu.actions()] == overflow
    assert (hdr.status.text() if hdr.status is not None else None) == pill
    assert hdr.crumb_texts[-1] == routes.resolve(route_id).label


def _routes():
    from academic_core.ui import routes
    return [r.id for r in routes.ROUTES]


@pytest.mark.parametrize("route_id", _routes())
def test_at_most_one_enabled_primary_on_every_route(win, qapp, route_id):
    # D16 on the 21 routes: never two visible, enabled primaries at once, wherever they sit
    # (page, its header, the shell or subject header, the «Árbol académico» panel).
    from PySide6.QtWidgets import QPushButton
    win.navigate_to(route_id)
    for _ in range(4):
        qapp.processEvents()
    live = [b.text() for b in win.findChildren(QPushButton)
            if b.property("class") == "primary" and b.isVisible() and b.isEnabled()]
    assert len(live) <= 1, (route_id, live)


def test_sessions_empty_state_is_primary_only_while_start_is_disabled(win, qapp):
    win.navigate_to("practice/sessions")
    qapp.processEvents()
    p = win.sessions_panel if hasattr(win, "sessions_panel") else win._pages["sessions"]
    action = p.empty.action
    p.btn_start.setEnabled(False)
    assert action.property("class") == "primary"
    p.btn_start.setEnabled(True)  # the header's primary is live: the empty state steps down
    assert action.property("class") == ""
    p.btn_start.setEnabled(False)
    assert action.property("class") == "primary"


def test_settings_diagnostics_opens_the_session_log(win, qapp):
    win.navigate_to("settings")
    qapp.processEvents()
    assert win.btn_session_info.isVisible()
    win.btn_session_info.click()
    assert win.session_dock.isVisible()
    win.session_dock.hide()


def test_tree_panel_icons_click_the_original_buttons(win, qapp):
    win.navigate_to("learn/subject/grades")
    qapp.processEvents()
    assert win.tree_panel.accessibleName() == "Árbol académico"
    assert win.icon_add.isVisible() and win.icon_del.isVisible()
    assert win.btn_add.isHidden() and win.btn_del.isHidden()
    assert win.icon_add.accessibleName() == "Añadir nivel…"
    assert win.icon_del.isEnabled() == win.btn_del.isEnabled()


@pytest.mark.parametrize("route_id, field", [
    ("engineering/digital-logic", "start"), ("engineering/digital-logic", "trigger_channel"),
    ("engineering/aerospace", "altitude_km"), ("engineering/aerospace", "apogee_km")])
def test_labels_sit_above_their_fields(win, qapp, route_id, field):
    # D8 / §7.9: the caption (the field's buddy) is above the field, left-aligned with it.
    from PySide6.QtWidgets import QLabel
    from academic_core.ui import routes
    win.navigate_to(route_id)
    qapp.processEvents()
    page = win._pages[routes.resolve(route_id).target]
    w = getattr(page, field)
    caption = next(lbl for lbl in page.findChildren(QLabel) if lbl.buddy() is w)
    c = caption.mapTo(page, caption.rect().bottomLeft())
    f = w.mapTo(page, w.rect().topLeft())
    assert c.y() <= f.y() and c.x() == f.x(), (caption.text(), c, f)


def test_home_has_no_page_header(win, qapp):
    # spec §8.1: Inicio keeps its editorial composition; its only primary is its own.
    win.navigate_to("home")
    qapp.processEvents()
    assert not win.page_header.isVisible() and not win.subject_header.isVisible()
    win.navigate_to("settings")
    qapp.processEvents()
    assert win.page_header.isVisible() and win.page_header.crumb_texts[-1] == "Ajustes"
    win.navigate_to("home")
    qapp.processEvents()
    assert not win.page_header.isVisible()
