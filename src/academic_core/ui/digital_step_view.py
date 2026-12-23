# SPDX-License-Identifier: MIT
"""DL-7: pestaña «Paso a paso» del laboratorio de Diseño Digital.

Simula **una vez** el circuito del editor con el motor ampliado (DL-5) y el registro de
causas, y deja recorrer la historia hacia delante y hacia atrás: evento, instante, cambio
de una red, flanco y puntos de parada. Cada paso se explica con plantillas en tres niveles;
el camino causal se resalta en el esquema (seleccionándolo en el editor). El modo estudio
oculta el siguiente cambio y corrige la predicción. Toda la lógica está en
``application.digital_lab`` y ``domain.digital.digital2.pasos``."""

from __future__ import annotations

from PySide6.QtCore import QTimer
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
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_lab
from academic_core.domain.digital.digital2.pasos import Estudio, Reproductor
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX
from academic_core.ui.regional import entrada


def _msg(exc: AcademicCoreError) -> str:
    return TX.error(exc, str(exc).split(": ", 1)[-1])


class DigitalStepView(QWidget):
    def __init__(self, parent=None, diseno=None, resaltar=None):
        super().__init__(parent)
        self._diseno = diseno            # callable → DigitalDesign del editor
        self._resaltar = resaltar        # callable(ids) → resalta en el esquema
        self.vista: digital_lab.PasoAPasoVista | None = None
        self.rep: Reproductor | None = None
        self.estudio: Estudio | None = None
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)

        self.retardo = QLineEdit("1")
        self.retardo.setAccessibleName(TX.t("step.retardo_propagacion_puerta"))
        self.modelo = QComboBox()
        for k, label in digital_lab.MODELOS_RETARDO:
            self.modelo.addItem(TX.tr(label), k)
        self.modelo.setAccessibleName(TX.t("step.modelo_retardo"))
        self.tcd = QLineEdit("")
        self.tcd.setPlaceholderText("tcd")
        self.tcd.setAccessibleName(TX.t("step.retardo_contaminacion_modelo_ventana"))
        self.hasta = QLineEdit("")
        self.hasta.setPlaceholderText(TX.t("step.hasta_t_vacio_hasta"))
        self.hasta.setAccessibleName(TX.t("step.instante_final_simulacion"))
        self.btn_preparar = QPushButton(TX.t("step.simular_paso_paso"))

        self.btn_inicio = QPushButton("⏮")
        self.btn_inicio.setToolTip(TX.t("step.arranque_t"))
        self.btn_inst_ant = QPushButton("◀◀")
        self.btn_inst_ant.setToolTip(TX.t("step.instante_anterior"))
        self.btn_ant = QPushButton("◀")
        self.btn_ant.setToolTip(TX.t("step.evento_anterior_retroceder"))
        self.btn_sig = QPushButton("▶")
        self.btn_sig.setToolTip(TX.t("step.siguiente_evento"))
        self.btn_inst_sig = QPushButton("▶▶")
        self.btn_inst_sig.setToolTip(TX.t("step.siguiente_instante"))
        self.btn_fin = QPushButton("⏭")
        self.btn_fin.setToolTip(TX.t("step.final"))
        for b, n in ((self.btn_inicio, TX.t("step.ir_arranque")), (self.btn_inst_ant, TX.t("step.instante_anterior")),
                     (self.btn_ant, TX.t("step.evento_anterior")), (self.btn_sig, TX.t("step.siguiente_evento")),
                     (self.btn_inst_sig, TX.t("step.siguiente_instante")), (self.btn_fin, TX.t("step.ir_final"))):
            b.setAccessibleName(n)
        self.btn_reproducir = QPushButton(TX.t("step.reproducir"))
        self.btn_reproducir.setCheckable(True)
        self.btn_reproducir.setAccessibleName(TX.t("step.reproducir_simulacion_evento_evento"))
        self.velocidad = QSpinBox()
        self.velocidad.setRange(50, 5000)
        self.velocidad.setSingleStep(50)
        self.velocidad.setValue(600)
        self.velocidad.setSuffix(TX.t("step.sufijo_ms_evento"))
        self.velocidad.setAccessibleName(TX.t("step.velocidad_reproduccion"))
        self._timer = QTimer(self)
        self.red = QComboBox()
        self.red.setAccessibleName(TX.t("step.red_buscar_cambios_flancos"))
        self.btn_cambio = QPushButton(TX.t("step.hasta_cambie"))
        self.btn_subida = QPushButton(TX.t("step.flanco"))
        self.btn_bajada = QPushButton(TX.t("step.flanco_2"))
        self.paradas = QLineEdit("")
        self.paradas.setPlaceholderText(TX.t("step.parar_cuando_cambie_n"))
        self.paradas.setAccessibleName(TX.t("step.redes_punto_parada"))
        self.btn_continuar = QPushButton(TX.t("step.continuar"))
        self.nivel = QComboBox()
        for k, label in digital_lab.NIVELES_PASO:
            self.nivel.addItem(TX.tr(label), k)
        self.nivel.setCurrentIndex(1)
        self.nivel.setAccessibleName(TX.t("step.nivel_detalle_explicacion"))
        self.posicion = QLabel(TX.t("step.sin_simular"))
        self.posicion.setAccessibleName(TX.t("step.posicion_simulacion"))
        self.texto = QPlainTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setFont(mono)
        self.texto.setAccessibleName(TX.t("step.explicacion_paso"))
        self.tabla = QTableWidget(0, 2)
        self.tabla.setHorizontalHeaderLabels([TX.t("step.red"), TX.t("step.valor")])
        self.tabla.setAccessibleName(TX.t("step.estado_todas_redes"))
        self.modo_estudio = QCheckBox(TX.t("step.modo_estudio_oculta_resultado"))
        self.pregunta = QLabel("")
        self.pregunta.setWordWrap(True)
        self.respuesta = QLineEdit("")
        self.respuesta.setPlaceholderText(TX.t("step.valores_respuesta"))
        self.respuesta.setAccessibleName(TX.t("step.tu_prediccion"))
        self.btn_responder = QPushButton(TX.t("step.responder"))
        self.marcador = QLabel("")
        self.btn_md = QPushButton(TX.t("step.exportar_markdown"))
        self.btn_tex = QPushButton(TX.t("step.exportar_latex"))
        self.btn_pdf = QPushButton(TX.t("step.exportar_pdf"))
        self.btn_e0 = QPushButton(TX.t("step.comprobar_e"))
        self.btn_e0.setToolTip(TX.t("step.traza_explicable_digital_simulate"))

        lw = QVBoxLayout(self)
        f1 = QHBoxLayout()
        for x in (QLabel("tpd"), self.retardo, self.modelo, QLabel("tcd"), self.tcd, self.hasta,
                  self.btn_preparar):
            f1.addWidget(x)
        lw.addLayout(f1)
        f2 = QHBoxLayout()
        for x in (self.btn_inicio, self.btn_inst_ant, self.btn_ant, self.btn_sig, self.btn_inst_sig,
                  self.btn_fin, self.btn_reproducir, self.velocidad, self.posicion):
            f2.addWidget(x)
        f2.addStretch(1)
        f2.addWidget(QLabel(TX.t("step.detalle")))
        f2.addWidget(self.nivel)
        lw.addLayout(f2)
        f3 = QHBoxLayout()
        for x in (self.red, self.btn_cambio, self.btn_subida, self.btn_bajada, self.paradas,
                  self.btn_continuar):
            f3.addWidget(x)
        lw.addLayout(f3)
        f4 = QHBoxLayout()
        f4.addWidget(self.texto, 3)
        f4.addWidget(self.tabla, 1)
        lw.addLayout(f4, 1)
        f5 = QHBoxLayout()
        for x in (self.modo_estudio, self.pregunta, self.respuesta, self.btn_responder, self.marcador):
            f5.addWidget(x)
        lw.addLayout(f5)
        f6 = QHBoxLayout()
        for x in (self.btn_md, self.btn_tex, self.btn_pdf, self.btn_e0):
            f6.addWidget(x)
        f6.addStretch(1)
        lw.addLayout(f6)

        self.btn_preparar.clicked.connect(self.preparar)
        self.btn_inicio.clicked.connect(lambda: self._mover(lambda r: r.ir(0)))
        self.btn_fin.clicked.connect(lambda: self._mover(lambda r: r.ir(len(r.h))))
        self.btn_ant.clicked.connect(lambda: self._mover(Reproductor.anterior))
        self.btn_sig.clicked.connect(lambda: self._mover(Reproductor.siguiente))
        self.btn_inst_ant.clicked.connect(lambda: self._mover(Reproductor.instante_anterior))
        self.btn_inst_sig.clicked.connect(lambda: self._mover(Reproductor.siguiente_instante))
        self.btn_cambio.clicked.connect(lambda: self._mover(lambda r: r.hasta_cambio(self.red.currentData())))
        self.btn_subida.clicked.connect(lambda: self._mover(lambda r: r.hasta_flanco(self.red.currentData(), "subida")))
        self.btn_bajada.clicked.connect(lambda: self._mover(lambda r: r.hasta_flanco(self.red.currentData(), "bajada")))
        self.btn_continuar.clicked.connect(self.continuar)
        self.nivel.currentIndexChanged.connect(self._mostrar)
        self.modo_estudio.toggled.connect(self._sync_estudio)
        self.btn_responder.clicked.connect(self.responder)
        self.btn_md.clicked.connect(lambda: self._exportar("markdown"))
        self.btn_tex.clicked.connect(lambda: self._exportar("latex"))
        self.btn_pdf.clicked.connect(self._exportar_pdf)
        self.btn_reproducir.toggled.connect(self._reproducir)
        self._timer.timeout.connect(self._tic)
        self.velocidad.valueChanged.connect(self._timer.setInterval)
        self.btn_e0.clicked.connect(self.comprobar_e0)
        self._sync_estudio()
        self._habilitar(False)

    # -- estado ----------------------------------------------------------------------------
    def _habilitar(self, on: bool) -> None:
        for b in (self.btn_inicio, self.btn_inst_ant, self.btn_ant, self.btn_sig, self.btn_inst_sig,
                  self.btn_fin, self.btn_cambio, self.btn_subida, self.btn_bajada, self.btn_continuar,
                  self.btn_md, self.btn_tex, self.btn_pdf, self.btn_e0, self.modo_estudio,
                  self.btn_reproducir):
            b.setEnabled(on)
        if not on:
            self.btn_reproducir.setChecked(False)

    def desde_simulacion(self, retardo: str, modelo: str, tcd: str = "", hasta: str = "") -> None:
        """«Muéstrame por qué» desde la pestaña «Temporización»: mismos parámetros, se simula
        aquí y se queda en el último cambio de una salida (o al final)."""
        self.retardo.setText(retardo)
        i = self.modelo.findData(modelo)
        if i >= 0:
            self.modelo.setCurrentIndex(i)
        self.tcd.setText(tcd)
        self.hasta.setText(hasta)
        self.preparar()
        if self.rep is not None:
            salidas = {r for n, r in self.vista.redes if "→" in n}
            ult = [p.i for p in self.vista.historia.pasos if p.cambia and p.red in salidas]
            self.rep.ir(ult[-1] + 1 if ult else len(self.rep.h))
            self._mostrar()

    def preparar(self) -> None:
        self.btn_reproducir.setChecked(False)
        if self._diseno is None:
            self.texto.setPlainText(TX.t("step.no_hay_editor_circuito"))
            return
        try:
            self.vista = digital_lab.preparar_paso_a_paso(
                self._diseno(), entrada(self.retardo.text()), self.modelo.currentData(),
                entrada(self.tcd.text()), False, entrada(self.hasta.text()))
        except AcademicCoreError as exc:
            self.vista = self.rep = None
            self.texto.setPlainText("✘ " + _msg(exc))
            self._habilitar(False)
            return
        self.rep = Reproductor(self.vista.historia)
        self.red.clear()
        for nombre, r in self.vista.redes:
            self.red.addItem(nombre, r)
        self.modo_estudio.setChecked(False)
        self._habilitar(True)
        self._mostrar()

    def _mover(self, accion) -> None:
        if self.rep is None or self.estudio is not None:   # en modo estudio se avanza respondiendo
            return
        try:
            accion(self.rep)
        except AcademicCoreError as exc:
            self.texto.setPlainText("✘ " + _msg(exc))
            return
        self._mostrar()

    def continuar(self) -> None:
        if self.rep is None or self.vista is None:
            return
        por_nombre = {n.split("→")[0]: r for n, r in self.vista.redes} | {n: r for n, r in self.vista.redes}
        nombres = [x.strip() for x in self.paradas.text().replace(";", ",").split(",") if x.strip()]
        faltan = [x for x in nombres if x not in por_nombre]
        if faltan:
            self.texto.setPlainText(TX.t("step.no_son_redes_circuito") + ", ".join(faltan))
            return
        self.rep.paradas = {por_nombre[x] for x in nombres}
        self._mover(Reproductor.continuar)

    def _mostrar(self) -> None:
        if self.rep is None or self.vista is None:
            return
        r, v = self.rep, self.vista
        self.posicion.setText(TX.t("step.evento_t", pos=r.pos, v=len(r.h), ahora=r.ahora))
        est = r.estado()
        filas = sorted((v.nombres.get(k, k), val) for k, val in est.items())
        self.tabla.setRowCount(len(filas))
        for k, (n, val) in enumerate(filas):
            self.tabla.setItem(k, 0, QTableWidgetItem(n))
            self.tabla.setItem(k, 1, QTableWidgetItem(val))
        if r.pos == 0:
            self.texto.setPlainText(TX.t("step.arranque_t_valores_iniciales"))
            self._marcar([])
            return
        i = r.pos - 1
        self.texto.setPlainText(TX.mensaje(digital_lab.explicar_paso(v, i, self.nivel.currentData())))
        self._marcar(digital_lab.resaltado(v, i))

    def _marcar(self, ids) -> None:
        if self._resaltar is not None:
            self._resaltar(ids)

    # -- reproducción animada ---------------------------------------------------------------
    def _reproducir(self, on: bool) -> None:
        if on and (self.rep is None or self.estudio is not None):
            self.btn_reproducir.setChecked(False)
            return
        self.btn_reproducir.setText(TX.t("step.pausa") if on else TX.t("step.reproducir"))
        if on:
            if self.rep.pos >= len(self.rep.h):
                self.rep.ir(0)
            self._timer.start(self.velocidad.value())
        else:
            self._timer.stop()

    def _tic(self) -> None:
        if self.rep is None or not self.rep.siguiente():
            self.btn_reproducir.setChecked(False)
            return
        self._mostrar()
        if self.rep.pos >= len(self.rep.h):
            self.btn_reproducir.setChecked(False)

    # -- modo estudio ---------------------------------------------------------------------
    def _sync_estudio(self) -> None:
        on = self.modo_estudio.isChecked() and self.vista is not None
        if on:
            self.btn_reproducir.setChecked(False)
        for x in (self.pregunta, self.respuesta, self.btn_responder, self.marcador):
            x.setVisible(on)
        if on:
            self.estudio = Estudio(self.vista.historia, nombres=self.vista.nombres)
            self.estudio.r.ir(self.rep.pos)
            self.rep = self.estudio.r
            self._pregunta()
        else:
            self.estudio = None
        self._mostrar()

    def _pregunta(self) -> None:
        q = self.estudio.pregunta() if self.estudio else None
        self.pregunta.setText(TX.mensaje(q) if q else TX.t("step.no_quedan_cambios_predecir"))
        self.btn_responder.setEnabled(q is not None)
        self.marcador.setText(f"{self.estudio.aciertos}/{self.estudio.preguntas}" if self.estudio else "")

    def responder(self) -> None:
        if self.estudio is None:
            return
        try:
            c = self.estudio.responder(self.respuesta.text())
        except AcademicCoreError as exc:
            self.pregunta.setText("✘ " + _msg(exc))
            return
        self.respuesta.clear()
        self._mostrar()
        self.texto.setPlainText(TX.mensaje(c.explicacion))
        self._pregunta()

    # -- exportar y E0 -----------------------------------------------------------------------
    def demostracion(self, formato: str) -> str | None:
        if self.vista is None:
            return None
        return digital_lab.exportar_demostracion(self.vista, formato, self.nivel.currentData(), TX.mensaje)

    def _exportar(self, formato: str) -> None:  # pragma: no cover - diálogo del sistema
        texto = self.demostracion(formato)
        if texto is None:
            return
        ext = "md" if formato == "markdown" else "tex"
        path, _ = QFileDialog.getSaveFileName(self, TX.t("step.exportar_demostracion"), f"simulacion.{ext}",
                                              f"*.{ext}")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(texto)

    def demostracion_pdf(self, ruta) -> str | None:
        """Escribe la demostración en PDF (Qt, A4) y devuelve la ruta (``None`` sin simular)."""
        texto = self.demostracion("html")
        if texto is None:
            return None
        from academic_core.ui.informe_pdf import html_a_pdf
        return str(html_a_pdf(texto, ruta, TX.t("step.simulacion_paso_paso")))

    def _exportar_pdf(self) -> None:  # pragma: no cover - diálogo del sistema
        if self.vista is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, TX.t("step.exportar_demostracion"), "simulacion.pdf", "*.pdf")
        if path:
            self.demostracion_pdf(path)

    def comprobar_e0(self) -> None:
        if self.vista is None:
            return
        try:
            self.texto.setPlainText(TX.mensaje(digital_lab.comprobar_paso_a_paso(self.vista)))
        except AcademicCoreError as exc:
            self.texto.setPlainText("✘ " + _msg(exc))
