# SPDX-License-Identifier: MIT
"""Every action Circuitos had before phase 5b is still reachable (spec §8.3, invariant 6).

The 70 texts are the visible buttons of the page at 1440×900 before the regrouping (71
buttons: «Nuevo proyecto» appeared twice). Reachable = a visible button with that text or
accessible name, or an action with that text in a menu of a visible button (the page
header's «…» included). A mirrored entry must point at the button that does the work.
"""

from __future__ import annotations

import os

import pytest

ACTIONS = (
    "Agrupar", "Añadir componente", "Barrido…", "Biblioteca…", "Bloques de serie…", "Calcular…",
    "Carta de Smith…", "Compartir", "Compensación…", "Componentes", "Componentes…",
    "Conmutación BJT…", "Conmutación…", "Control", "Copiar", "Cortar", "Curva I-V…",
    "Célula solar…", "Desagrupar", "Deshacer", "Dispositivos y analógico…", "Duplicar",
    "Ejercicios…", "Eliminar", "Entrar", "Esquema", "Estabilidad…", "Estado de los motores",
    "Etapa…", "Explicar…", "Exportar esquema…", "Filtros…", "Fotodetector…", "Guardar versión",
    "H(jω)…", "H(s)…", "Heterounión…", "Hipótesis…", "Importar .lib…", "Importar Falstad…",
    "Importar KiCad…", "Importar LTspice…", "Importar SPICE…", "Importar componentes…",
    "Incertidumbre (GUM)…", "LED…", "Laplace…", "Láser…", "Netlist", "Nuevo circuito",
    "Nuevo componente…", "Nuevo proyecto", "Osciladores…", "Parámetros S…", "Parámetros…",
    "Pegar", "Pegar en sitio", "Punto Q…", "Punto de trabajo…", "Realimentación…",
    "Regla de Mason…", "Rehacer", "Ruido del circuito…", "Salidas…", "Salir",
    "Thévenin/Norton…", "Traer", "Transformar", "Trazador de curvas…", "Versiones…",
)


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
    w.navigate_to("engineering/circuits")
    qapp.processEvents()
    yield w
    w.close()


def _reachable(page):
    """text -> the widget or action that offers it, plus the button it clicks (if mirrored)."""
    from PySide6.QtWidgets import QAbstractButton
    found: dict[str, list] = {}
    for b in page.findChildren(QAbstractButton):
        if not b.isVisible():
            continue
        for text in {b.text().replace("&", ""), b.accessibleName()} - {""}:
            found.setdefault(text, []).append(b.property("button") or b)
        menu = b.menu()
        if menu is not None:
            menu.aboutToShow.emit()  # menus that build their entries lazily (the «…»)
            for act in menu.actions():
                if act.text():
                    found.setdefault(act.text(), []).append(act.property("button") or act)
    return found


def _available_width(page):
    """The scroll area's viewport: the tab widget itself grows with an over-wide page."""
    from PySide6.QtWidgets import QScrollArea
    w = page.parentWidget()
    while not isinstance(w, QScrollArea):
        w = w.parentWidget()
    return w.viewport().width()


@pytest.mark.parametrize("route_id", ["engineering/circuits", "engineering/aerospace"])
@pytest.mark.parametrize("view", ["Esquema", "Componentes", "Netlist", "Transformar", "Control"])
def test_no_horizontal_scroll_at_1440(win, qapp, route_id, view):
    # D15: the page minimum fits the window, with each of the five views shown (Transformar
    # and Control joined on 2026-11-22, once ControlPage's top row was split in two).
    from academic_core.ui import routes
    win.navigate_to(route_id)
    p = win.engineering_panel
    {"Esquema": p.btn_view_schematic, "Componentes": p.btn_view_components,
     "Netlist": p.btn_view_netlist, "Transformar": p.btn_view_transform,
     "Control": p.btn_view_control}[view].click()
    for _ in range(6):  # chained LayoutRequests: one pass can leave the minimum one view behind
        qapp.processEvents()
    page = win._pages[routes.resolve(route_id).target]
    assert page.minimumSizeHint().width() <= _available_width(page), (route_id, view)
    p.btn_view_schematic.click()
    win.navigate_to("engineering/circuits")
    qapp.processEvents()


def test_the_70_actions_are_reachable(win):
    assert len(ACTIONS) == len(set(ACTIONS)) == 70
    found = _reachable(win.engineering_panel)
    missing = [t for t in ACTIONS if t not in found]
    assert missing == []


def test_mirrored_entries_click_the_button_that_does_the_work(win):
    from PySide6.QtWidgets import QPushButton
    found = _reachable(win.engineering_panel)
    for text in ACTIONS:
        targets = [t for t in found[text] if isinstance(t, QPushButton)]
        assert targets, text
        assert any(t.text().replace("&", "") == text for t in targets), text


def test_menu_entries_follow_the_enabling_of_their_button(win):
    p = win.engineering_panel
    act = next(a for a in p.menu_analisis.menu().actions() if a.text() == "Laplace…")
    assert act.isEnabled() == p.btn_laplace.isEnabled() is False  # no circuit chosen yet
    p.btn_laplace.setEnabled(True)
    assert act.isEnabled()
    p.btn_laplace.setEnabled(False)
    assert not act.isEnabled()
    assert act.toolTip() == p.btn_laplace.toolTip()


def test_circuits_page_has_no_toolbar_rows_and_fits(win):
    from PySide6.QtWidgets import QPushButton
    p = win.engineering_panel
    hdr = p.page_header
    assert hdr.primary is p.btn_calc and hdr.primary.isVisible()
    assert [b.text() for b in hdr.secondaries] == [
        "Nuevo circuito", "Añadir componente", "Análisis", "Dispositivos", "Importar"]
    hdr._sync_overflow()
    assert [a.text() for a in hdr.overflow_menu.actions()] == [
        "Ejercicios…", "Estado de los motores", "Tutorial", "Módulos de circuitos…"]
    assert p.minimumSizeHint().width() <= _available_width(p)
    primaries = [b for b in p.findChildren(QPushButton) if b.isVisible() and b.property("class") == "primary"]
    assert primaries == [p.btn_calc]


def test_every_control_tab_fits_at_1440(win, qapp):
    # D15 inside the Control view: each of its 7 tabs, not only the first, fits the window.
    win.navigate_to("engineering/circuits")
    p = win.engineering_panel
    p.btn_view_control.click()
    page = win._pages["circuits"]
    from academic_core.ui.control import ControlPage
    control = p.findChild(ControlPage)
    assert control is not None and control.tabs.count() == 7
    over = []
    for i in range(control.tabs.count()):
        control.tabs.setCurrentIndex(i)
        for _ in range(6):
            qapp.processEvents()
        need = page.minimumSizeHint().width()
        if need > _available_width(page):
            over.append((control.tabs.tabText(i), need))
    control.tabs.setCurrentIndex(0)
    p.btn_view_schematic.click()
    assert over == []
