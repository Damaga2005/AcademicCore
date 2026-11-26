# SPDX-License-Identifier: MIT
"""CI-9: la conmutacion de un BJT por control de carga (§9.4.1).

Dos tablas ✓: los **cuatro tiempos** (retardo ✓, subida ✓, almacenamiento ✓ y
caida ✓) y la **carga de base** de cada fase ✓ (paso a paso ✓).

Los datos los da el motor del dominio (`circuits/control_carga` ✓); la vista
solo los muestra ✓.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class ConmutacionBJTPanel(QWidget):
    """La conmutacion por control de carga de un transistor bipolar ✓."""

    COLUMNAS_TIEMPOS = ("Tiempo", "Valor", "De donde sale")
    COLUMNAS_CARGA = ("Fase", "Instante desde el inicio de la fase",
                      "Carga de base", "Corriente de colector")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Conmutación del transistor bipolar")

        self.tabla_tiempos = self._tabla(self.COLUMNAS_TIEMPOS, "Tiempos")
        self.tabla_carga = self._tabla(self.COLUMNAS_CARGA, "Carga de base")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Veredicto de la conmutación del BJT")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla_tiempos)
        raiz.addWidget(self.tabla_carga)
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
        """Muestra la conmutacion del BJT ✓ (el informe del dominio ✓)."""
        estado = getattr(vista, "estado", "SOLVED")
        if estado != "SOLVED":
            self.tabla_tiempos.setRowCount(0)
            self.tabla_carga.setRowCount(0)
            self.etiqueta.setText(getattr(vista, "motivo", "") or
                                  "no se pudo calcular la conmutación")
            return

        filas = (
            ("Tiempo de retardo", vista.td,
             "R_B·C_be·ln[V_I/(V_I − V_BE(on))]"),
            ("Tiempo de subida", vista.tr,
             "τ_B·ln[(β·I_B1 − 0,1·I_CS)/(β·I_B1 − 0,9·I_CS)]"),
            ("Tiempo de almacenamiento", vista.ts,
             "τ_B·ln[(I_B1 + I_B2)/(I_CS/β + I_B2)]"),
            ("Tiempo de caída", vista.tf,
             "τ_B·ln[(I_CS/β + I_B2)/(0,1·I_CS/β + I_B2)]"),
            ("Constante de la base", vista.tau_b, "τ_B = β·τ_F"),
            ("Carga en saturación", vista.q_sat, "Q_sat = τ_F·I_CS"),
            ("Carga sobrante", vista.q_x, "Q_x = Q_on − Q_sat"),
        )
        self.tabla_tiempos.setRowCount(len(filas))
        for indice, (nombre, valor, origen) in enumerate(filas):
            for columna, texto in enumerate((nombre, valor, origen)):
                self.tabla_tiempos.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))

        pasos = getattr(vista, "pasos", ()) or ()
        self.tabla_carga.setRowCount(len(pasos))
        for indice, (fase, t, q, i) in enumerate(pasos):
            for columna, texto in enumerate((fase, t, q, i)):
                self.tabla_carga.setItem(indice, columna,
                                         QTableWidgetItem(str(texto)))

        verificacion = getattr(vista, "verificacion", "") or ""
        desviacion = getattr(vista, "desviacion", None)
        subida = getattr(vista, "convencion_subida", "")
        caida = getattr(vista, "convencion_caida", "")
        texto = (f"la subida usa la convención de {subida} y la caída la de "
                 f"{caida}; el motor de transitorios da «{verificacion}»")
        if desviacion is not None:
            texto += f" (desviación máxima de los cuatro tiempos: {desviacion})"
        self.etiqueta.setText(texto)
