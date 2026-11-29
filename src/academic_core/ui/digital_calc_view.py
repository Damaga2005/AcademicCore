# SPDX-License-Identifier: MIT
"""Pestaña «Calculadoras» del laboratorio digital (DL-6, §10).

Vista pura sobre ``application.digital_calc``: una lista de calculadoras por grupos, un
formulario construido a partir de los campos declarados, el resultado con su sello y sus
pasos, copiar, **historial** y enviar el resultado al circuito (bits → patrón de estímulo)
o al álgebra (expresión).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_calc as D
from academic_core.errors import AcademicCoreError


def _msg(exc: AcademicCoreError) -> str:
    return exc.message.split(": ", 1)[-1]


class DigitalCalcView(QWidget):
    enviar_bits = Signal(str)        # al circuito: patrón de estímulo
    enviar_expr = Signal(str)        # al álgebra

    def __init__(self, parent=None, diseno=None):
        super().__init__(parent)
        self._diseno = diseno            # callable → DigitalDesign del editor
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self.historial = D.Historial()
        self.ultimo = None
        self.lista = QListWidget()
        self.lista.setAccessibleName("Calculadoras")
        for g in D.GRUPOS:
            cab = QListWidgetItem(g)
            cab.setFlags(Qt.ItemFlag.NoItemFlags)
            f = cab.font()
            f.setBold(True)
            cab.setFont(f)
            self.lista.addItem(cab)
            for c in D.CALCULADORAS:
                if c.grupo == g:
                    it = QListWidgetItem("   " + c.titulo)
                    it.setData(Qt.ItemDataRole.UserRole, c.id)
                    self.lista.addItem(it)
        self.titulo = QLabel("")
        self.titulo.setObjectName("CardTitle")
        self.ayuda = QLabel("")
        self.ayuda.setWordWrap(True)
        self.form_w = QWidget()
        self.form = QFormLayout(self.form_w)
        self.btn = QPushButton("Calcular")
        self.btn.setProperty("class", "primary")
        self.btn.setAccessibleName("Calcular")
        self.valor = QLineEdit()
        self.valor.setReadOnly(True)
        self.valor.setFont(mono)
        self.valor.setAccessibleName("Resultado")
        self.sello = QLabel("")
        self.sello.setWordWrap(True)
        self.sello.setAccessibleName("Verificación del resultado")
        self.pasos = QPlainTextEdit()
        self.pasos.setReadOnly(True)
        self.pasos.setFont(mono)
        self.pasos.setAccessibleName("Pasos")
        self.btn_copiar = QPushButton("Copiar")
        self.btn_circuito = QPushButton("Enviar al circuito")
        self.btn_circuito.setToolTip("Crea una entrada con estos bits como patrón de estímulo")
        self.btn_algebra = QPushButton("Enviar al álgebra")
        self.hist = QListWidget()
        self.hist.setAccessibleName("Historial de operaciones")
        self.btn_copiar_hist = QPushButton("Copiar historial")

        centro = QWidget()
        lc = QVBoxLayout(centro)
        lc.addWidget(self.titulo)
        lc.addWidget(self.ayuda)
        lc.addWidget(self.form_w)
        fila = QHBoxLayout()
        fila.addWidget(self.btn)
        fila.addStretch(1)
        for b in (self.btn_copiar, self.btn_circuito, self.btn_algebra):
            fila.addWidget(b)
        lc.addLayout(fila)
        lc.addWidget(self.valor)
        lc.addWidget(self.sello)
        lc.addWidget(self.pasos, 1)
        der = QWidget()
        ld = QVBoxLayout(der)
        ld.addWidget(QLabel("Historial"))
        ld.addWidget(self.hist, 1)
        ld.addWidget(self.btn_copiar_hist)
        split = QSplitter()
        split.addWidget(self.lista)
        split.addWidget(centro)
        split.addWidget(der)
        split.setStretchFactor(1, 3)
        QVBoxLayout(self).addWidget(split)

        self.widgets: dict[str, QWidget] = {}
        self.cid: str | None = None
        self.lista.currentItemChanged.connect(self._elegida)
        self.btn.clicked.connect(self.calcular)
        self.btn_copiar.clicked.connect(self.copiar)
        self.btn_circuito.clicked.connect(self._al_circuito)
        self.btn_algebra.clicked.connect(self._al_algebra)
        self.hist.itemActivated.connect(self._recupera)
        self.btn_copiar_hist.clicked.connect(
            lambda: QApplication.clipboard().setText(self.historial.texto()))
        self.elegir(D.CALCULADORAS[0].id)

    # -- formulario ------------------------------------------------------------------------
    def elegir(self, cid: str) -> None:
        for i in range(self.lista.count()):
            if self.lista.item(i).data(Qt.ItemDataRole.UserRole) == cid:
                self.lista.setCurrentRow(i)
                return

    def _elegida(self, item, _prev=None) -> None:
        if item is None or not item.data(Qt.ItemDataRole.UserRole):
            return
        c = D.calculadora(item.data(Qt.ItemDataRole.UserRole))
        self.cid = c.id
        self.titulo.setText(c.titulo)
        self.ayuda.setText(c.ayuda)
        while self.form.rowCount():
            self.form.removeRow(0)
        self.widgets = {}
        for campo in c.campos:
            clave, etiqueta, tipo, defecto = campo[:4]
            if tipo == "entero":
                w = QSpinBox()
                w.setRange(-10**6, 10**9)
                w.setValue(int(defecto))
            elif tipo == "opcion":
                w = QComboBox()
                for k, txt in campo[4]:
                    w.addItem(txt, k)
                w.setCurrentIndex(max(0, w.findData(defecto)))
            elif tipo == "si_no":
                w = QCheckBox()
                w.setChecked(bool(defecto))
            else:
                w = QLineEdit(str(defecto))
                w.returnPressed.connect(self.calcular)
            w.setAccessibleName(etiqueta)
            self.form.addRow(etiqueta, w)
            self.widgets[clave] = w
        self._limpia()

    def valores(self) -> dict:
        out = {}
        for k, w in self.widgets.items():
            if isinstance(w, QSpinBox):
                out[k] = w.value()
            elif isinstance(w, QComboBox):
                out[k] = w.currentData()
            elif isinstance(w, QCheckBox):
                out[k] = w.isChecked()
            else:
                out[k] = w.text()
        return out

    def poner(self, valores: dict) -> None:
        for k, v in valores.items():
            w = self.widgets.get(k)
            if isinstance(w, QSpinBox):
                w.setValue(int(v))
            elif isinstance(w, QComboBox):
                w.setCurrentIndex(max(0, w.findData(v)))
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(v))
            elif w is not None:
                w.setText(str(v))

    def _limpia(self) -> None:
        self.valor.clear()
        self.sello.clear()
        self.pasos.clear()
        self.ultimo = None
        self.btn_circuito.setEnabled(False)
        self.btn_algebra.setEnabled(False)

    # -- acciones ---------------------------------------------------------------------------
    def calcular(self) -> None:
        if not self.cid:
            return
        vals = self.valores()
        try:
            dis = self._diseno() if (self._diseno and D.calculadora(self.cid).circuito) else None
            r = D.calcular(self.cid, vals, dis)
        except AcademicCoreError as exc:
            self._limpia()
            self.sello.setText("✘ " + _msg(exc))
            return
        self.mostrar(r)
        self.historial.anota(self.cid, vals, r)
        it = QListWidgetItem(f"{D.calculadora(self.cid).titulo}: {r.valor[:60]}")
        it.setData(Qt.ItemDataRole.UserRole, len(self.historial.entradas) - 1)
        self.hist.addItem(it)

    def mostrar(self, r) -> None:
        self.ultimo = r
        self.valor.setText(r.valor)
        self.sello.setText(r.sello + ("".join(f"\n⚠ {a}" for a in r.avisos)))
        self.pasos.setPlainText("\n".join(r.pasos))
        self.btn_circuito.setEnabled(D.bits_para_circuito(r) is not None)
        self.btn_algebra.setEnabled(D.expresion_para_algebra(self.cid, r) is not None)

    def copiar(self) -> None:
        if self.ultimo is not None:
            QApplication.clipboard().setText(self.ultimo.texto())

    def _recupera(self, item) -> None:
        k = item.data(Qt.ItemDataRole.UserRole)
        if k is None or k >= len(self.historial.entradas):
            return
        cid, vals, r = self.historial.entradas[k]
        self.elegir(cid)
        self.poner(vals)
        self.mostrar(r)

    def _al_circuito(self) -> None:
        b = D.bits_para_circuito(self.ultimo) if self.ultimo else None
        if b:
            self.enviar_bits.emit(b)

    def _al_algebra(self) -> None:
        e = D.expresion_para_algebra(self.cid, self.ultimo) if self.ultimo else None
        if e:
            self.enviar_expr.emit(e)
