# SPDX-License-Identifier: MIT
"""UI-6: puente de Ejercicios y de un ejercicio abierto (``drill`` en QML).

Los ejercicios, la corrección y el estado son de ``application/exercise_catalogue.py``; aquí se filtran y se
ponen en textos.
"""

from __future__ import annotations

from datetime import timedelta

from PySide6.QtCore import Property, QObject, Signal, Slot

from academic_core.application import exercise_catalogue as X
from academic_core.application import labs_catalog
from academic_core.application import subject_overview as so
from academic_core.application import topic_mastery as TM
from academic_core.application.error_notebook import CIRCUITS, DIGITAL, MATH, PHYSICS, SIGNALS
from academic_core.domain import library as L
from academic_core.domain import practice as P

from . import exercise_figure, state_store
from .circuits_ejercicios import AYUDA_TIPO
from .qml_labs import ROUTE_OF, SERIES_OF, SERIES_OTHER
from .qml_subjects import DataBridge

STATES = {P.NEW: ("Sin hacer", "", ""), P.OK: ("Acertado", "ok", "✓"), P.FAILED: ("Fallado", "bad", "✗"), P.REVIEW: ("Para repasar", "warn", "↻")}
FILTERS = {
    "state": (("", "Cualquier estado"), *((k, STATES[k][0]) for k in (P.NEW, P.FAILED, P.REVIEW, P.OK))),
    "level": (("", "Cualquier dificultad"), ("1", "Fácil"), ("2", "Media"), ("3", "Difícil")),
    "origin": (("", "Cualquier origen"), (X.EXAM, "De examen"), (X.BANK, "De colección"), (X.MADE, "Generados")),
    "kind": (("", "Cualquier tipo"), *X.KINDS.items()),
}
FILTER_NAMES = {"state": "Estado", "level": "Dificultad", "origin": "Origen", "kind": "Tipo"}
LOOSE = "-"           # los que no tienen tema
PAGE = 60             # filas que se enseñan de golpe
RATES = ((P.HARD, "Difícil"), (P.GOOD, "Bien"), (P.EASY, "Fácil"))
SHORT_OPTIONS = 48
#: los generados que no son un circuito que se pueda montar: la herramienta que los hace
TOOL_OF = {"buck-ccm": "power", "linea-zin": "rf", "smith-adaptacion": "rf", "routh-estabilidad": "control", "bode-sintesis": "control",
           "gum-propagacion": "measurement"}


