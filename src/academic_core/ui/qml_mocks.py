# SPDX-License-Identifier: MIT
"""UI-6: puente de Exámenes (``trials`` en QML): montar un simulacro, hacerlo, ponerle nota y ver la evolución."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Property, QObject, Signal, Slot

from academic_core.application import exercise_catalogue as X
from academic_core.application import mock_exams as M
from academic_core.application import subject_overview as so
from academic_core.application.error_notebook import CIRCUITS
from academic_core.application.forms import FormError

from . import exercise_figure, state_store
from .qml_exercises import PracticeBridge, answer_form, chosen
from .qml_library import DURATIONS, clock

EXAMS_SHOWN = 6
REAL, MADE = 0, 1
RUN_KEY = "practice/mock"  # el simulacro que se está haciendo, para no perderlo al cerrar


def _time(minutes: int | None) -> str:
    return "—" if not minutes else f"{minutes // 60} h {minutes % 60:02d}"


class MocksBridge(PracticeBridge):
    changed = Signal()
    clockChanged = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav, parent)
        self._mode, self._minutes, self._size = REAL, 120, 4
        self._exams: list = []
        self._trials: list[M.Trial] = []
        self._topics: list[X.Topic] = []
        self._full: set[str] = set()  # temas con ejercicios
        self._pick = ""
        self._chosen: set[str] | None = None  # temas; None: todos los que tienen ejercicios
        self._review = ""
        self._asleep = True  # aún no se ha mirado si quedó uno a medias
        self._stop()

    @property
    def service(self) -> M.MockExams:
        return self.core.mock_exams

    @staticmethod
    def now() -> datetime:
        return datetime.now(timezone.utc)

    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        self._guard(self._read)
        self.subjectsChanged.emit()
        self.changed.emit()

    def _read(self) -> None:
        self._exams, self._trials, self._topics, self._full = [], [], [], set()
        self._read_subjects()
        self._wake()
        found = self._count()
        sid = self.nav.practice_subject
        if not sid:
            return
        self._exams = self.service.exams(sid)
        self._trials = self.service.history(sid)
        self._topics = self.core.catalogue.topics(sid)
        self._full = {e.topic for e in found if e.topic}
        if self._pick not in {f.resource_id for f in self._exams}:
            self._pick = next((f.resource_id for f in self._exams if not f.attempts), self._exams[0].resource_id if self._exams else "")

    def _moved(self) -> None:
        self._pick, self._chosen, self._review = "", None, ""

    # -- nuevo simulacro ------------------------------------------------------------------------------
    @Property(int, notify=changed)
    def mode(self) -> int:
        return self._mode

    @Slot(int)
    def setMode(self, mode: int) -> None:
        self._mode = mode
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def exams(self) -> list[dict]:
        return [{"id": f.resource_id, "name": f.label, "on": f.resource_id == self._pick, "old": f.meta.old,
                 "tag": f"hecho · {so.num(f.mark)}" if f.attempts else "solución" if f.meta.solution else "sin solución",
                 "tone": "accent" if f.attempts else "ok" if f.meta.solution else ""} for f in self._exams[:EXAMS_SHOWN]]

    @Property(int, notify=changed)
    def examCount(self) -> int:
        return len(self._exams)

    @Slot(str)
    def pickExam(self, resource_id: str) -> None:
        self._pick = resource_id
        self.changed.emit()

    def _wanted(self) -> set[str]:
        return self._full if self._chosen is None else self._chosen & self._full

    @Property("QVariantList", notify=changed)
    def topics(self) -> list[dict]:
        """Los que tienen ejercicios."""
        return [{"id": t.id, "name": f"{t.number} · {t.title}", "on": t.id in self._wanted()} for t in self._topics if t.id in self._full]

    @Slot(str)
    def toggleTopic(self, topic_id: str) -> None:
        self._chosen = self._wanted() ^ {topic_id}
        self.changed.emit()

    @Property("QVariantList", constant=True)
    def counts(self) -> list[str]:
        return [str(n) for n in M.COUNTS]

    @Property(int, notify=changed)
    def countIndex(self) -> int:
        return M.COUNTS.index(self._size)

    @Slot(int)
    def setCount(self, index: int) -> None:
        self._size = M.COUNTS[index]
        self.changed.emit()

    @Property("QVariantList", constant=True)
    def durations(self) -> list[str]:
        return [name for _n, name in DURATIONS]

    @Property(int, notify=changed)
    def durationIndex(self) -> int:
        return [n for n, _name in DURATIONS].index(self._minutes)

    @Slot(int)
    def setDuration(self, index: int) -> None:
        self._minutes = DURATIONS[index][0]
        self.changed.emit()

    @Property(bool, notify=changed)
    def canStart(self) -> bool:
        return bool(self._pick) if self._mode == REAL else bool(self._wanted())

    @Slot()
    def start(self) -> None:
        sid = self.nav.practice_subject
        if self._mode == REAL:
            self.nav.go(f"library:{sid}|{self._pick}")
            self.nav.mockRequested.emit(self._minutes)
            return

        def build() -> None:
            items = self.service.build(sid, self._wanted(), self._size)
            self._sheets = [self.core.catalogue.sheet(e) for e, _p in items]
            self._answers = [{} for _ in items]
            self._title = self.service.title(self._topics, [e for e, _p in items])
            self._subject_of_run, self._start, self._limit = sid, self.now(), self._minutes
            self._items, self._asleep = items, False
            self._keep()
        if self._try(build):
            self.clockChanged.emit()
        else:
            self.said.emit(self.formError)

    # -- a medias al cerrar ------------------------------------------------------------------------------
    def _keep(self) -> None:
        """Guarda lo que se lleva hecho; sin simulacro, lo borra."""
        outcomes = None if self._outcomes is None else [
            {"ok": o.ok, "text": o.text, "marks": o.marks, "share": None if o.share is None else str(o.share), "answered": o.answered} for o in self._outcomes]
        state_store.shell_settings().setValue(RUN_KEY, "" if not self._items else json.dumps(
            {"subject": self._subject_of_run, "title": self._title, "limit": self._limit, "spent": self._spent,
             "start": self._start.isoformat() if self._start else "", "items": [[e.key, str(p)] for e, p in self._items],
             "answers": self._answers, "outcomes": outcomes, "scores": self._scores}, ensure_ascii=False))

    def _wake(self) -> None:
        """Recupera el que quedó a medias. El reloj no se paró. Si falta algún ejercicio ya no es el mismo: se dice y se deja."""
        if not self._asleep or self._items:
            return
        self._asleep = False
        raw = str(state_store.shell_settings().value(RUN_KEY, "") or "")
        if not raw:
            return
        try:
            d = json.loads(raw)
            there = {e.key: e for e in self.core.catalogue.all(d["subject"])}
            items = [(there[key], Decimal(points)) for key, points in d["items"]]
            sheets = [self.core.catalogue.sheet(e) for e, _p in items]
            outcomes = d["outcomes"] and [X.Outcome(**{**o, "share": None if o["share"] is None else Decimal(o["share"])}) for o in d["outcomes"]]
            start = datetime.fromisoformat(d["start"]) if d["start"] else None
            if not items or len(d["answers"]) != len(items) or (start is None) == (outcomes is None):
                raise ValueError("no cuadra")
            self._items, self._sheets, self._answers, self._outcomes, self._scores = items, sheets, d["answers"], outcomes, d["scores"]
            self._start, self._spent, self._limit = start, int(d["spent"]), int(d["limit"])
            self._title, self._subject_of_run = d["title"], d["subject"]
        except (ValueError, KeyError, TypeError, ArithmeticError):
            self._stop()
            self._keep()
            self.said.emit("Había un simulacro a medias, pero sus ejercicios ya no están: no se ha podido recuperar")

    # -- haciéndolo -------------------------------------------------------------------------------------
    def _stop(self) -> None:
        self._items: list = []
        self._sheets: list = []
        self._answers: list[dict] = []
        self._outcomes: list[X.Outcome] | None = None  # al terminar
        self._scores: list[str] = []
        self._start: datetime | None = None
        self._spent = self._limit = 0
        self._title = self._subject_of_run = ""

    @Property("QVariantMap", notify=changed)
    def run(self) -> dict:
        if not self._items:
            return {}
        marking = self._outcomes is not None
        rows = []
        for n, (e, points) in enumerate(self._items):
            s = self._sheets[n]
            row = {"title": f"Ejercicio {n + 1}", "points": f"{so.num(points)} puntos", "text": s.text, "data": list(s.data), "box": exercise_figure.drawing(s.drawn),
                   **answer_form(s.redo, self._answers[n], self.core.catalogue.lab_of(e) == CIRCUITS)}
            if marking:
                o = self._outcomes[n]
                blank = o.text == X.NO_ANSWER and s.redo.kind != "none"
                row |= {"own": o.share is None and not blank, "score": self._scores[n], "max": so.num(points),
                        "verdict": "Bien" if o.ok else "Mal" if o.ok is False else "Sin contestar" if blank
                        else "Corrígelo tú", "tone": "ok" if o.ok else "bad" if o.ok is False else "warn",
                        "why": "" if o.text == X.NO_ANSWER else o.text, "solution": list(s.solution), "from": s.solution_from}
            rows.append(row)
        return {"title": self._title, "marking": marking, "items": rows, "limit": _time(self._limit), "spent": _time(self._spent)}

    @Slot(int, str, str)
    def write(self, n: int, name: str, text: str) -> None:
        self._answers[n][name] = text
        self._keep()

    @Slot(int, int)
    def choose(self, n: int, index: int) -> None:
        self._answers[n] = chosen(self._sheets[n].redo, self._answers[n], index)
        self._keep()
        self.changed.emit()

    @Slot()
    def tick(self) -> None:
        self.clockChanged.emit()

    @Property(str, notify=clockChanged)
    def remaining(self) -> str:
        if self._start is None:
            return ""
        left = self._limit * 60 - int((self.now() - self._start).total_seconds())
        return clock(left) if left > 0 else "Tiempo"

    @Slot()
    def finish(self) -> None:
        """Corrige lo que se puede corregir solo; lo demás lo puntúa el alumno."""
        if self._start is None:
            return
        self._spent = max(1, round((self.now() - self._start).total_seconds() / 60))
        self._start = None
        self._outcomes, self._scores = [], []
        for (e, points), sheet, answer in zip(self._items, self._sheets, self._answers):
            o = self._guard(lambda e=e, answer=answer: self.core.catalogue.check(e, answer), X.Outcome(None, "No se ha podido corregir"))
            self._outcomes.append(o)
            # sin contestar vale 0; si no se ha podido leer, lo decide el alumno
            self._scores.append(so.num(points * o.share) if o.share is not None else "0" if o.text == X.NO_ANSWER and sheet.redo.kind != "none" else "")
        self._keep()
        self.changed.emit()
        self.clockChanged.emit()

    @Slot(int, str)
    def score(self, n: int, text: str) -> None:
        self._scores[n] = text
        self._keep()
        self.clockChanged.emit()

    def _values(self) -> list[Decimal]:
        out = []
        for n, text in enumerate(self._scores, 1):
            try:
                out.append(Decimal(text.strip().replace(",", ".")))
            except InvalidOperation:
                raise FormError(f"Pon los puntos del ejercicio {n}") from None
        return out

    @Property(str, notify=clockChanged)
    def total(self) -> str:
        try:
            return so.num(sum(self._values()))
        except FormError:
            return "—"

    @Slot(result=bool)
    def saveMark(self) -> bool:
        def go() -> None:
            rows = [(e, p, a, o, v) for (e, p), a, o, v in zip(self._items, self._answers, self._outcomes, self._values())]
            exact = [(e, p, a, o, p * o.share if o.share is not None else v) for e, p, a, o, v in rows]  # la nota enseñada va redondeada
            self.service.save(self._subject_of_run, self._title, self._spent, exact)
            for (e, _p, _a, o, v), (_e, points) in zip(exact, self._items):
                if o.share is None and v:  # lo que se corrige a mano cuenta como intento
                    self.core.catalogue.mark(e, v * 2 >= points)
            self._stop()
            self._keep()
        return self._try(go, "Simulacro guardado")

    @Slot()
    def abandon(self) -> None:
        self._stop()
        self._keep()
        self.changed.emit()
        self.clockChanged.emit()

    # -- evolución e historial ----------------------------------------------------------------------------
    def _day(self, t: M.Trial) -> str:
        return so.short_day(t.at.astimezone().date(), self.today())

    @Property("QVariantList", notify=changed)
    def evolution(self) -> list[dict]:
        return [{"mark": float(t.mark), "text": so.num(t.mark), "day": self._day(t), "title": t.title} for t in self._trials if t.mark is not None]

    @Property(int, notify=changed)
    def trialCount(self) -> int:
        return len(self._trials)

    @Property("QVariantList", notify=changed)
    def byTopic(self) -> list[dict]:
        shares = M.by_topic(self._trials)
        return [{"id": t.id, "number": t.number, "title": t.title, "share": shares.get(t.id, 0.0),
                 "text": f"{round(shares[t.id] * 100)} %" if t.id in shares else "—"} for t in self._topics]

    @Property("QVariantMap", notify=changed)
    def weak(self) -> dict:
        found = [t for t in self.byTopic if t["text"] != "—"]
        low = min(found, key=lambda t: t["share"], default=None)
        return {"title": low["title"], "route": f"topic:{self.nav.practice_subject}|{low['id']}"} if low and low["share"] < 0.7 else {}

    @Property("QVariantList", notify=changed)
    def history(self) -> list[dict]:
        numbers = {t.id: t.number for t in self._topics}
        return [{"id": t.key, "made": t.made, "day": self._day(t), "title": t.title + (" · con la solución a la vista" if t.seen else ""),
                 "mark": so.num(t.mark), "tone": "" if t.mark is None else "ok" if t.mark >= M.PASS else "bad", "time": _time(t.minutes),
                 "open": t.made and t.key == self._review,
                 "topics": sorted(({"number": numbers[k], "good": got * 2 >= most, "text": f"Tema {numbers[k]}: {so.num(got)} de {so.num(most)}"}
                                   for k, (got, most) in t.shares.items() if k in numbers), key=lambda x: x["number"])}
                for t in reversed(self._trials)]

    @Slot(str)
    def review(self, key: str) -> None:
        if key.startswith("library:"):
            self.nav.go(key)
            return
        self._review = "" if key == self._review else key
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def reviewed(self) -> list[dict]:
        if not self._review:
            return []
        return [{"title": f"Ejercicio {n}", "text": i["text"], "answer": i["answer"] or "Sin contestar", "solution": i["solution"],
                 "score": f"{so.num(Decimal(i['score']))} de {so.num(Decimal(i['points']))}", "note": i["note"], "key": i["exercise"],
                 "good": Decimal(i["score"]) * 2 >= Decimal(i["points"])}
                for n, i in enumerate(self._guard(lambda: self.service.items(self.nav.practice_subject, self._review), []), 1)]

    @Slot(str)
    def removeMock(self, key: str) -> None:
        self._review = ""
        self._try(lambda: self.service.remove(key), "Simulacro quitado del historial")
