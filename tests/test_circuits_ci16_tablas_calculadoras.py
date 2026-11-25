# SPDX-License-Identifier: MIT
"""CI-16 A14: las tablas de resultados de **cada** panel de Circuitos, una a una.

Se instancian todas las clases `QWidget` de los módulos de interfaz de Circuitos que crean
tablas (`QTableWidget`/`QTableView`), más las tres páginas, y en cada tabla se exige:

* nombre accesible (lo que anuncia el lector de pantalla al entrar);
* que tome el foco con el teclado (no `NoFocus`);
* que no atrape el tabulador. **Defecto corregido**: con `tabKeyNavigation` (lo que Qt pone por
  defecto) Tab iba de celda en celda y al final volvía a la primera: una trampa de teclado
  (WCAG 2.1.2). Ahora Tab sale de la tabla y las flechas recorren las celdas.

Qué **no** cubre: cómo lo lee un lector de pantalla real (A16) ni las tablas que se crean dentro
de diálogos que piden argumentos (`MasonDialog` envuelve a `MasonPanel`, que sí se recorre).
"""

from __future__ import annotations

import importlib
import inspect
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableView, QTableWidget, QTableWidgetItem, QWidget

MODULOS = ["ci9_lab", "compensacion", "conmutacion", "conmutacion_bjt", "estabilidad", "filtros", "hipotesis", "mason", "meter", "metrology", "optoelectronica", "osciladores", "punto_q", "realimentacion", "simulacion_cola", "lab_view"]


@pytest.fixture(scope="module")
def nucleo(tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("datos"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


def _clases():
    salida = []
    for m in MODULOS:
        mod = importlib.import_module(f"academic_core.ui.{m}")
        for nombre, cls in inspect.getmembers(mod, inspect.isclass):
            if cls.__module__ == mod.__name__ and issubclass(cls, QWidget) \
                    and not nombre.startswith("_") and nombre != "MasonDialog":
                salida.append(pytest.param(cls, id=f"{m}.{nombre}"))
    return salida


def _instancia(cls, nucleo):
    for args in ((), (nucleo,), (None,)):
        try:
            return cls(*args)
        except TypeError:
            continue
    pytest.fail(f"{cls.__name__}: no se instancia sin argumentos ni con el núcleo")


def _tablas(w):
    return w.findChildren(QTableView) + ([w] if isinstance(w, QTableView) else [])


@pytest.mark.parametrize("cls", _clases())
def test_cada_tabla_tiene_nombre_y_foco(qtbot, nucleo, cls):
    w = _instancia(cls, nucleo)
    qtbot.addWidget(w)
    for t in _tablas(w):
        assert t.accessibleName().strip(), f"{cls.__name__}: tabla sin nombre accesible"
        assert t.focusPolicy() != Qt.FocusPolicy.NoFocus, (cls.__name__, t.accessibleName())
        assert not t.tabKeyNavigation(), (cls.__name__, t.accessibleName(), "Tab atrapado")


def test_hay_tablas_que_auditar(qtbot, nucleo):
    total = 0
    for p in _clases():
        w = _instancia(p.values[0], nucleo)
        qtbot.addWidget(w)
        total += len(_tablas(w))
    assert total >= 30, total                           # 36 el 2026-11-25


@pytest.mark.parametrize("pagina", ["circuits", "simulation", "virtual_lab"])
def test_las_tablas_de_las_tres_paginas(qtbot, nucleo, pagina):
    clase = {"circuits": "EngineeringPanel", "simulation": "SimulationPanel",
             "virtual_lab": "VirtualLabPanel"}[pagina]
    w = getattr(importlib.import_module(f"academic_core.ui.{pagina}"), clase)(nucleo)
    qtbot.addWidget(w)
    for t in _tablas(w):
        assert t.accessibleName().strip() and t.focusPolicy() != Qt.FocusPolicy.NoFocus
        assert not t.tabKeyNavigation(), t.accessibleName()


def test_el_tabulador_sale_de_una_tabla_con_datos(qtbot, nucleo):
    from PySide6.QtTest import QTest

    from academic_core.ui.ci9_lab import CalculoPanel
    w = CalculoPanel()
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    t: QTableWidget = w.tabla
    t.setRowCount(3)
    for r in range(3):
        t.setItem(r, 0, QTableWidgetItem(f"m{r}"))
        t.setItem(r, 1, QTableWidgetItem(f"{r} V"))
    t.setFocus()
    qtbot.waitUntil(t.hasFocus, timeout=2000)
    for _ in range(3 * 2 + 2):
        QTest.keyClick(w.focusWidget() or t, Qt.Key.Key_Tab)
        if not t.hasFocus():
            break
    assert not t.hasFocus(), "el tabulador se queda atrapado en la tabla"
