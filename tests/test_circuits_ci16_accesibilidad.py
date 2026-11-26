# SPDX-License-Identifier: MIT
"""CI-16 §17.7 y §20.3.11: todo control de las páginas de Circuitos tiene nombre accesible.

La prueba de §17.7 recorre el árbol de controles de Qt de cada página de Circuitos
(`engineering/circuits`, `engineering/analysis` y `engineering/lab`, en la ventana real a 1440×900)
y falla si algún control interactivo no tiene nombre accesible **efectivo**. Ese nombre es el que da
`QAccessibleInterface.text(Name)`, lo que lee un lector de pantalla: el `accessibleName`, o si no el
texto del botón o la etiqueta asociada.

* Se miran **todos** los controles de la página, también los de pestañas no activas y paneles
  plegados. Solo se saltan los ocultos a propósito (`isHidden()`), que no se exponen.
* Se excluyen los **subcontroles internos de Qt**, que el lector anuncia a través de su control
  padre: nombre de objeto `qt_*` (caja de texto del spinbox, esquina de tabla), barras de
  desplazamiento, cabeceras de tabla y la lista emergente de un desplegable.

Qué **no** demuestra:
- los diálogos que se crean al pulsar (no son hijos de la página);
- que el nombre sea **bueno**, solo que existe;
- el flujo solo con teclado, el contraste AA o el escalado al 200 %, que son otras filas de
  `CIRCUITS_CI16_MATRIX.md`;
- una revisión con un lector de pantalla real (§17.7 la pide antes de la certificación).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # también si se ejecuta sola

import os

import pytest

pytest.importorskip("PySide6")

RUTAS = ("engineering/circuits", "engineering/analysis", "engineering/lab")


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
    yield w
    w.close()


def _pagina(win, ruta):
    return {"engineering/circuits": win.engineering_panel,
            "engineering/analysis": win.simulation_panel,
            "engineering/lab": win.virtual_lab_panel}[ruta]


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


def controles_sin_nombre(pagina) -> list[str]:
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractSlider,
                                   QAbstractSpinBox, QComboBox, QLineEdit, QPlainTextEdit,
                                   QTabBar, QTextEdit, QWidget)
    tipos = (QAbstractButton, QLineEdit, QComboBox, QAbstractSpinBox, QAbstractSlider,
             QAbstractItemView, QTextEdit, QPlainTextEdit, QTabBar)
    faltan = []
    for x in pagina.findChildren(QWidget):
        if not isinstance(x, tipos) or x.isHidden() or _interno(x):
            continue
        i = QAccessible.queryAccessibleInterface(x)
        if not ((i.text(QAccessible.Text.Name) if i is not None else "") or "").strip():
            camino, p = [], x
            while p is not None and p is not pagina:
                camino.append(type(p).__name__ + (f"«{p.accessibleName()}»" if p.accessibleName() else ""))
                p = p.parent()
            faltan.append(" < ".join(camino[:4]))
    return faltan


def _cuenta(pagina) -> int:
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QWidget
    return sum(1 for x in pagina.findChildren(QWidget)
               if isinstance(x, (QAbstractButton, QComboBox)) and not x.isHidden())


@pytest.mark.parametrize("ruta", RUTAS)
def test_todo_control_de_la_pagina_tiene_nombre_accesible(win, qapp, ruta):
    win.navigate_to(ruta)
    qapp.processEvents()
    pagina = _pagina(win, ruta)
    assert _cuenta(pagina) >= 10, "la página no se construyó: la prueba no estaría mirando nada"
    assert controles_sin_nombre(pagina) == []


@pytest.mark.parametrize("ruta", ("engineering/analysis", "engineering/lab"))
def test_con_el_registro_abierto_tambien(win, qapp, ruta):
    """El registro (`LabKit.output`) está oculto hasta que se pulsa su conmutador; abierto, también se nombra."""
    win.navigate_to(ruta)
    qapp.processEvents()
    pagina = _pagina(win, ruta)
    pagina.kit.log_toggle.setChecked(True)
    qapp.processEvents()
    try:
        assert not pagina.output.isHidden()
        assert controles_sin_nombre(pagina) == []
    finally:
        pagina.kit.log_toggle.setChecked(False)


def test_la_prueba_detecta_un_control_sin_nombre(win, qapp):
    """Contraejemplo: un desplegable sin nombre ni etiqueta en la página tiene que salir."""
    from PySide6.QtWidgets import QComboBox, QTextEdit
    pagina = _pagina(win, "engineering/analysis")
    anonimos = [QComboBox(pagina), QTextEdit(pagina)]
    try:
        faltan = controles_sin_nombre(pagina)
        assert sum("QComboBox" in f.split(" < ")[0] for f in faltan) >= 1
        assert sum("QTextEdit" in f.split(" < ")[0] for f in faltan) >= 1
    finally:
        for a in anonimos:
            a.deleteLater()
