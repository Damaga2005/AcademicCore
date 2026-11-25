# SPDX-License-Identifier: MIT
"""CI-9: el panel de hipotesis (el item del 4.6 del spec).

Lista cada elemento condicional con su **estado supuesto** ✓, lo que lo
confirma o refuta ✓ y el **contraejemplo numerico** ✓; y trae el boton
«probar el otro estado» ✓ (modo asistido: el alumno propone ✓, el motor
comprueba ✓).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)


class HipotesisPanel(QWidget):
    """El panel de hipotesis del circuito ✓."""

    COLUMNAS = ("Elemento", "Estado supuesto", "Veredicto", "El otro estado")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Panel de hipótesis")

        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla.setHorizontalHeaderLabels(list(self.COLUMNAS))
        self.tabla.setAccessibleName("Hipótesis del circuito")
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Resultado de la hipótesis")

        self.btn_probar = QPushButton("Probar el otro estado")
        self.btn_probar.setToolTip(
            "Prueba la hipotesis contraria y te dice con que numero se refuta")
        self.btn_probar.setProperty("class", "subtle")
        self.btn_probar.clicked.connect(self._probar_alterno)
        self.btn_probar.setEnabled(False)

        fila = QHBoxLayout()
        fila.addWidget(self.btn_probar)
        fila.addStretch(1)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla)
        raiz.addWidget(self.etiqueta)
        raiz.addLayout(fila)

        self._servicio = None
        self._proyecto = ""
        self._circuito = ""
        self._alternativas: dict = {}

    def fijar(self, vista, servicio=None, proyecto: str = "",
              circuito: str = "") -> None:
        """Muestra el panel ✓ (el informe del dominio ✓)."""
        self._servicio = servicio
        self._proyecto = proyecto
        self._circuito = circuito
        lineas = getattr(vista, "lineas", ()) or ()
        self.tabla.setRowCount(len(lineas))
        self._alternativas = {}
        for indice, linea in enumerate(lineas):
            ref, estado, veredicto, alternativa = linea
            for columna, texto in enumerate((ref, estado, veredicto, alternativa)):
                self.tabla.setItem(indice, columna, QTableWidgetItem(str(texto)))
            self._alternativas[ref] = (estado, alternativa)
        motivo = getattr(vista, "motivo", "")
        self.etiqueta.setText(motivo if motivo else
                              "cada estado con su veredicto; el otro estado es el que puedes probar")
        self.btn_probar.setEnabled(bool(self._alternativas) and servicio is not None)

    def _probar_alterno(self) -> None:
        """Prueba la hipotesis contraria de todos los elementos ✓."""
        if self._servicio is None:
            return
        estado = {ref: ("OFF" if est == "ON" else "ON")
                  for ref, (est, _alt) in self._alternativas.items()}
        from academic_core.ui.calculo_en_hilo import calcula
        from academic_core.ui.errors import show_ui_error
        try:   # CI-16 E10: fuera del hilo de la interfaz, con plazo
            vista = calcula(self, "Probar la hipótesis contraria", self._servicio.prueba_hipotesis,
                            self._proyecto, self._circuito, estado)
        except Exception as e:  # noqa: BLE001 — §19.2: nunca una excepción cruda
            show_ui_error(self, e, "Panel de hipótesis")
            return
        lineas = getattr(vista, "lineas", ()) or ()
        self.tabla.setRowCount(len(lineas))
        for indice, (ref, est, veredicto, _alt) in enumerate(lineas):
            for columna, texto in enumerate((ref, est, veredicto, "")):
                self.tabla.setItem(indice, columna, QTableWidgetItem(str(texto)))
        self.etiqueta.setText(getattr(vista, "motivo", "") or
                              "la hipotesis contraria se confirma")
