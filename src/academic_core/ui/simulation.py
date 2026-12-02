# SPDX-License-Identifier: MIT
"""F15 simulation view (F15 §10).

Flow: scenario (demo divider or project circuit) -> analysis kind ->
execute (worker -> ``SimulationService`` -> F8-N) -> real result.
No solver internals in widgets.
"""

from __future__ import annotations

from PySide6.QtCore import QThreadPool, Signal
from PySide6.QtWidgets import (
    QComboBox, QLabel, QPushButton, QTextEdit,
    QWidget,
)

from academic_core.ui.calculo_en_hilo import fila_de_cancelar
from academic_core.ui.errors import show_ui_error
from academic_core.ui.state import UiState, set_busy
from academic_core.ui.theme import apply_status_style
from academic_core.ui.workers import ServiceWorker

#: CI-16 E10: el estado que se muestra cuando la ejecución se detuvo
_ESTADO_DETENIDO = {"AC-SIM-003": "TIEMPO AGOTADO", "AC-SIM-004": "CANCELADO"}


SCENARIOS = (("ejemplo: divisor de tensión", "divider"), ("ejemplo: escalón RC", "rc-step"),
             ("ejemplo: filtro RC (AC)", "rc-ac"))
#: Semilla del Monte Carlo de demostración (repetible, §8.11).
SEMILLA_MC = 2026
#: nombre que se enseña de cada visor del Monte Carlo de la página
NOMBRES_MC = {"mc": "V(n2)"}

SCENARIOS_FOR = {"OP": 0, "DC_SWEEP": 0, "MONTE_CARLO": 0, "TRANSIENT": 1, "AC_POINT": 2, "AC_SWEEP": 2}


