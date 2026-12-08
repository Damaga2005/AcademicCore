# SPDX-License-Identifier: MIT
"""Pestaña «Tabla de verdad» del laboratorio digital (DL-0, §5.1).

Vista pura sobre ``application.digital_lab``: escribe una expresión o
``F(A,B,C) = Σm(…) + d(…)`` y pulsa «Generar». Filas numeradas, orden binario o
Gray, columnas intermedias opcionales, Σm y ΠM a la vez, resaltado de las filas que
valen 1 (o 0), y **edición de la salida con un clic** (0 → 1 → X → 0), que reescribe
la función en la entrada. «Desde el circuito» usa el diseño del editor. Exportar
copia la tabla al portapapeles en CSV, Markdown o LaTeX.
"""

from __future__ import annotations

from PySide6.QtGui import QBrush, QColor, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_lab
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX
from academic_core.ui.theme import current_tokens

ORDENES = (("binario", "Orden binario"), ("gray", "Orden Gray"))
RESALTES = (("", "Sin resaltar"), ("1", "Resaltar unos"), ("0", "Resaltar ceros"))
FORMATOS = (("csv", "CSV"), ("markdown", "Markdown"), ("latex", "LaTeX"))
_CICLO = {"0": "1", "1": "X", "X": "0"}


class DigitalTruthTableView(QWidget):
    def __init__(self, parent=None, diseno=None):
        super().__init__(parent)
        self.vista: digital_lab.TablaVista | None = None
        self._diseno = diseno            # callable que devuelve el DigitalDesign del editor
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText(TX.t("truth.expresion_f_b_c"))
        self.entrada.setAccessibleName(TX.t("truth.funcion_tabla_verdad"))
        self.orden = QComboBox()
        for k, label in ORDENES:
            self.orden.addItem(TX.tr(label), k)
        self.orden.setAccessibleName(TX.t("truth.orden_filas"))
        self.intermedias = QCheckBox(TX.t("truth.columnas_intermedias"))
        self.resalte = QComboBox()
        for k, label in RESALTES:
            self.resalte.addItem(TX.tr(label), k)
        self.resalte.setAccessibleName(TX.t("truth.resaltar_filas"))
        self.btn = QPushButton(TX.t("truth.generar"))
        self.btn.setAccessibleName(TX.t("truth.generar_tabla_verdad"))
        self.btn_circuito = QPushButton(TX.t("truth.desde_circuito"))
        self.btn_circuito.setAccessibleName(TX.t("truth.tabla_circuito_editor"))
        top = QHBoxLayout()
        top.addWidget(self.entrada, 1)
        for w in (self.orden, self.intermedias, self.resalte, self.btn, self.btn_circuito):
            top.addWidget(w)

        self.formas = QLabel("")
        self.formas.setWordWrap(True)
        self.formas.setAccessibleName(TX.t("truth.formas_canonicas"))
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        self.estado.setAccessibleName(TX.t("truth.mensajes"))
        self.tabla = QTableWidget()
        self.tabla.setAccessibleName(TX.t("truth.tabla_verdad"))
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.setToolTip(TX.t("truth.haz_clic_columna_salida"))
        self.formato = QComboBox()
        for k, label in FORMATOS:
            self.formato.addItem(TX.tr(label), k)
        self.formato.setAccessibleName(TX.t("truth.formato_exportacion"))
        self.btn_exportar = QPushButton(TX.t("truth.copiar_tabla"))
        self.btn_exportar.setAccessibleName(TX.t("truth.copiar_tabla_portapapeles"))
        self.btn_por_que = QPushButton(TX.t("truth.muestrame"))
        self.btn_por_que.setToolTip(TX.t("truth.explica_fila_seleccionada_toda"))
        self.btn_por_que_canon = QPushButton(TX.t("truth.m_m"))
        self.btn_por_que_canon.setToolTip(TX.t("truth.tabla_formas_canonicas_paso"))
        self.por_que_txt = QPlainTextEdit()
        self.por_que_txt.setReadOnly(True)
        self.por_que_txt.setAccessibleName(TX.t("truth.explicacion_resultado"))
        self.por_que_txt.setVisible(False)
        abajo = QHBoxLayout()
        abajo.addWidget(self.btn_por_que)
        abajo.addWidget(self.btn_por_que_canon)
        abajo.addStretch(1)
        abajo.addWidget(self.formato)
        abajo.addWidget(self.btn_exportar)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.formas)
        layout.addWidget(self.estado)
        layout.addWidget(self.tabla, 1)
        layout.addWidget(self.por_que_txt)
        layout.addLayout(abajo)

        self.btn.clicked.connect(self.generar)
        self.entrada.returnPressed.connect(self.generar)
        self.btn_circuito.clicked.connect(self.desde_circuito)
        self.resalte.currentIndexChanged.connect(lambda _=0: self._pintar())
        self.orden.currentIndexChanged.connect(lambda _=0: self.generar() if self.vista else None)
        self.tabla.cellClicked.connect(self._clic)
        self.btn_exportar.clicked.connect(self.exportar)
        self.btn_por_que.clicked.connect(self.por_que)
        self.btn_por_que_canon.clicked.connect(lambda: self.por_que("canonica"))

    # -- acciones ------------------------------------------------------------------------
    def generar(self) -> None:
        try:
            v = digital_lab.tabla(self.entrada.text(), self.orden.currentData(),
                                  self.intermedias.isChecked())
        except AcademicCoreError as exc:
            self.vista = None
            self.tabla.setRowCount(0)
            self.formas.setText("")
            self.estado.setText(exc.message.split(": ", 1)[-1])
            return
        self.vista = v
        self.estado.setText("")
        self.formas.setText(f"{v.sigma}   ·   {v.pi}")
        self._pintar()

    def desde_circuito(self) -> None:
        if self._diseno is None:
            self.estado.setText(TX.t("truth.no_hay_editor_circuito"))
            return
        try:
            f = self._diseno().funcion()
        except AcademicCoreError as exc:
            self.estado.setText(exc.message.split(": ", 1)[-1])
            return
        if len(f.salidas) != 1:
            self.estado.setText(TX.t("truth.circuito_tiene_salidas_tabla", v=len(f.salidas), v2=f.salidas[0]))
        from academic_core.domain.digital.boolean import to_text
        nombres = ",".join(f.orden)
        self.entrada.setText(f"{f.salidas[0]}({nombres}) = {to_text(f.exprs[f.salidas[0]])}")
        self.generar()

    def _pintar(self) -> None:
        v = self.vista
        t = self.tabla
        if v is None:
            return
        cab = ["Fila", *v.variables, *v.intermedias, v.salida]
        t.clear()
        t.setColumnCount(len(cab))
        t.setRowCount(len(v.filas))
        t.setHorizontalHeaderLabels(cab)
        t.verticalHeader().setVisible(False)
        marca = self.resalte.currentData()
        tk = current_tokens()
        for r, (i, bits, inter, f) in enumerate(v.filas):
            celdas = [str(i), *map(str, bits), *map(str, inter), f]
            for c, txt in enumerate(celdas):
                it = QTableWidgetItem(txt)
                if marca and f == marca:
                    fondo = QColor(tk.series[0])
                    fondo.setAlpha(60)
                    it.setBackground(QBrush(fondo))
                t.setItem(r, c, it)
        t.resizeColumnsToContents()

    def _clic(self, fila: int, col: int) -> None:
        v = self.vista
        if v is None or col != self.tabla.columnCount() - 1:
            return
        valores = ["0"] * len(v.filas)
        for i, _, _, f in v.filas:
            valores[i] = f
        i = v.filas[fila][0]
        valores[i] = _CICLO[valores[i]]
        self.entrada.setText(digital_lab.funcion_desde_valores(v.variables, valores, v.salida))
        inter = self.intermedias.isChecked()
        self.intermedias.setChecked(False)   # al editar la salida ya no hay expresión
        self.generar()
        self.intermedias.setChecked(inter)

    def por_que(self, que: str = "tabla") -> str | None:
        """«Muéstrame por qué» (DL-7): la fila seleccionada, toda la tabla o las canónicas."""
        if self.vista is None:
            self.estado.setText(TX.t("truth.genera_antes_tabla"))
            return None
        fila = None
        r = self.tabla.currentRow()
        if que == "tabla" and 0 <= r < len(self.vista.filas) and self.tabla.selectedItems():
            fila = self.vista.filas[r][0]
        try:
            texto = digital_lab.por_que(que, self.entrada.text(), fila=fila).texto
        except AcademicCoreError as exc:
            texto = "✘ " + exc.message.split(": ", 1)[-1]
        self.por_que_txt.setPlainText(texto)
        self.por_que_txt.setVisible(True)
        return texto

    def exportar(self) -> str | None:
        if self.vista is None:
            self.estado.setText(TX.t("truth.genera_antes_tabla"))
            return None
        txt = self.vista.exportar(self.formato.currentData(), self.orden.currentData())
        QGuiApplication.clipboard().setText(txt)
        self.estado.setText(TX.t("truth.tabla_copiada", v=self.formato.currentText()))
        return txt
