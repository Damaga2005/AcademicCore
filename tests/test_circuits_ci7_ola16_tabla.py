# SPDX-License-Identifier: MIT
"""CI-7 ola 16 (§17.7): la tabla de datos de la gráfica es virtual.

Antes ``PlotWidget.tabla_datos`` creaba un ``QTableWidgetItem`` por celda: con
10⁶ puntos eran 3·10⁶ objetos (medido en este contenedor: 11,1 s y 1,69 GB de
pico). Ahora la tabla es un modelo que formatea la fila cuando se pide.

Oráculo independiente: el texto de cada celda se compara con lo que sale de
leer ``a_csv`` (escrito con el módulo ``csv``) con ``csv.reader``, otro camino
que no pasa por el modelo.
"""

from __future__ import annotations

import csv
import io
import os
import random
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtWidgets import QAbstractItemView

from academic_core.ui.plot import Curva, Ejes, ModeloDatos, PlotWidget, TablaDatos


@pytest.fixture
def widget(qtbot):
    w = PlotWidget()
    qtbot.addWidget(w)
    return w


def _curva(nombre, n, semilla):
    azar = random.Random(semilla)
    puntos = tuple((Decimal(i) / 7, Decimal(azar.randint(-10**6, 10**6)) / 1000)
                   for i in range(n))
    return Curva(nombre=nombre, puntos=puntos)


def _filas_csv(widget):
    filas = list(csv.reader(io.StringIO(widget.a_csv())))
    assert filas[0] == ["x", "curva", "y"]
    return filas[1:]


@pytest.mark.parametrize("semilla", range(4))
def test_cada_celda_coincide_con_el_csv(widget, semilla):
    azar = random.Random(semilla)
    curvas = tuple(_curva(f"c{k}, «medida»" if k % 2 else f"c{k}",
                          azar.choice((0, 1, 2, 17, 300)), semilla * 10 + k)
                   for k in range(azar.randint(1, 5)))
    widget.fijar(Ejes(), curvas)
    tabla = widget.tabla_datos()
    esperado = _filas_csv(widget)
    assert tabla.rowCount() == len(esperado) == sum(len(c.puntos) for c in curvas)
    assert tabla.columnCount() == 3
    for i, fila in enumerate(esperado):
        assert [tabla.item(i, c).text() for c in range(3)] == fila


def test_fuera_de_rango_no_hay_celda(widget):
    widget.fijar(Ejes(), (_curva("a", 3, 0),))
    tabla = widget.tabla_datos()
    for f, c in ((-1, 0), (3, 0), (0, 3), (0, -1), (10**9, 1)):
        assert tabla.item(f, c) is None
        assert tabla.modelo.texto(f, c) is None


def test_curvas_vacias_y_sin_curvas(widget):
    widget.fijar(Ejes(), (Curva("vacía", ()), _curva("b", 2, 1), Curva("otra", ())))
    tabla = widget.tabla_datos()
    assert tabla.rowCount() == 2
    assert tabla.item(0, 1).text() == "b" and tabla.item(1, 1).text() == "b"
    widget.fijar(Ejes(), ())
    assert widget.tabla_datos().rowCount() == 0


def test_el_modelo_responde_a_la_vista():
    modelo = ModeloDatos((_curva("v", 5, 3),))
    assert modelo.rowCount() == 5 and modelo.columnCount() == 3
    assert modelo.rowCount(modelo.index(0, 0)) == 0     # sin hijos: es una tabla
    indice = modelo.index(4, 2)
    assert modelo.data(indice) == modelo.texto(4, 2)
    assert modelo.data(indice, Qt.ItemDataRole.AccessibleTextRole) == modelo.texto(4, 2)
    assert modelo.data(indice, Qt.ItemDataRole.EditRole) is None
    assert modelo.data(QModelIndex()) is None
    cab = [modelo.headerData(i, Qt.Orientation.Horizontal) for i in range(3)]
    assert cab == ["x", "curva", "y"]


def test_la_tabla_es_accesible_y_de_solo_lectura(widget):
    widget.fijar(Ejes(), (_curva("a", 3, 0),))
    tabla = widget.tabla_datos()
    assert isinstance(tabla, TablaDatos)
    assert tabla.accessibleName() == "Tabla de datos de la gráfica"
    assert tabla.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers


def test_un_millon_de_filas_sin_diezmar(widget, qtbot):
    n = 10**6
    puntos = tuple((Decimal(i), Decimal(i % 97)) for i in range(n))
    widget.fijar(Ejes(), (Curva("grande", puntos),))
    tabla = widget.tabla_datos()
    qtbot.addWidget(tabla)
    assert tabla.rowCount() == n                     # una fila por punto
    for i in (0, 1, 12345, n // 2, n - 1):
        assert tabla.item(i, 0).text() == str(i)
        assert tabla.item(i, 2).text() == str(i % 97)
    tabla.resize(400, 300)
    tabla.scrollToBottom()
    assert not tabla.grab().isNull()


@pytest.mark.perf
def test_construir_y_pintar_un_millon_de_filas_es_rapido(widget, qtbot):
    puntos = tuple((Decimal(i), Decimal(i % 97)) for i in range(10**6))
    widget.fijar(Ejes(), (Curva("grande", puntos),))
    t = time.perf_counter()
    tabla = widget.tabla_datos()
    construir = time.perf_counter() - t
    qtbot.addWidget(tabla)
    tabla.resize(400, 300)
    t = time.perf_counter()
    tabla.scrollToBottom()
    tabla.grab()
    pintar = time.perf_counter() - t
    assert construir < 0.2, construir
    assert pintar < 0.2, pintar


def test_la_vista_del_bode_sigue_cambiando_la_pestana(qtbot):
    from academic_core.ui.bode import BodePlot
    vista = BodePlot()
    qtbot.addWidget(vista)
    vista.pestanas.setCurrentIndex(1)
    assert isinstance(vista.pestanas.widget(1), TablaDatos)


# ---------------------------------------------------------------------------
# defecto encontrado en esta ola: el widget se añadía a su propio layout
# ---------------------------------------------------------------------------

def test_crear_la_grafica_no_da_aviso_de_layout(qtbot, qtlog):
    w = PlotWidget()
    qtbot.addWidget(w)
    avisos = [m.message for m in qtlog.records if "QLayout" in m.message]
    assert avisos == []


def test_la_lectura_del_trazador_va_debajo(qtbot):
    w = PlotWidget()
    qtbot.addWidget(w)
    w.resize(640, 400)
    w.etiqueta_lectura.setText("x = 1 · V(out) = 2")
    w.show()
    qtbot.waitExposed(w)
    geo = w.etiqueta_lectura.geometry()
    assert geo.bottom() >= w.height() - 2
    assert geo.height() < w.height() / 4
