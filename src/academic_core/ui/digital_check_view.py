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
from academic_core.ui.digital_onda5 import OndaWidget

ORIGENES = (("texto", "Dos funciones escritas"), ("circuito", "Circuito del editor ↔ función"),
            ("diseno", "Circuito del editor ↔ diseño guardado"))
VECTORES = (("exhaustivo", "Exhaustivo"), ("aleatorio", "Aleatorio sembrado"), ("csv", "CSV"))


def _msg(exc: AcademicCoreError) -> str:
    return exc.message.split(": ", 1)[-1]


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
            self.origen.addItem(label, k)
        self.origen.setAccessibleName("Qué se compara")
        self.metodo = QComboBox()
        for k, label in digital_lab.METODOS_EQUIV:
            self.metodo.addItem(label, k)
        self.metodo.setAccessibleName("Método de comprobación")
        self.a = QLineEdit()
        self.a.setPlaceholderText("Primera función, p. ej. (A + B)(A + C)")
        self.a.setAccessibleName("Primera función")
        self.b = QLineEdit()
        self.b.setPlaceholderText("Segunda función, p. ej. A + BC   o   F(A,B,C) = Σm(…) + d(…)")
        self.b.setAccessibleName("Segunda función")
        self.btn_cargar = QPushButton("Cargar diseño…")
        self.btn_eq = QPushButton("Comprobar")
        self.btn_eq.setAccessibleName("Comprobar la equivalencia")
        self.eq_sello = QLabel("")
        self.eq_sello.setWordWrap(True)
        self.eq_sello.setAccessibleName("Sello de la equivalencia")
        self.eq_txt = _texto(mono)
        self.eq_txt.setAccessibleName("Detalle de la equivalencia")
        w = QWidget()
        lw = QVBoxLayout(w)
        f1 = QHBoxLayout()
        f1.addWidget(self.origen)
        f1.addWidget(self.metodo)
        f1.addWidget(self.btn_cargar)
        f1.addStretch(1)
        f1.addWidget(self.btn_eq)
        self.btn_contraejemplo = QPushButton("Ver en el esquema")
        self.btn_contraejemplo.setToolTip("Pone las entradas del contraejemplo en el modo en vivo "
                                          "del editor y resalta dónde difiere")
        self.btn_contraejemplo.setEnabled(False)
        f1.addWidget(self.btn_contraejemplo)
        self._contraejemplo = None
        self.btn_por_que_eq = QPushButton("Muéstrame por qué")
        self.btn_por_que_eq.setToolTip("Traza E0 de la equivalencia, contrastada fila a fila")
        f1.addWidget(self.btn_por_que_eq)
        lw.addLayout(f1)
        lw.addWidget(self.a)
        lw.addWidget(self.b)
        lw.addWidget(self.eq_sello)
        lw.addWidget(self.eq_txt, 1)
        self.tabs.addTab(w, "Equivalencia")

        # -- banco de pruebas ---------------------------------------------------------------
        self.vectores = QComboBox()
        for k, label in VECTORES:
            self.vectores.addItem(label, k)
        self.vectores.setAccessibleName("Vectores de prueba")
        self.semilla = QSpinBox()
        self.semilla.setRange(0, 1_000_000)
        self.semilla.setValue(1)
        self.semilla.setPrefix("semilla ")
        self.semilla.setAccessibleName("Semilla de los vectores aleatorios")
        self.cantidad = QSpinBox()
        self.cantidad.setRange(1, 4096)
        self.cantidad.setValue(32)
        self.cantidad.setPrefix("vectores ")
        self.cantidad.setAccessibleName("Número de vectores")
        self.referencia = QLineEdit()
        self.referencia.setPlaceholderText("Función esperada sobre los nombres de las entradas, p. ej. A·B + C")
        self.referencia.setAccessibleName("Modelo de referencia")
        self.csv = QPlainTextEdit()
        self.csv.setPlaceholderText("CSV con cabecera: entradas y salidas esperadas por id\nA,B,C,or1\n0,0,1,1")
        self.csv.setAccessibleName("Vectores en CSV")
        self.btn_banco = QPushButton("Ejecutar banco")
        self.banco_sello = QLabel("")
        self.banco_sello.setWordWrap(True)
        self.banco_sello.setAccessibleName("Resultado del banco de pruebas")
        self.banco_txt = _texto(mono)
        self.banco_txt.setAccessibleName("Vectores y resultados")
        w = QWidget()
        lw = QVBoxLayout(w)
        f2 = QHBoxLayout()
        for x in (self.vectores, self.semilla, self.cantidad):
            f2.addWidget(x)
        f2.addStretch(1)
        f2.addWidget(self.btn_banco)
        self.btn_por_que_banco = QPushButton("Muéstrame por qué")
        self.btn_por_que_banco.setToolTip("Traza E0 del banco, con F8-Q contrastado con un "
                                          "evaluador de puertas propio")
        f2.addWidget(self.btn_por_que_banco)
        lw.addLayout(f2)
        lw.addWidget(self.referencia)
        lw.addWidget(self.csv)
        lw.addWidget(self.banco_sello)
        lw.addWidget(self.banco_txt, 1)
        self.tabs.addTab(w, "Banco de pruebas")

        # -- aserciones ---------------------------------------------------------------------
        self.asercion = QLineEdit()
        self.asercion.setPlaceholderText("si A·B entonces Y")
        self.asercion.setAccessibleName("Aserción")
        self.defs = QPlainTextEdit()
        self.defs.setPlaceholderText("Definiciones, una por línea:\nY = A·B + C")
        self.defs.setAccessibleName("Definiciones de salidas")
        self.btn_aser = QPushButton("Comprobar aserción")
        self.aser_sello = QLabel("")
        self.aser_sello.setWordWrap(True)
        self.aser_sello.setAccessibleName("Resultado de la aserción")
        w = QWidget()
        lw = QVBoxLayout(w)
        lw.addWidget(self.asercion)
        lw.addWidget(self.defs)
        fa = QHBoxLayout()
        fa.addWidget(self.btn_aser)
        self.btn_por_que_aser = QPushButton("Muéstrame por qué")
        self.btn_por_que_aser.setToolTip("Traza E0 de la aserción, contrastada fila a fila")
        fa.addWidget(self.btn_por_que_aser)
        fa.addStretch(1)
        lw.addLayout(fa)
        lw.addWidget(self.aser_sello)
        self.aser_txt = _texto(mono)
        self.aser_txt.setAccessibleName("Explicación de la aserción")
        lw.addWidget(self.aser_txt, 1)
        self.tabs.addTab(w, "Aserciones")

        # -- testabilidad -------------------------------------------------------------------
        self.btn_test = QPushButton("Analizar el circuito del editor")
        self.test_txt = _texto(mono)
        self.test_txt.setAccessibleName("Fallos y vectores de prueba")
        w = QWidget()
        lw = QVBoxLayout(w)
        ft = QHBoxLayout()
        ft.addWidget(self.btn_test)
        self.btn_por_que_test = QPushButton("Muéstrame por qué")
        self.btn_por_que_test.setToolTip("Traza E0 del ATPG, con cada fallo inyectado en un "
                                         "evaluador de puertas propio")
        ft.addWidget(self.btn_por_que_test)
        ft.addStretch(1)
        lw.addLayout(ft)
        lw.addWidget(self.test_txt, 1)
        self.tabs.addTab(w, "Testabilidad")

        # -- temporización (DL-5) -----------------------------------------------------------
        self.riesgo_expr = QLineEdit()
        self.riesgo_expr.setPlaceholderText("SOP o POS tal como se construye, p. ej. A'B + AC")
        self.riesgo_expr.setAccessibleName("Expresión para buscar riesgos")
        self.riesgo_forma = QComboBox()
        self.riesgo_forma.addItem("SOP (riesgos de 1)", "sop")
        self.riesgo_forma.addItem("POS (riesgos de 0)", "pos")
        self.riesgo_forma.setAccessibleName("Forma de la expresión")
        self.btn_riesgos = QPushButton("Buscar riesgos")
        self.retardo = QLineEdit("1")
        self.retardo.setAccessibleName("Retardo de propagación por puerta")
        self.retardo.setPlaceholderText("tpd")
        self.tcd = QLineEdit("")
        self.tcd.setAccessibleName("Retardo de contaminación (modelo de ventana)")
        self.tcd.setPlaceholderText("tcd")
        self.modelo = QComboBox()
        for k, label in digital_lab.MODELOS_RETARDO:
            self.modelo.addItem(label, k)
        self.modelo.setAccessibleName("Modelo de retardo")
        self.laxa = QCheckBox("puertas laxas")
        self.hasta = QLineEdit("")
        self.hasta.setPlaceholderText("hasta t (vacío: hasta que se asiente)")
        self.hasta.setAccessibleName("Instante final de la simulación")
        self.por_puerta = QLineEdit("")
        self.por_puerta.setPlaceholderText("retardos por puerta: and1=2, not1=3/5 (tplh/tphl)")
        self.por_puerta.setAccessibleName("Retardos de puertas concretas")
        self.btn_guardar_ret = QPushButton("Guardar en el diseño")
        self.btn_guardar_ret.setToolTip("Guarda estos retardos en las puertas del circuito: "
                                        "vuelven con el archivo y se usan al simular")
        self.tr_desde = QLineEdit("")
        self.tr_desde.setPlaceholderText("desde: A=0, B=1")
        self.tr_desde.setAccessibleName("Valores de las entradas antes de la transición")
        self.tr_hasta = QLineEdit("")
        self.tr_hasta.setPlaceholderText("hasta: A=1 (las demás no cambian)")
        self.tr_hasta.setAccessibleName("Entradas que cambian y su valor final")
        self.tr_modelo = QComboBox()
        for k, label in digital_lab.MODELOS_CARRERA:
            self.tr_modelo.addItem(label, k)
        self.tr_modelo.setAccessibleName("Dónde hay retardo en el análisis de la transición")
        self.btn_transicion = QPushButton("Analizar transición")
        self.onda = OndaWidget()
        self.btn_sim = QPushButton("Simular con retardos")
        self.btn_vcd = QPushButton("Exportar VCD…")
        self.btn_vcd.setToolTip("Guarda la última simulación en formato VCD (IEEE 1364) "
                                "para abrirla en un visor de ondas")
        self.btn_vcd.setEnabled(False)
        self.btn_por_que = QPushButton("Muéstrame por qué")
        self.btn_por_que.setToolTip("Abre la simulación en «Paso a paso», con la causa de cada cambio")
        self.tiempo_txt = _texto(mono)
        self.tiempo_txt.setAccessibleName("Riesgos, cambios y glitches")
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
        self.tabs.addTab(w, "Temporización")

        QVBoxLayout(self).addWidget(self.tabs)
        self.btn_riesgos.clicked.connect(self.buscar_riesgos)
        self.btn_sim.clicked.connect(self.simular)
        self.btn_transicion.clicked.connect(self.analizar_transicion)
        self.btn_guardar_ret.clicked.connect(self.guardar_retardos)
        self.btn_vcd.clicked.connect(self.exportar_vcd)
        self.btn_por_que.clicked.connect(lambda: self.por_que_simulacion.emit(
            self.retardo.text(), self.modelo.currentData(), self.tcd.text(), self.hasta.text()))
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
            raise digital_lab.ValidationError("INVALID_DESIGN: no hay editor de circuito conectado")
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
                    raise digital_lab.ValidationError("INVALID_DESIGN: carga antes el diseño "
                                                      "con el que comparar")
                r = digital_lab.comprobar_circuitos(self._editor().to_json(), self.json_b, m)
        except AcademicCoreError as exc:
            self.eq_sello.setText("✘ " + _msg(exc))
            self.eq_txt.clear()
            return
        self.eq_sello.setText(r.sello)
        if o != "texto":
            try:
                self._contraejemplo = digital_lab.contraejemplo_en_esquema(
                    r, self._editor(), o, self.b.text())
            except AcademicCoreError:
                self._contraejemplo = None
        self.btn_contraejemplo.setEnabled(self._contraejemplo is not None)
        txt = r.explicacion()
        if r.redes_a:
            txt += "\nRedes del primer circuito: " + ", ".join(f"{k}={v}" for k, v in r.redes_a.items())
            txt += "\nRedes del segundo circuito: " + ", ".join(f"{k}={v}" for k, v in r.redes_b.items())
        self.eq_txt.setPlainText(txt)

    def ver_contraejemplo(self) -> None:
        if self._contraejemplo is not None:
            entradas, ids = self._contraejemplo
            self.contraejemplo.emit(dict(entradas), list(ids))

    def _cargar(self) -> None:  # pragma: no cover - diálogo del sistema
        path, _ = QFileDialog.getOpenFileName(self, "Diseño con el que comparar", "",
                                              "JSON (*.json)")
        if path:
            with open(path, encoding="utf-8") as fh:
                self.cargar_json(fh.read())

    def cargar_json(self, texto: str) -> None:
        self.json_b = texto
        self.eq_sello.setText("Diseño cargado para comparar.")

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
        self.banco_sello.setText(r.sello)
        self.banco_txt.setPlainText(r.tabla())

    def comprobar_asercion(self) -> None:
        try:
            r = digital_lab.asercion(self.asercion.text(), self.defs.toPlainText(),
                                     self.metodo.currentData())
        except AcademicCoreError as exc:
            self.aser_sello.setText("✘ " + _msg(exc))
            return
        self.aser_sello.setText(r.sello)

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
        destino.setPlainText(v.texto)

    def _sync_modelo(self) -> None:
        ventana = self.modelo.currentData() == "ventana"
        self.tcd.setEnabled(ventana)
        self.laxa.setEnabled(ventana)

    def buscar_riesgos(self) -> None:
        try:
            self.tiempo_txt.setPlainText(digital_lab.riesgos(self.riesgo_expr.text(),
                                                             self.riesgo_forma.currentData()))
        except AcademicCoreError as exc:
            self.tiempo_txt.setPlainText("✘ " + _msg(exc))

    def guardar_retardos(self) -> None:
        try:
            n = digital_lab.guardar_retardos(self._editor(), self.por_puerta.text())
        except AcademicCoreError as exc:
            self.tiempo_txt.setPlainText("✘ " + _msg(exc))
            return
        self.tiempo_txt.setPlainText(f"✔ retardos guardados en {n} puerta{'s' if n != 1 else ''} "
                                     "del diseño (se guardan con el archivo)")

    def analizar_transicion(self) -> None:
        try:
            self.tiempo_txt.setPlainText(digital_lab.analizar_transicion(
                self._editor(), self.tr_desde.text(), self.tr_hasta.text(),
                self.tr_modelo.currentData()))
        except AcademicCoreError as exc:
            self.tiempo_txt.setPlainText("✘ " + _msg(exc))

    def simular(self) -> None:
        try:
            r = digital_lab.simular_con_retardos(
                self._editor(), self.retardo.text(), self.modelo.currentData(), self.tcd.text(),
                self.laxa.isChecked(), self.hasta.text(), self.por_puerta.text())
            self.tiempo_txt.setPlainText(r.texto)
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
        path, _ = QFileDialog.getSaveFileName(self, "Exportar VCD", "simulacion.vcd",
                                              "Value Change Dump (*.vcd)")
        if path:
            with open(path, "w", encoding="ascii") as fh:
                fh.write(texto)

    def analizar(self) -> None:
        try:
            self.test_txt.setPlainText(digital_lab.testabilidad(self._editor(),
                                                                 self.metodo.currentData()))
        except AcademicCoreError as exc:
            self.test_txt.setPlainText("✘ " + _msg(exc))
