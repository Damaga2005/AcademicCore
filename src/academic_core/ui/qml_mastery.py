# SPDX-License-Identifier: MIT
"""UI-6: puentes de Plan para hoy (``dayplan``) y Dominio (``mastery``)."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from academic_core.application import daily_plan as D
from academic_core.application import home as H
from academic_core.application import subject_overview as so
from academic_core.application import topic_mastery as TM
from academic_core.domain import practice as P

from .qml_exercises import PracticeBridge, concept_tone, count

UPCOMING_SHOWN = 7
EXTRA_SHOWN = 8


class DailyPlanBridge(PracticeBridge):
    changed = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav, parent)
        self._day = D.Day((), ())
        self._coming: list = []
        self._all_extra = False

    @property
    def service(self) -> D.DailyPlan:
        return self.core.daily_plan

    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        self._guard(self._read)
        self.subjectsChanged.emit()
        self.changed.emit()

    def _read(self) -> None:
        self._read_subjects()
        self._count()
        self._coming = [a for a in H.pending(self.core, self.today()) if a.day >= self.today()][:UPCOMING_SHOWN]
        self._day = self.service.day(self.today())

    @Property(str, notify=changed)
    def date(self) -> str:
        day = self.today()
        return f"{so.WEEKDAYS[day.weekday()].capitalize()} {day.day} de {so.MONTH_NAMES[day.month - 1]}"

    @Property("QVariantList", constant=True)
    def times(self) -> list[str]:
        return [name for _n, name in D.AVAILABLE]

    @Property(int, notify=changed)
    def timeIndex(self) -> int:
        return [n for n, _name in D.AVAILABLE].index(self.service.minutes) if self.core else 2

    @Slot(int)
    def setTime(self, index: int) -> None:
        self._try(lambda: self.service.set_minutes(D.AVAILABLE[index][0]))

    def _task(self, t: P.Task, done: bool = False, auto: bool = False) -> dict:
        subject = self._subject(t.subject_id)
        return {"key": t.key, "title": t.title, "note": " · ".join(x for x in (subject.name if subject else "", f"~{t.minutes} min") if x),
                "series": self.series(subject), "reason": t.reason, "tone": t.tone, "action": t.action, "route": t.route,
                "done": done, "auto": auto}

    def _subject(self, subject_id: str):
        return next((s for s in self._subjects if s.stable_id == subject_id), None) or \
            (self.core.academic.get_subject(subject_id) if subject_id else None)

    @Property("QVariantList", notify=changed)
    def rows(self) -> list[dict]:
        return [self._task(r.task, r.done, r.auto) for r in self._day.rows]

    @Property("QVariantList", notify=changed)
    def extra(self) -> list[dict]:
        return [self._task(t) for t in (self._day.extra if self._all_extra else self._day.extra[:EXTRA_SHOWN])]

    @Property(int, notify=changed)
    def extraCount(self) -> int:
        return len(self._day.extra)

    @Slot()
    def showExtra(self) -> None:
        self._all_extra = True
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def summary(self) -> dict:
        d = self._day
        done = sum(r.done for r in d.rows)
        return {"title": f"{count(len(d.rows), 'tarea')} · {d.minutes} min", "done": f"{count(done, 'hecha')} · {d.done_minutes} min",
                "share": d.done_minutes / d.minutes if d.minutes else 0.0}

    @Slot(str, bool)
    def finish(self, key: str, done: bool) -> None:
        self._try(lambda: self.service.finish(key, done, self.today()))

    @Property("QVariantList", notify=changed)
    def upcoming(self) -> list[dict]:
        off = self.service.off if self.core else set()
        out = []
        for a in self._coming:
            subject = self._subject(a.subject_id)
            row = H.Upcoming(a.day, a.day, "activity", a.title, "", a.subject_id)
            out.append({"day": H.day_label(row, self.today())[0], "near": (a.day - self.today()).days <= 1, "series": self.series(subject),
                        "title": " · ".join(x for x in (a.title, subject.name if subject else "") if x), "off": a.subject_id in off})
        return out

    @Property("QVariantList", notify=changed)
    def switches(self) -> list[dict]:
        if self.core is None:
            return []
        off = self.service.off
        return [{"id": s.stable_id, "name": s.name, "on": s.stable_id not in off, "minutes": f"{n} min" if n else "—"}
                for s in self.service.subjects() for n in [sum(r.task.minutes for r in self._day.rows if r.task.subject_id == s.stable_id)]]

    @Slot(str, bool)
    def switchSubject(self, subject_id: str, on: bool) -> None:
        self._try(lambda: self.service.switch(subject_id, on))


class MasteryBridge(PracticeBridge):
    changed = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav, parent)
        self._rows: list[TM.TopicStanding] = []
        self._mocks = 0
        self._opened: set[str] = set()

    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        self._guard(self._read)
        self.subjectsChanged.emit()
        self.changed.emit()

    def _read(self) -> None:
        self._rows, self._mocks = [], 0
        self._read_subjects()
        found = self._count()
        if sid := self.nav.practice_subject:
            self._rows = TM.standings(self.core.catalogue, self.core.mock_exams, sid, found)
            self._mocks = len(self.core.mock_exams.history(sid))

    @Property("QVariantList", notify=changed)
    def tiles(self) -> list[dict]:
        ready = sum(r.evidence.ready for r in self._rows)
        done = sum(r.evidence.exercises for r in self._rows)
        return [{"value": f"{ready} de {len(self._rows)}", "note": "temas listos para el final"},
                {"value": str(done), "note": "ejercicio corregido" if done == 1 else "ejercicios corregidos"},
                {"value": str(self._mocks), "note": "simulacro" if self._mocks == 1 else "simulacros"}]

    @Property("QVariantMap", notify=changed)
    def step(self) -> dict:
        low = TM.weakest(self._rows)
        return {"title": f"Practica «{low.topic.title}»", "route": self._route(low.topic.id)} if low else {}

    def _route(self, topic_id: str, concept: str = "") -> str:
        return f"topic:{self.nav.practice_subject}|{topic_id}" + (f"|{concept}" if concept else "")

    @Property("QVariantList", notify=changed)
    def rows(self) -> list[dict]:
        out = []
        for r in self._rows:
            e = r.evidence
            low, high = e.spread
            out.append({
                "id": r.topic.id, "number": r.topic.number, "title": r.topic.title, "rating": r.rating,
                "note": f"{count(e.exercises, 'ejercicio')} · {count(e.mocks, 'simulacro')}", "known": e.count > 0,
                "mean": e.mean, "low": low, "high": high, "percent": f"{round(e.mean * 100)} %" if e.count else "—",
                "range": f"entre {round(low * 100)} y {round(high * 100)} %" if e.count else "sin datos todavía",
                "flag": r.flag[0], "tone": r.flag[1], "open": r.topic.id in self._opened,
                "concepts": [{"name": c.name, "tone": concept_tone(c), "route": self._route(r.topic.id, c.name), "total": c.total,
                              "note": f"{c.good} bien · {c.bad} mal · {c.left} sin hacer" if c.total else "sin ejercicios"}
                             for c in r.concepts]})
        return out

    @Property(float, constant=True)
    def goal(self) -> float:
        return P.READY

    @Slot(str)
    def fold(self, topic_id: str) -> None:
        self._opened ^= {topic_id}
        self.changed.emit()

    @Slot(str, int)
    def rate(self, topic_id: str, index: int) -> None:
        """La misma valoración que la de la ficha de la asignatura."""
        title = next(r.topic.title for r in self._rows if r.topic.id == topic_id)
        self._try(lambda: self.core.plans.rate_topic(self.nav.practice_subject, title, TM.RATINGS[index], self.today()))
