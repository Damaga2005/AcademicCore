# SPDX-License-Identifier: MIT
"""Phase 5c of the visual shell: Señales, Matemáticas and Física (spec §7.4, §8.1, §8.3).

D10 (no horizontal scroll), D11 (Signals on tokens, no local styles), D17 (no emoji in
buttons) and the pages' own ``PageHeader``. Offscreen render at 1440×900 under the app QSS:
font metrics differ per platform, so the widths here are evidence for this renderer only.
"""

from __future__ import annotations

import os
import unicodedata
import weakref

import pytest

#: Symbols that are fine in labels (arrows and maths); anything else of category So is
#: treated as an emoji/pictograph in a button.
_ALLOWED_SYMBOLS = set("→←↑↓≤≥≈≠∞∑∫√∂∆∇±×÷·°′″∠∈∉⊂⊃∪∩−∓⋅∗∝∀∃⇒⇔")


def _pictographs(text: str) -> str:
    return "".join(c for c in text if unicodedata.category(c) == "So" and c not in _ALLOWED_SYMBOLS)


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


def _page(win, qapp, route_id):
    from academic_core.ui import routes
    win.navigate_to(route_id)
    qapp.processEvents()
    wrapper = win._pages[routes.resolve(route_id).target]
    return wrapper, wrapper.pagina


def _settle(qapp, rounds: int = 6) -> None:
    """Let chained LayoutRequest events run: one ``processEvents`` leaves the minimum size of
    a page one step behind (it reported the previously shown topic)."""
    for _ in range(rounds):
        qapp.processEvents()


def _min_width(wrapper, qapp) -> int:
    _settle(qapp)
    return wrapper.minimumSizeHint().width()


def _viewport_width(widget):
    from PySide6.QtWidgets import QScrollArea
    w = widget.parentWidget()
    while not isinstance(w, QScrollArea):
        w = w.parentWidget()
    return w.viewport().width()


def _visible_enabled_primaries(page):
    from PySide6.QtWidgets import QPushButton
    return [b for b in page.findChildren(QPushButton)
            if b.property("class") == "primary" and b.isVisible() and b.isEnabled()]


# -- Física -----------------------------------------------------------------------------------

def test_physics_page_header(win, qapp):
    wrapper, p = _page(win, qapp, "learn/physics")
    hdr = p.page_header
    assert wrapper.page_header is hdr  # the deferred page exposes the built page's header
    assert not win.page_header.isVisible()
    assert hdr.primary is p.btn_calcular and p.btn_calcular.text() == "Calcular"
    assert "Ctrl+Intro" in p.btn_calcular.toolTip()
    assert [b.text() for b in hdr.secondaries] == ["Cargar muestra"]
    assert hdr.status is p.lbl_sello and p.lbl_sello.text() == "Listo para calcular"
    assert hdr.status_caption.isVisible() and hdr.status_caption.text() == "Estado"
    assert hdr.crumb_texts[-1] == "Física"
    assert [b.text() for b in _visible_enabled_primaries(wrapper)] == ["Calcular"]


def test_physics_domain_and_operation_are_stacked(win, qapp):
    _, p = _page(win, qapp, "learn/physics")
    a = p.bloque_combo.mapTo(p, p.bloque_combo.rect().topLeft())
    b = p.op_combo.mapTo(p, p.op_combo.rect().topLeft())
    assert a.x() == b.x() and b.y() > a.y() + p.bloque_combo.height()  # D15: one above the other


def test_physics_calculates_from_the_header(win, qapp):
    _, p = _page(win, qapp, "learn/physics")
    p.cargar_muestra_actual()
    p.btn_calcular.click()
    assert p.lbl_sello.text() != "Listo para calcular"  # the engine answered (verified or not)


# -- Matemáticas ------------------------------------------------------------------------------

def test_math_topics_list_replaces_the_tab_bar(win, qapp):
    from PySide6.QtWidgets import QTabBar
    _, m = _page(win, qapp, "learn/math")
    names = [m.pestanas.tabText(i) for i in range(m.pestanas.count())]
    assert [m.lista_temas.item(i).text() for i in range(m.lista_temas.count())] == names
    assert len(names) == 14 and names[-2:] == ["Calculadoras", "Ejercicios"]
    assert m.lista_temas.parentWidget().accessibleName() == "Temas"
    assert m.lista_temas.parentWidget().width() == 240
    assert all(m.lista_temas.visualItemRect(m.lista_temas.item(i)).height() == 28 for i in range(3))
    # no tab bar of topics left: the only tab bars are the Pasos | Gráfica | Gráfica 3D ones
    for bar in m.findChildren(QTabBar):
        if bar.isVisible():
            assert [bar.tabText(i) for i in range(bar.count())] == ["Pasos", "Gráfica", "Gráfica 3D"]
    m.lista_temas.setCurrentRow(3)
    assert m.pestanas.currentIndex() == 3
    m.pestanas.setCurrentIndex(0)
    assert m.lista_temas.currentRow() == 0


