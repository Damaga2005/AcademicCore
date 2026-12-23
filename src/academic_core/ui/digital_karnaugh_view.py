# SPDX-License-Identifier: MIT
"""Pestaña «Karnaugh y síntesis» del laboratorio digital (DL-2).

Vista pura sobre ``application.digital_lab``:

- escribe la función (expresión, ``F(A,B,C) = …`` o ``Σm(…) + d(…)``), elige agrupar
  unos (SOP) o ceros (POS) y el criterio de coste, y pulsa «Resolver»: se dibuja el
  mapa con los grupos de la solución en colores, todas las soluciones mínimas y la
  explicación de Quine-McCluskey + Petrick;
- «Tus grupos»: el alumno escribe sus grupos (``0,1,4,5; 3,7``) y recibe el
  diagnóstico de cada uno;
- «Síntesis»: AND-OR, OR-AND, solo NAND o solo NOR, con fan-in opcional; la red se
  puede abrir en el editor de circuito (señal ``abrir_en_editor``);
- «Multisalida»: varias funciones con términos compartidos.

Los errores de lectura van a la línea de estado, en español, sin ventanas emergentes.
"""

from __future__ import annotations

import threading

from PySide6.QtCore import QEventLoop, QObject, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFontDatabase
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_lab
from academic_core.domain.digital.control import Cancelado
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX
from academic_core.ui.theme import current_tokens
from academic_core.ui.workers import ServiceWorker

LETRAS = "abcdefghijklmnopqrstuvwxyz"


def _msg(exc: AcademicCoreError) -> str:
    return TX.error(exc)


#: rol de datos con el número de minitérmino de una celda del mapa
CELDA = Qt.ItemDataRole.UserRole + 1

class _Avance(QObject):
    """Lleva el avance del hilo del cálculo al de la interfaz (señal en cola)."""

    cambio = Signal(str, int)


