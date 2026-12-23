# SPDX-License-Identifier: MIT
"""Catálogo de fórmulas del Laboratorio de Física: buscar, filtrar por bloque y área, y abrir."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QSplitter, QVBoxLayout, QWidget,
)

from academic_core.domain.circuits.mathlab.trace import METODO, Trace
from academic_core.domain.circuits.physics import formulas
from academic_core.ui.latex_view import LatexStepsView

_TODOS_BLOQUES = "Todos los bloques"
_TODAS_AREAS = "Todas las áreas"


class PanelFormulas(QWidget):
    """Lista filtrable de operaciones con sus fórmulas tipografiadas.

    ``abrir(operacion)`` se emite cuando el usuario quiere cargar la operación elegida.
    """

    abrir = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar fórmula, operación o tema…")
        self.buscar.setClearButtonEnabled(True)
        self.buscar.setAccessibleName("Buscar fórmulas de física")
        self.bloque = QComboBox()
        self.bloque.setAccessibleName("Filtrar fórmulas por bloque")
        self.bloque.addItems([_TODOS_BLOQUES, *formulas.bloques()])
        self.area = QComboBox()
        self.area.setAccessibleName("Filtrar fórmulas por área")
        self.area.addItems([_TODAS_AREAS, *formulas.areas()])
        for combo in (self.bloque, self.area):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(12)
        self.cuenta = QLabel()
        self.lista = QListWidget()
        self.lista.setAccessibleName("Operaciones que cumplen el filtro")
        self.detalle = LatexStepsView(perezosa=True)
        self.detalle.setAccessibleName("Fórmulas de la operación elegida")
        self.boton_abrir = QPushButton("Abrir operación")
        self.boton_abrir.setEnabled(False)
        self._entradas: tuple = ()

        filtros = QHBoxLayout()
        filtros.addWidget(self.buscar, 2)
        filtros.addWidget(self.bloque, 1)
        filtros.addWidget(self.area, 1)
        division = QSplitter(Qt.Orientation.Horizontal)
        division.addWidget(self.lista)
        division.addWidget(self.detalle)
        division.setSizes([260, 440])
        pie = QHBoxLayout()
        pie.addWidget(self.cuenta)
        pie.addStretch(1)
        pie.addWidget(self.boton_abrir)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(filtros)
        lay.addWidget(division, 1)
        lay.addLayout(pie)

        self.buscar.textChanged.connect(self.filtrar)
        self.bloque.currentIndexChanged.connect(self.filtrar)
        self.area.currentIndexChanged.connect(self.filtrar)
        self.lista.currentRowChanged.connect(self._mostrar)
        self.lista.itemActivated.connect(lambda _item: self._abrir())
        self.boton_abrir.clicked.connect(self._abrir)
        self.filtrar()

    def operacion_actual(self) -> str:
        fila = self.lista.currentRow()
        return self._entradas[fila].operacion if 0 <= fila < len(self._entradas) else ""

    def filtrar(self, *_args) -> None:
        anterior = self.operacion_actual()
        self._entradas = formulas.filtrar(
            self.buscar.text(),
            self.bloque.currentText() if self.bloque.currentIndex() > 0 else "",
            self.area.currentText() if self.area.currentIndex() > 0 else "",
        )
        self.lista.blockSignals(True)
        self.lista.clear()
        self.lista.addItems([e.nombre for e in self._entradas])
        self.lista.blockSignals(False)
        total = len(formulas.catalogo())
        self.cuenta.setText(f"{len(self._entradas)} de {total} operaciones")
        nombres = [e.operacion for e in self._entradas]
        if anterior in nombres:
            self.lista.setCurrentRow(nombres.index(anterior))
        # Sin selección previa no se pinta nada: la vista web se crea al elegir una fila.
        self._mostrar(self.lista.currentRow())

    def _mostrar(self, fila: int) -> None:
        hay = 0 <= fila < len(self._entradas)
        self.boton_abrir.setEnabled(hay)
        if not hay:
            self.detalle.set_pasos([])
            self.detalle.texto.setPlainText("Elige una operación para ver sus fórmulas.")
            return
        entrada = self._entradas[fila]
        traza = Trace()
        traza.add(kind=METODO, rule="fisica.formulas", label=entrada.nombre,
                  before=f"{entrada.bloque} · {entrada.area}", after=entrada.operacion,
                  why="Fórmulas que aplica esta operación.",
                  latex=r"\begin{gathered}" + r" \\[4pt] ".join(entrada.latex) + r"\end{gathered}")
        self.detalle.set_pasos(list(traza.steps))

    def _abrir(self) -> None:
        if self.operacion_actual():
            self.abrir.emit(self.operacion_actual())
