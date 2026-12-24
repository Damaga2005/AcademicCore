# SPDX-License-Identifier: MIT
"""UI-6 · Dominio por tema: lo que dice el alumno y lo que dicen sus ejercicios y simulacros. Sin Qt.

La valoración es la misma de la ficha (``StudyConcept``). La evidencia y sus límites: ``domain/practice.py``.
No sustituye al modelo por conceptos de F10 (``application/mastery.py``), que sigue alimentando el plan adaptativo.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.application import subject_overview as so
from academic_core.application.exercise_catalogue import Exercise, ExerciseCatalogue, Topic
from academic_core.application.mock_exams import MockExams
from academic_core.domain import practice as P

RATINGS = ("no_visto", "flojo", "dominado")  # «No lo llevo», «Regular», «Lo llevo»


@dataclass(frozen=True)
class ConceptCount:
    name: str
    good: int
    bad: int
    left: int

    @property
    def total(self) -> int:
        return self.good + self.bad + self.left


@dataclass(frozen=True)
class TopicStanding:
    topic: Topic
    rating: int          # -1: sin decir
    evidence: P.Evidence
    flag: tuple[str, str]
    concepts: tuple[ConceptCount, ...]


def count(name: str, exercises: list[Exercise]) -> ConceptCount:
    results = [e.standing.result for e in exercises]
    good, bad = results.count(P.OK), results.count(P.FAILED)
    return ConceptCount(name, good, bad, len(results) - good - bad)


def concept_names(topic: Topic, exercises: list[Exercise]) -> list[str]:
    """Los de la guía y, detrás, los que solo traen los ejercicios."""
    known = {so.norm(c) for c in topic.concepts}
    extra = dict.fromkeys(e.concept for e in exercises if e.topic == topic.id and e.concept and so.norm(e.concept) not in known)
    return [*topic.concepts, *extra]


def of_concept(exercises: list[Exercise], topic_id: str, concept: str) -> list[Exercise]:
    return [e for e in exercises if e.topic == topic_id and so.norm(e.concept) == so.norm(concept)]


def standings(catalogue: ExerciseCatalogue, mocks: MockExams, subject_id: str,
              exercises: list[Exercise] | None = None) -> list[TopicStanding]:
    """``exercises``: los de la asignatura, si ya se han leído."""
    exercises = catalogue.all(subject_id) if exercises is None else exercises
    trials = mocks.history(subject_id)
    out = []
    for topic in catalogue.topics(subject_id):
        shares = [float(got / most) for t in trials for key, (got, most) in t.shares.items() if key == topic.id]
        found = P.evidence((e.standing.result for e in exercises if e.topic == topic.id), shares)
        rating = RATINGS.index(topic.rating) if topic.rating in RATINGS else -1
        out.append(TopicStanding(topic, rating, found, P.flag(found, rating), tuple(
            count(name, of_concept(exercises, topic.id, name)) for name in concept_names(topic, exercises))))
    return out


def weakest(rows: list[TopicStanding]) -> TopicStanding | None:
    return min((r for r in rows if r.evidence.count), key=lambda r: r.evidence.mean, default=None)
