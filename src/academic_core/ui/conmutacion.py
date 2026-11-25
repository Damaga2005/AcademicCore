# SPDX-License-Identifier: MIT
"""CI-9: la conmutacion de un diodo por control de carga (§9.2.2).

Dos tablas ✓: los **tiempos** (el de almacenamiento ✓ y el de caida ✓) y la
**solucion paso a paso** ✓ (la carga y la corriente en cada instante ✓).

Los datos los da el motor del dominio (`circuits/control_carga` ✓); la vista
solo los muestra ✓.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class ConmutacionPanel(QWidget):
    """La conmutacion por control de carga de un diodo ✓."""

    COLUMNAS_TIEMPOS = ("Tiempo", "Valor", "De donde sale")
    COLUMNAS_PASOS = ("Instante", "Carga almacenada", "Corriente")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Conmutación por control de carga")

        self.tabla_tiempos = self._tabla(self.COLUMNAS_TIEMPOS, "Tiempos")
        self.tabla_pasos = self._tabla(self.COLUMNAS_PASOS, "Solución paso a paso")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Veredicto de la conmutación")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla_tiempos)
        raiz.addWidget(self.tabla_pasos)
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

    def fijar(self, vista) -> None:
        """Muestra la conmutacion ✓ (el informe del dominio ✓)."""
        estado = getattr(vista, "estado", "SOLVED")
        if estado != "SOLVED":
            self.tabla_tiempos.setRowCount(0)
            self.tabla_pasos.setRowCount(0)
            self.etiqueta.setText(getattr(vista, "motivo", "") or
                                  "no se pudo calcular la conmutación")
            return

        filas = (
            ("Tiempo de almacenamiento", vista.t_s,
             "τ_F·ln(1 + I_F/I_R)"),
            ("Tiempo de caída", vista.t_f,
             "ln(2)·R·C_j"),
            ("Tiempo total", vista.t_sw, "t_s + t_f"),
            ("Carga almacenada", vista.q0, "I_F·τ_F"),
        )
        self.tabla_tiempos.setRowCount(len(filas))
        for indice, (nombre, valor, origen) in enumerate(filas):
            for columna, texto in enumerate((nombre, valor, origen)):
                self.tabla_tiempos.setItem(indice, columna,
                                           QTableWidgetItem(str(texto)))

        pasos = getattr(vista, "pasos", ()) or ()
        self.tabla_pasos.setRowCount(len(pasos))
        for indice, (t, q, i) in enumerate(pasos):
            for columna, texto in enumerate((t, q, i)):
                self.tabla_pasos.setItem(indice, columna,
                                         QTableWidgetItem(str(texto)))

        verificacion = getattr(vista, "verificacion", "") or ""
        desviacion = getattr(vista, "desviacion", None)
        convencion = getattr(vista, "convencion", "")
        texto = (f"el tiempo de caida usa la convencion de {convencion}; "
                 f"el motor de transitorios {verificacion}")
        if desviacion is not None:
            texto += f" (desviacion maxima de la carga: {desviacion})"
        self.etiqueta.setText(texto)
