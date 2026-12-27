"""Academic facade (Phase 4): the ONLY wiring point the UI may use.

UI imports application + domain. Never infrastructure, sqlite3, CAS, FTS.
Los servicios pesados (Circuitos, Señales, Digital, Aeroespacial, Práctica,
Sync, Authoring, PDF) se inicializan bajo demanda con ``@cached_property`` para
evitar penalizar el arranque de la ventana principal.
"""

from __future__ import annotations

from functools import cached_property
from pathlib import Path

from academic_core import startup_profile as profile
from academic_core.application.disk_space import DiskSpace
from academic_core.application.queries import AcademicQueries
from academic_core.application.restore import Restore
from academic_core.application.search import SimpleSearchService
from academic_core.application.security import AppLock
from academic_core.application.services import (
    AcademicService, GradingService, ResultsService, ScheduleService,
)
from academic_core.config import Settings
from academic_core.infrastructure import (
    AcademicRepository, CourseMaterialRepository, Database, EvaluationRepository,
    FileBlobStore, FtsResourceIndexer, GradebookRepository, GradingRepository,
    PersonalRepository, PlanningRepository, SchoolCalendarRepository,
    SearchHistoryRepository, SeriesRepository, SqliteResourceRecords,
    StudyRepository, StudySpaceRepository,
)


