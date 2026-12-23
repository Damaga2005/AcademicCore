"""AcademicMainWindow (Phase 4): tree navigation + subject workspace.

Uses ONLY the application facade (AcademicApp) + domain. No repositories,
no SQLite, no CAS imports here — enforced by architecture tests.
Tabs: Overview · Activities · Grades · Planning · Resources.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QImage, QKeySequence, QPalette, QShortcut, QTextDocument
from PySide6.QtWidgets import (
    QDockWidget, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QTextBrowser,
    QListWidgetItem, QMainWindow, QPushButton, QTabWidget,
    QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from academic_core import __version__
from academic_core import startup_profile as profile
from academic_core.application.ingest_batch import import_files, import_folder
from academic_core.application.library_preview import PageViewer, preview_html
from academic_core.application.library_view import entries, original_file
from academic_core.ui import motion, routes
from academic_core.ui import dialogs
from academic_core.ui.errors import show_ui_error
from academic_core.ui.dialogs import confirm, prompt_form
from academic_core.ui.shell import NavTree, TopBar
from academic_core.ui.workspace import PageHeader
from academic_core.ui.workers import ServiceWorker
from academic_core.ui.state_store import push_recent_route, shell_settings  # noqa: F401 (re-export)
from academic_core.ui.theme import apply_saved_theme, apply_theme, save_mode
from academic_core.ui import theme as _theme


LEVELS = ("university", "degree", "year", "term", "subject")


class _PaginaDiferida(QWidget):
    """Construye la página la primera vez que se muestra: el motor de matemáticas
    tarda segundos en cargar y no tiene por qué pagarse al arrancar."""

    construida = Signal(QWidget)  # la página recién creada

    def __init__(self, fabrica, parent=None):
        super().__init__(parent)
        self._fabrica = fabrica
        self.pagina: QWidget | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

    def showEvent(self, event) -> None:  # noqa: N802 — Qt override
        if self.pagina is None:
            self.pagina = self._fabrica()
            self.layout().addWidget(self.pagina)
            self.construida.emit(self.pagina)
        super().showEvent(event)

    @property
    def page_header(self):
        """El ``PageHeader`` propio de la página, una vez construida (spec §6.4)."""
        return getattr(self.pagina, "page_header", None)


class AcademicMainWindow(QMainWindow):
    # Las tres páginas que más tardan en crearse (Circuitos, Aeroespacial y Lógica
    # digital) se construyen al primer acceso: al navegar o al pedirlas por nombre.
    @property
    def engineering_panel(self):
        return self._pagina_pesada("circuits")

    @property
    def aerospace_panel(self):
        return self._pagina_pesada("aerospace")

    @property
    def logic_analyzer_panel(self):
        return self._pagina_pesada("digital")

    @property
    def enlace_proyecto(self):
        """Enlace simulación ↔ editor; existe en cuanto existe la página de Circuitos."""
        self._pagina_pesada("circuits")
        return self._enlace

    def _pagina_pesada(self, clave: str):
        if clave in self._hechas:
            return self._hechas[clave]
        hueco, fabrica = self._huecos[clave]
        pagina = fabrica()
        del self._huecos[clave]
        self._hechas[clave] = pagina
        i = self.tabs.indexOf(hueco)
        self.tabs.insertTab(i, pagina, self.tabs.tabText(i))
        self.tabs.removeTab(i + 1)
        hueco.deleteLater()
        self._conecta_pagina_pesada(clave, pagina)
        return pagina

    def _conecta_pagina_pesada(self, clave: str, pagina) -> None:
        """Lo que la ventana hace con las demás páginas al arrancar, para una tardía."""
        self._pages[clave] = pagina
        pagina.setProperty("density", "compact")
        pagina.installEventFilter(self)
        cabecera = getattr(pagina, "page_header", None)
        if isinstance(cabecera, PageHeader):
            cabecera.crumb_clicked.connect(self.navigate_to)
        if clave == "circuits":
            cabecera.add_overflow(self._accion_modulos)
            from academic_core.ui.enlace_proyecto import EnlaceProyecto
            self._enlace = EnlaceProyecto(self.simulation_panel, pagina, self)

    CONTEXT_PX = 260  # «Árbol académico» panel (248, spec §6.5) + its 12 px left margin
    def __init__(self, app):
        super().__init__()
        self.app = app  # AcademicApp facade
        self.setWindowTitle(f"Academic Core (v{__version__})")
        from academic_core.ui import windows
        windows.fit_to_screen(self)
        icon = windows.app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)

        # -- left: hierarchy tree ------------------------------------------------
        self.tree = QTreeWidget()
        self.tree.setHeaderLabel("Árbol académico")
        self.tree.setObjectName("SidebarTree")
        self.tree.setAccessibleName("Árbol académico")
        self.tree.setHeaderHidden(True)  # the panel header carries the title (spec §6.5)
        # D3 / spec §6.5: a «Árbol académico» panel whose header holds «Añadir nivel…» and
        # «Eliminar» as icons; «Crear asignatura…» is the primary of the subject header.
        from academic_core.ui.workspace import Panel as _Panel, icon_for
        self.tree_panel = _Panel("Árbol académico")
        self.btn_add = QPushButton("Añadir…")
        self.btn_del = QPushButton("Eliminar")
        hidden_row = QHBoxLayout()  # the original buttons, hidden: the icons click them
        hidden_row.addWidget(self.btn_add)
        hidden_row.addWidget(self.btn_del)
        self.icon_add = icon_for(self.btn_add, "Añadir nivel…", "plus")
        self.icon_del = icon_for(self.btn_del, "Eliminar", "trash-2")
        self.tree_panel.actions.addWidget(self.icon_add)
        self.tree_panel.actions.addWidget(self.icon_del)
        self.tree_panel.add(self.tree, 1)
        self.tree_panel.body.addLayout(hidden_row)
        self.btn_create_subject = QPushButton("Crear asignatura…")
        self.btn_create_subject.setAccessibleName("Crear asignatura")
        self.btn_create_subject.setProperty("class", "primary")
        left = QVBoxLayout()
        left.addWidget(self.tree_panel)
        left_w = QWidget()
        left_w.setObjectName("Sidebar")
        left_w.setLayout(left)
        left_w.setFixedWidth(300)

        # -- center tabs ------------------------------------------------------------
        self.tabs = QTabWidget()
        from academic_core.ui.subject_views import ActivitiesView, GradesView, OverviewView, PlanningView
        self.tab_overview = OverviewView()
        from academic_core.ui.subjects_view import SubjectsView
        self.subjects_panel = SubjectsView(app.queries)
        self.subjects_panel.open_subject.connect(self._open_subject)
        self.subjects_panel.change_course.connect(self._change_subject_course)
        self.tabs.addTab(self.subjects_panel, "Asignaturas")
        self.tab_activities = ActivitiesView()
        self.tab_grades = GradesView()
        self.tab_planning = PlanningView()
        self.tab_overview.open_sessions.connect(lambda: self.navigate_to("practice/sessions"))
        self.tabs.addTab(self.tab_overview, "Resumen")
        self.tabs.addTab(self.tab_activities, "Actividades")
        self.tabs.addTab(self.tab_grades, "Notas")
        self.tabs.addTab(self.tab_planning, "Planificación")
        from academic_core.ui.workspace import EmptyState, KeyValueList, Panel
        res_tab = QWidget()
        res_layout = QVBoxLayout(res_tab)
        res_layout.setContentsMargins(0, 0, 0, 0)
        res_layout.setSpacing(12)
        res_row = QHBoxLayout()
        self.res_search = QLineEdit()
        self.res_search.setPlaceholderText("Buscar recursos…")
        self.res_search.setAccessibleName("Buscar recursos")
        self.res_search.setClearButtonEnabled(True)
        self.btn_res_import = QPushButton("Importar archivo…")
        self.btn_res_reindex = QPushButton("Reindexar")
        self.btn_res_build = QPushButton("Generar documento")
        self.btn_res_folder = QPushButton("Importar carpeta…")
        self.btn_res_scans = QPushButton("Leer PDF escaneados")
        self.btn_res_export_md = QPushButton("Exportar MD")
        self.btn_res_export_html = QPushButton("Exportar HTML")
        self.btn_res_export_docx = QPushButton("Exportar Word")
        self.btn_res_export_pdf = QPushButton("Exportar PDF")
        # PageHeader (spec §8.1): P «Importar archivo…», S «Reindexar»; «…»: Generar
        # documento, Exportar MD, Exportar HTML (botones ocultos que las acciones pulsan).
        res_header = PageHeader()
        res_header.set_primary(self.btn_res_import)
        res_header.add_secondary(self.btn_res_reindex)
        for b in (self.btn_res_folder, self.btn_res_scans, self.btn_res_build, self.btn_res_export_md, self.btn_res_export_html, self.btn_res_export_docx, self.btn_res_export_pdf):
            res_row.addWidget(b)
            res_header.add_overflow_button(b)
        res_header.layout().setContentsMargins(12, 12, 12, 0)
        res_layout.addWidget(res_header)
        res_layout.addWidget(self.res_search)
        res_layout.addLayout(res_row)
        self.stirling_label = QLabel("Exportación a PDF: motor integrado")
        self.stirling_label.setObjectName("CardStatus")
        res_layout.addWidget(self.stirling_label)
        res_body = QHBoxLayout()
        res_body.setSpacing(12)
        list_panel = Panel("Recursos")
        self.res_list = QListWidget()
        self.res_list.setAccessibleName("Recursos")
        self.res_list.setWordWrap(True)
        self.res_list.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.res_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.res_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.res_list.setSpacing(2)
        list_panel.setMinimumWidth(280)
        self.res_empty = EmptyState("Aún no hay recursos", "Importa un archivo para empezar tu biblioteca.")
        self.res_empty.set_action("Importar archivo…", lambda: self._import_resource())
        list_panel.add(self.res_list, 1)
        list_panel.add(self.res_empty, 1)
        detail_panel = Panel("Vista previa")
        self.btn_res_open = QPushButton("Abrir original")
        self.btn_res_open.setEnabled(False)
        self.btn_res_page = QPushButton("Ver página")
        self.btn_res_page.setCheckable(True)
        self.btn_res_prev = QPushButton("◀")
        self.btn_res_prev.setAccessibleName("Página anterior")
        self.btn_res_next = QPushButton("▶")
        self.btn_res_next.setAccessibleName("Página siguiente")
        self.lbl_res_page = QLabel("")
        for widget in (self.btn_res_prev, self.lbl_res_page, self.btn_res_next, self.btn_res_page):
            detail_panel.actions.addWidget(widget)
        detail_panel.actions.addWidget(self.btn_res_open)
        self._viewer = None
        self._page_number = 0
        self.res_detail = QTextBrowser()
        self.res_detail.setAccessibleName("Vista previa del recurso")
        self.res_detail.setOpenLinks(False)
        detail_panel.add(self.res_detail, 1)
        res_body.addWidget(list_panel, 2)
        res_body.addWidget(detail_panel, 3)
        res_layout.addLayout(res_body, 1)
        self.tabs.addTab(res_tab, "Recursos")
        self.resources_panel = res_tab
        res_tab.page_header = res_header
        from academic_core.ui.authoring import AuthoringPanel
        self.authoring_panel = AuthoringPanel(app)
        self.tabs.addTab(self.authoring_panel, "Autoría")
        def _circuitos():
            from academic_core.ui.circuits import EngineeringPanel
            return EngineeringPanel(app)

        def _aeroespacial():
            from academic_core.ui.aerospace import OrbitPanel
            return OrbitPanel(app)  # its own page (spec visual-shell §8.0.1)

        def _digital():
            from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
            return LogicAnalyzerPanel(app)

        self._hechas: dict[str, QWidget] = {}
        self._huecos = {"circuits": (QWidget(), _circuitos),
                        "aerospace": (QWidget(), _aeroespacial),
                        "digital": (QWidget(), _digital)}
        self.tabs.addTab(self._huecos["circuits"][0], "Circuitos electrónicos")
        self.tabs.addTab(self._huecos["aerospace"][0], "Aeroespacial")
        # -- F15 tabs (dashboard first, then vertical slices) ---------------
        from academic_core.ui.dashboard import DashboardPanel
        from academic_core.ui.exercises import ExercisePanel
        from academic_core.ui.simulation import SimulationPanel
        from academic_core.ui.virtual_lab import VirtualLabPanel
        self.dashboard_panel = DashboardPanel(app)
        self.exercise_panel = ExercisePanel(app)
        self.simulation_panel = SimulationPanel(app)
        self.virtual_lab_panel = VirtualLabPanel(app)
        self.tabs.insertTab(0, self.dashboard_panel, "Panel")
        self.tabs.addTab(self.exercise_panel, "Ejercicios")
        from academic_core.ui.practice import MasteryPanel, PlanPanel, SessionsPanel
        # F9-F12, one page per route (spec visual-shell §8.0.2)
        self.sessions_panel = SessionsPanel(app)
        self.plan_panel = PlanPanel(app)
        self.mastery_panel = MasteryPanel(app)
        self.tabs.addTab(self.sessions_panel, "Sesiones")
        self.tabs.addTab(self.plan_panel, "Plan")
        self.tabs.addTab(self.mastery_panel, "Dominio")
        self.plan_panel.practice_requested.connect(self._practice_plan)
        self.sessions_panel.attempt_submitted.connect(self.mastery_panel.refresh)
        self.sessions_panel.attempt_submitted.connect(self.plan_panel.refresh)
        self.tabs.addTab(self.simulation_panel, "Simulación")
        self.tabs.addTab(self.virtual_lab_panel, "Laboratorio virtual")
        self.tabs.addTab(self._huecos["digital"][0], "Analizador lógico")
        profile.mark("window:paneles")

        def _math_lab():
            from academic_core.ui.math_lab import MathLabPanel
            return MathLabPanel(app)
        self.math_panel = _PaginaDiferida(_math_lab)  # MATH_LAB §9
        self.tabs.addTab(self.math_panel, "Matemáticas")

        def _physics_lab():
            from academic_core.ui.physics_lab import PhysicsLabPanel
            return PhysicsLabPanel(app)
        self.physics_panel = _PaginaDiferida(_physics_lab)  # PHYSICS_LAB
        self.tabs.addTab(self.physics_panel, "Física")

        def _signals_lab():
            from academic_core.ui.signals_lab import SignalsLabPanel
            return SignalsLabPanel(getattr(app, "signals", None))
        self.signals_panel = _PaginaDiferida(_signals_lab)  # SIGNALS_LAB
        self.tabs.addTab(self.signals_panel, "Señales")
        self.dashboard_panel.navigate.connect(self._navigate)
        config_tab = QWidget()
        config_outer = QVBoxLayout(config_tab)
        config_outer.setContentsMargins(0, 0, 0, 0)
        config_col = QWidget()
        config_col.setMaximumWidth(720)
        config_layout = QVBoxLayout(config_col)
        config_layout.setContentsMargins(0, 0, 0, 0)
        config_layout.setSpacing(12)
        config_outer.addWidget(config_col, 0, Qt.AlignmentFlag.AlignLeft)
        config_outer.addStretch(1)
        self.config_label = QLabel()
        self.config_label.setWordWrap(True)
        self.config_label.setObjectName("CardStatus")
        self.config_label.setToolTip("Limitaciones y componentes opcionales")
        from PySide6.QtWidgets import QComboBox
        look_panel = Panel("Apariencia")
        self._data_panel = Panel("Datos")
        about_panel = Panel("Acerca de")
        self.about_list = KeyValueList()
        about_panel.add(self.about_list)
        diag_panel = Panel("Diagnóstico")
        diag_panel.add(self.config_label)
        # spec §6.6/§8.4: the session log, which left the hidden «Ver» menu, is reachable here too
        self.btn_session_info = QPushButton("Información de la sesión")
        self.btn_session_info.setToolTip("Muestra el registro de la sesión")
        self.btn_session_info.clicked.connect(lambda: self.session_dock.setVisible(True))
        diag_row = QHBoxLayout()
        diag_row.addWidget(self.btn_session_info)
        diag_row.addStretch(1)
        diag_panel.body.addLayout(diag_row)
        self.appearance_box = QComboBox()
        self.appearance_box.setAccessibleName("Apariencia")
        self.appearance_box.setFixedWidth(220)
        self.appearance_box.addItems(["Seguir el sistema", "Claro", "Oscuro"])
        self.appearance_box.setCurrentText(
            {"system": "Seguir el sistema", "light": "Claro", "dark": "Oscuro"}.get(
                self._appearance_mode(), "Seguir el sistema"))
        self.appearance_box.currentTextChanged.connect(
            lambda t: self._set_appearance(
                {"Seguir el sistema": "system", "Claro": "light"}.get(t, "dark")))
        look_row = QHBoxLayout()
        look_row.addWidget(self.appearance_box)
        # CI-16 A10: alto contraste y colores de series aptos para daltonismo (apagados por defecto)
        from PySide6.QtWidgets import QCheckBox
        from academic_core.ui.theme import ajustes_guardados
        _modo, contraste, vision = ajustes_guardados()
        self.contrast_box = QCheckBox("Alto contraste")
        self.contrast_box.setAccessibleName("Alto contraste")
        self.contrast_box.setToolTip("Fondo blanco o negro puro, texto a 7:1 o más y bordes visibles")
        self.contrast_box.setChecked(contraste == "high")
        self.contrast_box.toggled.connect(lambda on: self._set_accessibility(contrast="high" if on else "normal"))
        self.vision_box = QComboBox()
        self.vision_box.setAccessibleName("Colores de las series")
        self.vision_box.addItem("Colores estándar", "normal")
        self.vision_box.addItem("Aptos para daltonismo", "daltonismo")
        self.vision_box.setToolTip("Colores de gráficas que se distinguen con protanopía, "
                                   "deuteranopía y tritanopía")
        self.vision_box.setCurrentIndex(1 if vision == "daltonismo" else 0)
        self.vision_box.currentIndexChanged.connect(
            lambda _i: self._set_accessibility(vision=self.vision_box.currentData()))
        look_row.addWidget(self.contrast_box)
        look_row.addWidget(self.vision_box)
        look_row.addStretch(1)
        look_panel.body.addLayout(look_row)
        look_hint = QLabel("«Seguir el sistema» usa el ajuste claro u oscuro de Windows.")
        look_hint.setObjectName("CardStatus")
        look_panel.add(look_hint)
        # DL-13: idioma de la página «Lógica digital» (la única con catálogo de idiomas)
        from academic_core.ui import textos_digital as _TXD
        self.idioma_digital_box = QComboBox()
        self.idioma_digital_box.setAccessibleName("Idioma de la página Lógica digital")
        self.idioma_digital_box.setToolTip("Idioma de la página Lógica digital; se aplica al volver "
                                           "a abrir la aplicación")
        for cod, nombre in _TXD.NOMBRES_IDIOMA.items():
            if cod in _TXD.TEXTOS and not _TXD.faltan(cod):
                self.idioma_digital_box.addItem(nombre, cod)
        i = self.idioma_digital_box.findData(_TXD.idioma_guardado() or "es")
        self.idioma_digital_box.setCurrentIndex(max(i, 0))
        self.idioma_digital_box.currentIndexChanged.connect(
            lambda _i: _TXD.guardar_idioma(self.idioma_digital_box.currentData()))
        idioma_row = QHBoxLayout()
        idioma_label = QLabel("Idioma de «Lógica digital»")
        idioma_label.setBuddy(self.idioma_digital_box)
        idioma_row.addWidget(idioma_label)
        idioma_row.addWidget(self.idioma_digital_box)
        idioma_row.addStretch(1)
        look_panel.body.addLayout(idioma_row)
        idioma_hint = QLabel("Se aplica al volver a abrir la aplicación. La variable de entorno "
                             "ACORE_IDIOMA_DIGITAL, si está puesta, manda sobre este ajuste.")
        idioma_hint.setObjectName("CardStatus")
        idioma_hint.setWordWrap(True)
        look_panel.add(idioma_hint)
        self.data_label = QLabel()
        self.data_label.setWordWrap(True)
        self.data_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._data_panel.add(self.data_label)
        self.btn_open_data = QPushButton("Abrir carpeta de datos")
        self.btn_open_data.clicked.connect(self._open_data_folder)
        for panel in (look_panel, self._data_panel, about_panel, diag_panel):
            config_layout.addWidget(panel)
        about_panel.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        diag_panel.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._settings_sections = {"appearance": (look_panel, self.appearance_box),
                                   "data": (self._data_panel, self.btn_open_data),
                                   "about": (about_panel, None), "diagnostics": (diag_panel, None)}
        config_tab.focus_section = self.focus_settings_section  # spec §6.3 SettingsPanel.focus_section
        self.tabs.addTab(config_tab, "Ajustes")
        self.settings_panel = config_tab
        self._refresh_config()

        # IA §5.3: one "New" menu + the primary grade action, instead of five
        # always-visible buttons. Actions keep the old attribute names.
        from PySide6.QtWidgets import QMenu
        self.btn_topic = QAction("Tema", self)
        self.btn_assignment = QAction("Entrega", self)
        self.btn_task = QAction("Tarea", self)
        self.btn_exam = QAction("Examen", self)
        self.new_button = QPushButton("Nuevo")
        self.new_button.setAccessibleName("Nuevo en esta asignatura")
        new_menu = QMenu(self.new_button)
        for a in (self.btn_topic, self.btn_assignment, self.btn_task, self.btn_exam):
            new_menu.addAction(a)
        self.new_button.setMenu(new_menu)
        self.btn_grade = QPushButton("Registrar nota")
        self.btn_export = QPushButton("Exportar JSON")
        self.btn_import = QPushButton("Importar JSON")
        self._subject_buttons = (self.btn_topic, self.btn_assignment, self.btn_task,
                                 self.btn_exam, self.btn_grade, self.new_button)
        # Data import/export lives in Settings (IA §5.3), not in a global bar.
        data_row = QHBoxLayout()
        data_row.addWidget(self.btn_export)
        data_row.addWidget(self.btn_import)
        data_row.insertWidget(0, self.btn_open_data)
        data_row.addStretch(1)
        self._data_panel.body.addLayout(data_row)

        # -- product shell: rail | top bar / sections / page -------------------------
        # The subject pages share one header (spec §6.5, §8.1): P «Crear asignatura…»,
        # S «Nuevo» (Tema, Entrega, Tarea, Examen) and «Registrar nota».
        self.subject_header = PageHeader()
        self.subject_header.set_primary(self.btn_create_subject)
        self.subject_header.add_secondary(self.new_button)
        self.subject_header.add_secondary(self.btn_grade)
        self.subject_header.hide()
        right = QVBoxLayout()
        right.setContentsMargins(12, 0, 12, 12)
        right.setSpacing(12)
        # Pages keep their natural minimum size; a short window scrolls
        # instead of squashing the controls (audit U-10).
        from PySide6.QtWidgets import QFrame, QScrollArea
        self.page_scroll = QScrollArea()
        self.page_scroll.setObjectName("PageScroll")
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.page_scroll.setWidget(self.tabs)
        # The stack's hint is the max of all 13 pages; use the visible page's instead.
        from PySide6.QtWidgets import QSizePolicy
        self.tabs.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        right.addWidget(self.page_scroll, 1)
        right_w = QWidget()
        right_w.setLayout(right)
        # Routing owns navigation: the tab strip stays as the page stack
        # (13 pinned pages) but is never shown.
        self.tabs.tabBar().hide()
        # CI-16 A1: the hidden tab bar is the stack's focus proxy; left in the Tab chain it
        # can never take focus, so Tab stuck on the page scroll area (a keyboard trap).
        self.tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabs.tabBar().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        left.setContentsMargins(12, 12, 0, 12)
        left_w.setFixedWidth(self.CONTEXT_PX)
        self.context_panel = left_w

        self.rail = NavTree(shell_settings())
        # DL-13: el nombre de la página digital en el idioma de esa página (en español, el mismo)
        from academic_core.ui.logic_analyzer import nombre_de_la_pagina
        from academic_core.ui import textos_digital
        textos_digital.usar_el_del_entorno()  # la página aún no existe: el idioma se fija aquí
        _dig = self.rail.items.get("engineering/digital-logic")
        if _dig is not None:
            for _f in (_dig.setText, _dig.setAccessibleName, _dig.setToolTip):
                _f(nombre_de_la_pagina())
        self.topbar = TopBar()
        self.page_header = PageHeader()  # crumbs + title of the current route (spec §6.4)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(left_w)
        body.addWidget(right_w, 1)
        body_w = QWidget()
        body_w.setLayout(body)
        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.page_header)
        column.addWidget(self.subject_header)
        column.addWidget(body_w, 1)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.rail)
        row.addLayout(column, 1)
        root = QVBoxLayout()
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.topbar)
        root.addLayout(row, 1)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

        log = QTextEdit(readOnly=True)
        log.setObjectName("Output")
        log.setPlainText(f"Academic Core v{__version__}\n"
                         f"db: {app.db.path}\nStirling opcional; PDF nativo por defecto.")
        self.session_dock = QDockWidget("Información de la sesión")
        self.session_dock.setObjectName("SessionDock")
        self.session_dock.setWidget(log)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.session_dock)
        self.session_dock.hide()  # opt-in via View > Session log

        # -- appearance (theme world; logic-free wiring) ---------------------------
        from PySide6.QtWidgets import QApplication as _QApplication
        self._tokens = apply_saved_theme(_QApplication.instance())
        profile.mark("window:tema")
        view_menu = self.menuBar().addMenu("&Ver")
        appearance = view_menu.addMenu("&Apariencia")
        self._appearance_group = QActionGroup(self)
        self._appearance_group.setExclusive(True)
        from PySide6.QtCore import QSettings as _QSettings
        saved = _QSettings(_theme.ORG, _theme.APP).value(_theme.APPEARANCE_KEY, "system")
        for label, mode in (("Seguir el sistema", "system"), ("Claro", "light"), ("Oscuro", "dark")):
            action = QAction(label, self, checkable=True)
            action.setChecked(saved == mode)
            action.triggered.connect(lambda _c=False, m=mode: self._set_appearance(m))
            self._appearance_group.addAction(action)
            appearance.addAction(action)
        view_menu.addSeparator()
        self.fullscreen_action = QAction("Pantalla &completa", self, checkable=True)
        self.fullscreen_action.setShortcut(QKeySequence("F11"))
        self.fullscreen_action.toggled.connect(
            lambda on: self.showFullScreen() if on else self.showNormal())
        view_menu.addAction(self.fullscreen_action)
        view_menu.addAction(self.session_dock.toggleViewAction())
        # Spec §6.6: the native menu and status bar are hidden. The menus stay (the palette and
        # the rail reach every action); F11 lives on the window so it still fires.
        self.addAction(self.fullscreen_action)
        self.menuBar().setVisible(False)
        self.statusBar().hide()
        self.statusBar().messageChanged.connect(lambda text: self.topbar.set_notice(text))
        self.statusBar().showMessage(
            f"Academic Core v{__version__} · sin conexión · {app.db.path}")

        # -- wiring ---------------------------------------------------------------
        self.app.ensure_demo()
        profile.mark("window:demo")
        self.tree.itemSelectionChanged.connect(self._refresh_detail)
        self.btn_add.clicked.connect(self._add_level)
        self.btn_del.clicked.connect(self._delete_level)
        self.btn_create_subject.clicked.connect(self._create_subject)
        self.btn_topic.triggered.connect(self._add_topic)
        self.btn_assignment.triggered.connect(self._add_assignment)
        self.btn_task.triggered.connect(self._add_task)
        self.btn_exam.triggered.connect(self._add_exam)
        self.btn_grade.clicked.connect(self._record_grade)
        self.btn_export.clicked.connect(self._export_json)
        self.btn_import.clicked.connect(self._import_json)
        self.btn_res_import.clicked.connect(self._import_resource)
        self.btn_res_folder.clicked.connect(self._import_resource_folder)
        self.btn_res_scans.clicked.connect(self._read_scans)
        self.btn_res_reindex.clicked.connect(self._reindex_resources)
        self.btn_res_build.clicked.connect(self._build_document)
        self.btn_res_export_md.clicked.connect(lambda: self._export_document("md"))
        self.btn_res_export_html.clicked.connect(lambda: self._export_document("html"))
        self.btn_res_export_docx.clicked.connect(lambda: self._export_document("docx"))
        self.btn_res_export_pdf.clicked.connect(lambda: self._export_document("pdf"))
        self.res_search.textChanged.connect(lambda _t: self._refresh_resources())
        self.res_list.currentRowChanged.connect(lambda _i: self._show_resource())
        self.res_list.itemActivated.connect(lambda _item: self._open_resource())
        self.btn_res_open.clicked.connect(self._open_resource)
        self.btn_res_page.toggled.connect(lambda _on: self._show_resource())
        self.btn_res_prev.clicked.connect(lambda: self._turn_page(-1))
        self.btn_res_next.clicked.connect(lambda: self._turn_page(1))
        self._search_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._search_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self._search_shortcut.activated.connect(self._open_search)
        self._build_go_menu()
        self._refresh_tree()
        profile.mark("window:arbol")
        self._refresh_detail()
        profile.mark("window:detalle")
        self._init_shell()
        profile.mark("window:shell")

    # -- shell (UX IA 2026) -------------------------------------------------------
    def _init_shell(self) -> None:
        """Wire rail, top bar, section bar, history, shortcuts and restore state."""
        self._history = routes.History()
        self._last_section: dict[str, str] = {}
        self._route: routes.Route = routes.resolve("home")
        self._pages = {
            "subjects": self.subjects_panel,
            "dashboard": self.dashboard_panel, "overview": self.tab_overview,
            "activities": self.tab_activities, "grades": self.tab_grades,
            "planning": self.tab_planning, "library": self.resources_panel,
            "documents": self.authoring_panel, "exercises": self.exercise_panel,
            "sessions": self.sessions_panel, "plan": self.plan_panel,
            "mastery": self.mastery_panel,
            "circuits": self._huecos["circuits"][0], "analysis": self.simulation_panel,
            "lab": self.virtual_lab_panel, "digital": self._huecos["digital"][0],
            "math": self.math_panel, "physics": self.physics_panel, "signals": self.signals_panel,
            "aerospace": self._huecos["aerospace"][0], "settings": self.settings_panel,
        }
        standard = {"subjects", "dashboard", "overview", "activities", "grades", "planning", "library",
                    "documents", "settings"}  # spec §4.3; every other page is compact
        for key, page in self._pages.items():
            page.setProperty("density", "standard" if key in standard else "compact")
        self._restoring = True
        self.dashboard_panel.open_subject.connect(self._open_subject)
        for page in set(self._pages.values()):
            page.installEventFilter(self)
        self.rail.route_requested.connect(self._on_rail)
        self.rail.settings_section_requested.connect(self.focus_settings_section)
        self.rail.width_changed.connect(self.topbar.set_brand_width)
        self.page_header.crumb_clicked.connect(self.navigate_to)
        self.subject_header.crumb_clicked.connect(self.navigate_to)
        for page in self._pages.values():  # pages with their own PageHeader (spec §8.3)
            if isinstance(getattr(page, "page_header", None), PageHeader):
                page.page_header.crumb_clicked.connect(self.navigate_to)
            elif isinstance(page, _PaginaDiferida):  # its header exists once it is built
                page.construida.connect(self._hook_deferred_header)
        modules = QAction("Módulos de circuitos…", self)  # «…» of Circuitos (spec §8.3)
        modules.triggered.connect(self._open_modules)
        self._accion_modulos = modules  # se añade cuando exista la página de Circuitos
        self.topbar.search_clicked.connect(self._open_search)
        self.topbar.context_clicked.connect(self._focus_context)
        self.tree.itemSelectionChanged.connect(self._sync_context)
        self.rail.refresh_icons(self._tokens)
        self.topbar.refresh_icons(self._tokens)
        self.dashboard_panel.deadlines_counted.connect(lambda n: self.rail.set_badge("home", n))
        for i, (area, _label) in enumerate(routes.AREAS, start=1):
            sc = QShortcut(QKeySequence(f"Ctrl+{i}"), self)
            sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
            sc.activated.connect(lambda a=area: self._open_area(a))
        for seq, fn in (("Alt+Left", self.go_back), ("Alt+Right", self.go_forward),
                        ("Ctrl+,", lambda: self.navigate_to("settings"))):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
            sc.activated.connect(fn)
        self._sync_context()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # no ring on the rail at startup
        self.setFocus()
        st = shell_settings()
        geometry = st.value("shell/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        self._rail_pref = str(st.value("shell/rail_collapsed", "0")) == "1"  # what the user chose
        self._adapting_rail = False
        self._narrow: bool | None = None
        self.rail.collapsed_changed.connect(self._on_rail_toggled)
        self.rail.set_collapsed(self._rail_pref, animate=False)
        self._adapt_rail()
        subject = st.value("shell/subject")
        if subject:
            self._select_subject(str(subject))
        start = routes.resolve(str(st.value("shell/route", "home")))
        self._show_route(start or routes.resolve("home"), record=True)
        self._restoring = False

    def _practice_plan(self, ids: list) -> None:
        """Plan › «Practicar estas»: open Sessions, then start the attempt there."""
        self.navigate_to("practice/sessions")
        self.sessions_panel.start_with(ids)

    def _record_subject(self, sid: str, name: str) -> None:
        try:
            self.app.search_history.record_recent("asignatura", sid, name, "learn/subject/summary")
        except Exception:
            pass  # recents are a convenience; never block navigation

    def _open_subject(self, stable_id: str) -> None:
        """Home/recents: select the subject, then show its summary."""
        if self._select_subject(stable_id):
            self.navigate_to("learn/subject/summary")
        else:
            self.statusBar().showMessage("Esa asignatura ya no existe", 4000)

    def _change_subject_course(self, stable_id: str) -> None:
        try:
            subject = self.app.academic.get_subject(stable_id)
            if subject is None:
                raise ValueError("Esa asignatura ya no existe")
            values = prompt_form(
                self, "Cambiar curso",
                [("course", "Curso (0 = sin especificar)", str(subject.course), "text")],
                context=f"Cambiar el curso de {subject.name}.")
            if values is None:
                return
            course_text = values["course"].strip()
            if not course_text.isdecimal():
                raise ValueError("El curso debe ser un número entero no negativo")
            course = int(course_text)
            # The modal dialog runs an event loop: other edits can happen while it is open.
            subject = self.app.academic.get_subject(stable_id)
            if subject is None:
                raise ValueError("Esa asignatura ya no existe")
            self.app.svc.update_subject(replace(subject, course=course))
        except Exception as e:
            show_ui_error(self, e, "Cambiar curso")
            return
        try:
            self.subjects_panel.refresh()
            selected = self.subjects_panel.course_box.currentData()
            if selected is not None and selected != course:
                self.subjects_panel.course_box.setCurrentIndex(0)
            self.statusBar().showMessage("Curso actualizado", 4000)
        except Exception as e:
            self.statusBar().showMessage("Curso guardado; no se pudo actualizar la lista", 8000)
            show_ui_error(self, e, "Actualizar lista")

    def _focus_context(self) -> None:
        self.navigate_to("learn/subject/summary")
        self.tree.setFocus()

    def _hook_deferred_header(self, pagina: QWidget) -> None:
        header = getattr(pagina, "page_header", None)
        if isinstance(header, PageHeader):
            header.crumb_clicked.connect(self.navigate_to)

    def _sync_context(self) -> None:
        """Top-bar chip + subject-bound actions follow the tree selection."""
        sid = self._subject_id()
        name = ""
        items = self.tree.selectedItems()
        if sid and items:
            name = items[0].text(0)
        self.topbar.set_context(name)
        if sid and name and not getattr(self, "_restoring", True):
            self._record_subject(sid, name)
        for b in self._subject_buttons:
            b.setEnabled(bool(sid))
            b.setToolTip("" if sid else "Elige primero una asignatura")
        if hasattr(self, "_route"):
            own = getattr(self._pages[self._route.target], "page_header", None)
            if isinstance(own, PageHeader):
                header = own
            elif self._route.needs_subject:
                header = self.subject_header
            else:
                header = self.page_header
            # Inicio keeps its editorial composition, without a PageHeader (spec §8.1).
            self.page_header.setVisible(header is self.page_header and self._route.id != "home")
            self.subject_header.setVisible(header is self.subject_header)
            header.set_crumbs(routes.crumbs(self._route, name or None))
            header.set_title(self._route.label)

    def _show_route(self, route: routes.Route, record: bool = True) -> None:
        if route.target in self._huecos:
            self._pagina_pesada(route.target)
        page = self._pages[route.target]
        changed_page = self.tabs.currentWidget() is not page
        self.tabs.setCurrentWidget(page)
        if changed_page and self.isVisible():
            motion.fade_in(page)  # the context changed: ease in, never snap
        if route.target in ("subjects", "sessions", "plan", "mastery"):
            page.refresh()
        self._fit_page(page)
        self._route = route
        if route.section:
            self._last_section[route.area] = route.id
        if record:
            self._history.push(route.id)
        if route.target == "dashboard":
            self.dashboard_panel.refresh_state()
        elif route.needs_subject and record and not self._restoring:
            sid = self._subject_id()
            items = self.tree.selectedItems()
            if sid and items:
                self._record_subject(sid, items[0].text(0))
        elif record and not self._restoring and route.area != "settings":
            push_recent_route(route.id, f"{routes.area_label(route.area)} › {route.label}",
                              settings=shell_settings())
        self.rail.set_route(route.id)
        # The subject tree is context for subject work and the library; Mastery has its own filter.
        self.context_panel.setVisible(route.area == "learn" and route.target != "mastery")
        for b in (self.new_button, self.btn_grade):  # nothing to add from a summary (D-11)
            self.subject_header.set_secondary_shown(b, route.target != "overview")
        self._sync_context()
        if route.target == "aerospace":
            self.aerospace_panel.altitude_km.setFocus()
        try:
            st = shell_settings()
            st.setValue("shell/route", route.id)
        except Exception:
            pass

    NARROW_WIDTH = 1100  # below this the engineering pages (775 px minimum) no longer fit beside the rail

    def _on_rail_toggled(self, collapsed: bool) -> None:
        if not self._adapting_rail:
            self._rail_pref = collapsed  # a deliberate choice, remembered across sizes and runs

    def _adapt_rail(self) -> None:
        """On a narrow window (200 % on a laptop) the rail gives its width to the page."""
        narrow = self.width() < self.NARROW_WIDTH
        if narrow == self._narrow:
            return  # only act when crossing the threshold, so a manual toggle is never fought
        self._narrow = narrow
        self.context_panel.setFixedWidth(220 if narrow else self.CONTEXT_PX)
        want = True if narrow else self._rail_pref
        if self.rail.collapsed != want:
            self._adapting_rail = True
            try:
                self.rail.set_collapsed(want, animate=False)
            finally:
                self._adapting_rail = False

    def resizeEvent(self, event) -> None:  # noqa: N802 — Qt override
        super().resizeEvent(event)
        if hasattr(self, "_narrow"):
            self._adapt_rail()

    def _fit_page(self, page) -> None:
        """The scroll area sizes the stack from the visible page's own minimum."""
        self.tabs.setMinimumSize(page.minimumSizeHint().expandedTo(page.minimumSize()))

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 — Qt override
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.LayoutRequest and obj is self.tabs.currentWidget():
            self._fit_page(obj)  # a page re-laid itself out (e.g. columns restacked)
        return super().eventFilter(obj, event)

    def go_back(self) -> None:
        rid = self._history.back()
        if rid:
            self._show_route(routes.resolve(rid), record=False)

    def go_forward(self) -> None:
        rid = self._history.forward()
        if rid:
            self._show_route(routes.resolve(rid), record=False)

    def closeEvent(self, event) -> None:  # noqa: N802 — Qt override
        try:
            st = shell_settings()
            st.setValue("shell/geometry", self.saveGeometry())
            st.setValue("shell/rail_collapsed", "1" if self._rail_pref else "0")
            sid = self._subject_id()
            st.setValue("shell/subject", sid or "")
            st.sync()
        except Exception:
            pass
        super().closeEvent(event)

    # -- tree ---------------------------------------------------------------------
    @staticmethod
    def _appearance_mode() -> str:
        from PySide6.QtCore import QSettings as _QSettings
        return str(_QSettings(_theme.ORG, _theme.APP).value(_theme.APPEARANCE_KEY, "system"))

    def _open_data_folder(self) -> None:
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.app.settings.storage.location)))

    def _set_appearance(self, mode: str) -> None:
        """Persist the appearance choice and re-apply the world QSS."""
        from PySide6.QtWidgets import QApplication as _QApplication
        save_mode(mode)
        self._tokens = apply_theme(_QApplication.instance(), mode)
        if hasattr(self, "rail"):
            self.rail.refresh_icons(self._tokens)
            self.topbar.refresh_icons(self._tokens)
        if hasattr(self, "appearance_box"):
            self.appearance_box.blockSignals(True)
            self.appearance_box.setCurrentText(
                {"system": "Seguir el sistema", "light": "Claro", "dark": "Oscuro"}.get(mode, "Oscuro"))
            self.appearance_box.blockSignals(False)
        self.statusBar().showMessage(
            f"Academic Core v{__version__} · sin conexión · {self.app.db.path}")

    def _set_accessibility(self, contrast: str | None = None, vision: str | None = None) -> None:
        """CI-16 A10: guarda el contraste o la visión del color y vuelve a aplicar el tema."""
        from academic_core.ui.theme import save_contrast, save_vision
        if contrast is not None:
            save_contrast(contrast)
        if vision is not None:
            save_vision(vision)
        self._set_appearance(self._appearance_mode())
        for w in self.findChildren(QWidget):
            if w.isVisible():
                w.update()                 # los pintores leen los tokens al pintar

    def _navigate(self, key: str) -> None:
        """Dashboard/legacy navigation: same entry point as the shell."""
        self.navigate_to(key)

    def _refresh_config(self) -> None:
        from academic_core import __version__ as _v
        settings = self.app.settings
        self.about_list.set_rows([("Versión", f"v{_v}"), ("Licencia", "MIT")])
        try:
            state = self.app.stirling.detect()["state"]
            profile.mark("config:stirling")
            pdf = {"NOT_INSTALLED": "no instalado", "INSTALLING": "instalándose", "READY": "listo",
                   "UNAVAILABLE": "no disponible", "INCOMPATIBLE": "incompatible", "ERROR": "con error",
                   "STOPPED": "detenido"}.get(state, state.replace("_", " ").lower())
        except Exception:
            pdf = "desconocido"
        self.config_label.setText(
            "Componentes opcionales y límites conocidos.\n"
            "Esquema del laboratorio: circuitos\n"
            f"Motor PDF: integrado. Stirling PDF (opcional, externo): {pdf}.\n"
            "GREELEC: no conectado (este equipo funciona sin ese servicio)")
        if hasattr(self, "data_label"):
            self.data_label.setText(str(settings.storage.location))

    def navigate_to(self, key: str) -> None:
        """Go to a route id or a legacy key (home, overview, lab, logic ...).

        Unknown keys are ignored. The 13-page structure is untouched
        (pinned by UI tests); routing only picks the visible page.
        """
        route = routes.resolve(key)
        if route is not None:
            self._show_route(route)

    def _on_rail(self, key: str) -> None:
        """The rail sends an area (a group: its last section) or a route id (an item)."""
        if key in dict(routes.AREAS):
            self._open_area(key)
        else:
            self.navigate_to(key)

    def focus_settings_section(self, name: str) -> None:
        """Open Settings scrolled to ``name`` (appearance|data|about|diagnostics), focus its
        first control (spec §6.3, rail bottom block)."""
        panel, control = self._settings_sections.get(name, (None, None))
        self.navigate_to("settings")
        if panel is None:
            return
        self.page_scroll.ensureWidgetVisible(panel, 0, 12)
        (control or panel).setFocus(Qt.FocusReason.OtherFocusReason)

    def _open_area(self, area: str) -> None:
        """Open the subject grid for Learn, or the last section for other areas."""
        last = None if area == "learn" else self._last_section.get(area)
        self._show_route(routes.area_default(area, last))

    def _build_go_menu(self) -> None:
        from PySide6.QtWidgets import QMenu
        self.go_menu = QMenu("Ir", self)
        self.menuBar().addMenu(self.go_menu)
        groups: tuple = (
            ("Inicio", (("Inicio", "home"),)),
            ("Asignaturas", (("Asignaturas", "learn/subjects"), ("Resumen", "overview"),
                             ("Biblioteca", "resources"))),
            ("Practicar", (("Ejercicios", "exercises"),)),
            ("Circuitos electrónicos", (("Circuitos electrónicos", "engineering"), ("Simulación", "simulation"),
                             ("Laboratorio virtual", "lab"), ("Analizador lógico", "logic"))),
            ("Ajustes", (("Ajustes", "settings"),)),
        )
        first = True
        for group, items in groups:
            if not first:
                self.go_menu.addSeparator()
            first = False
            for label, key in items:
                self.go_menu.addAction(f"{group}: {label}",
                                       lambda _c=False, k=key: self.navigate_to(k))
        self.go_menu.addSeparator()
        self.go_menu.addAction("Circuitos electrónicos: Módulos…", lambda _c=False: self._open_modules())

    def _open_modules(self) -> None:
        from academic_core.ui.modules import ModulesDialog
        ModulesDialog(self.app, self.navigate_to, self).exec()

    def _open_search(self) -> None:
        from academic_core.ui.search import SearchDialog, kind_label
        dlg = SearchDialog(self.app, self, goto=routes.goto_entries(), commands=self._palette_commands())
        if not dlg.exec():
            return
        picked = dlg.selection()
        if picked is None:
            return
        kind, value = picked
        if kind == "route":
            self.navigate_to(value)
        elif kind == "command":
            value()
        elif value.ref and self._select_subject(value.ref):
            self.navigate_to("learn/subject/summary")
        else:
            self.statusBar().showMessage(
                f"Aún no hay destino para resultados de tipo {kind_label(value.kind)}", 4000)

    def _palette_commands(self) -> list:
        """Actions of the hidden native menu that have no other home (spec §6.6)."""
        return [("Pantalla completa", self.fullscreen_action.toggle),
                ("Información de la sesión", lambda: self.session_dock.setVisible(True)),
                ("Módulos de circuitos…", self._open_modules)]

    def _refresh_tree(self) -> None:
        self.tree.clear()
        self._index: dict[int, tuple[str, str]] = {}
        for uni in self.app.queries.tree():
            u = QTreeWidgetItem([uni["university"].name])
            self._index[id(u)] = ("university", uni["university"].stable_id)
            self.tree.addTopLevelItem(u)
            for deg in uni["degrees"]:
                d = QTreeWidgetItem([deg["degree"].name])
                self._index[id(d)] = ("degree", deg["degree"].stable_id)
                u.addChild(d)
                for yr in deg["years"]:
                    y = QTreeWidgetItem([yr["year"].label])
                    self._index[id(y)] = ("year", yr["year"].stable_id)
                    d.addChild(y)
                    for tm in yr["terms"]:
                        t = QTreeWidgetItem([tm["term"].label])
                        self._index[id(t)] = ("term", tm["term"].stable_id)
                        y.addChild(t)
                        for s in tm["subjects"]:
                            leaf = QTreeWidgetItem([s.name])
                            self._index[id(leaf)] = ("subject", s.stable_id)
                            t.addChild(leaf)
        self.tree.expandAll()
        if getattr(getattr(self, "_route", None), "target", None) == "subjects":
            self.subjects_panel.refresh()

    def _selection(self) -> tuple[str | None, str | None]:
        items = self.tree.selectedItems()
        if not items:
            return None, None
        return self._index.get(id(items[0]), (None, None))

    def _subject_id(self) -> str | None:
        level, sid = self._selection()
        return sid if level == "subject" else None

    def _select_subject(self, stable_id: str) -> bool:
        """Select the subject node with this id (search navigation)."""
        for i in range(self.tree.topLevelItemCount()):
            if self._select_in(self.tree.topLevelItem(i), stable_id):
                return True
        return False

    def _select_in(self, item, stable_id: str) -> bool:
        if self._index.get(id(item)) == ("subject", stable_id):
            self.tree.setCurrentItem(item)
            return True
        for i in range(item.childCount()):
            if self._select_in(item.child(i), stable_id):
                self.tree.expandItem(item)
                return True
        return False

    def _first_term(self):
        """First term node in the tree, or None when there is no term yet."""
        def walk(item):
            if self._index.get(id(item), (None, None))[0] == "term":
                return item
            for i in range(item.childCount()):
                found = walk(item.child(i))
                if found is not None:
                    return found
            return None
        for i in range(self.tree.topLevelItemCount()):
            found = walk(self.tree.topLevelItem(i))
            if found is not None:
                return found
        return None

    def _create_subject(self) -> None:
        """Empty-state next action: open the subject form with a term preselected.

        Reuses the existing ``_add_level`` flow; no new persistence path.
        """
        term = self._first_term()
        if term is None:
            dialogs.information(
                self, "Crear asignatura",
                "Todavía no hay ningún cuatrimestre. Crea primero una universidad, "
                "un grado, un curso y un cuatrimestre; selecciona el cuatrimestre "
                "en el árbol y usa «Añadir…» para crear la asignatura.")
            return
        self.tree.setCurrentItem(term)
        self.tree.scrollToItem(term)
        self._add_level()  # a selected term opens the existing subject form

    def _add_level(self) -> None:
        level, sid = self._selection()
        svc = self.app.svc
        try:
            if level is None:
                v = prompt_form(self, "University", [("name", "Nombre", "", "text")])
                if v:
                    svc.create_university(v["name"])
            elif level == "university":
                v = prompt_form(self, "Degree", [("name", "Nombre", "", "text")])
                if v:
                    svc.create_degree(sid, v["name"])
            elif level == "degree":
                v = prompt_form(self, "Academic year", [("label", "Etiqueta (2025-26)", "", "text")])
                if v:
                    svc.create_year(sid, v["label"])
            elif level == "year":
                v = prompt_form(self, "Term",
                                [("label", "Etiqueta", "", "text"),
                                 ("kind", "Tipo", [("Cuatrimestre", "cuatrimestre"),
                                                   ("Semestre", "semestre"),
                                                   ("Trimestre", "trimestre"),
                                                   ("Anual", "anual"),
                                                   ("Otro", "otro")], "combo"),
                                 ("index", "Orden", 1, "int")])
                if v:
                    svc.create_term(sid, v["label"], v["kind"], v["index"])
            elif level == "term":
                v = prompt_form(self, "Subject",
                                [("name", "Nombre", "", "text"),
                                 ("code", "Código", "", "text"),
                                 ("acronym", "Siglas", "", "text"),
                                 ("credits", "Créditos", "6.0", "text"),
                                 ("course", "Curso (0 = sin especificar)", 0, "int")])
                if v:
                    course = int(v.get("course", 0))
                    if course < 0:
                        raise ValueError("El curso no puede ser negativo")
                    svc.create_subject(v["name"], sid, code=v["code"],
                                       acronym=v["acronym"],
                                       credits=float(v["credits"] or 0), course=course)
            else:
                dialogs.information(self, "Añadir", "Usa la fila de acciones para los elementos de la asignatura")
                return
        except Exception as e:
            show_ui_error(self, e, "Añadir")
            return
        self._refresh_tree()

    def _delete_level(self) -> None:
        level, sid = self._selection()
        name = {"university": "universidad", "degree": "grado", "year": "curso", "term": "cuatrimestre",
                "subject": "asignatura"}.get(level, level)
        if not sid:
            return
        # Name the entity the way the user sees it in the tree, never the raw stable id.
        items = self.tree.selectedItems()
        display_name = items[0].text(0).strip() if items else ""
        subject = display_name or name
        article = {"university": "la", "degree": "el", "year": "el", "term": "el",
                   "subject": "la"}.get(level, "la")
        if not confirm(self, f"¿Eliminar {article} {name} «{subject}»?",
                       title=f"Eliminar {name}",
                       context="Esta acción elimina también todo su contenido y no se puede deshacer.",
                       confirm_text="Eliminar", destructive=True):
            return
        fn = {"university": self.app.svc.delete_university,
              "degree": self.app.svc.delete_degree,
              "year": self.app.svc.delete_year,
              "term": self.app.svc.delete_term,
              "subject": self.app.svc.delete_subject}.get(level)
        if fn is None:
            return
        try:
            fn(sid)
        except Exception as e:
            show_ui_error(self, e, "Eliminar")
            return
        self._refresh_tree()

    # -- subject actions --------------------------------------------------------------
    def _need_subject(self) -> str | None:
        sid = self._subject_id()
        if not sid:
            dialogs.warning(self, "Asignatura", "Elige primero una asignatura en el árbol")
        return sid

    def _add_topic(self) -> None:
        sid = self._need_subject()
        if not sid:
            return
        v = prompt_form(self, "Topic", [("index", "Número (01)", "01", "text"),
                                        ("title", "Título", "", "text")])
        if v:
            try:
                self.app.svc.create_topic(sid, v["index"], v["title"])
            except Exception as e:
                show_ui_error(self, e, "Tema")
        self._refresh_detail()

    def _add_assignment(self) -> None:
        sid = self._need_subject()
        if not sid:
            return
        v = prompt_form(self, "Assignment", [("title", "Título", "", "text")])
        if v:
            try:
                self.app.svc.create_assignment(self.app.planning, sid, v["title"])
            except Exception as e:
                show_ui_error(self, e, "Entrega")
        self._refresh_detail()

    def _add_task(self) -> None:
        sid = self._need_subject()
        if not sid:
            return
        v = prompt_form(self, "Task",
                        [("title", "Título", "", "text"),
                         ("kind", "Tipo", [("Entrega", "entrega"),
                                           ("Examen final", "examen_final"),
                                           ("Parcial", "examen_parcial"),
                                           ("General", "tarea_general")], "combo")])
        if v:
            try:
                self.app.svc.create_task(self.app.planning, self.app.study, sid,
                                         v["title"], kind=v["kind"])
            except Exception as e:
                show_ui_error(self, e, "Tarea")
        self._refresh_detail()

    def _add_exam(self) -> None:
        sid = self._need_subject()
        if not sid:
            return
        v = prompt_form(self, "Exam", [("title", "Título", "", "text"),
                                       ("day", "Fecha", None, "date")])
        if v:
            try:
                self.app.svc.create_exam(self.app.planning, sid, v["title"], day=v["day"])
            except Exception as e:
                show_ui_error(self, e, "Examen")
        self._refresh_detail()

    def _record_grade(self) -> None:
        sid = self._need_subject()
        if not sid:
            return
        v = prompt_form(self, "Grade",
                        [("key", "Clave de la actividad", "", "text"),
                         ("value", "Valor", "", "text"),
                         ("scale", "Escala", [("0–10", "n10"), ("0–100", "n100"),
                                             ("Letras", "letters"),
                                             ("Aprobado/Suspenso", "pf")], "combo"),
                         ("weight", "Peso", "100", "text")])
        if not v:
            return
        try:
            self.app.results.record_grade(
                sid, v["key"], v["value"], v["scale"], v["weight"])
        except Exception as e:
            show_ui_error(self, e, "Nota")
        self._refresh_detail()

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Exportar JSON académico", "",
                                              "JSON (*.json)")
        if path:
            n = self.app.io.export_file(path)
            dialogs.information(self, "Exportar", f"{n} bytes escritos")

    def _import_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importar JSON académico", "",
                                              "JSON (*.json)")
        if not path:
            return
        try:
            rep = self.app.io.import_file(path)
        except Exception as e:
            show_ui_error(self, e, "Importar")
            return
        errs = "\n".join(rep["errors"][:10])
        dialogs.information(self, "Importar",
                                f"importados: {rep['imported']}\nerrores: {len(rep['errors'])}\n{errs}")
        self._refresh_tree()

    # -- detail ------------------------------------------------------------------------
    def _show_overview_empty(self) -> None:
        """Overview empty state names the real next step (UX AUDIT S-07).

        ``subject_views`` is not owned by this change, so both the visible
        EmptyState and its plain-text mirror are updated here.
        """
        self.tab_overview.show_none()
        self.tab_overview._text = (
            "Elige una asignatura en el árbol o pulsa «Crear asignatura…» "
            "en el panel de la izquierda para crear una.")
        body = self.tab_overview.widget()
        item = body.layout().itemAt(0) if body is not None else None
        empty = item.widget() if item is not None else None
        if empty is not None and hasattr(empty, "set"):
            empty.set("Elige una asignatura",
                      "Selecciónala en el árbol o pulsa «Crear asignatura…» a la izquierda.")

    def _refresh_detail(self) -> None:
        sid = self._subject_id()
        if not sid:
            for tab in (self.tab_activities, self.tab_grades, self.tab_planning):
                tab.show_none()
            self._show_overview_empty()
            self._refresh_resources()
            return
        acts = self.app.queries.activities_by_subject(sid)
        staff = self.app.academic.staff_of(sid)
        subject = self.app.academic.get_subject(sid)
        self.tab_overview.show_subject(
            name=subject.name if subject else sid, code=(subject.acronym or subject.code) if subject else "",
            topics=len(acts["topics"]), refs=len(acts["refs"]),
            staff=", ".join(p.name for p, _ in staff),
            prerequisites=", ".join(self.app.academic.prerequisites_of(sid)),
            practice=self._practice_pooled(sid))
        self.tab_activities.show_activities({
            kind: [(getattr(it, "title", "?"), getattr(it, "status", getattr(it, "state", "")))
                   for it in acts[kind]]
            for kind in ("assignments", "exams", "projects", "labs", "tasks", "topics")})
        verdict = self.app.grading.calculate(sid)
        result = self.app.results.result(sid)
        self.tab_grades.show_grades(
            grade=verdict.grade, evaluated=verdict.evaluated, state=verdict.state, ratio=result.ratio,
            evaluated_weight=result.evaluated_weight, total_weight=result.total_weight,
            gradebook_state=result.state, complete=result.complete)
        today = date.today()
        up = self.app.queries.upcoming_deadlines(today, 10)
        over = self.app.queries.overdue_deadlines(today, 10)
        self.tab_planning.show_planning([(d.title, d.kind, d.due) for d in up],
                                        [(d.title, d.kind, d.due) for d in over])
        self._refresh_resources()

    def _practice_pooled(self, sid: str):
        """(mastery, observations) for the subject, or None when there is nothing to show."""
        try:
            return self.app.practice.subject_mastery(sid)
        except Exception:
            return None

    def _practice_line(self, sid: str) -> str:
        """Real mastery progress for the subject (F10), or an honest none."""
        try:
            pooled = self.app.practice.subject_mastery(sid)
        except Exception:
            return "no disponible"
        if pooled is None:
            return "aún sin intentos (Practicar > Sesiones)"
        return f"dominio {pooled[0]:.0%} en {pooled[1]} observaciones"

    # -- resources (facade-backed; same behavior as F3) -----------------------------------
    def _refresh_resources(self) -> None:
        query = self.res_search.text().strip()
        self.res_list.clear()
        self._res_cache = []
        for entry in entries(self.app.records, self.app.fts, query):
            self._res_cache.append(entry.stable_id)
            item = QListWidgetItem(entry.label() + ("  (coincidencia parcial)" if entry.partial else ""))
            item.setToolTip(f"{entry.stable_id} [{entry.kind}]")
            self.res_list.addItem(item)
        if self.res_list.count() and query:
            self.res_list.setCurrentRow(0)
        else:
            self._show_resource()
        empty = self.res_list.count() == 0
        self.res_list.setVisible(not empty)
        self.res_empty.setVisible(empty)
        self.res_empty.set("Sin coincidencias" if query else "Aún no hay recursos",
                           "Prueba otra búsqueda." if query else "Importa un archivo para empezar tu biblioteca.")

    def _selected_resource_id(self) -> str | None:
        i = self.res_list.currentRow()
        cache = getattr(self, "_res_cache", [])
        return cache[i] if 0 <= i < len(cache) else None

    def _show_resource(self) -> None:
        sid = self._selected_resource_id()
        self.btn_res_open.setEnabled(bool(sid))
        self._viewer = None
        if sid and self.btn_res_page.isChecked():
            try:
                self._viewer = PageViewer(self.app.records, self.app.blobs, sid)
                self._page_number = self._viewer.first_match(self.res_search.text().strip())
            except Exception:  # not a PDF, or one that cannot be drawn: show its text
                self._viewer = None
        self.btn_res_page.setText("Ver texto" if self.btn_res_page.isChecked() else "Ver página")
        for widget in (self.btn_res_prev, self.lbl_res_page, self.btn_res_next):
            widget.setVisible(self._viewer is not None)
        if not sid:
            self.res_detail.clear()
            return
        if self._viewer is not None:
            self._draw_page()
            return
        colors = self.res_detail.palette()
        mark = (f"background-color:{colors.color(QPalette.ColorRole.Highlight).name()};"
                f"color:{colors.color(QPalette.ColorRole.HighlightedText).name()}")
        self.res_detail.setHtml(preview_html(self.app.records, self.app.fts, self.app.documents, sid,
                                             self.res_search.text().strip(), mark))
        self.res_detail.scrollToAnchor("hit")

    def _turn_page(self, step: int) -> None:
        if self._viewer is not None:
            self._page_number = max(0, min(self._viewer.count - 1, self._page_number + step))
            self._draw_page()

    def _draw_page(self) -> None:
        try:
            image = QImage.fromData(self._viewer.png(self._page_number, self.res_search.text().strip()))
        except Exception as e:
            show_ui_error(self, e, "Ver página")
            return
        self.res_detail.clear()
        url = QUrl(f"pagina-{self._page_number}.png")
        self.res_detail.document().addResource(QTextDocument.ResourceType.ImageResource, url, image)
        width = max(self.res_detail.viewport().width() - 24, 320)
        self.res_detail.setHtml(f'<img src="{url.toString()}" width="{width}">')
        self.lbl_res_page.setText(f"{self._page_number + 1} / {self._viewer.count}")
        self.btn_res_prev.setEnabled(self._page_number > 0)
        self.btn_res_next.setEnabled(self._page_number < self._viewer.count - 1)

    def _open_resource(self) -> None:
        sid = self._selected_resource_id()
        if not sid:
            return
        try:
            path = original_file(self.app.records, self.app.blobs, sid)
        except Exception as e:
            show_ui_error(self, e, "Abrir")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _import_resource(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Importar recursos")
        if paths:
            self._run_resource_job("Importar", lambda ingest, subject: import_files(ingest, paths, subject),
                                   lambda report: report.summary())

    def _import_resource_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Importar carpeta")
        if folder:
            self._run_resource_job("Importar", lambda ingest, subject: import_folder(ingest, folder, subject),
                                   lambda report: report.summary())

    def _read_scans(self) -> None:
        documents = self.app.documents

        def message(r):
            if not r["ocr"]:
                return f"Falta Tesseract: {r['pending']} PDF escaneados sin leer"
            return (f"Leídos: {r['read']}\nSin texto legible (¿manuscritos?): {r['illegible']}\n"
                    f"Con error: {r['failed']}")

        self._run_resource_job("Leer PDF escaneados", lambda _ingest, _subject: documents.read_scans(), message)

    def _run_resource_job(self, title: str, work, message) -> None:
        """Run ``work(ingest, subject_id)`` off the UI thread; buttons stay disabled."""
        subject = self._subject_id()
        buttons = (self.btn_res_import, self.btn_res_folder, self.btn_res_scans, self.btn_res_build,
                   self.btn_res_reindex)
        for button in buttons:
            button.setEnabled(False)
        worker = ServiceWorker(work, self.app.ingest, subject)

        def done(result=None, error=None):
            for button in buttons:
                button.setEnabled(True)
            self._resource_job = None
            if error is not None:
                show_ui_error(self, error, title)
                return
            dialogs.information(self, title, message(result))
            self._refresh_resources()
            self._show_resource()

        worker.signals.finished.connect(lambda result: done(result))
        worker.signals.failed.connect(lambda exc: done(error=exc))
        self._resource_job = worker
        QThreadPool.globalInstance().start(worker)

    def _reindex_resources(self) -> None:
        n = self.app.ingest.reindex()
        dialogs.information(self, "Reindexar", f"{n} entradas reconstruidas")
        self._refresh_resources()

    def _build_document(self) -> None:
        sid = self._selected_resource_id()
        if not sid:
            dialogs.warning(self, "Documento", "Elige primero un recurso")
            return
        documents = self.app.documents
        self._run_resource_job(
            "Documento", lambda _ingest, _subject: documents.build(sid),
            lambda summary: "\n".join([f"{summary['parser']}: {summary['blocks']} bloques", *summary["warnings"]]))

    def _export_document(self, fmt: str) -> None:
        sid = self._selected_resource_id()
        if not sid:
            dialogs.warning(self, "Exportar", "Elige primero un recurso")
            return
        original = self.app.documents.original_pdf(sid)
        faithful = False
        if original is not None and fmt in ("html", "docx"):
            faithful = confirm(
                self, "Copia fiel: cada página como imagen; nada cambia, pero no se puede editar.\n"
                "Editable: el texto se puede corregir; las fórmulas y figuras van como recortes exactos.",
                title="Exportar", confirm_text="Copia fiel", cancel_text="Editable")
        rows = self.app.documents.list(sid)
        if not rows and original is None:
            dialogs.warning(self, "Exportar", "Genera primero un documento")
            return
        row = max(rows, key=lambda r: (r["resource_version"], r["created_at"])) if rows else None
        name, filtr = {"md": ("Markdown", "Markdown (*.md)"), "html": ("HTML", "HTML (*.html)"),
                       "docx": ("Word", "Word (*.docx)"), "pdf": ("PDF", "PDF (*.pdf)")}[fmt]
        path, _ = QFileDialog.getSaveFileName(self, f"Exportar {name}", "", filtr)
        if not path:
            return
        version, parser = (row["resource_version"], row["parser"]) if row else (0, "")
        try:
            if original is not None and fmt == "pdf":
                Path(path).write_bytes(original)  # already a PDF: the exact file
            elif original is not None and fmt in ("html", "docx"):
                service = self.app.documents
                Path(path).write_bytes((service.export_pages if faithful else service.export_editable)(sid, fmt))
            elif fmt == "pdf":
                from academic_core.ui.document_pdf import html_to_pdf, katex_url
                html_to_pdf(self.app.documents.export(sid, version, parser, "print", katex_url()), path)
            else:
                Path(path).write_bytes(self.app.documents.export(sid, version, parser, fmt))
        except Exception as e:
            show_ui_error(self, e, "Exportar")
