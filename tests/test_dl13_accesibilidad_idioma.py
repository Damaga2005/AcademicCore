# SPDX-License-Identifier: MIT
"""DL-13 §16.1 y §18.2.11: la página de Diseño Digital, con nombre accesible y en español.

Recorre el árbol de controles de Qt de la página ``engineering/digital`` (la ventana real a
1440×900, con sus 12 pestañas construidas) y comprueba:

* **nombre accesible efectivo** en todo control interactivo: el que da
  ``QAccessibleInterface.text(Name)``, lo que lee un lector de pantalla (el
  ``accessibleName``, o el texto del botón o la etiqueta asociada). Mismo criterio que
  ``test_circuits_ci16_accesibilidad.py``; se miran también las pestañas no activas y se
  excluyen los subcontroles internos de Qt (``qt_*``, barras de desplazamiento, cabeceras,
  la lista emergente de un desplegable);
* **ningún texto visible en inglés**: textos, ayudas emergentes, marcadores, nombres y
  descripciones accesibles, títulos, pestañas, elementos de desplegables y cabeceras de
  tabla, buscando palabras de interfaz inglesas (lista ``INGLES``). Las palabras en
  mayúsculas no cuentan (nombres de puertas: ``AND``, ``NOT``…).

Excepciones **decididas y a la vista** (``ACEPTADAS``): términos técnicos que se usan así en
español (*pull-up*, *latch*, *glitch*, *setup*, *hold*, *carry*, *pre*/*post* del disparo),
identificadores de formato (``digital.simulate``, ``digital-trace/1``) y la sintaxis de la
FIFO (``push``/``pop``), que es entrada del motor.

Qué **no** demuestra (``DIGITAL_DL13_MATRIX.md``):
- los diálogos que se abren al pulsar y los textos que aparecen después de una acción
  (mensajes, resultados): solo el estado inicial de la página;
- que los nombres sean **buenos**, solo que existen;
- que no haya inglés fuera de la lista ``INGLES`` (la lista es finita; se revisó a mano la
  lista completa de palabras de la página el 2026-12-08);
- los códigos de estado en mayúsculas del analizador (``TRIGGERED``…), que vienen del motor
  certificado y se muestran con su explicación en español;
- una revisión con un lector de pantalla real.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # también si se ejecuta sola

import re

import pytest

pytest.importorskip("PySide6")

INGLES = re.compile(
    r"\b(open|save|load|cancel|file|error|warning|input|output|run|step|clear|reset|apply|"
    r"delete|edit|view|help|settings|export|import|close|next|previous|back|select|add|remove|"
    r"copy|paste|undo|redo|zoom|name|value|true|false|yes|new|the|with|from|for|show|hide|"
    r"start|stop|loading|please|click|search|filter|results?|none|unknown|done|ready|failed|"
    r"invalid|enter|type|default|preview|options?|level|wire|gate|truth|table|map|solve|check|"
    r"scroll|left|right|simulate|digests?|trace|tool|canvas|draw|wave|clock|signal)\b",
    re.IGNORECASE)
ACEPTADAS = re.compile(
    r"pull-up|pull-down|digital\.simulate|digital-trace/1|\bpush\b|\bpop\b|\b(pre|post)\b",
    re.IGNORECASE)


@pytest.fixture(scope="module")
def pagina(qapp, tmp_path_factory):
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
    assert w.logic_analyzer_panel.isVisible()      # la ruta existe y la página se ve
    yield w.logic_analyzer_panel
    w.close()


def _interno(x) -> bool:
    from PySide6.QtWidgets import QComboBox, QHeaderView, QListView, QScrollBar
    if x.objectName().startswith("qt_") or isinstance(x, (QScrollBar, QHeaderView)):
        return True
    if isinstance(x, QListView):                     # la lista emergente de un desplegable
        p = x.parent()
        while p is not None:
            if isinstance(p, QComboBox):
                return True
            p = p.parent()
    return False


def controles_sin_nombre(raiz) -> list[str]:
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import (
        QAbstractButton,
        QAbstractItemView,
        QAbstractSlider,
        QAbstractSpinBox,
        QComboBox,
        QLineEdit,
        QPlainTextEdit,
        QTabBar,
        QTextEdit,
        QWidget,
    )
    tipos = (QAbstractButton, QLineEdit, QComboBox, QAbstractSpinBox, QAbstractSlider,
             QAbstractItemView, QTextEdit, QPlainTextEdit, QTabBar)
    faltan = []
    for x in raiz.findChildren(QWidget):
        if not isinstance(x, tipos) or x.isHidden() or _interno(x):
            continue
        i = QAccessible.queryAccessibleInterface(x)
        if not ((i.text(QAccessible.Text.Name) if i is not None else "") or "").strip():
            camino, p = [], x
            while p is not None and p is not raiz:
                camino.append(type(p).__name__)
                p = p.parent()
            faltan.append(" < ".join(camino[:4]))
    return faltan


def textos_visibles(raiz) -> set[tuple[str, str]]:
    from PySide6.QtWidgets import QComboBox, QTableWidget, QTabWidget, QWidget
    out: set[tuple[str, str]] = set()
    campos = ("text", "toolTip", "placeholderText", "accessibleName", "accessibleDescription",
              "title", "windowTitle", "statusTip", "whatsThis")
    for x in raiz.findChildren(QWidget):
        for c in campos:
            f = getattr(x, c, None)
            if f is None:
                continue
            try:
                t = f()
            except TypeError:
                continue
            if isinstance(t, str) and t.strip():
                out.add((f"{type(x).__name__}.{c}", t))
        if isinstance(x, QTabWidget):
            for i in range(x.count()):
                out.add(("pestaña", x.tabText(i)))
                out.add(("pestaña.ayuda", x.tabToolTip(i)))
        if isinstance(x, QComboBox):
            for i in range(x.count()):
                out.add(("desplegable", x.itemText(i)))
        if isinstance(x, QTableWidget):
            for i in range(x.columnCount()):
                h = x.horizontalHeaderItem(i)
                if h is not None:
                    out.add(("cabecera", h.text()))
    return {(d, t) for d, t in out if t.strip()}


def palabras_inglesas(textos) -> list[str]:
    malas = []
    for donde, t in sorted(textos):
        plano = ACEPTADAS.sub(" ", re.sub(r"<[^>]+>", " ", t))
        for m in INGLES.finditer(plano):
            if not m.group(0).isupper():
                malas.append(f"{donde}: «{m.group(0)}» en «{plano.strip()[:80]}»")
                break
    return malas


def _cuenta(raiz) -> int:
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QWidget
    return sum(1 for x in raiz.findChildren(QWidget)
               if isinstance(x, (QAbstractButton, QComboBox)) and not x.isHidden())


def test_las_doce_pestanas_estan_construidas(pagina):
    from PySide6.QtWidgets import QTabWidget
    t = pagina.tabs
    assert isinstance(t, QTabWidget) and t.count() == 12
    assert _cuenta(pagina) >= 200, "la página no se construyó: la prueba no miraría nada"


def test_todo_control_de_la_pagina_digital_tiene_nombre_accesible(pagina):
    assert controles_sin_nombre(pagina) == []


def test_ningun_texto_visible_en_ingles(pagina):
    textos = textos_visibles(pagina)
    assert len(textos) >= 800, len(textos)
    assert palabras_inglesas(textos) == []


def test_flechas_de_las_pestanas_en_espanol(pagina):
    from PySide6.QtWidgets import QTabBar, QToolButton
    flechas = [b for barra in pagina.findChildren(QTabBar)
               for b in barra.findChildren(QToolButton)]
    assert flechas, "Qt ya no crea las flechas: revisar la prueba"
    assert {b.accessibleName() for b in flechas} <= {"Pestañas anteriores",
                                                     "Pestañas siguientes"}


def test_las_comprobaciones_detectan_lo_que_tienen_que_detectar(pagina):
    """Contraejemplos: un control sin nombre y un texto en inglés tienen que salir; un
    término aceptado y una puerta en mayúsculas, no."""
    from PySide6.QtWidgets import QComboBox, QLabel, QTextEdit
    anonimos = [QComboBox(pagina), QTextEdit(pagina)]
    for a in anonimos:
        a.show()       # un hijo nuevo de una página ya visible nace oculto
    try:
        faltan = controles_sin_nombre(pagina)
        assert sum(f.startswith("QComboBox") for f in faltan) >= 1
        assert sum(f.startswith("QTextEdit") for f in faltan) >= 1
    finally:
        for a in anonimos:
            a.deleteLater()
    etiqueta = QLabel("Save the file", pagina)
    etiqueta.show()
    try:
        assert any("Save" in m for m in palabras_inglesas(textos_visibles(pagina)))
    finally:
        etiqueta.deleteLater()
    assert palabras_inglesas({("x", "Resistencia de pull-up y puerta AND"),
                              ("y", "Post (s)"), ("z", "push 1, pop")}) == []
    assert palabras_inglesas({("x", "Open file")}) != []
