# SPDX-License-Identifier: MIT
"""UI-21: puente de navegación para el marco QML. Las rutas e historial son los de ``routes``."""

from __future__ import annotations


from PySide6.QtCore import Property, QByteArray, QObject, QUrl, Signal, Slot
from PySide6.QtQuick import QQuickView
from PySide6.QtQuickWidgets import QQuickWidget

from academic_core.application import engine_run, home
from academic_core.application.circuit_tools import AREAS
from academic_core.application.projects import CLOSED

from . import lab_sections, qml_base, routes, state_store
from .qml_audio import AudioBridge
from .qml_budget import BudgetBridge
from .qml_bench import BenchBridge
from .qml_coverage import CoverageBridge
from .qml_cmos import CmosBridge
from .qml_comms import CommsBridge
from .qml_control import ControlBridge
from .qml_identify import IdentifyBridge
from .qml_linearize import LinearizeBridge
from .qml_cable import CableBridge
from .qml_converter import ConverterBridge
from .qml_engine import EngineBridge
from .qml_devices import CurvesBridge, ToolsBridge
from .qml_dft import DftBridge
from .qml_discrete import DiscreteBridge
from .qml_filter_design import FilterDesignBridge
from .qml_films import SOURCES as FILMS
from .qml_films import FilmsBridge
from .qml_filters import FiltersBridge
from .qml_convolution import ConvolutionBridge
from .qml_fourier import FourierBridge
from .qml_multiplex import MultiplexBridge
from .qml_labs import SERIES_OF, SERIES_OTHER, LabsBridge
from .qml_exercises import ExercisesBridge
from .qml_library import LibraryBridge, LibraryPictures
from .qml_link import LinkBridge
from .qml_maneuver import ManeuverBridge
from .qml_calendar import CalendarBridge
from .qml_errors import ErrorsBridge
from .qml_home import HomeBridge
from .qml_orbit import OrbitBridge
from .qml_documents import DocumentPictures, DocumentsBridge
from .qml_logic_asmd import LogicAsmdBridge
from .qml_logic_concurrent import LogicGroupBridge
from .qml_logic_cache import LogicCacheBridge
from .qml_logic_board import LogicBoardBridge
from .qml_logic_delay import LogicDelayBridge
from .qml_logic_crossing import LogicCrossingBridge
from .qml_logic_interrupts import LogicInterruptsBridge
from .qml_logic_pipeline import LogicPipelineBridge
from .qml_logic_power import LogicPowerBridge
from .qml_logic_cpu import LogicCpuBridge
from .qml_logic_faults import LogicFaultsBridge
from .qml_logic_async import LogicAsyncBridge
from .qml_logic_registers import LogicRegistersBridge
from .qml_logic_ripple import LogicRippleBridge
from .qml_logic_calcs import LogicCalcsBridge, LogicPlaceBridge
from .qml_logic_draw import LogicDrawBridge
from .qml_logic_memory_timing import LogicMemoryTimeBridge
from .qml_logic_memory import LogicMemoryBridge
from .qml_logic_phases import LogicPhasesBridge
from .qml_logic_photo import LogicPhotoBridge
from .qml_logic_serial import LogicSerialBridge
from .qml_logic_states import LogicStatesBridge
from .qml_logic_timing import LogicTimingBridge
from .qml_logic_table import LogicTableBridge
from .qml_logic_bridges import LogicBridgesBridge
from .qml_logic_probe import LogicProbeBridge
from .qml_logic_playback import LogicPlaybackBridge
from .qml_logic_walk import LogicWalkBridge
from .qml_logic_waves import LogicWavesBridge
from .qml_mastery import DailyPlanBridge, MasteryBridge
from .qml_mocks import MocksBridge
from .qml_palette import PaletteBridge
from .qml_projects import Pictures, ProjectsBridge
from .qml_reports import ReportPictures, ReportsBridge
from .qml_math import MathBridge
from .qml_notes import NotesBridge
from .qml_drill import MathDrillBridge, PhysicsDrillBridge, SignalsDrillBridge
from .qml_math_graph import MathGraphBridge
from .qml_physics import PhysicsBridge
from .qml_physics_data import PhysicsDataBridge
from .qml_physics_correct import PhysicsCorrectBridge
from .qml_physics_play import PhysicsPlayBridge
from .qml_samples import SamplesBridge
from .qml_settings import SettingsBridge
from .qml_lab import LabBridge
from .qml_sim import SimBridge
from .qml_smith import SmithBridge
from .qml_states import StatesBridge
from .qml_transform import TransformBridge
from .qml_subjects import CourseBridge, PlanBridge