def count(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


class PracticeBridge(DataBridge):
    """Lo común de las pantallas de Practicar: las asignaturas en curso y la elegida."""

    subjectsChanged = Signal()  # aparte: una subclase no puede enlazar sus propiedades a un aviso heredado

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._subjects: list = []

    def _read_subjects(self) -> None:
        self._subjects = self.core.daily_plan.subjects()
        guest = self.nav.practice_guest
        if guest and all(s.stable_id != guest for s in self._subjects) and (found := self.core.academic.get_subject(guest)):
            self._subjects.append(found)
        ids = [s.stable_id for s in self._subjects]
        if self.nav.practice_subject not in ids:
            self.nav.practice_subject = ids[0] if ids else ""

    def _count(self) -> list:
        """Los ejercicios de la asignatura; de paso, cuántos hay, para la columna de secciones."""
        sid = self.nav.practice_subject
        found = self.core.catalogue.all(sid) if sid else []
        self.nav.set_exercise_count(len(found))
        return found

    @staticmethod
    def series(subject) -> int:
        return SERIES_OF.get(subject.code, SERIES_OTHER) if subject else SERIES_OTHER

    @Property("QVariantList", notify=subjectsChanged)
    def subjects(self) -> list[dict]:
        return [{"id": s.stable_id, "name": s.name, "series": self.series(s), "on": s.stable_id == self.nav.practice_subject}
                for s in self._subjects]

    @Property(str, notify=subjectsChanged)
    def subject(self) -> str:
        return self.nav.practice_subject

    @Property(str, notify=subjectsChanged)
    def subjectName(self) -> str:
        return next((s.name for s in self._subjects if s.stable_id == self.nav.practice_subject), "")

    @Slot(str)
    def setSubject(self, subject_id: str) -> None:
        if subject_id != self.nav.practice_subject:
            self.nav.practice_subject, self.nav.practice_guest = subject_id, ""
            self._moved()
            self.refresh()

    def _moved(self) -> None:
        """Ha cambiado la asignatura."""

    def _guard(self, fn, empty=None):
        """Leer algo: si falla, se enseña el motivo y sigue la pantalla."""
        try:
            return fn()
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            return empty


class ExercisesBridge(PracticeBridge):
    changed = Signal()
    sheetChanged = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav, parent)
        self._all: list[X.Exercise] = []
        self._topics: list[X.Topic] = []
        self._exam: tuple[str, set[str]] = ("", set())
        self._makers: list[X.Generator] = []
        self._limit = PAGE
        self._clear_filters()
        self._opened: set[str] = set()
        self._reset_sheet()
        nav.exerciseRequested.connect(self.open)
        nav.topicRequested.connect(self._at_topic)

    @property
    def service(self) -> X.ExerciseCatalogue:
        return self.core.catalogue

    # -- leer ------------------------------------------------------------------------------------------
    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        self._guard(self._read)
        self.subjectsChanged.emit()
        self.changed.emit()
        self.sheetChanged.emit()

    def _read(self) -> None:
        self._all, self._topics, self._exam, self._makers = [], [], ("", set()), []
        self._read_subjects()
        self._all = self._count()
        sid = self.nav.practice_subject
        if not sid:
            return
        self._topics = self.service.topics(sid)
        self._exam = self.service.exam_topics(sid, self.today())
        self._makers = self.service.generators(self._tools())
        if self._topic and self._topic != LOOSE and self._topic not in {t.id for t in self._topics}:
            self._topic = self._concept = ""
        if not self._exam[0]:
            self._only_exam = False

    def _links(self) -> tuple:
        subject = next((s for s in self._subjects if s.stable_id == self.nav.practice_subject), None)
        own = state_store.subject_tools().get(self.nav.practice_subject, [])
        return labs_catalog.links_for(subject.code if subject else "", own)

    def _tools(self) -> set[str]:
        return {tool for _name, _icon, tool in self._links()}

    def _moved(self) -> None:
        self._clear_filters()
        self._reset_sheet()

    # -- temario ------------------------------------------------------------------------------------------
    @Property(bool, notify=changed)
    def hasTopics(self) -> bool:
        return bool(self._topics)

    @Property(int, notify=changed)
    def total(self) -> int:
        return len(self._all)

    @Property("QVariantList", notify=changed)
    def tree(self) -> list[dict]:
        out = []
        for t in self._topics:
            mine = [e for e in self._all if e.topic == t.id]
            out.append({"id": t.id, "number": t.number, "title": t.title, "count": len(mine), "open": t.id in self._opened,
                        "on": self._topic == t.id and not self._concept, "concepts": [
                            {"name": name, "count": n.total, "tone": concept_tone(n),
                             "on": self._topic == t.id and so.norm(self._concept) == so.norm(name)}
                            for name in TM.concept_names(t, self._all)
                            for n in [TM.count(name, TM.of_concept(self._all, t.id, name))]]})
        if loose := sum(not e.topic for e in self._all):
            out.append({"id": LOOSE, "number": 0, "title": "Sin tema", "count": loose, "open": False, "on": self._topic == LOOSE, "concepts": []})
        return out

    @Slot(str)
    def fold(self, topic_id: str) -> None:
        self._opened ^= {topic_id}
        self.changed.emit()

    @Slot(str, str)
    def pick(self, topic_id: str, concept: str) -> None:
        """Vacío: todos los temas."""
        self._topic, self._concept, self._limit = topic_id, concept, PAGE
        if topic_id:
            self._opened.add(topic_id)
        self.changed.emit()

    def _at_topic(self, subject_id: str, topic_id: str, concept: str) -> None:
        self.nav.practice_subject = self.nav.practice_guest = subject_id
        self._moved()
        self.refresh()
        self.pick(topic_id, concept)

    # -- filtros --------------------------------------------------------------------------------------------
    def _clear_filters(self) -> None:
        self._topic = self._concept = ""
        self._chosen = dict.fromkeys(FILTERS, "")
        self._only_exam = False
        self._limit = PAGE

    @Property("QVariantList", notify=changed)
    def filters(self) -> list[dict]:
        return [{"key": k, "name": FILTER_NAMES[k], "value": self._chosen[k], "options": [{"id": i, "name": n} for i, n in options]}
                for k, options in FILTERS.items()]

    @Slot(str, str)
    def setFilter(self, key: str, value: str) -> None:
        self._chosen[key] = value
        self._limit = PAGE
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def exam(self) -> dict:
        return {"text": f"Solo temas que han caído en: {self._exam[0]}", "on": self._only_exam} if self._exam[0] else {}

    @Slot()
    def toggleExam(self) -> None:
        self._only_exam = not self._only_exam
        self._limit = PAGE
        self.changed.emit()

    def _shown(self) -> list[X.Exercise]:
        c, today = self._chosen, self.today()
        return [e for e in self._all
                if (not self._topic or e.topic == ("" if self._topic == LOOSE else self._topic))
                and (not self._concept or so.norm(e.concept) == so.norm(self._concept))
                and c["state"] in ("", e.standing.state(today)) and c["level"] in ("", str(e.level))
                and c["origin"] in ("", e.origin) and c["kind"] in ("", e.kind)
                and (not self._only_exam or e.topic in self._exam[1])]

    @Property(str, notify=changed)
    def heading(self) -> str:
        if self._topic == LOOSE:
            return "Sin tema"
        return self._concept or next((t.title for t in self._topics if t.id == self._topic), "Todos los ejercicios")

    @Property(str, notify=changed)
    def line(self) -> str:
        shown = self._shown()
        return f"{len(shown)} · ~{sum(e.minutes for e in shown)} min"

    @Property("QVariantList", notify=changed)
    def rows(self) -> list[dict]:
        return [self._row(e) for e in self._shown()[:self._limit]]

    @Property(int, notify=changed)
    def more(self) -> int:
        return max(0, len(self._shown()) - self._limit)

    @Slot()
    def showMore(self) -> None:
        self._limit += PAGE
        self.changed.emit()

    def _row(self, e: X.Exercise) -> dict:
        state, tone, sign = STATES[e.standing.state(self.today())]
        topic = next((t.title for t in self._topics if t.id == e.topic), "Sin tema")
        return {"key": e.key, "title": e.title, "state": state, "tone": tone, "sign": sign, "level": e.level,
                "note": f"{e.concept or topic} · {X.KINDS[e.kind]} · ~{e.minutes} min",
                "origin": e.label if e.origin == X.EXAM else "colección" if e.origin == X.BANK else "generado",
                "exam": e.origin == X.EXAM}

    @Property(bool, notify=changed)
    def canStart(self) -> bool:
        return self._first() is not None

    def _first(self) -> X.Exercise | None:
        return next((e for e in self._shown() if e.standing.state(self.today()) != P.OK), None)

    @Slot()
    def start(self) -> None:
        if (e := self._first()) is not None:
            self.open(e.key)

    # -- generar ------------------------------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def makers(self) -> list[dict]:
        return [{"id": n, "name": g.name, "levels": g.levels} for n, g in enumerate(self._makers)]

    @Property("QVariantList", notify=changed)
    def topicOptions(self) -> list[dict]:
        return [{"id": "", "name": "Sin tema"}] + [{"id": t.id, "name": f"{t.number} · {t.title}"} for t in self._topics]

    @Property(str, notify=changed)
    def topicChosen(self) -> str:
        return "" if self._topic == LOOSE else self._topic

    @Slot(int, int, str, result=bool)
    def generate(self, maker: int, level: int, topic_id: str) -> bool:
        made: list[str] = []
        if not self._try(lambda: made.append(self.service.generate(self.nav.practice_subject, self._makers[maker], level, topic_id))):
            return False
        self.open(made[0])
        return True

    # -- un ejercicio ------------------------------------------------------------------------------------------------
    def _reset_sheet(self) -> None:
        self._key = ""
        self._sheet: X.Sheet | None = None
        self._answers: dict = {}
        self._outcome: X.Outcome | None = None
        self._tries = self._hints = 0
        self._solution = False
        self._rate = ""

    def _now(self) -> X.Exercise | None:
        return next((e for e in self._all if e.key == self._key), None)

    @Slot(str)
    def open(self, key: str) -> None:
        if self.core is None:
            return
        if not self._all:
            self.refresh()
        if all(e.key != key for e in self._all):  # puede ser de otra asignatura
            found = self._guard(lambda: self.service.find(key, [s.stable_id for s in self.core.academic.all_subjects()]))
            if found is None:
                self.nav.message.emit("Ese ejercicio no está en ninguna asignatura")
                return
            self.nav.practice_subject = self.nav.practice_guest = found.subject_id
            self._clear_filters()
            self.refresh()
        self._reset_sheet()
        self._key = key
        self._sheet = self._guard(lambda: self.service.sheet(self._now()))
        self.sheetChanged.emit()
        self.nav.go("practice/exercise")

    @Property("QVariantMap", notify=sheetChanged)
    def sheet(self) -> dict:
        e, s = self._now(), self._sheet
        if e is None or s is None:
            return {}
        number = next((t.number for t in self._topics if t.id == e.topic), 0)
        tool = self._tool(e)
        return {"key": e.key, "title": e.title, "topic": number, "topicId": e.topic, "concept": e.concept, "origin": e.label,
                "exam": e.origin == X.EXAM, "level": e.level, "points": f"{so.num(e.points)} puntos" if e.points else "",
                "note": f"{X.KINDS[e.kind]} · ~{e.minutes} min", "text": s.text, "data": list(s.data),
                "back": "Ejercicios" + (f" · {e.concept}" if e.concept else ""), "margin": s.margin,
                "review": e.standing.state(self.today()) == P.REVIEW, "toolName": tool[0], "toolRoute": tool[1],
                "made": e.origin == X.MADE, "hints": len(s.hints)}

    def _tool(self, e: X.Exercise) -> tuple[str, str]:
        lab = self.service.lab_of(e)
        if lab == CIRCUITS:
            if self._sheet and self._sheet.drawn:
                return "el circuito en Resolver", exercise_figure.route(self._sheet.drawn, self._solved)
            tool = TOOL_OF.get(str(e.source.get("semilla") or "").partition("@")[0], "")
            return (labs_catalog.BY_ID[tool].name, ROUTE_OF[tool]) if tool else ("Resolver circuitos", ROUTE_OF["solve"])
        if lab == DIGITAL:
            return "Lógica digital", ROUTE_OF["digital"]
        if lab == MATH:
            return "Matemáticas", ROUTE_OF["math"]
        if lab == PHYSICS:
            return "Física", ROUTE_OF["physics"]
        if lab == SIGNALS:
            return "Señales y sistemas", ROUTE_OF["signals"]
        wanted = e.source["question"].tool if e.origin == X.EXAM else ""
        return next(((labs_catalog.BY_ID[tool].name, ROUTE_OF[tool]) for tool in [wanted] if tool in labs_catalog.BY_ID), ("", ""))

    @property
    def _solved(self) -> bool:
        return self._solution or (self._outcome is not None and self._outcome.ok is True)

    @Property("QVariantMap", notify=sheetChanged)
    def figure(self) -> dict:
        """El circuito del enunciado y, ya resuelto, en qué se aparta Resolver de él."""
        f = self._sheet.drawn if self._sheet else None
        drawn = exercise_figure.drawing(f)
        return {"box": drawn, "note": f.note if self._solved else ""} if drawn else {}

    @Property("QVariantMap", notify=sheetChanged)
    def form(self) -> dict:
        if self._sheet is None:
            return {}
        r, marks = self._sheet.redo, self._outcome.marks if self._outcome else {}
        whole = self._outcome.ok if self._outcome and len(r.fields) == 1 else None
        return {**answer_form(r, self._answers, self.service.lab_of(self._now()) == CIRCUITS),
                "marks": [marks.get(f.name, whole) for f in r.fields]}

    @Property("QVariantList", notify=sheetChanged)
    def hints(self) -> list[str]:
        return list(self._sheet.hints[:self._hints]) if self._sheet else []

    @Property("QVariantMap", notify=sheetChanged)
    def solution(self) -> dict:
        if not self._solution or self._sheet is None:
            return {}
        return {"lines": list(self._sheet.solution), "source": self._sheet.solution_from, "file": self._solution_file()}

    @Property(bool, notify=sheetChanged)
    def hasSolution(self) -> bool:
        return self._sheet is not None and bool(self._sheet.solution or self._solution_file())

    def _solution_file(self) -> str:
        e = self._now()
        f = e.source.get("file") if e else None
        return f"library:{f.subject_id}|{f.meta.solution}" if f and f.meta.solution else ""

    @Property("QVariantMap", notify=sheetChanged)
    def result(self) -> dict:
        """Lo que ha dicho el corrector; vacío si no se ha comprobado."""
        o = self._outcome
        if o is None:
            return {}
        good, all_ = sum(v is True for v in o.marks.values()), len(o.marks)
        parts = ["A la primera" if self._tries == 1 else f"En {self._tries} intentos"]
        if self._hints:
            parts.append(f"con {count(self._hints, 'pista')}")
        return {"ok": o.ok is True, "bad": o.ok is False, "text": o.text, "how": " · ".join(parts),
                "score": f"{good} de {all_} bien." if all_ > 1 else "",
                "advice": "" if o.ok is not False else
                "Prueba una pista o mira la solución." if self._tries > 1 else "Revisa y vuelve a comprobar.",
                "seen": o.ok is True and self._solution}

    @Property("QVariantMap", notify=sheetChanged)
    def verdict(self) -> dict:
        """Cuando lo corrige el alumno: qué se le pregunta y qué ha dicho."""
        e, o = self._now(), self._outcome
        if e is None or self._sheet is None:
            return {}
        own = self._sheet.redo.kind == "none" or (o is not None and o.ok is None and o.answered and o.share is None)
        return {"ask": own, "state": e.standing.result if self._tries else ""}

    @Property("QVariantMap", notify=sheetChanged)
    def next(self) -> dict:
        """«¿Cómo te ha ido?» y cuándo vuelve."""
        names = [name for _k, name in RATES]
        if not self._rate:
            return {"options": names, "index": -1, "text": "Decide cuándo vuelve a salir."}
        days = self.service.gaps()[self._rate]
        when = "mañana" if days == 1 else f"en {days} días"
        day = so.short_day(self.today() + timedelta(days=days), self.today())
        return {"options": names, "index": [k for k, _n in RATES].index(self._rate), "text": f"Volverá a salir {when} ({day})."}

    @Slot(str, str)
    def write(self, name: str, text: str) -> None:
        self._answers[name] = text

    @Slot(int)
    def choose(self, index: int) -> None:
        self._answers = chosen(self._sheet.redo, self._answers, index)
        self.sheetChanged.emit()

    @Slot()
    def check(self) -> None:
        e = self._now()
        if e is None:
            return
        self._outcome = self._guard(lambda: self.service.check(e, self._answers))
        if self._outcome is not None and self._outcome.answered:
            self._tries += 1
        self._rate = ""
        self.refresh()

    @Slot()
    def hint(self) -> None:
        if self._sheet and self._hints < len(self._sheet.hints):
            self._hints += 1
            self.sheetChanged.emit()

    @Slot()
    def showSolution(self) -> None:
        e = self._now()
        if e is not None and not self._solution:
            self._solution = True
            if self._sheet.redo.kind != "none":  # si se corrige a mano, mirarla es lo que toca
                self._guard(lambda: self.service.saw_solution(e))
            self.refresh()

    @Slot(bool)
    def mark(self, ok: bool) -> None:
        self._tries += 1
        self._try(lambda: self.service.mark(self._now(), ok), "Apuntado como acertado" if ok else "Apuntado como fallado")

    @Slot(int)
    def rate(self, index: int) -> None:
        self._rate = RATES[index][0]
        self._try(lambda: self.service.rate(self._now(), self._rate))

    @Slot()
    def toggleReview(self) -> None:
        e = self._now()
        if e is None:
            return
        on = e.standing.state(self.today()) != P.REVIEW
        self._try(lambda: self.service.review(e, on), "Marcado para repasar" if on else "Quitado de los repasos")

    @Property("QVariantList", notify=sheetChanged)
    def siblings(self) -> list[dict]:
        e = self._now()
        if e is None or not e.concept:
            return []
        return [self._row(x) for x in self._all if x.key != e.key and x.topic == e.topic and so.norm(x.concept) == so.norm(e.concept)]

    @Property("QVariantList", notify=sheetChanged)
    def material(self) -> list[dict]:
        e = self._now()
        if e is None:
            return []
        out = []
        if e.topic:
            files = self._guard(lambda: self.core.library.files(e.subject_id), [])
            out = [{"name": f.title, "route": f"library:{f.subject_id}|{f.resource_id}"} for f in files
                   if f.tab == L.NOTES and f.meta.topic == e.topic][:4]
        if e.origin == X.EXAM:
            out.append({"name": "Ver el examen original", "route": f"library:{e.subject_id}|{e.source['file'].resource_id}"})
        if e.standing.result == P.FAILED:
            out.append({"name": "Cuaderno de errores", "route": "errors"})
        return out

    @Property("QVariantList", notify=sheetChanged)
    def conceptOptions(self) -> list[str]:
        return self.conceptsOf(self.sheet.get("topicId", ""))

    @Slot(str, result="QVariantList")
    def conceptsOf(self, topic_id: str) -> list[str]:
        topic = next((t for t in self._topics if t.id == topic_id), None)
        return TM.concept_names(topic, self._all) if topic else []

    @Slot(str, str, result=bool)
    def fileUnder(self, topic_id: str, concept: str) -> bool:
        return self._try(lambda: self.service.file_under(self._now(), topic_id, concept.strip()), "Tema guardado")

    @Slot()
    def remove(self) -> None:
        e = self._now()
        if e is not None and self._try(lambda: self.service.remove(e), "Ejercicio quitado"):
            self._reset_sheet()
            self.nav.go("practice/exercises")


