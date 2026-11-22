# SPDX-License-Identifier: MIT
"""Shared body components of the visual-shell spec (§6.4, §7.1-7.8), phase 3.

Offscreen geometry under the app QSS; no real window manager or physical DPI.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QPushButton, QVBoxLayout, QWidget


@pytest.fixture(autouse=True)
def _theme(qapp):
    from academic_core.ui.theme import apply_theme
    apply_theme(QApplication.instance(), "light")


def _shown(qtbot, w: QWidget, width: int = 900, height: int = 300) -> QWidget:
    qtbot.addWidget(w)
    w.resize(width, height)
    w.show()
    qtbot.waitExposed(w)
    return w


# -- IconButton (§7.2) -----------------------------------------------------------------------
@pytest.mark.parametrize("name", ["", "   "])
def test_icon_button_without_a_name_raises(name):
    from academic_core.ui.workspace import IconButton
    with pytest.raises(ValueError):
        IconButton(name)


def test_icon_button_names_itself_and_needs_an_icon(qtbot):
    from academic_core.ui.workspace import IconButton
    with pytest.raises(ValueError):
        IconButton("Eliminar")
    b = IconButton("Eliminar", "trash-2")
    qtbot.addWidget(b)
    assert b.accessibleName() == b.toolTip() == "Eliminar"
    assert not b.icon().isNull() and (b.width(), b.height()) == (28, 28)


# -- PageHeader (§6.4) -----------------------------------------------------------------------
def test_set_primary_twice_replaces_the_first(qtbot):
    from academic_core.ui.workspace import PageHeader
    h = _shown(qtbot, PageHeader("Circuitos"))
    first, second = QPushButton("Simular"), QPushButton("Calcular")
    h.set_primary(first)
    h.set_primary(second)
    assert h.primary is second and first.parent() is None
    primaries = [b for b in h.findChildren(QPushButton) if b.property("class") == "primary"]
    assert primaries == [second] and second.isVisible()


def test_overflow_collects_the_secondaries_that_do_not_fit_at_900(qtbot):
    from academic_core.ui.workspace import PageHeader
    h = PageHeader("Laboratorio de circuitos")
    h.set_primary(QPushButton("Ejecutar simulación"))
    names = [f"Acción secundaria {i}" for i in range(1, 9)]
    for n in names:
        h.add_secondary(QPushButton(n))
    _shown(qtbot, h, 900)
    hidden = h.hidden_secondaries()
    assert hidden, "eight long secondaries cannot fit in 900 px"
    assert hidden == h.secondaries[len(h.secondaries) - len(hidden):]  # the last ones go first
    assert [a.text() for a in h.overflow_menu.actions()] == [b.text() for b in hidden]
    assert h.overflow_button.isVisible() and h.primary.isVisible()
    shown = [b for b in h.secondaries if b.isVisible()] + [h.overflow_button, h.primary]
    right = max(b.mapTo(h, b.rect().topRight()).x() for b in shown)
    assert right <= h.width() - 12
    assert h.title.text() and h.title.width() >= 0


def test_overflow_is_empty_and_hidden_when_everything_fits(qtbot):
    from academic_core.ui.workspace import PageHeader
    h = PageHeader("Plan")
    h.add_secondary(QPushButton("Importar"))
    _shown(qtbot, h, 1200)
    assert not h.hidden_secondaries() and not h.overflow_button.isVisible()


def test_crumbs_and_status(qtbot):
    from academic_core.ui.state import UiState
    from academic_core.ui.theme import apply_status_style
    from academic_core.ui.workspace import PageHeader
    from PySide6.QtWidgets import QLabel
    h = PageHeader("Laboratorio")
    hits = []
    h.crumb_clicked.connect(hits.append)
    h.set_crumbs([("Ingeniería", "engineering/circuits"), ("Laboratorio", None)])
    pill = QLabel("IDLE")
    apply_status_style(pill, UiState.IDLE)
    h.set_status(pill)
    _shown(qtbot, h, 900)
    assert h.crumb_texts == ["Ingeniería", "Laboratorio"]
    [link] = [b for b in h.findChildren(QPushButton) if b.property("role") == "page-crumb"]
    link.click()
    assert hits == ["engineering/circuits"]
    assert h.status_caption.isVisible() and pill.isVisible() and pill.height() == 24


def test_long_title_is_elided_with_the_full_text_in_the_tooltip(qtbot):
    from academic_core.ui.workspace import PageHeader
    text = "Un título de página tan largo que de ninguna manera cabe en trescientos píxeles"
    h = PageHeader(text)
    h.set_primary(QPushButton("Guardar"))
    _shown(qtbot, h, 300)
    assert h.title.text() != text and h.title.toolTip() == text


# -- Panel (§7.1) ----------------------------------------------------------------------------
def test_collapsible_panel_folds_to_its_32_px_header(qtbot):
    from academic_core.ui.workspace import Panel
    host = QWidget()
    lay = QVBoxLayout(host)
    p = Panel("Resultados", collapsible=True)
    content = p.add(QPushButton("contenido"))
    lay.addWidget(p)
    lay.addStretch(1)
    _shown(qtbot, host, 400, 400)
    assert p.header.height() == 32
    p.collapse_button.click()
    qtbot.wait(10)
    assert p.collapsed and not content.isVisible()
    assert p.height() == 32 + 2  # header plus the 1 px frame top and bottom
    p.collapse_button.click()
    assert not p.collapsed and content.isVisible() and content.parent() is p


def test_collapsed_state_is_kept_per_page_and_title(qtbot, tmp_path):
    from academic_core.ui.workspace import Panel
    fmt = QSettings.defaultFormat()
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    try:
        a = Panel("Netlist", collapsible=True, page="circuits")
        qtbot.addWidget(a)
        a.set_collapsed(True)
        b = Panel("Netlist", collapsible=True, page="circuits")
        qtbot.addWidget(b)
        assert b.collapsed
    finally:
        QSettings.setDefaultFormat(fmt)


def test_maximize_hides_the_other_panels_and_restore_brings_them_back(qtbot):
    from academic_core.ui.workspace import Panel
    page = QWidget()
    page.setProperty("density", "compact")
    lay = QVBoxLayout(page)
    big = Panel("Circuito", maximizable=True)
    others = [Panel("Componentes"), Panel("Resultados")]
    for p in (big, *others):
        lay.addWidget(p)
    _shown(qtbot, page, 600, 600)
    big.max_button.click()
    assert not any(p.isVisible() for p in others) and big.isVisible()
    assert big.max_button.icon().isNull() is False and big.max_button.toolTip() == "Restaurar paneles"
    big.max_button.click()
    assert all(p.isVisible() for p in others)


def test_untitled_panel_shows_no_header_band(qtbot):
    from academic_core.ui.workspace import Panel
    p = _shown(qtbot, Panel(), 300, 200)
    assert not p.header.isVisible()


def test_standard_density_widens_the_body_padding(qtbot):
    from academic_core.ui.workspace import Panel
    page = QWidget()
    page.setProperty("density", "standard")
    lay = QVBoxLayout(page)
    p = Panel("Ajustes")
    lay.addWidget(p)
    _shown(qtbot, page, 400, 300)
    assert p.body.contentsMargins().left() == 16 and p.body.spacing() == 12


# -- KeyValueGrid, EmptyState, Tabs (§7.3, §7.5, §7.8) ---------------------------------------
def test_key_value_value_is_coloured_only_by_a_real_ui_state(qtbot):
    from academic_core.ui.state import UiState
    from academic_core.ui.workspace import KeyValueGrid
    from PySide6.QtWidgets import QLabel
    kv = KeyValueGrid()
    qtbot.addWidget(kv)
    kv.set_rows([("KCL", "1e-12", UiState.SUCCESS), ("KVL", "2e-12")])
    values = [w for w in kv.findChildren(QLabel) if w.property("role") == "value"]
    assert [v.property("state") for v in values] == ["SUCCESS", None]
    with pytest.raises(TypeError):
        kv.set_rows([("KCL", "1e-12", "SUCCESS")])


def test_empty_key_value_block_hides_itself(qtbot):
    from academic_core.ui.workspace import KeyValueGrid
    host = QWidget()
    lay = QVBoxLayout(host)
    kv = KeyValueGrid()
    lay.addWidget(kv)
    _shown(qtbot, host, 300, 200)
    kv.set_rows([])
    assert not kv.isVisible()
    kv.set_rows([("a", "1")])
    assert kv.isVisible()


def test_empty_state_button_yields_to_the_page_primary(qtbot):
    from academic_core.ui.workspace import EmptyState, PageHeader
    page = QWidget()
    page.setProperty("density", "compact")
    lay = QVBoxLayout(page)
    header = PageHeader("Sesiones")
    empty = EmptyState("Aún no hay bancos", "Importa un banco.")
    lay.addWidget(header)
    lay.addWidget(empty)
    empty.set_action("Importar banco…", lambda: None)
    _shown(qtbot, page, 900, 500)
    assert empty.action.property("class") == "primary"  # the page has no primary yet
    primary = QPushButton("Empezar")
    header.set_primary(primary)
    empty.set_action("Importar banco…", lambda: None)
    assert empty.action.property("class") == ""
    primary.setEnabled(False)
    empty.set_action("Importar banco…", lambda: None)
    assert empty.action.property("class") == "primary"


def test_content_tabs_carry_the_role(qtbot):
    from academic_core.ui.workspace import Tabs
    t = Tabs()
    qtbot.addWidget(t)
    t.addTab(QWidget(), "Esquema")
    assert t.tabBar().property("role") == "content-tabs" and t.documentMode()


def test_elided_label_keeps_the_text_and_tooltips_it_when_cut(qtbot):
    from academic_core.ui.workspace import ElidedLabel
    long_text = "Lazo estable con margen de fase de 45° y margen de ganancia de 12 dB " * 3
    lbl = ElidedLabel(long_text)
    qtbot.addWidget(lbl)
    assert lbl.minimumSizeHint().width() == ElidedLabel.MIN_PX  # never widens its page
    lbl.resize(200, 24)
    lbl.show()
    assert lbl.text() == long_text and lbl.toolTip() == long_text  # cut: full text on hover
    lbl.setText("corto")
    assert lbl.toolTip() == ""  # fits: no tooltip
    h = lbl.sizeHint().height()
    lbl.setText(long_text)
    assert lbl.sizeHint().height() == h  # one line: the height does not grow with the text
