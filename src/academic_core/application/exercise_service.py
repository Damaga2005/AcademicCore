# SPDX-License-Identifier: MIT
"""F15 exercise application service (F15 §47).

load exercise -> validate input -> execute -> return result ->
translate errors. Coordinates the certified engineering library
(``CircuitsService.calculate``); no math here, no Qt. Testable
without Qt.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from academic_core.domain.circuits.units import parse_quantity
from academic_core.errors import ConfigurationError, ValidationError
from academic_core.logging_config import get_logger, log_event, new_correlation_id

logger = get_logger("academic_core.application.exercise")


@dataclass(frozen=True)
class ExerciseResult:
    key: str
    equation: str
    inputs: tuple
    text: str
    digest: str


class ExerciseService:
    def __init__(self, engineering):
        self.engineering = engineering

    def library_keys(self) -> tuple:
        return tuple(sorted(self.engineering.library()))

    def describe(self, key: str) -> dict:
        entry = self.engineering.library().get(key)
        if entry is None:
            raise ConfigurationError(f"unknown exercise: {key}")
        return {"key": key, "equation": entry.get("source", ""),
                "dimension": entry.get("dim", "")}

    def solve(self, key: str, inputs: dict[str, str],
              project: str = "", name: str = "") -> ExerciseResult:
        cid = new_correlation_id()
        entry = self.engineering.library().get(key)
        if entry is None:
            raise ConfigurationError(f"unknown exercise: {key}")
        parsed = {}
        for var, raw in inputs.items():
            try:
                parsed[var] = parse_quantity(raw)
            except ValueError as exc:
                log_event(logger, logging.WARNING, "AC-VAL-001",
                          "application.exercise", "solve",
                          f"invalid input {var} [cid={cid}]")
                raise ValidationError(f"invalid input {var}: {raw}") from exc
        log_event(logger, logging.INFO, "AC-OK-001", "application.exercise",
                  "solve", f"solve {key} [cid={cid}]")
        try:
            result = self.engineering.calculate(dict(inputs), entry["source"],
                                                project=project,
                                                circuit="", name=name or key)
        except (ValidationError, ConfigurationError):
            raise
        except ValueError as exc:
            log_event(logger, logging.ERROR, "AC-APP-001",
                      "application.exercise", "solve", f"solve failed [cid={cid}]")
            raise ValidationError(str(exc)) from exc
        return ExerciseResult(key=key, equation=entry["source"],
                              inputs=tuple(sorted(inputs.items())),
                              text=result.short(), digest=result.digest)

    # -- Integración SignalsLab (generación y corrección deterministas) -----------------------
    def signals_families(self) -> tuple[tuple[str, str], ...]:
        from academic_core.domain.signals.exercise_generator import EXERCISE_FAMILIES
        return EXERCISE_FAMILIES

    def generate_signals_exercise(self, family: str, seed: int = 20260930, level: int = 1):
        from academic_core.domain.signals.errors import SignalsError
        from academic_core.domain.signals.exercise_generator import generate_exercise
        cid = new_correlation_id()
        try:
            ex = generate_exercise(family, seed=seed, level=level)
        except SignalsError as exc:
            log_event(logger, logging.WARNING, "AC-VAL-002", "application.exercise",
                      "generate_signals_exercise", f"invalid signals family {family} [cid={cid}]")
            raise ValidationError(exc.message) from exc
        log_event(logger, logging.INFO, "AC-OK-002", "application.exercise",
                  "generate_signals_exercise", f"generated {ex.exercise_id} [cid={cid}]")
        return ex

    def grade_signals_exercise(self, exercise, student_answer):
        from academic_core.domain.signals.errors import SignalsError
        from academic_core.domain.signals.exercise_corrector import grade_exercise
        cid = new_correlation_id()
        try:
            report = grade_exercise(exercise, student_answer)
        except SignalsError as exc:
            log_event(logger, logging.WARNING, "AC-VAL-003", "application.exercise",
                      "grade_signals_exercise", f"invalid signals answer [cid={cid}]")
            raise ValidationError(exc.message) from exc
        log_event(logger, logging.INFO, "AC-OK-003", "application.exercise",
                  "grade_signals_exercise",
                  f"graded {report.exercise_id} passed={report.passed} [cid={cid}]")
        return report
