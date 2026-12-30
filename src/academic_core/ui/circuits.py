"""Engineering workspace: Circuits (UX 2026, prompt 6).

Context (project / circuit) -> Tools (toolbar) -> Visualization (components,
netlist) -> Results (topology, calculations, backends). Structured views
only: no schematic editor, no simulation runs. The service owns
circuits/results; this panel reflects them.

The panel is the page of the route ``engineering/circuits`` only; Aerospace
has its own page (``OrbitPanel``, spec visual-shell §8.0.1).
"""

from __future__ import annotations

from decimal import Decimal

from fractions import Fraction

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QHBoxLayout, QHeaderView, QLabel,
    QListWidgetItem, QPushButton, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)

from academic_core.application import schematic as S
from academic_core.application.circuits_archivos import lee_fichero_acotado
from academic_core.domain.circuits.circuits import bloques as B
from academic_core.domain.circuits.circuits import dibujo as D
from academic_core.domain.circuits.circuits import editor as E
from academic_core.domain.circuits.circuits.formato import nombre_fichero_seguro
from academic_core.ui.biblioteca import BibliotecaDialog
from academic_core.ui.canvas import Selection
from academic_core.ui.calculo_en_hilo import calcula
from academic_core.ui.control import ControlPage
from academic_core.ui.dialogs import information, prompt_form
def _complejo_ohm(texto: str):
    """«50 + j20 ohm» (o «50 ohm») como impedancia compleja ✓."""
    from academic_core.domain.circuits.math.decimal_complex import (
        DecimalComplex,
    )
    from academic_core.domain.circuits.units import parse_quantity
    limpio = str(texto).strip()
    if " " in limpio and "+j" in limpio.replace(" ", ""):
        partes = limpio.replace(" ", "").split("+j")
        real = parse_quantity(partes[0] if "ohm" in partes[0] else partes[0] + " ohm")
        imag = parse_quantity(partes[1] if "ohm" in partes[1] else partes[1] + " ohm")
        return DecimalComplex(real.to_base(), imag.to_base())
    cantidad = parse_quantity(limpio)
    return DecimalComplex(cantidad.to_base(), Decimal(0))


from academic_core.ui.iv import IvDialog
from academic_core.ui.outputs import OutputsDialog
from academic_core.ui.oracle import OracleDialog
from academic_core.ui.schematic import SchematicPage, TransformPage
from academic_core.ui.spice import SpiceImportDialog
from academic_core.ui.errors import show_ui_error
from academic_core.ui.state import UiState
from academic_core.ui.state_store import schematic_style, set_schematic_style
from academic_core.ui.theme import apply_status_style, current_tokens
from academic_core.ui.versions import VersionsDialog
from academic_core.ui.workspace import (
    EmptyState, HintList, KeyValueList, Metric, PageHeader, Panel, fit_to_current, icon_for, menu_button,
)

def _opciones(nombres) -> list[tuple[str, str]]:
    """Las opciones de un desplegable de `prompt_form`, que espera pares (texto, dato).

    Una lista de nombres sueltos no vale: `prompt_form` desempaqueta cada uno, así que «0» o
    «out» rompen el formulario y «in» se lee como el nodo «n» (defecto de «Etapa…», «Regla de
    Mason…» y «Curva I-V…», corregido en CI-16).
    """
    return [(n, n) for n in nombres]


#: lo que devuelve `EngineeringPanel._calcula_panel` cuando el cálculo no ha llegado a buen fin
_FALLO = object()

COMPONENT_COLUMNS = ("Ref", "Tipo", "Valor", "Pines")
CALC_COLUMNS = ("Nombre", "Valor", "Unidad", "Digest")


def _table(columns: tuple[str, ...], name: str) -> QTableWidget:
    t = QTableWidget(0, len(columns))
    t.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
    t.setHorizontalHeaderLabels(columns)
    t.setAccessibleName(name)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(32)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    t.horizontalHeader().setTextElideMode(Qt.TextElideMode.ElideRight)  # narrow: «Nom…», not cut
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    t.setShowGrid(False)
    return t


#: Intervalo del autoguardado (instantánea de historial) del circuito abierto.
AUTOGUARDADO_MS = 60_000
#: CI-16 E10: plazo de la clasificación automática al elegir un circuito (hilo de la interfaz)
PLAZO_CLASIFICACION_S = 0.5