def concept_tone(n: TM.ConceptCount) -> str:
    """Rojo si hay alguno fallado, verde si hay acertados, gris si no hay ejercicios."""
    return "none" if not n.total else "bad" if n.bad else "ok" if n.good else "new"


def answer_form(redo, answers: dict, circuit: bool = False) -> dict:
    """Las casillas de un ejercicio con lo que lleva escrito."""
    picked = answers.get("selected", [])
    return {"kind": redo.kind, "note": redo.note, "chosen": picked,
            "inline": redo.kind == "one" and sum(map(len, redo.options)) <= SHORT_OPTIONS,
            "options": [{"name": o, "on": i in picked} for i, o in enumerate(redo.options)],
            "fields": [{"name": f.name, "label": f.label, "value": answers.get(f.name, ""), "hint": _hint(f, circuit)} for f in redo.fields]}


def _hint(f, circuit: bool) -> str:
    if circuit and f.hint != "numerico":
        return AYUDA_TIPO.get(f.hint, "")
    unit = "" if f.unit in ("", "1") else f.unit
    return f"número y unidad ({unit})" if unit else f.hint if f.hint and not circuit else "tu resultado"


def chosen(redo, answers: dict, index: int) -> dict:
    now = set(answers.get("selected", []))
    return {**answers, "selected": [index] if redo.kind == "one" else sorted(now ^ {index})}