def test_math_page_header_acts_on_the_shown_calculator(win, qapp):
    wrapper, m = _page(win, qapp, "learn/math")
    hdr = m.page_header
    assert hdr.primary.text() == "Calcular"
    assert [b.text() for b in hdr.secondaries] == ["Ejemplo", "Copiar", "Cancelar"]
    hdr._sync_overflow()
    assert [a.text() for a in hdr.overflow_menu.actions()] == ["Exportar PNG", "Enviar a…"]
    m.pestanas.setCurrentIndex(1)
    v = m.pestanas.currentWidget()
    assert all(getattr(v, n).isHidden() for n in v.ACCIONES)  # the header shows them
    v.editor.setPlainText("algo distinto")
    m.acciones["btn_ejemplo"].click()  # clicks the shown calculator's own button
    assert v.editor.toPlainText() != "algo distinto"
    # «Cancelar» only while a calculation runs; it follows the shown view's button
    cancel = m.acciones["btn_cancelar"]
    assert not cancel.isVisible()
    v.btn_cancelar.setEnabled(True)
    qapp.processEvents()
    assert cancel.isVisible() and cancel.isEnabled()
    v.btn_cancelar.setEnabled(False)
    qapp.processEvents()
    assert not cancel.isVisible()
    # export/send follow the view (disabled until there is a graph/result)
    assert m.acciones["btn_exportar"].isEnabled() == v.btn_exportar.isEnabled()
    assert [b.text() for b in _visible_enabled_primaries(wrapper)] == ["Calcular"]


def test_math_header_is_disabled_on_exercises(win, qapp):
    wrapper, m = _page(win, qapp, "learn/math")
    m.pestanas.setCurrentWidget(m.ejercicios)
    assert not any(b.isEnabled() for b in m.acciones.values())
    assert len(_visible_enabled_primaries(wrapper)) <= 1
    m.pestanas.setCurrentIndex(0)
    assert m.acciones["btn_calcular"].isEnabled()


def test_math_step_navigation_icons_follow_the_buttons(win, qapp):
    _, m = _page(win, qapp, "learn/math")
    pasos = m.pestanas.widget(0).pasos
    assert pasos.btn_anterior.isHidden() and pasos.icono_anterior.accessibleName().startswith("Paso anterior")
    assert pasos.icono_anterior.isEnabled() == pasos.btn_anterior.isEnabled()
    assert pasos.icono_reproducir.isEnabled() == pasos.btn_reproducir.isEnabled()


def test_step_panel_is_freed_with_its_widget(qapp):
    # Regression: the hidden step buttons must stay inside the panel. Out of every layout
    # they were parentless and their slots kept the deleted panel's wrapper alive.
    from PySide6.QtCore import QCoreApplication, QEvent
    from academic_core.ui import math_lab as M
    p = M.PasosPanel()
    ref = weakref.ref(p)
    p.deleteLater()
    del p
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert ref() is None


# -- Señales ----------------------------------------------------------------------------------

def test_signals_header_and_practices_list(win, qapp):
    from PySide6.QtWidgets import QLabel, QTabBar
    wrapper, s = _page(win, qapp, "engineering/signals")
    hdr = s.page_header
    assert wrapper.page_header is hdr and not win.page_header.isVisible()
    assert hdr.subtitle.isVisible()
    assert hdr.subtitle.text() == "Laboratorio de Señales y Sistemas (ETSETB / UPC)"
    assert hdr.crumb_texts[-1] == "Señales y Sistemas"
    assert s.lista_practicas.count() == 17 == s.tabs.count()
    assert s.lista_practicas.parentWidget().accessibleName() == "Prácticas"
    assert s.tabs.tabText(0) == "1. Muestreo y Aliasing"  # labels unchanged (§7.4)
    # D11: no local style sheet on the page's labels (the accent title is gone)
    assert [lbl.text() for lbl in s.findChildren(QLabel) if lbl.styleSheet()] == []
    # the practices are not a tab bar any more
    for bar in s.findChildren(QTabBar):
        assert "1. Muestreo y Aliasing" not in [bar.tabText(i) for i in range(bar.count())]


def test_signals_one_primary_per_practice(win, qapp):
    wrapper, s = _page(win, qapp, "engineering/signals")
    for i in range(s.tabs.count()):
        s.lista_practicas.setCurrentRow(i)
        _settle(qapp)
        assert len(_visible_enabled_primaries(wrapper)) <= 1, s.tabs.tabText(i)
    s.lista_practicas.setCurrentRow(0)


def test_signals_sampling_buttons(win, qapp):
    from PySide6.QtWidgets import QPushButton
    _, s = _page(win, qapp, "engineering/signals")
    s.lista_practicas.setCurrentRow(0)
    qapp.processEvents()
    texts = {b.text(): b for b in s.tabs.currentWidget().findChildren(QPushButton)}
    assert {"Analizar muestreo y aliasing", "Escuchar tono", "Detener audio"} <= set(texts)
    assert not texts["Escuchar tono"].icon().isNull() and not texts["Detener audio"].icon().isNull()


