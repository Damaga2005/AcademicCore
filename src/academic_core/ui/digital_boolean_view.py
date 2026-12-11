# SPDX-License-Identifier: MIT
"""Pestaña «Álgebra» del laboratorio digital (DL-1): reducción con pasos y modo asistido.

Vista pura sobre ``application.digital_lab``: escribe la expresión, elige SOP o
POS y pulsa «Simplificar». La lista de pasos es navegable (anterior/siguiente)
y cada paso se muestra con el formato de §4.6. El cálculo va en un hilo (DL-13): lo
rápido se pinta al momento; lo lento muestra el avance y se puede cancelar. En «Comprueba tu paso» el alumno
propone la siguiente expresión (y, si quiere, la ley) y recibe el veredicto con
contraejemplo. Los errores de lectura se muestran en la línea de estado, en
español, sin ventanas emergentes.
"""

from __future__ import annotations

import threading

from PySide6.QtCore import QEventLoop, QObject, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_lab
from academic_core.domain.digital.control import Cancelado
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX
from academic_core.ui.theme import current_tokens
from academic_core.ui.workers import ServiceWorker


def _resaltar(texto: str, pos: int, largo: int) -> str:
    """DL-7 §12.3: la expresión con el subtérmino afectado en el color de aviso del tema."""
    from html import escape
    if pos < 0:
        return escape(texto)
    tk = current_tokens()
    return (escape(texto[:pos]) + f'<span style="background:{tk.warning_bg};color:{tk.warning_ink};'
            f'font-weight:600">{escape(texto[pos:pos + largo])}</span>' + escape(texto[pos + largo:]))


class _Avance(QObject):
    """Lleva el avance del hilo del cálculo al de la interfaz (señal en cola)."""

    cambio = Signal(str, int)


