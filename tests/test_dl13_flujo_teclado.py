# SPDX-License-Identifier: MIT
"""DL-13, criterio 10 de §18.2: el flujo principal se completa **solo con teclado**.

El mismo flujo que ``test_dl13_flujo_ui.py`` (enunciado → tabla → canónica → reducción →
circuito → simulación → verificación) sin un solo clic ni ``setFocus``: el foco se mueve
con Tab (cadena de foco real de Qt), las pestañas se cambian con las flechas desde su barra,
los botones se pulsan con Espacio y los campos se rellenan tecleando.

No demuestra: que el orden de tabulación sea cómodo (solo que llega), ni el uso con un
lector de pantalla real; un único enunciado.
"""

from __future__ import annotations

import os

import pytest

pytest.importorskip("PySide6")

ENUNCIADO = "F(A,B,C) = m(1,3,5,6,7)"
UNOS = {1, 3, 5, 6, 7}
MAX_TABS = 400


@pytest.fixture(scope="module")
def panel(qapp, tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    w.resize(1440, 900)
    w.show()
    w.activateWindow()
    w.navigate_to("engineering/digital-logic")
    qapp.processEvents()
    assert w.logic_analyzer_panel.isVisible()
    yield w, w.logic_analyzer_panel
    w.close()


def _foco(qapp):
    qapp.processEvents()
    return qapp.focusWidget()


def _tab_hasta(qtbot, qapp, destino, atras=False):
    """Pulsa Tab (o Mayús+Tab) hasta que el foco llega a ``destino``; falla si no llega."""
    from PySide6.QtCore import Qt
    tecla = Qt.Key.Key_Backtab if atras else Qt.Key.Key_Tab
    for _ in range(MAX_TABS):
        f = _foco(qapp)
        if f is destino:
            return
        assert f is not None, "nadie tiene el foco"
        qtbot.keyClick(f, tecla)
    pytest.fail(f"{MAX_TABS} pulsaciones de Tab sin llegar a {destino.accessibleName()!r}")


def _pestana(qtbot, qapp, tabs, vista):
    """Desde la barra de ``tabs`` (a la que se llega con Mayús+Tab), flechas hasta ``vista``."""
    from PySide6.QtCore import Qt
    barra = tabs.tabBar()
    _tab_hasta(qtbot, qapp, barra, atras=True)
    objetivo = tabs.indexOf(vista)
    for _ in range(tabs.count()):
        if tabs.currentIndex() == objetivo:
            return
        tecla = Qt.Key.Key_Right if tabs.currentIndex() < objetivo else Qt.Key.Key_Left
        qtbot.keyClick(barra, tecla)
    assert tabs.currentIndex() == objetivo


def _hoja(tabs, w):
    """La página de ``tabs`` que contiene a ``w``."""
    while w.parentWidget() is not None and tabs.indexOf(w) < 0:
        w = w.parentWidget()
    return w


def _teclea(qtbot, qapp, campo, texto):
    from PySide6.QtCore import Qt
    _tab_hasta(qtbot, qapp, campo)
    qtbot.keyClick(campo, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClicks(campo, texto)


def _pulsa(qtbot, qapp, boton):
    from PySide6.QtCore import Qt
    _tab_hasta(qtbot, qapp, boton)
    assert boton.isEnabled()
    qtbot.keyClick(boton, Qt.Key.Key_Space)


def test_c10_flujo_completo_solo_con_teclado(panel, qtbot, qapp):
    from PySide6.QtCore import Qt
    _ventana, p = panel
    p.tabs.tabBar().setFocus()          # punto de partida: la barra de pestañas de la página
    assert _foco(qapp) is p.tabs.tabBar()

    _pestana(qtbot, qapp, p.tabs, p.truth)
    _teclea(qtbot, qapp, p.truth.entrada, ENUNCIADO)
    _pulsa(qtbot, qapp, p.truth.btn)
    t = p.truth.tabla
    assert [t.item(r, t.columnCount() - 1).text() for r in range(8)] == \
        ["1" if r in UNOS else "0" for r in range(8)]
    assert "ΠM(0,2,4)" in p.truth.formas.text()

    _pestana(qtbot, qapp, p.tabs, p.algebra)
    _teclea(qtbot, qapp, p.algebra.entrada, ENUNCIADO)
    qtbot.keyClick(p.algebra.entrada, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: p.algebra.resultado.text().startswith("F = "), timeout=30000)
    assert "✔ Verificado" in p.algebra.resultado.text()
    reducida = p.algebra.resultado.text().split("   ·   ")[0].removeprefix("F = ")

    _pestana(qtbot, qapp, p.tabs, p.karnaugh)
    _teclea(qtbot, qapp, p.karnaugh.entrada, ENUNCIADO)
    k = p.karnaugh
    _tab_hasta(qtbot, qapp, k.abajo.tabBar())
    _pestana(qtbot, qapp, k.abajo, _hoja(k.abajo, k.btn_sint))       # subpestaña «Síntesis»
    _pulsa(qtbot, qapp, k.btn_sint)
    qtbot.waitUntil(lambda: p.karnaugh.btn_editor.isEnabled(), timeout=30000)
    _pulsa(qtbot, qapp, p.karnaugh.btn_editor)
    assert p.tabs.currentWidget() is p.editor
    assert sorted(p.editor.canvas.design.tabla_de_verdad().minterms()) == sorted(UNOS)

    _pestana(qtbot, qapp, p.tabs, p.check)
    c = p.check
    _tab_hasta(qtbot, qapp, c.tabs.tabBar())
    _pestana(qtbot, qapp, c.tabs, _hoja(c.tabs, c.btn_sim))          # «Temporización»
    _pulsa(qtbot, qapp, c.btn_sim)
    assert "digital-trace/2" in p.check.tiempo_txt.toPlainText()
    _pestana(qtbot, qapp, c.tabs, _hoja(c.tabs, c.btn_eq))           # «Equivalencia»
    _tab_hasta(qtbot, qapp, p.check.origen)
    while p.check.origen.currentData() != "circuito":
        qtbot.keyClick(p.check.origen, Qt.Key.Key_Down)
    _teclea(qtbot, qapp, p.check.b, reducida)
    _pulsa(qtbot, qapp, p.check.btn_eq)
    assert p.check.eq_sello.text().startswith("✔"), p.check.eq_sello.text()
