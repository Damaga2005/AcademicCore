# SPDX-License-Identifier: MIT
"""CI-9 (ola 14): el panel de osciladores y temporizadores (§10.10).

Muestra lo que devuelve el dominio (`circuits/osciladores.py`): las filas de
diseño, la tabla de armónicos y la verificación. La UI no recalcula nada.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTabWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)


class OsciladorPanel(QWidget):
    """El oscilador: diseño, armónicos y verificación."""

    COLUMNAS = ("Magnitud", "Valor", "Unidad", "De donde sale")
    ARMONICOS_COLUMNAS = ("Armónico", "Amplitud relativa")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Oscilador y temporizador")

        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setHorizontalHeaderLabels(list(self.COLUMNAS))
        self.tabla.setAccessibleName("Oscilador: diseño")
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.armonicos = QTableWidget(0, len(self.ARMONICOS_COLUMNAS))
        self.armonicos.setHorizontalHeaderLabels(list(self.ARMONICOS_COLUMNAS))
        self.armonicos.setAccessibleName("Oscilador: armónicos")
        self.armonicos.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.armonicos.verticalHeader().hide()
        self.armonicos.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Oscilador")
        self.pestanas.addTab(self.tabla, "Diseño")
        self.pestanas.addTab(self.armonicos, "Armónicos")

        self.verificacion = QLabel("")
        self.verificacion.setWordWrap(True)
        self.verificacion.setAccessibleName("Oscilador: verificación")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Oscilador: convención")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas)
        raiz.addWidget(self.verificacion)
        raiz.addWidget(self.etiqueta)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self.tabla.setRowCount(0)
            self.armonicos.setRowCount(0)
            self.verificacion.setText("")
            self.etiqueta.setText(getattr(vista, "motivo", "") or
                                  "no se pudo diseñar el oscilador")
            return

        filas = getattr(vista, "filas", ())
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            nombre, valor, unidad, de_donde = fila
            for columna, texto in enumerate((nombre, valor, unidad, de_donde)):
                self.tabla.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))

        armonicos = getattr(vista, "armonicos", ())
        self.armonicos.setRowCount(len(armonicos))
        for indice, (orden, amplitud) in enumerate(armonicos):
            self.armonicos.setItem(indice, 0, QTableWidgetItem(str(orden)))
            self.armonicos.setItem(indice, 1, QTableWidgetItem(str(amplitud)))

        lineas = []
        for nombre, ok, detalle in getattr(vista, "verificacion", ()):
            lineas.append(f"{'✔' if ok else '✘'} {nombre}: {detalle}")
        thd = getattr(vista, "thd", None)
        if thd is not None:
            lineas.append(f"THD aproximada: {thd * 100} %")
        self.verificacion.setText("\n".join(lineas))
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "el oscilador se diseña con su fórmula y, si tiene función de "
            "transferencia de lazo, se contrasta con el motor de control")
