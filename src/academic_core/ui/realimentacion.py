# SPDX-License-Identifier: MIT
"""CI-9 (ola 10): el panel de la realimentacion negativa (10.7).

Muestra el lazo en su forma de bloques: la topologia clasificada, `T`, `Af`
frente a `1/beta` con su error, la desensibilizacion (que es tambien la
reduccion de distorsion y ruido interno) y las impedancias y el ancho de
banda con su factor `(1+T)`.

Los datos los da el dominio (`circuits/realimentacion.py`); la vista solo los
ensena.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class RealimentacionPanel(QWidget):
    """El lazo: la topologia, las ganancias, el error y las impedancias."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Realimentación")
        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla.setHorizontalHeaderLabels(list(self.COLUMNAS))
        self.tabla.setAccessibleName("Realimentación: magnitudes")
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Realimentación: veredicto")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla)
        raiz.addWidget(self.etiqueta)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self.tabla.setRowCount(0)
            self.etiqueta.setText(getattr(vista, "motivo", "") or
                                  "no se pudo calcular la realimentación")
            return
        filas = (
            ("Topología", getattr(vista, "nombre", "") or vista.topologia,
             "muestreo y mezcla del lazo"),
            ("Ganancia del amplificador A", vista.a, "dato"),
            ("Realimentación β", vista.beta, "dato"),
            ("Ganancia de lazo T = Aβ", vista.t, "T = A·β"),
            ("Ganancia realimentada Af", vista.af, "Af = A/(1 + T)"),
            ("Ganancia ideal 1/β", vista.af_ideal, "1/β"),
            ("Error frente a 1/β", vista.error, "|Af − 1/β|/|1/β|"),
            ("Desensibilización 1/(1+T)", vista.sensibilidad,
             "también reduce distorsión y ruido interno"),
            ("Impedancia de entrada Rif", vista.rif, "×(1+T) o ÷(1+T)"),
            ("Impedancia de salida Rof", vista.rof, "×(1+T) o ÷(1+T)"),
            ("Ancho de banda BWf", vista.bw_f, "BW·(1+T), con A de un polo"),
        )
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            for columna, texto in enumerate(fila):
                self.tabla.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "Af = A/(1 + Aβ); el error interno se reduce por 1/(1+T)")
