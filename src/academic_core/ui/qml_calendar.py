# SPDX-License-Identifier: MIT
"""UI-3: puente del calendario (``agenda`` en QML)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from academic_core.application import calendar_view as cv
from academic_core.application import forms
from academic_core.application import subject_overview as so
from academic_core.application.school_calendar import as_series
from academic_core.domain.schedule import Series

from .save_file import save
from .qml_labs import SERIES_OF, SERIES_OTHER
from .qml_subjects import ACTIVITY_KINDS, DataBridge, activity_fields, day_tag, finish_activity

PERIOD_NAMES = {"no_lectivo": "No lectivo", "examenes": "Exámenes", "festivo": "Festivo local",
                "horario": "Cambio de horario"}
REGION_NAMES = {"es": "Festivos nacionales", "ct": "Festivos de Cataluña"}
DAY_KINDS = ("", "A", "B")


def full(day: date | None) -> str:
    return day.strftime("%d/%m/%Y") if day else ""


class CalendarBridge(DataBridge):
    changed = Signal()
    icsChanged = Signal()

    def __init__(self, core=None, parent: QObject | None = None) -> None:
        super().__init__(core, parent)
        self._view, self._day, self._mini = "week", self.today(), self.today().replace(day=1)
        self._brush = -1  # tipo de día que se está pintando en el mes; -1: ninguno
        self._setup = -1  # pestaña de «Configurar» que hay que abrir al entrar
        self._data: dict = {}
        self._ics: list = []
        self._ics_on: list[bool] = []

    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        try:
            self._data = self._read()
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
        self.changed.emit()

    @Slot(str, str, str, result=bool)
    def cancelSession(self, ref: str, day_iso: str, reason: str = "") -> bool:  # noqa: N802
        if self.core is None:
            return False
        try:
            self.core.school_calendar.cancel_session(ref, date.fromisoformat(day_iso), reason)
        except Exception as exc:  # noqa: BLE001
            self._show(exc)
            return False
        self.refresh()
        return True

    @Slot(str, str, str, str, str, str, result=bool)
    def moveSession(self, ref: str, old_day_iso: str, new_day_iso: str, start: str = "", end: str = "", room: str = "") -> bool:  # noqa: N802
        if self.core is None:
            return False
        try:
            self.core.school_calendar.move_session(
                ref, date.fromisoformat(old_day_iso), date.fromisoformat(new_day_iso), start, end, room
            )
        except Exception as exc:  # noqa: BLE001
            self._show(exc)
            return False
        self.refresh()
        return True

    @Slot(str, str, result=bool)
    def restoreSession(self, ref: str, day_iso: str) -> bool:  # noqa: N802
        if self.core is None:
            return False
        ok = self.core.school_calendar.restore_session(ref, date.fromisoformat(day_iso))
        if ok:
            self.refresh()
        return ok

    @Slot()
    def chooseSchoolPdf(self) -> None:  # noqa: N802
        path, _filter = QFileDialog.getOpenFileName(None, "Calendario escolar (PDF)", "", "PDF (*.pdf)")
        if path:
            n = self.importSchoolPdf(path)
            if n:
                self.said.emit(f"Importados {n} periodos del calendario escolar")
            else:
                self.said.emit("No se detectaron fechas escolares en el PDF")

    @Slot(str, result=int)
    def importSchoolPdf(self, path: str) -> int:  # noqa: N802
        if self.core is None:
            return 0
        try:
            added = self.core.school_calendar.import_pdf(Path(path).read_bytes())
        except Exception as exc:  # noqa: BLE001
            self._show(exc)
            return 0
        self.refresh()
        return len(added)

    # -- lectura -----------------------------------------------------------------------------
    def _read(self) -> dict:
        core, today = self.core, self.today()
        first, last = cv.window(self._view, self._day)
        self._subjects = {s.stable_id: s for s in core.academic.all_subjects()}
        found = cv.items(core, first, last)
        days = []
        for info in core.school_calendar.days(first, last):
            here = [i for i in found if i.day == info.day]
            timed = [i for i in here if i.start]
            cv.lay_out(timed)
            allday = [self._item(i) for i in here if not i.start]
            if text := cv.cancelled_text(info, here):
                allday.insert(0, {"id": "", "text": text, "title": info.title, "tone": day_tag(info)["tone"]})
            days.append({
                "iso": info.day.isoformat(), "name": so.WEEKDAYS[info.day.weekday()][:3].capitalize(),
                "full": f"{so.WEEKDAYS[info.day.weekday()].capitalize()} {so.short_day(info.day, today)}",
                "number": info.day.day, "today": info.day == today, "weekend": info.day.weekday() > 4,
                "month": info.day.month == self._day.month, "tag": day_tag(info), "kind": info.kind,
                "holiday": info.title, "allday": allday,
                "follows": (f"horario del {so.WEEKDAYS[info.follows - 1]}" if info.follows else ""),
                "timed": [self._item(i) for i in sorted(timed, key=lambda i: (i.start, i.end))]})
        start, end = cv.hours(found)
        return {"days": days, "clashes": cv.clashes(found), "hours": [start, end],
                "gap": cv.gap(core, first, last) or {}, "terms": self._read_terms(today),
                "periods": self._read_periods(), "classes": self._read_classes(),
                "sources": self._read_sources(today)}

    def _item(self, i: cv.Item) -> dict:
        subject = self._subjects.get(i.subject_id)
        name = subject.name if subject else ""
        time = f"{i.start}–{i.end}" if i.start else f"hasta las {i.end}" if i.end else ""
        is_class = i.source == "class"
        title = (name or i.title) if is_class else i.title
        return {
            "id": i.id, "source": i.source, "project": i.project_id, "title": title, "subject": i.subject_id, "subjectName": name,
            "label": i.label, "family": i.family, "time": time, "room": i.room, "tag": i.day_type,
            "date": full(i.day), "dayIso": i.day.isoformat(), "start": i.start, "end": i.end, "state": i.state, "clash": i.clash,
            "rawTitle": i.title,
            "text": title + (f" · {i.end}" if i.end and not i.start else ""), "tone": "",
            "note": " · ".join(x for x in ((i.label, i.room) if is_class else (time, i.room)) if x),
            "series": SERIES_OF.get(subject.code, SERIES_OTHER) if subject else SERIES_OTHER,
            "from": _minutes(i.start), "to": _minutes(i.end), "x": i.x, "width": i.width}

    def _read_terms(self, today: date) -> list[dict]:
        return [{"id": c["term"].stable_id, "name": c["term"].label, "start": full(c["term"].start),
                 "end": full(c["term"].end), "note": c["note"], "pending": not c["classes"], "over": c["over"],
                 "a": c["a"], "b": c["b"],
                 "dates": f"{full(c['term'].start)} – {full(c['term'].end)}" if c["term"].start and c["term"].end
                          else "Sin fechas"} for c in cv.term_cards(self.core, today)]

    def _read_periods(self) -> list[dict]:
        return [{"id": p.id, "kind": p.kind, "title": p.title,
                 "dates": full(p.first) if p.first == p.last else f"{full(p.first)} – {full(p.last)}",
                 "note": PERIOD_NAMES[p.kind] + (f": el del {so.WEEKDAYS[p.follows - 1]}" if p.follows else "")}
                for p in self.core.school_calendar.periods()]

    def _read_classes(self) -> list[dict]:
        out = []
        for r in self.core.series.all():
            s = as_series(r)
            subject = self._subjects.get(s.subject_id)
            out.append({
                "id": r["stable_id"] or str(r["id"]), "subject": s.subject_id,
                "name": subject.name if subject else "—", "kind": s.kind, "kindName": so.session_name(s.kind),
                "weekday": s.weekday, "start": s.start, "end": s.end, "room": s.room,
                "first": full(s.first_day), "last": full(s.last_day), "weeks": s.interval_weeks,
                "dayType": s.day_type,
                "when": f"{so.WEEKDAYS[s.weekday - 1].capitalize()} {s.start}–{s.end}",
                "note": " · ".join(x for x in (
                    so.session_name(s.kind), s.room, "cada 2 semanas" if s.interval_weeks == 2 else "",
                    f"solo días {s.day_type}" if s.day_type else "") if x)})
        return out

    def _read_sources(self, today: date) -> list[dict]:
        core, school = self.core, self.core.school_calendar
        marked, periods = len(school.day_types()), school.periods()
        out = [{"ok": bool(marked), "name": "Días A/B",
                "note": f"{marked} días marcados" if marked else "sin marcar"}]
        for c in cv.term_cards(core, today):
            out.append({"ok": bool(c["classes"]), "name": f"Horario de {c['term'].label}", "note": c["note"]})
        when, _bar, n = (core.personal.setting(cv.SETTING_LAST_ICS) or "").partition("|")
        out.append({"ok": bool(when), "name": "Atenea (.ics)",
                    "note": f"{n} añadidas · {so.short_day(date.fromisoformat(when), today)}" if when else "sin importar"})
        regions = school.regions()
        out += [{"ok": key in regions, "name": name, "note": "incluidos" if key in regions else "desactivados"}
                for key, name in REGION_NAMES.items()]
        local = sum(p.kind == "festivo" for p in periods)
        out.append({"ok": bool(local), "name": "Festivos locales", "note": f"{local} añadidos" if local else "sin añadir"})
        return out

    # -- propiedades -------------------------------------------------------------------------
    @Property(str, notify=changed)
    def view(self) -> str:
        return self._view

    @Property(str, notify=changed)
    def title(self) -> str:
        return cv.title(self._view, self._day)

    @Property(bool, notify=changed)
    def atToday(self) -> bool:
        today = self.today()
        if self._view == "month":
            return (self._day.year, self._day.month) == (today.year, today.month)
        first, last = cv.window(self._view, self._day)
        return first <= today <= last

    @Property("QVariantList", notify=changed)
    def days(self) -> list[dict]:
        return self._data.get("days", [])

    @Property("QVariantList", notify=changed)
    def hours(self) -> list[int]:
        return self._data.get("hours", [cv.FIRST_HOUR, cv.LAST_HOUR])

    @Property(int, notify=changed)
    def clashes(self) -> int:
        return self._data.get("clashes", 0)

    @Property("QVariantMap", notify=changed)
    def gap(self) -> dict:
        return self._data.get("gap", {})

    @Property("QVariantList", notify=changed)
    def terms(self) -> list[dict]:
        return self._data.get("terms", [])

    @Property("QVariantList", notify=changed)
    def periods(self) -> list[dict]:
        return self._data.get("periods", [])

    @Property("QVariantList", notify=changed)
    def classes(self) -> list[dict]:
        return self._data.get("classes", [])

    @Property("QVariantList", notify=changed)
    def sources(self) -> list[dict]:
        return self._data.get("sources", [])

    @Property("QVariantList", notify=changed)
    def regions(self) -> list[dict]:
        if self.core is None:
            return []
        on = self.core.school_calendar.regions()
        return [{"id": key, "name": name, "on": key in on} for key, name in REGION_NAMES.items()]

    @Property("QVariantList", notify=changed)
    def subjects(self) -> list[dict]:
        """Para los formularios: las que se cursan; si no hay ninguna, todas."""
        found = list(self._subjects.values()) if self._data else []
        taking = [s for s in found if s.state == "cursando"] or found
        return [{"id": s.stable_id, "name": s.name, "term": s.term_id}
                for s in sorted(taking, key=lambda s: so.norm(s.name))]

    @Property("QVariantList", constant=True)
    def sessionKinds(self) -> list[dict]:
        return [{"id": k, "name": n} for k, n in so.SESSION_KINDS.items()]

    @Property("QVariantList", constant=True)
    def periodKinds(self) -> list[dict]:
        return [{"id": k, "name": n} for k, n in PERIOD_NAMES.items()]

    # -- moverse -----------------------------------------------------------------------------
    @Slot(str)
    def setView(self, view: str) -> None:
        if view in cv.VIEWS:
            self._view = view
            self._brush = self._brush if view == "month" else -1
            self.refresh()

    @Slot(int)
    def move(self, steps: int) -> None:
        """0 vuelve a hoy."""
        self._go(cv.move(self._view, self._day, steps) if steps else self.today())

    @Slot(str)
    def openDay(self, iso: str) -> None:
        self._go(date.fromisoformat(iso))

    @Slot(str)
    def showDay(self, iso: str) -> None:
        """Solo ese día, venga de la vista que venga."""
        self._view = "day"
        self._go(date.fromisoformat(iso))

    def _go(self, day: date) -> None:
        self._day, self._mini = day, day.replace(day=1)
        self.refresh()

    @Slot(str, str)
    @Slot(str, str, int)
    def prepare(self, view: str, iso: str = "", setup: int = -1) -> None:
        """Lo que se verá al abrir la pantalla, que es quien lee los datos. Sin día: hoy."""
        self._view, self._setup, self._brush = view, setup, -1
        self._day = date.fromisoformat(iso) if iso else self.today()
        self._mini = self._day.replace(day=1)

    @Slot(result=int)
    def takeSetup(self) -> int:
        tab, self._setup = self._setup, -1
        return tab

    # -- mes pequeño -------------------------------------------------------------------------
    @Property(str, notify=changed)
    def miniTitle(self) -> str:
        return cv.title("month", self._mini)

    @Property("QVariantList", notify=changed)
    def miniDays(self) -> list[dict]:
        if self.core is None:
            return []
        shown = cv.window(self._view, self._day)
        return [{"iso": i.day.isoformat(), "number": i.day.day, "month": i.day.month == self._mini.month,
                 "today": i.day == self.today(), "shown": shown[0] <= i.day <= shown[1],
                 "tone": day_tag(i)["tone"], "tag": day_tag(i)["text"], "holiday": i.kind == "festivo", "title": i.title}
                for i in self.core.school_calendar.days(*cv.window("month", self._mini))]

    @Slot(int)
    def moveMini(self, months: int) -> None:
        self._mini = cv.move("month", self._mini, months)
        self.changed.emit()

    # -- días A/B ----------------------------------------------------------------------------
    @Property(int, notify=changed)
    def brush(self) -> int:
        return self._brush

    @Slot(int)
    def setBrush(self, index: int) -> None:
        self._brush = index
        if index >= 0 and self._view != "month":
            self.setView("month")
        self.changed.emit()

    @Slot(str)
    def pressDay(self, iso: str) -> None:
        """En el mes: marca el día si hay un tipo elegido; si no, lo abre."""
        if self._brush < 0:
            self._view = "day"
            self.openDay(iso)
            return
        self._try(lambda: self.core.school_calendar.set_day_type(date.fromisoformat(iso), DAY_KINDS[self._brush]))

    # -- periodos, festivos y cuatrimestres ----------------------------------------------------
    @Slot("QVariantMap", result=bool)
    def addPeriod(self, v: dict) -> bool:
        def save():
            first = forms.day(v["first"], self.today())
            last = forms.day(v["last"], self.today()) if v["last"].strip() else first
            follows = int(v["follows"]) if v["kind"] == "horario" else 0
            self.core.school_calendar.add_period(v["kind"], v["title"].strip() or PERIOD_NAMES[v["kind"]],
                                                 first, last, follows)
        return self._try(save)

    @Slot(int)
    def removePeriod(self, period_id: int) -> None:
        self._try(lambda: self.core.school_calendar.delete_period(period_id))

    @Slot(str, bool)
    def setRegion(self, region: str, on: bool) -> None:
        self._try(lambda: self.core.school_calendar.set_region(region, on))

    @Slot(str, str, str, result=bool)
    def setTermDates(self, term_id: str, start: str, end: str) -> bool:
        def save():
            term = next(t for t in self.core.academic.all_terms() if t.stable_id == term_id)
            first, last = forms.day(start, self.today()), forms.day(end, self.today())
            if last < first:
                raise forms.FormError("La fecha final es anterior a la inicial")
            self.core.academic.add_term(replace(term, start=first, end=last))
        return self._try(save, "Fechas guardadas")

    # -- clases ------------------------------------------------------------------------------
    @Slot(str, result="QVariantMap")
    def termOf(self, subject_id: str) -> dict:
        """Fechas propuestas para una clase nueva: las del periodo de la asignatura."""
        subject = self._subjects.get(subject_id)
        term = next((t for t in self.core.academic.all_terms() if subject and t.stable_id == subject.term_id), None)
        return {"first": full(term.start) if term else "", "last": full(term.end) if term else ""}

    @Slot("QVariantMap", result=bool)
    def saveClass(self, v: dict) -> bool:
        def save():
            if not v["subject"]:
                raise forms.FormError("Falta la asignatura")
            start, end = forms.hour(v["start"], "Empieza"), forms.hour(v["end"], "Acaba")
            if not start or not end or end <= start:
                raise forms.FormError("Pon la hora de inicio y una de fin posterior")
            first, last = forms.day(v["first"], self.today()), forms.day(v["last"], self.today())
            if last < first:
                raise forms.FormError("La fecha final es anterior a la inicial")
            series = Series(v["subject"], v["kind"], int(v["weekday"]), start, end, first, last,
                            int(v["weeks"]), v["room"].strip(), DAY_KINDS[int(v["dayType"])])
            if v["id"]:
                self.core.calendar.update_series(v["id"], series)
            else:
                self.core.calendar.add_series(series.subject_id, series.kind, series.weekday, start, end, first,
                                              last, series.interval_weeks, series.room, day_type=series.day_type)
        return self._try(save)

    @Slot(str)
    def removeClass(self, class_id: str) -> None:
        self._try(lambda: self.core.calendar.delete_series(class_id), "Clase eliminada")

    # -- actividades ---------------------------------------------------------------------------
    @Slot("QVariantMap", result=bool)
    def saveActivity(self, v: dict) -> bool:
        def save():
            fields = activity_fields(v, self.today())
            if v["id"]:
                self.core.calendar.update_task(v["id"], **fields)
            else:
                self.core.calendar.create_task(subject_id=v["subject"], kind=ACTIVITY_KINDS[int(v["kind"])], **fields)
        return self._try(save)

    @Slot(str, bool)
    def finish(self, task_id: str, done: bool) -> None:
        self._try(lambda: finish_activity(self.core, task_id, done))

    @Slot(str)
    def removeActivity(self, task_id: str) -> None:
        if not self._try(lambda: self.core.calendar.delete_task(task_id), "Actividad eliminada"):
            self.said.emit(self._form_error)

    # -- .ics --------------------------------------------------------------------------------
    @Slot()
    def chooseIcs(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Calendario de Atenea", "", "Calendario (*.ics)")
        if path:
            self.loadIcs(path)

    @Slot(str, result=bool)
    def loadIcs(self, path: str) -> bool:
        def read():
            file = Path(path)
            if file.stat().st_size > 2 * 1024 * 1024:
                raise forms.FormError("El fichero pasa de 2 MB")
            self._ics = self.core.calendar.ics_preview(file.read_bytes())
            self._ics_on = [not (p.duplicate or p.needs_review) for p in self._ics]
            if not self._ics:
                raise forms.FormError("El fichero no tiene ningún evento")
        ok = self._try(read)
        self.icsChanged.emit()
        return ok

    @Property("QVariantList", notify=icsChanged)
    def ics(self) -> list[dict]:
        return [{"title": p.title, "day": full(p.day), "on": on, "kind": so.TASK_LABELS[p.kind],
                 "subject": self._subjects[p.subject_id].name if p.subject_id in self._subjects else "",
                 "course": p.course, "state": "Ya está" if p.duplicate else "Revisar" if p.needs_review else "Seguro",
                 "tone": "mute" if p.duplicate else "warn" if p.needs_review else "ok"}
                for p, on in zip(self._ics, self._ics_on)]

    @Property(int, notify=icsChanged)
    def icsChosen(self) -> int:
        return sum(self._ics_on)

    @Slot(int)
    def toggleIcs(self, index: int) -> None:
        self._ics_on[index] = not self._ics_on[index]
        self.icsChanged.emit()

    @Slot(result=bool)
    def applyIcs(self) -> bool:
        def save():
            done = self.core.calendar.ics_apply([p for p, on in zip(self._ics, self._ics_on) if on])
            self.core.personal.set_setting(cv.SETTING_LAST_ICS, f"{self.today().isoformat()}|{done['created']}")
            self._ics, self._ics_on = [], []
            self.said.emit(f"{done['created']} añadidas al calendario")
        ok = self._try(save)
        self.icsChanged.emit()
        return ok

    @Slot()
    def exportIcs(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(None, "Exportar el calendario", "calendario.ics", "Calendario (*.ics)")
        if path:
            self._try(lambda: save(path, self.core.calendar.export_ics().encode()),
                      "Calendario exportado")


def _minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:5]) if hhmm else 0
