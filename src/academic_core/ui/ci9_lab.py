# SPDX-License-Identifier: MIT
"""CI-9 (olas 32–36): el panel de los cálculos de dispositivos y analógico.

Enseña una `CalculoView` (de `application.ci9_lab`): la tabla de magnitudes,
las comprobaciones con su «sí/no» y su detalle, los pasos, la convención y
los avisos, y el diagrama de bandas (SVG calculado) cuando lo hay. La vista
no calcula nada.
"""

from __future__ import annotations

from PySide6.QtCore import QByteArray
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)


def _tabla(columnas: tuple, nombre: str) -> QTableWidget:
    t = QTableWidget(0, len(columnas))
    t.setHorizontalHeaderLabels(list(columnas))
    t.setAccessibleName(nombre)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.verticalHeader().hide()
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return t


class CalculoPanel(QWidget):
    """Magnitudes, comprobaciones, pasos y, si lo hay, el diagrama de bandas."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Cálculo de dispositivos y analógico")
        self.titulo = QLabel("")
        self.titulo.setAccessibleName("Cálculo: título")
        self.tabla = _tabla(("Magnitud", "Valor"), "Cálculo: magnitudes")
        self.chequeos = _tabla(("Comprobación", "Cumple", "Detalle"), "Cálculo: comprobaciones")
        self.pasos = QTextEdit()
        self.pasos.setReadOnly(True)
        self.pasos.setAccessibleName("Cálculo: pasos")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Cálculo: convención y avisos")
        self.svg = None
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        for w in (self.titulo, self.tabla, self.chequeos, self.pasos, self.etiqueta):
            raiz.addWidget(w)
        self._raiz = raiz

    def fijar(self, vista) -> None:
        self.titulo.setText(getattr(vista, "titulo", ""))
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self.tabla.setRowCount(0)
            self.chequeos.setRowCount(0)
            self.pasos.setPlainText("")
            self.etiqueta.setText(getattr(vista, "motivo", "") or "no se pudo calcular")
            return
        filas = getattr(vista, "filas", ())
        self.tabla.setRowCount(len(filas))
        for i, (nombre, valor) in enumerate(filas):
            self.tabla.setItem(i, 0, QTableWidgetItem(str(nombre)))
            self.tabla.setItem(i, 1, QTableWidgetItem(str(valor)))
        chequeos = getattr(vista, "verificacion", ())
        self.chequeos.setRowCount(len(chequeos))
        for i, (nombre, ok, detalle) in enumerate(chequeos):
            self.chequeos.setItem(i, 0, QTableWidgetItem(str(nombre)))
            self.chequeos.setItem(i, 1, QTableWidgetItem("sí" if ok else "no"))
            self.chequeos.setItem(i, 2, QTableWidgetItem(str(detalle)))
        self.pasos.setPlainText("\n".join(getattr(vista, "pasos", ())))
        texto = getattr(vista, "convencion", "")
        avisos = getattr(vista, "avisos", ())
        if avisos:
            texto += ("\n" if texto else "") + "Avisos: " + "; ".join(str(a) for a in avisos)
        if getattr(vista, "motivo", ""):
            texto += ("\n" if texto else "") + vista.motivo
        self.etiqueta.setText(texto)
        svg = getattr(vista, "svg", "")
        if svg:
            from PySide6.QtSvgWidgets import QSvgWidget
            if self.svg is None:
                self.svg = QSvgWidget()
                self.svg.setAccessibleName("Diagrama de bandas")
                self.svg.setMinimumHeight(260)
                self._raiz.addWidget(self.svg)
            self.svg.load(QByteArray(svg.encode("utf-8")))
            self.svg.show()
        elif self.svg is not None:
            self.svg.hide()
