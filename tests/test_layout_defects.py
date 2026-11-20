# SPDX-License-Identifier: MIT
"""Layout defects D1, D2, D5, D6 and D12 (spec visual-shell §10 phase 0, §11.1).

Offscreen render only: these check widget geometry under the app QSS, not
physical DPI or a real window manager.
"""

from __future__ import annotations

import os

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QDoubleSpinBox, QLabel, QSpinBox, QSplitter, QWidget


@pytest.fixture()
def win(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    qtbot.addWidget(w)
    w.resize(1440, 900)
    w.show()
    qtbot.waitExposed(w)
    return w


def _styled(qtbot, widget: QWidget) -> QWidget:
    from academic_core.ui.theme import apply_theme
    from PySide6.QtWidgets import QApplication
    apply_theme(QApplication.instance(), "light")
    qtbot.addWidget(widget)
    return widget


@pytest.mark.parametrize("route, page, pill", [
    ("engineering/lab", "virtual_lab_panel", "status"),
    ("practice/sessions", "sessions_panel", "status"),
])
def test_d1_toolbar_row_does_not_eat_the_page(win, qtbot, route, page, pill):
    win.navigate_to(route)
    p = getattr(win, page)
    qtbot.wait(50)
    splitter = p.findChild(QSplitter)
    top = splitter.mapTo(p, QPoint(0, 0)).y()
    assert top <= 80, f"{route}: work area starts at y={top}"
    label = getattr(p, pill)
    assert label.height() == 24, f"{route}: pill is {label.height()} px tall"


def test_d6_pill_is_24_tall_and_never_stretches(qtbot):
    from academic_core.ui.state import UiState
    from academic_core.ui.theme import apply_status_style
    from PySide6.QtWidgets import QVBoxLayout
    host = _styled(qtbot, QWidget())
    lay = QVBoxLayout(host)
    pill = QLabel("EN ESPERA")
    apply_status_style(pill, UiState.IDLE)
    lay.addWidget(pill)
    host.resize(400, 400)  # plenty of spare height: the pill must not take it
    host.show()
    qtbot.waitExposed(host)
    assert pill.height() == 24
    assert pill.width() < 400


def test_d2_rail_buttons_share_one_width(win):
    widths = {b.width() for b in win.rail.buttons.values() if b.isVisible()}
    assert len(widths) == 1, widths


def test_d5_double_spinbox_is_styled_like_spinbox(qtbot):
    host = _styled(qtbot, QWidget())
    from PySide6.QtWidgets import QHBoxLayout
    lay = QHBoxLayout(host)
    a, b = QSpinBox(), QDoubleSpinBox()
    lay.addWidget(a)
    lay.addWidget(b)
    host.show()
    qtbot.waitExposed(host)
    assert a.sizeHint().height() == b.sizeHint().height()


def test_d12_wrapped_empty_state_title_does_not_overlap_its_text(qtbot):
    from academic_core.ui.workspace import EmptyState
    empty = _styled(qtbot, EmptyState("Aún no hay bancos de preguntas para practicar hoy",
                                      "Importa un banco de preguntas (D6 JSON) para practicar."))
    empty.resize(220, 400)  # narrow enough that the title wraps
    empty.show()
    qtbot.waitExposed(empty)
    qtbot.wait(20)
    t, x = empty.title.geometry(), empty.text.geometry()
    assert empty.title.heightForWidth(t.width()) > empty.title.fontMetrics().height()  # it does wrap
    assert t.height() >= empty.title.heightForWidth(t.width())
    assert t.bottom() < x.top()
