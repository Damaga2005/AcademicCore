# SPDX-License-Identifier: MIT
"""CI-16 §20.1 «Literales» y §20.3.12: sin «Ingeniería/engineering» ni palabras de interfaz en inglés.

Recorre **todos** los textos de las tres páginas de Circuitos (`engineering/circuits`,
`engineering/analysis` y `engineering/lab`) en la ventana real, también los de pestañas no activas:
- texto, título, aviso emergente, nombre y descripción accesibles, texto de ejemplo y de estado;
- opciones de los desplegables, pestañas y sus avisos, columnas de tabla;
- acciones de los menús de botón y sus submenús.

Añade el título de la ventana y el nombre de la sección en la barra lateral.

* **C2:** ningún texto visible dice «ingeniería» ni «engineering». La ruta interna `engineering/*` no
  se ve.
* **C1:** ninguna palabra de una lista cerrada de **70 palabras de interfaz en inglés** (Run, Save,
  Cancel, Results, Voltage…), buscada como palabra entera.
  - Quedan fuera las palabras que también son españolas, como «Error».
  - Se admite «Back-cálculo» (anti-windup por *back-calculation*), un término técnico de §17.8.

Qué **no** demuestra:
- que no haya **otras** palabras inglesas fuera de la lista: la búsqueda es por lista, no un
  detector de idioma;
- los diálogos que se crean al pulsar;
- el texto que pinta el lienzo (`QPainter`);
- los mensajes de error, que pasan por `to_ui_error`.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # también si se ejecuta sola

import os
import re

import pytest

pytest.importorskip("PySide6")

INGLES = (
    "Run Save Open Cancel Export Import Settings Warning File Edit View Help Close Apply Reset Add "
    "Remove Delete Load Start Stop Result Results Output Input Frequency Voltage Current Show Hide "
    "Clear Select None Default Value Name Type Time Step Steps Next Previous Back Done Loading Ready "
    "Failed Success Unknown Enable Disable Search Copy Paste Undo Redo Zoom Fit Print New Analysis "
    "Circuit Project Version Report Phase Gain Noise Source Ground Node Branch Power").split()
ADMITIDOS = {"Back-cálculo"}
PATRON_EN = re.compile(r"(?<![\w-])(" + "|".join(INGLES) + r")(?![\w-])")
PATRON_ING = re.compile(r"(?i)ingenier|engineering")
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


def textos_de(widget) -> list[str]:
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QTabBar, QTableWidget, QWidget
    out = []
    # `QAction.menu()` (PySide6 6.11.1) hace al objeto Python del submenú «hijo» del objeto Python
    # de la acción. Si la acción viene de una lista temporal `actions()` y se libera, shiboken
    # invalida el submenú aunque C++ no lo haya borrado; si ese submenú está más adelante en la
    # lista de `findChildren`, usarlo da «Internal C++ object (QMenu) already deleted». Pasa con
    # los menús creados en C++ (`addMenu("texto")`), como «&Ver» de la barra de menús, que se
    # alcanza por su botón de desbordamiento `qt_menubar_ext_button`. Por eso las acciones con
    # submenú se guardan hasta el final del recorrido.
    acciones_vivas = []
    for x in [widget, *widget.findChildren(QWidget)]:
        for campo in ("text", "title", "toolTip", "accessibleName", "accessibleDescription",
                      "placeholderText", "statusTip"):
            f = getattr(x, campo, None)
            if callable(f):
                try:
                    v = f()
                except TypeError:
                    continue
                if isinstance(v, str) and v.strip():
                    out.append(v)
        if isinstance(x, QComboBox):
            out += [x.itemText(i) for i in range(x.count())]
        if isinstance(x, QTabBar):
            out += [x.tabText(i) for i in range(x.count())] + [x.tabToolTip(i) for i in range(x.count())]
        if isinstance(x, QTableWidget):
            out += [h.text() for i in range(x.columnCount()) if (h := x.horizontalHeaderItem(i))]
        if isinstance(x, QAbstractButton) and callable(getattr(x, "menu", None)) and x.menu():
            for a in x.menu().actions():
                out.append(a.text())
                if a.menu():
                    acciones_vivas.append(a)
                    out += [b.text() for b in a.menu().actions()]
    return [t for t in out if t]


def _pagina(win, ruta):
    return {"engineering/circuits": win.engineering_panel,
            "engineering/analysis": win.simulation_panel,
            "engineering/lab": win.virtual_lab_panel}[ruta]


def palabras_inglesas(textos) -> list[tuple[str, str]]:
    malos = []
    for t in textos:
        limpio = t
        for a in ADMITIDOS:
            limpio = limpio.replace(a, "")
        malos += [(m, t[:80]) for m in PATRON_EN.findall(limpio)]
    return malos


@pytest.mark.parametrize("ruta", RUTAS)
def test_sin_ingenieria_ni_ingles_en_la_pagina(win, qapp, ruta):
    win.navigate_to(ruta)
    qapp.processEvents()
    textos = textos_de(_pagina(win, ruta)) + [win.windowTitle()]
    assert len(textos) > 50, "la página no se construyó: la prueba no miraría nada"
    assert [t for t in textos if PATRON_ING.search(t)] == []
    assert palabras_inglesas(textos) == []


def test_la_seccion_de_la_barra_lateral_no_dice_ingenieria():
    from academic_core.ui.routes import AREAS, ROUTES
    titulo = dict(AREAS)["engineering"]
    assert titulo == "Circuitos electrónicos" and not PATRON_ING.search(titulo)
    for r in ROUTES:
        if r.id in RUTAS:
            assert not PATRON_ING.search(r.label) and not palabras_inglesas([r.label])


def test_la_busqueda_detecta_lo_que_dice_que_detecta():
    """Contraejemplos: la prueba no es ciega, y el término admitido no salta."""
    assert palabras_inglesas(["Run simulation", "Guardar (Save)", "Voltage: 5 V"]) == [
        ("Run", "Run simulation"), ("Save", "Guardar (Save)"), ("Voltage", "Voltage: 5 V")]
    assert palabras_inglesas(["Back-cálculo", "Error de cálculo", "Nodo de salida", "Runge-Kutta"]) == []
    assert PATRON_ING.search("Módulos de ingeniería") and PATRON_ING.search("engineering")


def test_textos_de_no_invalida_submenus_creados_en_cpp(qapp):
    """Regresión: recorrer el menú de un botón no deja inservible un submenú que va después.

    Reproduce sin ventana principal la situación de la guía de usuario: un botón cuyo menú tiene un
    submenú creado en C++ (`addMenu("texto")`), y ese submenú aparece después del botón en
    `findChildren`. Antes del arreglo, `textos_de` fallaba con «Internal C++ object (QMenu)
    already deleted» al llegar al submenú.
    """
    from PySide6.QtWidgets import QMenu, QPushButton, QWidget
    raiz = QWidget()
    boton = QPushButton("Botón", raiz)            # va antes que el menú en findChildren
    menu = QMenu(raiz)
    sub = menu.addMenu("Submenú")                  # creado en C++, hijo de `menu`
    sub.addAction("Acción del submenú")
    menu.addAction("Acción directa")
    boton.setMenu(menu)
    del sub                                        # como en la app: nadie guarda el submenú
    textos = textos_de(raiz)
    assert {"Submenú", "Acción del submenú", "Acción directa"} <= set(textos)
