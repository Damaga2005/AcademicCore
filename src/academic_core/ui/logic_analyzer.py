# SPDX-License-Identifier: MIT
"""F8-Q.6 Logic Analyzer view (F15 tab; design §§22-26, 35).

A surface over ``DigitalAnalysisService`` (``app.digital``). It works like
this:

- **Inputs:** the widgets collect plain values into an ``AnalyzerRequest``.
- **Capture:** the service runs it on a ``ServiceWorker`` (F15 QThreadPool
  pattern), and the frozen ``CaptureView`` comes back through Qt signals.
- **Display:** ``WaveformWidget`` draws the view; the transition table
  lists every transition with its exact time.
- **Trace files:** save, load and replay go through the service's
  ``digital-trace/1`` text methods. This file only handles the file
  dialogs.
- **Errors:** everything goes through ``show_ui_error`` (the single D2 UI
  converter).

It contains no gate evaluation, no edge detection, no windowing, no
serialization and no domain imports. Unsupported features (pattern
triggers, sampling, X/Z) have no controls.

E0.1: selecting a transition row shows its explanation: time, channel,
previous and new state, driver, why it changed, and the checks. The text
comes from ONE pedagogical capture trace per capture
(``app.explain.capture_trace(request, pedagogical=True, delta=True)``,
run on a worker and cached; E0.1-R+ delta-level causality). ``explain_service.transition_explanation`` extracts
the recorded events. A loaded trace file has no circuit, so no cause is
shown for it.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from academic_core.application.digital_service import (
    EDGES,
    MAX_TRACE_FILE_BYTES,
    AnalyzerRequest,
)
from academic_core.application.explain_service import transition_explanation
from academic_core.ui import textos_digital as TX
from academic_core.ui.errors import show_ui_error, show_value
from academic_core.ui.regional import entrada, numero
from academic_core.ui.state import UiState
from academic_core.ui.theme import apply_status_style
from academic_core.ui.waveform import WaveformWidget
from academic_core.ui.workers import ServiceWorker


def _num(texto) -> str:
    """DL-13 (§16.2): un número exacto que el servicio da como texto, con los separadores de
    la región; lo que no es un número (vacío, «—») tal cual."""
    return numero(texto) if texto else ""


def _flechas_en_espanol(raiz) -> None:
    """Las flechas con que se desplazan las pestañas que no caben las crea Qt con el nombre
    accesible en inglés («Scroll Left»/«Scroll Right»): se nombran en español (§16)."""
    from PySide6.QtWidgets import QTabBar, QToolButton
    nombres = {"ScrollLeftButton": TX.t("captura.pestanas_anteriores"),
               "ScrollRightButton": TX.t("captura.pestanas_siguientes")}
    for barra in raiz.findChildren(QTabBar):
        for b in barra.findChildren(QToolButton):
            if b.objectName() in nombres:
                b.setAccessibleName(nombres[b.objectName()])
                b.setToolTip(nombres[b.objectName()])


NO_TRIGGER = "(ninguno — capturar la ventana)"
SHORT_LABEL = {"Inicio / armar desde (s)": "Desde (s)", "Fin / armar hasta (s)": "Hasta (s)",
               "Canal de disparo": "Canal", "Flanco de disparo": "Flanco",
               "Pre-disparo (s)": "Pre (s)", "Post-disparo (s)": "Post (s)"}
COLUMNS = ("#", "tiempo (s)", "canal", "nodo", "anterior", "nuevo", "simultánea")
STATUS_TEXT = {
    "TRIGGERED": "TRIGGERED — se encontró el flanco de disparo; ventana capturada a su alrededor",
    "NOT_TRIGGERED": "NOT_TRIGGERED — ningún flanco válido en la ventana de armado; no se capturó nada",
    "CAPTURED": "CAPTURED — ventana capturada (sin disparo configurado)",
    "LOADED": "LOADED — traza abierta desde archivo (no se ejecutó ningún circuito)",
}


def nombre_de_la_pagina() -> str:
    """El nombre de la página en la barra de navegación, en el idioma de la página."""
    return TX.t("comun.pagina")


class LogicAnalyzerPanel(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        TX.usar_el_del_entorno()     # ACORE_IDIOMA_DIGITAL=en: la página en inglés
        self.app = app
        self.digital = app.digital
        self.view = None
        self.state = UiState.IDLE
        self.pool = QThreadPool(self)
        from PySide6.QtWidgets import QSplitter

        from academic_core.ui.workspace import PageHeader, Panel
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # -- circuit selector (it lives in «Configuración», spec §8.3) ----------------
        self.demo = QComboBox()
        self.demo.setAccessibleName(TX.t("captura.circuito"))
        self.demo.setToolTip(TX.t("captura.circuito_digital_ejemplo_construido"))
        self._fill_demos()
        self.btn_run = QPushButton(TX.t("captura.capturar"))
        self.btn_run.setProperty("class", "primary")
        self.btn_run.setToolTip(TX.t("captura.ejecuta_circuito_captura_motor"))
        self.btn_verify = QPushButton(TX.t("captura.verificar_repeticion"))
        self.btn_verify.setToolTip(TX.t("captura.captura_nuevo_repite_digital"))
        self.btn_save = QPushButton(TX.t("captura.guardar_traza"))
        self.btn_save.setToolTip(TX.t("captura.guarda_traza_capturada_como"))
        self.btn_load = QPushButton(TX.t("captura.cargar_traza"))
        self.btn_load.setToolTip(TX.t("captura.abre_archivo_digital_trace"))
        self.btn_replay = QPushButton(TX.t("captura.repetir_traza"))
        self.btn_replay.setToolTip(TX.t("captura.repite_traza_mostrada_compara"))
        self.context_label = QLabel("")  # what the selected circuit is (from the service)
        self.context_label.setObjectName("CardStatus")
        self.context_label.setWordWrap(True)
        self.status = QLabel(TX.t("captura.espera"))
        self.status.setAccessibleName(TX.t("captura.estado_captura"))
        apply_status_style(self.status, UiState.IDLE)
        self.page_header = hdr = PageHeader()  # spec §8.3
        hdr.set_primary(self.btn_run)
        for b in (self.btn_verify, self.btn_replay):
            hdr.add_secondary(b)
        for b in (self.btn_save, self.btn_load):
            hdr.add_overflow_button(b)
        hdr.set_status(self.status)
        # textos de la cabecera común, en el idioma de la página (en español, los mismos)
        hdr.status_caption.setText(TX.t("comun.estado"))
        hdr.overflow_button.setAccessibleName(TX.t("comun.mas_acciones"))
        hdr.overflow_button.setToolTip(TX.t("comun.mas_acciones"))
        hdr.layout().setContentsMargins(12, 12, 12, 0)  # the page's 12 spacing is the gap to the first panel
        layout.addWidget(hdr)

        # -- setup (inputs): circuit, channels, capture window, trigger -----------------
        setup = Panel(TX.t("captura.configuracion"))
        circuit_label = QLabel(TX.t("captura.circuito"))
        circuit_label.setProperty("role", "key")
        setup.add(circuit_label)
        setup.add(self.demo)
        setup.add(self.context_label)
        channels_label = QLabel(TX.t("captura.canales_sonda_nodo_estado"))
        channels_label.setProperty("role", "key")
        setup.add(channels_label)
        self.channel_list = QListWidget()
        self.channel_list.setAccessibleName(TX.t("captura.canales"))
        self.channel_list.setToolTip(TX.t("captura.marca_canales_sondas_capturar"))
        self.channel_list.setMaximumHeight(160)
        setup.add(self.channel_list)
        self.start = QLineEdit("0")
        self.end = QLineEdit("4")
        self.trigger_channel = QComboBox()
        self.edge = QComboBox()
        self.edge.addItems(EDGES)
        self.pre = QLineEdit("0.5")
        self.post = QLineEdit("1")
        # Label above each field (D8, §7.9), two per row so the channel list keeps its height.
        from PySide6.QtWidgets import QGridLayout
        window_grid, trigger_grid = QGridLayout(), QGridLayout()
        for g in (window_grid, trigger_grid):
            g.setHorizontalSpacing(8)
            g.setVerticalSpacing(4)
            g.setColumnStretch(0, 1)
            g.setColumnStretch(1, 1)
        cells = (
            (window_grid, 0, self.start, TX.t("captura.inicio_armar_desde_s"), TX.t("captura.inicio_ventana_captura_armado")),
            (window_grid, 1, self.end, TX.t("captura.fin_armar_hasta_s"), TX.t("captura.fin_ventana_captura_armado")),
            (trigger_grid, 0, self.trigger_channel, TX.t("captura.canal_disparo"), TX.t("captura.canal_cuyo_flanco_inicia")),
            (trigger_grid, 2, self.edge, TX.t("captura.flanco_disparo"), TX.t("captura.rising_bajoalto_falling_altobajo")),
            (trigger_grid, 4, self.pre, TX.t("captura.pre_disparo_s"), TX.t("captura.tiempo_conserva_antes_disparo")),
            (trigger_grid, 5, self.post, TX.t("captura.post_disparo_s"), TX.t("captura.tiempo_conserva_despues_disparo")))
        for grid, i, widget, label, tip in cells:
            widget.setToolTip(tip)
            widget.setAccessibleName(label)
            caption = QLabel(TX.tr(SHORT_LABEL[label]) if label in SHORT_LABEL else label)
            caption.setProperty("role", "key")
            caption.setBuddy(widget)
            row, col = (i // 2) * 2, i % 2
            span = 2 if widget in (self.trigger_channel, self.edge) else 1  # long texts: full width
            grid.addWidget(caption, row, col, 1, span)
            grid.addWidget(widget, row + 1, col, 1, span)
        for title, grid in ((TX.t("captura.ventana_captura"), window_grid), (TX.t("captura.disparo"), trigger_grid)):
            head = QLabel(title)
            head.setObjectName("PanelTitle")
            setup.add(head)
            setup.body.addLayout(grid)
        setup.body.addStretch(1)

        # -- visualization + instruments: waveform and trigger readout ------------------
        wave = Panel(TX.t("captura.forma_onda"))
        self.trigger_info = QLabel("")
        self.trigger_info.setAccessibleName(TX.t("captura.detalles_disparo"))
        self.trigger_info.setWordWrap(True)
        self.trigger_info.setObjectName("CardStatus")
        self.trigger_info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        wave.add(self.trigger_info)
        self.waveform = WaveformWidget()
        wave.add(self.waveform, 1)

        # -- results: transitions and their explanation --------------------------------
        transitions = Panel(TX.t("captura.transiciones"))
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([TX.tr(c) for c in COLUMNS])
        self.table.setAccessibleName(TX.t("captura.transiciones"))
        self.table.setToolTip(TX.t("captura.cada_transicion_tiempo_exacto"))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        transitions.add(self.table, 1)
        why = Panel(TX.t("captura.cambio"))
        self.explanation = QTextEdit(readOnly=True)
        self.explanation.setAccessibleName(TX.t("captura.explicacion_transicion"))
        self.explanation.setToolTip(TX.t("captura.cambio_transicion_seleccionada_traza"))
        self.explanation.setPlaceholderText(TX.t("captura.elige_transicion_tabla"))
        why.add(self.explanation, 1)

        results = QSplitter(Qt.Orientation.Horizontal)
        results.setChildrenCollapsible(False)
        results.addWidget(transitions)
        results.addWidget(why)
        results.setStretchFactor(0, 3)
        results.setStretchFactor(1, 2)
        results.setSizes([620, 380])  # the table has six columns; the explanation reads fine narrower
        right = QSplitter(Qt.Orientation.Vertical)
        right.setChildrenCollapsible(False)
        right.addWidget(wave)
        right.addWidget(results)
        right.setStretchFactor(0, 3)
        right.setStretchFactor(1, 2)
        right.setSizes([360, 280])
        transitions.setMinimumHeight(190)
        why.setMinimumHeight(190)
        main = QSplitter(Qt.Orientation.Horizontal)
        main.setChildrenCollapsible(False)
        main.addWidget(setup)
        main.addWidget(right)
        main.setStretchFactor(0, 0)
        main.setStretchFactor(1, 1)
        main.setSizes([340, 800])
        setup.setMinimumWidth(300)
        self.workspace = main
        from academic_core.ui.digital_editor import DigitalEditorPage
        from academic_core.ui.workspace import Tabs
        self.editor = DigitalEditorPage(self.digital)
        self.editor.applied.connect(self._design_applied)
        self.tabs = Tabs()
        self.tabs.addTab(main, TX.t("pestana.captura"))
        self.tabs.addTab(self.editor, TX.t("pestana.editor"))
        from academic_core.ui.digital_truth_view import DigitalTruthTableView
        self.truth = DigitalTruthTableView(diseno=lambda: self.editor.canvas.design)
        self.tabs.addTab(self.truth, TX.t("pestana.tabla"))
        from academic_core.ui.digital_boolean_view import DigitalBooleanView
        self.algebra = DigitalBooleanView()
        self.tabs.addTab(self.algebra, TX.t("pestana.algebra"))
        from academic_core.ui.digital_karnaugh_view import DigitalKarnaughView
        self.karnaugh = DigitalKarnaughView()
        self.karnaugh.abrir_en_editor.connect(self._abrir_sintesis)
        self.tabs.addTab(self.karnaugh, TX.t("pestana.karnaugh"))
        from academic_core.ui.digital_check_view import DigitalCheckView
        self.check = DigitalCheckView(diseno=lambda: self.editor.canvas.design)
        self.tabs.addTab(self.check, TX.t("pestana.comprobacion"))
        from academic_core.ui.digital_step_view import DigitalStepView
        self.pasos = DigitalStepView(diseno=lambda: self.editor.canvas.design,
                                     resaltar=lambda ids: self.editor.canvas.resaltar(ids))
        self.tabs.addTab(self.pasos, TX.t("pestana.paso_a_paso"))
        self.check.por_que_simulacion.connect(self._por_que_simulacion)
        self.check.contraejemplo.connect(self._ver_contraejemplo)
        from academic_core.ui.digital_calc_view import DigitalCalcView
        self.calc = DigitalCalcView(diseno=lambda: self.editor.canvas.design)
        self.calc.enviar_bits.connect(self._bits_al_circuito)
        self.calc.enviar_expr.connect(self._expr_al_algebra)
        self.tabs.addTab(self.calc, TX.t("pestana.calculadoras"))
        from academic_core.ui.digital_seq_view import DigitalSeqView
        self.secuencial = DigitalSeqView(diseno=lambda: self.editor.canvas.design)
        self.secuencial.abrir_en_editor.connect(self._abrir_sintesis)
        self.tabs.addTab(self.secuencial, TX.t("pestana.secuencial"))
        from academic_core.ui.digital_intercambio_view import DigitalIntercambioView
        self.intercambio = DigitalIntercambioView(diseno=lambda: self.editor.canvas.design,
                                                  estilo=lambda: self.editor.style.currentData())
        self.intercambio.abrir_en_editor.connect(self._abrir_sintesis)
        self.tabs.addTab(self.intercambio, TX.t("pestana.intercambio"))
        from academic_core.ui.digital_desde_imagen_view import DigitalDesdeImagenView
        self.desde_imagen = DigitalDesdeImagenView()
        self.desde_imagen.enviar_expr.connect(self._expr_al_algebra)
        self.desde_imagen.enviar_karnaugh.connect(self._a_karnaugh)
        self.desde_imagen.abrir_en_editor.connect(self._abrir_sintesis)
        self.desde_imagen.enviar_fsm.connect(self._a_secuencial)
        self.desde_imagen.enviar_cronograma.connect(self._a_comprobacion_csv)
        self.tabs.addTab(self.desde_imagen, TX.t("pestana.desde_imagen"))
        from academic_core.application import digital_ejercicios as _dej
        from academic_core.application import digital_proyectos as _dpr
        from academic_core.ui.digital_ejercicios_view import DigitalEjerciciosView
        db = getattr(app, "db", None)
        mastery = getattr(app, "mastery", None)
        self.ejercicios = DigitalEjerciciosView(
            diseno=lambda: self.editor.canvas.design,
            proyectos=_dpr.servicio(db, getattr(app, "academic", None)) if db is not None
            else None,
            ejercicios=_dej.servicio(db),
            maestria=self._maestria_digital if mastery is not None else None,
            resaltar=lambda ids: self.editor.canvas.resaltar(ids),
            fsm=lambda: self.secuencial.diagrama.diagrama)
        self.ejercicios.abrir_en_editor.connect(self._abrir_sintesis)
        self.ejercicios.abrir_fsm.connect(self._abrir_fsm)
        self.tabs.addTab(self.ejercicios, TX.t("pestana.ejercicios"))
        from academic_core.ui.digital_avanzado_view import DigitalAvanzadoView
        self.avanzado = DigitalAvanzadoView()
        self.tabs.addTab(self.avanzado, TX.t("pestana.avanzado"))
        from academic_core.ui.digital_de2_view import DigitalDE2View
        self.placa_de2 = DigitalDE2View()
        self.tabs.addTab(self.placa_de2, TX.t("pestana.placa_de2"))
        layout.addWidget(self.tabs, 1)
        _flechas_en_espanol(self)
        self._request = None  # request of the shown capture (None for a loaded file)
        self._trace = None  # cached pedagogical ExecutionTrace of that capture
        self._pending_row = None

        self.demo.currentIndexChanged.connect(self._refresh_channels)
        self.btn_run.clicked.connect(self.start_capture)
        self.btn_verify.clicked.connect(self.verify)
        self.btn_save.clicked.connect(self._save)
        self.btn_load.clicked.connect(self._load)
        self.btn_replay.clicked.connect(self.replay)
        self.table.itemSelectionChanged.connect(self._on_selection)
        self._refresh_channels()

    def _fill_demos(self) -> None:
        self.demo.blockSignals(True)
        self.demo.clear()
        for info in self.digital.demos():
            if info.key.startswith("usr:"):         # circuito del usuario: su nombre no se traduce
                titulo = TX.t("captura.mi_diseno", nombre=info.key[4:])
                ayuda = TX.t("captura.circuito_dibujado_editor")
            else:
                titulo, ayuda = TX.tr(info.title), TX.tr(info.description)
            self.demo.addItem(titulo, info.key)
            self.demo.setItemData(self.demo.count() - 1, ayuda, Qt.ItemDataRole.ToolTipRole)
        self.demo.blockSignals(False)

    def _por_que_simulacion(self, retardo: str, modelo: str, tcd: str, hasta: str) -> None:
        """DL-7: «Muéstrame por qué» de la simulación con retardos → pestaña «Paso a paso»."""
        self.pasos.desde_simulacion(retardo, modelo, tcd, hasta)
        self.tabs.setCurrentWidget(self.pasos)

    def _ver_contraejemplo(self, entradas: dict, ids: list) -> None:
        """DL-7: el contraejemplo de la equivalencia, en el modo en vivo del editor y resaltado."""
        c = self.editor.canvas
        c.live_inputs.update(entradas)
        if self.editor.btn_live.isChecked():
            c.set_live(True)
        else:
            self.editor.btn_live.setChecked(True)
        c.flush_drc()                     # valores en vivo ya, sin esperar al DRC aplazado
        c.resaltar(ids)
        self.tabs.setCurrentWidget(self.editor)

    def _maestria_digital(self, evidencia) -> dict:
        """DL-12: aplica la evidencia de un ejercicio digital; la primera vez da de alta la
        asignatura, los temas y los conceptos del laboratorio (idempotente)."""
        if not getattr(self, "_conceptos_digitales", False):
            from academic_core.application.digital_ejercicios import (
                DigitalExercisesService,
            )
            DigitalExercisesService().registra_conceptos(self.app.academic, self.app.personal)
            self._conceptos_digitales = True
        return self.app.mastery.apply_evidence(evidencia)

    def _abrir_sintesis(self, design) -> None:
        """La red sintetizada (DL-2) pasa al editor de circuito, que queda visible."""
        self.editor.canvas.set_design(design)
        self.tabs.setCurrentWidget(self.editor)

    def _abrir_fsm(self, diagrama) -> None:
        """DL-12: una FSM guardada en un proyecto se abre en la pestaña Secuencial."""
        self.secuencial.poner_diagrama(diagrama)
        self.tabs.setCurrentWidget(self.secuencial)

    def _bits_al_circuito(self, bits: str) -> None:
        """DL-6: un resultado en bits pasa al editor como entrada con ese patrón de estímulo."""
        c = self.editor.canvas
        x = 1 + 4 * sum(1 for e in c.design.elements.values() if e["type"] == "INPUT")
        eid = c.place("INPUT", 1, x)
        if eid:
            c._do(TX.t("captura.patron_desde_calculadora"), c.design.set_stimulus, eid, mode="pattern",
                  states=bits.replace("0", "L").replace("1", "H"))
        self.tabs.setCurrentWidget(self.editor)

    def _expr_al_algebra(self, expr: str) -> None:
        self.algebra.entrada.setText(expr)
        self.tabs.setCurrentWidget(self.algebra)

    def _a_karnaugh(self, funcion: str) -> None:
        """DL-11: una función leída de una imagen y confirmada → «Karnaugh y síntesis»."""
        self.karnaugh.entrada.setText(funcion)
        self.karnaugh.resolver()
        self.tabs.setCurrentWidget(self.karnaugh)

    def _a_secuencial(self, texto: str) -> None:
        """DL-11 §13.6: un diagrama de estados leído de una imagen y confirmado → «Secuencial»."""
        from academic_core.application import digital_seq as DS
        self.secuencial.poner_diagrama(DS.diagrama_de_fsm_desde_texto(texto))
        self.tabs.setCurrentWidget(self.secuencial)

    def _a_comprobacion_csv(self, csv_texto: str) -> None:
        """DL-11 §13.6: un cronograma leído de una imagen y confirmado → «Comprobación» (CSV)."""
        idx = self.check.vectores.findData("csv")
        if idx >= 0:
            self.check.vectores.setCurrentIndex(idx)
        self.check.csv.setPlainText(csv_texto)
        self.tabs.setCurrentWidget(self.check)

    def _design_applied(self, key: str) -> None:
        self._fill_demos()
        self.demo.setCurrentIndex(self.demo.findData(key))
        self._refresh_channels()
        self.tabs.setCurrentIndex(0)

    # -- channels ---------------------------------------------------------------
    def _refresh_channels(self) -> None:
        self.context_label.setText(
            str(self.demo.itemData(self.demo.currentIndex(), Qt.ItemDataRole.ToolTipRole) or ""))
        self.channel_list.clear()
        self.trigger_channel.clear()
        self.trigger_channel.addItem(TX.tr(NO_TRIGGER), "")
        try:
            infos = self.digital.channels(self.demo.currentData())
        except Exception as exc:
            show_ui_error(self, exc, TX.t("captura.op.canales"))
            return
        for info in infos:
            item = QListWidgetItem(TX.t("captura.nodo_inicio", channel_id=info.channel_id, net_id=info.net_id, initial=info.initial))
            item.setData(Qt.ItemDataRole.UserRole, info.channel_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.channel_list.addItem(item)
            self.trigger_channel.addItem(info.channel_id, info.channel_id)

    def selected_channels(self) -> tuple[str, ...]:
        out = []
        for k in range(self.channel_list.count()):
            item = self.channel_list.item(k)
            if item.checkState() == Qt.CheckState.Checked:
                out.append(item.data(Qt.ItemDataRole.UserRole))
        return tuple(out)

    def set_channels(self, channels) -> None:
        wanted = set(channels)
        for k in range(self.channel_list.count()):
            item = self.channel_list.item(k)
            item.setCheckState(Qt.CheckState.Checked if item.data(Qt.ItemDataRole.UserRole) in wanted
                               else Qt.CheckState.Unchecked)

    # -- capture ----------------------------------------------------------------
    def request(self) -> AnalyzerRequest:
        trigger = self.trigger_channel.currentData() or ""
        return AnalyzerRequest(
            demo=self.demo.currentData(),
            channels=self.selected_channels(),
            start=entrada(self.start.text()),
            end=entrada(self.end.text()),
            trigger_channel=trigger,
            edge=self.edge.currentText() if trigger else "",
            pre_trigger=entrada(self.pre.text()) if trigger else "",
            post_trigger=entrada(self.post.text()) if trigger else "",
        )

    def start_capture(self) -> None:
        try:
            request = self.request()
            self.digital.build_config(request)  # fail fast on the UI thread with a D2 error
        except Exception as exc:
            self._on_error(exc)
            return
        self._set_state(UiState.RUNNING, TX.t("captura.ejecutando_capturando"))
        self.btn_run.setEnabled(False)
        self._request, self._trace = request, None
        worker = ServiceWorker(self.digital.capture, request)
        self._capture_worker = worker
        worker.signals.finished.connect(self.show_view)
        worker.signals.failed.connect(self._on_error)
        self.pool.start(worker)

    def show_view(self, view) -> None:
        """Render a ``CaptureView`` (runs on the UI thread)."""
        self.view = view
        self.explanation.clear()
        self.btn_run.setEnabled(True)
        self.waveform.set_view(view)
        self._fill_table(view)
        self.status.setText(TX.t("captura.estado", v=TX.tr(STATUS_TEXT[view.status]) if view.status in STATUS_TEXT else view.status))
        self.trigger_info.setText(self._trigger_text(view))
        self._set_state(UiState.WARNING if view.status == "NOT_TRIGGERED" else UiState.SUCCESS, None)

    @staticmethod
    def _trigger_text(view) -> str:
        parts = []
        if view.trigger_channel:
            parts.append(TX.t("captura.disparo_canal_flanco_pre", trigger_channel=view.trigger_channel, trigger_edge=view.trigger_edge, pre_trigger=_num(view.pre_trigger), post_trigger=_num(view.post_trigger)))
        if view.status == "TRIGGERED":
            parts.append(TX.t("captura.disparo_t_s_transicion", fired_edge=view.fired_edge,
                              trigger_time=_num(view.trigger_time), trigger_index=view.trigger_index,
                              trigger_channel=view.trigger_channel))
        if view.window is not None:
            parts.append(TX.t("captura.ventana_s", v=_num(view.window[0]), v2=_num(view.window[1])))
        if view.requested_window is not None and view.requested_window != view.window:
            parts.append(TX.t("captura.pedida_s_recortada_rango", v=_num(view.requested_window[0]), v2=_num(view.requested_window[1])))
        if view.digest:
            parts.append(TX.t("captura.digest", v=view.digest[:16]))
        return " · ".join(parts)

    def _fill_table(self, view) -> None:
        rows = view.transitions
        self.table.setRowCount(len(rows))
        for r, t in enumerate(rows):
            same = f"{t.same_time_rank + 1}/{t.same_time_count}" if t.same_time_count > 1 else ""
            # DL-13 (§16.2): el tiempo con los separadores de la región, solo al mostrarlo
            values = (str(t.index), numero(t.time), t.channel_id, t.net_id, t.previous, t.new,
                      same)
            for c, value in enumerate(values):
                self.table.setItem(r, c, QTableWidgetItem(value))

    def inspect(self, row: int) -> dict:
        """Exact data of one table row (time, channel, net, previous, new)."""
        t = self.view.transitions[row]
        return {"time": t.time, "channel": t.channel_id, "net": t.net_id,
                "previous": t.previous, "new": t.new, "index": t.index,
                "same_time": (t.same_time_rank, t.same_time_count)}

    # -- verification / trace files ------------------------------------------------
    def verify(self) -> None:
        try:
            result = self.digital.verify(self.request())
        except Exception as exc:
            self._on_error(exc)
            return
        from academic_core.errors import ui_error_for_code
        show_value(self, ui_error_for_code(
            result.status, severity="INFO" if result.status == "EQUIVALENT" else "WARNING",
            action=TX.t("captura.repeticion_vuelve_ejecutar_digital")), TX.t("captura.op.verificar"))
        self.status.setText(TX.t("captura.verificacion", status=result.status))

    def trace_text(self) -> str | None:
        return None if self.view is None else self.view.trace_json

    def load_text(self, text: str) -> None:
        try:
            view = self.digital.load_trace(text)
        except Exception as exc:
            self._on_error(exc)
            return
        self._request, self._trace = None, None
        self.show_view(view)

    # -- E0.1 transition explanation -------------------------------------------------
    def _on_selection(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if rows and self.view is not None:
            self.explain_row(rows[0])

    def explain_row(self, row: int) -> None:
        """Explain one table row from the pedagogical trace of the shown capture."""
        if self.view is None or not 0 <= row < len(self.view.transitions):
            return
        if self._request is None:
            self.explanation.setPlainText(TX.t("captura.traza_cargada_desde_archivo"))
            return
        if self._trace is None:
            self._pending_row = row
            self.explanation.setPlainText(TX.t("captura.explicando_ejecutando_captura_modo"))
            worker = ServiceWorker(self.app.explain.capture_trace, self._request, True, True)
            self._trace_worker = worker
            worker.signals.finished.connect(self._on_trace)
            worker.signals.failed.connect(self._on_error)
            self.pool.start(worker)
            return
        t = self.view.transitions[row]
        self.explanation.setPlainText(self.transition_text(transition_explanation(self._trace, t.channel_id, t.index)))

    def _on_trace(self, trace) -> None:
        self._trace = trace
        if self._pending_row is not None:
            row, self._pending_row = self._pending_row, None
            self.explain_row(row)

    @staticmethod
    def transition_text(x) -> str:
        lines = [TX.t("captura.tiempo_s_2", v=numero(x.time) if x.time else '—'), TX.t("captura.canal_transicion", channel=x.channel, index=x.index),
                 TX.t("captura.anterior", v=x.previous or '—'), TX.t("captura.nuevo", v=x.new or '—'), TX.t("captura.driver", v=x.driver or '—'),
                 TX.t("captura.cambio_2", why=TX.mensaje(x.why))]
        if x.cause:
            lines.append(TX.t("captura.causa_registrada", cause=x.cause))
        lines.append(TX.t("captura.comprobaciones") + ("; ".join(TX.mensaje(c) for c in x.checks) if x.checks else "—"))
        lines.append(TX.t("captura.eventos_traza", v=', '.join(x.event_ids) or '—'))
        return "\n".join(lines)

    def replay(self) -> None:
        text = self.trace_text()
        if not text:
            show_ui_error(self, ValueError(TX.t("captura.aun_no_hay_nada")), TX.t("captura.op.repetir"))
            return
        try:
            result = self.digital.replay_trace(text)
        except Exception as exc:
            self._on_error(exc)
            return
        self.status.setText(TX.t("captura.repeticion_digest", status=result.status, v=result.digest[:16]))

    def _save(self) -> None:
        text = self.trace_text()
        if not text:
            show_ui_error(self, ValueError(TX.t("captura.no_hay_nada_capturado")), TX.t("captura.op.guardar"))
            return
        path, _ = QFileDialog.getSaveFileName(self, TX.t("captura.guardar_traza_digital"), "", TX.t("captura.traza_digital_json"))
        if not path:
            return
        from pathlib import Path
        Path(path).write_text(text + "\n", encoding="utf-8")
        self.status.setText(TX.t("captura.guardados_bytes_digital_trace", v=len(text)))

    def _load(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, TX.t("captura.cargar_traza_digital"), "", TX.t("captura.traza_digital_json"))
        if not path:
            return
        from pathlib import Path
        try:
            if Path(path).stat().st_size > MAX_TRACE_FILE_BYTES:
                raise ValueError("TRACE_LIMIT: " + TX.t("captura.trace_limit_archivo_supera", MAX_TRACE_FILE_BYTES=MAX_TRACE_FILE_BYTES))
            data = Path(path).read_bytes()
        except (OSError, ValueError) as exc:
            self._on_error(exc)
            return
        self.load_text(data)

    # -- helpers --------------------------------------------------------------------
    def _on_error(self, exc) -> None:
        self.btn_run.setEnabled(True)
        ui = show_ui_error(self, exc, TX.t("captura.analizador_logico"))
        self._set_state(UiState.ERROR, f"ERROR {ui.error_code}: {TX.error(exc, ui.safe_message)}")

    def _set_state(self, state: UiState, text: str | None) -> None:
        self.state = state
        if text is not None:
            self.status.setText(text)
        apply_status_style(self.status, state)
