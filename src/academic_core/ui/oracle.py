# SPDX-License-Identifier: MIT
"""Punto de trabajo del circuito y contraste con ngspice (CI-5).

El motor exacto manda; ngspice es una implementación **independiente** que se
pone al lado: `compare_op` dice ``match``/``differs``/``unavailable``/
``unsupported`` y nunca cambia el resultado. El diálogo es solo una vista:
recibe el `InformeDC` y el `OracleView` ya hechos por el panel.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QPushButton, QTextEdit,
)

from academic_core.ui.dialogs import DialogFrame
from academic_core.ui.state import UiState
from academic_core.ui.theme import apply_status_style

#: estado del oráculo -> (etiqueta del sello, estado del sello).
_VEREDICTOS = {
    "match": ("Coincide con ngspice", UiState.SUCCESS),
    "differs": ("Difiere de ngspice", UiState.ERROR),
    "unavailable": ("ngspice no disponible", UiState.IDLE),
    "unsupported": ("No comparable con ngspice", UiState.IDLE),
    "error": ("ngspice falló", UiState.ERROR),
}


def linea_veredicto(veredicto) -> str:
    """El veredicto de ngspice en una línea, tal como se lee."""
    nombre = f"ngspice {veredicto.version}".strip() if veredicto.version else "ngspice"
    return {
        "match": f"{nombre}: coincide (Δ máx. {veredicto.max_abs_diff} V)",
        "differs": f"{nombre}: DIFIERE — {veredicto.detail}",
        "unavailable": "ngspice no está instalado o no se encuentra",
        "unsupported": f"no comparable: {veredicto.detail}",
    }.get(veredicto.status, f"{nombre}: {veredicto.detail}")


class OracleDialog(DialogFrame):
    """El informe del solver y el veredicto de ngspice, con «Copiar»."""

    def __init__(self, parent, informe, veredicto):
        super().__init__(
            parent, "Punto de trabajo",
            context="La solución exacta del motor y, si está, el veredicto independiente "
                    "de ngspice sobre el mismo circuito. El motor no se ajusta nunca a "
                    "ngspice: solo se comparan.",
            primary="Cerrar", secondary=None, min_width=520)
        titulo, estado = _VEREDICTOS.get(veredicto.status, ("Sin veredicto", UiState.IDLE))
        self.seal = QLabel(titulo)
        self.seal.setAccessibleName(f"Contraste: {titulo}")
        apply_status_style(self.seal, estado)
        self.body.addWidget(self.seal)
        self.text = QTextEdit(readOnly=True)
        self.text.setObjectName("Output")
        self.text.setProperty("role", "mono")
        self.text.setAccessibleName("Punto de trabajo")
        # CI-16 A14: el resultado se recorre con el cursor de teclado, no solo con el ratón
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                          | Qt.TextInteractionFlag.TextSelectableByKeyboard)
        self.text.setPlainText(f"{informe.texto()}\n{linea_veredicto(veredicto)}")
        self.body.addWidget(self.text, 1)
        row = QHBoxLayout()
        self.btn_copy = QPushButton("Copiar")
        self.btn_copy.setProperty("class", "subtle")
        self.btn_copy.setToolTip("Copiar el punto de trabajo al portapapeles")
        self.btn_copy.clicked.connect(self._copiar)
        row.addWidget(self.btn_copy)
        row.addStretch(1)
        self.body.addLayout(row)

    def _copiar(self) -> None:
        QApplication.clipboard().setText(self.text.toPlainText())


__all__ = ["OracleDialog", "linea_veredicto"]
