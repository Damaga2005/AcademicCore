# SPDX-License-Identifier: MIT
"""Pestaña «Corregir desarrollo»: el alumno rellena los pasos y se le señala el primer error."""

from __future__ import annotations

import json
from typing import Callable

from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from academic_core.domain.circuits.physics import corrector_procedimiento as corrector
from academic_core.errors import AcademicCoreError


class PanelCorrector(QWidget):
    """``peticion`` devuelve (operación, texto JSON de datos) de lo que hay elegido arriba."""

    def __init__(self, peticion: Callable[[], tuple[str, str]], parent=None):
        super().__init__(parent)
        self._peticion = peticion
        ayuda = QLabel("Pide la plantilla, rellena cada «valor» (y, si quieres, «expresion») y corrige.")
        ayuda.setWordWrap(True)
        self.editor = QPlainTextEdit()
        self.editor.setAccessibleName("Pasos del desarrollo en formato JSON")
        self.informe = QPlainTextEdit()
        self.informe.setReadOnly(True)
        self.informe.setAccessibleName("Informe de corrección del desarrollo")
        self.boton_plantilla = QPushButton("Crear plantilla")
        self.boton_corregir = QPushButton("Corregir")
        botones = QHBoxLayout()
        botones.addWidget(self.boton_plantilla)
        botones.addWidget(self.boton_corregir)
        botones.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(ayuda)
        lay.addLayout(botones)
        lay.addWidget(self.editor, 1)
        lay.addWidget(self.informe, 1)
        self.boton_plantilla.clicked.connect(self.crear_plantilla)
        self.boton_corregir.clicked.connect(self.corregir)

    def crear_plantilla(self) -> None:
        self._intentar(lambda op, datos: self.editor.setPlainText(
            json.dumps(corrector.plantilla(op, datos), indent=2, ensure_ascii=False)))

    def corregir(self) -> None:
        def hacer(op, datos):
            escritos = [p for p in json.loads(self.editor.toPlainText() or "[]")
                        if not (isinstance(p, dict) and p.get("valor") is None)]
            self.informe.setPlainText(corrector.corregir_procedimiento(op, datos, escritos).texto())

        self._intentar(hacer)

    def _intentar(self, accion) -> None:
        self.informe.clear()
        try:
            operacion, texto = self._peticion()
            accion(operacion, json.loads(texto or "{}"))
        except (AcademicCoreError, ValueError, TypeError, KeyError) as exc:
            self.informe.setPlainText(str(exc))
