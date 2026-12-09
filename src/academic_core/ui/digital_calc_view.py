# SPDX-License-Identifier: MIT
"""Pestaña «Calculadoras» del laboratorio digital (DL-6, §10).

Vista pura sobre ``application.digital_calc``: una lista de calculadoras por grupos, un
formulario construido a partir de los campos declarados, el resultado con su sello y sus
pasos, copiar, **historial** y enviar el resultado al circuito (bits → patrón de estímulo)
o al álgebra (expresión).
"""

from __future__ import annotations

import itertools

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QFontDatabase, QPainter, QPen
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
from academic_core.ui import regional
from academic_core.ui import textos_digital as TX


def _msg(exc: AcademicCoreError) -> str:
    """El mensaje del error sin su código; si el dominio lo dio con plantilla (``detalle``),
    en el idioma en uso y con los números de la región (DL-13)."""
    detalle = getattr(exc, "detalle", None)
    if detalle is not None:
        return TX.mensaje(detalle)
    return exc.message.split(": ", 1)[-1]



def texto_resultado(r) -> str:
    """Lo que copia «Copiar»: lo mismo que se ve, en el idioma en uso y con los números de la
    región (DL-13). Con el español y el punto decimal es igual que ``Resultado.texto()``."""
    partes = [TX.t("calc.copia.titulo", titulo=TX.mensaje(r.titulo), valor=TX.mensaje(r.valor)),
              TX.mensaje(r.sello)]
    partes += [TX.t("calc.copia.aviso", texto=TX.mensaje(a)) for a in r.avisos]
    if r.pasos:
        partes.append(TX.t("calc.copia.pasos"))
        partes += [f"  {TX.mensaje(p)}" for p in r.pasos]
    return "\n".join(partes)