#: trazos de los iconos de la barra lateral, tomados de la maqueta
ICONS = {
    "home": '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "subjects": '<path d="M4 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4zM20 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z"/>',
    "library": '<path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
    "practice": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 12l2 2 4-4"/>',
    "labs": '<path d="M9 3h6M10 3v6L4 19a1 1 0 0 0 1 2h14a1 1 0 0 0 1-1L14 9V3"/>',
    "projects": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1'
                'M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>',
}


class Nav(QObject):
    changed = Signal()
    sectionsChanged = Signal()
    searchRequested = Signal()
    tellRequested = Signal(str)
    partRequested = Signal(str)  # una sección de dentro de un laboratorio (lab_sections)
    message = Signal(str)
    fileRequested = Signal(int, int)  # abrir un archivo del proyecto por una página
    libraryFileRequested = Signal(str, int)  # abrir un archivo de la Biblioteca por una página (0: donde se dejó)
    engineAsked = Signal(str, str)  # pantalla y función del motor que abrir en sus «Más cálculos»
    asked = Signal(str, str)  # algo que hacer en la pantalla que se acaba de abrir
    mistakeRequested = Signal(str)
    mockRequested = Signal(int)  # empezar un simulacro de esos minutos con el examen abierto
    exerciseRequested = Signal(str)
    topicRequested = Signal(str, str, str)  # asignatura, tema y concepto en Ejercicios

    def __init__(self, parent: QObject | None = None, course: str = "", core=None) -> None:
        super().__init__(parent)
        self.core = core  # AcademicApp; sin él no hay búsqueda ni datos de asignaturas
        self._course = course
        self._subject = ""
        self._subject_id = ""
        self._term = ""
        self._project = ""
        self._project_id = ""
        self._shelf_id = ""  # asignatura abierta en la Biblioteca
        self._shelf_year = 0
        self.practice_guest = ""  # otra que no está en curso, abierta desde un enlace
        self.practice_subject = ""  # la elegida en Practicar; la misma en sus pantallas
        self._exercise_count = ""
        self.changed.connect(self.sectionsChanged)
        self._history = routes.History()
        self._history.push("home")

    def _route(self) -> routes.Route:
        return routes.rail_route(self._history.current)

    @Property(str, notify=changed)
    def current(self) -> str:
        return self._history.current

    @Property(str, notify=changed)
    def course(self) -> str:
        """«titulación · universidad · curso» de la asignatura abierta (o de la primera)."""
        if self._course or self.core is None:
            return self._course
        first = ""
        for uni in self.core.queries.tree():
            for degree in uni["degrees"]:
                for year in degree["years"]:
                    text = " · ".join((degree["degree"].name, uni["university"].name,
                                       year["year"].label))
                    first = first or text
                    if any(t["term"].stable_id == self._term for t in year["terms"]):
                        return text
        return first

    @Property(str, notify=changed)
    def subjectName(self) -> str:
        return self._subject

    @Property(str, notify=changed)
    def subjectId(self) -> str:
        return self._subject_id

    @Property(str, notify=changed)
    def projectId(self) -> str:
        return self._project_id

    @Property(str, notify=changed)
    def projectName(self) -> str:
        return self._project

    @Property(str, notify=changed)
    def title(self) -> str:
        return routes.rail_crumbs(self._route(), self._subject, shelf=self._shelf_name())[-1][0]

    @Property("QVariantList", notify=changed)
    def rail(self) -> list[dict]:
        active = routes.rail_entry(self.current)[0]
        return [{"key": key, "label": label, "icon": ICONS[key], "active": key == active}
                for key, label, _ids in routes.RAIL]

    @Property("QVariantList", notify=sectionsChanged)
    def sections(self) -> list[dict]:
        key, _label, ids = routes.rail_entry(self.current)
        if len(ids) < 2 or key == "subjects":  # la ficha lleva sus propias pestañas
            return []
        if key == "projects":
            return self._project_sections()
        if key == "library":
            return self._library_sections()
        if key == "labs":
            return self._lab_sections()
        if key == "practice":
            return [{"id": i, "label": routes.rail_route(i).label, "group": routes.RAIL_GROUPS.get(i, ""),
                     "active": i == self.current or (i == ids[0] and self.current == "practice/exercise"),
                     "count": self._exercise_count if i == ids[0] else ""} for i in ids if i != "practice/exercise"]
        return [{"id": i, "label": routes.rail_route(i).label, "active": i == self.current,
                 "group": routes.RAIL_GROUPS.get(i, "")}
                for i in ids]

    def _lab_sections(self) -> list[dict]:
        """Una entrada por laboratorio; los agrupados muestran sus apartados en pestañas arriba."""
        grouped = {m: entry for entry in routes.LAB_GROUPS for m in entry[2]}
        seen: set[str] = set()
        out: list[dict] = []
        for rid in routes.rail_entry("labs")[2]:
            if rid in grouped:
                entry_id, label, members = grouped[rid]
                if entry_id in seen:
                    continue
                seen.add(entry_id)
                out.append({"id": entry_id, "label": label,
                            "active": self.current in members,
                            "group": routes.RAIL_GROUPS.get(entry_id, "")})
            else:
                out.append({"id": rid, "label": routes.rail_route(rid).label,
                            "active": rid == self.current,
                            "group": routes.RAIL_GROUPS.get(rid, "")})
        return out

    @Property("QVariantList", notify=changed)
    def labTabs(self) -> list[dict]:
        """Pestañas internas de los laboratorios agrupados (Señales, Circuitos, Electrónica)."""
        group = routes.lab_group(self.current)
        if group is None:
            return []
        return [{"id": rid, "text": routes.rail_route(rid).label} for rid in group[2]]

    def set_exercise_count(self, count: int) -> None:
        """Los de la asignatura elegida en Practicar, para la columna de secciones."""
        text = str(count) if count else ""
        if text != self._exercise_count:
            self._exercise_count = text
            self.sectionsChanged.emit()  # sin tocar lo demás: puede llegar mientras se carga la pantalla

    # -- Biblioteca ---------------------------------------------------------------------------
    def _shelf_name(self) -> str:
        if self.current == "library/year":
            return f"{self._shelf_year}.º curso" if self._shelf_year else "Sin curso"
        subject = self.core.academic.get_subject(self._shelf_id) if self.core and self.current == "library/subject" else None
        return subject.name if subject else ""

    @Property(str, notify=changed)
    def shelfId(self) -> str:
        return self._shelf_id

    @Property(int, notify=changed)
    def shelfYear(self) -> int:
        return self._shelf_year

    def _library_sections(self) -> list[dict]:
        """«Todas» y «Favoritos», las que se están cursando y los cursos de la carrera."""
        here, out = self.current, []

        def add(key: str, label: str, active: bool, group: str = "", count: str = "", series: int = -1) -> None:
            out.append({"id": key, "label": label, "active": active, "group": group, "count": count, "series": series})
        files = self.core.library.files() if self.core else []
        add("learn/library", "Todas", here == "learn/library", "Biblioteca")
        add("library/saved", "Favoritos", here == "library/saved", count=str(sum(f.meta.favourite for f in files)))
        subjects = self.core.academic.all_subjects() if self.core else []
        opened = next((s for s in subjects if s.stable_id == self._shelf_id), None) if here == "library/subject" else None
        mine = sorted((s for s in subjects if s.state == "cursando"), key=lambda s: s.name)
        for n, s in enumerate(mine):
            add(f"library:{s.stable_id}", s.name, s is opened, "" if n else "Cursando",
                str(sum(f.subject_id == s.stable_id for f in files)), SERIES_OF.get(s.code, SERIES_OTHER))
        for n, year in enumerate(sorted({s.course for s in subjects}, key=lambda y: y or 99)):
            add(f"year:{year}", f"{year}.º curso" if year else "Sin curso",
                (here == "library/year" and year == self._shelf_year)
                or (opened is not None and opened not in mine and opened.course == year), "" if n else "Toda la carrera")
        add("learn/documents", "Documentos", here == "learn/documents", "Escribir")
        return out

    def _open_shelf(self, key: str) -> None:
        subject_id, resource_id, page = (*key.split("|"), "", "")[:3]
        if self.core is None or self.core.academic.get_subject(subject_id) is None:
            self.message.emit("Esa asignatura ya no existe")
            return
        changed = subject_id != self._shelf_id
        self._shelf_id = subject_id
        if self.current == "library/subject":
            if changed:
                self.changed.emit()
        else:
            self.go("library/subject")
        if resource_id:
            self.libraryFileRequested.emit(resource_id, int(page or 0))

    def _project_sections(self) -> list[dict]:
        """«Todos» y los proyectos vivos, por su nombre corto."""
        if self.core is None:
            return []
        inside = self.current.startswith("projects/")
        out = [{"id": "projects", "label": "Todos", "active": self.current == "projects", "group": "Proyectos"}]
        for p in self.core.projects.all():
            if p.status not in CLOSED:
                out.append({"id": p.stable_id, "label": self.core.projects.details(p.stable_id).short or p.title,
                            "active": inside and p.stable_id == self._project_id, "group": ""})
        out.append({"id": "reports", "label": routes.rail_route("reports").label,
                    "active": self.current == "reports", "group": "Salidas"})
        return out

    @Property("QVariantList", notify=changed)
    def crumbs(self) -> list[dict]:
        return [{"text": text, "id": target or ""}
                for text, target in routes.rail_crumbs(self._route(), self._subject, self._project, self._shelf_name())]

    @Property(bool, notify=changed)
    def canBack(self) -> bool:
        return self._history.can_back()

    @Property(bool, notify=changed)
    def canForward(self) -> bool:
        return self._history.can_forward()

    @Slot(str)
    def go(self, key: str) -> None:
        if key.startswith("project:"):  # con «|pestaña» y, en archivos, «|archivo»
            project_id, tab, file_id = (*key.split("|"), "", "")[:3]
            if self.openProject(project_id) and tab:
                self.go(f"projects/{tab}")
                if file_id:
                    self.fileRequested.emit(int(file_id), 0)
            return
        if key.startswith("subject:"):
            subject_id, _bar, tab = key.partition("|")
            if self.openSubject(subject_id) and tab:
                self.go(f"learn/subject/{tab}")
            return
        if key.startswith("do:"):
            route_id, _bar, what = key[len("do:"):].partition("|")
            self.go(route_id)
            self.asked.emit(route_id, what)
            return
        if key.startswith("tell:"):  # un enunciado escrito en el buscador
            self.tellRequested.emit(key[len("tell:"):])
            return
        if key.startswith("part:"):
            self.partRequested.emit(key[len("part:"):])
            return
        if key.startswith("day:"):
            self.go("calendar")
            self.asked.emit("calendar", key[len("day:"):])
            return
        if key.startswith("mistake:"):
            self.go("errors")
            self.mistakeRequested.emit(key[len("mistake:"):])
            return
        if key.startswith("engine:"):  # una función del motor, en la pantalla de su laboratorio
            tool = key[len("engine:"):]
            if area := engine_run.area_of(tool.partition(":")[0]):
                self.go(area)
                self.engineAsked.emit(area, tool)
            return
        if key.startswith("calculator:"):  # las de una pantalla ya hecha se abren en ella
            tool = key[len("calculator:"):].removeprefix("CI-CALC-")
            area = next((a for a, x in AREAS.items() if tool in x.examples), "")
            self.go(f"engineering/{area or 'calculators'}")
            if area:
                self.asked.emit(f"engineering/{area}", tool)
            return
        if key.startswith("digital:"):
            self.go("engineering/digital-logic")
            self.asked.emit("engineering/digital-logic", key[len("digital:"):])
            return
        if key.startswith("exercise:"):
            self.exerciseRequested.emit(key[len("exercise:"):])
            return
        if key.startswith("topic:"):
            subject_id, topic_id, concept = (*key[len("topic:"):].split("|"), "", "")[:3]
            self.go("practice/exercises")
            self.topicRequested.emit(subject_id, topic_id, concept)
            return
        if key.startswith("library:"):
            self._open_shelf(key[len("library:"):])
            return
        if key.startswith("year:"):
            self._shelf_year = int(key[len("year:"):])
            if self.current == "library/year":
                self.changed.emit()
            key = "library/year"
        route = routes.rail_route(key)
        if route is None or route.id == self.current:
            return
        self._history.push(route.id)
        if self.core is not None and route.id in routes.rail_entry("labs")[2][1:]:
            # «Seguir donde lo dejaste»; misma lista que la app de widgets
            state_store.push_recent_route(route.id, f"Laboratorios › {route.label}")
        self.changed.emit()

    @Slot(str)
    def setSubject(self, name: str) -> None:
        self._subject, self._subject_id, self._term = name, "", ""
        self.changed.emit()

    @Slot(str, result=bool)
    def openSubject(self, stable_id: str) -> bool:
        subject = self.core.academic.get_subject(stable_id) if self.core else None
        if subject is None:
            self.message.emit("Esa asignatura ya no existe")
            return False
        self._subject_id = stable_id
        self.reloadSubject()
        try:
            self.core.search_history.record_recent(
                "asignatura", stable_id, subject.name, "learn/subject/summary")
        except Exception:
            pass  # los recientes son una comodidad; nunca bloquean la navegación
        self.go("learn/subject/summary")
        self.changed.emit()
        return True

    def reloadSubject(self) -> None:
        """Tras editar la asignatura abierta: el nombre y el curso de la barra superior."""
        subject = self.core.academic.get_subject(self._subject_id)
        self._subject, self._term = subject.name, subject.term_id
        self.changed.emit()

    @Slot(str, result=bool)
    def openProject(self, stable_id: str) -> bool:
        if self.core is None or not any(p.stable_id == stable_id for p in self.core.projects.all()):
            self.message.emit("Ese proyecto ya no existe")
            return False
        self._project_id = stable_id
        self.reloadProject()
        try:
            home.project_opened(self.core, stable_id)
        except Exception:
            pass  # como con las asignaturas: no bloquea la navegación
        self.go("projects/summary")
        return True

    def openProjectQuietly(self, stable_id: str) -> None:
        """El proyecto con el que se trabaja, sin salir de la pantalla."""
        self._project_id = stable_id
        self.reloadProject()

    def reloadProject(self) -> None:
        """El nombre de las migas y la columna de proyectos, tras un cambio."""
        found = next((p for p in self.core.projects.all() if p.stable_id == self._project_id), None)
        if found is None:
            self._project_id = self._project = ""
        else:
            self._project = self.core.projects.details(found.stable_id).short or found.title
        self.changed.emit()

    @Slot()
    def back(self) -> None:
        if self._history.back() is not None:
            self.changed.emit()

    @Slot()
    def forward(self) -> None:
        if self._history.forward() is not None:
            self.changed.emit()