class DigitalBooleanView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.reduccion: digital_lab.ReduccionVista | None = None
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)

        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText(TX.t("boolean.escribe_expresion_p_ej"))
        self.entrada.setAccessibleName(TX.t("boolean.expresion_booleana"))
        self.objetivo = QComboBox()
        for key, label in digital_lab.OBJETIVOS:
            self.objetivo.addItem(TX.tr(label), key)
        self.objetivo.setAccessibleName(TX.t("boolean.forma_objetivo"))
        self.btn = QPushButton(TX.t("boolean.simplificar"))
        self.btn.setAccessibleName(TX.t("boolean.simplificar_expresion"))
        top = QHBoxLayout()
        top.addWidget(self.entrada, 1)
        top.addWidget(self.objetivo)
        top.addWidget(self.btn)
        self.btn_cancelar = QPushButton(TX.t("calculo.cancelar"))
        self.btn_cancelar.setAccessibleName(TX.t("accesible.cancelar_simplificacion"))
        self.btn_cancelar.setEnabled(False)
        top.addWidget(self.btn_cancelar)
        self.btn_por_que = QPushButton(TX.t("boolean.muestrame"))
        self.btn_por_que.setToolTip(TX.t("boolean.traza_e_reduccion_cada"))
        top.addWidget(self.btn_por_que)

        self.resultado = QLabel("")
        self.resultado.setWordWrap(True)
        self.resultado.setAccessibleName(TX.t("boolean.resultado_reduccion"))
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        self.estado.setAccessibleName(TX.t("boolean.mensajes"))

        self.lista = QListWidget()
        self.lista.setAccessibleName(TX.t("boolean.lista_pasos"))
        self.expr_paso = QLabel("")
        self.expr_paso.setTextFormat(Qt.TextFormat.RichText)
        self.expr_paso.setWordWrap(True)
        self.expr_paso.setAccessibleName(TX.t("boolean.expresion_paso_subtermino_resaltado"))
        self.detalle = QPlainTextEdit()
        self.detalle.setReadOnly(True)
        self.detalle.setFont(mono)
        self.detalle.setAccessibleName(TX.t("boolean.detalle_paso"))
        self.btn_prev = QPushButton(TX.t("boolean.paso_anterior"))
        self.btn_next = QPushButton(TX.t("boolean.paso_siguiente"))
        nav = QHBoxLayout()
        nav.addWidget(self.btn_prev)
        nav.addWidget(self.btn_next)
        nav.addStretch(1)
        pasos = QHBoxLayout()
        pasos.addWidget(self.lista, 2)
        right = QVBoxLayout()
        right.addWidget(self.expr_paso)
        right.addWidget(self.detalle, 1)
        right.addLayout(nav)
        pasos.addLayout(right, 3)

        caja = QGroupBox(TX.t("boolean.comprueba_tu_paso"))
        form = QFormLayout(caja)
        self.paso_antes = QLineEdit()
        self.paso_antes.setAccessibleName(TX.t("boolean.expresion_antes"))
        self.paso_despues = QLineEdit()
        self.paso_despues.setAccessibleName(TX.t("boolean.tu_expresion_despues"))
        self.ley = QComboBox()
        self.ley.addItem(TX.t("boolean.cualquier_ley"), "")
        for key, nombre, enunciado in digital_lab.leyes_por_partes():
            self.ley.addItem(f"{TX.tr(nombre)}: {enunciado}", key)
        self.ley.setAccessibleName(TX.t("boolean.ley_aplicas"))
        self.btn_check = QPushButton(TX.t("boolean.comprobar"))
        self.veredicto = QLabel("")
        self.veredicto.setWordWrap(True)
        self.veredicto.setAccessibleName(TX.t("boolean.veredicto_paso"))
        form.addRow(TX.t("boolean.antes"), self.paso_antes)
        form.addRow(TX.t("boolean.despues"), self.paso_despues)
        form.addRow(TX.t("boolean.ley"), self.ley)
        form.addRow(self.btn_check)
        form.addRow(self.veredicto)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.resultado)
        layout.addWidget(self.estado)
        layout.addLayout(pasos, 1)
        layout.addWidget(caja)

        self._worker: ServiceWorker | None = None
        self._cancelar = threading.Event()
        self._avance = _Avance(self)
        self._avance.cambio.connect(self._progreso)
        self.btn_cancelar.clicked.connect(self.cancelar)
        self.btn.clicked.connect(self.simplificar)
        self.entrada.returnPressed.connect(self.simplificar)
        self.lista.currentRowChanged.connect(self._mostrar)
        self.btn_prev.clicked.connect(lambda: self._mover(-1))
        self.btn_next.clicked.connect(lambda: self._mover(1))
        self.btn_check.clicked.connect(self.comprobar)
        self.btn_por_que.clicked.connect(self.por_que)
        self._nav()

    # -- acciones ----------------------------------------------------------------------
    def simplificar(self) -> None:
        """Calcula en un hilo (DL-13): si acaba en ``ESPERA_MS`` el resultado se pinta
        antes de volver; si no, la ventana sigue respondiendo con «Calculando…», el
        avance y el botón «Cancelar»."""
        if self._worker is not None:
            return
        self.lista.clear()
        self.detalle.clear()
        self._cancelar.clear()
        avance = self._avance.cambio.emit
        self._worker = ServiceWorker(digital_lab.reducir_controlado, self.entrada.text(),
                                     self.objetivo.currentData(), cancelar=self._cancelar.is_set,
                                     progreso=lambda etapa, k: avance(etapa, k))
        self._worker.signals.finished.connect(self._hecho)
        self._worker.signals.failed.connect(self._fallo)
        self.btn.setEnabled(False)
        self.btn_cancelar.setEnabled(True)
        self.estado.setText(TX.t("calculo.calculando"))
        bucle = QEventLoop()
        self._worker.signals.finished.connect(bucle.quit)
        self._worker.signals.failed.connect(bucle.quit)
        QTimer.singleShot(self.ESPERA_MS, bucle.quit)
        QThreadPool.globalInstance().start(self._worker)
        if self._worker is not None:
            bucle.exec()

    #: lo que se espera antes de dejar el cálculo en segundo plano
    ESPERA_MS = 300

    def cancelar(self) -> None:
        if self._worker is not None:
            self._cancelar.set()
            self.estado.setText(TX.t("calculo.cancelando"))

    def _progreso(self, etapa: str, k: int) -> None:
        if self._worker is None:
            return
        que = TX.t("avance.algebra" if etapa == "álgebra" else "avance.qm", k=k)
        self.estado.setText(TX.t("calculo.avance", que=que))

    def _fin(self) -> None:
        self._worker = None
        self.btn.setEnabled(True)
        self.btn_cancelar.setEnabled(False)

    def _fallo(self, exc) -> None:
        self._fin()
        self.reduccion = None
        self.resultado.setText("")
        if isinstance(exc, Cancelado):
            self.estado.setText(TX.t("calculo.simplificacion_cancelada"))
        elif isinstance(exc, AcademicCoreError):
            self.estado.setText(TX.error(exc))
        else:
            self.estado.setText(TX.t("calculo.error_inesperado", error=exc))
        self._nav()

    def _hecho(self, r) -> None:
        self._fin()
        self.reduccion = r
        self.resultado.setText(f"F = {r.final}   ·   {TX.mensaje(r.sello)}   ·   {r.minterminos}")
        self.estado.setText(" ".join(TX.mensaje(a) for a in r.avisos))
        for p in r.pasos:
            self.lista.addItem(TX.mensaje(p.resumen))
        if r.pasos:
            self.lista.setCurrentRow(0)
            self.paso_antes.setText(r.pasos[0].antes)
        else:
            self.detalle.setPlainText(TX.t("boolean.no_hay_ninguna_ley"))
            self.paso_antes.setText(r.final)
        self._nav()

    def por_que(self) -> None:
        """«Muéstrame por qué» (DL-7): la traza E0 de la reducción en el detalle."""
        try:
            v = digital_lab.por_que("algebra", self.entrada.text(), self.objetivo.currentData())
        except AcademicCoreError as exc:
            self.detalle.setPlainText("✘ " + TX.error(exc))
            return
        self.detalle.setPlainText(TX.mensaje(v.texto))

    def comprobar(self) -> None:
        try:
            ok, msg = digital_lab.corregir_paso(self.paso_antes.text(), self.paso_despues.text(),
                                                self.ley.currentData())
        except AcademicCoreError as exc:
            ok, msg = False, TX.error(exc)
        self.veredicto.setText(("✔ " if ok else "✘ ") + TX.mensaje(msg))

    # -- navegación --------------------------------------------------------------------
    def _mostrar(self, row: int) -> None:
        if self.reduccion is None or not 0 <= row < len(self.reduccion.pasos):
            return
        p = self.reduccion.pasos[row]
        self.detalle.setPlainText(TX.mensaje(p.detalle))
        self.expr_paso.setText(_resaltar(p.antes, p.pos_sub, len(p.subtermino)))
        self._nav()

    def _mover(self, delta: int) -> None:
        row = self.lista.currentRow() + delta
        if 0 <= row < self.lista.count():
            self.lista.setCurrentRow(row)

    def _nav(self) -> None:
        row, n = self.lista.currentRow(), self.lista.count()
        self.btn_prev.setEnabled(n > 0 and row > 0)
        self.btn_next.setEnabled(n > 0 and row < n - 1)