@pytest.mark.parametrize("route_id", ["engineering/signals", "learn/math", "learn/physics"])
def test_no_pictographs_in_buttons(win, qapp, route_id):
    from PySide6.QtWidgets import QAbstractButton
    wrapper, page = _page(win, qapp, route_id)
    bad = [b.text() for b in page.findChildren(QAbstractButton) if _pictographs(b.text())]
    assert bad == []  # D17


def test_signals_plot_colours_follow_the_theme(monkeypatch):
    # ``live`` reads the saved mode; patch it instead of writing the user's QSettings.
    from academic_core.ui import theme
    from academic_core.ui.signals_plots import _rgba, _tok
    for tokens in (theme.LIGHT, theme.DARK):
        monkeypatch.setattr(theme, "current_tokens", lambda t=tokens: t)
        assert _tok("error_ink").name().upper() == tokens.error_ink.upper()
        assert _tok("series0").name().upper() == tokens.series[0].upper()
        assert _tok("series0", 30).alpha() == 30
        c = _tok("card")
        assert _rgba("card", 0.5) == f"rgba({c.red()},{c.green()},{c.blue()},0.5)"
    assert _tok("ink", 400).alpha() == 255 and _tok("ink", -3).alpha() == 0  # clamped


# -- D10: no horizontal scroll at 1440×900 -------------------------------------------------------

def test_math_every_topic_fits(win, qapp):
    wrapper, m = _page(win, qapp, "learn/math")
    for i in range(m.pestanas.count()):
        m.lista_temas.setCurrentRow(i)
        assert _min_width(wrapper, qapp) <= _viewport_width(wrapper), m.pestanas.tabText(i)
    m.lista_temas.setCurrentRow(0)


def test_signals_every_practice_fits(win, qapp):
    wrapper, s = _page(win, qapp, "engineering/signals")
    for i in range(s.tabs.count()):
        s.lista_practicas.setCurrentRow(i)
        assert _min_width(wrapper, qapp) <= _viewport_width(wrapper), s.tabs.tabText(i)
    s.lista_practicas.setCurrentRow(0)


def test_physics_fits(win, qapp):
    wrapper, _ = _page(win, qapp, "learn/physics")
    assert _min_width(wrapper, qapp) <= _viewport_width(wrapper)


def _icon_text_gap(qapp, button):
    """Pixels between the last red column of the icon and the first ink of the text."""
    button.resize(button.sizeHint())
    button.show()
    qapp.processEvents()
    img = button.grab().toImage()
    y = img.height() // 2
    red = [x for x in range(img.width())
           if img.pixelColor(x, y).red() > 200 and img.pixelColor(x, y).green() < 60]
    bg = img.pixelColor(red[-1] + 2, 3)
    first = next(x for x in range(red[-1] + 1, img.width())
                 if any(abs(img.pixelColor(x, yy).lightness() - bg.lightness()) > 60
                        for yy in range(4, img.height() - 4)))
    button.close()
    return len(red), first - red[-1] - 1


def test_button_icon_leaves_6_px_before_the_text(qapp, monkeypatch):
    # spec §6.4: icon 16 + 6 + text. Fusion's own gap is 4; button_icon adds 2. Measured
    # against the same button with a plain 16 px icon, so the font's bearing cancels out.
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QColor, QIcon, QPixmap
    from PySide6.QtWidgets import QPushButton
    import academic_core.ui.icons as icons
    from academic_core.ui.workspace import button_icon

    def solid(name, color, px=16):
        pm = QPixmap(px, px)
        pm.fill(QColor("red"))
        return pm

    monkeypatch.setattr(icons, "icon_pixmap", solid)
    plain = QPushButton("Escuchar")
    plain.setIcon(QIcon(solid("", "")))
    plain.setIconSize(QSize(16, 16))
    width_plain, gap_plain = _icon_text_gap(qapp, plain)
    width, gap = _icon_text_gap(qapp, button_icon(QPushButton("Escuchar"), "play"))
    assert width == width_plain == 16  # the icon itself keeps its 16 px
    assert gap - gap_plain == 2


def test_button_icon_padding_follows_a_right_side_icon(qapp):
    # «Siguiente» in Física puts its chevron after the text (RightToLeft): the 2 px go on the
    # icon's left, between text and icon, not on the outside.
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QPushButton
    from academic_core.ui.workspace import button_icon
    b = button_icon(QPushButton("Siguiente"), "chevron-right")
    right_first = b.icon().pixmap(b.iconSize()).toImage()
    b.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    left_first = b.icon().pixmap(b.iconSize()).toImage()

    def first_opaque_column(img):
        return next(x for x in range(img.width()) if any(img.pixelColor(x, y).alpha() > 0
                                                         for y in range(img.height())))
    dpr = right_first.devicePixelRatio()
    shift = (first_opaque_column(left_first) - first_opaque_column(right_first)) / dpr
    assert shift == 2
