# SPDX-License-Identifier: MIT
"""CI-9: el punto de trabajo y la pequena senal de los transistores.

Dos tablas ✓: los **dispositivos** con su zona de trabajo y sus parametros
incrementales ✓, y las **tensiones de continua** de cada nodo ✓.

Los datos los da el motor certificado (`ac.small_signal` ✓); la vista solo los
muestra ✓.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class PuntoQPanel(QWidget):
    """El punto Q del circuito y los modelos incrementales ✓."""

    COLUMNAS_DISP = ("Elemento", "Tipo", "Zona", "V", "V", "I", "gm", "r")
    COLUMNAS_NODOS = ("Nodo", "V en continua")
    COLUMNAS_ETAPA = ("Elemento", "Tipo", "r de entrada", "gm",
                      "r de salida")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Punto de trabajo")

        self.tabla_dispositivos = self._tabla(self.COLUMNAS_DISP, "Dispositivos")
        self.tabla_nodos = self._tabla(self.COLUMNAS_NODOS, "Tensiones de continua")
        self.tabla_etapa = self._tabla(self.COLUMNAS_ETAPA, "Respuesta de la etapa")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Estado del punto de trabajo")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla_dispositivos)
        raiz.addWidget(self.tabla_nodos)
        raiz.addWidget(self.tabla_etapa)
        raiz.addWidget(self.etiqueta)

    @staticmethod
    def _tabla(columnas, nombre) -> QTableWidget:
        tabla = QTableWidget(0, len(columnas))
        tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        tabla.setHorizontalHeaderLabels(list(columnas))
        tabla.setAccessibleName(nombre)
        tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tabla.verticalHeader().hide()
        tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        return tabla

    def fijar(self, vista, etapa=None) -> None:
        """Muestra el punto de trabajo ✓ (el informe del dominio ✓).

        ``etapa`` es el informe de la respuesta en frecuencia ✓ (una tabla mas ✓).
        """
        dispositivos = getattr(vista, "dispositivos", ()) or ()
        self.tabla_dispositivos.setRowCount(len(dispositivos))
        for indice, fila in enumerate(dispositivos):
            for columna, texto in enumerate(fila):
                self.tabla_dispositivos.setItem(
                    indice, columna, QTableWidgetItem(str(texto)))
        nodos = getattr(vista, "nodos", ()) or ()
        self.tabla_nodos.setRowCount(len(nodos))
        for indice, (nodo, tension) in enumerate(nodos):
            self.tabla_nodos.setItem(indice, 0, QTableWidgetItem(str(nodo)))
            self.tabla_nodos.setItem(indice, 1, QTableWidgetItem(str(tension)))
        limites = "\n".join(getattr(vista, "limites", ()) or ())
        if etapa is None:
            motivo = getattr(vista, "motivo", "")
            texto = motivo if motivo else "punto de trabajo y parametros incrementales"
            self.etiqueta.setText(texto + ("\n" + limites if limites else ""))
            return
        if getattr(etapa, "estado", "SOLVED") != "SOLVED":
            self.etiqueta.setText(getattr(etapa, "motivo", "") or "sin respuesta")
        else:
            self.etiqueta.setText(
                f"ganancia de la etapa: {etapa.ganancia_db} dB "
                f"({etapa.fase_grados}°) a {etapa.frecuencia}")
        filas = getattr(etapa, "dispositivos", ()) or ()
        self.tabla_etapa.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            for columna, texto in enumerate(fila):
                self.tabla_etapa.setItem(indice, columna,
                                         QTableWidgetItem(str(texto)))
