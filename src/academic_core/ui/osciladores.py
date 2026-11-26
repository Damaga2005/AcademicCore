# SPDX-License-Identifier: MIT
"""CI-9 (ola 14): el panel de osciladores y temporizadores (§10.10).

Muestra lo que devuelve el dominio (`circuits/osciladores.py`): las filas de
diseño, la tabla de armónicos y la verificación. La UI no recalcula nada.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTabWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)


class OsciladorPanel(QWidget):
    """El oscilador: diseño, armónicos y verificación."""

    COLUMNAS = ("Magnitud", "Valor", "Unidad", "De donde sale")
    ARMONICOS_COLUMNAS = ("Armónico", "Amplitud relativa")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Oscilador y temporizador")

        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla.setHorizontalHeaderLabels(list(self.COLUMNAS))
        self.tabla.setAccessibleName("Oscilador: diseño")
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.armonicos = QTableWidget(0, len(self.ARMONICOS_COLUMNAS))
        self.armonicos.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.armonicos.setHorizontalHeaderLabels(list(self.ARMONICOS_COLUMNAS))
        self.armonicos.setAccessibleName("Oscilador: armónicos")
        self.armonicos.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.armonicos.verticalHeader().hide()
        self.armonicos.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.verif_tabla = QTableWidget(0, 2)
        self.verif_tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.verif_tabla.setHorizontalHeaderLabels(["Magnitud", "Valor"])
        self.verif_tabla.setAccessibleName("Oscilador: verificación temporal")
        self.verif_tabla.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verif_tabla.verticalHeader().hide()
        self.verif_tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.chequeos = QTableWidget(0, 3)
        self.chequeos.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.chequeos.setHorizontalHeaderLabels(
            ["Prueba", "¿Cumple?", "Detalle"])
        self.chequeos.setAccessibleName("Oscilador: chequeos")
        self.chequeos.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.chequeos.verticalHeader().hide()
        self.chequeos.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.mc_tabla = QTableWidget(0, 2)
        self.mc_tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.mc_tabla.setHorizontalHeaderLabels(["Centro del bin", "Cuentas"])
        self.mc_tabla.setAccessibleName("Oscilador: histograma Monte Carlo")
        self.mc_tabla.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.mc_tabla.verticalHeader().hide()
        self.mc_tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Oscilador")
        self.pestanas.addTab(self.tabla, "Diseño")
        self.pestanas.addTab(self.armonicos, "Armónicos")
        self.pestanas.addTab(self.verif_tabla, "Verificación")
        self.pestanas.addTab(self.chequeos, "Chequeos")
        self.pestanas.addTab(self.mc_tabla, "Monte Carlo")

        self.verificacion = QLabel("")
        self.verificacion.setWordWrap(True)
        self.verificacion.setAccessibleName("Oscilador: verificación")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Oscilador: convención")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas)
        raiz.addWidget(self.verificacion)
        raiz.addWidget(self.etiqueta)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self.tabla.setRowCount(0)
            self.armonicos.setRowCount(0)
            self.verif_tabla.setRowCount(0)
            self.chequeos.setRowCount(0)
            self.mc_tabla.setRowCount(0)
            self.verificacion.setText("")
            self.etiqueta.setText(getattr(vista, "motivo", "") or
                                  "no se pudo diseñar el oscilador")
            return

        filas = getattr(vista, "filas", ())
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            nombre, valor, unidad, de_donde = fila
            for columna, texto in enumerate((nombre, valor, unidad, de_donde)):
                self.tabla.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))

        armonicos = getattr(vista, "armonicos", ())
        self.armonicos.setRowCount(len(armonicos))
        for indice, (orden, amplitud) in enumerate(armonicos):
            self.armonicos.setItem(indice, 0, QTableWidgetItem(str(orden)))
            self.armonicos.setItem(indice, 1, QTableWidgetItem(str(amplitud)))

        lineas = []
        for nombre, ok, detalle in getattr(vista, "verificacion", ()):
            lineas.append(f"{'✔' if ok else '✘'} {nombre}: {detalle}")
        thd = getattr(vista, "thd", None)
        if thd is not None:
            lineas.append(f"THD aproximada: {thd * 100} %")
        self.verificacion.setText("\n".join(lineas))
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "el oscilador se diseña con su fórmula y, si tiene función de "
            "transferencia de lazo, se contrasta con el motor de control")

    def fijar_verificacion(self, vista) -> None:
        """Pinta el transitorio, la FFT, los chequeos y el Monte Carlo."""
        self.verif_tabla.setRowCount(0)
        self.chequeos.setRowCount(0)
        self.mc_tabla.setRowCount(0)
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self.verificacion.setText(getattr(vista, "motivo", "") or
                                      "no se pudo verificar el oscilador")
            return
        filas = getattr(vista, "filas", ())
        self.verif_tabla.setRowCount(len(filas))
        for indice, (nombre, valor) in enumerate(filas):
            self.verif_tabla.setItem(indice, 0, QTableWidgetItem(str(nombre)))
            self.verif_tabla.setItem(indice, 1, QTableWidgetItem(str(valor)))

        chequeos = getattr(vista, "verificacion", ())
        self.chequeos.setRowCount(len(chequeos))
        for indice, (nombre, ok, detalle) in enumerate(chequeos):
            self.chequeos.setItem(indice, 0, QTableWidgetItem(str(nombre)))
            self.chequeos.setItem(indice, 1,
                                  QTableWidgetItem("sí" if ok else "no"))
            self.chequeos.setItem(indice, 2, QTableWidgetItem(str(detalle)))

        histograma = getattr(vista, "mc_histograma", ())
        self.mc_tabla.setRowCount(len(histograma))
        for indice, (centro, cuentas) in enumerate(histograma):
            self.mc_tabla.setItem(indice, 0, QTableWidgetItem(str(centro)))
            self.mc_tabla.setItem(indice, 1, QTableWidgetItem(str(cuentas)))

        lineas = []
        for nombre, ok, detalle in chequeos:
            lineas.append(f"{'sí' if ok else 'no'} {nombre}: {detalle}")
        if getattr(vista, "motivo", ""):
            lineas.append(vista.motivo)
        self.verificacion.setText("\n".join(lineas))
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "la verificación usa un segundo camino: control.response, "
            "dsp.fft y Monte Carlo sembrado")
