# SPDX-License-Identifier: MIT
"""UI-6 · Simulacros: los exámenes reales hechos en la Biblioteca y los que se montan con ejercicios. Sin Qt."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from academic_core.application.exercise_catalogue import Exercise, ExerciseCatalogue, Outcome, Topic, _at
from academic_core.application.forms import FormError
from academic_core.domain import library as L
from academic_core.domain import practice as P

COUNTS = (3, 4, 5)
PASS = Decimal(5)


@dataclass(frozen=True)
class Trial:
    """Un simulacro hecho. ``mark`` va sobre 10; vacía si el examen no dice cuánto vale cada apartado."""

    key: str                # library:asignatura|archivo, o el número del generado
    title: str
    at: datetime
    mark: Decimal | None
    minutes: int | None
    shares: dict[str, tuple[Decimal, Decimal]] = field(default_factory=dict)  # tema → (sacados, posibles)
    seen: bool = False      # con la solución a la vista
    made: bool = False


class MockExams:
    def __init__(self, core, store, catalogue: ExerciseCatalogue):
        self.core, self.store, self.catalogue = core, store, catalogue

    # -- exámenes reales --------------------------------------------------------------------------
    def exams(self, subject_id: str) -> list[L.File]:
        """Sin hacer antes; los de formato antiguo, detrás; y el más reciente primero."""
        found = [f for f in self.core.library.files(subject_id) if f.tab == L.EXAMS and not f.meta.answers]
        found.sort(key=lambda f: f.meta.year, reverse=True)
        return sorted(found, key=lambda f: (bool(f.attempts), f.meta.old))

    # -- historial ------------------------------------------------------------------------------------
    def history(self, subject_id: str) -> list[Trial]:
        """Del más antiguo al más nuevo."""
        out = []
        for f in self.exams(subject_id):
            worth = {q.number: (q.topic, q.points) for q in f.questions if q.points}
            whole = sum((p for _t, p in worth.values()), Decimal(0))
            for a in f.attempts:
                got = dict(a.scores)
                out.append(Trial(f"library:{subject_id}|{f.resource_id}", f.label, _at(a.at), a.total * 10 / whole if whole else None,
                                 a.minutes, _shares((t, got.get(n, Decimal(0)), p) for n, (t, p) in worth.items()), a.seen))
        for r in self.store.mocks(subject_id):
            out.append(Trial(str(r["id"]), r["title"], _at(r["at"]), Decimal(r["total"]), r["minutes"],
                             _shares((i["topic"], Decimal(i["score"]), Decimal(i["points"])) for i in r["items"]), made=True))
        return sorted(out, key=lambda t: t.at)

    def items(self, subject_id: str, mock_id: str) -> list[dict]:
        """Lo que se contestó en un simulacro generado."""
        return next((r["items"] for r in self.store.mocks(subject_id) if str(r["id"]) == mock_id), [])

    def remove(self, mock_id: str) -> None:
        self.store.remove_mock(int(mock_id))

    # -- generados --------------------------------------------------------------------------------------
    def build(self, subject_id: str, topic_ids: Iterable[str], count: int) -> list[tuple[Exercise, Decimal]]:
        """Uno de cada tema por vuelta, primero los que no están acertados. Los de circuito dibujado no entran."""
        wanted = set(topic_ids)
        pool = [e for e in self.catalogue.all(subject_id) if e.topic in wanted and self._doable(e)]
        pool.sort(key=lambda e: e.standing.result == P.OK)
        groups = [[e for e in pool if e.topic == t.id] for t in self.catalogue.topics(subject_id) if t.id in wanted]
        chosen = P.choose(groups, count)
        if not chosen:
            raise FormError("Los temas elegidos no tienen ejercicios")
        return list(zip(chosen, P.split_points(len(chosen))))

    def _doable(self, e: Exercise) -> bool:
        s = self.catalogue.sheet(e)
        return s.redo.kind != "none" or bool(s.solution)

    @staticmethod
    def title(topics: Sequence[Topic], chosen: Iterable[Exercise]) -> str:
        there = {e.topic for e in chosen}
        numbers = [str(t.number) for t in topics if t.id in there]
        return f"Generado · tema{'' if len(numbers) == 1 else 's'} {', '.join(numbers)}"

    def save(self, subject_id: str, title: str, minutes: int, rows: Iterable[tuple[Exercise, Decimal, dict, Outcome, Decimal]]) -> Decimal:
        """``rows``: (ejercicio, puntos que vale, lo contestado, corrección, puntos sacados). Devuelve la nota."""
        items, total = [], Decimal(0)
        for e, points, answer, outcome, score in rows:
            if not score.is_finite() or not 0 <= score <= points:
                raise FormError(f"«{e.title}» va de 0 a {str(points).replace('.', ',')} puntos")
            total += score
            sheet = self.catalogue.sheet(e)
            items.append({"exercise": e.key, "title": e.title, "topic": e.topic, "points": str(points), "score": str(score),
                          "text": sheet.text, "answer": _answer_text(sheet, answer), "solution": list(sheet.solution),
                          "note": outcome.text})
        self.store.add_mock(subject_id, title, max(1, minutes), items, str(total))
        return total


def _answer_text(sheet, answer: dict) -> str:
    if "selected" in answer:
        return "; ".join(sheet.redo.options[i] for i in answer["selected"])
    labels = {f.name: f.label for f in sheet.redo.fields}
    given = [(labels.get(k, k), str(v).strip()) for k, v in answer.items() if str(v).strip()]
    return given[0][1] if len(given) == 1 and len(labels) == 1 else "; ".join(f"{k} = {v}" for k, v in given)


def _shares(rows: Iterable[tuple[str, Decimal, Decimal]]) -> dict[str, tuple[Decimal, Decimal]]:
    out: dict[str, tuple[Decimal, Decimal]] = {}
    for topic, got, most in rows:
        if topic and most:
            before = out.get(topic, (Decimal(0), Decimal(0)))
            out[topic] = (before[0] + got, before[1] + most)
    return out


def by_topic(trials: Iterable[Trial]) -> dict[str, float]:
    """Fracción de los puntos posibles que se ha sacado en cada tema, entre todos los simulacros."""
    whole = _shares((topic, got, most) for t in trials for topic, (got, most) in t.shares.items())
    return {topic: float(got / most) for topic, (got, most) in whole.items()}
