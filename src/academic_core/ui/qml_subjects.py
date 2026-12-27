# SPDX-License-Identifier: MIT
"""UI-4: puentes de la portada de asignaturas (``plan``) y de la ficha abierta (``sheet``).

Los datos salen de ``application/subject_overview.py``; aquí solo se ponen en textos y tonos.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from academic_core.application import forms, labs_catalog
from academic_core.application import subject_overview as so
from academic_core.application.topic_mastery import RATINGS
from academic_core.domain.course_material import provider_of
from academic_core.domain.entities import SubjectStaff
from academic_core.domain.identity import slugify

from . import state_store
from .qml_bridge import Bridge
from .qml_labs import ICONS, ROUTE_OF

TONES = {"superada": "ok", "cursando": "accent", "pendiente": "mute", "no_superada": "bad",
         "no_elegida": "mute"}
ACTIVITY_KINDS = ("entrega", "tarea_general", "examen_parcial", "examen_final")
UPCOMING_SHOWN = 3
_PROVIDERS = {"wuolah": "Wuolah", "studocu": "Studocu", "drive": "Google Drive", "github": "GitHub",
              "youtube": "YouTube"}


def _pick(names: dict, current: str) -> list[dict]:
    return [{"id": key, "name": name, "on": key == current} for key, name in names.items()]


def _meta(row: so.Row) -> str:
    """«6 ECTS · optativa»"""
    return f"{so.num(row.ects)} ECTS" + (f" · {so.KINDS[row.kind].lower()}" if row.optional else "")


def day_tag(info) -> dict:
    """La etiqueta de un día: A, B o por qué no hay clase."""
    if info.kind:
        return {"text": {"festivo": "Festivo", "no_lectivo": "NL", "examenes": "Exám."}[info.kind],
                "tone": "ok" if info.kind == "no_lectivo" else "bad"}
    return {"text": info.type, "tone": {"A": "warn", "B": "accent", "": ""}[info.type]}


def activity_fields(v: dict, today: date) -> dict:
    title, day = forms.text(v["title"], "el título"), forms.day(v["day"], today)
    start, end = time_range(v["start"], v["end"])
    return {"title": title, "day": day, "start": start, "end": end, "room": v["room"].strip()}


def finish_activity(core, activity_id: str, done: bool) -> None:
    """Una tarea del calendario o de un proyecto (su id es un número)."""
    if activity_id.isdigit():
        core.projects.change_task(int(activity_id), state="done" if done else "todo")
    else:
        core.calendar.complete(activity_id, done)


def time_range(start: str, end: str) -> tuple[str, str]:
    start, end = forms.hour(start, "Hora"), forms.hour(end, "Hasta")
    if not end:  # una sola hora es la hora límite
        return "", start
    if start and end <= start:
        raise forms.FormError("La hora de fin tiene que ser posterior a la de inicio")
    return start, end


class DataBridge(Bridge):
    """Escribir algo: guarda, vuelve a leer y deja el motivo en ``formError`` si no se pudo."""

    formErrorChanged = Signal()
    said = Signal(str)  # aviso breve

    def __init__(self, core, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.core = core
        self._form_error = ""

    @staticmethod
    def today() -> date:
        return date.today()

    @Property(str, notify=formErrorChanged)
    def formError(self) -> str:
        return self._form_error

    @Slot()
    def clearFormError(self) -> None:
        self._fail("")

    def _fail(self, text: str) -> None:
        if text != self._form_error:
            self._form_error = text
            self.formErrorChanged.emit()

    def _try(self, fn, said: str = "") -> bool:
        try:
            fn()
        except forms.FormError as exc:
            self._fail(str(exc))
            return False
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            self._fail(f"{self.errorMessage} {self.errorAction}".strip())
            return False
        self._fail("")
        self.refresh()
        if said:
            self.said.emit(said)
        return True

    def refresh(self) -> None:
        raise NotImplementedError

    # -- datos de la asignatura: los usan el alta y «editar» --------------------------------
    def _terms(self) -> list[dict]:
        if self.core is None:
            return []
        return [{"id": t["term"].stable_id,
                 "name": f"{y['year'].label} · {t['term'].label or t['term'].kind.capitalize()}"}
                for u in self.core.queries.tree() for d in u["degrees"] for y in d["years"]
                for t in y["terms"]]

    @Property("QVariantList", constant=True)
    def kinds(self) -> list[dict]:
        return _pick(so.KINDS, "")

    @Property("QVariantList", constant=True)
    def states(self) -> list[dict]:
        return _pick(so.STATES, "")

    def _values(self, v: dict) -> dict:
        course = forms.number(str(v.get("course") or 0), "curso", 0, 10)
        return {"name": forms.text(v["name"], "el nombre"), "code": v["code"].strip(),
                "credits": float(forms.number(v["ects"] or "0", "créditos", 0, 60)),
                "kind": v["kind"], "course": int(course), "term_id": v["term"]}


class PlanBridge(DataBridge):
    changed = Signal()

    def __init__(self, core=None, parent: QObject | None = None) -> None:
        super().__init__(core, parent)
        self._rows: list[so.Row] = []
        self._summary: dict = {}
        self._current: list[dict] = []
        self._chosen: dict[str, set] = {}
        self._text, self._group, self._sort, self._view = "", "curso", "plan", "board"

    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        try:
            self._rows = so.rows(self.core)
            self._summary = self._read_summary()
            self._current = self._read_current()
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
        self.changed.emit()

    def _read_summary(self) -> dict:
        s = so.summary(self.core, self._rows)
        total = s["total"]
        share = (lambda v: float(min(Decimal(1), v / total))) if total else (lambda v: 0.0)
        return {"done": so.num(s["done"]), "total": so.num(total) if total else "",
                "percent": so.num(s["percent"], 0), "doneShare": share(s["done"]),
                "currentShare": min(1 - share(s["done"]), share(s["current"])),
                "current": so.num(s["current"]), "optional": so.num(s["optional_done"]),
                "optionalTotal": so.num(s["optional_total"]) if s["optional_total"] is not None else "",
                "mean": so.num(s["mean"])}

    def _read_current(self) -> list[dict]:
        out = []
        for r in self._rows:
            if r.state != "cursando":
                continue
            topics = so.topics(self.core, r.id)
            solid = sum(t["state"] == "dominado" for t in topics)
            due = so.next_text(so.activities(self.core, r.id), self.today())
            docs = len(self.core.material.documents(r.id))
            out.append({"id": r.id, "name": r.name, "quarter": f"Q{r.quarter}" if r.quarter else "",
                        "meta": _meta(r), "due": due or "Al día", "busy": bool(due),
                        "share": solid / len(topics) if topics else 0.0,
                        "topics": f"{solid} de {len(topics)} temas" if topics else "sin temario",
                        "docs": docs, "order": (not due, r.quarter or 99, so.norm(r.name))})
        return sorted(out, key=lambda c: c.pop("order"))

    @Property("QVariantMap", notify=changed)
    def summary(self) -> dict:
        return self._summary

    @Property("QVariantList", notify=changed)
    def current(self) -> list[dict]:
        return self._current

    @Property(str, notify=changed)
    def currentNote(self) -> str:
        mine = [r for r in self._rows if r.state == "cursando"]
        quarters = sorted({r.quarter for r in mine if r.quarter})
        span = "" if not quarters else (f" · Q{quarters[0]}" if len(quarters) == 1
                                        else f" · de Q{quarters[0]} a Q{quarters[-1]}")
        return self._count(mine) + span

    @staticmethod
    def _count(mine: list[so.Row]) -> str:
        return (f"{len(mine)} asignatura{'' if len(mine) == 1 else 's'} · "
                f"{so.num(sum((r.ects for r in mine), Decimal(0)))} ECTS")

    @Property(str, notify=changed)
    def planNote(self) -> str:
        return self._count(self._rows)

    @Property(int, notify=changed)
    def count(self) -> int:
        return len(self._rows)

    # -- filtros, orden y vista ------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def filters(self) -> list[dict]:
        return so.facets(self._rows, self._chosen)

    @Property(bool, notify=changed)
    def filtered(self) -> bool:
        return bool(self._text or any(self._chosen.values()))

    @Property(str, notify=changed)
    def text(self) -> str:
        return self._text

    @Property("QVariantList", notify=changed)
    def groups(self) -> list[dict]:
        return _pick(so.GROUPS, self._group)

    @Property("QVariantList", notify=changed)
    def sorts(self) -> list[dict]:
        return _pick(so.SORTS, self._sort)

    @Property(str, notify=changed)
    def sort(self) -> str:
        return self._sort

    @Property(str, notify=changed)
    def view(self) -> str:
        return self._view

    @Slot(str, "QVariant")
    def toggle(self, key: str, value) -> None:
        self._chosen.setdefault(key, set()).symmetric_difference_update({value})
        self.changed.emit()

    @Slot(str)
    def search(self, text: str) -> None:
        if text.strip() != self._text:
            self._text = text.strip()
            self.changed.emit()

    @Slot()
    def clearFilters(self) -> None:
        self._chosen, self._text = {}, ""
        self.changed.emit()

    @Slot(str)
    def setGroup(self, key: str) -> None:
        self._group = key if key in so.GROUPS else self._group
        self.changed.emit()

    @Slot(str)
    def setSort(self, key: str) -> None:
        self._sort = key if key in so.SORTS else self._sort
        self.changed.emit()

    @Slot(str)
    def setView(self, key: str) -> None:
        self._view = "table" if key == "table" else "board"
        self.changed.emit()

    def _shown(self) -> list[so.Row]:
        return so.select(self._rows, self._chosen, self._text, self._sort)

    @staticmethod
    def _row(r: so.Row) -> dict:
        graded = r.state in ("superada", "no_superada") and r.grade is not None
        grade = so.num(r.grade) if graded else "—"
        grade += ",0" if grade.isdigit() else ""  # en columna: 6,0 bajo 6,8
        side = grade if graded else "en curso" if r.state == "cursando" else ""
        return {"id": r.id, "code": r.code, "name": r.name, "ects": so.num(r.ects), "side": side,
                "tone": TONES[r.state], "state": so.STATES[r.state], "kind": so.KINDS[r.kind],
                "place": " · ".join(p for p in (f"{r.course}.º" if r.course else "",
                                                f"Q{r.quarter}" if r.quarter else "") if p) or "—",
                "grade": grade}

    @Property("QVariantList", notify=changed)
    def sections(self) -> list[dict]:
        if self._view != "board":
            return []
        found = so.board(self._rows, self._shown(), self._group, "optativa" in self._chosen.get("kind", ()))
        for section in found:
            for column in section["columns"]:
                for key in ("rows", "options"):
                    column[key] = [self._row(r) for r in column[key]]
        return found

    @Property("QVariantList", notify=changed)
    def table(self) -> list[dict]:
        return [self._row(r) for r in self._shown()] if self._view == "table" else []

    @Property(int, notify=changed)
    def shownCount(self) -> int:
        return len(self._shown())

    # -- escribir --------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def terms(self) -> list[dict]:
        return self._terms()

    @Slot(str, result=bool)
    def setTotal(self, text: str) -> bool:
        """ECTS del título: sin esto no hay porcentaje ni total de optativas."""
        def save():
            names = (self.core.personal.setting("degree.final_project_names") or "").split("|")
            self.core.plans.set_degree_plan(str(forms.number(text, "créditos del título", 1, 1000)),
                                            tuple(n for n in names if n))
        return self._try(save)

    @Slot("QVariantMap", result=str)
    def create(self, values: dict) -> str:
        """El id de la asignatura nueva, o ``""`` con el motivo en ``formError``."""
        made = []

        def save():
            v = self._values(values)
            if not v["term_id"]:
                raise forms.FormError("Falta el periodo: crea antes un curso académico")
            if self.core.academic.get_subject(f"subject:{slugify(v['name'])}"):
                raise forms.FormError("Ya hay una asignatura con ese nombre")
            subject = self.core.svc.create_subject(**v)
            self.core.career.change_status(subject.stable_id, values["state"])
            made.append(subject.stable_id)
        return made[0] if self._try(save) else ""


class CourseBridge(DataBridge):
    """La ficha de la asignatura que está abierta en ``nav``."""

    changed = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._data: dict = {}
        self._activities: list[so.Activity] = []
        self._filter, self._scheme = 0, ""
        self._guess: dict[str, Decimal] = {}          # notas supuestas: no se guardan
        self._guess_error = ""
        self._monday = self._this_monday()
        self._open = ""
        self._own_tools: list[str] = []
        nav.changed.connect(self._sync)
        self._sync()

    def _this_monday(self) -> date:
        return self.today() - timedelta(days=self.today().weekday())

    @Slot()
    def _sync(self) -> None:
        if self.nav.subjectId != self._open:
            self._open, self._scheme, self._filter = self.nav.subjectId, "", 0
            self._guess, self._guess_error = {}, ""
            self._monday = self._this_monday()
            self.refresh()

    @Slot()
    def refresh(self) -> None:
        self._data, self._activities = {}, []
        if self.core is not None and self._open:
            try:
                self._read()
            except Exception as exc:  # frontera con la interfaz
                self._show(exc)
        self.changed.emit()

    def _read(self) -> None:
        core, sid, today = self.core, self._open, self.today()
        subject = core.academic.get_subject(sid)
        if subject is None:
            return
        self._activities = so.activities(core, sid)
        term = next((t for t in core.academic.all_terms() if t.stable_id == subject.term_id), None)
        quarter = so.quarter_of(subject.course, term)
        docs = core.material.documents(sid)
        self._data = {
            "info": {
                "id": sid, "name": subject.name, "code": subject.code, "state": subject.state,
                "stateLabel": so.STATES[subject.state], "tone": TONES[subject.state],
                "ects": so.num(Decimal(str(subject.credits))), "kind": subject.kind,
                "course": subject.course, "term": subject.term_id,
                "virtual": subject.virtual_classroom, "description": subject.description,
                "final": (subject.final_grade or "").replace(".", ","),
                "place": " · ".join(p for p in (f"Q{quarter}" if quarter else "",
                                                f"{so.num(Decimal(str(subject.credits)))} ECTS") if p),
                "line": " · ".join(p for p in (
                    subject.code, f"Q{quarter}" if quarter else "", so.KINDS[subject.kind],
                    f"{so.num(Decimal(str(subject.credits)))} ECTS") if p),
                "docs": len(docs)},
            "topics": [{**t, "number": i + 1, "rating": RATINGS.index(t["state"]) if t["state"] else -1}
                       for i, t in enumerate(so.topics(core, sid))],
            "grades": self._read_grades(),
            "staff": self._read_staff(),
            "links": [{"id": x.stable_id, "name": x.name, "url": x.url,
                       "note": x.kind or _PROVIDERS.get(provider_of(x.url), "enlace")}
                      for x in core.course_material.externals_of(sid)],
            "tools": self._read_tools(subject),
            "week": self._read_week(today),
            "facts": self._read_facts(subject, term),
            "guides": [d.filename or d.resource_id for d in docs if d.category == "guia_docente"],
            "notebook": [{"name": g.key, "value": g.value.replace(".", ","), "weight": so.num(g.weight)}
                         for g in core.gradebook.grades_of(sid)],
        }

    def _read_facts(self, subject, term) -> list[dict]:
        previous = [p.name for x in self.core.academic.prerequisites_of(subject.stable_id)
                    if (p := self.core.academic.get_subject(x))]
        leads = [p.name for p, link in self.core.academic.staff_of(subject.stable_id)
                 if link.role.casefold() in ("coordinador", "responsable")]
        facts = (("Código", subject.code), ("Créditos", f"{so.num(Decimal(str(subject.credits)))} ECTS"),
                 ("Tipo", so.KINDS[subject.kind]), ("Curso", f"{subject.course}.º" if subject.course else ""),
                 ("Periodo", term.label if term else ""), ("Responsable", ", ".join(leads)),
                 ("Requisitos previos", ", ".join(previous)))
        return [{"name": k, "value": v} for k, v in facts if v]

    def _read_tools(self, subject) -> list[dict]:
        own = state_store.subject_tools().get(subject.stable_id, [])
        self._own_tools = own
        return [{"name": name, "icon": ICONS[icon], "route": ROUTE_OF[tool],
                 "where": labs_catalog.BY_ID[tool].where}
                for name, icon, tool in labs_catalog.links_for(subject.code, own)]

    def _read_staff(self) -> list[dict]:
        out = []
        for p, link in self.core.academic.staff_of(self._open):
            words = [w for w in p.name.split() if w[0].isalpha()]
            out.append({
                "id": p.stable_id, "name": p.name, "role": link.role, "groups": link.groups,
                "initials": "".join(w[0] for w in words[:2]).upper(),
                "note": " · ".join(x for x in (link.role[:1].upper() + link.role[1:], link.groups) if x),
                "email": link.email or p.email, "office": link.office or p.office,
                "virtual": link.virtual_url or p.virtual_classroom})
        return out

    # -- propiedades -----------------------------------------------------------------------
    @Property(bool, notify=changed)
    def ready(self) -> bool:
        return bool(self._data)

    @Property("QVariantMap", notify=changed)
    def info(self) -> dict:
        return self._data.get("info", {})

    @Property("QVariantList", notify=changed)
    def terms(self) -> list[dict]:
        return self._terms()

    @Property("QVariantList", notify=changed)
    def topics(self) -> list[dict]:
        return self._data.get("topics", [])

    @Property("QVariantList", notify=changed)
    def staff(self) -> list[dict]:
        return self._data.get("staff", [])

    @Property("QVariantList", notify=changed)
    def links(self) -> list[dict]:
        return self._data.get("links", [])

    @Property("QVariantList", notify=changed)
    def tools(self) -> list[dict]:
        return self._data.get("tools", [])

    @Property("QVariantList", notify=changed)
    def ownTools(self) -> list[str]:
        return self._own_tools if self._data else []

    @Property("QVariantList", notify=changed)
    def facts(self) -> list[dict]:
        return self._data.get("facts", [])

    @Property("QVariantList", notify=changed)
    def studyHours(self) -> list[dict]:  # noqa: N802
        return so.study_hours(self.core, self._subject_id) if self.core and self._subject_id else []

    @Property(str, notify=changed)
    def totalStudyHours(self) -> str:  # noqa: N802
        return so.num(so.total_study_hours(self.core, self._subject_id)) if self.core and self._subject_id else "0"

    @Slot(str, str, result=bool)
    def logStudyHours(self, hours: str, note: str = "") -> bool:  # noqa: N802
        if not self.core or not self._subject_id:
            return False
        try:
            so.log_study_hours(self.core, self._subject_id, hours, note)
        except Exception as exc:  # noqa: BLE001
            self._show(exc)
            return False
        self.changed.emit()
        return True

    @Slot(str, result=bool)
    def deleteStudyLog(self, entry_id: str) -> bool:  # noqa: N802
        if not self.core or not self._subject_id:
            return False
        ok = so.delete_study_log(self.core, self._subject_id, entry_id)
        if ok:
            self.changed.emit()
        return ok

    @Property(str, notify=changed)
    def gradeFormula(self) -> str:  # noqa: N802
        return so.grade_formula(self.core, self._subject_id) if self.core and self._subject_id else ""

    @Slot(str, result=bool)
    def setGradeFormula(self, formula: str) -> bool:  # noqa: N802
        if not self.core or not self._subject_id:
            return False
        try:
            so.set_grade_formula(self.core, self._subject_id, formula)
        except Exception as exc:  # noqa: BLE001
            self._show(exc)
            return False
        self.changed.emit()
        return True

    @Property("QVariantList", notify=changed)
    def guides(self) -> list[str]:
        return self._data.get("guides", [])

    @Property("QVariantList", notify=changed)
    def notebook(self) -> list[dict]:
        """Notas apuntadas en la app de widgets, que las guarda aparte y no entran en la media."""
        return self._data.get("notebook", [])

    # -- actividades -----------------------------------------------------------------------
    def _activity(self, a: so.Activity) -> dict:
        today = self.today()
        label, tone = a.state(today)
        return {"id": a.id, "source": a.source, "family": a.family, "label": a.label, "title": a.title,
                "day": so.short_day(a.day, today) if a.day else "Sin fecha",
                "bigDay": f"{so.WEEKDAYS[a.day.weekday()][:3].capitalize()} {so.short_day(a.day, today)}"
                          if a.day else "Sin fecha",
                "note": " · ".join(x for x in (so.when(a.day, today) if a.day else "", a.time, a.room) if x),
                "state": label, "tone": tone, "pending": a.pending, "canFinish": a.source in ("task", "project_task"), "project": a.project_id,
                "weight": f"{so.num(a.weight)} %" if a.weight is not None else "—",
                "score": a.score.replace(".", ",") or "—"}

    @Property("QVariantList", notify=changed)
    def upcoming(self) -> list[dict]:
        shown = [a for a in self._activities if a.pending and a.state(self.today())[0] != "Ya pasó"]
        return [self._activity(a) for a in shown[:UPCOMING_SHOWN]]

    @Property("QVariantList", notify=changed)
    def activityCounts(self) -> list[str]:
        pending = sum(a.pending for a in self._activities)
        total = len(self._activities)
        return [f"Todas · {total}", f"Pendientes · {pending}", f"Hechas · {total - pending}"]

    @Property(int, notify=changed)
    def activityFilter(self) -> int:
        return self._filter

    @Slot(int)
    def filterActivities(self, index: int) -> None:
        self._filter = index
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def activities(self) -> list[dict]:
        return [self._activity(a) for a in self._activities
                if self._filter == 0 or a.pending == (self._filter == 1)]

    @Slot("QVariantMap", result=bool)
    def addActivity(self, v: dict) -> bool:
        def save():
            self.core.calendar.create_task(subject_id=self._open, kind=ACTIVITY_KINDS[int(v["kind"])],
                                           **activity_fields(v, self.today()))
        return self._try(save, "Añadida también al calendario")

    @Slot(str, bool)
    def finish(self, activity_id: str, done: bool) -> None:
        self._try(lambda: finish_activity(self.core, activity_id, done))

    @Slot(str, str, result=bool)
    def removeActivity(self, source: str, activity_id: str) -> bool:
        plan = self.core.planning
        remove = {"task": self.core.calendar.delete_task, "exam": plan.delete_exam,
                  "assignment": plan.delete_assignment, "lab": plan.delete_lab,
                  "project": plan.delete_project}[source]
        return self._say_failure(lambda: remove(activity_id), "Actividad eliminada")

    def _say_failure(self, fn, said: str) -> bool:
        """Para acciones sin formulario: el motivo sale como aviso."""
        if self._try(fn, said):
            return True
        self.said.emit(self._form_error)
        return False

    # -- temario ---------------------------------------------------------------------------
    @Slot(str, int)
    def rate(self, title: str, index: int) -> None:
        """Sin ``changed``: el selector ya enseña la elección y así no se pierde el foco."""
        try:
            self.core.plans.rate_topic(self._open, title, RATINGS[index], self.today())
            self._data["topics"] = [{**t, "rating": index} if t["title"] == title else t
                                    for t in self._data["topics"]]
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            self.said.emit(self.errorMessage)

    @Slot(str, str, str, result=bool)
    def saveTopic(self, topic_id: str, title: str, description: str) -> bool:
        def save():
            name = forms.text(title, "el título")
            found = self.core.academic.topics_of(self._open)
            if any(so.norm(t.title.strip()) == so.norm(name) and t.stable_id != topic_id for t in found):
                raise forms.FormError("Ya hay un tema con ese título")
            old = next((t for t in found if t.stable_id == topic_id), None)
            if old is None:
                last = max([int(t.index) for t in found if t.index.isdigit()], default=0)
                self.core.svc.create_topic(self._open, f"{last + 1:02d}", name, description.strip())
                return
            self.core.academic.add_topic(replace(old, title=name, description=description.strip()))
            for c in self.core.personal.concepts(self._open):  # la valoración va con el tema
                if so.norm(c.name.strip()) == so.norm(old.title.strip()):
                    self.core.personal.add_concept(replace(c, name=name))
        return self._try(save)

    @Slot(str, result=bool)
    def removeTopic(self, topic_id: str) -> bool:
        def remove():
            title = next(t["title"] for t in self._data["topics"] if t["id"] == topic_id)
            self.core.academic.delete_topic(topic_id)
            for c in self.core.personal.concepts(self._open):  # su valoración, si no se repasa aparte
                if so.norm(c.name.strip()) == so.norm(title.strip()) and c.next_review is None:
                    self.core.personal.delete_concept(c.stable_id)
        return self._say_failure(remove, "Tema eliminado")

    # -- notas -----------------------------------------------------------------------------
    def _read_grades(self) -> dict:
        g = so.grades(self.core, self._open, self._scheme)
        if g is None:
            return {}
        at = g["standing"]
        figure, note = so.needed_text(at)
        pending = [p["name"] for p in g["parts"] if p["progress"] < 1]
        warnings = []
        if g["weights"] != 100:
            warnings.append(f"Los pesos suman {so.num(g['weights'])} %; se reparten en proporción.")
        if g["below"]:
            warnings.append("Por debajo de la nota mínima: " + ", ".join(g["below"]) + ".")
        if g["minimums"]:
            warnings.append("Nota mínima: " + ", ".join(f"{n} {so.num(m)}" for n, m in g["minimums"]) + ".")
        return {
            "id": g["scheme"].stable_id, "name": g["scheme"].name,
            "schemes": [{"id": s.stable_id, "name": s.name, "on": s is g["scheme"],
                         "applied": s.stable_id == g["applied"]} for s in g["schemes"]],
            "final": so.num(g["final"]) if g["final"] is not None else "",
            "obtained": so.num(at.obtained), "evaluated": so.num(at.evaluated), "lost": so.num(at.lost),
            "pending": so.num(at.pending), "mean": so.num(at.mean), "started": at.evaluated > 0,
            "percent": so.num(at.evaluated * 10), "needed": figure, "neededNote": note,
            "left": ", ".join(pending), "warnings": warnings,
            "goals": so.goals(g["scheme"]) if at.pending else [], "guess": self._guessed(g),
            "obtainedShare": float(at.obtained / 10), "lostShare": float(at.lost / 10),
            "parts": [{"id": p["id"], "name": p["name"] + (f" ({len(p['members'])})" if p["block"] else ""),
                       "plain": p["name"], "weight": so.num(p["weight"]), "count": len(p["members"]),
                       "minimum": "" if p["block"] or p["members"][0].min_grade is None
                                  else so.num(p["members"][0].min_grade),
                       "progress": float(p["progress"]), "share": float(p["max"] / 10),
                       "mean": so.num(p["mean"]), "points": so.num(p["points"]), "max": so.num(p["max"]),
                       "block": p["block"],
                       "tests": [{"id": m.stable_id, "name": m.name,
                                  "score": "" if m.score is None else so.num(m.score)}
                                 for m in p["members"]]} for p in g["parts"]]}

    def _guessed(self, g: dict) -> dict:
        """«¿Y si saco…?»: las pruebas sin nota, lo supuesto en cada una y lo que saldría. No se guarda."""
        left = [m for p in g["parts"] for m in p["members"] if m.score is None]
        got = so.suppose(g["scheme"], self._guess) or {"text": "", "low": [], "good": False}
        return {"rows": [{"id": m.stable_id, "name": m.name, "mark": so.num(self._guess[m.stable_id]) if m.stable_id in self._guess else ""} for m in left],
                "error": self._guess_error, **got}

    @Slot(str, str)
    def suppose(self, component_id: str, text: str) -> None:
        """Una nota supuesta; vacía la quita."""
        self._guess_error = ""
        try:
            got = forms.number(text, "nota", 0, 10, optional=True)
        except ValueError as exc:
            self._guess_error = str(exc)
        else:
            self._guess.pop(component_id, None)
            if got is not None:
                self._guess[component_id] = Decimal(str(got))
        self.refresh()

    @Property("QVariantMap", notify=changed)
    def grades(self) -> dict:
        return self._data.get("grades", {})

    @Slot(str)
    def showScheme(self, scheme_id: str) -> None:
        self._scheme = scheme_id
        self.refresh()

    @Slot(str, str, result=bool)
    def setScore(self, component_id: str, text: str) -> bool:
        def save():
            got = forms.number(text, "nota", 0, 10, optional=True)
            self.core.evaluation.set_score(component_id, None if got is None else str(got))
        return self._try(save)

    @Slot(str, str, "QVariantList", result=bool)
    def saveParts(self, scheme_id: str, name: str, parts: list) -> bool:
        return self._try(lambda: self.core.evaluation.save_parts(
            self._open, [dict(p) for p in parts], scheme_id=scheme_id,
            name=forms.text(name, "el nombre de la evaluación")))

    @Slot(str, result=bool)
    def removeScheme(self, scheme_id: str) -> bool:
        self._scheme = ""
        return self._say_failure(lambda: self.core.evaluations.delete_scheme(scheme_id),
                                 "Evaluación eliminada")

    # -- profesores y recursos --------------------------------------------------------------
    @Slot("QVariantMap", result=bool)
    def saveStaff(self, v: dict) -> bool:
        def save():
            role = v["role"].strip() or "docente"
            url = forms.link(v["virtual"], optional=True)
            pid = v["id"]
            if not pid:
                name = forms.text(v["name"], "el nombre")
                pid = f"professor:{slugify(name)}"
                if any(p.stable_id == pid for p, _l in self.core.academic.staff_of(self._open)):
                    raise forms.FormError("Ya está en esta asignatura")
                if self.core.academic.get_professor(pid) is None:
                    self.core.svc.create_professor(name)
            order = next((link.order for p, link in self.core.academic.staff_of(self._open)
                          if p.stable_id == pid), len(self._data["staff"]))
            self.core.academic.attach_staff(SubjectStaff(
                self._open, pid, role, v["groups"].strip(), order, v["email"].strip(),
                v["office"].strip(), url))
        return self._try(save)

    @Slot(str, result=bool)
    def removeStaff(self, professor_id: str) -> bool:
        return self._say_failure(lambda: self.core.academic.detach_staff(self._open, professor_id),
                                 "Quitado de esta asignatura")

    @Slot(str, str, result=bool)
    def addLink(self, name: str, url: str) -> bool:
        return self._try(lambda: self.core.material.add_external_resource(
            self._open, forms.text(name, "el nombre"), forms.link(url), order=len(self._data["links"])))

    @Slot(str, result=bool)
    def removeLink(self, link_id: str) -> bool:
        return self._say_failure(lambda: self.core.course_material.delete_external(link_id),
                                 "Enlace eliminado")

    @Slot(str)
    def openLink(self, url: str) -> None:
        """En el navegador del sistema; la app no se conecta."""
        try:
            QDesktopServices.openUrl(QUrl(forms.link(url)))
        except forms.FormError as exc:
            self.said.emit(str(exc))

    @Slot("QVariantList")
    def assignTools(self, tools: list) -> None:
        state_store.set_subject_tools(self._open, [t for t in tools if t in labs_catalog.BY_ID])
        self.refresh()

    # -- semana ----------------------------------------------------------------------------
    def _read_week(self, today: date) -> list[dict]:
        return [{"name": so.WEEKDAYS[d["day"].weekday()][:3].capitalize(), "number": d["day"].day,
                 "full": f"{so.WEEKDAYS[d['day'].weekday()].capitalize()} {so.short_day(d['day'], today)}",
                 "today": d["day"] == today, "tag": day_tag(d["info"]), "holiday": d["info"].title,
                 "events": [{**e, "text": " · ".join(x for x in (e["title"], e["time"], e["room"]) if x)}
                            for e in d["events"]]}
                for d in so.week(self.core, self._open, self._monday)]

    @Property("QVariantList", notify=changed)
    def week(self) -> list[dict]:
        return self._data.get("week", [])

    @Property(str, notify=changed)
    def weekLabel(self) -> str:
        return so.week_label(self._monday)

    @Property(str, notify=changed)
    def weekNote(self) -> str:
        return so.week_distance(self._monday, self.today())

    @Slot(int)
    def moveWeek(self, weeks: int) -> None:
        """0 vuelve a la semana actual."""
        self._monday = self._monday + timedelta(weeks=weeks) if weeks else self._this_monday()
        self.refresh()

    # -- la asignatura ---------------------------------------------------------------------
    @Slot(str)
    def setState(self, state: str) -> None:
        self._say_failure(lambda: self.core.career.change_status(self._open, state),
                          f"Ahora está como «{so.STATES[state]}»")

    @Slot("QVariantMap", result=bool)
    def saveSubject(self, v: dict) -> bool:
        def save():
            final = forms.number(v["final"], "nota final", 0, 10, optional=True)
            self.core.svc.update_subject(replace(
                self.core.academic.get_subject(self._open), **self._values(v),
                description=v["description"].strip(),
                virtual_classroom=forms.link(v["virtual"], optional=True),
                final_grade=None if final is None else str(final)))
        if not self._try(save):
            return False
        self.nav.reloadSubject()
        return True

    @Slot(result=bool)
    def removeSubject(self) -> bool:
        """Solo si está vacía: nada de lo que el alumno haya apuntado se borra de rebote."""
        def remove():
            d = self._data
            if (d["topics"] or d["grades"] or d["links"] or d["notebook"] or self._activities
                    or d["info"]["docs"] or self.core.personal.concepts(self._open)
                    or self.core.personal.milestones(self._open)
                    or self.core.planning.series_of(self._open) or self.core.planning.refs_of(self._open)):
                raise forms.FormError("Tiene temas, notas, actividades u otros datos: elimínalos antes")
            self.core.svc.delete_subject(self._open)
        if not self._say_failure(remove, "Asignatura eliminada"):
            return False
        self.nav.setSubject("")
        self.nav.go("learn/subjects")
        return True
