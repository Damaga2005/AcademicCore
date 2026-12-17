# SPDX-License-Identifier: MIT
"""Pestaña «Comprobación» del laboratorio digital (DL-4, §11).

Vista pura sobre ``application.digital_lab``, en cuatro subpestañas:

- **Equivalencia**: dos funciones escritas, o el circuito del editor frente a una
  función, o el circuito frente a un diseño guardado (JSON). Método automático, tabla,
  BDD o SAT. Sello y contraejemplo mínimo; para dos circuitos, la primera red común que
  difiere.
- **Banco de pruebas**: vectores exhaustivos, aleatorios sembrados o un CSV, con las
  salidas esperadas de un modelo de referencia o del propio CSV; se simula con el motor
  certificado y se marca ✔/✘ por vector.
- **Aserciones**: «si P entonces Q», con definiciones de salidas.
- **Testabilidad**: fallos *stuck-at*, vectores de prueba (ATPG) y entradas que no
  influyen.
- **Temporización** (DL-5): riesgos estáticos de una SOP/POS escrita con su término de
  consenso, y el circuito del editor simulado con retardos (inercial, transporte o ventana
  tcd/tpd con puertas laxas o no) en el motor ampliado, con los glitches que aparecen; y
  los riesgos de una transición de entradas del circuito para cualquier retardo (estáticos,
  dinámicos, de función o lógicos, carreras y oscilaciones).
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_lab
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX
from academic_core.ui.digital_onda5 import OndaWidget
from academic_core.ui.regional import entrada, entrada_pares

ORIGENES = (("texto", "Dos funciones escritas"), ("circuito", "Circuito del editor ↔ función"),
            ("diseno", "Circuito del editor ↔ diseño guardado"))
VECTORES = (("exhaustivo", "Exhaustivo"), ("aleatorio", "Aleatorio sembrado"), ("csv", "CSV"))


def _msg(exc: AcademicCoreError) -> str:
    return TX.error(exc)


def _texto(mono) -> QPlainTextEdit:
    t = QPlainTextEdit()
    t.setReadOnly(True)
    t.setFont(mono)
    return t


class DigitalCheckView(QWidget):
    #: DL-7 «Muéstrame por qué» de la simulación: (tpd, modelo, tcd, hasta)
    por_que_simulacion = Signal(str, str, str, str)
    #: DL-7: contraejemplo al esquema: (entradas por id, ids que resaltar)
    contraejemplo = Signal(dict, list)

    def __init__(self, parent=None, diseno=None):
        super().__init__(parent)
        self._diseno = diseno          # callable → DigitalDesign del editor
        self.json_b: str | None = None
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self.tabs = QTabWidget()

        # -- equivalencia ----------------------------------------------------------------
        self.origen = QComboBox()
        for k, label in ORIGENES:
            self.origen.addItem(TX.tr(label), k)
        self.origen.setAccessibleName(TX.t("check.compara"))
        self.metodo = QComboBox()
        for k, label in digital_lab.METODOS_EQUIV:
            self.metodo.addItem(TX.tr(label), k)
        self.metodo.setAccessibleName(TX.t("check.metodo_comprobacion"))
        self.a = QLineEdit()
        self.a.setPlaceholderText(TX.t("check.primera_funcion_p_ej"))
        self.a.setAccessibleName(TX.t("check.primera_funcion"))
        self.b = QLineEdit()
        self.b.setPlaceholderText(TX.t("check.segunda_funcion_p_ej"))
        self.b.setAccessibleName(TX.t("check.segunda_funcion"))
        self.btn_cargar = QPushButton(TX.t("check.cargar_diseno"))
        self.btn_eq = QPushButton(TX.t("check.comprobar"))
        self.btn_eq.setAccessibleName(TX.t("check.comprobar_equivalencia"))
        self.eq_sello = QLabel("")
        self.eq_sello.setWordWrap(True)
        self.eq_sello.setAccessibleName(TX.t("check.sello_equivalencia"))
        self.eq_txt = _texto(mono)
        self.eq_txt.setAccessibleName(TX.t("check.detalle_equivalencia"))
        w = QWidget()
        lw = QVBoxLayout(w)
        f1 = QHBoxLayout()
        f1.addWidget(self.origen)
        f1.addWidget(self.metodo)
        f1.addWidget(self.btn_cargar)
        f1.addStretch(1)
        f1.addWidget(self.btn_eq)
        self.btn_contraejemplo = QPushButton(TX.t("check.ver_esquema"))
        self.btn_contraejemplo.setToolTip(TX.t("check.pone_entradas_contraejemplo_modo"))
        self.btn_contraejemplo.setEnabled(False)
        f1.addWidget(self.btn_contraejemplo)
        self._contraejemplo = None
        self.btn_por_que_eq = QPushButton(TX.t("check.muestrame"))
        self.btn_por_que_eq.setToolTip(TX.t("check.traza_e_equivalencia_contrastada"))
        f1.addWidget(self.btn_por_que_eq)
        lw.addLayout(f1)
        lw.addWidget(self.a)
        lw.addWidget(self.b)
        lw.addWidget(self.eq_sello)
        lw.addWidget(self.eq_txt, 1)
        self.tabs.addTab(w, TX.t("check.equivalencia"))

        # -- banco de pruebas ---------------------------------------------------------------
        self.vectores = QComboBox()
        for k, label in VECTORES:
            self.vectores.addItem(TX.tr(label), k)
        self.vectores.setAccessibleName(TX.t("check.vectores_prueba"))
        self.semilla = QSpinBox()
        self.semilla.setRange(0, 1_000_000)
        self.semilla.setValue(1)
        self.semilla.setPrefix(TX.t("check.prefijo_semilla"))
        self.semilla.setAccessibleName(TX.t("check.semilla_vectores_aleatorios"))
        self.cantidad = QSpinBox()
        self.cantidad.setRange(1, 4096)
        self.cantidad.setValue(32)
        self.cantidad.setPrefix(TX.t("check.prefijo_vectores"))
        self.cantidad.setAccessibleName(TX.t("check.numero_vectores"))
        self.referencia = QLineEdit()
        self.referencia.setPlaceholderText(TX.t("check.funcion_esperada_sobre_nombres"))
        self.referencia.setAccessibleName(TX.t("check.modelo_referencia"))
        self.csv = QPlainTextEdit()
        self.csv.setPlaceholderText(TX.t("check.csv_cabecera_entradas_salidas"))
        self.csv.setAccessibleName(TX.t("check.vectores_csv"))
        self.btn_banco = QPushButton(TX.t("check.ejecutar_banco"))
        self.banco_sello = QLabel("")
        self.banco_sello.setWordWrap(True)
        self.banco_sello.setAccessibleName(TX.t("check.resultado_banco_pruebas"))
        self.banco_txt = _texto(mono)
        self.banco_txt.setAccessibleName(TX.t("check.vectores_resultados"))
        w = QWidget()
        lw = QVBoxLayout(w)
        f2 = QHBoxLayout()
        for x in (self.vectores, self.semilla, self.cantidad):
            f2.addWidget(x)
        f2.addStretch(1)
        f2.addWidget(self.btn_banco)
        self.btn_por_que_banco = QPushButton(TX.t("check.muestrame"))
        self.btn_por_que_banco.setToolTip(TX.t("check.traza_e_banco_f"))
        f2.addWidget(self.btn_por_que_banco)
        lw.addLayout(f2)
        lw.addWidget(self.referencia)
        lw.addWidget(self.csv)
        lw.addWidget(self.banco_sello)
        lw.addWidget(self.banco_txt, 1)
        self.tabs.addTab(w, TX.t("check.banco_pruebas"))

        # -- aserciones ---------------------------------------------------------------------
        self.asercion = QLineEdit()
        self.asercion.setPlaceholderText(TX.t("check.si_ab_entonces"))
        self.asercion.setAccessibleName(TX.t("check.asercion"))
        self.defs = QPlainTextEdit()
        self.defs.setPlaceholderText(TX.t("check.definiciones_linea_ab_c"))
        self.defs.setAccessibleName(TX.t("check.definiciones_salidas"))
        self.btn_aser = QPushButton(TX.t("check.comprobar_asercion"))
        self.aser_sello = QLabel("")
        self.aser_sello.setWordWrap(True)
        self.aser_sello.setAccessibleName(TX.t("check.resultado_asercion"))
        w = QWidget()
        lw = QVBoxLayout(w)
        lw.addWidget(self.asercion)
        lw.addWidget(self.defs)
        fa = QHBoxLayout()
        fa.addWidget(self.btn_aser)
        self.btn_por_que_aser = QPushButton(TX.t("check.muestrame"))
        self.btn_por_que_aser.setToolTip(TX.t("check.traza_e_asercion_contrastada"))
        fa.addWidget(self.btn_por_que_aser)
        fa.addStretch(1)
        lw.addLayout(fa)
        lw.addWidget(self.aser_sello)
        self.aser_txt = _texto(mono)
        self.aser_txt.setAccessibleName(TX.t("check.explicacion_asercion"))
        lw.addWidget(self.aser_txt, 1)
        self.tabs.addTab(w, TX.t("check.aserciones"))

        # -- testabilidad -------------------------------------------------------------------
        self.btn_test = QPushButton(TX.t("check.analizar_circuito_editor"))
        self.test_txt = _texto(mono)
        self.test_txt.setAccessibleName(TX.t("check.fallos_vectores_prueba"))
        w = QWidget()
        lw = QVBoxLayout(w)
        ft = QHBoxLayout()
        ft.addWidget(self.btn_test)
        self.btn_por_que_test = QPushButton(TX.t("check.muestrame"))
        self.btn_por_que_test.setToolTip(TX.t("check.traza_e_atpg_cada"))
        ft.addWidget(self.btn_por_que_test)
        ft.addStretch(1)
        lw.addLayout(ft)
        lw.addWidget(self.test_txt, 1)
        self.tabs.addTab(w, TX.t("check.testabilidad"))

        # -- temporización (DL-5) -----------------------------------------------------------
        self.riesgo_expr = QLineEdit()
        self.riesgo_expr.setPlaceholderText(TX.t("check.sop_pos_tal_como"))
        self.riesgo_expr.setAccessibleName(TX.t("check.expresion_buscar_riesgos"))
        self.riesgo_forma = QComboBox()
        self.riesgo_forma.addItem(TX.t("check.sop_riesgos"), "sop")
        self.riesgo_forma.addItem(TX.t("check.pos_riesgos"), "pos")
        self.riesgo_forma.setAccessibleName(TX.t("check.forma_expresion"))
        self.btn_riesgos = QPushButton(TX.t("check.buscar_riesgos"))
        self.retardo = QLineEdit("1")
        self.retardo.setAccessibleName(TX.t("check.retardo_propagacion_puerta"))
        self.retardo.setPlaceholderText("tpd")
        self.tcd = QLineEdit("")
        self.tcd.setAccessibleName(TX.t("check.retardo_contaminacion_modelo_ventana"))
        self.tcd.setPlaceholderText("tcd")
        self.modelo = QComboBox()
        for k, label in digital_lab.MODELOS_RETARDO:
            self.modelo.addItem(TX.tr(label), k)
        self.modelo.setAccessibleName(TX.t("check.modelo_retardo"))
        self.laxa = QCheckBox(TX.t("check.puertas_laxas"))
        self.hasta = QLineEdit("")
        self.hasta.setPlaceholderText(TX.t("check.hasta_t_vacio_hasta"))
        self.hasta.setAccessibleName(TX.t("check.instante_final_simulacion"))
        self.por_puerta = QLineEdit("")
        self.por_puerta.setPlaceholderText(TX.t("check.retardos_puerta_and_not"))
        self.por_puerta.setAccessibleName(TX.t("check.retardos_puertas_concretas"))
        self.btn_guardar_ret = QPushButton(TX.t("check.guardar_diseno"))
        self.btn_guardar_ret.setToolTip(TX.t("check.guarda_estos_retardos_puertas"))
        self.tr_desde = QLineEdit("")
        self.tr_desde.setPlaceholderText(TX.t("check.desde_b"))
        self.tr_desde.setAccessibleName(TX.t("check.valores_entradas_antes_transicion"))
        self.tr_hasta = QLineEdit("")
        self.tr_hasta.setPlaceholderText(TX.t("check.hasta_demas_no_cambian"))
        self.tr_hasta.setAccessibleName(TX.t("check.entradas_cambian_valor_final"))
        self.tr_modelo = QComboBox()
        for k, label in digital_lab.MODELOS_CARRERA:
            self.tr_modelo.addItem(TX.tr(label), k)
        self.tr_modelo.setAccessibleName(TX.t("check.donde_hay_retardo_analisis"))
        self.btn_transicion = QPushButton(TX.t("check.analizar_transicion"))
        self.onda = OndaWidget()
        self.btn_sim = QPushButton(TX.t("check.simular_retardos"))
        self.btn_vcd = QPushButton(TX.t("check.exportar_vcd"))
        self.btn_vcd.setToolTip(TX.t("check.guarda_ultima_simulacion_formato"))
        self.btn_vcd.setEnabled(False)
        self.btn_por_que = QPushButton(TX.t("check.muestrame"))
        self.btn_por_que.setToolTip(TX.t("check.abre_simulacion_paso_paso"))
        self.tiempo_txt = _texto(mono)
        self.tiempo_txt.setAccessibleName(TX.t("check.riesgos_cambios_glitches"))
        w = QWidget()
        lw = QVBoxLayout(w)
        f3 = QHBoxLayout()
        f3.addWidget(self.riesgo_expr, 1)
        f3.addWidget(self.riesgo_forma)
        f3.addWidget(self.btn_riesgos)
        lw.addLayout(f3)
        f4 = QHBoxLayout()
        for x in (QLabel("tpd"), self.retardo, QLabel("tcd"), self.tcd, self.modelo, self.laxa,
                  self.hasta):
            f4.addWidget(x)
        f4.addWidget(self.btn_sim)
        f4.addWidget(self.btn_vcd)
        f4.addWidget(self.btn_por_que)
        lw.addLayout(f4)
        f6 = QHBoxLayout()
        f6.addWidget(self.por_puerta, 1)
        f6.addWidget(self.btn_guardar_ret)
        lw.addLayout(f6)
        f5 = QHBoxLayout()
        for x in (self.tr_desde, self.tr_hasta, self.tr_modelo, self.btn_transicion):
            f5.addWidget(x)
        lw.addLayout(f5)
        lw.addWidget(self.onda)
        lw.addWidget(self.tiempo_txt, 1)
        self.tabs.addTab(w, TX.t("check.temporizacion"))

        QVBoxLayout(self).addWidget(self.tabs)
        self.btn_riesgos.clicked.connect(self.buscar_riesgos)
        self.btn_sim.clicked.connect(self.simular)
        self.btn_transicion.clicked.connect(self.analizar_transicion)
        self.btn_guardar_ret.clicked.connect(self.guardar_retardos)
        self.btn_vcd.clicked.connect(self.exportar_vcd)
        self.btn_por_que.clicked.connect(lambda: self.por_que_simulacion.emit(
            entrada(self.retardo.text()), self.modelo.currentData(), entrada(self.tcd.text()),
            entrada(self.hasta.text())))
        self.modelo.currentIndexChanged.connect(self._sync_modelo)
        self._sync_modelo()
        self.btn_eq.clicked.connect(self.comprobar)
        self.btn_cargar.clicked.connect(self._cargar)
        self.btn_banco.clicked.connect(self.ejecutar_banco)
        self.btn_aser.clicked.connect(self.comprobar_asercion)
        self.btn_test.clicked.connect(self.analizar)
        self.btn_por_que_eq.clicked.connect(lambda: self.por_que("equivalencia"))
        self.btn_contraejemplo.clicked.connect(self.ver_contraejemplo)
        self.btn_por_que_banco.clicked.connect(lambda: self.por_que("banco"))
        self.btn_por_que_aser.clicked.connect(lambda: self.por_que("asercion"))
        self.btn_por_que_test.clicked.connect(lambda: self.por_que("atpg"))
        self.origen.currentIndexChanged.connect(self._sync)
        self._sync()

    def _sync(self) -> None:
        o = self.origen.currentData()
        self.a.setEnabled(o == "texto")
        self.b.setEnabled(o != "diseno")
        self.btn_cargar.setEnabled(o == "diseno")

    def _editor(self):
        if self._diseno is None:
            raise digital_lab.ValidationError("INVALID_DESIGN: " + TX.t("check.sin_editor_conectado"))
        return self._diseno()

    # -- acciones ----------------------------------------------------------------------
    def comprobar(self) -> None:
        o, m = self.origen.currentData(), self.metodo.currentData()
        self._contraejemplo = None
        self.btn_contraejemplo.setEnabled(False)
        try:
            if o == "texto":
                r = digital_lab.comprobar(self.a.text(), self.b.text(), m)
            elif o == "circuito":
                r = digital_lab.comprobar_circuito(self._editor(), self.b.text(), m)
            else:
                if not self.json_b:
                    raise digital_lab.ValidationError("INVALID_DESIGN: " + TX.t("check.carga_antes_diseno"))
                r = digital_lab.comprobar_circuitos(self._editor().to_json(), self.json_b, m)
        except AcademicCoreError as exc:
            self.eq_sello.setText("✘ " + _msg(exc))
            self.eq_txt.clear()
            return
        self.eq_sello.setText(TX.mensaje(r.sello))
        if o != "texto":
            try:
                self._contraejemplo = digital_lab.contraejemplo_en_esquema(
                    r, self._editor(), o, self.b.text())
            except AcademicCoreError:
                self._contraejemplo = None
        self.btn_contraejemplo.setEnabled(self._contraejemplo is not None)
        txt = TX.mensaje(r.explicacion())
        if r.redes_a:
            txt += TX.t("check.redes_primer_circuito") + ", ".join(f"{k}={v}" for k, v in r.redes_a.items())
            txt += TX.t("check.redes_segundo_circuito") + ", ".join(f"{k}={v}" for k, v in r.redes_b.items())
        self.eq_txt.setPlainText(txt)

    def ver_contraejemplo(self) -> None:
        if self._contraejemplo is not None:
            entradas, ids = self._contraejemplo
            self.contraejemplo.emit(dict(entradas), list(ids))

    def _cargar(self) -> None:  # pragma: no cover - diálogo del sistema
        path, _ = QFileDialog.getOpenFileName(self, TX.t("check.diseno_comparar"), "",
                                              TX.t("check.json_json"))
        if path:
            with open(path, encoding="utf-8") as fh:
                self.cargar_json(fh.read())

    def cargar_json(self, texto: str) -> None:
        self.json_b = texto
        self.eq_sello.setText(TX.t("check.diseno_cargado_comparar"))

    def ejecutar_banco(self) -> None:
        try:
            modo = self.vectores.currentData()
            fuente = self.csv.toPlainText() if modo == "csv" else modo
            r = digital_lab.banco_de_pruebas(self._editor(), fuente, self.referencia.text(),
                                             self.semilla.value(), self.cantidad.value())
        except AcademicCoreError as exc:
            self.banco_sello.setText("✘ " + _msg(exc))
            self.banco_txt.clear()
            return
        self.banco_sello.setText(TX.mensaje(r.sello))
        self.banco_txt.setPlainText(TX.mensaje(r.tabla()))

    def comprobar_asercion(self) -> None:
        try:
            r = digital_lab.asercion(self.asercion.text(), self.defs.toPlainText(),
                                     self.metodo.currentData())
        except AcademicCoreError as exc:
            self.aser_sello.setText("✘ " + _msg(exc))
            return
        self.aser_sello.setText(TX.mensaje(r.sello))

    def por_que(self, que: str) -> None:
        """«Muéstrame por qué» (DL-7) de una pestaña de comprobación: la traza E0 en su detalle."""
        destino = {"equivalencia": self.eq_txt, "banco": self.banco_txt,
                   "asercion": self.aser_txt, "atpg": self.test_txt}[que]
        try:
            o = self.origen.currentData()
            diseno = self._editor() if (que in ("banco", "atpg") or
                                        (que == "equivalencia" and o != "texto")) else None
            modo = self.vectores.currentData()
            v = digital_lab.por_que_comprobacion(
                que, diseno, origen=o, a=self.a.text(), b=self.b.text(), diseno_b=self.json_b,
                metodo=self.metodo.currentData(),
                vectores=self.csv.toPlainText() if modo == "csv" else modo,
                referencia=self.referencia.text(), semilla=self.semilla.value(),
                cantidad=self.cantidad.value(), texto_asercion=self.asercion.text(),
                definiciones=self.defs.toPlainText())
        except AcademicCoreError as exc:
            destino.setPlainText("✘ " + _msg(exc))
            return
        destino.setPlainText(TX.mensaje(v.texto))

    def _sync_modelo(self) -> None:
        ventana = self.modelo.currentData() == "ventana"
        self.tcd.setEnabled(ventana)
        self.laxa.setEnabled(ventana)

    def buscar_riesgos(self) -> None:
        try:
            self.tiempo_txt.setPlainText(TX.mensaje(digital_lab.riesgos(self.riesgo_expr.text(),
                                                             self.riesgo_forma.currentData())))
        except AcademicCoreError as exc:
            self.tiempo_txt.setPlainText("✘ " + _msg(exc))

    def guardar_retardos(self) -> None:
        try:
            n = digital_lab.guardar_retardos(self._editor(), entrada_pares(self.por_puerta.text()))
        except AcademicCoreError as exc:
            self.tiempo_txt.setPlainText("✘ " + _msg(exc))
            return
        self.tiempo_txt.setPlainText(TX.t("check.retardos_guardados_puerta_diseno", n=n, v='s' if n != 1 else ''))

    def analizar_transicion(self) -> None:
        try:
            self.tiempo_txt.setPlainText(TX.mensaje(digital_lab.analizar_transicion(
                self._editor(), self.tr_desde.text(), self.tr_hasta.text(),
                self.tr_modelo.currentData())))
        except AcademicCoreError as exc:
            self.tiempo_txt.setPlainText("✘ " + _msg(exc))

    def simular(self) -> None:
        try:
            r = digital_lab.simular_con_retardos(
                self._editor(), entrada(self.retardo.text()), self.modelo.currentData(),
                entrada(self.tcd.text()), self.laxa.isChecked(), entrada(self.hasta.text()),
                entrada_pares(self.por_puerta.text()))
            self.tiempo_txt.setPlainText(TX.mensaje(r.texto))
            self.onda.set_traza(r.traza, list(r.redes))
            self._simulacion = r
            self.btn_vcd.setEnabled(True)
        except AcademicCoreError as exc:
            self.tiempo_txt.setPlainText("✘ " + _msg(exc))

    def vcd_texto(self) -> str | None:
        """VCD de la última simulación (``None`` si aún no se ha simulado)."""
        r = getattr(self, "_simulacion", None)
        return digital_lab.exportar_vcd(r) if r is not None else None

    def exportar_vcd(self) -> None:  # pragma: no cover - diálogo del sistema
        texto = self.vcd_texto()
        if texto is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, TX.t("check.exportar_vcd_2"), "simulacion.vcd",
                                              TX.t("check.value_change_dump_vcd"))
        if path:
            with open(path, "w", encoding="ascii") as fh:
                fh.write(texto)

    def analizar(self) -> None:
        try:
            self.test_txt.setPlainText(TX.mensaje(digital_lab.testabilidad(self._editor(),
                                                                 self.metodo.currentData())))
        except AcademicCoreError as exc:
            self.test_txt.setPlainText("✘ " + _msg(exc))