class DigitalKarnaughView(QWidget):
    abrir_en_editor = Signal(object)   # DigitalDesign

    def __init__(self, parent=None):
        super().__init__(parent)
        self.vista: digital_lab.KarnaughVista | None = None
        self.sint: digital_lab.SintesisVista | None = None
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)

        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText(TX.t("karnaugh.f_b_c_d"))
        self.entrada.setAccessibleName(TX.t("karnaugh.funcion_mapa_karnaugh"))
        self.forma = QComboBox()
        for k, label in digital_lab.FORMAS:
            self.forma.addItem(TX.tr(label), k)
        self.forma.setAccessibleName(TX.t("karnaugh.agrupar_unos_ceros"))
        self.criterio = QComboBox()
        for k, label in digital_lab.CRITERIOS_VISTA:
            self.criterio.addItem(TX.tr(label), k)
        self.criterio.setAccessibleName(TX.t("karnaugh.criterio_coste"))
        self.not_gratis = QCheckBox(TX.t("karnaugh.not_gratis"))
        self.not_gratis.setChecked(True)
        self.not_gratis.setToolTip(TX.t("karnaugh.si_desmarca_cada_variable"))
        self.btn = QPushButton(TX.t("karnaugh.resolver"))
        self.btn.setAccessibleName(TX.t("karnaugh.resolver_karnaugh_quine_mccluskey"))
        top = QHBoxLayout()
        top.addWidget(self.entrada, 1)
        self.btn_por_que = QPushButton(TX.t("karnaugh.muestrame"))
        self.btn_por_que.setToolTip(TX.t("karnaugh.grupos_mapa_tabulacion_quine"))
        self.btn_resolver_cancelar = self._boton_cancelar(TX.t("accesible.cancelar_resolver"))
        for w in (self.forma, self.criterio, self.not_gratis, self.btn, self.btn_resolver_cancelar,
                  self.btn_por_que):
            top.addWidget(w)

        self.sello = QLabel("")
        self.sello.setWordWrap(True)
        self.sello.setAccessibleName(TX.t("karnaugh.sello_resultado"))
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        self.estado.setAccessibleName(TX.t("karnaugh.mensajes"))

        self.tabla = QTableWidget()
        self.tabla.setAccessibleName(TX.t("karnaugh.mapa_karnaugh"))
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionMode(QTableWidget.SelectionMode.MultiSelection)
        self.tabla.setToolTip(TX.t("karnaugh.selecciona_celdas_pulsa_anadir"))
        self.solucion = QComboBox()
        self.solucion.setAccessibleName(TX.t("karnaugh.solucion_minima_mostrada"))
        self.detalle = QPlainTextEdit()
        self.detalle.setReadOnly(True)
        self.detalle.setFont(mono)
        self.detalle.setAccessibleName(TX.t("karnaugh.explicacion_paso_paso"))
        izq = QVBoxLayout()
        izq.addWidget(self.tabla, 1)
        izq.addWidget(self.solucion)
        centro = QHBoxLayout()
        centro.addLayout(izq, 2)
        centro.addWidget(self.detalle, 3)

        # -- tus grupos -----------------------------------------------------------------
        self.grupos = QLineEdit()
        self.grupos.setPlaceholderText(TX.t("karnaugh.tus_grupos_celdas_separadas"))
        self.grupos.setAccessibleName(TX.t("karnaugh.tus_grupos"))
        self.btn_revisar = QPushButton(TX.t("karnaugh.revisar_mis_grupos"))
        self.btn_anadir = QPushButton(TX.t("karnaugh.anadir_seleccion_como_grupo"))
        self.btn_anadir.setAccessibleName(TX.t("karnaugh.anadir_celdas_seleccionadas_mapa"))
        self.btn_limpiar = QPushButton(TX.t("karnaugh.borrar_grupos"))
        self.veredicto = QLabel("")
        self.veredicto.setWordWrap(True)
        self.veredicto.setAccessibleName(TX.t("karnaugh.diagnostico_tus_grupos"))
        caja_g = QWidget()
        lg = QVBoxLayout(caja_g)
        fila_g = QHBoxLayout()
        fila_g.addWidget(self.grupos, 1)
        fila_g.addWidget(self.btn_anadir)
        fila_g.addWidget(self.btn_limpiar)
        fila_g.addWidget(self.btn_revisar)
        self.btn_revisar_cancelar = self._boton_cancelar(TX.t("accesible.cancelar_revision"))
        fila_g.addWidget(self.btn_revisar_cancelar)
        lg.addLayout(fila_g)
        lg.addWidget(self.veredicto)

        # -- síntesis -------------------------------------------------------------------
        self.objetivo = QComboBox()
        for k, label in digital_lab.SINTESIS:
            self.objetivo.addItem(TX.tr(label), k)
        self.objetivo.setAccessibleName(TX.t("karnaugh.tipo_sintesis"))
        self.fan_in = QSpinBox()
        self.fan_in.setRange(0, 8)
        self.fan_in.setSpecialValueText(TX.t("karnaugh.sin_limite"))
        self.fan_in.setPrefix(TX.t("karnaugh.prefijo_fan_in"))
        self.fan_in.setAccessibleName(TX.t("karnaugh.fan_in_maximo"))
        self.btn_sint = QPushButton(TX.t("karnaugh.sintetizar"))
        self.btn_editor = QPushButton(TX.t("karnaugh.abrir_editor"))
        self.btn_editor.setEnabled(False)
        self.btn_sint_cancelar = self._boton_cancelar(TX.t("accesible.cancelar_sintesis"))
        self.sint_txt = QPlainTextEdit()
        self.sint_txt.setReadOnly(True)
        self.sint_txt.setFont(mono)
        self.sint_txt.setAccessibleName(TX.t("karnaugh.sintesis_paso_paso"))
        caja_s = QWidget()
        ls = QVBoxLayout(caja_s)
        fila_s = QHBoxLayout()
        for w in (self.objetivo, self.fan_in, self.btn_sint, self.btn_sint_cancelar, self.btn_editor):
            fila_s.addWidget(w)
        fila_s.addStretch(1)
        ls.addLayout(fila_s)
        ls.addWidget(self.sint_txt, 1)

        # -- multisalida ----------------------------------------------------------------
        self.multi_in = QPlainTextEdit()
        self.multi_in.setPlaceholderText(TX.t("karnaugh.funcion_linea_mismas_variables"))
        self.multi_in.setAccessibleName(TX.t("karnaugh.funciones_multisalida"))
        self.btn_multi = QPushButton(TX.t("karnaugh.minimizar_juntas"))
        self.btn_multi_cancelar = self._boton_cancelar(TX.t("accesible.cancelar_multisalida"))
        self.multi_out = QPlainTextEdit()
        self.multi_out.setReadOnly(True)
        self.multi_out.setFont(mono)
        self.multi_out.setAccessibleName(TX.t("karnaugh.resultado_multisalida"))
        caja_m = QWidget()
        lm = QVBoxLayout(caja_m)
        lm.addWidget(self.multi_in)
        fila_m = QHBoxLayout()
        fila_m.addWidget(self.btn_multi)
        fila_m.addWidget(self.btn_multi_cancelar)
        fila_m.addStretch(1)
        lm.addLayout(fila_m)
        lm.addWidget(self.multi_out, 1)

        # -- otras realizaciones (§5.6) y Espresso (§5.5) ---------------------------------
        self.real_tipo = QComboBox()
        for k, label in digital_lab.REALIZACIONES:
            self.real_tipo.addItem(TX.tr(label), k)
        self.real_tipo.setAccessibleName(TX.t("karnaugh.tipo_realizacion"))
        self.real_sel = QLineEdit()
        self.real_sel.setPlaceholderText(TX.t("karnaugh.seleccion_multiplexor_p_ej"))
        self.real_sel.setAccessibleName(TX.t("karnaugh.variables_seleccion_multiplexor"))
        self.btn_real = QPushButton(TX.t("karnaugh.calcular"))
        self.btn_real_cancelar = self._boton_cancelar(TX.t("accesible.cancelar_realizacion"))
        self.real_txt = QPlainTextEdit()
        self.real_txt.setReadOnly(True)
        self.real_txt.setFont(mono)
        self.real_txt.setAccessibleName(TX.t("karnaugh.realizacion_explicada"))
        caja_r = QWidget()
        lr = QVBoxLayout(caja_r)
        fila_r = QHBoxLayout()
        fila_r.addWidget(self.real_tipo)
        fila_r.addWidget(self.real_sel, 1)
        fila_r.addWidget(self.btn_real)
        fila_r.addWidget(self.btn_real_cancelar)
        lr.addLayout(fila_r)
        lr.addWidget(self.real_txt, 1)

        self.abajo = QTabWidget()
        self.abajo.addTab(caja_g, TX.t("karnaugh.tus_grupos"))
        self.abajo.addTab(caja_s, TX.t("karnaugh.sintesis"))
        self.abajo.addTab(caja_m, TX.t("karnaugh.multisalida"))
        self.abajo.addTab(caja_r, TX.t("karnaugh.otras_realizaciones"))
        caja = QGroupBox()
        QVBoxLayout(caja).addWidget(self.abajo)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.sello)
        layout.addWidget(self.estado)
        layout.addLayout(centro, 2)
        layout.addWidget(caja, 1)

        self._worker: ServiceWorker | None = None
        self._cancelar = threading.Event()
        self._tarea: tuple | None = None     # (salida, botón cancelar, al terminar)
        self._avance = _Avance(self)
        self._avance.cambio.connect(self._progreso)
        for b in (self.btn_sint_cancelar, self.btn_multi_cancelar, self.btn_real_cancelar,
                  self.btn_resolver_cancelar, self.btn_revisar_cancelar):
            b.clicked.connect(self.cancelar)

        self.btn.clicked.connect(self.resolver)
        self.btn_por_que.clicked.connect(self.por_que)
        self.entrada.returnPressed.connect(self.resolver)
        self.solucion.currentIndexChanged.connect(self._mostrar)
        self.btn_revisar.clicked.connect(self.revisar)
        self.btn_sint.clicked.connect(self.sintetizar)
        self.btn_editor.clicked.connect(self._al_editor)
        self.btn_multi.clicked.connect(self.minimizar_juntas)
        self.btn_anadir.clicked.connect(self.anadir_seleccion)
        self.btn_limpiar.clicked.connect(self.grupos.clear)
        self.btn_real.clicked.connect(self.calcular_realizacion)

    # -- acciones ------------------------------------------------------------------------
    def resolver(self) -> None:
        """«Resolver» en un hilo (DL-13 corte 25), con «Cancelar» y avance."""
        self._lanzar(digital_lab.karnaugh, (self.entrada.text(), self.forma.currentData(),
                                            self.criterio.currentData(), self.not_gratis.isChecked()),
                     self.estado, self.btn_resolver_cancelar, self._resuelto)

    def _resuelto(self, v, error: str | None) -> None:
        if v is None:
            self.vista = None
            self.sello.setText("")
            self.estado.setText((error or "").removeprefix("✘ "))
            self.tabla.clear()
            self.tabla.setRowCount(0)
            self.tabla.setColumnCount(0)
            self.solucion.clear()
            self.detalle.clear()
            return
        self.vista = v
        self.sello.setText(TX.mensaje(v.sello))
        self.estado.setText(" ".join(TX.mensaje(a) for a in v.avisos))
        self.solucion.blockSignals(True)
        self.solucion.clear()
        for i, s in enumerate(v.soluciones, 1):
            self.solucion.addItem(TX.t("karnaugh.solucion_f", i=i, s=s))
        self.solucion.blockSignals(False)
        self._mostrar(0)

    def por_que(self) -> str:
        """«Muéstrame por qué» (DL-7): trazas E0 del mapa y de Quine-McCluskey."""
        try:
            partes = [digital_lab.por_que(q, self.entrada.text(), self.forma.currentData(),
                                          criterio=self.criterio.currentData()).texto
                      for q in ("karnaugh", "qm")]
            partes = [TX.mensaje(p) for p in partes]
            texto = TX.t("karnaugh.mapa_karnaugh_2") + partes[0] + TX.t("karnaugh.quine_mccluskey") + partes[1]
        except AcademicCoreError as exc:
            texto = "✘ " + _msg(exc)
        self.detalle.setPlainText(texto)
        return texto

    def _mostrar(self, idx: int) -> None:
        v = self.vista
        if v is None or not 0 <= idx < len(v.soluciones):
            return
        imps = v.resultado.soluciones[idx].implicantes
        self._pintar(v.mapa, imps)
        self.detalle.setPlainText("\n".join(TX.mensaje(g) for g in v.grupos[idx]) + "\n\n"
                                 + TX.mensaje(v.explicacion))

    def _pintar(self, m, imps) -> None:
        t = self.tabla
        t.clear()
        t.setRowCount(m.submapas * m.filas)
        t.setColumnCount(m.columnas)
        t.setHorizontalHeaderLabels([f"{''.join(m.vars_col)}={e}" for e in m.etiquetas_col()])
        vh = []
        for s in range(m.submapas):
            pre = f"{m.etiqueta_sub(s)} · " if m.k_sub else ""
            vh += [f"{pre}{''.join(m.vars_fil)}={e}" for e in m.etiquetas_fil()]
        t.setVerticalHeaderLabels(vh)
        for s in range(m.submapas):
            for f in range(m.filas):
                for c in range(m.columnas):
                    i = m.indice(s, f, c)
                    gs = [k for k, p in enumerate(imps) if p.cubre(i)]
                    item = QTableWidgetItem(f"{m.valores[i]} {''.join(LETRAS[k] for k in gs)}".strip())
                    item.setToolTip(TX.t("karnaugh.celda", i=i))
                    item.setData(CELDA, i)
                    if gs:   # color de serie del tema, translúcido; el texto sigue con tinta
                        tk = current_tokens()
                        fondo = QColor(tk.series[gs[0] % len(tk.series)])
                        fondo.setAlpha(70)
                        item.setBackground(QBrush(fondo))
                        item.setForeground(QBrush(QColor(tk.ink)))
                    t.setItem(s * m.filas + f, c, item)
        t.resizeColumnsToContents()

    def revisar(self) -> None:
        """«Revisar mis grupos» en un hilo (DL-13 corte 25): calcula el mínimo para comparar."""
        self._lanzar(digital_lab.revisar, (self.entrada.text(), self.grupos.text(),
                                           self.forma.currentData(), self.criterio.currentData()),
                     self.veredicto, self.btn_revisar_cancelar, self._revisado)

    def _revisado(self, r, error: str | None) -> None:
        if r is None:
            self.veredicto.setText(error or "")
            return
        lineas = []
        for d in r.grupos:
            estado = "✔" if d.valido and not d.mensajes else ("⚠" if d.valido else "✘")
            detalle = "; ".join(TX.mensaje(x) for x in d.mensajes) or TX.t("karnaugh.correcto")
            lineas.append(TX.t("karnaugh.grupo", estado=estado, numero=d.numero, v=', '.join(map(str, d.celdas)), detalle=detalle))
        lineas += [TX.mensaje(x) for x in r.mensajes]
        self.veredicto.setText("\n".join(lineas))

    # -- cálculos en un hilo (DL-13): síntesis, multisalida y otras realizaciones ------
    #: lo que se espera antes de dejar el cálculo en segundo plano
    ESPERA_MS = 300

    @staticmethod
    def _boton_cancelar(nombre: str) -> QPushButton:
        b = QPushButton(TX.t("calculo.cancelar"))
        b.setAccessibleName(nombre)
        b.setEnabled(False)
        return b

    @staticmethod
    def _poner(salida, texto: str) -> None:
        (salida.setPlainText if isinstance(salida, QPlainTextEdit) else salida.setText)(texto)

    def _botones(self) -> tuple[QPushButton, ...]:
        return (self.btn, self.btn_revisar, self.btn_sint, self.btn_multi, self.btn_real)

    def _lanzar(self, fn, args: tuple, salida, cancelar: QPushButton,
                al_terminar, kwargs: dict | None = None) -> None:
        """Calcula ``fn(*args)`` en un hilo: si acaba en ``ESPERA_MS`` el resultado se
        pinta antes de volver; si no, la ventana sigue respondiendo con «Calculando…», el
        avance y el botón «Cancelar». Solo hay un cálculo a la vez."""
        if self._worker is not None:
            return
        self._cancelar.clear()
        avance = self._avance.cambio.emit
        self._tarea = (salida, cancelar, al_terminar)
        self._worker = ServiceWorker(digital_lab.controlado, fn, *args,
                                     cancelar=self._cancelar.is_set,
                                     progreso=lambda etapa, k: avance(etapa, k), **(kwargs or {}))
        self._worker.signals.finished.connect(self._hecho)
        self._worker.signals.failed.connect(self._fallo)
        for b in self._botones():
            b.setEnabled(False)
        cancelar.setEnabled(True)
        self._poner(salida, TX.t("calculo.calculando"))
        bucle = QEventLoop()
        self._worker.signals.finished.connect(bucle.quit)
        self._worker.signals.failed.connect(bucle.quit)
        QTimer.singleShot(self.ESPERA_MS, bucle.quit)
        QThreadPool.globalInstance().start(self._worker)
        if self._worker is not None:
            bucle.exec()

    def calculando(self) -> bool:
        return self._worker is not None

    def cancelar(self) -> None:
        if self._worker is not None and self._tarea is not None:
            self._cancelar.set()
            self._poner(self._tarea[0], TX.t("calculo.cancelando"))

    def _progreso(self, etapa: str, k: int) -> None:
        if self._worker is None or self._tarea is None:
            return
        clave = {"qm": "avance.qm", "multisalida": "avance.multisalida"}.get(etapa)
        que = TX.t(clave, k=k) if clave else f"{etapa} {k}"
        self._poner(self._tarea[0], TX.t("calculo.avance", que=que))

    def _fin(self):
        tarea, self._tarea, self._worker = self._tarea, None, None
        for b in self._botones():
            b.setEnabled(True)
        tarea[1].setEnabled(False)
        return tarea

    def _fallo(self, exc) -> None:
        _s, _b, al_terminar = self._fin()
        if isinstance(exc, Cancelado):
            texto = TX.t("calculo.cancelado")
        elif isinstance(exc, AcademicCoreError):
            texto = "✘ " + _msg(exc)
        else:
            texto = TX.t("calculo.error_inesperado", error=exc)
        al_terminar(None, texto)

    def _hecho(self, r) -> None:
        _s, _b, al_terminar = self._fin()
        al_terminar(r, None)

    def sintetizar(self) -> None:
        fan = self.fan_in.value() or None
        self._lanzar(digital_lab.sintesis, (self.entrada.text(), self.objetivo.currentData(), fan,
                                            self.criterio.currentData()),
                     self.sint_txt, self.btn_sint_cancelar, self._sintesis_lista)

    def _sintesis_lista(self, s, error: str | None) -> None:
        if s is None:
            self.sint = None
            self.btn_editor.setEnabled(False)
            self.sint_txt.setPlainText(error or "")
            return
        self.sint = s
        self.sint_txt.setPlainText(TX.mensaje(s.explicacion) + (
            "\n" + "\n".join(TX.mensaje(a) for a in s.avisos)
            if s.avisos and s.avisos[-1] not in s.explicacion else ""))
        self.btn_editor.setEnabled(s.diseno is not None)

    def _al_editor(self) -> None:
        if self.sint is not None and self.sint.diseno is not None:
            self.abrir_en_editor.emit(self.sint.diseno)

    def minimizar_juntas(self) -> None:
        self._lanzar(digital_lab.multisalida, (self.multi_in.toPlainText(),), self.multi_out,
                     self.btn_multi_cancelar,
                     lambda r, error: self.multi_out.setPlainText(TX.mensaje(r) if r is not None else error))

    def celdas_seleccionadas(self) -> list[int]:
        out = []
        for it in self.tabla.selectedItems():
            if (i := it.data(CELDA)) is not None:
                out.append(int(i))
        return sorted(out)

    def anadir_seleccion(self) -> None:
        """Las celdas seleccionadas con el ratón pasan a ser un grupo de «Tus grupos»."""
        cs = self.celdas_seleccionadas()
        if not cs:
            self.veredicto.setText(TX.t("karnaugh.selecciona_antes_algunas_celdas"))
            return
        actual = self.grupos.text().strip()
        nuevo = ",".join(map(str, cs))
        self.grupos.setText(f"{actual}; {nuevo}" if actual else nuevo)
        self.tabla.clearSelection()

    def calcular_realizacion(self) -> None:
        self._lanzar(digital_lab.realizacion, (self.entrada.text(), self.real_tipo.currentData(),
                                               self.real_sel.text()),
                     self.real_txt, self.btn_real_cancelar,
                     lambda r, error: self.real_txt.setPlainText(TX.mensaje(r) if r is not None else error))

