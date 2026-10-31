# SPDX-License-Identifier: MIT
"""Salidas del circuito (CI-4 §7.9): BOM, netlist con jerarquía e informe de práctica.

El diálogo es una vista: recibe los **textos ya hechos** por el panel (el único
que habla con el servicio) y, si este le inyecta ``exportar``, guarda el que esté
a la vista. No tiene lógica de dominio ni de E/S: se prueba solo.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QPushButton, QTabWidget, QTextEdit,
)

from academic_core.ui.dialogs import DialogFrame

#: clave -> título de la pestaña, en el orden en que se muestran.
SALIDAS = (("bom", "Lista de materiales"), ("netlist", "Netlist"),
           ("informe", "Informe"), ("spice", "Netlist SPICE"),
           ("arbol", "Árbol"), ("circuitikz", "LaTeX (circuitikz)"))


class OutputsDialog(DialogFrame):
    """Las vistas de texto del circuito, con «Copiar» y «Exportar…»."""

    def __init__(self, parent, textos: dict, *, exportar=None):
        super().__init__(
            parent, "Salidas del circuito",
            context="Lista de materiales, netlist con jerarquía, informe de práctica, "
                    "netlist SPICE (§B.6), árbol de la jerarquía y el esquema en LaTeX.",
            primary="Cerrar", secondary=None)
        self.exportar = exportar
        self._claves = [clave for clave, _ in SALIDAS]
        self.tabs = QTabWidget()
        self.texts: dict[str, QTextEdit] = {}
        for clave, titulo in SALIDAS:
            edit = QTextEdit(readOnly=True)
            edit.setObjectName("Output")
            edit.setProperty("role", "mono")
            edit.setAccessibleName(titulo)
            edit.setPlainText(textos.get(clave, ""))
            self.tabs.addTab(edit, titulo)
            self.texts[clave] = edit
        self.body.addWidget(self.tabs)

        row = QHBoxLayout()
        self.btn_copy = QPushButton("Copiar")
        self.btn_copy.setProperty("class", "subtle")
        self.btn_copy.setToolTip("Copiar a la vista a la que está pegado el portapapeles")
        self.btn_export = QPushButton("Exportar…")
        self.btn_export.setProperty("class", "subtle")
        self.btn_export.setEnabled(exportar is not None)
        self.btn_copy.clicked.connect(self._copiar)
        self.btn_export.clicked.connect(self._exportar)
        row.addWidget(self.btn_copy)
        row.addWidget(self.btn_export)
        row.addStretch(1)
        self.body.addLayout(row)

    # -- helpers -----------------------------------------------------------------
    def clave(self) -> str:
        """La clave de la pestaña a la vista (``bom``, ``netlist`` o ``informe``)."""
        return self._claves[self.tabs.currentIndex()]

    def texto(self) -> str:
        return self.texts[self.clave()].toPlainText()

    # -- actions -----------------------------------------------------------------
    def _copiar(self) -> None:
        QApplication.clipboard().setText(self.texto())

    def _exportar(self) -> None:
        if self.exportar is not None:
            self.exportar(self.clave(), self.texto())
