"""Academic facade (Phase 4): the ONLY wiring point the UI may use.

UI imports application + domain. Never infrastructure, sqlite3, CAS, FTS.
"""

from __future__ import annotations

from pathlib import Path

from academic_core import startup_profile as profile
from academic_core.application.academic_io import AcademicIO
from academic_core.application.assessment import AssessmentService
from academic_core.application.authoring import AuthoringService
from academic_core.application.backup import BackupService
from academic_core.application.disk_space import DiskSpace
from academic_core.application.restore import Restore
from academic_core.application.documents import DocumentService
from academic_core.application.circuits import CircuitsService
from academic_core.application.ingest import IngestionService
from academic_core.application.queries import AcademicQueries
from academic_core.application.search import SimpleSearchService
from academic_core.application.security import AppLock
from academic_core.application.services import (
    AcademicService, GradingService, ResultsService, ScheduleService,
)
from academic_core.config import Settings
from academic_core.infrastructure import (
    AcademicRepository, AssessmentRepository, AuthoringStore, Database, EngineeringRepository,
    FileBlobStore, FtsResourceIndexer, GradebookRepository, GradingRepository,
    PlanningRepository, SqliteResourceRecords, StudyRepository,
)


class AcademicApp:
    """Owns Database, repositories and services for one data directory."""

    def __init__(self, settings: Settings):
        self.settings = settings
        data = Path(settings.storage.location)
        self.db = Database(data / "academic.db")
        self.db.connect().close()
        profile.mark("facade:bd")
        cas_root = Path(settings.ingest.cas_dir or data / "cas")
        self.blobs = FileBlobStore(cas_root)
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
        self.ingest = IngestionService(
            self.blobs, self.records, self.fts, self.academic, self.planning,
            max_bytes=settings.ingest.max_bytes)
        self.documents = DocumentService(self.blobs, self.records, self.db, indexer=self.fts)
        self.ingest.derived_text = self.documents.derived_text
        self.backup = BackupService(self.db.path)
        self.restore = Restore(data, cas_root)
        self.disk = DiskSpace(self.db.path, data, cas_root)
        self.io = AcademicIO(self)
        self.lock = AppLock()
        self.authoring_store = AuthoringStore(self.db)
        self.authoring = AuthoringService(
            self.blobs, self.records, self.fts, self.documents,
            self.authoring_store, self.academic, self.planning,
            autosave_dir=Path(settings.storage.location) / "autosave")
        self.engineering = CircuitsService(EngineeringRepository(self.db),
                                              self.authoring_store)
        from academic_core.application.circuits_exercises import CircuitExercisesService
        from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository
        from academic_core.infrastructure.error_notebook import ErrorNotebookRepository
        self.error_answers = ErrorNotebookRepository(self.db)
        self.circuit_exercises = CircuitExercisesService(CircuitExercisesRepository(self.db), self.error_answers)
        from academic_core.application.aero_exercises import AeroExerciseService
        from academic_core.infrastructure.aero_exercises import AeroExercisesRepository
        self.aero_exercises = AeroExerciseService(AeroExercisesRepository(self.db))
        from academic_core.application.circuits_tutor import CircuitTutorService
        from academic_core.infrastructure.circuit_tutor import CircuitTutorRepository
        vision = None
        if settings.ai.provider == "ollama" and settings.ai.vision_model:
            from academic_core.infrastructure.llm import OllamaProvider
            vision = OllamaProvider(settings.ai.ollama_host, settings.ai.vision_model)
        self.statement_reader = None                        # la segunda lectura de los enunciados (application.statement_ai)
        if settings.ai.provider == "ollama":
            from academic_core.infrastructure.llm import LocalReader
            self.statement_reader = LocalReader(settings.ai.ollama_host, settings.ai.model)
        self.circuit_tutor = CircuitTutorService(CircuitTutorRepository(self.db), proveedor_vision=vision)
        self.assessment_repo = AssessmentRepository(self.db)
        self.assessment = AssessmentService(repo=self.assessment_repo)
        from academic_core.pdf.stirling import StirlingRuntime
        self.stirling = StirlingRuntime(settings.tools.stirling_url)
        # -- F15 application services (coordinate domain, no Qt, no math) --
        from academic_core.application.exercise_service import ExerciseService
        from academic_core.application.lab_service import LabService
        from academic_core.application.simulation_service import SimulationService
        self.lab = LabService(settings.simulation.ngspice_path)
        self.exercises = ExerciseService(self.engineering)
        self.simulation = SimulationService(self.lab)
        # -- F8-Q.6 digital logic analyzer (application boundary, no Qt) --
        from academic_core.application.digital_service import DigitalAnalysisService
        self.digital = DigitalAnalysisService()
        # -- E0 explainable execution (traces of real runs -> explanations) --
        from academic_core.application.explain_service import ExplainService
        self.explain = ExplainService(self.engineering, self.digital)
        # -- Signals and Systems Laboratory service --
        from academic_core.application.signals_service import SignalsService
        self.signals = SignalsService()
        # -- F4.1 academic management (one app, one DB, subject-centred) --
        from academic_core.application.academic_mgmt import (
            CareerService, CourseMaterialService, EvaluationService, PlanningService,
        )
        from academic_core.application.calendar import CalendarService
        from academic_core.application.gestion_migration import GestionMigrationService
        from academic_core.application.knowledge import KnowledgeService
        from academic_core.application.notify import NotificationService
        from academic_core.application.personal import PreferencesService
        from academic_core.application.search import UnifiedSearchService
        from academic_core.application.search_history import SearchHistoryService
        from academic_core.infrastructure import (
            CourseMaterialRepository, EvaluationRepository, PersonalRepository,
            SchoolCalendarRepository, SearchHistoryRepository, SeriesRepository, StudySpaceRepository,
        )
        self.evaluations = EvaluationRepository(self.db)
        self.course_material = CourseMaterialRepository(self.db)
        self.study_spaces = StudySpaceRepository(self.db)
        self.series = SeriesRepository(self.db)
        self.personal = PersonalRepository(self.db)
        self.evaluation = EvaluationService(self.academic, self.evaluations)
        from academic_core.application.school_calendar import SchoolCalendar
        self.school_calendar = SchoolCalendar(SchoolCalendarRepository(self.db), self.series,
                                              self.personal)
        self.career = CareerService(self.academic, self.planning, self.evaluation,
                                    self.course_material, self.study_spaces, self.series,
                                    self.personal, self.school_calendar)
        self.material = CourseMaterialService(self.academic, self.course_material,
                                              self.study_spaces, self.planning, self.ingest)
        self.calendar = CalendarService(self.academic, self.planning, self.series,
                                        self.study_spaces, self.school_calendar)
        self.plans = PlanningService(self.academic, self.personal)
        self.knowledge = KnowledgeService(self.academic, self.documents, self.records,
                                          self.course_material, self.evaluation)
        # -- UI-14: proyectos de las asignaturas, con lo suyo de los laboratorios --
        from academic_core.application import digital_proyectos
        from academic_core.application.projects import ProjectService
        from academic_core.infrastructure.project_store import ProjectWorkspaceRepository
        self.projects = ProjectService(
            ProjectWorkspaceRepository(self.db), self.planning, self.academic, self.svc, self.engineering,
            digital_proyectos.servicio(self.db, self.academic), self.blobs, self.personal)
        from academic_core.application.reports import ReportService
        self.reports = ReportService(self.projects)
        self.unified_search = UnifiedSearchService(self.academic, self.planning,
                                                   self.course_material, self.personal,
                                                   self.fts, self.projects)
        self.migration = GestionMigrationService(self.db, self.blobs, self.records, self.fts,
                                                 self.academic, self.backup)
        # -- F4.2 assistance layer (favourites/recents, notifications, prefs) --
        self.search_history = SearchHistoryService(SearchHistoryRepository(self.db))
        self.notify = NotificationService(self.academic, self.planning,
                                          self.material, self.study_spaces)
        self.preferences = PreferencesService(self.personal)
        # -- F13-ext deterministic sync between 2 PCs (LWW + log, no CRDT) --
        from academic_core.application.sync import SyncService, ensure_device_id
        from academic_core.infrastructure.sync_store import SyncLogRepository
        self.sync_store = SyncLogRepository(self.db)
        self.device_id = ensure_device_id(self.personal)
        self.sync = SyncService(self.personal, SearchHistoryRepository(self.db),
                                self.sync_store, self.device_id, circuits=self.engineering)
        # -- F13 cloud sync (offline-first sobre F13-ext, sin segundo motor) --
        from academic_core.application.cloud_sync import CloudSyncService
        from academic_core.infrastructure.cloud_transport import (
            MemoryCloudTransport,
            OneDriveFolderTransport,
        )
        folder = str(getattr(settings.providers, "onedrive_folder", "") or "")
        if folder:
            cloud_transport = OneDriveFolderTransport(folder)
        else:
            cloud_transport = MemoryCloudTransport()
        self.cloud_transport = cloud_transport
        self.cloud_sync = CloudSyncService(self.sync, self.sync_store,
                                           self.cloud_transport, self.device_id)

        # -- F9-F12 learning loop, exposed for the UI (no new domain logic) --
        from academic_core.application.adaptive import AdaptiveService
        from academic_core.application.bank_ingest import BankIngestionService
        from academic_core.application.correction import CorrectionService
        from academic_core.application.mastery import MasteryService
        from academic_core.application.practice import PracticeService
        from academic_core.application.tutor import TutorService
        from academic_core.infrastructure import (
            MasteryRepository, NullProvider, QBankRepository, TutorRepository,
        )
        self.qbank = QBankRepository(self.db)
        self.bank_ingest = BankIngestionService(self.academic, self.personal, self.qbank)
        self.correction = CorrectionService(self.assessment_repo, self.qbank, self.assessment)
        self.mastery_repo = MasteryRepository(self.db)
        self.mastery = MasteryService(self.mastery_repo, self.academic, self.personal)
        self.adaptive = AdaptiveService(self.qbank, self.mastery_repo, self.academic)
        self.tutor = TutorService(NullProvider(), TutorRepository(self.db))  # LLM=OFF by default
        self.practice = PracticeService(
            qbank=self.qbank, ingest=self.bank_ingest, assessments=self.assessment,
            correction=self.correction, mastery=self.mastery, adaptive=self.adaptive,
            tutor=self.tutor, personal=self.personal, academic=self.academic)
        from academic_core.application import digital_ejercicios
        from academic_core.application.error_notebook import ErrorNotebookService
        from academic_core.application.library import LibraryService
        from academic_core.infrastructure.library import LibraryRepository
        library_repo = LibraryRepository(self.db)
        self.library = LibraryService(library_repo, self)
        self.error_notebook = ErrorNotebookService(
            self.error_answers, circuits=self.circuit_exercises, digital=digital_ejercicios.servicio(self.db),
            aero=self.aero_exercises, academic=self.academic, personal=self.personal, projects=self.projects,
            library=library_repo)
        # -- UI-6: Practicar, sobre los correctores y almacenes de arriba --
        from academic_core.application.daily_plan import DailyPlan
        from academic_core.application.exercise_catalogue import ExerciseCatalogue
        from academic_core.application.mock_exams import MockExams
        from academic_core.infrastructure.practice_store import PracticeStore
        practice_store = PracticeStore(self.db)
        self.catalogue = ExerciseCatalogue(self, practice_store)
        self.mock_exams = MockExams(self, practice_store, self.catalogue)
        self.daily_plan = DailyPlan(self, self.catalogue, self.mock_exams)
        profile.mark("facade:servicios")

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
