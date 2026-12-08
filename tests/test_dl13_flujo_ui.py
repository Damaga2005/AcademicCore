# SPDX-License-Identifier: MIT
"""DL-13, criterio 5 de §18.2: el flujo **enunciado → tabla → canónica → reducción algebraica
→ circuito → simulación → verificación** se completa en la página digital, sin salir de ella.

Se escribe y se pulsa en los controles de la página (``qtbot``), como un alumno; nada se
llama por debajo de la interfaz. Cada paso se comprueba con lo que la página muestra y, donde
tiene sentido, con un oráculo propio (la tabla esperada se escribe aquí a partir del
enunciado, no del motor).

No demuestra: que el flujo funcione con cualquier enunciado (uno, de 3 variables). Solo
con teclado: ``test_dl13_flujo_teclado.py`` (criterio 10).
"""

from __future__ import annotations

import os

import pytest

pytest.importorskip("PySide6")

ENUNCIADO = "F(A,B,C) = m(1,3,5,6,7)"   # se teclea: la forma sin «Σ» que admite el lector
UNOS = {1, 3, 5, 6, 7}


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
    w.navigate_to("engineering/digital-logic")
    qapp.processEvents()
    yield w, w.logic_analyzer_panel
    w.close()


def _escribe(qtbot, campo, texto):
    campo.clear()
    qtbot.keyClicks(campo, texto)


def _subpestana(qtbot, tabs, w):
    """Clic en la pestaña de ``tabs`` que contiene a ``w``."""
    from PySide6.QtCore import Qt
    while tabs.indexOf(w) < 0:
        w = w.parentWidget()
    barra = tabs.tabBar()
    qtbot.mouseClick(barra, Qt.MouseButton.LeftButton, pos=barra.tabRect(tabs.indexOf(w)).center())
    assert tabs.currentWidget() is w


def _pulsa(qtbot, boton):
    from PySide6.QtCore import Qt
    assert boton.isEnabled() and boton.isVisible(), boton.text()
    qtbot.mouseClick(boton, Qt.MouseButton.LeftButton)


def test_c5_flujo_completo_en_la_pagina(panel, qtbot):
    ventana, p = panel
    pagina = ventana.tabs.currentWidget()
    assert p.isVisible() and pagina.isAncestorOf(p)

    # 1-3. enunciado → tabla → canónicas
    p.tabs.setCurrentWidget(p.truth)
    _escribe(qtbot, p.truth.entrada, ENUNCIADO)
    _pulsa(qtbot, p.truth.btn)
    t = p.truth.tabla
    assert t.rowCount() == 8
    salida = [t.item(r, t.columnCount() - 1).text() for r in range(8)]
    assert salida == ["1" if r in UNOS else "0" for r in range(8)]          # oráculo propio
    assert "Σm(1,3,5,6,7)" in p.truth.formas.text()
    assert "ΠM(0,2,4)" in p.truth.formas.text()

    # 4. reducción algebraica con pasos verificados (parte de la canónica)
    p.tabs.setCurrentWidget(p.algebra)
    _escribe(qtbot, p.algebra.entrada, ENUNCIADO)
    _pulsa(qtbot, p.algebra.btn)
    qtbot.waitUntil(lambda: p.algebra.resultado.text().startswith("F = "), timeout=30000)
    assert "✔ Verificado" in p.algebra.resultado.text()
    assert "Mínima: coincide" in p.algebra.estado.text()
    reducida = p.algebra.resultado.text().split("   ·   ")[0].removeprefix("F = ")

    # 5. circuito: síntesis en Karnaugh y «abrir en el editor»
    p.tabs.setCurrentWidget(p.karnaugh)
    _escribe(qtbot, p.karnaugh.entrada, ENUNCIADO)
    _subpestana(qtbot, p.karnaugh.abajo, p.karnaugh.btn_sint)
    _pulsa(qtbot, p.karnaugh.btn_sint)
    qtbot.waitUntil(lambda: p.karnaugh.btn_editor.isEnabled(), timeout=30000)
    _pulsa(qtbot, p.karnaugh.btn_editor)
    assert p.tabs.currentWidget() is p.editor
    d = p.editor.canvas.design
    assert sum(e["type"] == "INPUT" for e in d.elements.values()) == 3

    # 6. simulación (en vivo y con retardos)
    vivo = d.tabla_de_verdad()
    assert sorted(vivo.minterms()) == sorted(UNOS)
    p.tabs.setCurrentWidget(p.check)
    _subpestana(qtbot, p.check.tabs, p.check.btn_sim)
    _pulsa(qtbot, p.check.btn_sim)
    assert "digital-trace/2" in p.check.tiempo_txt.toPlainText()

    # 7. verificación del circuito del editor frente a la reducción algebraica
    _subpestana(qtbot, p.check.tabs, p.check.btn_eq)
    p.check.origen.setCurrentIndex(p.check.origen.findData("circuito"))
    _escribe(qtbot, p.check.b, reducida)
    _pulsa(qtbot, p.check.btn_eq)
    assert p.check.eq_sello.text().startswith("✔"), p.check.eq_sello.text()
    # y una función distinta no pasa
    _escribe(qtbot, p.check.b, "A·B")
    _pulsa(qtbot, p.check.btn_eq)
    assert not p.check.eq_sello.text().startswith("✔"), p.check.eq_sello.text()

    # sin salir de la página
    assert ventana.tabs.currentWidget() is pagina and p.isVisible()
