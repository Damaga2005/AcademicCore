# SPDX-License-Identifier: MIT
"""Pestaña «Contadores» del laboratorio secuencial (DL-14 parte D, §22.3-D).

Vista pura sobre ``application.digital_contadores``. Cuatro hojas:

- **Diseño**: contador síncrono con secuencia arbitraria; ecuaciones, códigos no usados,
  autoarranque y alternativas mínimas; diagrama de estados con los códigos no usados con
  borde discontinuo y los que no entran en la secuencia (ciclos ilegales) además con «!»
  y borde grueso (no solo por color); cronograma por ciclos.
- **División**: divisor por N con ciclo de trabajo, cadena de divisores y módulo por
  decodificación (borrado asíncrono o síncrono).
- **Rizado**: contador asíncrono de rizado con sentido, flanco, módulo y retardos;
  cronograma en el tiempo.
- **Registros**: registro diseñado con biestables a partir de las operaciones y su
  simulación paso a paso.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_contadores as Q
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX
from academic_core.ui.digital_seq_view import Cronograma, _msg, _texto
from academic_core.ui.regional import entrada
from academic_core.ui.theme import current_tokens

RADIO = 22


class DiagramaContador(QWidget):
    """Diagrama de estados (solo lectura) de un contador: códigos de la secuencia con borde
    continuo, no usados con borde discontinuo y los que nunca entran en la secuencia con
    borde grueso discontinuo y «!»."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.vista: Q.VistaContador | None = None
        self.setMinimumSize(380, 380)
        self.setAccessibleName(TX.t("seq.cnt.diagrama"))

    def poner(self, vista: Q.VistaContador | None) -> None:
        self.vista = vista
        if vista is not None:
            ilegales = sorted(vista.ilegales)
            self.setAccessibleDescription(
                TX.t("seq.cnt.diagrama_desc", n=len(vista.estados), u=len(vista.usados),
                     i=" ".join(ilegales) if ilegales else "—"))
        self.update()

    def paintEvent(self, _e) -> None:
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(tk.card))
        v = self.vista
        if v is None:
            p.end()
            return
        ink, acento = QColor(tk.ink), QColor(tk.accent)
        pos = {e: QPointF(x, y) for e, (x, y) in v.posiciones.items()}
        for o, d, et in v.arcos:
            a, b = pos[o], pos[d]
            p.setPen(QPen(ink, 1.1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if o == d:
                p.drawEllipse(QPointF(a.x(), a.y() - RADIO - 8), 9, 9)
                continue
            dx, dy = b.x() - a.x(), b.y() - a.y()
            n = math.hypot(dx, dy) or 1.0
            ux, uy = dx / n, dy / n
            ini = QPointF(a.x() + ux * RADIO, a.y() + uy * RADIO)
            fin = QPointF(b.x() - ux * RADIO, b.y() - uy * RADIO)
            p.drawLine(ini, fin)
            punta = QPainterPath(fin)
            punta.lineTo(fin.x() - 9 * ux - 4 * uy, fin.y() - 9 * uy + 4 * ux)
            punta.lineTo(fin.x() - 9 * ux + 4 * uy, fin.y() - 9 * uy - 4 * ux)
            punta.closeSubpath()
            p.setBrush(ink)
            p.drawPath(punta)
            if et:
                m = QPointF((ini.x() + fin.x()) / 2, (ini.y() + fin.y()) / 2)
                p.drawText(QRectF(m.x() - 30, m.y() - 16, 60, 14), Qt.AlignmentFlag.AlignCenter, et)
        for e in v.estados:
            c = pos[e]
            usado = e in v.usados
            ilegal = e in v.ilegales
            pen = QPen(acento if ilegal else ink, 3 if ilegal else 1.4)
            if not usado:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.setBrush(QColor(tk.field) if usado else QColor(tk.card))
            p.drawEllipse(c, RADIO, RADIO)
            p.setPen(QPen(ink, 1))
            p.drawText(QRectF(c.x() - RADIO, c.y() - RADIO, 2 * RADIO, 2 * RADIO),
                       Qt.AlignmentFlag.AlignCenter, e + ("\n!" if ilegal else ""))
        p.end()


class ContadoresPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        raiz = QVBoxLayout(self)
        self.hojas = QTabWidget()
        raiz.addWidget(self.hojas)
        self._hoja_diseno()
        self._hoja_division()
        self._hoja_rizado()
        self._hoja_registros()

    @staticmethod
    def _scroll(w: QWidget) -> QScrollArea:
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(w)
        return sc

    # -- diseño ----------------------------------------------------------------------------
    def _hoja_diseno(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        f = QFormLayout()
        self.d_sec = QLineEdit("0 1 3 7 6 4")
        self.d_sec.setAccessibleName(TX.t("seq.cnt.secuencia"))
        self.d_ff = QLineEdit("JK")
        self.d_ff.setAccessibleName(TX.t("seq.cnt.biestables"))
        self.d_modo = QComboBox()
        self.d_modo.addItem(TX.t("seq.cnt.modo_indiferente"), 0)
        self.d_modo.addItem(TX.t("seq.cnt.modo_inicial"), 1)
        self.d_modo.addItem(TX.t("seq.cnt.modo_autoarranque"), 2)
        self.d_modo.addItem(TX.t("seq.cnt.modo_exacto"), 3)
        self.d_modo.setAccessibleName(TX.t("seq.cnt.no_usados"))
        self.d_bits = QLineEdit("")
        self.d_bits.setPlaceholderText(TX.t("seq.cnt.bits_ayuda"))
        self.d_sentido = QLineEdit("")
        self.d_sentido.setPlaceholderText(TX.t("seq.cnt.entrada_ayuda"))
        self.d_hab = QLineEdit("")
        self.d_hab.setPlaceholderText(TX.t("seq.cnt.entrada_ayuda"))
        self.d_sal = QLineEdit("")
        self.d_sal.setPlaceholderText(TX.t("seq.cnt.salidas_ayuda"))
        b = QPushButton(TX.t("seq.cnt.disenar"))
        b.clicked.connect(self.disenar)
        f.addRow(TX.t("seq.cnt.secuencia"), self.d_sec)
        f.addRow(TX.t("seq.cnt.biestables"), self.d_ff)
        f.addRow(TX.t("seq.cnt.no_usados"), self.d_modo)
        f.addRow(TX.t("seq.cnt.nombres_bits"), self.d_bits)
        f.addRow(TX.t("seq.cnt.sentido"), self.d_sentido)
        f.addRow(TX.t("seq.cnt.habilitacion"), self.d_hab)
        f.addRow(TX.t("seq.cnt.salidas"), self.d_sal)
        f.addRow("", b)
        v.addLayout(f)
        fila = QHBoxLayout()
        self.d_txt = _texto(TX.t("seq.cnt.informe"))
        self.d_diag = DiagramaContador()
        fila.addWidget(self.d_txt, 1)
        fila.addWidget(self.d_diag, 1)
        v.addLayout(fila, 1)
        self.d_crono = Cronograma()
        v.addWidget(self.d_crono)
        self.hojas.addTab(self._scroll(w), TX.t("seq.cnt.diseno"))

    def disenar(self) -> None:
        try:
            vista = Q.contador(self.d_sec.text(), self.d_ff.text(), Q.MODOS[self.d_modo.currentData()],
                               self.d_sal.text(), self.d_sentido.text(), self.d_hab.text(),
                               self.d_bits.text())
        except AcademicCoreError as exc:
            self.d_txt.setPlainText("✘ " + _msg(exc))
            self.d_diag.poner(None)
            self.d_crono.poner_ciclos([])
            return
        self.d_txt.setPlainText(TX.mensaje(vista.texto))
        self.d_diag.poner(vista)
        self.d_crono.poner_ciclos(vista.cronograma)

    # -- división --------------------------------------------------------------------------
    def _hoja_division(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        f = QFormLayout()
        self.v_n = QSpinBox()
        self.v_n.setRange(2, 256)
        self.v_n.setValue(5)
        self.v_altos = QSpinBox()
        self.v_altos.setRange(0, 255)
        self.v_altos.setSpecialValueText(TX.t("seq.cnt.mitad"))
        self.v_cod = QComboBox()
        self.v_cod.addItem(TX.t("seq.cnt.binario"), 0)
        self.v_cod.addItem(TX.t("seq.cnt.johnson"), 1)
        self.v_cod.addItem(TX.t("seq.cnt.anillo"), 2)
        self.v_ff = QComboBox()
        self.v_ff.addItems(["D", "T", "JK", "SR"])
        b = QPushButton(TX.t("seq.cnt.disenar_divisor"))
        b.clicked.connect(self.divisor)
        f.addRow(TX.t("seq.cnt.divide_por"), self.v_n)
        f.addRow(TX.t("seq.cnt.ciclos_a_uno"), self.v_altos)
        f.addRow(TX.t("seq.cnt.codificacion"), self.v_cod)
        f.addRow(TX.t("seq.cnt.biestable"), self.v_ff)
        f.addRow("", b)
        self.v_f = QLineEdit(TX.t("seq.cnt.ej_frecuencia"))
        self.v_f.setAccessibleName(TX.t("seq.cnt.frecuencia_entrada"))
        self.v_divs = QLineEdit("10 6 2 5")
        self.v_divs.setAccessibleName(TX.t("seq.cnt.divisores"))
        b2 = QPushButton(TX.t("seq.cnt.calcular_cadena"))
        b2.clicked.connect(self.cadena)
        f.addRow(TX.t("seq.cnt.frecuencia_entrada"), self.v_f)
        f.addRow(TX.t("seq.cnt.divisores"), self.v_divs)
        f.addRow("", b2)
        self.v_etapas = QLineEdit("10 10")
        self.v_etapas.setPlaceholderText(TX.t("seq.cnt.etapas_ayuda"))
        self.v_dec = QSpinBox()
        self.v_dec.setRange(1, 65535)
        self.v_dec.setValue(60)
        self.v_carga = QSpinBox()
        self.v_carga.setRange(0, 65535)
        self.v_borrado = QComboBox()
        self.v_borrado.addItem(TX.t("seq.cnt.asincrono"), 0)
        self.v_borrado.addItem(TX.t("seq.cnt.sincrono"), 1)
        b3 = QPushButton(TX.t("seq.cnt.calcular_modulo"))
        b3.clicked.connect(self.decodificado)
        f.addRow(TX.t("seq.cnt.etapas"), self.v_etapas)
        f.addRow(TX.t("seq.cnt.decodifica"), self.v_dec)
        f.addRow(TX.t("seq.cnt.carga"), self.v_carga)
        f.addRow(TX.t("seq.cnt.borrado"), self.v_borrado)
        f.addRow("", b3)
        v.addLayout(f)
        self.v_txt = _texto(TX.t("seq.cnt.informe"))
        v.addWidget(self.v_txt, 1)
        self.v_crono = Cronograma()
        v.addWidget(self.v_crono)
        self.hojas.addTab(self._scroll(w), TX.t("seq.cnt.division"))

    def divisor(self) -> None:
        try:
            txt, crono = Q.divisor(self.v_n.value(), self.v_altos.value(), Q.CODIFICACIONES[self.v_cod.currentData()],
                                   self.v_ff.currentText())
        except AcademicCoreError as exc:
            self.v_txt.setPlainText("✘ " + _msg(exc))
            return
        self.v_txt.setPlainText(TX.mensaje(txt))
        self.v_crono.poner_ciclos(crono)

    def cadena(self) -> None:
        try:
            self.v_txt.setPlainText(TX.mensaje(Q.cadena(entrada(self.v_f.text()), self.v_divs.text())))
        except AcademicCoreError as exc:
            self.v_txt.setPlainText("✘ " + _msg(exc))

    def decodificado(self) -> None:
        try:
            self.v_txt.setPlainText(TX.mensaje(Q.modulo_decodificado(
                self.v_dec.value(), self.v_etapas.text(), self.v_carga.value(),
                Q.BORRADOS[self.v_borrado.currentData()])))
        except AcademicCoreError as exc:
            self.v_txt.setPlainText("✘ " + _msg(exc))

    # -- rizado ----------------------------------------------------------------------------
    def _hoja_rizado(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        f = QFormLayout()
        self.r_n = QSpinBox()
        self.r_n.setRange(1, 6)
        self.r_n.setValue(4)
        self.r_ff = QComboBox()
        self.r_ff.addItems(["T", "JK", "D"])
        self.r_flanco = QComboBox()
        self.r_flanco.addItem(TX.t("seq.cnt.flanco_bajada"), "desc")
        self.r_flanco.addItem(TX.t("seq.cnt.flanco_subida"), "asc")
        self.r_sentido = QComboBox()
        self.r_sentido.addItem(TX.t("seq.ascendente"), "asc")
        self.r_sentido.addItem(TX.t("seq.descendente"), "desc")
        self.r_mod = QSpinBox()
        self.r_mod.setRange(0, 63)
        self.r_mod.setSpecialValueText(TX.t("seq.sin_modulo"))
        self.r_tpd = QLineEdit("1")
        self.r_tpd_clr = QLineEdit("")
        self.r_tpd_clr.setPlaceholderText(TX.t("seq.cnt.igual_tpd"))
        self.r_periodo = QLineEdit("")
        self.r_periodo.setPlaceholderText(TX.t("seq.cnt.periodo_ayuda"))
        b = QPushButton(TX.t("seq.cnt.analizar_rizado"))
        b.clicked.connect(self.rizado)
        f.addRow(TX.t("seq.bits"), self.r_n)
        f.addRow(TX.t("seq.cnt.biestable"), self.r_ff)
        f.addRow(TX.t("seq.cnt.flanco"), self.r_flanco)
        f.addRow(TX.t("seq.sentido"), self.r_sentido)
        f.addRow(TX.t("seq.cnt.modulo"), self.r_mod)
        f.addRow(TX.t("seq.tpd_cada_biestable"), self.r_tpd)
        f.addRow(TX.t("seq.cnt.tpd_clr"), self.r_tpd_clr)
        f.addRow(TX.t("seq.periodo_clk"), self.r_periodo)
        f.addRow("", b)
        v.addLayout(f)
        self.r_txt = _texto(TX.t("seq.cnt.informe"))
        v.addWidget(self.r_txt, 1)
        self.r_crono = Cronograma()
        v.addWidget(self.r_crono)
        self.hojas.addTab(self._scroll(w), TX.t("seq.cnt.rizado"))

    def rizado(self) -> None:
        try:
            txt, senales, fin = Q.rizado(self.r_n.value(), self.r_ff.currentText(),
                                         self.r_flanco.currentData(), self.r_sentido.currentData(),
                                         self.r_mod.value(), entrada(self.r_tpd.text().strip()),
                                         entrada(self.r_tpd_clr.text().strip()),
                                         entrada(self.r_periodo.text().strip()))
        except AcademicCoreError as exc:
            self.r_txt.setPlainText("✘ " + _msg(exc))
            return
        self.r_txt.setPlainText(TX.mensaje(txt))
        self.r_crono.poner_tiempos(senales, fin)

    # -- registros -------------------------------------------------------------------------
    def _hoja_registros(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        f = QFormLayout()
        self.g_n = QSpinBox()
        self.g_n.setRange(1, 8)
        self.g_n.setValue(4)
        self.g_ctr = QLineEdit("S1 S0")
        self.g_ctr.setAccessibleName(TX.t("seq.cnt.controles"))
        self.g_ops = QLineEdit(TX.t("seq.cnt.ej_operaciones"))
        self.g_ops.setAccessibleName(TX.t("seq.cnt.operaciones"))
        self.g_ff = QComboBox()
        self.g_ff.addItems(["D", "T", "JK", "SR"])
        self.g_ini = QLineEdit("")
        self.g_ini.setPlaceholderText(TX.t("seq.cnt.inicial_ayuda"))
        self.g_pasos = QPlainTextEdit(TX.t("seq.cnt.ej_pasos"))
        self.g_pasos.setAccessibleName(TX.t("seq.cnt.pasos"))
        self.g_pasos.setMaximumHeight(110)
        b = QPushButton(TX.t("seq.cnt.disenar_registro"))
        b.clicked.connect(self.registro)
        f.addRow(TX.t("seq.bits"), self.g_n)
        f.addRow(TX.t("seq.cnt.controles"), self.g_ctr)
        f.addRow(TX.t("seq.cnt.operaciones"), self.g_ops)
        f.addRow(TX.t("seq.cnt.biestable"), self.g_ff)
        f.addRow(TX.t("seq.cnt.inicial"), self.g_ini)
        f.addRow(TX.t("seq.cnt.pasos"), self.g_pasos)
        f.addRow("", b)
        v.addLayout(f)
        self.g_txt = _texto(TX.t("seq.cnt.informe"))
        v.addWidget(self.g_txt, 1)
        self.g_crono = Cronograma()
        v.addWidget(self.g_crono)
        self.hojas.addTab(self._scroll(w), TX.t("seq.cnt.registros"))

    def registro(self) -> None:
        try:
            txt, crono = Q.registro(self.g_n.value(), self.g_ops.text(), self.g_ctr.text(),
                                    self.g_ff.currentText(), self.g_pasos.toPlainText(),
                                    self.g_ini.text().strip())
        except AcademicCoreError as exc:
            self.g_txt.setPlainText("✘ " + _msg(exc))
            return
        self.g_txt.setPlainText(TX.mensaje(txt))
        self.g_crono.poner_ciclos(crono)
