# SPDX-License-Identifier: MIT
"""No horizontal scroll at 1440×900 on any of the 20 routes (visual-shell spec §11.1, D10, D15).

Measures ``page.minimumSizeHint().width()`` against the width of the scroll area's viewport,
with the page as it opens (its default topic, view or practice). Pages with several views
check every view in their own tests: Matemáticas and Señales in ``test_visual_shell_5c.py``;
Circuitos in ``test_circuits_actions_reachable.py``, which leaves Transformar and Control
out (they still need 1963 / 1233 px, spec registry of phase 5b). Offscreen renderer with
the bundled fonts: evidence for this renderer, not for every platform's metrics.
"""

from __future__ import annotations

import os

import pytest

from academic_core.ui import routes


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


def _viewport_width(page):
    from PySide6.QtWidgets import QScrollArea
    w = page.parentWidget()
    while not isinstance(w, QScrollArea):
        w = w.parentWidget()
    return w.viewport().width()


def test_the_inventory_is_the_20_routes():
    assert len(routes.ROUTES) == 20


@pytest.mark.parametrize("route_id", [r.id for r in routes.ROUTES])
def test_page_minimum_fits_the_window(win, qapp, route_id):
    win.navigate_to(route_id)
    for _ in range(6):  # chained LayoutRequests settle in a few passes
        qapp.processEvents()
    page = win._pages[routes.resolve(route_id).target]
    assert page.minimumSizeHint().width() <= _viewport_width(page), route_id
