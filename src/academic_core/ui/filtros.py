# SPDX-License-Identifier: MIT
"""CI-9 (olas 13 y 16–20): el panel del filtro activo (§10.11).

Muestra lo que devuelve el dominio (`circuits/filtros.py`): la tabla de
diseño con componentes y etapas, el Bode muestreado y la verificación (con la
del MNA del circuito) y las sensibilidades de cada componente. Vale para las
cinco respuestas. La UI no recalcula nada: solo da formato a `filas`, `bode`,
`sensibilidades`, `verificacion`, `metricas` y `convencion`.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTabWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)


class FiltroPanel(QWidget):
    """El filtro: diseño por etapas, Bode, escalón y verificación."""

    COLUMNAS = ("Magnitud", "Valor", "Unidad", "De donde sale")
    BODE_COLUMNAS = ("Frecuencia (Hz)", "|H| (dB)", "Fase (°)",
                     "Retardo (s)")
    SENS_COLUMNAS = ("Etapa", "Componente", "S^ω0", "S^Q")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Filtro activo")

        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla.setHorizontalHeaderLabels(list(self.COLUMNAS))
        self.tabla.setAccessibleName("Filtro: diseño")
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.bode = QTableWidget(0, len(self.BODE_COLUMNAS))
        self.bode.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.bode.setHorizontalHeaderLabels(list(self.BODE_COLUMNAS))
        self.bode.setAccessibleName("Filtro: Bode")
        self.bode.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bode.verticalHeader().hide()
        self.bode.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Filtro")
        self.pestanas.addTab(self.tabla, "Diseño")
        self.pestanas.addTab(self.bode, "Bode y retardo")

        self.sensibilidad = QTableWidget(0, len(self.SENS_COLUMNAS))
        self.sensibilidad.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.sensibilidad.setHorizontalHeaderLabels(list(self.SENS_COLUMNAS))
        self.sensibilidad.setAccessibleName("Filtro: sensibilidades")
        self.sensibilidad.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sensibilidad.verticalHeader().hide()
        self.sensibilidad.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.pestanas.addTab(self.sensibilidad, "Sensibilidad")

        self.verificacion = QLabel("")
        self.verificacion.setWordWrap(True)
        self.verificacion.setAccessibleName("Filtro: verificación")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Filtro: convención y escalón")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas)
        raiz.addWidget(self.verificacion)
        raiz.addWidget(self.etiqueta)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self.tabla.setRowCount(0)
            self.bode.setRowCount(0)
            self.sensibilidad.setRowCount(0)
            self.verificacion.setText("")
            self.etiqueta.setText(getattr(vista, "motivo", "") or
                                  "no se pudo diseñar el filtro")
            return

        filas = getattr(vista, "filas", ())
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            nombre, valor, unidad, de_donde = fila
            for columna, texto in enumerate((nombre, valor, unidad, de_donde)):
                self.tabla.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))

        puntos = getattr(vista, "bode", ())
        self.bode.setRowCount(len(puntos))
        for indice, punto in enumerate(puntos):
            valores = (
                getattr(punto, "frecuencia", ""),
                getattr(punto, "magnitud_db", ""),
                getattr(punto, "fase_deg", ""),
                getattr(punto, "retardo_s", ""),
            )
            for columna, texto in enumerate(valores):
                self.bode.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))

        sens = getattr(vista, "sensibilidades", ())
        self.sensibilidad.setRowCount(len(sens))
        for indice, s in enumerate(sens):
            for columna, texto in enumerate((s.etapa, s.componente, s.s_w0,
                                             "" if s.s_q is None else s.s_q)):
                self.sensibilidad.setItem(indice, columna,
                                          QTableWidgetItem(str(texto)))

        lineas = []
        for nombre, ok, detalle in getattr(vista, "verificacion", ()):
            lineas.append(f"{'✔' if ok else '✘'} {nombre}: {detalle}")
        metricas = getattr(vista, "metricas", None)
        if metricas is not None:
            if getattr(metricas, "sobreimpulso_pct", None) is None:
                motivo = getattr(metricas, "motivo", "") or "motor de control"
                if motivo.startswith("no aplica"):
                    lineas.append(f"Escalón: {motivo}")
                else:
                    lineas.append(f"Escalón: no disponible — {motivo}")
            else:
                lineas.append(
                    "Escalón: sobreimpulso = "
                    f"{metricas.sobreimpulso_pct} %; "
                    f"subida = {metricas.tiempo_subida} s; "
                    f"asentamiento = {metricas.tiempo_asentamiento} s")
        self.verificacion.setText("\n".join(lineas))
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "el filtro se sintetiza por polos y se realiza con Sallen-Key, "
            "MFB o RC; el Bode y el escalón los calcula el motor de control")
