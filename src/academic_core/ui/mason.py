# SPDX-License-Identifier: MIT
"""CI-7: la regla de Mason en la vista (CI-CT-15).

Los terminos de la regla: los **caminos directos** con su ganancia y su
cofactor, los **lazos** con su ganancia, y el resultado ``T = Σ P_k·Δ_k / Δ`` ✓.

La vista es una tabla ✓: lo que el dominio enumera, aqui se enseña ✓ (el
dominio no se toca ✓).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from academic_core.ui.dialogs import DialogFrame


class MasonPanel(QWidget):
    """Los terminos de Mason en tablas ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Regla de Mason")

        self.etiqueta_resultado = QLabel("")
        self.etiqueta_resultado.setWordWrap(True)
        self.etiqueta_resultado.setAccessibleName("Resultado de Mason")

        self.tabla_caminos = self._tabla(("Camino", "Ganancia", "Cofactor Δ_k"))
        self.tabla_caminos.setAccessibleName("Caminos directos de Mason")
        self.tabla_lazos = self._tabla(("Lazo", "Ganancia"))
        self.tabla_lazos.setAccessibleName("Lazos de Mason")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.etiqueta_resultado)
        raiz.addWidget(QLabel("Caminos directos:"))
        raiz.addWidget(self.tabla_caminos)
        raiz.addWidget(QLabel("Lazos:"))
        raiz.addWidget(self.tabla_lazos)

    @staticmethod
    def _tabla(columnas) -> QTableWidget:
        tabla = QTableWidget(0, len(columnas))
        tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        tabla.setHorizontalHeaderLabels(list(columnas))
        tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tabla.verticalHeader().hide()
        tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        return tabla

    def fijar(self, terminos: dict) -> None:
        """Muestra los terminos que da el dominio ✓."""
        caminos = terminos.get("caminos", ()) or ()
        lazos = terminos.get("lazos", ()) or ()
        self.tabla_caminos.setRowCount(len(caminos))
        for indice, camino in enumerate(caminos):
            valores = (" → ".join(str(n) for n in camino.get("nodos", ())),
                       str(camino.get("ganancia", "")),
                       str(camino.get("cofactor", "")))
            for columna, texto in enumerate(valores):
                self.tabla_caminos.setItem(indice, columna, QTableWidgetItem(texto))
        self.tabla_lazos.setRowCount(len(lazos))
        for indice, lazo in enumerate(lazos):
            valores = (" → ".join(str(n) for n in lazo.get("nodos", ())),
                       str(lazo.get("ganancia", "")))
            for columna, texto in enumerate(valores):
                self.tabla_lazos.setItem(indice, columna, QTableWidgetItem(texto))
        self.etiqueta_resultado.setText(
            f"Δ = {terminos.get('delta', '')} · "
            f"numerador = {terminos.get('numerador', '')} · "
            f"T = {terminos.get('funcion', '')}")


class MasonDialog(DialogFrame):
    """El diálogo de la regla de Mason ✓."""

    def __init__(self, parent, vista):
        super().__init__(
            parent, "Regla de Mason",
            context="Los caminos directos, los lazos y el resultado T = Σ P_k·Δ_k / Δ "
                    "del grafo de flujo de señal del circuito (CI-CT-15).",
            primary="Cerrar", secondary=None, min_width=680)
        self.vista = vista
        self.panel = MasonPanel()
        terminos = getattr(vista, "terminos", None)
        if terminos:
            self.panel.fijar(terminos)
        else:
            self.panel.etiqueta_resultado.setText(
                getattr(vista, "motivo", "") or "sin términos")
        self.body.addWidget(self.panel)
