# SPDX-License-Identifier: MIT
"""CI-9 (ola 12): el panel de la compensación del lazo (10.8).

Muestra la red que devuelve el dominio (`circuits/compensacion.py`): la tabla
de componentes y magnitudes con su procedencia, el margen de fase y la
verificación analítica frente a Bode. La UI no recalcula nada: solo da
formato a `filas`, `verificacion` y `convencion`.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class CompensacionPanel(QWidget):
    """La red compensada: componentes, márgenes y verificación."""

    COLUMNAS = ("Magnitud", "Valor", "Unidad", "De donde sale")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Compensación del lazo")
        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla.setHorizontalHeaderLabels(list(self.COLUMNAS))
        self.tabla.setAccessibleName("Compensación: magnitudes")
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.verificacion = QLabel("")
        self.verificacion.setWordWrap(True)
        self.verificacion.setAccessibleName("Compensación: verificación")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Compensación: convención")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla)
        raiz.addWidget(self.verificacion)
        raiz.addWidget(self.etiqueta)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self.tabla.setRowCount(0)
            self.verificacion.setText("")
            self.etiqueta.setText(getattr(vista, "motivo", "") or
                                  "no se pudo diseñar la compensación")
            return
        filas = getattr(vista, "filas", ())
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            nombre, valor, unidad, de_donde = fila
            for columna, texto in enumerate((nombre, valor, unidad, de_donde)):
                self.tabla.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))
        lineas = []
        for nombre, ok, detalle in getattr(vista, "verificacion", ()):
            lineas.append(f"{'✔' if ok else '✘'} {nombre}: {detalle}")
        self.verificacion.setText("\n".join(lineas))
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "la red compensa el lazo del 10.8; el MF se lee en |T|=1 y se "
            "contrasta con el motor de márgenes")