class FormaDeOnda(QWidget):
    """Dibujo de un código de línea: un escalón por medio bit (niveles +1, 0, −1), separadores
    de bit y el bit encima. Solo pinta lo que le da el dominio (``datos["niveles"]``)."""

    MARGEN = 18

    def __init__(self, parent=None):
        super().__init__(parent)
        self.niveles: list[int] = []
        self.bits: list[int] = []
        self.setMinimumHeight(110)
        self.setAccessibleName(TX.t("calc.forma_onda_codigo_linea"))

    def poner(self, niveles: list[int] | None, bits: list[int] | None = None) -> None:
        self.niveles = list(niveles or [])
        self.bits = list(bits or [])
        self.setVisible(bool(self.niveles))
        self.setAccessibleDescription(" ".join("+" if v > 0 else "−" if v < 0 else "0"
                                               for v in self.niveles))
        self.update()

    def puntos(self) -> list[QPointF]:
        """Polilínea en coordenadas del widget (se usa al pintar y en las pruebas)."""
        if not self.niveles:
            return []
        m = self.MARGEN
        w = max(1.0, (self.width() - 2 * m) / len(self.niveles))
        alto = self.height() - 2 * m - 12
        y0 = m + 12

        def y(v: int) -> float:
            return y0 + alto * (1 - v) / 2              # +1 arriba, 0 en medio, −1 abajo

        pts = [QPointF(m, y(self.niveles[0]))]
        for i, v in enumerate(self.niveles):
            x = m + i * w
            if i and v != self.niveles[i - 1]:
                pts.append(QPointF(x, y(self.niveles[i - 1])))
                pts.append(QPointF(x, y(v)))
            pts.append(QPointF(x + w, y(v)))
        return pts

    def paintEvent(self, _ev) -> None:
        if not self.niveles:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        m = self.MARGEN
        w = max(1.0, (self.width() - 2 * m) / len(self.niveles))
        guia = QPen(pal.mid().color(), 1, Qt.PenStyle.DotLine)
        p.setPen(guia)
        alto = self.height() - 2 * m - 12
        y0 = m + 12
        p.drawLine(QPointF(m, y0 + alto / 2), QPointF(self.width() - m, y0 + alto / 2))
        for k in range(0, len(self.niveles) + 1, 2):    # separadores de bit
            p.drawLine(QPointF(m + k * w, y0 - 4), QPointF(m + k * w, y0 + alto + 4))
        p.setPen(pal.text().color())
        for k, b in enumerate(self.bits):
            p.drawText(QPointF(m + (2 * k + 1) * w - 4, m + 4), str(b))
        p.setPen(QPen(pal.highlight().color(), 2))
        pts = self.puntos()
        for a, b in itertools.pairwise(pts):
            p.drawLine(a, b)
        p.end()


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
        self.lista.setAccessibleName(TX.t("calc.calculadoras"))
        for g in D.GRUPOS:
            cab = QListWidgetItem(TX.tr(g))
            cab.setFlags(Qt.ItemFlag.NoItemFlags)
            f = cab.font()
            f.setBold(True)
            cab.setFont(f)
            self.lista.addItem(cab)
            for c in D.CALCULADORAS:
                if c.grupo == g:
                    it = QListWidgetItem("   " + TX.tr(c.titulo))
                    it.setData(Qt.ItemDataRole.UserRole, c.id)
                    self.lista.addItem(it)
        self.titulo = QLabel("")
        self.titulo.setObjectName("CardTitle")
        self.ayuda = QLabel("")
        self.ayuda.setWordWrap(True)
        self.form_w = QWidget()
        self.form = QFormLayout(self.form_w)
        self.btn = QPushButton(TX.t("calc.calcular"))
        self.btn.setProperty("class", "primary")
        self.btn.setAccessibleName(TX.t("calc.calcular"))
        self.valor = QLineEdit()
        self.valor.setReadOnly(True)
        self.valor.setFont(mono)
        self.valor.setAccessibleName(TX.t("calc.resultado"))
        self.sello = QLabel("")
        self.sello.setWordWrap(True)
        self.sello.setAccessibleName(TX.t("calc.verificacion_resultado"))
        self.onda = FormaDeOnda()
        self.onda.setVisible(False)
        self.pasos = QPlainTextEdit()
        self.pasos.setReadOnly(True)
        self.pasos.setFont(mono)
        self.pasos.setAccessibleName(TX.t("calc.pasos"))
        self.btn_copiar = QPushButton(TX.t("calc.copiar"))
        self.btn_circuito = QPushButton(TX.t("calc.enviar_circuito"))
        self.btn_circuito.setToolTip(TX.t("calc.crea_entrada_estos_bits"))
        self.btn_algebra = QPushButton(TX.t("calc.enviar_algebra"))
        self.btn_por_que = QPushButton(TX.t("calc.muestrame"))
        self.btn_por_que.setToolTip(TX.t("calc.traza_e_calculo_pasos"))
        self.hist = QListWidget()
        self.hist.setAccessibleName(TX.t("calc.historial_operaciones"))
        self.btn_copiar_hist = QPushButton(TX.t("calc.copiar_historial"))

        centro = QWidget()
        lc = QVBoxLayout(centro)
        lc.addWidget(self.titulo)
        lc.addWidget(self.ayuda)
        lc.addWidget(self.form_w)
        fila = QHBoxLayout()
        fila.addWidget(self.btn)
        fila.addStretch(1)
        for b in (self.btn_copiar, self.btn_circuito, self.btn_algebra, self.btn_por_que):
            fila.addWidget(b)
        lc.addLayout(fila)
        lc.addWidget(self.valor)
        lc.addWidget(self.sello)
        lc.addWidget(self.onda)
        lc.addWidget(self.pasos, 1)
        der = QWidget()
        ld = QVBoxLayout(der)
        ld.addWidget(QLabel(TX.t("calc.historial")))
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
        self.btn_por_que.clicked.connect(self.por_que)
        self.hist.itemActivated.connect(self._recupera)
        self.btn_copiar_hist.clicked.connect(
            lambda: QApplication.clipboard().setText(self.texto_historial()))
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
        self.titulo.setText(TX.tr(c.titulo))
        self.ayuda.setText(TX.tr(c.ayuda))
        while self.form.rowCount():
            self.form.removeRow(0)
        self.widgets = {}
        for campo in c.campos:
            clave, etiqueta, tipo, defecto = campo[:4]
            if tipo == "entero":
                w = QSpinBox()
                w.setRange(-10**6, 10**9)
                w.setValue(int(defecto))
            elif tipo in ("opcion", "opcion_libre"):
                w = QComboBox()
                w.setEditable(tipo == "opcion_libre")
                for k, txt in campo[4]:     # las del formato libre son identificadores
                    w.addItem(txt if w.isEditable() else TX.tr(txt), k)
                w.setCurrentIndex(max(0, w.findData(defecto)))
            elif tipo == "si_no":
                w = QCheckBox()
                w.setChecked(bool(defecto))
            else:
                w = QLineEdit(str(defecto))
                w.returnPressed.connect(self.calcular)
            w.setAccessibleName(TX.tr(etiqueta))
            self.form.addRow(TX.tr(etiqueta), w)
            self.widgets[clave] = w
        self._limpia()

    #: Campos de **un** número (con unidad pegada o no), donde la coma decimal de la región se
    #: pasa a punto (DL-13). Los de listas, bits, hex o expresiones se quedan como están.
    UN_NUMERO = frozenset({
        ("bases", "numero"), ("coma_fija", "valor"), ("fx_op", "a"), ("fx_op", "b"),
        ("formato_fx", "minimo"), ("formato_fx", "maximo"), ("formato_fx", "resolucion"),
        ("ieee_cod", "valor"), ("ieee_op", "a"), ("ieee_op", "b"), ("reloj", "valor"),
        ("reloj", "t_alto"), ("fmax", "pd_reg"), ("fmax", "logica"), ("fmax", "setup"),
        ("fmax", "cd_reg"), ("fmax", "cd_log"), ("fmax", "hold"), ("bus", "f"),
        ("retardo", "estable")})
    #: Campos de listas de pares ``TIPO=valor`` (DL-13 corte 13): la coma tras «=» es decimal.
    PARES = frozenset({("retardo", "tiempos"), ("retardo", "cd"), ("retardo", "tr")})

    def valores(self) -> dict:
        out = {}
        for k, w in self.widgets.items():
            if isinstance(w, QSpinBox):
                out[k] = w.value()
            elif isinstance(w, QComboBox):
                out[k] = w.currentText().strip() if w.isEditable() else w.currentData()
            elif isinstance(w, QCheckBox):
                out[k] = w.isChecked()
            elif (self.cid, k) in self.UN_NUMERO:
                out[k] = regional.entrada(w.text())
            elif (self.cid, k) in self.PARES:
                out[k] = regional.entrada_pares(w.text())
            else:
                out[k] = w.text()
        return out

    def poner(self, valores: dict) -> None:
        for k, v in valores.items():
            w = self.widgets.get(k)
            if isinstance(w, QSpinBox):
                w.setValue(int(v))
            elif isinstance(w, QComboBox):
                i = w.findData(v)
                if i < 0 and w.isEditable():
                    w.setEditText(str(v))
                else:
                    w.setCurrentIndex(max(0, i))
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(v))
            elif w is not None:
                w.setText(str(v))

    def _limpia(self) -> None:
        self.valor.clear()
        self.sello.clear()
        self.pasos.clear()
        self.onda.poner(None)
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
        it = QListWidgetItem(f"{TX.tr(D.calculadora(self.cid).titulo)}: {TX.mensaje(r.valor)[:60]}")
        it.setData(Qt.ItemDataRole.UserRole, len(self.historial.entradas) - 1)
        self.hist.addItem(it)

    def mostrar(self, r) -> None:
        self.ultimo = r
        self.valor.setText(TX.mensaje(r.valor))
        self.sello.setText(TX.mensaje(r.sello) + ("".join(f"\n⚠ {TX.mensaje(a)}" for a in r.avisos)))
        self.pasos.setPlainText("\n".join(TX.mensaje(p) for p in r.pasos))
        self.onda.poner(r.datos.get("niveles"), r.datos.get("bits_linea"))
        self.btn_circuito.setEnabled(D.bits_para_circuito(r) is not None)
        self.btn_algebra.setEnabled(D.expresion_para_algebra(self.cid, r) is not None)

    def por_que(self) -> str | None:
        """«Muéstrame por qué» (DL-7): la traza E0 del cálculo con los valores del formulario."""
        if not self.cid:
            return None
        try:
            dis = self._diseno() if (self._diseno and D.calculadora(self.cid).circuito) else None
            texto = D.por_que(self.cid, self.valores(), dis).texto
        except AcademicCoreError as exc:
            texto = "✘ " + _msg(exc)
        self.pasos.setPlainText(texto)
        return texto

    def copiar(self) -> None:
        if self.ultimo is not None:
            QApplication.clipboard().setText(texto_resultado(self.ultimo))

    def texto_historial(self) -> str:
        """El historial como se ve: idioma en uso y números con la región (DL-13)."""
        return "\n\n".join(TX.t("calc.copia.entrada", calculadora=TX.tr(D.calculadora(c).titulo))
                           + "\n" + texto_resultado(r) for c, _v, r in self.historial.entradas)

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