class ShellView(QQuickView):
    """Ventana QML nativa (renderizado Direct3D/RHI directo, sin doble pintado de QQuickWidget)."""

    def windowTitle(self) -> str:  # noqa: N802 — compatibilidad con QWidget
        return self.title()

    def setWindowTitle(self, text: str) -> None:  # noqa: N802
        self.setTitle(text)

    def windowIcon(self):  # noqa: N802
        return self.icon()

    def setWindowIcon(self, icon) -> None:  # noqa: N802
        self.setIcon(icon)

    def saveGeometry(self) -> QByteArray:  # noqa: N802
        import json
        g = self.geometry()
        return QByteArray(json.dumps([g.x(), g.y(), g.width(), g.height()]).encode("utf-8"))

    def restoreGeometry(self, raw) -> bool:  # noqa: N802
        import json
        try:
            data = bytes(raw) if isinstance(raw, QByteArray) else raw
            x, y, w, h = json.loads(data.decode("utf-8"))
            self.setGeometry(int(x), int(y), int(w), int(h))
            return True
        except Exception:
            return False


def _wire_shell(widget, nav: Nav, mode: str = "light", contrast: str = "normal",
                vision: str = "normal") -> None:
    """Registra tema, puentes y proveedores de imágenes en un QQuickWidget o QQuickView."""
    qml_base.install(widget.engine(), mode, contrast, vision)
    nav.setParent(widget)
    widget.rootContext().setContextProperty("nav", nav)
    for name, bridge in (("orbit", OrbitBridge), ("maneuver", ManeuverBridge),
                         ("coverage", CoverageBridge), ("link", LinkBridge)):
        widget.rootContext().setContextProperty(name, bridge(widget))
    widget.rootContext().setContextProperty("labs", LabsBridge(nav.core, widget))
    widget.rootContext().setContextProperty("agenda", CalendarBridge(nav.core, widget))
    widget.rootContext().setContextProperty("home", HomeBridge(nav, widget))
    widget.rootContext().setContextProperty("plan", PlanBridge(nav.core, widget))
    widget.rootContext().setContextProperty("sheet", CourseBridge(nav, widget))
    board = ProjectsBridge(nav, widget)
    widget.engine().addImageProvider("project", Pictures(board))
    widget.rootContext().setContextProperty("board", board)
    widget.rootContext().setContextProperty("notebook", ErrorsBridge(nav, widget))
    report = ReportsBridge(nav, widget)
    widget.engine().addImageProvider("report", ReportPictures(report))
    widget.rootContext().setContextProperty("report", report)
    desk = DocumentsBridge(nav, widget)
    widget.engine().addImageProvider("desk", DocumentPictures(desk))
    widget.rootContext().setContextProperty("desk", desk)
    shelf = LibraryBridge(nav, widget)
    widget.engine().addImageProvider("library", LibraryPictures(shelf))
    widget.engine().addImageProvider("covers", shelf.covers)
    widget.rootContext().setContextProperty("shelf", shelf)
    bench = BenchBridge(nav, widget)
    widget.rootContext().setContextProperty("bench", bench)
    widget.rootContext().setContextProperty("sim", SimBridge(nav, bench, widget))
    widget.rootContext().setContextProperty("turn", TransformBridge(nav, bench, widget))
    widget.rootContext().setContextProperty("lab", LabBridge(nav, bench, widget))
    widget.rootContext().setContextProperty("curves", CurvesBridge(nav, bench, widget))
    widget.rootContext().setContextProperty("filters", FiltersBridge(nav, bench, widget))
    loop = ControlBridge(nav, widget)
    widget.rootContext().setContextProperty("loop", loop)
    widget.rootContext().setContextProperty("identify", IdentifyBridge(nav, loop, widget))
    states = StatesBridge(nav, widget)
    widget.rootContext().setContextProperty("statelab", states)
    widget.rootContext().setContextProperty("linearize", LinearizeBridge(nav, loop, states, widget))
    widget.rootContext().setContextProperty("cable", CableBridge(nav, widget))
    widget.rootContext().setContextProperty("converter", ConverterBridge(nav, loop, widget))
    widget.rootContext().setContextProperty("gum", BudgetBridge(nav, widget))
    widget.rootContext().setContextProperty("smith", SmithBridge(nav, bench, widget))
    widget.rootContext().setContextProperty("kit", ToolsBridge(nav, widget))
    dsys, conv = DiscreteBridge(nav, widget), ConvolutionBridge(nav, widget)
    widget.rootContext().setContextProperty("dsys", dsys)
    widget.rootContext().setContextProperty("conv", conv)
    widget.rootContext().setContextProperty("signalex", SignalsDrillBridge(nav, (conv, dsys), widget))
    widget.rootContext().setContextProperty("fou", FourierBridge(nav, widget))
    widget.rootContext().setContextProperty("mux", MultiplexBridge(nav, widget))
    widget.rootContext().setContextProperty("dft", DftBridge(nav, widget))
    widget.rootContext().setContextProperty("ear", AudioBridge(nav, widget))
    widget.rootContext().setContextProperty("spec", FilterDesignBridge(nav, widget))
    widget.rootContext().setContextProperty("comms", CommsBridge(nav, widget))
    maths = MathBridge(nav, widget)
    widget.rootContext().setContextProperty("maths", maths)
    widget.rootContext().setContextProperty("mathex", MathDrillBridge(nav, maths, widget))
    widget.rootContext().setContextProperty("mathgraph", MathGraphBridge(nav, maths, widget))
    physics = PhysicsBridge(nav, widget)
    widget.rootContext().setContextProperty("physics", physics)
    widget.rootContext().setContextProperty("physex", PhysicsDrillBridge(nav, physics, widget))
    truth, place = LogicTableBridge(nav, widget), LogicPlaceBridge(nav, widget)
    widget.rootContext().setContextProperty("logictable", truth)
    widget.rootContext().setContextProperty("logic", place)
    widget.rootContext().setContextProperty("logicwaves", waves := LogicWavesBridge(nav, place, truth, widget))
    widget.rootContext().setContextProperty("logicserial", LogicSerialBridge(nav, waves, widget))
    widget.rootContext().setContextProperty("logicdraw", drawing := LogicDrawBridge(nav, place, truth, waves, widget))
    widget.rootContext().setContextProperty("logicplay", player := LogicPlaybackBridge(place, drawing, waves, widget))
    widget.rootContext().setContextProperty("logicfaults", faults := LogicFaultsBridge(nav, truth, drawing, widget))
    widget.rootContext().setContextProperty("logicbridges", LogicBridgesBridge(nav, faults, widget))
    widget.rootContext().setContextProperty("logicprobe", LogicProbeBridge(nav, faults, player, widget))
    widget.rootContext().setContextProperty("logicdelay", LogicDelayBridge(drawing, widget))
    widget.rootContext().setContextProperty("logicboard", LogicBoardBridge(drawing, widget))
    drawing.faults = faults
    widget.rootContext().setContextProperty("logicstates", states := LogicStatesBridge(nav, place, truth, drawing, widget))
    drawing.cycle = states
    widget.rootContext().setContextProperty("logicregisters", registers := LogicRegistersBridge(nav, place, drawing, widget))
    widget.rootContext().setContextProperty("logicasmd", LogicAsmdBridge(nav, states, registers, widget))
    widget.rootContext().setContextProperty("logicgroup", LogicGroupBridge(nav, states, registers, widget))
    widget.rootContext().setContextProperty("logiccpu", LogicCpuBridge(nav, widget))
    widget.rootContext().setContextProperty("logiccache", LogicCacheBridge(nav, widget))
    widget.rootContext().setContextProperty("logicwalk", LogicWalkBridge(nav, widget))
    widget.rootContext().setContextProperty("logicpipe", LogicPipelineBridge(nav, widget))
    widget.rootContext().setContextProperty("logiccross", LogicCrossingBridge(nav, widget))
    widget.rootContext().setContextProperty("logicpower", LogicPowerBridge(nav, widget))
    widget.rootContext().setContextProperty("logicirq", LogicInterruptsBridge(nav, widget))
    widget.rootContext().setContextProperty("logicmemtime", LogicMemoryTimeBridge(nav, widget))
    widget.rootContext().setContextProperty("logicmemory", LogicMemoryBridge(nav, widget))
    widget.rootContext().setContextProperty("logicphases", LogicPhasesBridge(nav, place, drawing, widget))
    widget.rootContext().setContextProperty("logictimes", times := LogicTimingBridge(nav, place, drawing, widget))
    drawing.pace = times
    widget.rootContext().setContextProperty("logicasync", loops := LogicAsyncBridge(nav, place, drawing, widget))
    drawing.loops = loops
    widget.rootContext().setContextProperty("logicripple", ripple := LogicRippleBridge(nav, place, drawing, widget))
    drawing.ripple = ripple
    widget.rootContext().setContextProperty("logicphoto", LogicPhotoBridge(nav, place, truth, drawing, waves, states, widget))
    widget.rootContext().setContextProperty("cmos", CmosBridge(nav, place, truth, widget))
    widget.rootContext().setContextProperty("logickit", LogicCalcsBridge(nav, place, truth, widget))
    widget.rootContext().setContextProperty("physdata", PhysicsDataBridge(nav, physics, widget))
    widget.rootContext().setContextProperty("physplay", PhysicsPlayBridge(nav, physics, widget))
    widget.rootContext().setContextProperty("physfix", PhysicsCorrectBridge(nav, physics, widget))
    widget.rootContext().setContextProperty("engine", EngineBridge(nav, widget))
    widget.rootContext().setContextProperty("samples", SamplesBridge(nav, widget))
    for name, bridge in (("drill", ExercisesBridge), ("trials", MocksBridge), ("dayplan", DailyPlanBridge),
                         ("mastery", MasteryBridge)):
        widget.rootContext().setContextProperty(name, bridge(nav, widget))
    widget.rootContext().setContextProperty("settings", SettingsBridge(nav, widget))
    finder = PaletteBridge(nav, widget)
    widget.rootContext().setContextProperty("finder", finder)
    nav.searchRequested.connect(finder.toggle)
    context = widget.rootContext().contextProperty
    nav.tellRequested.connect(lambda what: lab_sections.tell(what, nav.go, context))
    nav.partRequested.connect(lambda key: lab_sections.visit(key, nav.go, context))
    report.lab, report.sim = context("lab"), context("sim")
    widget.rootContext().setContextProperty("notes", NotesBridge(nav, desk, {name: context(name) for name in NotesBridge.SOURCES}, widget))
    widget.rootContext().setContextProperty("films", FilmsBridge(nav, {name: context(name) for name in FILMS}, widget))
    widget.setSource(QUrl.fromLocalFile(str(qml_base.QML_DIR / "Shell.qml")))


def create_shell(nav: Nav, mode: str = "light", contrast: str = "normal",
                 vision: str = "normal") -> QQuickWidget:
    """El marco montado en un QQuickWidget (usado por las pruebas y durante la migración)."""
    widget = QQuickWidget()
    widget.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
    _wire_shell(widget, nav, mode, contrast, vision)
    return widget


def create_view(nav: Nav, mode: str = "light", contrast: str = "normal",
                vision: str = "normal") -> ShellView:
    """El marco montado en una ventana QML nativa (QQuickView) para máximo rendimiento en escritorio."""
    view = ShellView()
    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    _wire_shell(view, nav, mode, contrast, vision)
    return view
