# SPDX-License-Identifier: MIT
"""Carga perezosa de puentes QML por nombre y por ruta.

Evita importar los ~80 módulos de laboratorios al arrancar la aplicación: solo se
crean los puentes que usa la pantalla abierta (o todos de golpe con ``load_all``
cuando las pruebas necesitan el árbol completo de ``QQuickWidget``).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping

EAGER_BRIDGES: tuple[str, ...] = (
    "home", "finder", "settings", "labs", "report", "desk", "notes", "films",
)

ROUTE_BRIDGES: dict[str, tuple[str, ...]] = {
    "home": ("home",),
    "calendar": ("agenda",),
    "labs": ("labs",),
    "labs/exam": ("examsolver",),
    "learn/subjects": ("plan",),
    "learn/library": ("shelf",),
    "library/saved": ("shelf",),
    "library/subject": ("shelf",),
    "library/year": ("shelf",),
    "learn/documents": ("desk",),
    "projects": ("board",),
    "reports": ("report", "lab", "sim"),
    "errors": ("notebook",),
    "practice/exercises": ("drill",),
    "practice/exercise": ("drill",),
    "practice/sessions": ("trials",),
    "practice/plan": ("dayplan",),
    "learn/mastery": ("mastery",),
    "settings": ("settings",),
    "engineering/aerospace": ("orbit", "maneuver", "coverage", "link", "engine"),
    "engineering/circuits": ("bench", "engine", "board"),
    "engineering/analysis": ("sim", "bench", "engine"),
    "engineering/transform": ("turn", "bench", "engine"),
    "engineering/lab": ("lab", "bench", "engine"),
    "engineering/devices": ("curves", "kit", "engine"),
    "engineering/analog": ("filters", "kit", "engine"),
    "engineering/control": ("loop", "identify", "statelab", "linearize", "kit", "engine"),
    "engineering/measurement": ("gum", "kit", "engine"),
    "engineering/rf": ("smith", "kit", "engine"),
    "engineering/power": ("converter", "cable", "kit", "engine"),
    "engineering/calculators": ("kit", "engine"),
    "engineering/signals": ("dsys", "engine"),
    "engineering/fourier": ("fou", "engine"),
    "engineering/convolution": ("conv", "engine"),
    "engineering/multiplex": ("mux", "engine"),
    "engineering/dft": ("dft", "engine"),
    "engineering/listen": ("ear", "engine"),
    "engineering/filter-design": ("spec", "engine"),
    "engineering/comms": ("comms", "engine"),
    "engineering/samples": ("samples", "engine"),
    "engineering/signals-drill": ("signalex", "engine"),
    "learn/math": ("maths", "mathex", "mathgraph", "engine", "board"),
    "learn/physics": ("physics", "physex", "physdata", "physplay", "physfix", "engine", "board"),
    "engineering/digital-logic": (
        "logictable", "logic", "logicwaves", "logicserial", "logicdraw",
        "logicplay", "logicfaults", "logicbridges", "logicprobe", "logicdelay",
        "logicboard", "logicstates", "logicregisters", "logicasmd", "logicgroup",
        "logiccpu", "logiccache", "logicwalk", "logicpipe", "logiccross",
        "logicpower", "logicirq", "logicmemtime", "logicmemory", "logicphases",
        "logictimes", "logicasync", "logicripple", "logicphoto", "cmos",
        "logickit", "engine",
    ),
}

ALL_BRIDGES: tuple[str, ...] = (
    "orbit", "maneuver", "coverage", "link",
    "labs", "agenda", "home", "plan", "sheet", "board", "notebook", "report", "desk", "shelf",
    "bench", "sim", "turn", "lab", "curves", "filters", "loop", "identify", "statelab",
    "linearize", "cable", "converter", "gum", "smith", "kit",
    "dsys", "conv", "signalex", "fou", "mux", "dft", "ear", "spec", "comms",
    "maths", "mathex", "mathgraph", "physics", "physex",
    "logictable", "logic", "logicwaves", "logicserial", "logicdraw", "logicplay",
    "logicfaults", "logicbridges", "logicprobe", "logicdelay", "logicboard",
    "logicstates", "logicregisters", "logicasmd", "logicgroup", "logiccpu",
    "logiccache", "logicwalk", "logicpipe", "logiccross", "logicpower", "logicirq",
    "logicmemtime", "logicmemory", "logicphases", "logictimes", "logicasync",
    "logicripple", "logicphoto", "cmos", "logickit",
    "physdata", "physplay", "physfix", "engine", "samples",
    "drill", "trials", "dayplan", "mastery", "settings", "finder", "notes", "films", "examsolver",
)


class _LazySources(Mapping[str, object]):
    """Diccionario perezoso de puentes para NotesBridge y FilmsBridge."""

    def __init__(self, pool: BridgePool, names: tuple[str, ...] | set[str]) -> None:
        self._pool = pool
        self._names = tuple(names)

    def __getitem__(self, key: str) -> object:
        if key not in self._names:
            raise KeyError(key)
        return self._pool.get(key)

    def __iter__(self) -> Iterator[str]:
        return iter(self._names)

    def __len__(self) -> int:
        return len(self._names)


class BridgePool:
    """Crea y registra cada puente QML en ``host.rootContext()`` la primera vez que se necesita."""

    def __init__(self, host, nav) -> None:
        self.host = host
        self.nav = nav
        self._loaded: dict[str, object] = {}

    def _put(self, name: str, obj: object) -> object:
        self._loaded[name] = obj
        self.host.rootContext().setContextProperty(name, obj)
        return obj

    def get(self, name: str) -> object:
        if name in self._loaded:
            return self._loaded[name]
        obj = self._build(name)
        return self._put(name, obj)

    def ensure_for_route(self, route_id: str) -> None:
        if route_id.startswith("learn/subject/"):
            names: tuple[str, ...] = ("sheet", "plan")
        elif route_id.startswith("projects/"):
            names = ("board",)
        else:
            names = ROUTE_BRIDGES.get(route_id, ())
        for name in names:
            self.get(name)
        if route_id == "reports":
            report = self.get("report")
            report.lab = self.get("lab")
            report.sim = self.get("sim")

    def load_all(self) -> None:
        for name in ALL_BRIDGES:
            self.get(name)
        report = self.get("report")
        report.lab = self.get("lab")
        report.sim = self.get("sim")

    def _build(self, name: str) -> object:  # noqa: C901, PLR0911, PLR0912 — tabla de fábricas
        w, nav = self.host, self.nav
        if name == "orbit":
            from .qml_orbit import OrbitBridge
            return OrbitBridge(w)
        if name == "maneuver":
            from .qml_maneuver import ManeuverBridge
            return ManeuverBridge(w)
        if name == "coverage":
            from .qml_coverage import CoverageBridge
            return CoverageBridge(w)
        if name == "link":
            from .qml_link import LinkBridge
            return LinkBridge(w)
        if name == "labs":
            from .qml_labs import LabsBridge
            return LabsBridge(nav.core, w)
        if name == "agenda":
            from .qml_calendar import CalendarBridge
            return CalendarBridge(nav.core, w)
        if name == "home":
            from .qml_home import HomeBridge
            return HomeBridge(nav, w)
        if name == "plan":
            from .qml_subjects import PlanBridge
            return PlanBridge(nav.core, w)
        if name == "sheet":
            from .qml_subjects import CourseBridge
            return CourseBridge(nav, w)
        if name == "board":
            from .qml_projects import Pictures, ProjectsBridge
            board = ProjectsBridge(nav, w)
            w.engine().addImageProvider("project", Pictures(board))
            return board
        if name == "notebook":
            from .qml_errors import ErrorsBridge
            return ErrorsBridge(nav, w)
        if name == "report":
            from .qml_reports import ReportPictures, ReportsBridge
            report = ReportsBridge(nav, w)
            w.engine().addImageProvider("report", ReportPictures(report))
            return report
        if name == "desk":
            from .qml_documents import DocumentPictures, DocumentsBridge
            desk = DocumentsBridge(nav, w)
            w.engine().addImageProvider("desk", DocumentPictures(desk))
            return desk
        if name == "shelf":
            from .qml_library import LibraryBridge, LibraryPictures
            shelf = LibraryBridge(nav, w)
            w.engine().addImageProvider("library", LibraryPictures(shelf))
            w.engine().addImageProvider("covers", shelf.covers)
            return shelf
        if name == "bench":
            from .qml_bench import BenchBridge
            return BenchBridge(nav, w)
        if name == "sim":
            from .qml_sim import SimBridge
            return SimBridge(nav, self.get("bench"), w)
        if name == "turn":
            from .qml_transform import TransformBridge
            return TransformBridge(nav, self.get("bench"), w)
        if name == "lab":
            from .qml_lab import LabBridge
            return LabBridge(nav, self.get("bench"), w)
        if name == "curves":
            from .qml_devices import CurvesBridge
            return CurvesBridge(nav, self.get("bench"), w)
        if name == "filters":
            from .qml_filters import FiltersBridge
            return FiltersBridge(nav, self.get("bench"), w)
        if name == "loop":
            from .qml_control import ControlBridge
            return ControlBridge(nav, w)
        if name == "identify":
            from .qml_identify import IdentifyBridge
            return IdentifyBridge(nav, self.get("loop"), w)
        if name == "statelab":
            from .qml_states import StatesBridge
            return StatesBridge(nav, w)
        if name == "linearize":
            from .qml_linearize import LinearizeBridge
            return LinearizeBridge(nav, self.get("loop"), self.get("statelab"), w)
        if name == "cable":
            from .qml_cable import CableBridge
            return CableBridge(nav, w)
        if name == "converter":
            from .qml_converter import ConverterBridge
            return ConverterBridge(nav, self.get("loop"), w)
        if name == "gum":
            from .qml_budget import BudgetBridge
            return BudgetBridge(nav, w)
        if name == "smith":
            from .qml_smith import SmithBridge
            return SmithBridge(nav, self.get("bench"), w)
        if name == "kit":
            from .qml_devices import ToolsBridge
            return ToolsBridge(nav, w)
        if name == "dsys":
            from .qml_discrete import DiscreteBridge
            return DiscreteBridge(nav, w)
        if name == "conv":
            from .qml_convolution import ConvolutionBridge
            return ConvolutionBridge(nav, w)
        if name == "signalex":
            from .qml_drill import SignalsDrillBridge
            return SignalsDrillBridge(nav, (self.get("conv"), self.get("dsys")), w)
        if name == "fou":
            from .qml_fourier import FourierBridge
            return FourierBridge(nav, w)
        if name == "mux":
            from .qml_multiplex import MultiplexBridge
            return MultiplexBridge(nav, w)
        if name == "dft":
            from .qml_dft import DftBridge
            return DftBridge(nav, w)
        if name == "ear":
            from .qml_audio import AudioBridge
            return AudioBridge(nav, w)
        if name == "spec":
            from .qml_filter_design import FilterDesignBridge
            return FilterDesignBridge(nav, w)
        if name == "comms":
            from .qml_comms import CommsBridge
            return CommsBridge(nav, w)
        if name == "maths":
            from .qml_math import MathBridge
            return MathBridge(nav, w)
        if name == "mathex":
            from .qml_drill import MathDrillBridge
            return MathDrillBridge(nav, self.get("maths"), w)
        if name == "mathgraph":
            from .qml_math_graph import MathGraphBridge
            return MathGraphBridge(nav, self.get("maths"), w)
        if name == "physics":
            from .qml_physics import PhysicsBridge
            return PhysicsBridge(nav, w)
        if name == "physex":
            from .qml_drill import PhysicsDrillBridge
            return PhysicsDrillBridge(nav, self.get("physics"), w)
        if name == "logictable":
            from .qml_logic_table import LogicTableBridge
            return LogicTableBridge(nav, w)
        if name == "logic":
            from .qml_logic_calcs import LogicPlaceBridge
            return LogicPlaceBridge(nav, w)
        if name == "logicwaves":
            from .qml_logic_waves import LogicWavesBridge
            return LogicWavesBridge(nav, self.get("logic"), self.get("logictable"), w)
        if name == "logicserial":
            from .qml_logic_serial import LogicSerialBridge
            return LogicSerialBridge(nav, self.get("logicwaves"), w)
        if name == "logicdraw":
            from .qml_logic_draw import LogicDrawBridge
            return LogicDrawBridge(nav, self.get("logic"), self.get("logictable"), self.get("logicwaves"), w)
        if name == "logicplay":
            from .qml_logic_playback import LogicPlaybackBridge
            return LogicPlaybackBridge(self.get("logic"), self.get("logicdraw"), self.get("logicwaves"), w)
        if name == "logicfaults":
            from .qml_logic_faults import LogicFaultsBridge
            faults = LogicFaultsBridge(nav, self.get("logictable"), self.get("logicdraw"), w)
            self.get("logicdraw").faults = faults
            return faults
        if name == "logicbridges":
            from .qml_logic_bridges import LogicBridgesBridge
            return LogicBridgesBridge(nav, self.get("logicfaults"), w)
        if name == "logicprobe":
            from .qml_logic_probe import LogicProbeBridge
            return LogicProbeBridge(nav, self.get("logicfaults"), self.get("logicplay"), w)
        if name == "logicdelay":
            from .qml_logic_delay import LogicDelayBridge
            return LogicDelayBridge(self.get("logicdraw"), w)
        if name == "logicboard":
            from .qml_logic_board import LogicBoardBridge
            return LogicBoardBridge(self.get("logicdraw"), w)
        if name == "logicstates":
            from .qml_logic_states import LogicStatesBridge
            states = LogicStatesBridge(nav, self.get("logic"), self.get("logictable"), self.get("logicdraw"), w)
            self.get("logicdraw").cycle = states
            return states
        if name == "logicregisters":
            from .qml_logic_registers import LogicRegistersBridge
            return LogicRegistersBridge(nav, self.get("logic"), self.get("logicdraw"), w)
        if name == "logicasmd":
            from .qml_logic_asmd import LogicAsmdBridge
            return LogicAsmdBridge(nav, self.get("logicstates"), self.get("logicregisters"), w)
        if name == "logicgroup":
            from .qml_logic_concurrent import LogicGroupBridge
            return LogicGroupBridge(nav, self.get("logicstates"), self.get("logicregisters"), w)
        if name == "logiccpu":
            from .qml_logic_cpu import LogicCpuBridge
            return LogicCpuBridge(nav, w)
        if name == "logiccache":
            from .qml_logic_cache import LogicCacheBridge
            return LogicCacheBridge(nav, w)
        if name == "logicwalk":
            from .qml_logic_walk import LogicWalkBridge
            return LogicWalkBridge(nav, w)
        if name == "logicpipe":
            from .qml_logic_pipeline import LogicPipelineBridge
            return LogicPipelineBridge(nav, w)
        if name == "logiccross":
            from .qml_logic_crossing import LogicCrossingBridge
            return LogicCrossingBridge(nav, w)
        if name == "logicpower":
            from .qml_logic_power import LogicPowerBridge
            return LogicPowerBridge(nav, w)
        if name == "logicirq":
            from .qml_logic_interrupts import LogicInterruptsBridge
            return LogicInterruptsBridge(nav, w)
        if name == "logicmemtime":
            from .qml_logic_memory_timing import LogicMemoryTimeBridge
            return LogicMemoryTimeBridge(nav, w)
        if name == "logicmemory":
            from .qml_logic_memory import LogicMemoryBridge
            return LogicMemoryBridge(nav, w)
        if name == "logicphases":
            from .qml_logic_phases import LogicPhasesBridge
            return LogicPhasesBridge(nav, self.get("logic"), self.get("logicdraw"), w)
        if name == "logictimes":
            from .qml_logic_timing import LogicTimingBridge
            times = LogicTimingBridge(nav, self.get("logic"), self.get("logicdraw"), w)
            self.get("logicdraw").pace = times
            return times
        if name == "logicasync":
            from .qml_logic_async import LogicAsyncBridge
            loops = LogicAsyncBridge(nav, self.get("logic"), self.get("logicdraw"), w)
            self.get("logicdraw").loops = loops
            return loops
        if name == "logicripple":
            from .qml_logic_ripple import LogicRippleBridge
            ripple = LogicRippleBridge(nav, self.get("logic"), self.get("logicdraw"), w)
            self.get("logicdraw").ripple = ripple
            return ripple
        if name == "logicphoto":
            from .qml_logic_photo import LogicPhotoBridge
            return LogicPhotoBridge(nav, self.get("logic"), self.get("logictable"), self.get("logicdraw"),
                                    self.get("logicwaves"), self.get("logicstates"), w)
        if name == "cmos":
            from .qml_cmos import CmosBridge
            return CmosBridge(nav, self.get("logic"), self.get("logictable"), w)
        if name == "logickit":
            from .qml_logic_calcs import LogicCalcsBridge
            return LogicCalcsBridge(nav, self.get("logic"), self.get("logictable"), w)
        if name == "physdata":
            from .qml_physics_data import PhysicsDataBridge
            return PhysicsDataBridge(nav, self.get("physics"), w)
        if name == "physplay":
            from .qml_physics_play import PhysicsPlayBridge
            return PhysicsPlayBridge(nav, self.get("physics"), w)
        if name == "physfix":
            from .qml_physics_correct import PhysicsCorrectBridge
            return PhysicsCorrectBridge(nav, self.get("physics"), w)
        if name == "engine":
            from .qml_engine import EngineBridge
            return EngineBridge(nav, w)
        if name == "samples":
            from .qml_samples import SamplesBridge
            return SamplesBridge(nav, w)
        if name == "drill":
            from .qml_exercises import ExercisesBridge
            return ExercisesBridge(nav, w)
        if name == "trials":
            from .qml_mocks import MocksBridge
            return MocksBridge(nav, w)
        if name == "dayplan":
            from .qml_mastery import DailyPlanBridge
            return DailyPlanBridge(nav, w)
        if name == "mastery":
            from .qml_mastery import MasteryBridge
            return MasteryBridge(nav, w)
        if name == "settings":
            from .qml_settings import SettingsBridge
            return SettingsBridge(nav, w)
        if name == "finder":
            from .qml_palette import PaletteBridge
            finder = PaletteBridge(nav, w)
            nav.searchRequested.connect(finder.toggle)
            return finder
        if name == "notes":
            from .qml_notes import NotesBridge
            return NotesBridge(nav, self.get("desk"), _LazySources(self, NotesBridge.SOURCES), w)
        if name == "films":
            from .qml_films import SOURCES as FILMS
            from .qml_films import FilmsBridge
            return FilmsBridge(nav, _LazySources(self, FILMS), w)
        if name == "examsolver":
            from .qml_exam_solver import ExamSolverBridge
            return ExamSolverBridge(nav.core, w)
        raise KeyError(f"Puente QML desconocido: {name}")