class EngineeringPanel(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._sesion = None            # ejercicio abierto en el laboratorio (CI-13, §15.5)
        self._reloj_ej = None
        self._tips_orig: dict = {}
        self.app = app  # AcademicApp facade
        self.eng = app.engineering
        self.project: str | None = None
        self.circuit_name: str | None = None
        self.state = UiState.IDLE
        self._pnames: list[str] = []
        self._cnames: list[str] = []
        self._hists: dict = {}            # (project, circuit, ruta) -> editor.Historial
        self._clipboard: str = ""         # a `circuits/1` document copied from the schematic
        self._bloques: dict = {}          # the block library of the open circuit (name -> SubSheet)
        self._ruta: list[str] = []        # sheets entered to edit; empty = the top circuit
        self.calculos_hechos: list[str] = []   # CI-16 G2: títulos de los cálculos acabados bien

        self._build_circuits(self)
        self.refresh_projects()

    # -- layout --------------------------------------------------------------------------
    def _build_circuits(self, host: QWidget) -> None:
        root = QVBoxLayout(host)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)  # compact page: 12 between the header and the panels

        # Tools: the page header and its menus (spec visual-shell §8.3) ---------------------
        self.btn_new_proj = QPushButton("Nuevo proyecto")
        self.btn_new_ckt = QPushButton("Nuevo circuito")
        self.btn_add_comp = QPushButton("Añadir componente")
        self.btn_equiv = QPushButton("Thévenin/Norton…")
        self.btn_equiv.setToolTip("Equivalente visto desde dos nodos del circuito (cálculo exacto)")
        self.btn_laplace = QPushButton("Laplace…")
        self.btn_laplace.setToolTip("La tensión de un nodo en el tiempo: V(s) exacta, los polos y "
                                    "x(t) con la tabla, más los teoremas de valor inicial y final (§4.8)")
        self.btn_hs = QPushButton("H(s)…")
        self.btn_hs.setToolTip("La función de transferencia H(s) = V_salida/V_entrada de un "
                               "divisor, en símbolos (§4.12)")
        self.btn_jw = QPushButton("H(jω)…")
        self.btn_jw.setToolTip("La H(s) del divisor evaluada en s = jω, contrastada con el "
                               "motor de CA: magnitud y fase (§4.12)")
        self.btn_barrido = QPushButton("Barrido…")
        self.btn_barrido.setToolTip("Barre |H(jω)|∠φ de H(s) sobre un grid logarítmico "
                                    "de frecuencias, contrastado punto a punto con el motor "
                                    "de CA (§4.12)")
        self.btn_outputs = QPushButton("Salidas…")
        self.btn_outputs.setToolTip("Lista de materiales (BOM), netlist con jerarquía, informe "
                                    "de práctica y netlist SPICE (§B.6)")
        self.btn_mason = QPushButton("Regla de Mason…")
        self.btn_mason.setToolTip("Los caminos directos, los lazos y T = Σ P_k·Δ_k / Δ del "
                                  "grafo de flujo de señal del circuito (CI-CT-15)")
        self.btn_ejercicios = QPushButton("Ejercicios…")
        self.btn_ejercicios.setToolTip("Generar, importar y corregir ejercicios de circuitos, "
                                       "con pistas graduadas (§15)")
        self.btn_resolver = QPushButton("Resolver / Teoría…")
        self.btn_resolver.setToolTip("Resuelve un ejercicio (netlist o enunciado + lo que se pide) con pasos y "
                                     "teoría, o explica un tema")
        self.btn_tutor = QPushButton("Explicar…")
        self.btn_tutor.setToolTip("La resolución paso a paso, en cinco niveles, con preguntas, modos "
                                  "didácticos y cuaderno (§16)")
        self.btn_smith = QPushButton("Carta de Smith…")
        self.btn_smith.setToolTip("La impedancia de carga sobre la carta de Smith, con la "
                                  "rejilla y el círculo de ROE (§17.5)")
        self.btn_conmutacion = QPushButton("Conmutación…")
        self.btn_conmutacion.setToolTip(
            "El apagado de un diodo por control de carga: el tiempo de "
            "almacenamiento y el de caída, con la solución paso a paso "
            "(§9.2.2)")
        self.btn_heterounion = QPushButton("Heterounión…")
        self.btn_heterounion.setToolTip(
            "Los saltos de banda y el potencial interno de una heterounión "
            "(regla de Anderson, §9.7)")
        self.btn_laser = QPushButton("Láser…")
        self.btn_laser.setToolTip(
            "Un láser de semiconductor: la cavidad de Fabry-Pérot, la "
            "condición de umbral, la eficiencia diferencial y la L-I (§9.7)")
        self.btn_fotodetector = QPushButton("Fotodetector…")
        self.btn_fotodetector.setToolTip(
            "Un fotodiodo PIN o APD: la responsividad, las corrientes de "
            "cortocircuito y abierto, el ruido y el NEP (§9.7)")
        self.btn_celula_solar = QPushButton("Célula solar…")
        self.btn_celula_solar.setToolTip(
            "La célula solar: la I-V, el punto de máxima potencia, el "
            "factor de forma y el rendimiento (§9.7)")
        self.btn_led = QPushButton("LED…")
        self.btn_led.setToolTip(
            "El LED: el color que da su gap, las eficiencias cuánticas, la "
            "potencia óptica y la resistencia limitadora (§9.7)")
        self.btn_trazador = QPushButton("Trazador de curvas…")
        self.btn_trazador.setToolTip(
            "El trazador de curvas: la I-V de un diodo y las familias Ic-Vce "
            "de un BJT e Id-Vds de un MOSFET, con límite de potencia (§8.10)")
        self.btn_conmutacion_bjt = QPushButton("Conmutación BJT…")
        self.btn_conmutacion_bjt.setToolTip(
            "El encendido y el apagado de un transistor bipolar: retardo, "
            "subida, almacenamiento y caída por control de carga (§9.4.1)")
        self.btn_realimentacion = QPushButton("Realimentación…")
        self.btn_realimentacion.setToolTip(
            "La realimentación negativa por bloques: la topología, T, Af "
            "frente a 1/β con su error, las impedancias y el ancho de banda "
            "(§10.7)")
        self.btn_estabilidad = QPushButton("Estabilidad…")
        self.btn_estabilidad.setToolTip(
            "La estabilidad del lazo: Routh de 1+T, rango y K crítica, "
            "márgenes de fase y ganancia, LGR y escalón con su sobreimpulso "
            "(§10.8)")
        self.btn_compensacion = QPushButton("Compensación…")
        self.btn_compensacion.setToolTip(
            "El diseño de la compensación: adelanto y retardo de fase, polo "
            "dominante por Cc (Miller), cero de realimentación Cf en un TIA, "
            "carga capacitiva con Riso y doble polo con cero (§10.8)")
        self.btn_filtros = QPushButton("Filtros…")
        self.btn_filtros.setToolTip(
            "Filtros activos paso bajo, paso alto, paso banda, rechazo de "
            "banda y paso todo: Butterworth, Chebyshev I y II, elíptico y "
            "Bessel; Sallen-Key, MFB, Tow-Thomas y KHN; Bode, retardo de "
            "grupo, series E, sensibilidades, GBW finita y comprobación por "
            "MNA del circuito (§10.11)")
        self.btn_osciladores = QPushButton("Osciladores…")
        self.btn_osciladores.setToolTip(
            "Osciladores y temporizadores: Wien, cuadratura, desfase RC, "
            "Colpitts, Hartley, cristal, Schmitt, triangular-cuadrada y 555 "
            "(§10.10)")
        self.btn_ci9 = QPushButton("Dispositivos y analógico…")
        self.btn_ci9.setToolTip(
            "Semiconductores y unión PN, cristal y bandas (§9.1–9.2); op-amp "
            "ideal y real (§10.4–10.5); ruido, conversores A/D y LDO "
            "(§10.12–10.15); efecto de carga, cascada y el generador sembrado "
            "(§10.1, §10.23)")
        self.btn_ruido = QPushButton("Ruido del circuito…")
        self.btn_ruido.setToolTip(
            "Análisis de ruido del circuito: cada resistencia y op-amp a la "
            "salida, integrado en la banda y sumado en potencia (§10.12)")
        self.btn_sparams = QPushButton("Parámetros S…")
        self.btn_sparams.setToolTip(
            "Los parámetros S del circuito entre dos puertas frente a la "
            "frecuencia: módulo, fase y polar, con su segundo camino (§17.5)")
        self.btn_etapa = QPushButton("Etapa…")
        self.btn_etapa.setToolTip("La respuesta en frecuencia de la etapa con "
                                  "transistores: ganancia, fase y parámetros "
                                  "incrementales (§9.7)")
        self.btn_punto_q = QPushButton("Punto Q…")
        self.btn_punto_q.setToolTip("El punto de trabajo de los transistores y sus "
                                   "parámetros incrementales (§9.3)")
        self.btn_hipotesis = QPushButton("Hipótesis…")
        self.btn_hipotesis.setToolTip("El estado supuesto de cada diodo, lo que lo "
                                      "confirma o refuta y el contraejemplo numérico "
                                      "(§4.6)")
        self.btn_iv = QPushButton("Curva I-V…")
        self.btn_iv.setToolTip("La caracteristica I-V del diodo con su recta de carga y "
                               "el punto de trabajo (§17.5)")
        self.btn_gum = QPushButton("Incertidumbre (GUM)…")
        self.btn_gum.setToolTip("El flujo de la GUM con pasos: modelo de medida, balance, "
                                "resultado, verificación por Monte Carlo y la calculadora de "
                                "tolerancias (§13.4.1 y §13.7)")
        self.btn_import_spice = QPushButton("Importar SPICE…")
        self.btn_import_spice.setToolTip("Traer un netlist SPICE como circuito nuevo del proyecto")
        self.btn_import_kicad = QPushButton("Importar KiCad…")
        self.btn_import_kicad.setToolTip("Traer un esquema de KiCad 6/7 (.kicad_sch, una hoja) como "
                                         "circuito nuevo del proyecto")
        self.btn_import_ltspice = QPushButton("Importar LTspice…")
        self.btn_import_ltspice.setToolTip("Traer un esquema de LTspice (.asc: R, C, L, diodos y "
                                           "fuentes de tensión) como circuito nuevo del proyecto")
        self.btn_import_falstad = QPushButton("Importar Falstad…")
        self.btn_import_falstad.setToolTip("Traer un circuito de Falstad/CircuitJS (formato de "
                                           "texto: R, C, L, diodos y fuentes continuas) como "
                                           "circuito nuevo del proyecto")
        self.btn_oracle = QPushButton("Punto de trabajo…")
        self.btn_oracle.setToolTip("Resolver el circuito en DC y contrastar el resultado con "
                                   "ngspice (implementación independiente)")
        self.btn_calc = QPushButton("Calcular…")
        self.btn_calc.setProperty("class", "primary")
        self.btn_sim = QPushButton("Estado de los motores")
        self.btn_tutorial = QPushButton("Tutorial")        # CI-16 G2 (§17.9)
        self.btn_tutorial.setToolTip("Recorrido guiado: crear un circuito, colocar piezas, simular "
                                     "y cambiar de vista")
        self.status = QLabel("Sin proyecto")
        self.status.setProperty("role", "crumb-current")
        self.pill = QLabel("EN ESPERA")
        apply_status_style(self.pill, UiState.IDLE)
        self.verif = QLabel("")           # CI-15 §18.1: verificación de huellas al abrir
        self.verif.setProperty("role", "crumb-current")
        self.verif.setAccessibleName("Verificación del proyecto")

        # Edit actions over the schematic selection: the «Circuito» panel header ------------
        self.btn_undo = QPushButton("Deshacer")
        self.btn_redo = QPushButton("Rehacer")
        self.btn_copy = QPushButton("Copiar")
        self.btn_cut = QPushButton("Cortar")
        self.btn_paste = QPushButton("Pegar")
        self.btn_paste_in = QPushButton("Pegar en sitio")
        self.btn_dup = QPushButton("Duplicar")
        for b, tip in ((self.btn_undo, "Deshacer el último cambio (Ctrl+Z)"),
                       (self.btn_redo, "Rehacer (Ctrl+Y)"),
                       (self.btn_copy, "Copiar la selección (Ctrl+C)"),
                       (self.btn_cut, "Cortar la selección (Ctrl+X)"),
                       (self.btn_paste, "Pegar con refs frescas, desplazado (Ctrl+V)"),
                       (self.btn_paste_in, "Pegar con refs frescas, en las mismas coordenadas "
                                           "(Ctrl+Mayús+V)"),
                       (self.btn_dup, "Duplicar la selección desplazada, en un paso (Ctrl+D)")):
            b.setProperty("class", "subtle")
            b.setToolTip(tip)
        self.btn_group = QPushButton("Agrupar")
        self.btn_ungroup = QPushButton("Desagrupar")
        self.btn_enter = QPushButton("Entrar")
        self.btn_exit = QPushButton("Salir")
        for b, tip in ((self.btn_group, "Crear un bloque (hoja reutilizable) desde la selección"),
                       (self.btn_ungroup, "Devolver el contenido del bloque seleccionado al circuito"),
                       (self.btn_enter, "Editar la hoja del bloque seleccionado"),
                       (self.btn_exit, "Volver al circuito de arriba")):
            b.setProperty("class", "subtle")
            b.setToolTip(tip)
        self.btn_share = QPushButton("Compartir")
        self.btn_pull = QPushButton("Traer")
        self.btn_library = QPushButton("Biblioteca…")
        self.btn_params = QPushButton("Parámetros…")
        self.btn_serie = QPushButton("Bloques de serie…")
        self.btn_piezas = QPushButton("Componentes…")
        self.btn_import_lib = QPushButton("Importar componentes…")
        self.btn_lib_fab = QPushButton("Importar .lib…")
        self.btn_nueva_pieza = QPushButton("Nuevo componente…")
        for b, tip in ((self.btn_share, "Publicar las hojas de este circuito en la biblioteca del proyecto"),
                       (self.btn_pull, "Traer a este circuito las hojas que ya tiene el proyecto"),
                       (self.btn_library, "Ver las hojas del circuito: renombrar o borrar las que no se usan"),
                       (self.btn_params, "Los .param del circuito (o de la hoja que editas): un valor "
                                         "puede ser {Rf/Ri}"),
                       (self.btn_serie, "Colocar una etapa EC, un par diferencial, un espejo de "
                                        "corriente o un Sallen-Key (modelos docentes)"),
                       (self.btn_piezas, "Colocar una pieza de la biblioteca (genéricos de aula y las "
                                         "del proyecto), con su procedencia y sus límites"),
                       (self.btn_import_lib, "Añadir a la biblioteca del proyecto las piezas de un "
                                             "JSON circuit-library/1"),
                       (self.btn_lib_fab, "Leer los .MODEL de un fichero .lib de fabricante (con "
                                          "su origen) a la biblioteca del proyecto"),
                       (self.btn_nueva_pieza, "Asistente: crear una pieza, verla en el banco de "
                                              "caracterización y guardarla")):
            b.setProperty("class", "subtle")
            b.setToolTip(tip)
        self.crumb = QLabel("")
        self.crumb.setProperty("role", "crumb-current")
        self.btn_snapshot = QPushButton("Guardar versión")
        self.btn_versions = QPushButton("Versiones…")
        self.btn_export_img = QPushButton("Exportar esquema…")
        for b, tip in ((self.btn_snapshot, "Guardar una copia del circuito para poder volver a ella"),
                       (self.btn_versions, "Ver las copias guardadas: comparar con la actual o restaurar"),
                       (self.btn_export_img, "Guardar el esquema como imagen PNG o SVG")):
            b.setProperty("class", "subtle")
            b.setToolTip(tip)
        self._build_header(root)
        from academic_core.ui.circuits_tutorial import TutorialPanel
        self.tutorial = TutorialPanel(self)
        root.addWidget(self.tutorial)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter, 1)

        # Context: projects and circuits ---------------------------------------------------
        explorer = QVBoxLayout()
        explorer.setSpacing(16)
        proj = Panel("Proyectos")
        self.btn_del_proj = QPushButton("Eliminar", self)
        for b, name, icon in ((self.btn_new_proj, "Nuevo proyecto", "plus"),
                              (self.btn_del_proj, "Eliminar", "trash-2")):
            proj.actions.addWidget(icon_for(b, name, icon))
        self.projects = HintList("Aún no hay proyectos. Usa Nuevo proyecto.")
        self.projects.setAccessibleName("Proyectos")
        proj.add(self.projects, 1)
        explorer.addWidget(proj, 1)
        ckt = Panel("Circuitos")
        self.circuits = HintList("Elige un proyecto para ver sus circuitos.")
        self.circuits.setAccessibleName("Circuitos")
        ckt.add(self.circuits, 1)
        explorer.addWidget(ckt, 1)
        explorer_w = QWidget()
        explorer_w.setLayout(explorer)
        explorer_w.setMinimumWidth(150)
        splitter.addWidget(explorer_w)

        # Visualization: components / netlist --------------------------------------------
        right_w = QWidget()
        right_layout = QHBoxLayout(right_w)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)
        view = Panel("Circuito", maximizable=True)
        self._fill_view_header(view)
        sections = QHBoxLayout()  # the five views (spec §8.3 asks for Tabs; see the registry)
        sections.setSpacing(4)
        self.view_group = QButtonGroup(self)
        self.btn_view_schematic = QPushButton("Esquema")
        self.btn_view_components = QPushButton("Componentes")
        self.btn_view_netlist = QPushButton("Netlist")
        self.btn_view_transform = QPushButton("Transformar")
        self.btn_view_transform.setToolTip("El circuito transformado según el modo, paso a paso")
        self.btn_view_control = QPushButton("Control")
        self.btn_view_control.setToolTip("El bloque de control (13.5): K, plano s, escalon, Bode y Nyquist")
        for i, b in enumerate((self.btn_view_schematic, self.btn_view_components,
                               self.btn_view_netlist, self.btn_view_transform,
                               self.btn_view_control)):
            b.setProperty("role", "section")
            b.setCheckable(True)
            self.view_group.addButton(b, i)
            sections.addWidget(b)
        sections.addStretch(1)
        view.body.addLayout(sections)
        self.btn_view_schematic.setChecked(True)  # the drawing is the main way to work on a circuit
        self.view_stack = QStackedWidget()
        self.schematic = SchematicPage({t: n for t, n in self.eng.component_types()})
        self._wire_schematic(self.schematic.canvas)
        self.transform = TransformPage()
        self.transform.modo_chosen.connect(self._transform_modo)
        self._transform_state: tuple | None = None  # (modo, params) of the last transform shown
        stored_style = schematic_style()
        if stored_style:  # remember IEC/ANSI between sessions (a view preference)
            self.schematic.canvas.set_style(stored_style)
            self.schematic.palette.sync_style(stored_style)
        self.schematic.style_chosen.connect(set_schematic_style)
        self.schematic.palette.arrange_chosen.connect(self._arrange)
        self.empty = EmptyState("Ningún circuito elegido")
        self.components_table = _table(COMPONENT_COLUMNS, "Componentes")
        self.detail = QTextEdit(readOnly=True)
        self.detail.setObjectName("Output")
        self.detail.setProperty("role", "mono")
        self.detail.setAccessibleName("Netlist")
        # CI-16 A6/A14: un QTextEdit de solo lectura solo se selecciona con el ratón; con el
        # cursor de teclado se recorre el netlist línea a línea (y lo sigue un lector de pantalla)
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                            | Qt.TextInteractionFlag.TextSelectableByKeyboard)
        self.control = ControlPage()
        self.control_page = self.control  # alias for callers that prefer the explicit name
        for w in (self.empty, self.schematic, self.components_table, self.detail,
                  self.transform, self.control):
            self.view_stack.addWidget(w)
        fit_to_current(self.view_stack)  # Transformar (1963) and Control (1233) hidden: no scroll
        view.add(self.view_stack, 1)
        right_layout.addWidget(view, 5)

        # Results: topology, calculations, backends ----------------------------------------
        results = Panel("Resultados")
        results.actions.addWidget(self.verif)
        results.actions.addWidget(self.status)
        self.facts = KeyValueList(navegable=True)
        results.add(self.facts)
        self.equiv = KeyValueList(navegable=True)  # Thevenin / Norton of the last port asked for
        self.equiv.hide()
        results.add(self.equiv)
        self.en_s = KeyValueList(navegable=True)  # la vista en s: V(s)/x(t) o H(s) del último análisis (§4.8)
        self.en_s.hide()
        results.add(self.en_s)
        self.last_calc = Metric("Último cálculo")
        self.last_calc.hide()
        results.add(self.last_calc)
        self.calc_table = _table(CALC_COLUMNS, "Cálculos")
        self.calc_table.setMinimumHeight(120)
        results.add(self.calc_table, 1)
        drc_title = QLabel("DRC en vivo")
        drc_title.setProperty("role", "key")
        results.add(drc_title)
        self.drc = HintList("Sin hallazgos del DRC: la red está limpia.")
        self.drc.setAccessibleName("DRC")
        self.drc.setMinimumHeight(90)
        results.add(self.drc, 1)
        self.backend_label = QLabel("Motores: sin comprobar")
        self.backend_label.setObjectName("CardStatus")
        self.backend_label.setWordWrap(True)
        results.add(self.backend_label)
        right_layout.addWidget(results, 2)
        splitter.addWidget(right_w)
        splitter.setStretchFactor(1, 1)

        self.btn_new_proj.clicked.connect(self._new_project)
        self.btn_del_proj.clicked.connect(self._del_project)
        self.projects.currentRowChanged.connect(lambda _i: self._select_project())
        self.btn_new_ckt.clicked.connect(self._new_circuit)
        self.btn_add_comp.clicked.connect(self._add_component)
        self.btn_equiv.clicked.connect(self._equivalent)
        self.btn_laplace.clicked.connect(self._laplace)
        self.btn_hs.clicked.connect(self._transferencia)
        self.btn_jw.clicked.connect(self._contraste_frecuencia)
        self.btn_barrido.clicked.connect(self._barrido_frecuencia)
        self.btn_outputs.clicked.connect(self._outputs)
        self.btn_gum.clicked.connect(self._incertidumbre_gum)
        self.btn_iv.clicked.connect(self._curva_i_v)
        self.btn_smith.clicked.connect(self._carta_smith)
        self.btn_ejercicios.clicked.connect(self._ejercicios)
        self.btn_tutor.clicked.connect(self._tutor)
        self.btn_resolver.clicked.connect(self._resolver)
        self.btn_mason.clicked.connect(self._mason)
        self.btn_hipotesis.clicked.connect(self._panel_hipotesis)
        self.btn_punto_q.clicked.connect(self._punto_de_trabajo)
        self.btn_etapa.clicked.connect(self._etapa)
        self.btn_sparams.clicked.connect(self._parametros_s)
        self.btn_conmutacion.clicked.connect(self._conmutacion)
        self.btn_conmutacion_bjt.clicked.connect(self._conmutacion_bjt)
        self.btn_trazador.clicked.connect(self._trazador)
        self.btn_realimentacion.clicked.connect(self._realimentacion)
        self.btn_estabilidad.clicked.connect(self._estabilidad)
        self.btn_compensacion.clicked.connect(self._compensacion)
        self.btn_filtros.clicked.connect(self._filtros)
        self.btn_osciladores.clicked.connect(self._osciladores)
        self.btn_ci9.clicked.connect(self._ci9)
        self.btn_ruido.clicked.connect(self._ruido_circuito)
        self.btn_heterounion.clicked.connect(self._heterounion)
        self.btn_led.clicked.connect(self._led)
        self.btn_fotodetector.clicked.connect(self._fotodetector)
        self.btn_celula_solar.clicked.connect(self._celula_solar)
        self.btn_laser.clicked.connect(self._laser)
        self.btn_import_spice.clicked.connect(self._importar_spice)
        self.btn_import_kicad.clicked.connect(self._importar_kicad)
        self.btn_import_ltspice.clicked.connect(self._importar_ltspice)
        self.btn_import_falstad.clicked.connect(self._importar_falstad)
        self.btn_oracle.clicked.connect(self._contrastar_ngspice)
        self.circuits.currentRowChanged.connect(lambda _i: self._select_circuit())
        self.btn_calc.clicked.connect(self._calculate)
        self.btn_sim.clicked.connect(self._backend_status)
        self.btn_tutorial.clicked.connect(lambda: self.tutorial.empieza())
        self.view_group.idClicked.connect(lambda _id: self._show_view())
        self.btn_undo.clicked.connect(self._undo)
        self.btn_redo.clicked.connect(self._redo)
        self.btn_copy.clicked.connect(self._copy_selection)
        self.btn_cut.clicked.connect(self._cut_selection)
        self.btn_paste.clicked.connect(self._paste_clipboard)
        self.btn_paste_in.clicked.connect(self._paste_in_place)
        self.btn_dup.clicked.connect(self._duplicate_selection)
        self.btn_group.clicked.connect(self._agrupa)
        self.btn_ungroup.clicked.connect(self._desagrupa)
        self.btn_enter.clicked.connect(self._enter_block)
        self.btn_exit.clicked.connect(self._exit_block)
        self.btn_share.clicked.connect(self._compartir)
        self.btn_pull.clicked.connect(self._traer)
        self.btn_library.clicked.connect(self._biblioteca)
        self.btn_params.clicked.connect(self._parametros)
        self.btn_serie.clicked.connect(self._bloque_serie)
        self.btn_piezas.clicked.connect(self._pieza_biblioteca)
        self.btn_import_lib.clicked.connect(self._importar_componentes)
        self.btn_lib_fab.clicked.connect(self._importar_lib_fabricante)
        self.btn_nueva_pieza.clicked.connect(self._nuevo_componente)
        self.btn_snapshot.clicked.connect(self._snapshot)
        self.btn_export_img.clicked.connect(self._exportar_esquema)
        self.btn_versions.clicked.connect(self._versions)
        # CI-15 §18.1: instantánea automática del circuito abierto (historial, no sustituye a
        # «Guardar versión»); cada edición ya se escribe en la base al momento.
        from PySide6.QtCore import QTimer
        self._reloj_auto = QTimer(self)
        self._reloj_auto.setInterval(AUTOGUARDADO_MS)
        self._reloj_auto.timeout.connect(self._autoguarda)
        self._reloj_auto.start()
        # Scoped to the schematic page: the netlist editor keeps its own Ctrl+A/C/V/X.
        self._edit_shortcuts: list[QShortcut] = []
        for seq, slot in (("Ctrl+Z", self._undo), ("Ctrl+Y", self._redo),
                          ("Ctrl+Shift+Z", self._redo), ("Ctrl+C", self._copy_selection),
                          ("Ctrl+X", self._cut_selection), ("Ctrl+V", self._paste_clipboard),
                          ("Ctrl+Shift+V", self._paste_in_place), ("Ctrl+D", self._duplicate_selection),
                          ("Ctrl+A", self._select_all), ("Ctrl+F", self._buscar_en_esquema),
                          ("F5", self._f5)):
            sc = QShortcut(QKeySequence(seq), self.schematic)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(slot)
            self._edit_shortcuts.append(sc)

    def _build_header(self, root: QVBoxLayout) -> None:
        """Page header of spec §8.3: one primary, five secondaries (three of them menus)."""
        moved = (self.btn_new_proj, self.btn_equiv, self.btn_laplace, self.btn_hs, self.btn_jw,
                 self.btn_barrido, self.btn_outputs, self.btn_gum, self.btn_oracle, self.btn_mason,
                 self.btn_hipotesis, self.btn_tutor, self.btn_resolver, self.btn_iv, self.btn_smith, self.btn_punto_q,
                 self.btn_etapa, self.btn_sparams, self.btn_conmutacion, self.btn_conmutacion_bjt,
                 self.btn_trazador, self.btn_heterounion, self.btn_realimentacion,
                 self.btn_estabilidad, self.btn_compensacion, self.btn_filtros,
                 self.btn_osciladores, self.btn_ci9, self.btn_ruido, self.btn_led,
                 self.btn_fotodetector, self.btn_celula_solar, self.btn_laser,
                 self.btn_import_spice, self.btn_import_kicad, self.btn_import_ltspice,
                 self.btn_import_falstad, self.btn_ejercicios, self.btn_sim, self.btn_tutorial,
                 self.btn_undo, self.btn_redo, self.btn_copy, self.btn_cut, self.btn_paste,
                 self.btn_paste_in, self.btn_dup, self.btn_group, self.btn_ungroup,
                 self.btn_enter, self.btn_exit, self.btn_pull, self.btn_share,
                 self.btn_library, self.btn_params, self.btn_serie, self.btn_piezas,
                 self.btn_import_lib, self.btn_lib_fab, self.btn_nueva_pieza,
                 self.btn_snapshot, self.btn_versions, self.btn_export_img)
        for b in moved:  # parked on the page, hidden: menus and icons click them
            b.setParent(self)
            b.hide()
        self.menu_analisis = menu_button("Análisis", (
            self.btn_equiv, self.btn_laplace, self.btn_hs, self.btn_jw, self.btn_barrido,
            self.btn_outputs, self.btn_gum, self.btn_oracle, self.btn_mason, self.btn_hipotesis,
            self.btn_tutor, self.btn_resolver))
        self.menu_dispositivos = menu_button("Dispositivos", (
            self.btn_iv, self.btn_smith, self.btn_punto_q, self.btn_etapa, self.btn_sparams,
            self.btn_conmutacion, self.btn_conmutacion_bjt, self.btn_trazador,
            self.btn_heterounion, self.btn_realimentacion, self.btn_estabilidad,
            self.btn_compensacion, self.btn_filtros, self.btn_osciladores, self.btn_ci9,
            self.btn_ruido, self.btn_led, self.btn_fotodetector, self.btn_celula_solar,
            self.btn_laser))
        self.menu_importar = menu_button("Importar", (
            self.btn_import_spice, self.btn_import_kicad, self.btn_import_ltspice,
            self.btn_import_falstad))
        self.page_header = hdr = PageHeader()
        hdr.set_primary(self.btn_calc)
        for b in (self.btn_new_ckt, self.btn_add_comp, self.menu_analisis,
                  self.menu_dispositivos, self.menu_importar):
            hdr.add_secondary(b)
        for b in (self.btn_ejercicios, self.btn_sim, self.btn_tutorial):
            hdr.add_overflow_button(b)
        hdr.set_status(self.pill)
        hdr.layout().setContentsMargins(12, 12, 12, 0)  # the page's spacing is the gap below
        root.addWidget(hdr)

    def _fill_view_header(self, view: Panel) -> None:
        """«Circuito» header: clipboard icons, then Editar, Biblioteca, Versiones, Archivo."""
        view.actions.addWidget(self.crumb)
        for b, name, icon in ((self.btn_undo, "Deshacer", "undo-2"),
                              (self.btn_redo, "Rehacer", "redo-2"),
                              (self.btn_copy, "Copiar", "copy"),
                              (self.btn_cut, "Cortar", "scissors"),
                              (self.btn_paste, "Pegar", "clipboard-paste")):
            view.actions.addWidget(icon_for(b, name, icon))
        self.menu_editar = menu_button("Editar", (
            self.btn_paste_in, self.btn_dup, self.btn_group, self.btn_ungroup, self.btn_enter,
            self.btn_exit, self.btn_pull, self.btn_share))
        self.menu_biblioteca = menu_button("Biblioteca", (
            self.btn_library, self.btn_params, self.btn_serie, self.btn_piezas,
            self.btn_import_lib, self.btn_lib_fab, self.btn_nueva_pieza))
        self.menu_versiones = menu_button("Versiones", (
            self.btn_snapshot, self.btn_versions, self.btn_export_img))
        for m in (self.menu_editar, self.menu_biblioteca, self.menu_versiones):
            m.setProperty("class", "subtle")
            view.actions.addWidget(m)
        from academic_core.ui.circuits_archivos import ArchivosMenu
        self.archivos = ArchivosMenu(self, view.actions)  # CI-15 §18: menú «Archivo»

    # -- state -----------------------------------------------------------------------------
    def _set_state(self, state: UiState, text: str) -> None:
        self.state = state
        self.pill.setText(text)
        apply_status_style(self.pill, state)

    def _sync_actions(self) -> None:
        self.btn_del_proj.setEnabled(bool(self.project))
        self.btn_new_ckt.setEnabled(bool(self.project))
        self.btn_add_comp.setEnabled(bool(self.project and self.circuit_name))
        self.btn_equiv.setEnabled(bool(self.project and self.circuit_name))
        self.btn_laplace.setEnabled(bool(self.project and self.circuit_name))
        self.btn_hs.setEnabled(bool(self.project and self.circuit_name))
        self.btn_outputs.setEnabled(bool(self.project and self.circuit_name))
        self.btn_import_spice.setEnabled(bool(self.project))
        self.btn_import_kicad.setEnabled(bool(self.project))
        self.btn_import_ltspice.setEnabled(bool(self.project))
        self.btn_import_falstad.setEnabled(bool(self.project))
        self.btn_oracle.setEnabled(bool(self.project and self.circuit_name))
        self.btn_snapshot.setEnabled(bool(self.project and self.circuit_name))
        self.btn_export_img.setEnabled(bool(self.project and self.circuit_name))
        self.btn_versions.setEnabled(bool(self.project and self.circuit_name))
        self.archivos.sincroniza()
        self.btn_share.setEnabled(bool(self.project and self.circuit_name))
        self.btn_pull.setEnabled(bool(self.project and self.circuit_name))
        self.btn_library.setEnabled(bool(self.project and self.circuit_name))
        self.btn_params.setEnabled(bool(self.project and self.circuit_name))
        self.btn_serie.setEnabled(bool(self.project and self.circuit_name))
        self.btn_piezas.setEnabled(bool(self.project and self.circuit_name))
        self.btn_import_lib.setEnabled(bool(self.project))
        self.btn_lib_fab.setEnabled(bool(self.project))
        self.btn_nueva_pieza.setEnabled(bool(self.project))
        for b, tip in ((self.btn_new_ckt, "Elige o crea primero un proyecto"),
                       (self.btn_add_comp, "Elige primero un circuito"),
                       (self.btn_equiv, "Elige un circuito primero"),
                       (self.btn_laplace, "Elige un circuito primero"),
                       (self.btn_hs, "Elige un circuito primero")):
            b.setToolTip("" if b.isEnabled() else tip)
        self._sync_edit_actions()
        self._aplica_bloqueos()

    def _sync_edit_actions(self) -> None:
        hist = self._hists.get(self._hist_key())
        on = bool(self.project and self.circuit_name)
        n_sel = len(self.schematic.canvas.selection.ids)
        self.btn_undo.setEnabled(on and hist is not None and hist.puede_deshacer)
        self.btn_redo.setEnabled(on and hist is not None and hist.puede_rehacer)
        self.btn_copy.setEnabled(on and n_sel > 0)
        self.btn_cut.setEnabled(on and n_sel > 0)
        self.btn_paste.setEnabled(on and bool(self._clipboard))
        self.btn_paste_in.setEnabled(on and bool(self._clipboard))
        self.btn_dup.setEnabled(on and n_sel > 0)
        for code, b in self.schematic.palette.arrange_buttons.items():
            need = 1 if (code.startswith("mirror") or code.startswith("snap")) else (
                2 if (code.startswith("align") or code.startswith("space")) else 3)
            b.setEnabled(on and n_sel >= need)
        circ = self._view_circuit() if on else None
        by_ref = {c.ref.upper(): c for c in circ.components} if circ else {}
        bloques = [by_ref[r] for r in self.schematic.canvas.selected_refs
                   if r in by_ref and by_ref[r].type.upper() == S.BLOCK]
        self.btn_group.setEnabled(on and n_sel >= 1)
        self.btn_ungroup.setEnabled(on and len(bloques) == 1)
        hoja = (bloques[0].parameters or {}).get("sheet") if len(bloques) == 1 else None
        self.btn_enter.setEnabled(on and len(bloques) == 1 and hoja in self._bloques)
        self.btn_exit.setEnabled(bool(self._ruta))
        self.crumb.setText(" / ".join(["arriba", *self._ruta]) if self._ruta else "")

    # -- projects ---------------------------------------------------------------------------
    def refresh_projects(self) -> None:
        self.projects.clear()
        self._pnames = []
        for p in self.eng.repo.list_projects():
            self._pnames.append(p.name)
            self.projects.addItem(QListWidgetItem(p.name))
        self._sync_actions()
        self._refresh_detail()

    def _new_project(self) -> None:
        v = prompt_form(self, "Project", [("name", "Nombre", "", "text")])
        if not v:
            return
        try:
            self.eng.create_project(v["name"])
        except Exception as e:
            show_ui_error(self, e, "Proyecto")
            return
        self.refresh_projects()

    def _del_project(self) -> None:
        i = self.projects.currentRow()
        if not (0 <= i < len(self._pnames)):
            return
        name = self._pnames[i]
        try:
            self.eng.repo.delete_project(name)
        except Exception as e:
            show_ui_error(self, e, "Eliminar proyecto")
            return
        self._hists = {k: v for k, v in self._hists.items() if k[0] != name}
        self.project = None
        self.circuit_name = None
        self.circuits.clear()
        self._cnames = []
        self.refresh_projects()

    def _select_project(self) -> None:
        i = self.projects.currentRow()
        self.project = self._pnames[i] if 0 <= i < len(self._pnames) else None
        self.circuit_name = None
        self._bloques = {}
        self._ruta = []
        self.circuits.clear()
        self._cnames = []
        if self.project:
            for name in self.eng.repo.circuits_of(self.project):
                self._cnames.append(name)
                self.circuits.addItem(QListWidgetItem(name))
        self._sync_actions()
        self._refresh_detail()
        self._verifica_al_abrir()

    def _verifica_al_abrir(self) -> None:
        """§18.1: abrir un proyecto verifica las huellas de sus resultados y adjuntos.

        Solo al **cambiar** de proyecto (no en cada recarga). El resultado va junto al estado;
        un fallo al verificar se dice (no se muestra «verificado» sin haberlo hecho).
        """
        if not self.project:
            self._abierto = None
            self.verif.setText("")
            return
        if self.project == getattr(self, "_abierto", None):
            return
        self._abierto = self.project
        try:
            r = self.eng.abre_proyecto(self.project)
            texto = r["texto"]
        except Exception:  # noqa: BLE001 — no se verificó: se dice, sin rutas ni trazas
            texto = "⚠ No se pudo verificar el proyecto en este momento."
        self.verificacion_apertura = texto
        self.verif.setText(texto)
        self.verif.setToolTip(texto)

    # -- circuits ------------------------------------------------------------------------------
    def _new_circuit(self) -> None:
        if not self.project:
            show_ui_error(self, ValueError("elige primero un proyecto"), "Circuito")
            return
        v = prompt_form(self, "Circuit", [("name", "Nombre", "", "text")])
        if not v:
            return
        try:
            self.eng.save_circuit(self.project, self.eng.new_circuit(v["name"]))
        except Exception as e:
            show_ui_error(self, e, "Circuito")
            return
        self._invalidate_history()
        self._select_project()
        if v["name"] in self._cnames:
            self.circuits.setCurrentRow(self._cnames.index(v["name"]))

    def _add_component(self) -> None:
        if not self.project or not self.circuit_name:
            show_ui_error(self, ValueError("elige un proyecto y un circuito"), "Componente")
            return
        # Step 1: which component. Step 2: only the fields that component needs.
        picked = prompt_form(self, "Component",
                             [("type", "Tipo", [(f"{t} · {name}", t) for t, name in self.eng.component_types()],
                               "combo")], context="Elige el tipo de componente.", primary="Siguiente")
        if not picked:
            return
        spec = self.eng.component_spec(picked["type"])
        circuit = self._view_circuit()
        fields = [("ref", "Referencia", self.eng.next_ref(circuit, spec.type), "text")]
        fields += [(f"pin:{pin}", f"{label} ({pin})", "", "text") for pin, label in spec.pins]
        if spec.value_label:
            fields.append(("value", spec.value_label, spec.value_default, "text"))
        for p in spec.params:
            if p.choices:
                fields.append((f"param:{p.key}", p.label, [(c, c) for c in p.choices], "combo"))
            else:
                fields.append((f"param:{p.key}", p.label, p.default, "text"))
        v = prompt_form(self, "Component", fields, context=spec.name, primary="Añadir")
        if not v:
            return
        pins = {pin: str(v[f"pin:{pin}"]).strip() for pin, _ in spec.pins}
        raw = {p.key: v[f"param:{p.key}"] for p in spec.params}
        self._history()  # create it *before* adding, so the form edit is undoable
        try:
            if not all(pins.values()):
                raise ValueError("escribe el nodo de cada terminal (0 es tierra)")
            params = self.eng.make_parameters(spec.type, raw)
            comp = self.eng.build_component(spec.type, v["ref"],
                                            v.get("value", ""), pins, params)
        except Exception as e:
            show_ui_error(self, e, "Componente")
            return
        base = S.freeze_layout(self._view_circuit())
        base.add(comp)
        nuevo = S.freeze_layout(base)
        self._save_view(nuevo)
        hist = self._hists.get(self._hist_key())
        if hist is not None:
            hist.registra(nuevo)
        self._refresh_detail()

    # -- schematic editing -------------------------------------------------------------------
    def _wire_schematic(self, canvas) -> None:
        canvas.place_requested.connect(self._sch_place)
        canvas.moved_many.connect(self._sch_move)
        canvas.connect_requested.connect(lambda a, b: self._edit(S.connect, a, b))
        canvas.reconnect_requested.connect(lambda a, b: self._edit(S.reconecta, a, b))
        canvas.ground_requested.connect(lambda ref, pin: self._edit(S.ground, ref, pin))
        canvas.detach_requested.connect(lambda ref, pin: self._edit(S.detach, ref, pin))
        canvas.rotate_requested.connect(lambda ref: self._edit(S.rotate, ref))
        canvas.delete_requested.connect(self._sch_delete)
        canvas.edit_requested.connect(self._sch_edit)
        canvas.rename_net_requested.connect(self._sch_rename)
        canvas.arrange_requested.connect(self._arrange)
        canvas.selection_changed.connect(lambda _refs: self._sync_edit_actions())
        canvas.palette_requested.connect(self._paleta_ordenes)

    # -- history and clipboard ---------------------------------------------------------------
    def _hist_key(self) -> tuple:
        return (self.project, self.circuit_name, tuple(self._ruta))

    def _view_circuit(self):
        """The circuit being looked at/edited: the entered sheet, or the top one."""
        if not (self.project and self.circuit_name):
            return None
        if self._ruta:
            hoja = self._bloques.get(self._ruta[-1])
            if hoja is not None:
                return hoja.circuito
            self._ruta = []            # the sheet vanished: go back to the top
        return self.eng.repo.load_circuit(self.project, self.circuit_name)

    def _save_view(self, nuevo) -> None:
        """Persist the circuit being edited where it belongs (a sheet, or the top)."""
        if self._ruta:
            nombre = self._ruta[-1]
            hoja = self._bloques[nombre]
            self._bloques[nombre] = B.SubSheet(hoja.name, hoja.pins, nuevo, hoja.notas)
            arriba = self.eng.repo.load_circuit(self.project, self.circuit_name)
            if arriba is not None:
                self.eng.repo.save_circuit(self.project, arriba,
                                           bloques=B.biblioteca_a_json(self._bloques))
        else:
            self.eng.repo.save_circuit(self.project, nuevo,
                                       bloques=B.biblioteca_a_json(self._bloques))

    def _history(self) -> E.Historial | None:
        """The view circuit's history, created lazily from what is stored."""
        if not (self.project and self.circuit_name):
            return None
        key = self._hist_key()
        hist = self._hists.get(key)
        if hist is None:
            actual = self._view_circuit()
            if actual is None:
                return None
            hist = E.Historial(S.freeze_layout(actual))
            self._hists[key] = hist
        return hist

    def _autoguarda(self) -> int | None:
        """CI-15: instantánea ``autoguardado`` del circuito abierto si ha cambiado."""
        if not (self.project and self.circuit_name):
            return None
        try:
            return self.eng.autoguarda(self.project, self.circuit_name,
                                       intervalo_s=AUTOGUARDADO_MS // 1000)
        except Exception:  # noqa: BLE001 — el autoguardado nunca debe romper la edición
            return None

    def _invalidate_history(self) -> None:
        self._hists.pop(self._hist_key(), None)

    def _current_circuit(self):
        """The circuit the editor works on, with layout frozen so positions are real."""
        hist = self._hists.get(self._hist_key())
        if hist is not None:
            return hist.actual
        actual = self._view_circuit()
        return S.freeze_layout(actual) if actual is not None else None

    def _edit(self, fn, *args) -> bool:
        """Apply one reversible operation through the history and save the result."""
        hist = self._history()
        if hist is None:
            return False
        try:
            new = hist.aplica(fn, *args)
            self._save_view(new)
        except Exception as e:
            show_ui_error(self, e, "Componente")
            self._refresh_detail(keep_view=True)
            return False
        self._selection_after(new)
        self._refresh_detail(keep_view=True)
        return True

    def _selection_after(self, new) -> None:
        """Keep only the refs that still exist in the canvas selection."""
        canvas = self.schematic.canvas
        vivas = {c.ref.upper() for c in new.components}
        keep = {r for r in canvas.selection.ids if r in vivas}
        if keep != set(canvas.selection.ids):
            canvas.selection = Selection(frozenset(keep))

    def _sch_delete(self, ref: str) -> None:
        """Delete one ref; the canvas emits one per selected component."""
        self._edit(S.delete, ref)

    def _undo(self) -> None:
        hist = self._history()
        if hist is not None and hist.deshacer():
            self._save_view(hist.actual)
            self._refresh_detail(keep_view=True)

    def _redo(self) -> None:
        hist = self._history()
        if hist is not None and hist.rehacer():
            self._save_view(hist.actual)
            self._refresh_detail(keep_view=True)

    def _selected(self) -> E.Seleccion:
        return E.Seleccion(frozenset(self.schematic.canvas.selection.ids))

    def _select_all(self) -> None:
        if self.project and self.circuit_name:
            self.schematic.canvas.select_all()

    def _copy_selection(self) -> None:
        hist = self._history()
        sel = self._selected()
        if hist is None or not sel.refs:
            return
        try:
            self._clipboard = E.copia(hist.actual, sel)
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(self._clipboard)
        except Exception as e:
            show_ui_error(self, e, "Copiar")
            return
        self._sync_edit_actions()

    def _cut_selection(self) -> None:
        self._copy_selection()
        if not self._clipboard:
            return
        hist = self._history()
        sel = self._selected()
        if hist is None or not sel.refs:
            return
        if self._edit(lambda c: E.suprime(c, sel)):
            self.schematic.canvas.clear_selection()

    def _clipboard_text(self) -> str:
        """What a paste would use: our own copy first, then the system clipboard."""
        from PySide6.QtWidgets import QApplication
        return self._clipboard or QApplication.clipboard().text()

    def _paste_clipboard(self) -> None:
        self._paste_text("Pegar", 8, 8)

    def _paste_in_place(self) -> None:
        """Paste with fresh refs but the original coordinates (another circuit's layout)."""
        self._paste_text("Pegar en sitio", 0, 0)

    def _paste_text(self, title: str, dx: int, dz: int) -> None:
        text = self._clipboard_text()
        if not text:
            return
        self._apply_paste(lambda c: E.pega(c, text, dx, dz), title)

    def _duplicate_selection(self) -> None:
        """Copy + paste the selection in one step (Ctrl+D); no clipboard round-trip."""
        sel = self._selected()
        if not sel.refs:
            return
        self._apply_paste(lambda c: E.duplica(c, sel), "Duplicar")

    def _apply_paste(self, fn, title: str) -> None:
        """One reversible paste-like step; the freshly added refs become the selection."""
        hist = self._history()
        if hist is None:
            return
        antes = {c.ref.upper() for c in hist.actual.components}
        try:
            nuevo = hist.aplica(fn)
        except Exception as e:
            show_ui_error(self, e, title)
            return
        self._save_view(nuevo)
        nuevas = {c.ref.upper() for c in nuevo.components} - antes
        self.schematic.canvas.selection = Selection(frozenset(nuevas))
        self._refresh_detail(keep_view=True)

    # -- blocks: group a selection, ungroup, enter/exit the sheet (§7.7) ---------------------
    def _block_selected(self):
        """The single selected component, if it is a block; else None."""
        refs = self.schematic.canvas.selected_refs
        if len(refs) != 1:
            return None
        circ = self._current_circuit()
        comp = next((c for c in circ.components if c.ref.upper() == refs[0]), None)
        return comp if comp is not None and comp.type.upper() == S.BLOCK else None

    def _agrupa(self) -> None:
        """Create a reusable block (a sheet) from the selection, leaving an `X` in its place."""
        refs = self.schematic.canvas.selected_refs
        if not refs:
            return
        v = prompt_form(self, "Bloque", [("name", "Nombre", "", "text")],
                        context="La selección se convierte en una hoja reutilizable.",
                        primary="Agrupar")
        if not v or not str(v["name"]).strip():
            return
        try:
            nuevo, hoja = B.agrupa(self._current_circuit(), set(refs), str(v["name"]).strip())
        except Exception as e:
            show_ui_error(self, e, "Agrupar")
            return
        self._invalidate_history()
        self._bloques[hoja.name] = hoja
        self._save_view(nuevo)
        self._refresh_detail()
        vivas = {c.ref.upper() for c in nuevo.components}
        nuevas = vivas - {r.upper() for r in refs}
        self.schematic.canvas.selection = Selection(frozenset(nuevas))
        self._sync_edit_actions()

    def _desagrupa(self) -> None:
        """Expand the selected block back into the circuit above it."""
        comp = self._block_selected()
        if comp is None:
            return
        hoja_nombre = (comp.parameters or {}).get("sheet")
        hoja = self._bloques.get(hoja_nombre)
        if hoja is None:
            show_ui_error(self, ValueError(
                f"no se conoce la hoja {hoja_nombre!r}"), "Desagrupar")
            return
        try:
            nuevo = B.desagrupa(self._current_circuit(), comp.ref, hoja)
        except Exception as e:
            show_ui_error(self, e, "Desagrupar")
            return
        self._invalidate_history()
        self._save_view(nuevo)
        self.schematic.canvas.clear_selection()
        self._refresh_detail()

    def _enter_block(self) -> None:
        """Open the sheet of the selected block for editing (a breadcrumb goes back)."""
        comp = self._block_selected()
        if comp is None:
            return
        nombre = (comp.parameters or {}).get("sheet")
        if nombre not in self._bloques:
            return
        self._ruta.append(nombre)
        self.schematic.canvas.clear_selection()
        self._refresh_detail()

    def _exit_block(self) -> None:
        if self._ruta:
            self._ruta.pop()
            self.schematic.canvas.clear_selection()
            self._refresh_detail()

    # -- versiones ligeras del circuito (§7.12) ---------------------------------------------
    def _snapshot(self) -> None:
        """Freeze the circuit as it stands now (netlist, notes and library)."""
        if not (self.project and self.circuit_name):
            return
        v = prompt_form(self, "Versión", [("label", "Etiqueta (opcional)", "", "text")],
                        context="Se guarda una copia del circuito tal como está ahora.",
                        primary="Guardar versión")
        if v is None:
            return
        try:
            n = self.eng.snapshot_circuit(self.project, self.circuit_name,
                                          str(v["label"]).strip())
        except Exception as e:
            show_ui_error(self, e, "Guardar versión")
            return
        information(self, "Versión guardada",
                    f"Guardada la versión v{n} de «{self.circuit_name}».")

    def _versions(self) -> None:
        """List the stored versions; compare one with the present or make it current again."""
        if not (self.project and self.circuit_name):
            return
        project, nombre = self.project, self.circuit_name
        try:
            rows = self.eng.list_versions(project, nombre)
        except Exception as e:
            show_ui_error(self, e, "Versiones")
            return
        if not rows:
            information(self, "Versiones",
                        "Todavía no hay versiones guardadas de este circuito.")
            return

        def comparar(version: int) -> tuple[str, ...]:
            try:
                return self.eng.compare_version(project, nombre, version)
            except Exception as e:  # el diálogo nunca debe romper por una comparación
                return (f"no se pudo comparar: {e}",)

        def comparar_dos(a: int, b: int) -> tuple[str, ...]:
            try:
                return self.eng.compare_versions(project, nombre, a, b)
            except Exception as e:
                return (f"no se pudo comparar: {e}",)

        dlg = VersionsDialog(self, rows, comparar=comparar, comparar_dos=comparar_dos)
        dlg.exec()
        if dlg.action != "restore" or dlg.selected_version is None:
            return
        try:
            self.eng.restore_version(project, nombre, dlg.selected_version)
        except Exception as e:
            show_ui_error(self, e, "Restaurar versión")
            return
        self._invalidate_history()
        self._ruta = []
        self._bloques = self.eng.load_bloques(project, nombre)
        self.schematic.canvas.clear_selection()
        self._refresh_detail()
        information(self, "Versión restaurada",
                    f"El circuito «{nombre}» vuelve a la versión v{dlg.selected_version}.")

    # -- biblioteca de bloques del proyecto (§7.7) -----------------------------------------
    def _compartir(self) -> None:
        """Publica las hojas de este circuito en la biblioteca del proyecto."""
        if not (self.project and self.circuit_name):
            return
        try:
            nuevas = self.eng.compartir_bloques(self.project, self.circuit_name)
        except Exception as e:
            show_ui_error(self, e, "Biblioteca del proyecto")
            return
        information(self, "Biblioteca del proyecto",
                    (f"Hojas publicadas: {', '.join(nuevas)}." if nuevas
                     else "El proyecto ya tenía esas hojas (se han actualizado)."))

    def _traer(self) -> None:
        """Trae a este circuito las hojas que ya tiene el proyecto."""
        if not (self.project and self.circuit_name):
            return
        try:
            nuevas = self.eng.usar_bloques(self.project, self.circuit_name)
        except Exception as e:
            show_ui_error(self, e, "Biblioteca del proyecto")
            return
        if not nuevas:
            information(self, "Biblioteca del proyecto",
                        "No hay hojas nuevas que traer.")
            return
        self._bloques = self.eng.load_bloques(self.project, self.circuit_name)
        information(self, "Biblioteca del proyecto",
                    f"Hojas traídas: {', '.join(nuevas)}.")

    # -- catálogo de hojas del circuito (§7.7) ---------------------------------------------
    def _parametros(self) -> None:
        """Los `.param` de lo que se edita (el circuito, o la hoja si se ha entrado)."""
        from academic_core.domain.circuits.circuits import parametros as P
        actual = self._current_circuit()
        if actual is None:
            return
        v = prompt_form(self, "Component",
                        [("params", "Parámetros (nombre=valor)", P.a_linea(actual.parametros), "text")],
                        context="Como una línea .param de SPICE: Ri=4k7 Rf={10*Ri}. En el valor de una "
                                "pieza, escribe {Rf/Ri}. Dentro de una hoja son los valores por defecto "
                                "que cada bloque puede cambiar.",
                        primary="Aplicar")
        if v is None:
            return
        try:
            nuevos = P.desde_linea(v["params"])
        except Exception as e:
            show_ui_error(self, e, "Parámetros")
            return
        self._edit(P.reemplaza_parametros, nuevos)

    def _bloque_serie(self) -> None:
        """Coloca un bloque de serie (§7.2): su hoja entra en la biblioteca del circuito."""
        from academic_core.domain.circuits.circuits import bloques_serie as BS
        actual = self._current_circuit()
        if actual is None:
            return
        filas = BS.catalogo_serie()
        v = prompt_form(self, "Component",
                        [("nombre", "Bloque", [(f["titulo"], f["nombre"]) for f in filas], "combo")],
                        context="Se coloca como bloque y su hoja entra en la biblioteca del circuito; "
                                "doble clic en él para cambiar sus parámetros. " + BS.PROCEDENCIA + ".",
                        primary="Colocar")
        if not v:
            return
        antes = dict(self._bloques)
        try:
            lib, nombre = BS.anade_a_biblioteca(self._bloques, v["nombre"])
        except Exception as e:
            show_ui_error(self, e, "Bloques de serie")
            return
        self._bloques = lib
        xs = [int(c.metadata["x"]) for c in actual.components
              if isinstance((c.metadata or {}).get("x"), int)]
        if not self._edit(S.place_block, lib[nombre], (max(xs) + 12) if xs else 0, 0):
            self._bloques = antes

    def _pieza_biblioteca(self) -> None:
        """Coloca una pieza de la biblioteca de componentes (§7.3) y dice su procedencia."""
        from academic_core.domain.circuits.circuits.biblioteca_componentes import avisos_de
        actual = self._current_circuit()
        if actual is None:
            return
        try:
            piezas = self.eng.piezas_disponibles(self.project)
        except Exception as e:
            show_ui_error(self, e, "Componentes")
            return
        v = prompt_form(self, "Component",
                        [("id", "Pieza", [(f"{p.category} · {p.name} ({p.provenance})", p.id)
                                          for p in piezas], "combo")],
                        context="Las de serie son genéricos de aula (no físicos). El laboratorio no "
                                "trae piezas comerciales: no inventa datos de hoja de datos (§7.3).",
                        primary="Colocar")
        if not v:
            return
        item = next(p for p in piezas if p.id == v["id"])
        xs = [int(c.metadata["x"]) for c in actual.components
              if isinstance((c.metadata or {}).get("x"), int)]
        if self._edit(S.place_item, item, (max(xs) + 8) if xs else 0, 0):
            avisos = avisos_de(item)
            if avisos:
                # §7.3: aviso visible de procedencia (no físico, aproximado, de usuario)
                self.status.setText(" · ".join(avisos))

    def _importar_componentes(self) -> None:
        """Pega un JSON `circuit-library/1`: se valida entero antes de guardarlo."""
        if not self.project:
            return
        v = prompt_form(self, "Component", [("json", "JSON circuit-library/1", "", "text")],
                        context="Las piezas de «hoja de datos» necesitan su referencia; un fallo "
                                "rechaza la importación entera.", primary="Importar")
        if not v or not v["json"].strip():
            return
        # CI-16 E10: leer y validar el JSON en otro hilo; guardar en el de la interfaz
        nueva = self._calcula_panel("Importar componentes", self.eng.analiza_componentes,
                                    v["json"])
        if nueva is _FALLO:
            return
        try:
            ids = self.eng.guarda_componentes(self.project, nueva)
        except Exception as e:
            show_ui_error(self, e, "Importar componentes")
            return
        information(self, "Importar componentes",
                    f"Añadidas: {', '.join(ids)}" if ids else "No había piezas nuevas.")

    def _importar_lib_fabricante(self, path: str = "", origen: str = "") -> list:
        """Un `.lib` de fabricante: se pide el fichero y su origen; se dice qué no entra."""
        if not self.project:
            return []
        if not path:
            from PySide6.QtWidgets import QFileDialog
            path, _ = QFileDialog.getOpenFileName(self, "Fichero de modelos del fabricante", "",
                                                  "Modelos SPICE (*.lib *.mod *.txt *.cir)")
            if not path:
                return []
        if not origen:
            v = prompt_form(self, "Component", [("origen", "Origen (fabricante, página, fecha)",
                                                 "", "text")],
                            context="§7.3: un modelo de fabricante se guarda con su fuente y la huella "
                                    "SHA-256 del fichero.", primary="Importar")
            if not v or not v["origen"].strip():
                return []
            origen = v["origen"]
        from pathlib import Path
        try:
            datos = lee_fichero_acotado(path)    # UTF-16 / Latin-1: lo decide `decodifica`
        except Exception as e:
            show_ui_error(self, e, "Importar .lib")
            return []
        from academic_core.domain.circuits.circuits.importa_lib import importa_lib
        # CI-16 E10: la traducción en otro hilo; la escritura, aquí y de una vez
        analisis = self._calcula_panel("Importar .lib", importa_lib, datos, Path(path).name, origen)
        if analisis is _FALLO:
            return []
        lib, informe = analisis
        try:
            ids = self.eng.importar_componentes(self.project, lib.to_json()) if lib.items else []
        except Exception as e:
            show_ui_error(self, e, "Importar .lib")
            return []
        lineas = [f"Añadidas: {', '.join(ids)}" if ids else "No había modelos nuevos que convertir."]
        lineas += [f"No convertido: {n} — {m}" for n, m in informe.ignoradas[:20]]
        lineas += informe.avisos[:10]
        information(self, "Importar .lib", "\n".join(lineas))
        return ids

    def _nuevo_componente(self) -> list:
        """Asistente (§7.3): tipo → datos → banco de caracterización → guardar."""
        from academic_core.domain.circuits.circuits import asistente_componente as A
        from academic_core.domain.circuits.circuits.biblioteca_componentes import CATEGORIAS
        from academic_core.ui.dialogs import confirm
        if not self.project:
            return []
        paso1 = prompt_form(self, "Component", [("tipo", "Tipo", [(t, t) for t in A.TIPOS], "combo")],
                            context="Paso 1 de 3: el tipo decide qué parámetros pide el motor.",
                            primary="Siguiente")
        if not paso1:
            return []
        p = A.plantilla(paso1["tipo"])
        campos = [("nombre", "Nombre", "", "text"),
                  ("categoria", "Categoría", [(c, c) for c in
                                              [p["category"], *[x for x in CATEGORIAS if x != p["category"]]]],
                   "combo"),
                  ("procedencia", "Procedencia", [(x, x) for x in A.PROCEDENCIAS_ASISTENTE], "combo"),
                  ("referencia", "Hoja de datos (obligatoria si la procedencia es «hoja de datos»)", "",
                   "text")]
        if p["value_default"]:
            campos.append(("valor", "Valor", p["value_default"], "text"))
        for k, v in p["params_default"].items():
            if k == "polarity":
                campos.append((f"p:{k}", "Polaridad", [(x, x) for x in p["polaridades"]], "combo"))
            else:
                campos.append((f"p:{k}", k, v, "text"))
        campos += [(f"l:{k}", f"{k} (opcional)", "", "text") for k in ("Vmax", "Imax", "Pmax")]
        campos.append(("notas", "Notas", "", "text"))
        paso2 = prompt_form(self, "Component", campos, primary="Ver en el banco",
                            context="Paso 2 de 3: los valores de partida son los de la pieza de aula.")
        if not paso2:
            return []
        try:
            item = A.crea_item(
                p["kind"], paso2["nombre"], categoria=paso2["categoria"],
                procedencia=paso2["procedencia"], referencia=paso2["referencia"],
                valor=paso2.get("valor", ""),
                parametros={k[2:]: v for k, v in paso2.items() if k.startswith("p:")},
                limites={k[2:]: v for k, v in paso2.items() if k.startswith("l:")},
                notas=paso2["notas"])
            banco = calcula(self, "Banco de caracterización", self.eng.banco_componente, item)
        except Exception as e:
            show_ui_error(self, e, "Nuevo componente")
            return []
        if not confirm(self, banco.tabla(), title="Banco de caracterización", confirm_text="Guardar",
                       context=f"Paso 3 de 3: {item.name} · {banco.estado}"):
            return []
        try:
            ids = self.eng.guardar_componente(self.project, item)
        except Exception as e:
            show_ui_error(self, e, "Nuevo componente")
            return []
        self.status.setText(f"{item.name} guardada en la biblioteca del proyecto ({banco.estado})")
        return ids

    def _biblioteca(self) -> None:
        """El catálogo de hojas: renombrar o borrar sin salir a agrupar/desagrupar."""
        if not (self.project and self.circuit_name):
            return
        try:
            filas = self.eng.catalogo_bloques(self.project, self.circuit_name)
        except Exception as e:
            show_ui_error(self, e, "Biblioteca de hojas")
            return
        if not filas:
            information(self, "Biblioteca de hojas",
                        "Este circuito todavía no tiene hojas. Agrupa una selección para crear una.")
            return
        dlg = BibliotecaDialog(self, filas)
        dlg.exec()
        if dlg.action == "rename" and dlg.selected_name:
            try:
                self.eng.renombrar_hoja(self.project, self.circuit_name,
                                        dlg.selected_name, dlg.nuevo_nombre)
            except Exception as e:
                show_ui_error(self, e, "Renombrar hoja")
                return
            self._tras_biblioteca(dlg.selected_name, dlg.nuevo_nombre)
        elif dlg.action == "delete" and dlg.selected_name:
            try:
                self.eng.borrar_hoja(self.project, self.circuit_name, dlg.selected_name)
            except Exception as e:
                show_ui_error(self, e, "Borrar hoja")
                return
            self._tras_biblioteca(dlg.selected_name, None)

    def _tras_biblioteca(self, viejo: str, nuevo: str | None) -> None:
        """Tras tocar la biblioteca: recarga, arregla la ruta y redibuja."""
        self._invalidate_history()
        self._bloques = self.eng.load_bloques(self.project, self.circuit_name)
        self._ruta = [nuevo if (nuevo is not None and n == viejo) else n
                      for n in self._ruta]
        if self._ruta and self._ruta[-1] not in self._bloques:
            self._ruta = []
        self.schematic.canvas.clear_selection()
        self._refresh_detail()

    # -- salidas e informes (§7.9) ---------------------------------------------------------
    def _outputs(self) -> None:
        """BOM, netlist con jerarquía e informe de práctica del circuito elegido."""
        if not (self.project and self.circuit_name):
            return
        project, nombre = self.project, self.circuit_name
        try:
            textos = {
                "bom": self.eng.bom_csv(project, nombre),
                "netlist": self.eng.netlist_jerarquico(project, nombre),
                "informe": self.eng.informe_practica(project, nombre, "md"),
                "spice": self.eng.spice_netlist(project, nombre),
                "arbol": self.eng.arbol_texto(project, nombre),
                "circuitikz": self.eng.circuitikz_texto(
                    project, nombre, self.schematic.canvas.style_id()),
            }
        except Exception as e:
            show_ui_error(self, e, "Salidas")
            return
        dlg = OutputsDialog(self, textos, exportar=self._exportar_salida)
        dlg.exec()

    def _calcula_panel(self, titulo: str, fn, *args, **kwargs):
        """CI-16 E10: el cálculo de un diálogo de calculadora, fuera del hilo de la interfaz.

        Corre `fn` con `calcula` (hilo aparte, plazo de 60 s, «Cancelar») **antes** de abrir el
        diálogo, que solo pinta la vista ya hecha. Si falla, se detiene o se cancela, lo dice con
        `show_ui_error` y devuelve `_FALLO`: el diálogo no se abre y nada escapa del slot.
        """
        try:
            return calcula(self, titulo, fn, *args, **kwargs)
        except Exception as e:  # noqa: BLE001 — §19.2: nunca una excepción cruda
            show_ui_error(self, e, titulo)
            return _FALLO

    def _conmutacion(self) -> None:
        """El apagado de un diodo por control de carga (§9.2.2)."""
        from academic_core.ui.conmutacion import ConmutacionPanel
        from academic_core.ui.dialogs import DialogFrame, prompt_form

        datos = prompt_form(
            self, "Conmutación por control de carga",
            [("i_f", "Corriente de conducción", "1 mA", "text"),
             ("i_r", "Corriente inversa", "1 mA", "text"),
             ("tau_f", "Tiempo de vida de los minoritarios", "20 ns", "text"),
             ("r", "Resistencia de la fuente", "50 ohm", "text"),
             ("c_j", "Capacidad de la unión", "10 pF", "text")],
            context="El tiempo de almacenamiento y el de caída del diodo, con "
                    "la solución analítica paso a paso (§9.2.2).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Conmutación por control de carga",
                    context="Los dos tiempos del apagado del diodo y la "
                            "solución de la ecuación de control de carga "
                            "(§9.2.2).",
                    primary="Cerrar", secondary=None, min_width=760)
                self.panel = ConmutacionPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        valores = tuple(str(datos[clave]) for clave in
                        ("i_f", "i_r", "tau_f", "r", "c_j"))
        vista = self._calcula_panel("Conmutación por control de carga", self.eng.conmutacion, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _heterounion(self) -> None:
        """Los saltos de banda y el potencial interno de una heterounión."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.optoelectronica import HeterounionPanel

        datos = prompt_form(
            self, "Heterounión",
            [("eg1", "Gap del material 1 (eV)", "1.798", "text"),
             ("chi1", "Afinidad del material 1 (eV)", "3.74", "text"),
             ("eg2", "Gap del material 2 (eV)", "1.424", "text"),
             ("chi2", "Afinidad del material 2 (eV)", "4.07", "text"),
             ("delta1", "EF − Ev1 del lado 1 (eV)", "0.2", "text"),
             ("delta2", "Ec2 − EF del lado 2 (eV)", "0.2", "text")],
            context="Los saltos de banda por la regla de Anderson y el "
                    "potencial interno, con la comprobación ΔEc + ΔEv = ΔEg "
                    "(§9.7).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Heterounión",
                    context="Los saltos de banda, la comprobación de rango y "
                            "el potencial interno de la unión (§9.7).",
                    primary="Cerrar", secondary=None, min_width=760)
                self.panel = HeterounionPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        claves = ("eg1", "chi1", "eg2", "chi2", "delta1", "delta2")
        valores = tuple(str(datos[clave]) for clave in claves)
        vista = self._calcula_panel("Heterounión", self.eng.heterounion, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _led(self) -> None:
        """El LED: el color, las eficiencias, la potencia y la resistencia."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.optoelectronica import LedPanel

        datos = prompt_form(
            self, "LED",
            [("eg_ev", "Gap (eV)", "1.424", "text"),
             ("tau_r", "Tiempo de vida radiativo", "10 ns", "text"),
             ("tau_nr", "Tiempo de vida no radiativo", "100 ns", "text"),
             ("extraccion", "Extracción óptica (0 a 1)", "0.25", "text"),
             ("i_f", "Corriente del LED", "20 mA", "text"),
             ("v_f", "Tensión del LED", "2 V", "text"),
             ("vs", "Tensión de la fuente", "5 V", "text")],
            context="El color que da el gap, las eficiencias cuánticas, la "
                    "potencia óptica y la resistencia limitadora (§9.7).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "LED",
                    context="El color, las eficiencias, la potencia óptica y "
                            "la resistencia limitadora (§9.7).",
                    primary="Cerrar", secondary=None, min_width=760)
                self.panel = LedPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        claves = ("eg_ev", "tau_r", "tau_nr", "extraccion", "i_f", "v_f", "vs")
        valores = tuple(str(datos[clave]) for clave in claves)
        vista = self._calcula_panel("LED", self.eng.led, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _laser(self) -> None:
        """Un láser: la cavidad, el umbral, la eficiencia y la L-I."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.optoelectronica import LaserPanel

        datos = prompt_form(
            self, "Láser",
            [("n", "Índice de grupo", "3.5", "text"),
             ("L_um", "Longitud de la cavidad", "300 um", "text"),
             ("m", "Orden del modo", "2100", "text"),
             ("r1", "Reflectividad del espejo 1", "0.32", "text"),
             ("r2", "Reflectividad del espejo 2", "0.32", "text"),
             ("alpha_i", "Pérdidas internas (cm⁻¹)", "10", "text"),
             ("gamma", "Factor de confinamiento", "0.3", "text"),
             ("a", "Ganancia diferencial (cm²)", "2.5e-16", "text"),
             ("n_tr", "Densidad de transparencia (cm⁻³)", "1e18", "text"),
             ("tau", "Tiempo de vida", "2 ns", "text"),
             ("eta_i", "Eficiencia de inyección", "0.8", "text"),
             ("w", "Anchura del guía", "2 um", "text"),
             ("d", "Espesor del activo", "0.2 um", "text"),
             ("i", "Corriente de trabajo", "100 mA", "text")],
            context="La cavidad de Fabry-Pérot, la condición de umbral "
                    "(ganancia = pérdidas), la eficiencia diferencial y la "
                    "potencia de salida del láser (§9.7).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Láser",
                    context="El modo de la cavidad, el umbral, la eficiencia "
                            "y la L-I del láser (§9.7).",
                    primary="Cerrar", secondary=None, min_width=780)
                self.panel = LaserPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        claves = ("n", "L_um", "m", "r1", "r2", "alpha_i", "gamma", "a", "n_tr",
                  "tau", "eta_i", "w", "d", "i")
        valores = tuple(str(datos[clave]) for clave in claves)
        vista = self._calcula_panel("Láser", self.eng.laser, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _realimentacion(self) -> None:
        """El lazo de realimentación: Af, el error, las impedancias y el BW."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.realimentacion import RealimentacionPanel

        mezclas = [("serie (tensión en la entrada)", "serie"),
                   ("paralelo (corriente en la entrada)", "paralelo")]
        muestreos = [("tensión (en paralelo con la carga)", "tension"),
                     ("corriente (en serie con la carga)", "corriente")]
        datos = prompt_form(
            self, "Realimentación",
            [("a", "Ganancia del amplificador básico A", "1e5", "text"),
             ("beta", "Realimentación β", "0.01", "text"),
             ("mezcla", "Mezcla en la entrada", mezclas, "combo"),
             ("muestreo", "Muestreo en la salida", muestreos, "combo"),
             ("ri", "Impedancia de entrada (Ω, vacío = no)", "10000", "text"),
             ("ro", "Impedancia de salida (Ω, vacío = no)", "1000", "text"),
             ("bw", "Ancho de banda (Hz, vacío = no)", "10000", "text")],
            context="La realimentación negativa por bloques: T = Aβ, "
                    "Af = A/(1+T) frente a 1/β, la desensibilización, las "
                    "impedancias con (1+T) y el ancho de banda (§10.7).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Realimentación",
                    context="El lazo en su forma de bloques: la topología, "
                            "las ganancias, el error y las impedancias (§10.7).",
                    primary="Cerrar", secondary=None, min_width=780)
                self.panel = RealimentacionPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        claves = ("a", "beta", "mezcla", "muestreo", "ri", "ro", "bw")
        valores = tuple(str(datos[clave]) for clave in claves)
        vista = self._calcula_panel("Realimentación", self.eng.realimentacion, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _estabilidad(self) -> None:
        """La estabilidad del lazo: Routh, márgenes, LGR y escalón."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.estabilidad import EstabilidadPanel

        datos = prompt_form(
            self, "Estabilidad del lazo",
            [("k", "Ganancia de continua K", "1000", "text"),
             ("polos", "Polos (Hz, separados por comas)", "1 kHz, 1 MHz",
              "text"),
             ("ceros", "Ceros (Hz, separados por comas; vacío = no)", "",
              "text")],
            context="La estabilidad del lazo T(s) = K·Π(1+s/ωz)/Π(1+s/ωp): "
                    "Routh de 1+T, rango y K crítica, márgenes de fase y "
                    "ganancia, LGR y escalón con su sobreimpulso (§10.8).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Estabilidad del lazo",
                    context="El diagnóstico, Routh, los márgenes, el LGR y el "
                            "escalón del lazo realimentado (§10.8).",
                    primary="Cerrar", secondary=None, min_width=860)
                self.panel = EstabilidadPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        claves = ("k", "polos", "ceros")
        valores = tuple(str(datos[clave]) for clave in claves)
        vista = self._calcula_panel("Estabilidad del lazo", self.eng.estabilidad, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _compensacion(self) -> None:
        """La compensación del lazo: seis diseños del §10.8."""
        from academic_core.ui.compensacion import CompensacionPanel
        from academic_core.ui.dialogs import DialogFrame, prompt_form

        tipos = (
            ("Adelanto de fase (R1, R2, C)", "adelanto"),
            ("Retardo de fase (R1, R2, C)", "retardo"),
            ("Polo dominante por Cc (Miller)", "polo_dominante"),
            ("Cero de realimentación (TIA, Cf)", "cero_realimentacion"),
            ("Carga capacitiva y Riso", "carga_capacitiva"),
            ("Doble polo con cero", "doble_polo"),
        )
        elegido = prompt_form(
            self, "Compensación del lazo",
            [("tipo", "Tipo de compensación", list(tipos), "combo")],
            context="La compensación del §10.8: la red que corrige el lazo "
                    "realimentado. Elige la técnica y el formulario pide sus "
                    "magnitudes.",
            primary="Siguiente")
        if elegido is None:
            return
        tipo = elegido["tipo"]
        campos = {
            "adelanto": [
                ("phi_m", "Fase máxima φm (grados)", "45", "text"),
                ("f_m", "Frecuencia de φm (Hz)", "1 kHz", "text"),
                ("c", "Capacidad C de la red", "10 nF", "text")],
            "retardo": [
                ("beta", "Atenuación β (> 1)", "10", "text"),
                ("f_p", "Frecuencia del polo (Hz)", "100 Hz", "text"),
                ("c", "Capacidad C de la red", "1 uF", "text")],
            "polo_dominante": [
                ("gm1", "gm1 de la primera etapa", "0.1 mS", "text"),
                ("gm2", "gm2 de la segunda etapa", "1 mS", "text"),
                ("r1", "r1 de la primera etapa", "10 Mohm", "text"),
                ("r2", "r2 de la segunda etapa", "1 Mohm", "text"),
                ("cl", "Carga capacitiva CL", "10 pF", "text"),
                ("pm_obj", "Margen de fase objetivo (grados)", "60", "text"),
                ("cc", "Cc (vacío = diseñar)", "", "text")],
            "cero_realimentacion": [
                ("rf", "Resistencia de realimentación Rf", "1 Mohm", "text"),
                ("cin", "Capacidad de entrada Cin", "10 pF", "text"),
                ("gbw", "Ganancia-ancho de banda GBW", "10 MHz", "text"),
                ("pm_obj", "Margen de fase objetivo (grados)", "45", "text"),
                ("cf", "Cf (vacío = diseñar)", "", "text")],
            "carga_capacitiva": [
                ("gbw", "Ganancia-ancho de banda GBW", "10 MHz", "text"),
                ("ro", "Resistencia de salida Ro", "50 ohm", "text"),
                ("cl", "Carga capacitiva CL", "1 nF", "text"),
                ("riso", "Resistencia de aislamiento Riso", "0 ohm", "text"),
                ("pm_obj", "Margen de fase objetivo (grados)", "45", "text")],
            "doble_polo": [
                ("f_dp", "Frecuencia del doble polo", "1 MHz", "text"),
                ("k", "Ganancia de continua K (> 1)", "10", "text"),
                ("pm_obj", "Margen de fase objetivo (grados)", "45", "text"),
                ("fz", "Cero fz (vacío = diseñar)", "", "text")],
        }[tipo]
        datos = prompt_form(
            self, "Compensación del lazo", campos,
            context="El diseño se contrasta con el motor de márgenes: el MF "
                    "analítico y el de Bode tienen que coincidir.",
            primary="Diseñar")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Compensación del lazo",
                    context="La red compensada, sus componentes y el margen "
                            "de fase verificado (§10.8).",
                    primary="Cerrar", secondary=None, min_width=900)
                self.panel = CompensacionPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        vista = self._calcula_panel("Compensación del lazo", self.eng.compensacion, tipo, **dict(datos))
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _filtros(self) -> None:
        """Filtros activos del §10.11: cinco aproximaciones y cinco respuestas."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.filtros import FiltroPanel

        tipos = (
            ("Butterworth", "butterworth"),
            ("Chebyshev I", "chebyshev1"),
            ("Chebyshev II (inverso)", "chebyshev2"),
            ("Elíptico (Cauer)", "eliptico"),
            ("Bessel-Thomson (n explícito)", "bessel"),
        )
        respuestas = (
            ("Paso bajo", "paso_bajo"),
            ("Paso alto", "paso_alto"),
            ("Paso banda", "paso_banda"),
            ("Rechazo de banda", "rechazo_banda"),
            ("Paso todo (n explícito)", "paso_todo"),
        )
        elegido = prompt_form(
            self, "Filtro activo",
            [("tipo", "Aproximación", list(tipos), "combo"),
             ("respuesta", "Respuesta", list(respuestas), "combo"),
             ("tecnologia", "Tecnología",
              [("RC activo (op-amps)", "rc"), ("OTA (gm-C)", "ota"),
               ("GIC (bobina simulada / FDNR)", "gic"),
               ("Condensadores conmutados", "sc")], "combo")],
            context="El §10.11: se piden las especificaciones de paso y "
                    "rechazo; el dominio calcula orden, polos y ceros, etapas, "
                    "Bode, retardo de grupo y la comprobación por MNA del "
                    "circuito.",
            primary="Siguiente")
        if elegido is None:
            return
        tipo = elegido["tipo"]
        respuesta = elegido["respuesta"]
        tecnologia = elegido.get("tecnologia", "rc")
        if respuesta == "paso_banda":
            bordes = [
                ("fs", "Borde inferior de rechazo fs1", "600 Hz", "text"),
                ("fp", "Borde inferior de paso fp1", "900 Hz", "text"),
                ("fp2", "Borde superior de paso fp2", "1100 Hz", "text"),
                ("fs2", "Borde superior de rechazo fs2", "1650 Hz", "text"),
            ]
        elif respuesta == "rechazo_banda":
            bordes = [
                ("fp", "Borde inferior de paso fp1", "600 Hz", "text"),
                ("fs", "Borde inferior de rechazo fs1", "900 Hz", "text"),
                ("fs2", "Borde superior de rechazo fs2", "1100 Hz", "text"),
                ("fp2", "Borde superior de paso fp2", "1650 Hz", "text"),
            ]
        elif respuesta == "paso_alto":
            bordes = [
                ("fp", "Frecuencia de paso fp", "2 kHz", "text"),
                ("fs", "Frecuencia de rechazo fs (< fp)", "1 kHz", "text"),
            ]
        elif respuesta == "paso_todo":
            bordes = [("fp", "Frecuencia de escala de los polos fp", "1 kHz",
                       "text")]
        else:
            bordes = [
                ("fp", "Frecuencia de paso fp", "1 kHz", "text"),
                ("fs", "Frecuencia de rechazo fs", "2 kHz", "text"),
            ]
        especificacion = [] if respuesta == "paso_todo" else [
            ("ap_db", "Rizado en la banda de paso Ap (dB)", "1", "text"),
            ("as_db", "Atenuación mínima en el rechazo As (dB)", "40", "text"),
        ]
        explicito = tipo == "bessel" or respuesta == "paso_todo"
        series_r = [("Ninguna", ""), ("E6", "E6"), ("E12", "E12"),
                    ("E24", "E24"), ("E48", "E48"), ("E96", "E96")]
        series_c = [("Ninguna", ""), ("E6", "E6"), ("E12", "E12"),
                    ("E24", "E24")]
        campos = [
            *especificacion,
            *bordes,
            ("n", "Orden del prototipo n (vacío = mínimo; Bessel y paso todo "
                  "lo exigen)", "4" if explicito else "", "text"),
            ("gbw", "GBW del op-amp (vacío = no comprobar; en SC limita el "
                    "asentamiento de cada fase)", "10 MHz", "text"),
            ("a0", "Ganancia en continua del op-amp A0", "100000", "text"),
            ("c", "Capacidad de referencia C", "10 nF", "text"),
            ("alta_q", "Topología para 10 < Q ≤ 50",
             [("MFB", "mfb"), ("KHN (biquad de estado)", "khn"),
              ("Tow-Thomas", "tow-thomas")], "combo"),
            ("serie_r", "Serie E de las resistencias", series_r, "combo"),
            ("serie_c", "Serie E de los condensadores", series_c, "combo"),
            ("tol_r", "Tolerancia de R (%)", "1", "text"),
            ("tol_c", "Tolerancia de C (%)", "5", "text"),
            ("serie_optima", "Serie E: mejor combinación de vecinos",
             [("No (el más próximo)", ""), ("Sí", "si")], "combo"),
            ("serie_global", "Serie E: búsqueda sobre el filtro entero",
             [("No (solo por sección)", ""), ("Sí (descenso coordenado)", "si")],
             "combo"),
            ("monte_carlo", "Monte Carlo: muestras (vacío = no)", "", "text"),
            ("distribucion", "Monte Carlo: distribución",
             [("Uniforme en ±tol", "uniforme"), ("Normal, tol = 3σ", "normal")],
             "combo"),
            ("lc", "Escalera LC pasiva como contraste",
             [("No", ""), ("Sí", "si")], "combo"),
            ("r0", "Escalera LC: resistencia de fuente R0", "1 kohm", "text"),
            ("f2", "Op-amp: segundo polo f2 (vacío = un polo)", "", "text"),
            ("sr", "Op-amp: slew rate (p. ej. 0.5 V/us; vacío = no)", "", "text"),
            ("vsat", "Op-amp: saturación de salida Vsat", "", "text"),
            ("vin_pico", "Amplitud de entrada Vp", "1 V", "text"),
            ("vos", "Op-amp: offset Vos", "", "text"),
            ("ib", "Op-amp: corriente de polarización Ib", "", "text"),
            ("en", "Op-amp: ruido en (V/√Hz)", "", "text"),
            ("in_noise", "Op-amp: ruido in (A/√Hz)", "", "text"),
            ("cmrr", "Op-amp: CMRR (cociente o p. ej. 80 dB)", "", "text"),
            ("ro", "Op-amp: resistencia de salida ro", "", "text"),
        ]
        if tecnologia == "ota":
            campos += [
                ("tol_g", "Tolerancia de gm (%)", "5", "text"),
                ("ota_ro", "OTA: resistencia de salida ro", "", "text"),
                ("ota_gbw", "OTA: GBW del transconductor", "", "text"),
                ("ota_sr", "OTA: slew rate (p. ej. 1 V/us)", "", "text"),
                ("ota_vsat", "OTA: tensión de saturación Vsat", "", "text"),
            ]
        if tecnologia == "sc":
            campos += [("fclk", "Frecuencia de reloj fclk", "100 kHz", "text"),
                       ("sc_modo", "Diseño SC",
                        [("Exacto en z (bilineal predistorsionada)", "bilineal"),
                         ("R = 1/(fclk·C) (muestra el efecto del reloj)",
                          "equivalente")], "combo"),
                       ("q_inj", "SC: carga inyectada por interruptor "
                        "(p. ej. 1 pC; vacío = ideal)", "", "text")]
        if respuesta == "rechazo_banda":
            campos.append(("optimiza_bordes", "Optimizar los bordes de paso "
                           "(como scipy buttord)", [("No", ""), ("Sí", "si")],
                           "combo"))
        if respuesta == "paso_todo":
            campos.append(("retardo", "Retardo objetivo en continua (vacío = "
                           "usar fp)", "", "text"))
        datos = prompt_form(
            self, "Filtro activo", campos,
            context="En paso banda y rechazo el orden de H(s) es 2n. Con GBW "
                    "se aplica la regla 20·f0·Q y se resuelve el circuito con "
                    "op-amps de un polo (A0, GBW). La serie E redondea los "
                    "componentes y vuelve a comprobar Ap y As.",
            primary="Diseñar")
        if datos is None:
            return
        valores = dict(datos)
        valores["respuesta"] = respuesta
        valores["tecnologia"] = tecnologia

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Filtro activo",
                    context="El filtro, sus etapas, el Bode muestreado, las "
                            "sensibilidades y la verificación frente al motor "
                            "de control y al MNA del circuito (§10.11).",
                    primary="Cerrar", secondary=None, min_width=980)
                self.panel = FiltroPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        vista = self._calcula_panel("Filtro activo", self.eng.filtro, tipo, **valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _osciladores(self) -> None:
        """Osciladores y temporizadores: diez diseños del §10.10."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.osciladores import OsciladorPanel

        tipos = (
            ("Puente de Wien", "wien"),
            ("Cuadratura (dos integradores)", "cuadratura"),
            ("Desfase RC (3 etapas)", "desfase_rc"),
            ("Colpitts", "colpitts"),
            ("Hartley", "hartley"),
            ("Cristal", "cristal"),
            ("Astable Schmitt", "schmitt"),
            ("Triangular-cuadrada", "triangular"),
            ("555 astable", "555_astable"),
            ("555 monoestable", "555_monostable"),
        )
        elegido = prompt_form(
            self, "Osciladores y temporizadores",
            [("tipo", "Tipo de oscilador", list(tipos), "combo")],
            context="El §10.10: la fórmula de frecuencia, la condición de "
                    "arranque y la forma de onda. Los osciladores con lazo "
                    "se contrastan con el motor de control.",
            primary="Siguiente")
        if elegido is None:
            return
        tipo = elegido["tipo"]
        campos = {
            "wien": [
                ("r", "R1 = R2", "10 kohm", "text"),
                ("c", "C1 = C2", "16 nF", "text"),
                ("rg", "Rg", "10 kohm", "text"),
                ("rf", "Rf (vacío = 2,1·Rg)", "", "text")],
            "cuadratura": [
                ("r", "R de los integradores", "10 kohm", "text"),
                ("c", "C de los integradores", "10 nF", "text"),
                ("av", "Ganancia de lazo Av", "1", "text")],
            "desfase_rc": [
                ("r", "R de cada etapa", "10 kohm", "text"),
                ("c", "C de cada etapa", "10 nF", "text"),
                ("av", "Ganancia del inversor Av", "29", "text")],
            "colpitts": [
                ("l", "Inductancia L", "10 uH", "text"),
                ("c1", "Capacidad C1", "1 nF", "text"),
                ("c2", "Capacidad C2", "1 nF", "text"),
                ("gm", "gm del transistor (vacío = no comprobar)",
                 "10 mS", "text"),
                ("r", "Resistencia de carga R", "1 kohm", "text")],
            "hartley": [
                ("l1", "Inductancia L1", "100 uH", "text"),
                ("l2", "Inductancia L2", "100 uH", "text"),
                ("c", "Capacidad C", "100 pF", "text"),
                ("m", "Inductancia mutua M", "0", "text"),
                ("gm", "gm del transistor (vacío = no comprobar)",
                 "10 mS", "text"),
                ("r", "Resistencia de carga R", "1 kohm", "text")],
            "cristal": [
                ("ls", "Inductancia serie Ls", "1 H", "text"),
                ("cs", "Capacidad serie Cs", "0.01 pF", "text"),
                ("c0", "Capacidad paralela C0", "5 pF", "text"),
                ("rs", "Resistencia serie Rs (vacío = sin Q)", "10 ohm",
                 "text"),
                ("cl", "Capacidad de carga CL (vacío = sin fL)", "",
                 "text")],
            "schmitt": [
                ("r", "Resistencia R", "10 kohm", "text"),
                ("c", "Capacidad C", "10 nF", "text"),
                ("r1", "Resistencia R1", "10 kohm", "text"),
                ("r2", "Resistencia R2", "20 kohm", "text"),
                ("vsat", "Saturación Vsat", "10 V", "text"),
                ("sr", "Slew-rate SR (vacío = no comprobar)", "1e6 V/s",
                 "text")],
            "triangular": [
                ("r", "Resistencia R", "10 kohm", "text"),
                ("c", "Capacidad C", "10 nF", "text"),
                ("r1", "Resistencia R1", "10 kohm", "text"),
                ("r2", "Resistencia R2", "20 kohm", "text"),
                ("vsat", "Saturación Vsat", "10 V", "text"),
                ("sr", "Slew-rate SR (vacío = no comprobar)", "1e6 V/s",
                 "text")],
            "555_astable": [
                ("ra", "Resistencia RA", "4.7 kohm", "text"),
                ("rb", "Resistencia RB", "10 kohm", "text"),
                ("c", "Capacidad C", "10 nF", "text"),
                ("vcc", "Alimentación Vcc (vacío = sin niveles)", "5 V",
                 "text")],
            "555_monostable": [
                ("r", "Resistencia R", "10 kohm", "text"),
                ("c", "Capacidad C", "10 uF", "text")],
        }[tipo]
        datos = prompt_form(
            self, "Osciladores y temporizadores", campos,
            context="La fórmula de frecuencia y la condición de arranque se "
                    "calculan en el dominio; el THD solo se aproxima para "
                    "las formas cuadrada y triangular.",
            primary="Diseñar")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista, verificacion):
                super().__init__(
                    parent, "Osciladores y temporizadores",
                    context="El oscilador, sus componentes, su condición de "
                            "arranque y la verificación (§10.10).",
                    primary="Cerrar", secondary=None, min_width=900)
                self.panel = OsciladorPanel()
                self.panel.fijar(vista)
                self.panel.fijar_verificacion(verificacion)
                self.body.addWidget(self.panel)

        valores = dict(datos)
        vistas = self._calcula_panel(
            "Osciladores y temporizadores",
            lambda: (self.eng.oscilador(tipo, **valores), self.eng.verifica_oscilador(tipo, **valores)))
        if vistas is not _FALLO:
            _Panel(self, *vistas).exec()

    def _ci9(self) -> None:
        """Los cálculos de CI-9 (olas 32–36): elegir, rellenar y ver."""
        from academic_core.application.ci9_lab import CALCULOS
        from academic_core.ui.ci9_lab import CalculoPanel
        from academic_core.ui.dialogs import DialogFrame, prompt_form

        opciones = [(f"{sub} · {titulo}", clave)
                    for clave, (titulo, sub, _c) in CALCULOS.items()]
        elegido = prompt_form(
            self, "Dispositivos y analógico",
            [("clave", "Cálculo", opciones, "combo")],
            context="Semiconductores y unión PN, op-amp ideal y real, ruido, "
                    "conversión A/D, LDO, efecto de carga, el generador (CI-9), "
                    "GBW, matriz S, estabilidad y ganancias de RF, transformador, "
                    "red térmica, fotovoltaica y galgas.",
            primary="Siguiente")
        if elegido is None:
            return
        clave = elegido["clave"]
        titulo, _sub, campos = CALCULOS[clave]
        datos = prompt_form(
            self, titulo, [(k, etiqueta, defecto, "text") for k, etiqueta, defecto in campos],
            context="Las magnitudes llevan su unidad; el resultado trae su segundo "
                    "camino y sus hipótesis.",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista, titulo):
                super().__init__(parent, titulo, context="Resultado, comprobaciones y pasos.",
                                 primary="Cerrar", secondary=None, min_width=900)
                self.panel = CalculoPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        vista = self._calcula_panel(titulo, self.eng.calculo_ci9, clave, **dict(datos))
        if vista is not _FALLO:
            _Panel(self, vista, titulo).exec()

    def _ruido_circuito(self) -> None:
        """Análisis de ruido del circuito abierto (§10.12)."""
        if not (self.project and self.circuit_name):
            return
        from academic_core.ui.ci9_lab import CalculoPanel
        from academic_core.ui.dialogs import DialogFrame, prompt_form

        datos = prompt_form(
            self, "Ruido del circuito",
            [("salida", "Nodo de salida", "out", "text"),
             ("f_lo", "Frecuencia mínima (Hz)", "10", "text"),
             ("f_hi", "Frecuencia máxima (Hz)", "100000", "text"),
             ("temperatura", "Temperatura (K)", "300", "text"),
             ("opamps", "Op-amps «O1: en=10e-9, in=1e-12, fc=100; …»", "", "text"),
             ("entrada", "Fuente de señal (para referir a la entrada)", "", "text"),
             ("f_ref", "Frecuencia de referencia de la ganancia (Hz)", "", "text")],
            context="Cada resistencia (4kT/R) y cada op-amp (en, in) llevados a la "
                    "salida por el MNA en s, integrados en la banda y sumados en "
                    "potencia, como la tabla de ruido de SPICE.",
            primary="Analizar")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(parent, "Ruido del circuito",
                                 context="Contribución de cada fuente y total (§10.12).",
                                 primary="Cerrar", secondary=None, min_width=820)
                self.panel = CalculoPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        vista = self._calcula_panel(
            "Ruido del circuito", self.eng.ruido_de_circuito, self.project, self.circuit_name, **dict(datos))
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _fotodetector(self) -> None:
        """Un fotodiodo: la responsividad, ISC/VOC, el ruido y el NEP."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.optoelectronica import FotodetectorPanel

        datos = prompt_form(
            self, "Fotodetector",
            [("eta", "Eficiencia cuántica (0 a 1)", "0.8", "text"),
             ("lam", "Longitud de onda", "850 nm", "text"),
             ("p_opt", "Potencia óptica incidente", "1 mW", "text"),
             ("i_s", "Corriente de saturación (oscuridad)", "1 nA", "text"),
             ("n", "Factor de idealidad", "1", "text"),
             ("t", "Temperatura", "300 K", "text"),
             ("r_carga", "Resistencia de carga", "1 kohm", "text"),
             ("b", "Ancho de banda", "1 MHz", "text")],
            context="La responsividad, las corrientes de cortocircuito y "
                    "abierto, el ruido shot y térmico y el NEP del "
                    "fotodiodo (§9.7).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Fotodetector",
                    context="La responsividad, las dos corrientes, el ruido y "
                            "el NEP (§9.7).",
                    primary="Cerrar", secondary=None, min_width=760)
                self.panel = FotodetectorPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        claves = ("eta", "lam", "p_opt", "i_s", "n", "t", "r_carga", "b")
        valores = tuple(str(datos[clave]) for clave in claves)
        vista = self._calcula_panel("Fotodetector", self.eng.fotodetector, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _celula_solar(self) -> None:
        """La célula solar: la I-V, el MPP, el factor de forma y el η."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.optoelectronica import CelulaSolarPanel

        datos = prompt_form(
            self, "Célula solar",
            [("i_l", "Corriente de iluminación", "30 mA", "text"),
             ("i_s", "Corriente de saturación", "1 nA", "text"),
             ("n", "Factor de idealidad", "1.3", "text"),
             ("area", "Superficie (cm²)", "1", "text"),
             ("irradiancia", "Irradiancia (mW/cm²)", "100", "text")],
            context="La I-V de la célula, su punto de máxima potencia, el "
                    "factor de forma (con Green como segundo camino) y el "
                    "rendimiento (§9.7).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Célula solar",
                    context="La I-V, el MPP, el factor de forma y el "
                            "rendimiento (§9.7).",
                    primary="Cerrar", secondary=None, min_width=760)
                self.panel = CelulaSolarPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        claves = ("i_l", "i_s", "n", "area", "irradiancia")
        valores = tuple(str(datos[clave]) for clave in claves)
        vista = self._calcula_panel("Célula solar", self.eng.celula_solar, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _conmutacion_bjt(self) -> None:
        """El encendido y el apagado de un BJT por control de carga (§9.4.1)."""
        from academic_core.ui.conmutacion_bjt import ConmutacionBJTPanel
        from academic_core.ui.dialogs import DialogFrame, prompt_form

        datos = prompt_form(
            self, "Conmutación del transistor bipolar",
            [("v_i", "Tensión de entrada", "5 V", "text"),
             ("v_be_on", "Tensión de conducción", "0.7 V", "text"),
             ("r_b", "Resistencia de base", "1 kohm", "text"),
             ("c_be", "Capacidad de entrada", "100 pF", "text"),
             ("i_b1", "Corriente de base de encendido", "1 mA", "text"),
             ("i_b2", "Corriente de base de apagado", "1 mA", "text"),
             ("i_cs", "Corriente de colector de saturación", "10 mA", "text"),
             ("beta", "Ganancia β", "100", "text"),
             ("tau_f", "Tiempo de tránsito τ_F", "100 ps", "text")],
            context="Los cuatro tiempos del transistor bipolar —retardo, "
                    "subida, almacenamiento y caída— por control de carga "
                    "(§9.4.1).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Conmutación del transistor bipolar",
                    context="Los cuatro tiempos del BJT y la carga de base de "
                            "cada fase, con la ecuación de control de carga "
                            "(§9.4.1).",
                    primary="Cerrar", secondary=None, min_width=820)
                self.panel = ConmutacionBJTPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        claves = ("v_i", "v_be_on", "r_b", "c_be", "i_b1", "i_b2", "i_cs",
                  "beta", "tau_f")
        valores = tuple(str(datos[clave]) for clave in claves)
        vista = self._calcula_panel("Conmutación del transistor bipolar", self.eng.conmutacion_bjt, *valores)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    #: Los campos del trazador por dispositivo: (clave, rótulo, valor por defecto).
    _CAMPOS_TRAZADOR = {
        "diodo": [("i_s", "Corriente de saturación Is", "1e-14 A"),
                  ("n", "Factor de idealidad n", "1"),
                  ("vt", "Tensión térmica Vt", "25.852 mV"),
                  ("v_min", "Tensión mínima", "-1 V"),
                  ("v_max", "Tensión máxima", "0.8 V"),
                  ("p_max", "Límite de potencia (vacío = sin límite)", "0.5 W")],
        "bjt": [("polaridad", "Polaridad (NPN o PNP)", "NPN"),
                ("i_s", "Corriente de saturación Is", "1e-15 A"),
                ("beta_f", "βF", "100"), ("beta_r", "βR", "1"),
                ("n_f", "NF", "1"), ("n_r", "NR", "1"),
                ("vt", "Tensión térmica Vt", "25.852 mV"),
                ("x_max", "Vce máxima", "10 V"),
                ("escalones", "Escalones de Ib (separados por comas)", "10 uA, 20 uA, 40 uA"),
                ("p_max", "Límite de potencia (vacío = sin límite)", "20 mW")],
        "mosfet": [("polaridad", "Polaridad (NMOS o PMOS)", "NMOS"),
                   ("kp", "Kp (en A/V²)", "2e-3"), ("vto", "Vto (magnitud)", "1 V"),
                   ("lambda", "λ (en 1/V)", "0.02"),
                   ("x_max", "Vds máxima", "5 V"),
                   ("escalones", "Escalones de Vgs (separados por comas)", "2 V, 3 V, 4 V"),
                   ("p_max", "Límite de potencia (vacío = sin límite)", "10 mW")],
    }

    def _trazador(self) -> None:
        """El trazador de curvas del §8.10."""
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.trazador import TrazadorPanel

        eleccion = prompt_form(
            self, "Trazador de curvas",
            [("dispositivo", "Dispositivo",
              [("Diodo: I-V", "diodo"), ("BJT: Ic-Vce", "bjt"),
               ("MOSFET: Id-Vds", "mosfet")], "combo")],
            context="Elige el dispositivo que se barre (§8.10).", primary="Seguir")
        if eleccion is None:
            return
        dispositivo = eleccion["dispositivo"]
        campos = self._CAMPOS_TRAZADOR[dispositivo]
        datos = prompt_form(
            self, "Trazador de curvas",
            [(clave, rotulo, defecto, "text") for clave, rotulo, defecto in campos],
            context="Los parámetros del modelo y el barrido; el trazado se "
                    "detiene en el límite de potencia.",
            primary="Trazar")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Trazador de curvas",
                    context="La familia de curvas, la hipérbola del límite de "
                            "potencia y la verificación por un segundo camino.",
                    primary="Cerrar", secondary=None, min_width=820)
                self.panel = TrazadorPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        vista = self._calcula_panel("Trazador de curvas", self.eng.trazador, dispositivo,
                                    {clave: str(datos[clave]) for clave, _, _ in campos})
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _etapa(self) -> None:
        """La respuesta en frecuencia de la etapa con transistores (§9.7)."""
        if not (self.project and self.circuit_name):
            return
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.punto_q import PuntoQPanel

        project, nombre = self.project, self.circuit_name
        red = self.eng.repo.load_circuit(project, nombre)
        if red is None:
            return
        nodos = sorted(red.nets)
        if not nodos:
            return
        datos = prompt_form(
            self, "Etapa con transistor",
            [("entrada", "Nodo de entrada", _opciones(nodos), "combo"),
             ("salida", "Nodo de salida", _opciones(nodos), "combo"),
             ("frecuencia", "Frecuencia", "1 kHz", "text")],
            context="La ganancia de la etapa alrededor del punto de trabajo, con "
                    "sus parámetros incrementales (§9.7).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, punto, etapa):
                super().__init__(
                    parent, "Etapa con transistor",
                    context="La respuesta en frecuencia de la etapa: la ganancia, la "
                            "fase y los parámetros incrementales de sus dispositivos "
                            "(§9.7).",
                    primary="Cerrar", secondary=None, min_width=760)
                self.panel = PuntoQPanel()
                self.panel.fijar(punto, etapa)
                self.body.addWidget(self.panel)

        entrada, salida, frecuencia = (str(datos["entrada"]), str(datos["salida"]),
                                       str(datos["frecuencia"]))
        vistas = self._calcula_panel(
            "Etapa con transistor",
            lambda: (self.eng.punto_de_trabajo(project, nombre),
                     self.eng.etapa(project, nombre, entrada, salida, frecuencia)))
        if vistas is not _FALLO:
            _Panel(self, *vistas).exec()

    def _parametros_s(self) -> None:
        """Los parámetros S del circuito actual entre dos puertas (§17.5)."""
        if not (self.project and self.circuit_name):
            return
        from academic_core.ui.dialogs import DialogFrame, prompt_form
        from academic_core.ui.sparams import SParamsPanel

        project, nombre = self.project, self.circuit_name
        red = self.eng.repo.load_circuit(project, nombre)
        if red is None or not red.nets:
            return
        nodos = [(n, n) for n in sorted(red.nets)]
        datos = prompt_form(
            self, "Parámetros S",
            [("p1a", "Puerta 1: nodo +", nodos, "combo"),
             ("p1b", "Puerta 1: nodo −", nodos, "combo"),
             ("p2a", "Puerta 2: nodo +", nodos, "combo"),
             ("p2b", "Puerta 2: nodo −", nodos, "combo"),
             ("f_inicio", "Frecuencia inicial", "1 kHz", "text"),
             ("ppd", "Puntos por década", "10", "int"),
             ("n", "Número de puntos", "41", "int"),
             ("z0", "Impedancia de referencia Z0", "50 ohm", "text")],
            context="S entre la puerta 1 (entrada) y la 2 (salida), con las "
                    "fuentes independientes apagadas (§17.5).",
            primary="Calcular")
        if datos is None:
            return

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Parámetros S",
                    context="Módulo, fase y polar de S11, S12, S21 y S22, con la "
                            "verificación por las matrices Z o Y.",
                    primary="Cerrar", secondary=None, min_width=820)
                self.panel = SParamsPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        try:
            vista = calcula(
                self, "Parámetros S", self.eng.parametros_s,
                project, nombre, (str(datos["p1a"]), str(datos["p1b"])),
                (str(datos["p2a"]), str(datos["p2b"])), str(datos["f_inicio"]),
                int(datos["ppd"]), int(datos["n"]), str(datos["z0"]))
        except Exception as e:  # noqa: BLE001 — CI-16 E10 / §19.2: nunca una excepción cruda
            show_ui_error(self, e, "Parámetros S")
            return
        _Panel(self, vista).exec()

    def _punto_de_trabajo(self) -> None:
        """El punto de trabajo y la pequena senal del circuito (§9.3)."""
        if not (self.project and self.circuit_name):
            return
        from academic_core.ui.dialogs import DialogFrame
        from academic_core.ui.punto_q import PuntoQPanel

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(
                    parent, "Punto de trabajo",
                    context="La zona de trabajo de cada transistor y sus "
                            "parámetros incrementales, con las tensiones de continua "
                            "de cada nodo (§9.3).",
                    primary="Cerrar", secondary=None, min_width=760)
                self.panel = PuntoQPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)

        vista = self._calcula_panel(
            "Punto Q", self.eng.punto_de_trabajo, self.project, self.circuit_name)
        if vista is not _FALLO:
            _Panel(self, vista).exec()

    def _panel_hipotesis(self) -> None:
        """El panel de hipotesis del circuito (el item del 4.6 del spec)."""
        if not (self.project and self.circuit_name):
            return
        from academic_core.ui.dialogs import DialogFrame
        from academic_core.ui.hipotesis import HipotesisPanel

        class _Panel(DialogFrame):
            def __init__(self, parent, vista, servicio, proyecto, circuito):
                super().__init__(
                    parent, "Panel de hipótesis",
                    context="El estado supuesto de cada diodo, lo que lo confirma o "
                            "refuta y el contraejemplo numérico (§4.6).",
                    primary="Cerrar", secondary=None, min_width=720)
                self.panel = HipotesisPanel()
                self.panel.fijar(vista, servicio, proyecto, circuito)
                self.body.addWidget(self.panel)

        proyecto, circuito = self.project, self.circuit_name
        vista = self._calcula_panel("Panel de hipótesis", self.eng.panel_hipotesis, proyecto, circuito)
        if vista is not _FALLO:
            _Panel(self, vista, self.eng, proyecto, circuito).exec()

    def _resolver(self) -> None:
        """Resolver un ejercicio o consultar teoría; precarga la netlist del circuito abierto."""
        from academic_core.ui.resolver import ResolverDialog
        netlist = ""
        if self.project and self.circuit_name:
            try:
                netlist = self.eng.spice_netlist(self.project, self.circuit_name)
            except Exception:  # noqa: BLE001 — sin netlist, el diálogo empieza vacío
                netlist = ""
        ResolverDialog(self, self.eng, netlist, getattr(self.app, "circuit_tutor", None)).exec()

    def _mason(self) -> None:
        """Los terminos de la regla de Mason del circuito (CI-CT-15)."""
        if not (self.project and self.circuit_name):
            return
        from academic_core.ui.dialogs import prompt_form
        from academic_core.ui.mason import MasonDialog
        project, nombre = self.project, self.circuit_name
        red = self.eng.repo.load_circuit(project, nombre)
        if red is None:
            return
        nodos = sorted(red.nets)
        datos = prompt_form(
            self, "Regla de Mason",
            [("entrada", "Nodo de entrada", _opciones(nodos), "combo"),
             ("salida", "Nodo de salida", _opciones(nodos), "combo")],
            context="Los caminos directos, los lazos y T = Σ P_k·Δ_k / Δ del grafo de "
                    "flujo de señal del circuito (CI-CT-15).",
            primary="Calcular")
        if datos is None:
            return
        try:
            vista = calcula(self, "Regla de Mason", self.eng.mason, project, nombre,
                            str(datos["entrada"]), str(datos["salida"]))
        except Exception as e:  # noqa: BLE001 — CI-16 E10 / §19.2: nunca una excepción cruda
            show_ui_error(self, e, "Mason")
            return
        if vista.estado != "SOLVED":
            show_ui_error(self, ValueError(vista.motivo or vista.estado), "Mason")
            return
        MasonDialog(self, vista).exec()

    def _ejercicios(self) -> None:
        """Ejercicios de circuitos: generar, importar, corregir y pistas (CI-13)."""
        from academic_core.ui.circuits_ejercicios import abre_dialogo
        i = self.projects.currentRow()
        abre_dialogo(self, self.app, lambda: self._pnames[i] if 0 <= i < len(self._pnames) else None,
                     self.refresh_projects, al_abrir=self._abre_ejercicio,
                     al_entregar=self._ejercicio_entregado)

    def _tutor(self) -> None:
        """Explicación y tutor (CI-14, §16): ventana no modal; los pasos se pintan en el lienzo."""
        from academic_core.ui.circuits_tutor import abre_dialogo
        if self._sesion is not None and not self._sesion.permite("pasos"):
            show_ui_error(self, ValueError("El ejercicio abierto bloquea la explicación paso a paso."),
                          "Explicar")
            return
        lienzo = self.schematic.canvas

        def netlist():
            if not (self.project and self.circuit_name):
                return None
            c = self._view_circuit()
            return c.to_netlist() if c is not None else None

        def pinta(refs, nudos):
            from academic_core.ui.canvas import Selection
            if lienzo.circuit is None:
                return
            lienzo._set_selection(Selection(frozenset(r.upper() for r in refs)), notify=False)
            lienzo.resalta_red(nudos[0] if nudos else None)

        def referencias():
            c = self._view_circuit() if (self.project and self.circuit_name) else None
            return [x.ref for x in c.components] if c is not None else []

        def nudos():
            c = self._view_circuit() if (self.project and self.circuit_name) else None
            return sorted(c.nets) if c is not None else []

        def capas(d):
            if lienzo.circuit is None:
                return
            lienzo.set_highlight({r.upper(): rol for r, rol in d.get("roles", {}).items()})
            lienzo.set_capas({"sustitucion": {r.upper(): t for r, t in d.get("sustituciones", {}).items()},
                              "hipotesis": list(d.get("hipotesis", ()))})

        def tipos():
            c = self._view_circuit() if (self.project and self.circuit_name) else None
            return {x.ref: x.type for x in c.components} if c is not None else {}

        self._dialogo_tutor = abre_dialogo(self, self.app, netlist, pinta, referencias, nudos, capas, tipos)

    # -- ejercicio abierto en el laboratorio: restricciones, cronómetro y nodo (CI-13, §15.5) ----
    #: acción del ejercicio → botones del laboratorio que bloquea (nombres de atributo). El
    #: dominio solo conoce los nombres de acción; esto es la correspondencia con la interfaz.
    _GRUPOS_BLOQUEO = {
        "resolver": ("btn_oracle", "btn_calc", "btn_equiv", "btn_punto_q"),
        "analizar": ("btn_laplace", "btn_hs", "btn_jw", "btn_barrido", "btn_outputs", "btn_mason",
                     "btn_hipotesis", "btn_etapa", "btn_sparams", "btn_realimentacion",
                     "btn_estabilidad", "btn_compensacion", "btn_filtros", "btn_osciladores"),
        "calculadoras": ("btn_calc", "btn_gum", "btn_smith", "btn_ci9"),
        "simular": ("btn_trazador", "btn_iv", "btn_ruido", "btn_conmutacion", "btn_conmutacion_bjt"),
        "pasos": ("btn_view_transform",),
        "editar": ("btn_add_comp", "btn_import_spice", "btn_import_kicad", "btn_import_ltspice",
                   "btn_import_falstad", "btn_paste", "btn_paste_in", "btn_cut", "btn_dup",
                   "btn_group", "btn_ungroup", "btn_library", "btn_params", "btn_serie",
                   "btn_piezas", "btn_nueva_pieza", "btn_import_lib", "btn_lib_fab"),
    }

    def _abre_ejercicio(self, proyecto: str, circuito: str, sesion) -> None:
        """Selecciona el circuito del ejercicio, aplica sus restricciones y arranca el cronómetro."""
        from PySide6.QtCore import QTimer
        self._fin_ejercicio()
        self.refresh_projects()
        if proyecto in self._pnames:
            self.projects.setCurrentRow(self._pnames.index(proyecto))
        if circuito in self._cnames:
            self.circuits.setCurrentRow(self._cnames.index(circuito))
        self._sesion = sesion
        sesion.inicia()
        if sesion.cronometro is not None:
            self._reloj_ej = QTimer(self)
            self._reloj_ej.timeout.connect(self._tick_ejercicio)
            self._reloj_ej.start(1000)
        self._aplica_bloqueos()
        self._tick_ejercicio()
        if sesion.destacar and self.schematic.canvas.circuit is not None:
            if not self.schematic.canvas.resalta_red(sesion.destacar):
                self.status.setText(f"Ejercicio: el nodo {sesion.destacar} no está en el lienzo")

    def _tick_ejercicio(self) -> None:
        s = self._sesion
        if s is None:
            return
        txt = "Ejercicio (examen)" if s.modo == "examen" else "Ejercicio"
        if s.cronometro is not None:
            r = int(s.cronometro.restante())
            txt += f" · {r // 60:02d}:{r % 60:02d}" + (" · tiempo agotado" if s.cronometro.agotado else "")
        self.status.setText(txt)

    def _aplica_bloqueos(self) -> None:
        s = self._sesion
        if s is None:
            return
        for accion, nombres in self._GRUPOS_BLOQUEO.items():
            if s.permite(accion):
                continue
            for n in nombres:
                b = getattr(self, n, None)
                if b is not None:
                    self._tips_orig.setdefault(n, b.toolTip())
                    b.setEnabled(False)
                    b.setToolTip(f"Bloqueado por el ejercicio ({accion})")
        self.schematic.canvas.read_only = not s.permite("editar")

    def _ejercicio_entregado(self, sesion) -> None:
        """El alumno entregó: en estudio se desbloquea la solución; en examen, no."""
        if sesion is self._sesion:
            self._restaura_botones()
            self._aplica_bloqueos()
            self._tick_ejercicio()

    def _restaura_botones(self) -> None:
        for nombres in self._GRUPOS_BLOQUEO.values():
            for n in nombres:
                b = getattr(self, n, None)
                if b is not None:
                    b.setEnabled(True)
                    if n in self._tips_orig:
                        b.setToolTip(self._tips_orig[n])
        self._sync_actions()
        self.schematic.canvas.read_only = False

    def _fin_ejercicio(self) -> None:
        """Sale del ejercicio: para el reloj y devuelve el laboratorio a su estado normal."""
        t = getattr(self, "_reloj_ej", None)
        if t is not None:
            t.stop()
            self._reloj_ej = None
        if self._sesion is not None:
            self._sesion = None
            self._restaura_botones()
            self.status.setText("Sin proyecto" if not self.project else self.project)

    def _carta_smith(self) -> None:
        """La carta de Smith de una impedancia de carga (CI-7 §17.5)."""
        from academic_core.domain.circuits.rf.smith import z_to_gamma_full
        from academic_core.ui.dialogs import prompt_form
        from academic_core.ui.smith import SmithDialog

        datos = prompt_form(
            self, "Carta de Smith",
            [("zl", "Impedancia de carga (R + jX)", "50 + j0 ohm", "text"),
             ("z0", "Impedancia de referencia", "50 ohm", "text"),
             ("beta_l", "Longitud electrica de la linea (grados; 0 = sin linea)",
              "0", "text"),
             ("carta", "Carta", [("z", "Impedancia (Z)"), ("y", "Admitancia (Y)")],
              "combo")],
            context="La carga sobre la carta de Smith: la rejilla de resistencias y "
                    "reactancias constantes y el círculo de ROE (§17.5).",
            primary="Dibujar")
        if datos is None:
            return
        try:
            zl = _complejo_ohm(str(datos["zl"]))
            z0 = _complejo_ohm(str(datos["z0"]))
        except Exception as exc:  # noqa: BLE001 — la entrada se declara
            show_ui_error(self, exc, "Carta de Smith")
            return
        if z0.re == 0 and z0.im == 0:
            show_ui_error(self, ValueError("la referencia no puede ser cero"),
                          "Carta de Smith")
            return
        admisible = str(datos.get("carta", "z")) == "y"
        try:
            beta_l = Decimal(str(datos.get("beta_l", "0") or "0"))
        except Exception:
            show_ui_error(self, ValueError("la longitud electrica no es un numero"),
                          "Carta de Smith")
            return
        from academic_core.domain.circuits.circuits.smith import (
            gamma_admisible,
            trayectoria_smith,
        )

        def carta():
            gamma = gamma_admisible(zl, z0) if admisible else z_to_gamma_full(zl, z0)
            return gamma, (trayectoria_smith(gamma, beta_l) if beta_l != 0 else ())

        vistas = self._calcula_panel("Carta de Smith", carta)   # el motor explica su error
        if vistas is _FALLO:
            return
        gamma, trayectoria = vistas
        SmithDialog(self, gamma, f"Z = {datos['zl']}, Z0 = {datos['z0']}",
                    trayectoria, admisible=admisible).exec()

    def _curva_i_v(self) -> None:
        """La caracteristica I-V del circuito con diodos (CI-7 §17.5)."""
        if not (self.project and self.circuit_name):
            return
        from decimal import Decimal

        from academic_core.ui.dialogs import prompt_form
        project, nombre = self.project, self.circuit_name
        red = self.eng.repo.load_circuit(project, nombre)
        if red is None:
            return
        nodos = sorted(red.nets)
        diodos = [c.ref for c in red.components if c.type.upper() == "D"]
        if not diodos:
            show_ui_error(self, ValueError("el circuito no tiene diodos"), "Curva I-V")
            return
        fuentes = [c.ref for c in red.components if c.type.upper() in ("V", "I")]
        if not fuentes:
            show_ui_error(self, ValueError("el circuito no tiene fuentes"), "Curva I-V")
            return
        datos = prompt_form(
            self, "Curva I-V",
            [("entrada", "Fuente que se barre", _opciones(fuentes), "combo"),
             ("salida", "Nodo de salida", _opciones(nodos), "combo"),
             ("valores", "Valores de la fuente (separados por ;)", "0;0.001;0.002;0.003;0.004;0.005", "text"),
             ("vgamma", "Vγ del diodo (V)", "0.7", "text")],
            context="La caracteristica del diodo con la recta de carga de la red que lo "
                    "rodea y el punto de trabajo donde se cortan (§17.5).",
            primary="Calcular")
        if datos is None:
            return
        valores = []
        for parte in str(datos.get("valores", "")).split(";"):
            parte = parte.strip()
            if not parte:
                continue
            try:
                valores.append(Decimal(parte))
            except Exception:
                show_ui_error(self, ValueError(f"valor no numerico: {parte}"), "Curva I-V")
                return
        if not valores:
            show_ui_error(self, ValueError("hace falta al menos un valor"), "Curva I-V")
            return
        try:
            vista = calcula(
                self, "Curva I-V", self.eng.caracteristica_i_v,
                project, nombre, str(datos["entrada"]), str(datos["salida"]),
                tuple(valores), puerto=(str(datos["salida"]), "0"),
                v_gamma=str(datos.get("vgamma", "0.7")))
        except Exception as e:  # noqa: BLE001 — CI-16 E10 / §19.2: nunca una excepción cruda
            show_ui_error(self, e, "Curva I-V")
            return
        if vista.estado != "SOLVED":
            show_ui_error(self, ValueError(vista.detalle), "Curva I-V")
            return
        huella = red.to_netlist()

        def marca(red_puerto):
            # CI-7 ola 42: solo si el editor muestra la hoja de arriba de este
            # mismo circuito sin cambios (la I-V se calculó sobre ella)
            from academic_core.domain.circuits.circuits.enlace_esquema import motivo_sin_enlace
            lienzo = self.schematic.canvas
            motivo = motivo_sin_enlace(
                (project, nombre, huella),
                (self.project, self.circuit_name, tuple(self._ruta),
                 lienzo.circuit.to_netlist() if lienzo.circuit is not None else None))
            if motivo is None and not lienzo.resalta_red(red_puerto):
                motivo = "esa red no está en el esquema"
            return motivo

        dialogo = IvDialog(self, vista, red=str(datos["salida"]), marca_red=marca)
        dialogo.exec()

    def _incertidumbre_gum(self) -> None:
        """El flujo de la GUM con pasos y la calculadora de tolerancias (CI-12.3).

        El diálogo llama al dominio y muestra su resultado; aquí solo se abre.
        """
        from academic_core.ui.metrology import MetrologyDialog
        MetrologyDialog(self).exec()

    def _importa_en_hilo(self, formato: str, titulo: str, datos, nombre: str):
        """CI-16 E10: traduce el fichero en otro hilo (plazo y «Cancelar») y lo guarda aquí.

        Solo la traducción, que no escribe nada, corre fuera: cortarla no deja el proyecto a
        medias. Devuelve ``(nombre, informe)`` o `_FALLO` (ya avisado)."""
        analisis = self._calcula_panel(titulo, self.eng.analiza_importacion, formato, datos, nombre)
        if analisis is _FALLO:
            return _FALLO
        circuito, informe = analisis
        try:
            return self.eng.guarda_importado(self.project, formato, circuito), informe
        except Exception as e:  # noqa: BLE001 — §19.2: nunca una excepción cruda
            show_ui_error(self, e, titulo)
            return _FALLO

    def _importar_spice(self) -> None:
        """Traer un netlist SPICE como circuito nuevo del proyecto (§B.6, CI-5)."""
        if not self.project:
            show_ui_error(self, ValueError("elige primero un proyecto"), "SPICE")
            return
        dlg = SpiceImportDialog(self, nombre=self.circuit_name or "importado")
        if not dlg.exec():
            return
        nombre, texto = dlg.datos()
        if not texto.strip():
            information(self, "SPICE", "No hay nada que importar: pega un netlist.")
            return
        r = self._importa_en_hilo("spice", "Importar SPICE", texto, nombre)
        if r is _FALLO:
            return
        nombre, informe = r
        self._invalidate_history()
        self._select_project()
        if nombre in self._cnames:
            self.circuits.setCurrentRow(self._cnames.index(nombre))
        information(self, "SPICE importado",
                    f"El circuito «{nombre}» se añadió al proyecto. {informe.linea()}.\n\n"
                    f"{informe.detalle()}")

    def _importar_kicad(self, ruta: str | None = None) -> None:
        """Traer un esquema de KiCad como circuito nuevo del proyecto (ola 46, §18.2)."""
        if not self.project:
            show_ui_error(self, ValueError("elige primero un proyecto"), "KiCad")
            return
        if ruta is None:
            from PySide6.QtWidgets import QFileDialog
            ruta, _ = QFileDialog.getOpenFileName(self, "Importar esquema de KiCad", "",
                                                  "Esquema de KiCad (*.kicad_sch)")
            if not ruta:
                return
        from pathlib import Path
        try:
            texto = lee_fichero_acotado(ruta).decode("utf-8")
        except Exception as e:
            show_ui_error(self, e, "Importar KiCad")
            return
        r = self._importa_en_hilo("kicad", "Importar KiCad", texto, Path(ruta).stem)
        if r is _FALLO:
            return
        nombre, avisos = r
        self._invalidate_history()
        self._select_project()
        if nombre in self._cnames:
            self.circuits.setCurrentRow(self._cnames.index(nombre))
        self.ultimo_aviso_kicad = avisos
        information(self, "KiCad importado",
                    f"El circuito «{nombre}» se añadió al proyecto."
                    + ("\n\n" + "\n".join(f"• {a}" for a in avisos) if avisos else ""))

    def _importar_ltspice(self, ruta: str | None = None) -> None:
        """Traer un esquema de LTspice como circuito nuevo del proyecto (ola 48, §18.2)."""
        if not self.project:
            show_ui_error(self, ValueError("elige primero un proyecto"), "LTspice")
            return
        if ruta is None:
            from PySide6.QtWidgets import QFileDialog
            ruta, _ = QFileDialog.getOpenFileName(self, "Importar esquema de LTspice", "",
                                                  "Esquema de LTspice (*.asc)")
            if not ruta:
                return
        from pathlib import Path
        try:
            datos = lee_fichero_acotado(ruta)        # UTF-16 o Latin-1: lo decide el dominio
        except Exception as e:
            show_ui_error(self, e, "Importar LTspice")
            return
        r = self._importa_en_hilo("ltspice", "Importar LTspice", datos, Path(ruta).stem)
        if r is _FALLO:
            return
        nombre, avisos = r
        self._invalidate_history()
        self._select_project()
        if nombre in self._cnames:
            self.circuits.setCurrentRow(self._cnames.index(nombre))
        self.ultimo_aviso_ltspice = avisos
        information(self, "LTspice importado",
                    f"El circuito «{nombre}» se añadió al proyecto."
                    + ("\n\n" + "\n".join(f"• {a}" for a in avisos) if avisos else ""))

    def _importar_falstad(self, ruta: str | None = None) -> None:
        """Traer un circuito de Falstad/CircuitJS como circuito nuevo (ola 49, §18.2)."""
        if not self.project:
            show_ui_error(self, ValueError("elige primero un proyecto"), "Falstad")
            return
        if ruta is None:
            from PySide6.QtWidgets import QFileDialog
            ruta, _ = QFileDialog.getOpenFileName(self, "Importar circuito de Falstad/CircuitJS",
                                                  "", "Circuito de CircuitJS (*.txt *.circuitjs)")
            if not ruta:
                return
        from pathlib import Path
        try:
            datos = lee_fichero_acotado(ruta)
        except Exception as e:
            show_ui_error(self, e, "Importar Falstad")
            return
        r = self._importa_en_hilo("falstad", "Importar Falstad", datos, Path(ruta).stem)
        if r is _FALLO:
            return
        nombre, avisos = r
        self._invalidate_history()
        self._select_project()
        if nombre in self._cnames:
            self.circuits.setCurrentRow(self._cnames.index(nombre))
        self.ultimo_aviso_falstad = avisos
        information(self, "Falstad importado",
                    f"El circuito «{nombre}» se añadió al proyecto."
                    + ("\n\n" + "\n".join(f"• {a}" for a in avisos) if avisos else ""))

    def _contrastar_ngspice(self) -> None:
        """Resolver en DC y contrastar con ngspice (CI-5, §B.6)."""
        if not (self.project and self.circuit_name):
            return
        try:
            informe, veredicto = calcula(self, "Punto de trabajo", self.eng.contraste_ngspice,
                                         self.project, self.circuit_name)
        except Exception as e:
            show_ui_error(self, e, "Punto de trabajo")
            return
        OracleDialog(self, informe, veredicto).exec()

    _SALIDA_FILTROS = {"bom": ("CSV (*.csv)", ".csv"),
                       "netlist": ("Netlist (*.cir *.net)", ".cir"),
                       "informe": ("Markdown (*.md);;HTML (*.html);;LaTeX (*.tex);;"
                                   "Word (*.docx);;PDF (*.pdf)", ".md"),
                       "spice": ("SPICE (*.cir *.sp)", ".cir"),
                       "arbol": ("Texto (*.txt)", ".txt"),
                       "circuitikz": ("LaTeX (*.tex)", ".tex")}

    # -- teclado y ayudas del editor (§7.2, §7.11, §17.6) ---------------------------------
    def _paleta_ordenes(self) -> None:
        """«/»: colocar por nombre (r, c, l, d, q, m, a, v, i, gnd, net…), con autocompletado."""
        from PySide6.QtWidgets import QInputDialog

        from academic_core.domain.circuits.circuits import editor_ayudas as EA
        texto, ok = QInputDialog.getItem(self, "Paleta de órdenes", "Pieza u orden:",
                                         EA.sugerencias(""), 0, True)
        if not ok or not texto.strip():
            return
        canvas = self.schematic.canvas
        # CI-16 A3: cableado por teclado («conectar R1.2 R2.1», «tierra R2.2»), por el
        # mismo camino que el ratón (las señales del lienzo → `_edit`)
        circuito = self._view_circuit()
        if circuito is not None:
            from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
            try:
                cable = EA.orden_conexion(circuito, texto)
            except EntradaInvalida as exc:
                canvas.hint.emit(str(exc))
                return
            if cable is not None:
                if cable[0] == "conectar":
                    if self._edit(S.connect, cable[1], cable[2]):
                        canvas.hint.emit(f"Conectado {cable[1][0]}.{cable[1][1]} con "
                                         f"{cable[2][0]}.{cable[2][1]}")
                elif self._edit(S.ground, *cable[1]):
                    canvas.hint.emit(f"{cable[1][0]}.{cable[1][1]} conectado a GND")
                return
        orden = EA.orden_paleta(texto)
        if orden is None:
            canvas.hint.emit(f"«{texto}» no es una pieza ni una orden de la paleta")
        elif orden[0] == "colocar":
            canvas.set_tool(orden[1])
            canvas.tool_changed.emit(orden[1])
            canvas.hint.emit(f"Clic en el lienzo para colocar: {E.BIBLIO[orden[1]].nombre}")
        elif orden[0] == "herramienta":
            canvas.set_tool(orden[1])
            canvas.tool_changed.emit(orden[1])
        elif orden[0] == "etiqueta":
            canvas.hint.emit("Doble clic sobre un cable para poner nombre (etiqueta) a su red")
        else:
            information(self, "Paleta", orden[1])

    def _buscar_en_esquema(self) -> None:
        """Ctrl+F: selecciona las piezas que casan por referencia, tipo, red o valor."""
        from academic_core.domain.circuits.circuits.editor_ayudas import busca
        circuit = self._view_circuit()
        if circuit is None:
            return
        v = prompt_form(self, "Buscar", [("texto", "Referencia, tipo, red o valor", "", "text")],
                        context="«4k7» encuentra la resistencia de 4,7 kΩ aunque se escribiera "
                                "4700 Ω.", primary="Buscar")
        if not v:
            return
        hallado = busca(circuit, v["texto"])
        canvas = self.schematic.canvas
        canvas.selected = None
        if hallado:
            canvas._set_selection(Selection(frozenset(h.ref.upper() for h in hallado)))
        n = len(hallado)
        canvas.hint.emit("Sin coincidencias" if not n else
                         f"{n} coincidencia{'s' if n != 1 else ''}: "
                         + ", ".join(f"{h.ref} ({h.por})" for h in hallado[:6]))

    def _f5(self) -> None:
        """F5 (§17.6): calcular el circuito elegido."""
        if self.btn_calc.isEnabled():
            self.btn_calc.click()

    def _exportar_esquema(self) -> None:
        """El esquema tal como se ve, a PNG o SVG."""
        from PySide6.QtWidgets import QFileDialog
        if not (self.project and self.circuit_name):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar esquema", nombre_fichero_seguro(self.circuit_name, "svg"),
            "SVG (*.svg);;PNG (*.png)")
        if not path:
            return
        try:
            self.schematic.canvas.exporta_imagen(path)
        except Exception as e:
            show_ui_error(self, e, "Exportar esquema")
            return
        information(self, "Esquema exportado", f"Guardado en {path}.")

    def _exportar_salida(self, clave: str, texto: str) -> None:
        """Guardar una salida en disco; el filtro sale de la pestaña activa."""
        from pathlib import Path
        from PySide6.QtWidgets import QFileDialog
        filtro, ext = self._SALIDA_FILTROS.get(clave, ("Texto (*.txt)", ".txt"))
        if clave == "spice":
            texto = self._spice_para_destino(texto)
            if texto is None:
                return
        path, elegido = QFileDialog.getSaveFileName(
            self, "Exportar salida",
            nombre_fichero_seguro(self.circuit_name or "circuito", ext.lstrip(".")), filtro)
        if not path:
            return
        try:
            if clave == "informe":
                path = str(self.guardar_informe(path, elegido))
            else:
                # la BOM lleva BOM: sin ella Excel lee «kΩ» como «kÎ©» (CI-16 B4)
                Path(path).write_text(texto, encoding="utf-8-sig" if clave == "bom" else "utf-8",
                                      newline="\n")
        except InterruptedError:
            return                       # el usuario no quiso sobrescribir
        except Exception as e:
            show_ui_error(self, e, "Exportar salida")
            return
        information(self, "Salida exportada", f"Guardada en {path}.")

    def guardar_informe(self, path: str, filtro: str = ""):
        """§7.9: el informe en el formato del filtro elegido (o de la extensión).

        Markdown, HTML y LaTeX salen del dominio; DOCX, del renderizador de
        `documents/`; PDF, del HTML paginado por Qt (sin `pdflatex`).
        """
        from pathlib import Path
        formatos = {".md": "md", ".html": "html", ".tex": "latex", ".docx": "docx", ".pdf": "pdf"}
        ruta = Path(path)
        f = formatos.get(ruta.suffix.lower())
        if f is None:
            ext = next((e for e in formatos if f"*{e})" in (filtro or "")), ".md")
            ruta, f = ruta.with_suffix(ext), formatos[ext]
        p, n = self.project, self.circuit_name
        if ruta != Path(path) and ruta.exists():
            # el diálogo confirmó «path», no el nombre con otra extensión (§19.1)
            from academic_core.ui.dialogs import confirm
            if not confirm(self, f"«{ruta.name}» ya existe. ¿Sobrescribirlo?",
                           title="Sobrescribir", confirm_text="Sobrescribir"):
                raise InterruptedError("cancelado")
        esquema = self._esquema_png()
        pasos, resultados = self.eng.resolucion_para_informe(p, n)
        extra = {"metodo": self.eng.metodo_de_resolucion(p, n), "convenciones": "supuestas",
                 "con_sellos": True, "esquema_png": esquema,
                 "pasos": pasos, "resultados": resultados}
        if f == "docx":
            ruta.write_bytes(self.eng.informe_practica_docx(p, n, **extra))
        elif f == "pdf":
            from academic_core.ui.informe_pdf import html_a_pdf
            html_a_pdf(self.eng.informe_practica(p, n, "html", **extra), ruta, n)
        else:
            if f == "latex" and esquema:          # LaTeX no incrusta: el PNG va al lado
                nombre = "".join(c if c.isalnum() or c in "_-" else "_" for c in ruta.stem)
                extra["nombre_imagen"] = f"{nombre}_esquema.png"
                (ruta.parent / extra["nombre_imagen"]).write_bytes(esquema)
            ruta.write_text(self.eng.informe_practica(p, n, f, **extra), encoding="utf-8",
                            newline="\n")
        return ruta

    def _esquema_png(self) -> bytes | None:
        """El esquema tal como se ve, en PNG (o None si no se puede pintar)."""
        try:
            from PySide6.QtCore import QBuffer, QByteArray, QIODevice
            datos = QByteArray()               # tiene que vivir más que el buffer
            buf = QBuffer(datos)
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            if not self.schematic.canvas.grab().save(buf, "PNG"):
                return None
            buf.close()
            return bytes(datos)
        except Exception:  # noqa: BLE001 — sin imagen el informe sale igual (con la netlist)
            return None

    def _spice_para_destino(self, texto: str) -> str | None:
        """§7.6.3: preguntar para qué simulador es el netlist (ngspice por defecto)."""
        from PySide6.QtWidgets import QInputDialog
        etiquetas = {"ngspice (recomendado)": "ngspice",
                     "LTspice (traducción medida con LTspice 26, solo .OP)": "ltspice",
                     "PSpice (traducción medida con PSpice 16.6, solo .OP)": "pspice"}
        elegido, ok = QInputDialog.getItem(self, "Exportar SPICE", "Simulador de destino",
                                           list(etiquetas), 0, False)
        if not ok:
            return None
        variante = etiquetas[elegido]
        if variante == "ngspice" or not (self.project and self.circuit_name):
            return texto
        try:
            return self.eng.spice_netlist(self.project, self.circuit_name, variante)
        except Exception as e:
            show_ui_error(self, e, "Exportar SPICE")
            return None

    def _sch_place(self, ctype: str, gx: int, gy: int) -> None:
        spec = self.eng.component_spec(ctype)
        raw = {p.key: p.default for p in spec.params}
        missing = [p for p in spec.params if not raw[p.key]]
        if missing:  # controlled sources: which nodes / which source do they watch?
            v = prompt_form(self, "Component", [(f"param:{p.key}", p.label, "", "text") for p in missing],
                            context=spec.name, primary="Colocar")
            if not v:
                return
            raw.update({p.key: v[f"param:{p.key}"] for p in missing})
        try:
            params = self.eng.make_parameters(ctype, raw)
        except Exception as e:
            show_ui_error(self, e, "Componente")
            return
        self._edit(lambda c: S.place(c, spec, gx, gy, params))

    def _sch_move(self, payload) -> None:
        """One drag = one reversible step, whatever the selection size."""
        refs, dx, dz = payload
        if refs and (dx or dz):
            self._edit(E.mueve, E.Seleccion(frozenset(refs)), dx, dz)

    def _arrange(self, code: str) -> None:
        """Align, distribute, space, snap or mirror the selection as one reversible step (A3)."""
        refs = self.schematic.canvas.selected_refs
        if not refs:
            return
        kind, _, arg = code.partition(":")
        if kind == "align":
            self._edit(lambda c: S.align(c, refs, arg))
        elif kind == "distribute":
            self._edit(lambda c: S.distribute(c, refs, arg))
        elif kind == "mirror":
            self._edit(lambda c: S.mirror(c, refs, arg))
        elif kind == "space":
            gap = self._ask_int("Separación", "Hueco entre cuerpos (unidades de rejilla)", "2", "Repartir")
            if gap is not None:
                self._edit(lambda c: S.space(c, refs, arg, gap))
        elif kind == "snap":
            step = self._ask_int("Rejilla", "Paso de rejilla", "4", "Alinear", minimum=1)
            if step is not None:
                self._edit(lambda c: S.snap(c, refs, step))

    def _ask_int(self, title: str, label: str, default: str, primary: str,
                 minimum: int = 0) -> int | None:
        """Ask for a whole number (>= ``minimum``) with the app's form; None if cancelled.

        ``_edit`` never opens modals of its own, so a bad value fails here as
        a plain message instead of a traceback.
        """
        v = prompt_form(self, title, [("n", label, default, "text")], primary=primary)
        if not v:
            return None
        try:
            n = int(str(v["n"]).strip())
        except (TypeError, ValueError):
            show_ui_error(self, ValueError("escribe un número entero"), title)
            return None
        if n < minimum:
            show_ui_error(self, ValueError(f"el número debe ser {minimum} o más"), title)
            return None
        return n

    def _sch_edit(self, ref: str) -> None:
        """Double click: change the value, or the model parameters of a semiconductor."""
        circuit = self._view_circuit()
        comp = next((c for c in circuit.components if c.ref.upper() == ref), None)
        if comp is None:
            return
        if comp.type.upper() == "X":
            self._sch_edit_bloque(comp)
            return
        spec = self.eng.component_spec(comp.type)
        fields = []
        if spec.value_label:
            expr = (comp.metadata or {}).get("expr")
            actual = f"{{{expr}}}" if expr else (comp.value.compact() if comp.value else "")
            fields.append(("value", spec.value_label + " (o {expresión})", actual, "text"))
        exprs_modelo = (comp.metadata or {}).get("expr_params") or {}
        for p in spec.params:
            current = (comp.parameters or {}).get(p.key)
            text = current if isinstance(current, str) else (
                current.value.normalize().__format__("f") if current is not None else p.default)
            if p.key in exprs_modelo:
                text = f"{{{exprs_modelo[p.key]}}}"
            # el desplegable empieza por el valor actual: antes empezaba siempre por el
            # primero y al guardar un PMOS (o un EKV) sin tocarlo pasaba a NMOS (o L1)
            opciones = sorted(p.choices, key=lambda c: c.upper() != str(text).upper())
            fields.append((f"param:{p.key}", p.label + ("" if p.choices else " (o {expresión})"),
                           [(c, c) for c in opciones] if p.choices else text, "combo" if p.choices else "text"))
        if not fields:
            return
        v = prompt_form(self, "Component", fields, context=f"{ref} · {spec.name}", primary="Guardar")
        if not v:
            return
        if spec.value_label:
            self._edit(S.set_value, ref, v["value"])
        if spec.params:
            from academic_core.domain.circuits.circuits import parametros as P
            textos = {p.key: v[f"param:{p.key}"] for p in spec.params}
            exprs = {k: P.limpia(t) for k, t in textos.items() if P.es_expresion(t)}
            for k in exprs:            # marcador: lo sustituye la expresión evaluada
                textos[k] = "1"
            try:
                params = self.eng.make_parameters(comp.type, textos)
            except Exception as e:
                show_ui_error(self, e, "Componente")
                return
            if exprs or exprs_modelo:
                self._edit(S.set_model_parameters, ref, params, exprs)
            else:
                self._edit(S.set_parameters, ref, params)

    def _sch_edit_bloque(self, comp) -> None:
        """Doble clic en un bloque: sus parámetros de instancia (PARAMS: de SPICE)."""
        from academic_core.domain.circuits.circuits import parametros as P
        hoja = self._bloques.get(str((comp.parameters or {}).get("sheet", "")))
        if hoja is None or not hoja.circuito.parametros:
            information(self, "Bloque", "La hoja de este bloque no declara parámetros. Entra en la "
                                        "hoja y usa «Parámetros…» para declararlos.")
            return
        inst = dict((comp.parameters or {}).get(P.PARAMS_INSTANCIA) or {})
        fields = [(f"p:{n}", f"{n} (por defecto {d})", inst.get(n, ""), "text")
                  for n, d in hoja.circuito.parametros.items()]
        v = prompt_form(self, "Component", fields, primary="Guardar",
                        context=f"{comp.ref} · hoja {hoja.name}: deja vacío para usar el valor por defecto")
        if not v:
            return
        nuevos = {n: v[f"p:{n}"].strip() for n in hoja.circuito.parametros if v[f"p:{n}"].strip()}
        self._edit(P.fija_parametros_instancia, comp.ref, nuevos, hoja)

    def _sch_rename(self, net: str) -> None:
        if net == S.GROUND:
            return
        v = prompt_form(self, "Component", [("name", "Nombre del nodo", "" if S.is_auto_net(net) else net, "text")],
                        context="Un nombre como in u out aparece luego al elegir el nodo de salida; "
                                "una línea de bus se escribe A[3].",
                        primary="Nombrar")
        if v and v["name"].strip():
            self._edit(S.rename_net, net, v["name"])

    # -- transform (dibujo dinámico paso a paso, §6.10) ----------------------------------------
    def _transform_modo(self, modo: str) -> None:
        """«Transformar…» was pressed: gather the mode's inputs and draw the steps."""
        if not (self.project and self.circuit_name):
            return
        params = self._ask_transform_params(modo)
        if params is None:  # cancelled or nothing to transform
            return
        self._transform_pasos(modo, **params)

    def _transform_pasos(self, modo: str, **params) -> None:
        """Compute and show the step sequence of ``modo`` for the current circuit."""
        self._transform_state = (modo, dict(params))
        try:
            pasos = D.pasos(self._current_circuit(), modo, **params)
        except Exception as e:
            show_ui_error(self, e, "Transformar")
            self.transform.set_pasos(())
            self._transform_state = None
            return
        self.transform.set_pasos(pasos)

    def _refresh_transform(self) -> None:
        """Re-run the last transform when the circuit changed under it."""
        if self._transform_state is not None:
            modo, params = self._transform_state
            self._transform_pasos(modo, **params)
        elif self.transform.modo_actual() in ("continua", "media_banda"):
            self._transform_pasos(self.transform.modo_actual())

    def _ask_transform_params(self, modo: str) -> dict | None:
        """Inputs a mode needs beyond the circuit. ``None`` means cancelled."""
        circuit = self._current_circuit()
        if modo in ("continua", "media_banda"):
            return {}
        if modo == "pequena_senal":
            # ola 53: TR-SS-7 (serie/paralelo) y, con BJT, §9.4.2 (T o híbrido-π, ro, rbb′)
            bjts = [c.ref for c in circuit.components if c.type.upper() == "Q"]
            fields = [("f", "Frecuencia", "1 kHz", "text"),
                      ("simplificar", "Asociar R en serie y en paralelo",
                       [("No", "no"), ("Sí", "si")], "combo")]
            if bjts:
                fields.append(("modelo_bjt", "Modelo del BJT",
                               [("Híbrido-π", "pi"), ("Equivalente en T", "T")], "combo"))
            for r in bjts:
                fields += [(f"va:{r}", f"{r}: VA (vacío = sin ro)", "", "text"),
                           (f"rbb:{r}", f"{r}: rbb′ (vacío = sin rbb′)", "", "text")]
            v = prompt_form(self, "Transformar", fields,
                            context="Una sola frecuencia para todo el esquema."
                                    + (" VA y rbb′ son del modelo de libro: el punto Q del "
                                       "motor no los tiene." if bjts else ""),
                            primary="Transformar")
            if v is None:
                return None
            out = {"f": v["f"] or "1 kHz"}
            if v.get("simplificar") == "si":
                out["simplificar"] = True
            if bjts:
                out["modelo_bjt"] = v.get("modelo_bjt") or "pi"
                out["va"] = {r: v[f"va:{r}"] for r in bjts if str(v[f"va:{r}"]).strip()}
                out["rbb"] = {r: v[f"rbb:{r}"] for r in bjts if str(v[f"rbb:{r}"]).strip()}
            return out
        if modo in ("fasores", "pequena_senal"):
            v = prompt_form(self, "Transformar",
                            [("f", "Frecuencia", "1 kHz", "text")],
                            context="Una sola frecuencia para todo el esquema.",
                            primary="Transformar")
            return None if v is None else {"f": v["f"] or "1 kHz"}
        if modo == "laplace":
            dyn = [c.ref for c in circuit.components
                   if c.type.upper() in ("C", "L")]
            fields = [("s", "s (real)", "8", "text")]
            fields += [(f"c:{r}", f"{r} (condición inicial)", "", "text")
                       for r in dyn]
            v = prompt_form(self, "Transformar", fields,
                            context="En s real toda impedancia es una "
                                    "resistencia (s·L, 1/(s·C)): el transformado "
                                    "se dibuja con sus valores exactos y las c.i. "
                                    "como fuentes.",
                            primary="Transformar")
            if v is None:
                return None
            cond = {r: v[f"c:{r}"] for r in dyn if str(v[f"c:{r}"]).strip()}
            return {"s": v["s"] or "8", "condiciones": cond}
        if modo == "laplace_simbolico":
            dyn = [c.ref for c in circuit.components
                   if c.type.upper() in ("C", "L")]
            fields = [(f"c:{r}", f"{r} (condición inicial)", "", "text")
                      for r in dyn]
            v = prompt_form(self, "Transformar", fields,
                            context="Vista simbólica: cada elemento se dibuja "
                                    "con su etiqueta (s*L1, 1/(s*C1), V1/s) y no "
                                    "con un número; las c.i. van como fuentes.",
                            primary="Transformar")
            if v is None:
                return None
            cond = {r: v[f"c:{r}"] for r in dyn if str(v[f"c:{r}"]).strip()}
            return {"condiciones": cond}
        if modo in ("transitorio", "conmutacion"):
            dyn = [c.ref for c in circuit.components
                   if c.type.upper() in ("C", "L")]
            if not dyn:
                show_ui_error(self, ValueError("no hay C ni L que sustituir"), "Transformar")
                return None
            v = prompt_form(self, "Transformar",
                            [(f"c:{r}", f"{r} (condición inicial)", "", "text") for r in dyn],
                            context="Tensión del C o corriente de la L en el instante (p. ej. 3 V, 2 mA).",
                            primary="Transformar")
            if v is None:
                return None
            cond = {r: v[f"c:{r}"] for r in dyn if str(v[f"c:{r}"]).strip()}
            if modo == "conmutacion":
                t = prompt_form(self, "Transformar", [("tramo", "Tramo", "t1", "text")],
                                context="Nombre del tramo tras conmutar.", primary="Transformar")
                if t is None:
                    return None
                return {"condiciones": cond, "tramo": t["tramo"] or "tramo"}
            return {"condiciones": cond}
        if modo == "thevenin":
            choices = [(n, n) for n in sorted(circuit.nets)]
            v = prompt_form(self, "Transformar",
                            [("pos", "Terminal + ", choices, "combo"),
                             ("neg", "Terminal − ", choices, "combo")],
                            context="La red vista como Vth + Rth desde ese puerto.",
                            primary="Transformar")
            return None if v is None else {"polo_a": v["pos"], "polo_b": v["neg"]}
        if modo == "dos_puertos":
            choices = [(n, n) for n in sorted(circuit.nets)]
            v = prompt_form(self, "Transformar",
                            [("a1", "Puerto 1 +", choices, "combo"),
                             ("b1", "Puerto 1 −", choices, "combo"),
                             ("a2", "Puerto 2 +", choices, "combo"),
                             ("b2", "Puerto 2 −", choices, "combo"),
                             ("f", "Frecuencia", "1 kHz", "text"),
                             ("p", "Parámetros", [(x, x) for x in ("z", "y", "h", "g", "abcd")], "combo")],
                            context="Dos puertos: la red como cuatro números.",
                            primary="Transformar")
            if v is None:
                return None
            return {"a1": v["a1"], "b1": v["b1"], "a2": v["a2"], "b2": v["b2"],
                    "f": v["f"] or "1 kHz", "parametros": v["p"]}
        if modo == "diodo_tramos":
            diodos = [c.ref for c in circuit.components
                      if c.type.upper() == "D"]
            if not diodos:
                show_ui_error(self, ValueError("no hay diodos en el circuito"), "Transformar")
                return None
            v = prompt_form(self, "Transformar",
                            [(f"s:{r}", f"{r} (ON/OFF/Vγ)",
                              [("ON", "ON"), ("OFF", "OFF"), ("Vγ", "Vγ")], "combo")
                             for r in diodos],
                            context="Estado supuesto de cada diodo.",
                            primary="Transformar")
            return None if v is None else {"estados": {r: v[f"s:{r}"] for r in diodos}}
        return {}

    def _equivalent(self) -> None:
        """Thevenin and Norton equivalents seen from two nets, straight from the exact engine."""
        if not self.project or not self.circuit_name:
            show_ui_error(self, ValueError("elige un proyecto y un circuito"), "Componente")
            return
        circuit = self.eng.repo.load_circuit(self.project, self.circuit_name)
        nets = sorted(circuit.nets)
        if len(nets) < 2:
            show_ui_error(self, ValueError("el circuito necesita al menos dos nodos"), "Componente")
            return
        choices = [(n, n) for n in nets]
        v = prompt_form(self, "Puerto", [("pos", "Terminal + ", choices, "combo"),
                                         ("neg", "Terminal − ", choices, "combo")],
                        context="Nodos entre los que se ve el equivalente.", primary="Calcular")
        if not v:
            return
        def ambos():
            return (self.eng.one_port(circuit, v["pos"], v["neg"]),
                    self.eng.equivalente_simbolico(self.project, self.circuit_name,
                                                   v["pos"], v["neg"]))
        try:
            r, sim = calcula(self, "Thévenin/Norton", ambos)
        except Exception as e:  # noqa: BLE001 — CI-16 E10 / §19.2: nunca una excepción cruda
            show_ui_error(self, e, "Thévenin/Norton")
            return
        head = f"Puerto {v['pos']} → {v['neg']}"
        if not r.ok:
            reason = r.diagnostics[0] if r.diagnostics else r.status
            rows = [(head, "sin equivalente numérico"), ("Estado", r.status), ("Motivo", reason)]
        else:
            rows = [(head, "Thévenin / Norton"), ("Vth", r.v_th), ("Rth", r.r_th)]
        rows += self._filas_simbolicas(sim)
        if r.ok:
            rows += [("In", r.i_n or "no definida"), ("Rn", r.r_n or "no definida"),
                     ("Vth = In·Rth", ("sí (exacto)" if r.equivalent else "no") if r.i_n else "—"),
                     ("Comprobación con cargas", f"{r.loads_passed}/{r.loads_total}")]
        self.equiv.set_rows(rows)
        self.equiv.show()

    @staticmethod
    def _filas_simbolicas(sim) -> list:
        """Las filas del equivalente simbólico (§4.11): expresión, pasos y contraste."""
        if not sim.ok:
            return [("Equivalente simbólico", f"{sim.estado}: {sim.comprobacion or sim.texto}")]
        expr = sim.texto + (f" = {sim.valor}" if sim.valor else "")
        filas = [("Equivalente simbólico", expr)]
        if sim.pasos:
            filas.append(("Reducción", "\n".join(sim.pasos)))
        filas.append(("Contraste (motor exacto)", sim.comprobacion))
        return filas

    def _laplace(self) -> None:
        """La tensión de un nodo en el tiempo, del circuito transformado (§4.8).

        Pide el nodo y las condiciones iniciales (a mano o del régimen
        permanente anterior) y muestra `V(s)`, los polos, `x(t)`, los teoremas
        de valor inicial/final, los pasos y el sello. El servicio declara lo que
        no cubre; la vista no inventa nada.
        """
        if not self.project or not self.circuit_name:
            show_ui_error(self, ValueError("elige un proyecto y un circuito"), "Laplace")
            return
        circuit = self.eng.repo.load_circuit(self.project, self.circuit_name)
        nets = sorted(circuit.nets)
        if not nets:
            show_ui_error(self, ValueError("el circuito no tiene nodos"), "Laplace")
            return
        choices = [(n, n) for n in nets]
        v = prompt_form(self, "Laplace",
                        [("nodo", "Nodo (su tensión)", choices, "combo"),
                         ("previo", "Condiciones iniciales",
                          [("Reposo: todas a cero", "no"),
                           ("Del régimen permanente anterior", "si")], "combo"),
                         ("condiciones", "A mano: C1=5; L1=3", "", "text")],
                        context="La tensión del nodo en el tiempo: V(s), los polos y x(t). "
                                "Lo que no se cubra se declara, no se aproxima.",
                        primary="Resolver")
        if not v:
            return
        try:
            iniciales = self._condiciones(v["condiciones"], v["previo"] == "si")
            r = calcula(self, "Laplace", self.eng.respuesta_laplace, self.project,
                        self.circuit_name, v["nodo"], condiciones=iniciales,
                        previo=(v["previo"] == "si"))
        except Exception as e:
            ui = show_ui_error(self, e, "Laplace")
            self._set_state(UiState.ERROR, f"ERROR {ui.error_code}")
            return
        self.en_s.set_rows(self._filas_laplace(r))
        self.en_s.show()
        self._set_state(UiState.SUCCESS, "ÉXITO" if r.ok else "AVISO")

    @staticmethod
    def _condiciones(texto: str, previo: bool) -> dict | None:
        """`C1=5; L1=3` → `{ref: Fraction}`; `None` = que las ponga el servicio."""
        if previo:  # del régimen permanente anterior: lo mide el servicio
            return None
        out = {}
        for parte in (texto or "").split(";"):
            if "=" not in parte:
                continue
            ref, _, val = parte.partition("=")
            out[ref.strip()] = Fraction(val.strip().replace(",", "."))
        return out

    @staticmethod
    def _filas_laplace(r) -> list:
        """Las filas de la vista en s (§4.8): V(s), polos, x(t), teoremas, pasos y sello."""
        head = f"V({r.nodo}, s) y x(t)"
        if not r.ok:
            return [(head, r.estado), ("Motivo", r.motivo or "—")]
        filas = [(head, r.vs_texto)]
        if r.polos:
            filas.append(("Polos", r.polos))
        filas.append(("x(t)", r.xt_texto))
        filas.append(("x(0⁺) y x(∞)",
                      f"{r.inicial or '—'} y {r.final or 'no definido'}"))
        if r.pasos:
            filas.append(("Pasos", "\n".join(r.pasos)))
        if r.comprobacion:
            filas.append(("Comprobación", r.comprobacion))
        if r.sello:
            filas.append(("Sello", r.sello))
        return filas

    def _transferencia(self) -> None:
        """`H(s) = V_salida/V_entrada` de un divisor, en símbolos (§4.12)."""
        if not self.project or not self.circuit_name:
            show_ui_error(self, ValueError("elige un proyecto y un circuito"), "H(s)")
            return
        circuit = self.eng.repo.load_circuit(self.project, self.circuit_name)
        choices = [(n, n) for n in sorted(circuit.nets)]
        v = prompt_form(self, "H(s)",
                        [("entrada", "Entrada (V_entrada)", choices, "combo"),
                         ("salida", "Salida (V_salida)", choices, "combo"),
                         ("comun", "Común (referencia)", choices, "combo")],
                        context="H(s) = V_salida / V_entrada de un divisor, con los valores "
                                "en símbolos y el contraste del motor exacto.",
                        primary="Calcular")
        if not v:
            return
        try:
            sim = calcula(self, "H(s)", self.eng.funcion_transferencia, self.project,
                          self.circuit_name, v["entrada"], v["salida"], v["comun"])
        except Exception as e:
            ui = show_ui_error(self, e, "H(s)")
            self._set_state(UiState.ERROR, f"ERROR {ui.error_code}")
            return
        self.en_s.set_rows(self._filas_hs(sim, v["entrada"], v["salida"]))
        self.en_s.show()
        self._set_state(UiState.SUCCESS, "ÉXITO" if sim.ok else "AVISO")

    @staticmethod
    def _filas_hs(sim, entrada: str, salida: str) -> list:
        """Las filas de la función de transferencia (§4.12)."""
        head = f"H(s): {entrada} → {salida}"
        if not sim.ok:
            return [(head, f"{sim.estado}: {sim.comprobacion or sim.texto}")]
        expr = sim.texto + (f" = {sim.valor}" if sim.valor else "")
        filas = [(head, expr)]
        if sim.pasos:
            filas.append(("Reducción", "\n".join(sim.pasos)))
        filas.append(("Contraste (motor exacto)", sim.comprobacion))
        return filas

    def _contraste_frecuencia(self) -> None:
        """`H(s)` del divisor en `s = jω`, contra el motor de CA (§4.12).

        Pide la entrada, la salida, el común y la frecuencia, y muestra
        `|H(jω)|∠φ` con el veredicto del contraste frente al MNA complejo del
        motor. El servicio declara lo que no cubre; la vista no inventa nada.
        """
        if not self.project or not self.circuit_name:
            show_ui_error(self, ValueError("elige un proyecto y un circuito"), "H(jω)")
            return
        circuit = self.eng.repo.load_circuit(self.project, self.circuit_name)
        choices = [(n, n) for n in sorted(circuit.nets)]
        v = prompt_form(self, "H(jω)",
                        [("entrada", "Entrada (V_entrada)", choices, "combo"),
                         ("salida", "Salida (V_salida)", choices, "combo"),
                         ("comun", "Común (referencia)", choices, "combo"),
                         ("frecuencia", "Frecuencia (p. ej. 1 kHz)", "1 kHz", "text")],
                        context="H(s) en s = jω: la magnitud y la fase del divisor, "
                                "contrastadas con el motor de CA. Lo que no se cubra "
                                "se declara, no se aproxima.",
                        primary="Contrastar")
        if not v:
            return
        try:
            sim = calcula(self, "H(jω)", self.eng.contraste_frecuencia, self.project,
                          self.circuit_name, v["entrada"], v["salida"], v["comun"],
                          v["frecuencia"])
        except Exception as e:
            ui = show_ui_error(self, e, "H(jω)")
            self._set_state(UiState.ERROR, f"ERROR {ui.error_code}")
            return
        self.en_s.set_rows(self._filas_jw(sim, v["entrada"], v["salida"], v["frecuencia"]))
        self.en_s.show()
        self._set_state(UiState.SUCCESS, "ÉXITO" if sim.ok else "AVISO")

    @staticmethod
    def _filas_jw(sim, entrada: str, salida: str, frecuencia: str) -> list:
        """Las filas del contraste a `s = jω` (§4.12)."""
        head = f"H(jω): {entrada} → {salida} @ {frecuencia}"
        if not sim.ok:
            return [(head, f"{sim.estado}: {sim.comprobacion or sim.texto}")]
        filas = [(head, sim.texto)]
        if sim.valor:
            filas.append(("|H(jω)|∠φ", sim.valor))
        filas.append(("Contraste (motor de CA)", sim.comprobacion))
        return filas

    def _barrido_frecuencia(self) -> None:
        """Barre `|H(jω)|∠φ` de `H(s)` sobre un grid logarítmico (§4.12, ola 15).

        Pide entrada, salida, común y el grid (desde, puntos por década, décadas),
        y muestra `|H(jω)|∠φ` en cada frecuencia con el veredicto del contraste
        frente al motor de CA. Reutiliza el mismo contraste que «H(jω)…»; lo que
        el servicio declare se muestra tal cual.
        """
        if not self.project or not self.circuit_name:
            show_ui_error(self, ValueError("elige un proyecto y un circuito"), "Barrido")
            return
        circuit = self.eng.repo.load_circuit(self.project, self.circuit_name)
        choices = [(n, n) for n in sorted(circuit.nets)]
        v = prompt_form(self, "Barrido",
                        [("entrada", "Entrada (V_entrada)", choices, "combo"),
                         ("salida", "Salida (V_salida)", choices, "combo"),
                         ("comun", "Común (referencia)", choices, "combo"),
                         ("desde", "Desde (p. ej. 1 Hz)", "10 Hz", "text"),
                         ("por_decada", "Puntos por década", "10", "text"),
                         ("decadas", "Décadas", "3", "text")],
                        context="Barre |H(jω)|∠φ de H(s) sobre un grid logarítmico, "
                                "contrastado punto a punto con el motor de CA. Lo que "
                                "no se cubra se declara, no se aproxima.",
                        primary="Barrer")
        if not v:
            return
        try:
            sim = calcula(self, "Barrido", self.eng.barrido_frecuencia, self.project,
                          self.circuit_name, v["entrada"], v["salida"], v["comun"],
                          v["desde"], v["por_decada"], v["decadas"])
        except Exception as e:
            ui = show_ui_error(self, e, "Barrido")
            self._set_state(UiState.ERROR, f"ERROR {ui.error_code}")
            return
        self.en_s.set_rows(self._filas_barrido(sim, v["entrada"], v["salida"]))
        self.en_s.show()
        self._set_state(UiState.SUCCESS, "ÉXITO" if sim.ok else "AVISO")

    @staticmethod
    def _filas_barrido(sim, entrada: str, salida: str) -> list:
        """Las filas del barrido a `s = jω` (§4.12): una por frecuencia."""
        head = f"Barrido: {entrada} → {salida} | H(s) = {sim.h_texto}"
        if not sim.puntos:
            return [(head, f"{sim.estado}: {sim.comprobacion}")]
        filas = [(head, f"{len(sim.puntos)} puntos")]
        filas.extend((f, valor) for f, valor, _ok in sim.puntos)
        filas.append(("Contraste (motor de CA)", sim.comprobacion))
        return filas

    def _select_circuit(self) -> None:
        i = self.circuits.currentRow()
        self.circuit_name = self._cnames[i] if 0 <= i < len(self._cnames) else None
        self._ruta = []
        self._bloques = (self.eng.load_bloques(self.project, self.circuit_name)
                         if self.project and self.circuit_name else {})
        self._sync_actions()
        self._refresh_detail()

    # -- views ------------------------------------------------------------------------------------
    def _show_view(self) -> None:
        if self.btn_view_control.isChecked():
            self.view_stack.setCurrentWidget(self.control)
        elif not (self.project and self.circuit_name):
            self.view_stack.setCurrentWidget(self.empty)
        elif self.btn_view_netlist.isChecked():
            self.view_stack.setCurrentWidget(self.detail)
        elif self.btn_view_components.isChecked():
            self.view_stack.setCurrentWidget(self.components_table)
        elif self.btn_view_transform.isChecked():
            self.view_stack.setCurrentWidget(self.transform)
            self._refresh_transform()
        else:
            self.view_stack.setCurrentWidget(self.schematic)

    def _empty_state(self) -> None:
        self.empty.set_action()
        if not self._pnames:
            self.empty.set("Aún no hay proyectos", "Crea un proyecto para empezar a construir circuitos.")
            self.empty.set_action("Nuevo proyecto", self._new_project)
        elif not self.project:
            self.empty.set("Elige un proyecto", "Elige un proyecto a la izquierda para ver sus circuitos.")
        elif not self._cnames:
            self.empty.set("Este proyecto no tiene circuitos", "Crea un circuito y añade componentes.")
            self.empty.set_action("Nuevo circuito", self._new_circuit)
        else:
            self.empty.set("Elige un circuito", "Elige un circuito para ver sus componentes y su netlist.")

    def _refresh_detail(self, keep_view: bool = False) -> None:
        self.calc_table.setRowCount(0)
        self.last_calc.hide()
        self.equiv.hide()
        self.en_s.hide()
        self._keep_view = keep_view
        if not self.project or not self.circuit_name:
            self._empty_state()
            self.schematic.canvas.set_circuit(None)
            self.components_table.setRowCount(0)
            self.detail.clear()
            self.facts.set_rows([("Proyecto", self.project or "—")])
            self.status.setText(self.project or "Sin proyecto")
            self._show_view()
            if self.project:
                self._fill_calculations()
            return
        circuit = self._view_circuit()
        if circuit is None:
            circuit = self.eng.repo.load_circuit(self.project, self.circuit_name)
        warnings = self.eng.circuit_warnings(circuit)
        rows = [("Circuito", " / ".join([self.circuit_name, *self._ruta])),
                ("Componentes", str(len(circuit.components))),
                ("Nodos", ", ".join(sorted(circuit.nets)) or "—"),
                ("Topología", "; ".join(warnings) or "correcta")]
        from academic_core.application.plazo import ejecuta_con_plazo
        from academic_core.domain.circuits.circuits.sim_control import (
            SimulacionTiempoAgotado as _TiempoAgotado,
        )
        try:
            # CI-16 E10: corre en el hilo de la interfaz al elegir un circuito; con plazo para
            # que una red patológica no la congele (lo que no llega se dice, no se espera)
            plan = ejecuta_con_plazo(self.eng.analyze_circuit, circuit,
                                     plazo_s=PLAZO_CLASIFICACION_S)
            topos = [t.topology.value for t in plan.recognized_topologies]
            rows += [("Estructura", plan.classification),
                     ("Reconocido", ", ".join(topos) or "none"),
                     ("Análisis principal", plan.primary_analysis.value if plan.primary_analysis else "none")]
        except _TiempoAgotado:
            rows.append(("Estructura", f"no disponible: la clasificación tardaba más de "
                                       f"{PLAZO_CLASIFICACION_S:g} s".replace(".", ",")))
        except Exception as e:
            from academic_core.errors import to_ui_error
            rows.append(("Estructura", f"no disponible ({to_ui_error(e).error_code})"))
        self.facts.set_rows(rows)
        self._fill_components(circuit)
        self._fill_drc(circuit)
        self.schematic.canvas.set_circuit(circuit, fit=not keep_view)
        self.detail.setPlainText(circuit.to_netlist().rstrip())
        self._fill_calculations()
        self._sync_edit_actions()
        self.status.setText(f"{self.project} / " + " / ".join([self.circuit_name, *self._ruta]))
        self._show_view()

    def _fill_drc(self, circuit) -> None:
        """Live DRC under the results: the domain rule set, shown as found."""
        tk = current_tokens()
        hallazgos = E.drc(circuit)
        self.drc.clear()
        for h in hallazgos:
            item = QListWidgetItem(h.linea())
            item.setForeground(QColor(tk.error_ink if h.severidad == "error" else tk.warning_ink))
            item.setToolTip(h.motivo)
            self.drc.addItem(item)
        errores = sum(1 for h in hallazgos if h.severidad == "error")
        avisos = sum(1 for h in hallazgos if h.severidad == "aviso")
        self.drc.setAccessibleDescription(f"{errores} errores, {avisos} avisos")
        self.drc.set_hint(f"{errores} errores y {avisos} avisos" if hallazgos
                          else "Sin hallazgos del DRC: la red está limpia.")

    def _fill_components(self, circuit) -> None:
        comps = sorted(circuit.components, key=lambda c: c.ref.upper())
        self.components_table.setRowCount(len(comps))
        for r, c in enumerate(comps):
            pins = ", ".join(f"{p}={n}" for p, n in c.pins.items())
            for col, text in enumerate((c.ref.upper(), c.type.upper(),
                                        c.value.compact() if c.value else
                                        (str(c.parameters.get("polarity", "modelo")) if c.parameters else "—"),
                                        pins)):
                self.components_table.setItem(r, col, QTableWidgetItem(text))

    def _fill_calculations(self) -> None:
        calcs = self.eng.repo.calculations_of(self.project)[-10:]
        self.calc_table.setRowCount(len(calcs))
        for r, c in enumerate(calcs):
            for col, text in enumerate((c["name"], str(c["value"]), c["unit"], c["digest"][:8])):
                self.calc_table.setItem(r, col, QTableWidgetItem(text))

    # -- calculations ------------------------------------------------------------------------------
    def _calculate(self) -> None:
        v = prompt_form(self, "Calculate",
                        [("equation", "Ecuación (I = V / R)", "I = V / R", "text"),
                         ("inputs", "Datos (V=5 V; R=1 kohm)", "V=5 V; R=1 kohm", "text"),
                         ("name", "Nombre", "", "text")])
        if not v:
            return
        self._set_state(UiState.RUNNING, "EJECUTANDO…")
        try:
            inputs = dict(p.split("=", 1) for p in v["inputs"].split(";") if "=" in p)
            inputs = {k.strip(): val.strip() for k, val in inputs.items()}
            result = calcula(self, "Calcular", self.eng.calculate, inputs, v["equation"],
                             project=self.project or "", name=v["name"])
        except Exception as e:
            ui = show_ui_error(self, e, "Calcular")
            self._set_state(UiState.ERROR, f"ERROR {ui.error_code}")
            return
        self._refresh_detail()
        self.last_calc.set_value(result.short())
        self.last_calc.setToolTip(f"digest {result.digest}")
        self.last_calc.show()
        self._set_state(UiState.SUCCESS, "ÉXITO")

    def _backend_status(self) -> None:
        self.backend_label.setText("Motores: " + " · ".join(self.eng.backend_status_lines()))