class AcademicApp:
    """Owns Database, repositories and services for one data directory."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._data_dir = Path(settings.storage.location)
        self.db = Database(self._data_dir / "academic.db")
        self.db.connect().close()
        profile.mark("facade:bd")
        self._cas_root = Path(settings.ingest.cas_dir or self._data_dir / "cas")
        self.blobs = FileBlobStore(self._cas_root)
        self.academic = AcademicRepository(self.db)
        self.planning = PlanningRepository(self.db)
        self.grading_repo = GradingRepository(self.db)
        self.gradebook = GradebookRepository(self.db)
        self.study = StudyRepository(self.db)
        self.records = SqliteResourceRecords(self.db)
        self.fts = FtsResourceIndexer(self.db)
        self.svc = AcademicService(self.academic)
        self.grading = GradingService(self.grading_repo)
        self.results = ResultsService(self.gradebook)
        self.schedule = ScheduleService(self.planning)
        self.queries = AcademicQueries(self.academic, self.planning,
                                       self.grading_repo, self.gradebook)
        self.search = SimpleSearchService(self.academic, self.planning)
        self.restore = Restore(self._data_dir, self._cas_root)
        self.disk = DiskSpace(self.db.path, self._data_dir, self._cas_root)
        self.lock = AppLock()
        self.evaluations = EvaluationRepository(self.db)
        self.course_material = CourseMaterialRepository(self.db)
        self.study_spaces = StudySpaceRepository(self.db)
        self.series = SeriesRepository(self.db)
        self.personal = PersonalRepository(self.db)
        profile.mark("facade:servicios")

    # -- Servicios cargados bajo demanda (misma API pública) ------------------

    @cached_property
    def ingest(self):
        from academic_core.application.ingest import IngestionService

        svc = IngestionService(
            self.blobs, self.records, self.fts, self.academic, self.planning,
            max_bytes=self.settings.ingest.max_bytes)
        svc.derived_text = self.documents.derived_text
        return svc

    @cached_property
    def documents(self):
        from academic_core.application.documents import DocumentService

        return DocumentService(self.blobs, self.records, self.db, indexer=self.fts)

    @cached_property
    def backup(self):
        from academic_core.application.backup import BackupService

        return BackupService(self.db.path)

    @cached_property
    def io(self):
        from academic_core.application.academic_io import AcademicIO

        return AcademicIO(self)

    @cached_property
    def authoring_store(self):
        from academic_core.infrastructure import AuthoringStore

        return AuthoringStore(self.db)

    @cached_property
    def authoring(self):
        from academic_core.application.authoring import AuthoringService

        return AuthoringService(
            self.blobs, self.records, self.fts, self.documents,
            self.authoring_store, self.academic, self.planning,
            autosave_dir=self._data_dir / "autosave")

    @cached_property
    def engineering(self):
        from academic_core.application.circuits import CircuitsService
        from academic_core.infrastructure import EngineeringRepository

        return CircuitsService(EngineeringRepository(self.db), self.authoring_store)

    @cached_property
    def error_answers(self):
        from academic_core.infrastructure.error_notebook import ErrorNotebookRepository

        return ErrorNotebookRepository(self.db)

    @cached_property
    def circuit_exercises(self):
        from academic_core.application.circuits_exercises import CircuitExercisesService
        from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository

        return CircuitExercisesService(CircuitExercisesRepository(self.db), self.error_answers)

    @cached_property
    def aero_exercises(self):
        from academic_core.application.aero_exercises import AeroExerciseService
        from academic_core.infrastructure.aero_exercises import AeroExercisesRepository

        return AeroExerciseService(AeroExercisesRepository(self.db))

    @cached_property
    def statement_reader(self):
        if self.settings.ai.provider == "ollama":
            from academic_core.infrastructure.llm import LocalReader

            return LocalReader(self.settings.ai.ollama_host, self.settings.ai.model)
        return None

    @cached_property
    def circuit_tutor(self):
        from academic_core.application.circuits_tutor import CircuitTutorService
        from academic_core.infrastructure.circuit_tutor import CircuitTutorRepository

        vision = None
        if self.settings.ai.provider == "ollama" and self.settings.ai.vision_model:
            from academic_core.infrastructure.llm import OllamaProvider

            vision = OllamaProvider(self.settings.ai.ollama_host, self.settings.ai.vision_model)
        return CircuitTutorService(CircuitTutorRepository(self.db), proveedor_vision=vision)

    @cached_property
    def assessment_repo(self):
        from academic_core.infrastructure import AssessmentRepository

        return AssessmentRepository(self.db)

    @cached_property
    def assessment(self):
        from academic_core.application.assessment import AssessmentService

        return AssessmentService(repo=self.assessment_repo)

    @cached_property
    def stirling(self):
        from academic_core.pdf.stirling import StirlingRuntime

        return StirlingRuntime(self.settings.tools.stirling_url)

    @cached_property
    def lab(self):
        from academic_core.application.lab_service import LabService

        return LabService(self.settings.simulation.ngspice_path)

    @cached_property
    def exercises(self):
        from academic_core.application.exercise_service import ExerciseService

        return ExerciseService(self.engineering)

    @cached_property
    def simulation(self):
        from academic_core.application.simulation_service import SimulationService

        return SimulationService(self.lab)

    @cached_property
    def digital(self):
        from academic_core.application.digital_service import DigitalAnalysisService

        return DigitalAnalysisService()

    @cached_property
    def explain(self):
        from academic_core.application.explain_service import ExplainService

        return ExplainService(self.engineering, self.digital)

    @cached_property
    def signals(self):
        from academic_core.application.signals_service import SignalsService

        return SignalsService()

    @cached_property
    def evaluation(self):
        from academic_core.application.academic_mgmt import EvaluationService

        return EvaluationService(self.academic, self.evaluations)

    @cached_property
    def school_calendar(self):
        from academic_core.application.school_calendar import SchoolCalendar

        return SchoolCalendar(SchoolCalendarRepository(self.db), self.series, self.personal)

    @cached_property
    def career(self):
        from academic_core.application.academic_mgmt import CareerService

        return CareerService(self.academic, self.planning, self.evaluation,
                             self.course_material, self.study_spaces, self.series,
                             self.personal, self.school_calendar)

    @cached_property
    def material(self):
        from academic_core.application.academic_mgmt import CourseMaterialService

        return CourseMaterialService(self.academic, self.course_material,
                                     self.study_spaces, self.planning, self.ingest)

    @cached_property
    def calendar(self):
        from academic_core.application.calendar import CalendarService

        return CalendarService(self.academic, self.planning, self.series,
                               self.study_spaces, self.school_calendar)

    @cached_property
    def plans(self):
        from academic_core.application.academic_mgmt import PlanningService

        return PlanningService(self.academic, self.personal)

    @cached_property
    def knowledge(self):
        from academic_core.application.knowledge import KnowledgeService

        return KnowledgeService(self.academic, self.documents, self.records,
                                self.course_material, self.evaluation)

    @cached_property
    def projects(self):
        from academic_core.application import digital_proyectos
        from academic_core.application.projects import ProjectService
        from academic_core.infrastructure.project_store import ProjectWorkspaceRepository

        return ProjectService(
            ProjectWorkspaceRepository(self.db), self.planning, self.academic, self.svc, self.engineering,
            digital_proyectos.servicio(self.db, self.academic), self.blobs, self.personal)

    @cached_property
    def reports(self):
        from academic_core.application.reports import ReportService

        return ReportService(self.projects)

    @cached_property
    def unified_search(self):
        from academic_core.application.search import UnifiedSearchService

        return UnifiedSearchService(self.academic, self.planning,
                                    self.course_material, self.personal,
                                    self.fts, self.projects)

    @cached_property
    def migration(self):
        from academic_core.application.gestion_migration import GestionMigrationService

        return GestionMigrationService(self.db, self.blobs, self.records, self.fts,
                                       self.academic, self.backup)

    @cached_property
    def search_history(self):
        from academic_core.application.search_history import SearchHistoryService

        return SearchHistoryService(SearchHistoryRepository(self.db))

    @cached_property
    def notify(self):
        from academic_core.application.notify import NotificationService

        return NotificationService(self.academic, self.planning,
                                   self.material, self.study_spaces)

    @cached_property
    def preferences(self):
        from academic_core.application.personal import PreferencesService

        return PreferencesService(self.personal)

    @cached_property
    def sync_store(self):
        from academic_core.infrastructure.sync_store import SyncLogRepository

        return SyncLogRepository(self.db)

    @cached_property
    def device_id(self):
        from academic_core.application.sync import ensure_device_id

        return ensure_device_id(self.personal)

    @cached_property
    def sync(self):
        from academic_core.application.sync import SyncService

        return SyncService(self.personal, SearchHistoryRepository(self.db),
                           self.sync_store, self.device_id, circuits=self.engineering)

    @cached_property
    def cloud_transport(self):
        from academic_core.infrastructure.cloud_transport import (
            MemoryCloudTransport,
            OneDriveFolderTransport,
        )

        folder = str(getattr(self.settings.providers, "onedrive_folder", "") or "")
        return OneDriveFolderTransport(folder) if folder else MemoryCloudTransport()

    @cached_property
    def cloud_sync(self):
        from academic_core.application.cloud_sync import CloudSyncService

        return CloudSyncService(self.sync, self.sync_store,
                                self.cloud_transport, self.device_id)

    @cached_property
    def qbank(self):
        from academic_core.infrastructure import QBankRepository

        return QBankRepository(self.db)

    @cached_property
    def bank_ingest(self):
        from academic_core.application.bank_ingest import BankIngestionService

        return BankIngestionService(self.academic, self.personal, self.qbank)

    @cached_property
    def correction(self):
        from academic_core.application.correction import CorrectionService

        return CorrectionService(self.assessment_repo, self.qbank, self.assessment)

    @cached_property
    def mastery_repo(self):
        from academic_core.infrastructure import MasteryRepository

        return MasteryRepository(self.db)

    @cached_property
    def mastery(self):
        from academic_core.application.mastery import MasteryService

        return MasteryService(self.mastery_repo, self.academic, self.personal)

    @cached_property
    def adaptive(self):
        from academic_core.application.adaptive import AdaptiveService

        return AdaptiveService(self.qbank, self.mastery_repo, self.academic)

    @cached_property
    def tutor(self):
        from academic_core.application.tutor import TutorService
        from academic_core.infrastructure import NullProvider, TutorRepository

        return TutorService(NullProvider(), TutorRepository(self.db))

    @cached_property
    def practice(self):
        from academic_core.application.practice import PracticeService

        return PracticeService(
            qbank=self.qbank, ingest=self.bank_ingest, assessments=self.assessment,
            correction=self.correction, mastery=self.mastery, adaptive=self.adaptive,
            tutor=self.tutor, personal=self.personal, academic=self.academic)

    @cached_property
    def _library_repo(self):
        from academic_core.infrastructure.library import LibraryRepository

        return LibraryRepository(self.db)

    @cached_property
    def library(self):
        from academic_core.application.library import LibraryService

        return LibraryService(self._library_repo, self)

    @cached_property
    def error_notebook(self):
        from academic_core.application import digital_ejercicios
        from academic_core.application.error_notebook import ErrorNotebookService

        return ErrorNotebookService(
            self.error_answers, circuits=self.circuit_exercises, digital=digital_ejercicios.servicio(self.db),
            aero=self.aero_exercises, academic=self.academic, personal=self.personal, projects=self.projects,
            library=self._library_repo)

    @cached_property
    def _practice_store(self):
        from academic_core.infrastructure.practice_store import PracticeStore

        return PracticeStore(self.db)

    @cached_property
    def catalogue(self):
        from academic_core.application.exercise_catalogue import ExerciseCatalogue

        return ExerciseCatalogue(self, self._practice_store)

    @cached_property
    def mock_exams(self):
        from academic_core.application.mock_exams import MockExams

        return MockExams(self, self._practice_store, self.catalogue)

    @cached_property
    def daily_plan(self):
        from academic_core.application.daily_plan import DailyPlan

        return DailyPlan(self, self.catalogue, self.mock_exams)

    def ensure_demo(self) -> None:
        """Generic, deletable demo hierarchy (never institution-specific)."""
        from datetime import date as _date

        from academic_core.domain import entities as _E
        if self.academic.list_universities():
            return
        self.academic.add_university(_E.University("university:demo", "Universidad Demo"))
        self.academic.add_degree(_E.Degree("degree:demo-grado", "Grado Demo", "university:demo"))
        self.academic.add_year(_E.AcademicYear("year:2025-26", "2025-26", "degree:demo-grado"))
        self.academic.add_term(_E.Term("term:demo-c1", "Cuatrimestre 1", "cuatrimestre", 1,
                                       "year:2025-26", _date(2025, 9, 1), _date(2026, 1, 31)))
