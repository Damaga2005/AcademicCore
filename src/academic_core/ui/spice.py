# SPDX-License-Identifier: MIT
"""Importar un netlist SPICE (CI-5 §B.6): el diálogo pega el texto, el panel lo trae.

Como el resto de vistas, no habla con el servicio ni con el dominio: solo
devuelve el **nombre** y el **texto** que el usuario pegó, y el panel llama a
`EngineeringService.importar_spice` (que a su vez usa `spice.parse_spice`). Así
el diálogo se prueba solo y el pegamento queda en un sitio.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
)

from academic_core.ui.dialogs import DialogFrame

#: lo que se ve de ejemplo cuando la caja está vacía (no se importa solo).
EJEMPLO = ("* divisor\nV1 in 0 DC 12\nR1 in out 2k\nR2 out 0 4k\n.end\n")


class SpiceImportDialog(DialogFrame):
    """Pega un netlist SPICE, ponle un nombre al circuito y tráelo al editor."""

    def __init__(self, parent, *, nombre: str = ""):
        super().__init__(
            parent, "Importar SPICE",
            context="Pega un netlist SPICE (subconjunto de §B.6): R/C/L, fuentes, "
                    "modelos y subcircuitos. La primera línea puede ser el título. "
                    "Las órdenes que no se traen quedan anotadas en el informe.",
            primary="Importar", min_width=520)
        fila = QHBoxLayout()
        etiqueta = QLabel("Nombre")
        fila.addWidget(etiqueta)
        self.name = QLineEdit(nombre)
        self.name.setAccessibleName("Nombre del circuito")
        fila.addWidget(self.name, 1)
        self.body.addLayout(fila)
        self.text = QPlainTextEdit()
        self.text.setObjectName("Output")
        self.text.setProperty("role", "mono")
        self.text.setAccessibleName("Netlist SPICE")
        self.text.setPlaceholderText(EJEMPLO)
        self.text.setMinimumHeight(220)
        self.body.addWidget(self.text, 1)
        self.btn_paste = QPushButton("Pegar del portapapeles")
        self.btn_paste.setProperty("class", "subtle")
        self.btn_paste.setToolTip("Trae al cuadro lo que haya en el portapapeles")
        self.btn_paste.clicked.connect(self._pegar)
        self.body.addWidget(self.btn_paste)
        self.setMinimumWidth(520)

    # -- helpers -----------------------------------------------------------------
    def _pegar(self) -> None:
        self.text.setPlainText(QApplication.clipboard().text())

    def datos(self) -> tuple[str, str]:
        """Lo que el panel necesita: ``(nombre, texto)``."""
        return self.name.text().strip(), self.text.toPlainText()


__all__ = ["SpiceImportDialog", "EJEMPLO"]
