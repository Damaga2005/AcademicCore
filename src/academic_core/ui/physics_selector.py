# SPDX-License-Identifier: MIT
"""Elegir una operación de Física: desplegable con nombres legibles y buscador global.

El valor de cada elemento sigue siendo el identificador de la operación (``currentText``);
solo cambia lo que se pinta.
"""

from __future__ import annotations

import unicodedata

from PySide6.QtCore import QStringListModel, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QCompleter, QLineEdit, QStyle, QStyledItemDelegate, QStyleOptionComboBox, QStylePainter,
)

from academic_core.domain.circuits.physics import formulas
from academic_core.ui.physics_formulario import nombre_de


def _plano(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.casefold()) if not unicodedata.combining(c))


class _DelegadoNombre(QStyledItemDelegate):
    def displayText(self, value, locale) -> str:  # noqa: N802 - Qt override
        return nombre_de(str(value))


class ComboOperacion(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setItemDelegate(_DelegadoNombre(self))
        self.setMaxVisibleItems(18)
        self.currentTextChanged.connect(self.setToolTip)

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QStylePainter(self)
        opcion = QStyleOptionComboBox()
        self.initStyleOption(opcion)
        if opcion.currentText:
            opcion.currentText = nombre_de(opcion.currentText)
        pintor.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opcion)
        pintor.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opcion)


class Buscador(QLineEdit):
    """Busca entre todas las operaciones por nombre, bloque, área o fórmula."""

    elegida = Signal(str)
    MAX = 40

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText("Buscar operación…  (Ctrl+F)")
        self.setClearButtonEnabled(True)
        self.setAccessibleName("Buscar operación de física")
        self._ops: list[str] = []
        self._modelo = QStringListModel(self)
        self._completer = QCompleter(self._modelo, self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self._completer.setMaxVisibleItems(12)
        self._completer.setWidget(self)
        self._completer.activated[str].connect(self._activada)
        self.textEdited.connect(self._sugerir)
        self.returnPressed.connect(self._primera)

    def resultados(self, texto: str) -> list[str]:
        if not texto.strip():
            return []
        palabras = _plano(texto).split()
        entradas = formulas.filtrar(texto)  # ya ignora las tildes
        # primero las que coinciden en el nombre; las que solo coinciden en la fórmula, detrás
        entradas = sorted(entradas, key=lambda e: not all(p in _plano(e.nombre) for p in palabras))
        return [e.operacion for e in entradas[: self.MAX]]

    def _sugerir(self, texto: str) -> None:
        self._ops = self.resultados(texto)
        self._modelo.setStringList([nombre_de(o) for o in self._ops])
        if self._ops:
            self._completer.complete()
        else:
            self._completer.popup().hide()

    def _activada(self, nombre: str) -> None:
        for op in self._ops:
            if nombre_de(op) == nombre:
                self._elegir(op)
                return

    def _primera(self) -> None:
        ops = self.resultados(self.text())
        if ops:
            self._elegir(ops[0])

    def _elegir(self, op: str) -> None:
        self._completer.popup().hide()
        self.clear()
        self.elegida.emit(op)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.key() == Qt.Key.Key_Escape:
            self.clear()
        super().keyPressEvent(event)