class SimulationPanel(QWidget):
    #: CI-7 ola 42: la red marcada en el esquema de la corrida (o ``None``), para
    #: el editor del proyecto (``ui/enlace_proyecto.py``)
    red_marcada = Signal(object)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.svc = app.simulation
        self.state = UiState.IDLE
        self.pool = QThreadPool(self)

        from PySide6.QtWidgets import QFormLayout
        from academic_core.ui.lab_view import LabKit
        self.output = QTextEdit(readOnly=True)
        self.output.setObjectName("Output")
        self.output.setToolTip("Resultado de la simulación o error seguro para la interfaz")
        self.output.setAccessibleName("Resultado de la simulación")      # CI-16 §17.7
        self.kit = LabKit(self, self.output)

        # -- Experiment: the circuit is a consequence of the analysis, shown, not chosen --
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        form.setVerticalSpacing(6)
        self.scenario = QComboBox()
        self.scenario.setToolTip("Circuito de ejemplo que usa el análisis elegido (lo fija el análisis)")
        self.scenario.setAccessibleName("Circuito usado")
        self.scenario.addItems([name for name, _ in SCENARIOS])
        self.scenario.setEnabled(False)  # derived from the analysis: not a control
        form.addRow("Circuito (lo fija el análisis)", self.scenario)
        # A circuit the student built in Engineering > Circuits can replace the demo.
        self.project_circuit = QComboBox()
        self.project_circuit.setToolTip("Analiza un circuito de tus proyectos en lugar del de ejemplo")
        self.project_circuit.setAccessibleName("Circuito del proyecto")
        self.node = QComboBox()
        self.node.setAccessibleName("Nodo de salida")
        self.source = QComboBox()
        self.source.setAccessibleName("Fuente de entrada")
        self._node_label, self._source_label = QLabel("Nodo de salida"), QLabel("Fuente de entrada")
        form.addRow("Circuito del proyecto", self.project_circuit)
        form.addRow(self._node_label, self.node)
        form.addRow(self._source_label, self.source)
        self.kit.experiment.body.addLayout(form)
        self._circuits: list[tuple[str, str]] = []  # (project, circuit) behind each combo entry
        self.project_circuit.currentIndexChanged.connect(self._sync_project)

        # -- Setup: analysis + its parameters ------------------------------------------------
        setup = QFormLayout()
        setup.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        setup.setVerticalSpacing(6)
        self.analysis = QComboBox()
        self.analysis.setToolTip("Tipo de análisis certificado")
        self.analysis.setAccessibleName("Análisis")
        self.analysis.addItems(["OP", "TRANSIENT", "AC_POINT", "AC_SWEEP", "DC_SWEEP",
                                "MONTE_CARLO"])
        setup.addRow("Análisis", self.analysis)
        self.detail = QTextEdit()
        self.detail.setToolTip("Parámetros del escenario (t_stop opcional en TRANSIENT).")
        self.detail.setAccessibleName("Parámetros")
        self.detail.setMaximumHeight(72)
        self.detail.setPlainText("t_stop=0.01 s")
        self.detail_label = QLabel("Parámetros (TRANSIENT)")
        setup.addRow(self.detail_label, self.detail)
        # CI-7 ola 26: lo que se elige del Monte Carlo (solo con MONTE_CARLO)
        from academic_core.ui.mc_config import MCConfigPanel
        self.mc = MCConfigPanel()
        self.mc_label = QLabel("Monte Carlo")
        setup.addRow(self.mc_label, self.mc)
        self.mc.setVisible(False)
        self.mc_label.setVisible(False)
        self.kit.setup.body.addLayout(setup)
        self.analysis.currentTextChanged.connect(self._sync_analysis)

        # -- Tools -----------------------------------------------------------------------------
        self.btn_run = QPushButton("Ejecutar")
        self.btn_run.setProperty("class", "primary")
        self.btn_run.setToolTip("Ejecuta la simulación con el servicio de aplicación")
        self.status = QLabel("LISTO")
        apply_status_style(self.status, UiState.IDLE)
        self.page_header = self.kit.page_header  # spec §8.3; «Encolar» joins it with the queue
        self.page_header.set_primary(self.btn_run)
        self.page_header.set_status(self.status)
        # CI-16 E10 (§19.2): toda ejecución se detiene a los 60 s o al pulsar «Cancelar»
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setToolTip("Detiene la simulación en curso (se detiene sola a los 60 s)")
        self.btn_cancelar.setEnabled(False)
        self.btn_cancelar.clicked.connect(self.cancelar)
        # fuera de la cabecera: sus acciones las fija §8.3; la fila solo se ve mientras corre
        self.fila_cancelar = fila_de_cancelar(self.btn_cancelar)
        self.kit.experiment.body.insertWidget(0, self.fila_cancelar)
        self._detenedor = None
        self.btn_run.clicked.connect(self._run)
        self.kit.presenter.run_action = ("Ejecutar análisis", self._run)
        self.kit.presenter.clear()
        # -- CI-7: el osciloscopio (la forma de onda con cursores y medidas) ----
        from academic_core.ui.scope import ScopePlot
        self.scope = ScopePlot()
        self.scope.setVisible(False)
        self.kit.experiment.body.addWidget(self.scope)
        # -- CI-7: el diagrama de Bode (magnitud y fase con dos ejes) -----------
        from academic_core.ui.bode import BodePlot
        self.bode = BodePlot()
        self.bode.setVisible(False)
        self.kit.experiment.body.addWidget(self.bode)
        # -- CI-7: la curva del barrido (el parametro contra el observable) ------
        from academic_core.ui.sweep import SweepPlot
        self.barrido = SweepPlot()
        self.barrido.setVisible(False)
        self.kit.experiment.body.addWidget(self.barrido)
        # -- CI-7: el multimetro (las lecturas de la corrida) ---------------------
        from academic_core.ui.meter import MeterPanel
        self.multimetro = MeterPanel()
        # CI-7 ola 34: el multímetro mide sin alimentar el circuito de la última corrida
        self.multimetro.fuente_circuito = lambda: getattr(self, "_circuito_ultima", None)
        self.kit.experiment.body.addWidget(self.multimetro)
        # -- CI-7: la curva de Nyquist (la trayectoria de H(jω)) -------------------
        from academic_core.ui.nyquist import NyquistPlot
        self.nyquist = NyquistPlot()
        self.nyquist.setVisible(False)
        self.kit.experiment.body.addWidget(self.nyquist)
        # -- CI-7 ola 23: el diagrama fasorial (§8.9.1) ---------------------------
        from academic_core.ui.fasorial import FasorialPlot
        self.fasorial = FasorialPlot()
        self.fasorial.setVisible(False)
        self.kit.experiment.body.addWidget(self.fasorial)
        # -- CI-7 ola 22: el histograma de Monte Carlo (§8.9.1) -------------------
        from academic_core.ui.histograma import HistogramaPlot
        self.histograma = HistogramaPlot()
        self.histograma.setVisible(False)
        self.kit.experiment.body.addWidget(self.histograma)
        # -- CI-7 ola 24: la dispersión del Monte Carlo (§8.9.1) -------------------
        from academic_core.ui.dispersion import DispersionPlot
        self.dispersion = DispersionPlot()
        self.dispersion.setVisible(False)
        self.kit.experiment.body.addWidget(self.dispersion)
        # -- CI-7 ola 21: el diagrama de Nichols (§8.9.1) -------------------------
        from academic_core.ui.nichols import NicholsPlot
        self.nichols = NicholsPlot()
        self.nichols.setVisible(False)
        self.kit.experiment.body.addWidget(self.nichols)
        # -- CI-7: el espectro de la onda (el analizador de espectro) --------------
        from academic_core.ui.spectrum import SpectrumPlot
        self.espectro = SpectrumPlot()
        self.espectro.setVisible(False)
        self.kit.experiment.body.addWidget(self.espectro)
        # CI-7 ola 38 (§8.9.3): el zoom de v(t) lleva al espectro de ese tramo
        self.scope.vista_cambiada.connect(self.espectro.fijar_vista)
        # CI-7 ola 39 (§8.9.3): un clic en una traza marca su red en el esquema
        from academic_core.ui.schematic import SchematicView
        self.esquema_red = SchematicView()
        self.esquema_red.read_only = True
        self.esquema_red.setAccessibleName("Esquema del circuito simulado")
        self.esquema_red.setMinimumHeight(160)
        self.esquema_red.setVisible(False)
        self.etiqueta_enlace = QLabel("")
        self.etiqueta_enlace.setWordWrap(True)
        self.etiqueta_enlace.setAccessibleName("Enlace de la traza con el esquema")
        self.kit.experiment.body.addWidget(self.esquema_red)
        self.kit.experiment.body.addWidget(self.etiqueta_enlace)
        self._redes_ultima: dict = {}
        self.scope.curva_elegida.connect(self._traza_a_esquema)
        # CI-7 ola 41: también el barrido, el histograma, la dispersión y el ojo
        # (cuelgan de la sonda de la corrida), y el sentido esquema → traza.
        for _g in self._graficas_de_una_sonda():
            _g.curva_elegida.connect(lambda _i, _n: self._traza_a_esquema(None))
        self.esquema_red.elige_red = True
        self.esquema_red.red_elegida.connect(self._esquema_a_traza)
        # -- CI-7: el diagrama de ojo -----------------------------------------------
        from academic_core.ui.eye import EyePlot
        self.ojo = EyePlot()
        self.ojo.setVisible(False)
        self.kit.experiment.body.addWidget(self.ojo)
        self.ojo.grafica.curva_elegida.connect(lambda _i, _n: self._traza_a_esquema(None))
        # -- CI-7: el generador de senales (el instrumento del 17.5) ----------------
        from academic_core.ui.generador import GeneradorPanel
        self.generador = GeneradorPanel()
        self.kit.setup.body.addWidget(self.generador)
        # -- CI-6 §8.1/§8.2/§8.14: la cola de simulaciones de `corre` -------------
        # (en otro hilo, con parciales, cancelar, reanudar y «arreglar»)
        from academic_core.ui.lab_view import Panel
        from academic_core.ui.simulacion_cola import PanelCola
        self.cola = PanelCola(self._circuito_cola)
        caja = Panel("Cola de simulaciones")
        caja.body.addWidget(self.cola)
        self.kit.setup.body.addWidget(caja)
        self.page_header.add_secondary(self.cola.btn_encolar)
        for b in (self.cola.btn_cancelar, self.cola.btn_reanudar, self.cola.btn_arreglar):
            self.page_header.add_overflow_button(b)  # the queue keeps enabling them
        from PySide6.QtWidgets import QApplication
        if QApplication.instance() is not None:
            QApplication.instance().aboutToQuit.connect(self.cola.cierra)
        # -- CI-6 §8.11: informes enlazados con un ejercicio (los guardados) --------
        from academic_core.ui.simulacion_cola import PanelEnlaces
        self.enlaces = PanelEnlaces(self.app.engineering.repo, cola=self.cola,
                                    practica=getattr(self.app, "practice", None))
        caja_e = Panel("Informes enlazados con ejercicios")
        caja_e.body.addWidget(self.enlaces)
        self.kit.setup.body.addWidget(caja_e)
        self.refresh_circuits()
        self._sync_analysis(self.analysis.currentText())

    def _circuito_cola(self, tipo: str):
        """El circuito de la cola: el del proyecto elegido o el de ejemplo."""
        mio = self._chosen_circuit()
        if mio is not None:
            return mio
        return self.svc.demo_rc_step() if tipo == "TRAN" else self.svc.demo_divider()

    # -- project circuits --------------------------------------------------------------------
    def refresh_circuits(self) -> None:
        """Re-read the projects (the student may have built circuits since the last visit)."""
        keep = self.project_circuit.currentText()
        repo = self.app.engineering.repo
        self._circuits = [(p.name, c) for p in repo.list_projects() for c in repo.circuits_of(p.name)]
        self.project_circuit.blockSignals(True)
        self.project_circuit.clear()
        self.project_circuit.addItem("Demostración (según el análisis)")
        self.project_circuit.addItems([f"{p} · {c}" for p, c in self._circuits])
        i = self.project_circuit.findText(keep)
        self.project_circuit.setCurrentIndex(max(i, 0))
        self.project_circuit.blockSignals(False)
        self._sync_project()

    def _chosen_circuit(self):
        i = self.project_circuit.currentIndex() - 1
        if i < 0:
            return None
        project, name = self._circuits[i]
        return self.app.engineering.repo.load_circuit(project, name)

    def _sync_project(self, *_args) -> None:
        circuit = self._chosen_circuit()
        if hasattr(self, "enlaces"):
            i = self.project_circuit.currentIndex() - 1
            self.enlaces.muestra(*(self._circuits[i] if i >= 0 else (None, None)))
        for w in (self.node, self._node_label, self.source, self._source_label):
            w.setVisible(circuit is not None)
        self.scenario.setEnabled(False)
        if circuit is None:
            return
        nets, sources = self.svc.circuit_info(circuit)
        self.node.clear()
        self.node.addItems(nets)
        if nets:
            self.node.setCurrentIndex(len(nets) - 1)  # usually the output sits last
        self.source.clear()
        self.source.addItems(sources)

    def showEvent(self, event) -> None:  # noqa: N802 — Qt override
        super().showEvent(event)
        self.refresh_circuits()

    def _sync_analysis(self, kind: str) -> None:
        """The analysis decides the demo circuit and whether t_stop applies."""
        self.scenario.setCurrentIndex(SCENARIOS_FOR[kind])
        transient = kind == "TRANSIENT"
        self.detail.setVisible(transient)
        self.detail_label.setVisible(transient)
        self.mc.setVisible(kind == "MONTE_CARLO")
        self.mc_label.setVisible(kind == "MONTE_CARLO")

    def _run(self) -> None:
        kind = self.analysis.currentText()
        mc = None
        if kind == "MONTE_CARLO":
            from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
            try:
                mc = self.mc.config()
            except EntradaInvalida as exc:       # no se corre: se dice en el panel
                self.mc.aviso.setText(str(exc))
                self.output.setPlainText(f"Monte Carlo no válido: {exc}")
                self._set_state(UiState.ERROR, "CONFIGURACIÓN NO VÁLIDA")
                return
        self._set_state(UiState.RUNNING, "EJECUTANDO…")
        circuit = self._chosen_circuit()  # read on the UI thread
        i = self.project_circuit.currentIndex() - 1
        origen = self._circuits[i] if circuit is not None and i >= 0 else None
        mine = None if circuit is None else (circuit, self.node.currentText(),
                                             self.source.currentText(), origen)
        realismo = (self.generador.rout(), self.multimetro.real.isChecked(),
                    self.scope.sonda_real(), self.generador.bw())
        from academic_core.application.plazo import MAX_OPERACION_S, Detenedor
        self._detenedor = Detenedor()
        worker = ServiceWorker(self._execute, kind,
                               self.detail.toPlainText(), mine, realismo, mc
                               ).limita(MAX_OPERACION_S, self._detenedor)
        worker.signals.finished.connect(self._on_result)
        worker.signals.failed.connect(self._on_error)
        self.pool.start(worker)

    def _corre_real(self, realismo, session_id, circuit, analysis, *, probes=(),
                    instruments=(), measurements=(), stimuli=(), verify=False,
                    seed=None):
        """CI-7 (§8.10): Rout del generador y carga de los instrumentos reales.

        ``realismo = (rout, multímetro_real[, sonda])``. Con algo que cargue
        se corre dos veces (ideal y cargado) y se devuelve la cargada con la
        comparación de lecturas y medidas. El circuito cargado es una copia
        con resistencias (y condensadores de sonda) de más: el motor de
        siempre lo resuelve.
        """
        from academic_core.domain.circuits.lab import realismo as rl
        # CI-7 ola 39: red (nodo +) de cada sonda de tensión, para el enlace con el esquema
        self._redes_ultima = {k: pr.p for k, pr in probes
                              if hasattr(pr, "p") and hasattr(pr, "n")}
        # CI-7 ola 41: las curvas lógicas se llaman como la entrada (D0…)
        self._redes_ultima.update({k.split(":", 1)[1]: pr.p for k, pr in probes
                                   if k.startswith("logic:") and hasattr(pr, "p")})
        rout, multimetro_real, *resto = realismo or (None, False)
        sonda = resto[0] if resto else None
        bw_gen = resto[1] if len(resto) > 1 else None
        if rout is not None or bw_gen is not None:
            fuente = next((c.ref for c in circuit.components
                           if c.type.upper() == "V"), "")
            if not fuente:
                raise rl.RealismoError(
                    "generador real: el circuito no tiene fuente de tensión")
            if rout is not None:
                circuit, _carga = rl.con_rout(circuit, fuente, rout)
            if bw_gen is not None:     # después de Rout: el búfer va detrás de la fuente
                circuit, _carga = rl.con_ancho_banda(circuit, fuente, bw_gen)
        kwargs = dict(probes=probes, instruments=instruments,
                      measurements=measurements, stimuli=stimuli, verify=verify)
        if seed is not None:
            kwargs["seed"] = seed
        if not multimetro_real and sonda is None:
            return self.svc.run_analysis(session_id, circuit, analysis, **kwargs), ()
        # CI-7 ola 41: las sondas lógicas se toman ideales (no cargan)
        cargado, cargas = rl.carga_instrumentos(circuit, probes,
                                                tuple((k, sp) for k, sp in instruments
                                                      if k != "logic"),
                                                multimetro=multimetro_real,
                                                sonda=sonda)
        if not cargas:
            return self.svc.run_analysis(session_id, circuit, analysis, **kwargs), ()
        ideal = self.svc.run_analysis(session_id + "-ideal", circuit, analysis, **kwargs)
        real = self.svc.run_analysis(session_id, cargado, analysis, **kwargs)
        comparacion = tuple(rl.compara_lecturas(ideal.run.readings,
                                                real.run.readings, cargas))
        comparacion += tuple(rl.compara_lecturas(ideal.run.measurements,
                                                 real.run.measurements, cargas))
        return real, comparacion

    def _execute(self, kind: str, params_text: str, mine=None, realismo=None, mc=None):
        import uuid
        from decimal import Decimal as _D
        # CI-7 ola 42: de qué circuito del proyecto es la corrida, y su netlist
        # (el enlace con el editor solo vale si el editor muestra esa misma)
        self._origen_ultima = None
        if mine is not None:  # a circuit from the student's project
            circuit, node, source, *resto = mine
            if resto and resto[0] is not None:
                self._origen_ultima = (*resto[0], circuit.to_netlist())
            t_stop = "0.01 s"
            for part in params_text.split(";"):
                if "=" in part and "t_stop" in part.split("=", 1)[0]:
                    t_stop = part.split("=", 1)[1].strip()
            plan = self.svc.plan_project(circuit, kind, node, source, t_stop)
            plan.pop("verify", None)
            circuito_plan = plan.pop("circuit")
            # el de esta corrida (el fasorial y las asíntotas lo leen después)
            self._circuito_ultima = circuito_plan
            if "instruments" in plan:
                plan["probes"], plan["instruments"] = self._con_logicas(
                    circuito_plan, tuple(plan.get("probes", ())), tuple(plan["instruments"]))
            return self._corre_real(realismo, f"sim-{uuid.uuid4().hex[:8]}",
                                    circuito_plan, plan.pop("analysis"),
                                    verify=True, **plan)
        from academic_core.domain.circuits.lab.model import (
            AnalysisKind,
            AnalysisSpec,
            InstrumentKind,
            InstrumentSpec,
            MeasurementKind,
            MeasurementSpec,
            ParameterProbe,
            ScopeChannel,
            VoltageProbe,
        )
        session_id = f"sim-{uuid.uuid4().hex[:8]}"
        meter = ("meter", InstrumentSpec(InstrumentKind.VOLTMETER.value, probe="vout"))
        instruments: tuple = ()
        if kind == "OP":
            circuit = self.svc.demo_divider()
            probes = (("vout", VoltageProbe("n2", "0")),)
            measurements = (("vdc", MeasurementSpec(kind=MeasurementKind.DC_VALUE.value,
                                                    probe="vout")),)
            analysis = AnalysisSpec(kind=AnalysisKind.OP.value)
            instruments = (meter,)
        elif kind == "TRANSIENT":
            from academic_core.domain.circuits.mna.transient import TransientConfig
            tstop = _D("0.005")
            for part in params_text.split(";"):
                if "=" in part and "t_stop" in part.split("=", 1)[0]:
                    tstop = self.svc.decimal(part.split("=", 1)[1].strip())
            circuit = self.svc.demo_rc_step()
            # dos canales (salida y entrada): el modo X-Y los necesita (§8.10)
            disparo = self.scope.disparo("vout", tstop)   # CI-7 ola 36
            instruments = (meter, ("scope", InstrumentSpec(
                InstrumentKind.OSCILLOSCOPE.value,
                channels=(ScopeChannel("vout"), ScopeChannel("vin")),
                window=None if disparo else (_D("0"), tstop),
                trigger=disparo)))
            probes = (("vout", VoltageProbe("out", "0")),
                      ("vin", VoltageProbe("in", "0")))
            measurements = (("vmax", MeasurementSpec(kind=MeasurementKind.MAX.value,
                                                     probe="vout")),)
            analysis = AnalysisSpec(
                kind=AnalysisKind.TRANSIENT.value,
                transient=TransientConfig("TR", tstop, _D("0.00005"),
                                          _D("1E-12"), _D("0.0005"),
                                          _D("1E-4"), _D("1E-6")))
        elif kind in ("AC_POINT", "AC_SWEEP"):
            from academic_core.domain.circuits.units import parse_quantity
            circuit = self.svc.demo_rc_ac()
            probes = (("vout", VoltageProbe("out", "0")),)
            measurements = ()
            if kind == "AC_POINT":
                instruments = (meter,)
                analysis = AnalysisSpec(kind=AnalysisKind.AC_POINT.value,
                                        frequency=parse_quantity("1 kHz"))
            else:
                instruments = (("bode", InstrumentSpec(
                    InstrumentKind.FREQUENCY_RESPONSE.value)),)
                analysis = AnalysisSpec(
                    kind=AnalysisKind.AC_SWEEP.value,
                    frequencies=(parse_quantity("100 Hz"),
                                 parse_quantity("1 kHz"),
                                 parse_quantity("10 kHz")),
                    input_source="V1", output_p="out", output_n="0")
        elif kind == "MONTE_CARLO":
            # CI-7 ola 22: divisor con R1 y R2 inciertas; ola 26: iteraciones,
            # tolerancia, distribución y semilla las elige el panel (por defecto,
            # 200 iteraciones, ±5 % uniforme y semilla 2026)
            from academic_core.domain.circuits.circuits.mc_config import (
                ConfigMC,
                distribuciones,
            )
            from academic_core.domain.circuits.mna.analysis import (
                MCConfig,
                ObservableSpec,
            )
            cfg = mc or ConfigMC()
            circuit = self.svc.demo_divider()
            # ola 24: R1 y R2 muestreados, para la dispersión frente a V(n2)
            probes = (("vout", VoltageProbe("n2", "0")),
                      ("r1", ParameterProbe("R1", "value")),
                      ("r2", ParameterProbe("R2", "value")))
            measurements = ()
            instruments = (("mc", InstrumentSpec(
                InstrumentKind.SWEEP_VIEWER.value, probe="vout")),
                ("mc_R1", InstrumentSpec(InstrumentKind.SWEEP_VIEWER.value, probe="r1")),
                ("mc_R2", InstrumentSpec(InstrumentKind.SWEEP_VIEWER.value, probe="r2")))
            nominales = tuple((c.ref, c.value.value * c.value.unit.factor)
                              for c in circuit.components if c.ref in ("R1", "R2"))
            dists = distribuciones(nominales, cfg)
            analysis = AnalysisSpec(kind=AnalysisKind.MONTE_CARLO.value, mc=MCConfig(
                cfg.iteraciones, dists, None, (ObservableSpec("node_voltage", "n2"),),
                "dc-op"))
            self._circuito_ultima = circuit
            # sin estímulo del generador: el Monte Carlo es sobre el OP
            return self._corre_real(realismo, session_id, circuit, analysis,
                                    probes=probes, instruments=instruments,
                                    measurements=measurements, verify=False,
                                    seed=cfg.semilla)
        else:  # DC_SWEEP
            from academic_core.domain.circuits.mna.analysis import (
                GridSpec,
                ObservableSpec,
                ParamAddress,
                SweepConfig,
            )
            circuit = self.svc.demo_divider()
            probes = (("vout", VoltageProbe("n2", "0")),)
            measurements = ()
            # El visor del barrido: la curva del parametro contra el observable.
            instruments = (("sweep", InstrumentSpec(
                InstrumentKind.SWEEP_VIEWER.value, probe="vout")),)
            analysis = AnalysisSpec(
                kind=AnalysisKind.DC_SWEEP.value,
                sweep=SweepConfig(
                    ParamAddress("V1", "value"),
                    GridSpec.linear(_D("0"), _D("5"), _D("1")),
                    observables=(ObservableSpec("node_voltage", "n2"),)))
        # El circuito de la corrida, para lo que se le pida despues (las
        # asintotas del Bode, 17.5 ✓).
        self._circuito_ultima = circuit
        # El estimulo que pide el generador (17.5 ✓): si no se puede formar,
        # la corrida sigue con el suyo ✓ y se dice ✓.
        estimulos = ()
        fuente = next((c.ref for c in circuit.components
                       if c.type.upper() in ("V", "I")), "")
        if fuente and self.generador.es_onda_del_motor():
            # CI-7 ola 32: la onda del motor va en la fuente de una copia
            from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
            from academic_core.domain.circuits.lab.generador_ondas import con_onda
            onda = self.generador.onda()
            if onda is not None:
                try:
                    circuit = con_onda(circuit, fuente, onda)
                    self._circuito_ultima = circuit
                except EntradaInvalida as exc:
                    self.generador.etiqueta.setText(f"no se aplicó la onda: {exc}")
        elif fuente:
            estimulo = self.generador.estimulo(fuente)
            if estimulo is not None:
                estimulos = (estimulo,)
        probes, instruments = self._con_logicas(circuit, probes, instruments)
        return self._corre_real(realismo, session_id, circuit, analysis, probes=probes,
                                instruments=instruments, measurements=measurements,
                                stimuli=estimulos, verify=True)

    def _con_logicas(self, circuit, probes, instruments) -> tuple:
        """CI-7 ola 41 (§8.9.1): las entradas lógicas del osciloscopio.

        Cada entrada ``nombre=red`` es una sonda de tensión propia (clave
        ``logic:nombre``) que no ocupa un canal analógico; van en un segundo
        osciloscopio, ``logic``, con la misma ventana y el mismo disparo que el
        analógico, para que compartan la base de tiempos. Una red que no está en
        el circuito no se sondea y se dice (``self._avisos_logica``). No se toca
        ningún widget: esto puede correr fuera del hilo de la interfaz."""
        from dataclasses import replace as _replace
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.entradas_logicas import (
            parsea_asignaciones,
        )
        from academic_core.domain.circuits.lab.model import (
            InstrumentKind, ScopeChannel, VoltageProbe,
        )
        self._avisos_logica = ()
        self._redes_logicas = {}
        scope = next((spec for clave, spec in instruments
                      if clave == "scope" and spec.kind == InstrumentKind.OSCILLOSCOPE.value),
                     None)
        try:
            pedidas = parsea_asignaciones(self.scope.entradas.text())
        except EntradaInvalida as exc:
            self._avisos_logica = (f"entradas lógicas no válidas: {exc}",)
            return probes, instruments
        if not pedidas:
            return probes, instruments
        if scope is None:
            self._avisos_logica = ("entradas lógicas: esta corrida no tiene osciloscopio "
                                   "(solo el transitorio)",)
            return probes, instruments
        redes = set(getattr(circuit, "nets", ()) or ())
        validas = [(n, r) for n, r in pedidas if r in redes]
        fuera = [f"{n}={r}" for n, r in pedidas if r not in redes]
        if fuera:
            self._avisos_logica = ("no están en el circuito y no se sondean: "
                                   + ", ".join(fuera),)
        if not validas:
            return probes, instruments
        nuevas = tuple((f"logic:{n}", VoltageProbe(r, "0")) for n, r in validas)
        self._redes_logicas = {n: r for n, r in validas}
        logic = _replace(scope, channels=tuple(ScopeChannel(k) for k, _p in nuevas))
        return tuple(probes) + nuevas, tuple(instruments) + (("logic", logic),)

    def _on_result(self, salida) -> None:
        result, comparacion = salida if isinstance(salida, tuple) else (salida, ())
        lines = [f"ejecución: {result.run.run_id}",
                 f"estado: {result.run.status} engine={result.run.engine_status}",
                 f"digest: {result.digest[:16]}",
                 f"medidas: {len(result.run.measurements)}"]
        for m in result.run.measurements:
            lines.append(f"• {m.key} [{m.status}] {m.value}")
        self.output.setPlainText("\n".join(lines))
        self.kit.notice.setText("")
        self._muestra_esquema()
        self._pintar_osciloscopio(result)
        self._pintar_bode(result)
        self._pintar_barrido(result)
        self.multimetro.fijar(getattr(result.run, "measurements", ()))
        self.multimetro.fijar_carga(comparacion)
        self.scope.fijar_carga(comparacion)
        self._pintar_nyquist(result)
        self._pintar_fasorial(result)
        self._pintar_espectro(result)
        self._pintar_ojo(result)
        self.kit.presenter.show_run(result.run)
        from academic_core.application.lab_service import aviso_de_ejecucion
        aviso = aviso_de_ejecucion(result.run)   # CI-16 E11: un límite o un fallo no es «ÉXITO»
        if aviso is None:
            self._set_state(UiState.SUCCESS, "ÉXITO")
            return
        self.output.setPlainText(aviso + "\n\n" + self.output.toPlainText())
        self.kit.notice.setText(aviso)
        self._set_state(UiState.WARNING, "LÍMITE ALCANZADO" if aviso.startswith("Se alcanzó")
                        else "SIN RESULTADO COMPLETO")

    def _muestra_esquema(self) -> None:
        """El esquema de la corrida, sin ninguna red marcada, y el enlace limpio."""
        circuito = getattr(self, "_circuito_ultima", None)
        self.esquema_red.resalta_red(None)
        self.etiqueta_enlace.setText("")
        self.red_marcada.emit(None)            # ola 42: el editor del proyecto, también
        self.esquema_red.set_circuit(circuito)
        self.esquema_red.setVisible(circuito is not None)
        for g in self._todas_las_graficas():
            g.resalta_curva(None)

    def _graficas_de_una_sonda(self) -> tuple:
        """Las gráficas que dibujan la sonda única de la corrida (no el
        osciloscopio, cuyas curvas llevan el nombre de su sonda)."""
        vistas = (self.bode, self.nyquist, self.nichols, self.espectro, self.barrido,
                  self.histograma, self.dispersion, getattr(self, "ojo", None))
        return tuple(v.grafica for v in vistas if v is not None)

    def _todas_las_graficas(self) -> tuple:
        return (self.scope.grafica, *self.scope._carriles, self.scope.logica,
                *self._graficas_de_una_sonda())

    def _sonda_unica(self):
        """La clave de la sonda que dibujan las gráficas de una sola sonda."""
        redes = getattr(self, "_redes_ultima", {}) or {}
        analogicas = [k for k in redes if k not in getattr(self, "_redes_logicas", {})
                      and not k.startswith("logic:")]
        if len(analogicas) == 1:
            return analogicas[0]
        return "vout" if "vout" in redes else None

    def _esquema_a_traza(self, red) -> None:
        """CI-7 ola 41 (§8.9.3, «y viceversa»): un clic en una red del esquema
        resalta las trazas que la miden. En el osciloscopio y en las entradas
        lógicas, la curva de cada sonda de esa red; en las gráficas de una sola
        sonda, su curva principal si esa sonda mide la red."""
        from academic_core.domain.circuits.circuits.enlace_esquema import (
            indice_de_curva, sondas_de_red,
        )
        for g in self._todas_las_graficas():
            g.resalta_curva(None)
        self.trazas_marcadas = ()
        self.red_marcada.emit(red)
        if red is None:
            self.esquema_red.resalta_red(None)
            self.etiqueta_enlace.setText("")
            return
        self.esquema_red.resalta_red(red)
        # «logic:D0» es la clave interna de la sonda «D0»: se cuenta una vez
        claves = tuple(k for k in sondas_de_red(getattr(self, "_redes_ultima", {}) or {}, red)
                       if not k.startswith("logic:"))
        if not claves:
            self.etiqueta_enlace.setText(
                f"red «{red}» → ninguna traza de la corrida la mide")
            return
        marcadas = []
        for g, vista in ([(self.scope.grafica, "osciloscopio")]
                         + [(c, "carril") for c in self.scope._carriles]
                         + [(self.scope.logica, "lógicas")]):
            i = indice_de_curva([c.nombre for c in g.curvas], claves)
            if i is not None:
                g.resalta_curva(i)
                marcadas.append(f"{g.curvas[i].nombre} ({vista})")
        unica = self._sonda_unica()
        if unica in claves:
            for g in self._graficas_de_una_sonda():
                if g.curvas and g.isVisibleTo(self):
                    g.resalta_curva(0)
                    marcadas.append(f"{g.curvas[0].nombre} ({g.accessibleName()})")
        self.trazas_marcadas = tuple(marcadas)
        self.etiqueta_enlace.setText(
            f"red «{red}» → sondas {', '.join(claves)}"
            + (f"; trazas resaltadas: {', '.join(marcadas)}" if marcadas
               else "; ninguna gráfica visible las dibuja"))

    def _traza_a_esquema(self, nombre) -> None:
        """Un clic en una traza marca en el esquema la red de su sonda.

        ``nombre`` es la clave de la sonda (curvas del osciloscopio); ``None``
        (Bode, Nyquist, Nichols, espectro: una sola sonda) usa la de la corrida."""
        redes = getattr(self, "_redes_ultima", {}) or {}
        if nombre is None:
            nombre = self._sonda_unica()
        elif nombre.endswith(" (X)"):        # tramo indefinido de una entrada lógica
            nombre = nombre[:-4]
        red = redes.get(nombre)
        if red is None:
            self.etiqueta_enlace.setText(
                f"la traza «{nombre or '?'}» no es de un nodo del circuito: no hay red que marcar")
            return
        if not self.esquema_red.resalta_red(red):
            self.etiqueta_enlace.setText(
                f"la traza «{nombre}» mide la red «{red}», que no está en este esquema")
            return
        self.etiqueta_enlace.setText(
            f"traza «{nombre}» → red «{red}» marcada en el esquema")
        self.red_marcada.emit(red)

    def _pintar_osciloscopio(self, result) -> None:
        """Si la corrida trae la forma de onda, se pinta (CI-7 §17.5)."""
        from academic_core.domain.circuits.lab.model import ScopeData
        for lectura in getattr(result.run, "readings", ()) or ():
            datos = getattr(lectura, "data", None)
            if isinstance(datos, ScopeData) and getattr(lectura, "key", None) == "logic":
                continue
            if isinstance(datos, ScopeData):
                self._pinta_logicas(result)
                medidas = self._medidas_de_la_onda(datos)
                self.scope.fijar(datos, medidas)
                self.scope.fijar_estado_disparo(datos)
                self.scope.setVisible(True)
                return
            if getattr(lectura, "key", None) == "scope":
                # disparo sin captura (NO_TRIGGER...): el osciloscopio sigue a
                # la vista para poder cambiar el modo y volver a simular
                self.scope.fijar_estado_disparo(None, lectura)
                self.scope.setVisible(True)
                return
        self.scope.setVisible(False)

    def _pinta_logicas(self, result) -> None:
        """CI-7 ola 41: la lectura ``logic`` (si la hay) va a las entradas lógicas."""
        from academic_core.domain.circuits.lab.model import ScopeData
        avisos = list(getattr(self, "_avisos_logica", ()))
        for lectura in getattr(result.run, "readings", ()) or ():
            if getattr(lectura, "key", None) != "logic":
                continue
            datos = getattr(lectura, "data", None)
            if isinstance(datos, ScopeData):
                self.scope.fijar_logico(datos, avisos)
                return
            avisos.append(f"entradas lógicas sin datos: {getattr(lectura, 'status', '')} "
                          f"{getattr(lectura, 'reason', '')}".strip())
        if self.scope._fuente_logica is None or self.scope._fuente_logica[0] == "sondas":
            self.scope.fijar_logico(None, avisos)

    def _pintar_ojo(self, result) -> None:
        """Si la corrida trae la forma de onda, se dibuja su diagrama de ojo."""
        from academic_core.domain.circuits.lab.model import ScopeData
        for lectura in getattr(result.run, "readings", ()) or ():
            datos = getattr(lectura, "data", None)
            if isinstance(datos, ScopeData) and datos.channels:
                canal = datos.channels[0]
                self.ojo.fijar((canal.times, canal.coupled))
                self.ojo.setVisible(True)
                return
        self.ojo.setVisible(False)

    def _pintar_espectro(self, result) -> None:
        """Si la corrida trae la forma de onda, se calcula su espectro (CI-7).

        El espectro lo calcula el dominio (la DFT del mathlab ✓) sobre las
        muestras del osciloscopio ✓.
        """
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.simulacion import (
            espectro_de_onda,
        )
        from academic_core.domain.circuits.lab.model import ScopeData
        for lectura in getattr(result.run, "readings", ()) or ():
            datos = getattr(lectura, "data", None)
            if isinstance(datos, ScopeData) and datos.channels:
                canal = datos.channels[0]
                # la ventana la elige el analizador; el espectro, el dominio
                self.espectro.fijar_onda(canal.times, canal.coupled)
                self.espectro.setVisible(True)
                return
        self.espectro.setVisible(False)

    def _pintar_nyquist(self, result) -> None:
        """Si la corrida trae la respuesta en frecuencia, se pinta su Nyquist.

        La trayectoria sale del Bode (magnitud y fase) ✓: no hace falta otro
        motor ✓.
        """
        from academic_core.domain.circuits.circuits.nyquist import (
            nyquist_desde_bode,
        )
        from academic_core.domain.circuits.lab.model import BodeData
        for lectura in getattr(result.run, "readings", ()) or ():
            datos = getattr(lectura, "data", None)
            if isinstance(datos, BodeData):
                self.nyquist.fijar(nyquist_desde_bode(datos))
                self.nyquist.setVisible(True)
                self.nichols.fijar(datos)        # CI-7 ola 21: de la misma traza
                self.nichols.setVisible(True)
                return
        self.nyquist.setVisible(False)
        self.nichols.setVisible(False)

    def _pintar_fasorial(self, result) -> None:
        """Con una lectura AC de un punto, el diagrama fasorial (CI-7 ola 23).

        Es el del circuito de la corrida (instrumentos ideales) a la
        frecuencia de la lectura, resuelto por el motor AC de producción.
        """
        from academic_core.domain.circuits.circuits.fasorial import diagrama_fasorial
        circuito = getattr(self, "_circuito_ultima", None)
        for lectura in getattr(result.run, "readings", ()) or ():
            f = getattr(getattr(lectura, "data", None), "frequency_hz", None)
            if f is not None and circuito is not None:
                self.fasorial.fijar(diagrama_fasorial(circuito, f"{f} Hz"), circuito)
                self.fasorial.setVisible(True)
                return
        self.fasorial.setVisible(False)

    def _pintar_barrido(self, result) -> None:
        """Si la corrida trae la curva del barrido, se pinta (CI-7 §17.5)."""
        from academic_core.domain.circuits.lab.model import SweepData
        mc = []                                   # (clave, SweepData) de Monte Carlo
        for lectura in getattr(result.run, "readings", ()) or ():
            datos = getattr(lectura, "data", None)
            if isinstance(datos, SweepData):
                if "plan_digest" in dict(datos.extra or ()):   # un Monte Carlo
                    mc.append((lectura.key, datos))
                    continue
                self.barrido.fijar(datos)
                self.barrido.setVisible(True)
                self.histograma.setVisible(False)
                self.dispersion.setVisible(False)
                return
        if mc:
            # el histograma, del primero (el observable); la dispersión, de él
            # frente a los demás de la misma corrida (los parámetros muestreados)
            clave, principal = mc[0]
            self.histograma.fijar(principal)
            self.histograma.setVisible(True)
            self.barrido.setVisible(False)
            otros = {k.removeprefix("mc_"): d for k, d in mc[1:]}
            if otros:
                self.dispersion.fijar(principal, otros, NOMBRES_MC.get(clave, clave))
            self.dispersion.setVisible(bool(otros))
            return
        self.barrido.setVisible(False)
        self.histograma.setVisible(False)
        self.dispersion.setVisible(False)

    def _pintar_bode(self, result) -> None:
        """Si la corrida trae la respuesta en frecuencia, se pinta (CI-7 §17.5).

        Las **asintotas** de la magnitud (§17.5 ✓) se piden al servicio, que
        las calcula sobre el circuito de la corrida ✓.
        """
        from academic_core.domain.circuits.lab.model import BodeData
        for lectura in getattr(result.run, "readings", ()) or ():
            datos = getattr(lectura, "data", None)
            if isinstance(datos, BodeData):
                self.bode.fijar(datos, self._asintotas_del_bode())
                self.bode.setVisible(True)
                return
        self.bode.setVisible(False)

    def _asintotas_del_bode(self):
        """Las asintotas del circuito de la ultima corrida (si las hay ✓)."""
        circuito = getattr(self, "_circuito_ultima", None)
        if circuito is None:
            return None
        try:
            vista = self.eng.asintotas_bode(circuito, "in", "out", "0")
        except Exception:  # noqa: BLE001 — sin asintotas se sigue
            return None
        if vista.estado != "SOLVED":
            return None
        return tuple((a.w_inicio, a.intercepto) for a in vista.solucion.asintotas)

    @staticmethod
    def _medidas_de_la_onda(datos):
        """Las medidas las calcula el dominio (§8.9.4), no la vista."""
        from academic_core.domain.circuits.circuits.simulacion import mide
        canales = getattr(datos, "channels", ())
        if not canales:
            return {}
        canal = canales[0]
        try:
            return mide(list(canal.times), list(canal.coupled))
        except Exception:  # noqa: BLE001 — sin medidas se muestran sin ellas
            return {}

    def cancelar(self) -> None:
        """CI-16 E10: detiene la ejecución en curso; llega como error AC-SIM-004."""
        if self._detenedor is not None:
            self._detenedor.cancelar()

    def _on_error(self, exc) -> None:
        ui = show_ui_error(self, exc, "Simulación")
        self.output.setPlainText(f"{ui.error_code}: {ui.safe_message}")
        self.kit.show_log()
        self._set_state(UiState.ERROR, _ESTADO_DETENIDO.get(ui.error_code, f"ERROR {ui.error_code}"))

    def _set_state(self, state: UiState, text: str) -> None:
        self.state = state
        self.status.setText(text)
        apply_status_style(self.status, state)
        set_busy(state, self.btn_run)
        if hasattr(self, "btn_cancelar"):
            self.btn_cancelar.setEnabled(state == UiState.RUNNING)
            self.fila_cancelar.setVisible(state == UiState.RUNNING)
            if state != UiState.RUNNING:
                self._detenedor = None
