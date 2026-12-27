# SPDX-License-Identifier: MIT
"""Capa de aplicación de AcademicCore con carga perezosa PEP 562 (`__getattr__`).

Evita arrastrar servicios pesados (`signals_service`, `circuits`, `backup`,
`database`) al importar un único submódulo como `physics_detect` o `fourier_study`.
"""

from __future__ import annotations

import importlib
from typing import Any

_EXPORTS: dict[str, tuple[str, str]] = {
    "BackupReport": ("backup", "BackupReport"),
    "BackupService": ("backup", "BackupService"),
    "DocumentService": ("documents", "DocumentService"),
    "IngestReport": ("ingest", "IngestReport"),
    "IngestionService": ("ingest", "IngestionService"),
    "SecurityError": ("ingest", "SecurityError"),
    "Hit": ("search", "Hit"),
    "SearchService": ("search", "SearchService"),
    "SimpleSearchService": ("search", "SimpleSearchService"),
    "norm": ("search", "norm"),
    "AppLock": ("security", "AppLock"),
    "AcademicIO": ("academic_io", "AcademicIO"),
    "ImportError_": ("academic_io", "ImportError_"),
    "AssessmentService": ("assessment", "AssessmentService"),
    "item_from_formula": ("assessment", "item_from_formula"),
    "AuthoringService": ("authoring", "AuthoringService"),
    "SaveReport": ("authoring", "SaveReport"),
    "canonical_json": ("authoring", "canonical_json"),
    "extract_text": ("authoring", "extract_text"),
    "CircuitsService": ("circuits", "CircuitsService"),
    "AcademicApp": ("facade", "AcademicApp"),
    "AcademicQueries": ("queries", "AcademicQueries"),
    "DeadlineView": ("queries", "DeadlineView"),
    "AcademicService": ("services", "AcademicService"),
    "ApplicationError": ("services", "ApplicationError"),
    "GradingService": ("services", "GradingService"),
    "ResultsService": ("services", "ResultsService"),
    "ScheduleService": ("services", "ScheduleService"),
    "RadarEchoReport": ("signals_service", "RadarEchoReport"),
    "SignalAnalysisReport": ("signals_service", "SignalAnalysisReport"),
    "SignalsService": ("signals_service", "SignalsService"),
}

__all__ = [
    "AcademicService", "ApplicationError", "GradingService", "ScheduleService",
    "Hit", "SearchService", "SimpleSearchService", "norm",
    "BackupReport", "BackupService", "AppLock", "DocumentService",
    "IngestReport", "IngestionService", "SecurityError",
    "AcademicIO", "ImportError_", "AcademicApp", "AcademicQueries",
    "DeadlineView", "ResultsService",
    "AuthoringService", "SaveReport", "canonical_json", "extract_text",
    "CircuitsService", "AssessmentService", "item_from_formula",
    "SignalsService", "SignalAnalysisReport", "RadarEchoReport",
]


def __getattr__(name: str) -> Any:
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    mod_name, attr = target
    mod = importlib.import_module(f"{__name__}.{mod_name}")
    val = getattr(mod, attr)
    globals()[name] = val
    return val


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
