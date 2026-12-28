# SPDX-License-Identifier: MIT
"""UI-2: puente de Inicio (``home`` en QML)."""

from __future__ import annotations

import threading
from datetime import datetime, timezone

from PySide6.QtCore import Property, QObject, Signal, Slot

from academic_core.application import home as H
from academic_core.application import labs_catalog as catalog
from academic_core.application import subject_overview as so

from . import routes, state_store
from .qml_calendar import CalendarBridge
from .qml_labs import _TOOL_OF, ICONS, SERIES_OF, SERIES_OTHER, engine_index, when
from .qml_subjects import DataBridge

RECENT_SHOWN = 4
#: tipo de trabajo → icono de la barra lateral; los laboratorios llevan el suyo
RAIL_ICON = {"subject": "subjects", "file": "library", "document": "library", "project": "projects", "result": "practice"}


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


class HomeBridge(DataBridge):
    changed = Signal()
    _latestReady = Signal(object)

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._icons = {**{r["key"]: r["icon"] for r in nav.rail}, **ICONS}
        self._data: dict = {}
        self._topics: dict = {}  # cifras del motor; se cuentan una vez, en otro hilo
        self._latest_work: list[H.Work] = []  # caché stale-while-revalidate de H.latest()
        self._latest_busy = False
        self._latestReady.connect(self._store_latest)
        self._month = CalendarBridge(nav.core, self)
        self._month.prepare("month")
        self._month.errorChanged.connect(self.changed)

    @staticmethod
    def now() -> datetime:
        return datetime.now().astimezone()

    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        if not self._topics:
            self.run(self._store_topics, engine_index)
        first = not self._data
        if first:
            self._latest_work = H.latest(self.core, self._labs(), self.today())
        try:
            self._data = self._read()
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
        self._month.refresh()
        self.changed.emit()
        if not first and not self._latest_busy:
            self._latest_busy = True
            labs, today = self._labs(), self.today()

            def _bg() -> None:
                try:
                    self._latestReady.emit(H.latest(self.core, labs, today))
                except RuntimeError:
                    return
                except Exception:  # noqa: BLE001
                    try:
                        self._latestReady.emit(None)
                    except RuntimeError:
                        return

            threading.Thread(target=_bg, daemon=True).start()

    def _store_topics(self, index: tuple[dict, dict]) -> None:
        self._topics = index[0]
        self.changed.emit()

    def _store_latest(self, work) -> None:
        self._latest_busy = False
        if work is None:
            return
        self._latest_work = work
        if not self._data:
            return
        going = H.resumable(work)
        self._data = {
            **self._data,
            "going": [self._work(w) for w in going],
            "recent": [self._work(w) for w in [w for w in work if w not in going][:RECENT_SHOWN]],
        }
        self.changed.emit()

    # -- lectura -----------------------------------------------------------------------------
    def _read(self) -> dict:
        core, today = self.core, self.today()
        todo = H.pending(core, today)
        subjects = {s.stable_id: s for s in core.academic.all_subjects()}
        work = self._latest_work
        going = H.resumable(work)
        ahead = []
        for row in H.upcoming(core, todo, today):
            text, tone = H.day_label(row, today)
            subject = subjects.get(row.subject_id)
            ahead.append({
                "day": text, "tone": tone, "title": row.title, "kind": row.kind, "exam": row.exam,
                "iso": max(row.day, today).isoformat() if row.kind != "activity" else row.day.isoformat(),
                "note": row.note + (f" hasta el {so.short_day(row.last, today)}" if row.last > row.day else ""),
                "series": (SERIES_OF.get(subject.code, SERIES_OTHER) if subject else -1)})
        return {"name": H.name(core), "summary": H.summary(todo, today), "pending": len(todo), "upcoming": ahead,
                "going": [self._work(w) for w in going],
                "recent": [self._work(w) for w in [w for w in work if w not in going][:RECENT_SHOWN]],
                "subjects": len(subjects), "errors": H.errors_due(core, today), "tools": self._tools()}

    def _labs(self) -> list[H.Work]:
        """Laboratorios abiertos: los apunta la interfaz, no la base de datos."""
        out, mine = [], routes.rail_entry("labs")[2][1:]
        for item in state_store.recent_routes():
            if item["route"] in mine and (at := H._at(item["at"])):
                tool = catalog.BY_ID.get(_TOOL_OF.get(item["route"], ""))
                out.append(H.Work(item["route"], "lab", tool.name if tool else routes.rail_route(item["route"]).label,
                                  "Laboratorios", state_store.work_of(item["route"]) or (tool.group if tool else ""), at))
        return out

    def _work(self, w: H.Work) -> dict:
        tool = catalog.BY_ID.get(_TOOL_OF.get(w.key, "")) if w.kind == "lab" else None
        ago = when(w.at.isoformat(), datetime.now(timezone.utc))
        detail = " · ".join(dict.fromkeys(x for x in (w.where, w.detail) if x))
        return {"key": w.key, "kind": w.kind, "title": w.title, "detail": detail, "ago": ago,
                "icon": self._icons[tool.icon if tool else "labs" if w.kind == "lab" else RAIL_ICON[w.kind]]}

    def _tools(self) -> list[tuple]:
        core = self.core
        return [("circuit", "Circuitos", _count(len(core.engineering.repo.list_projects()), "proyecto", "proyectos"),
                 "engineering/circuits"),
                ("chart", "Análisis", "OP · AC · TRAN", "engineering/analysis"),
                ("sigma", "Matemáticas", "math", "learn/math"),
                ("practice", "Ejercicios", _count(len(core.exercises.library_keys()), "disponible", "disponibles"),
                 "practice/exercises"),
                ("chip", "Lógica digital", _count(len(core.digital.demos()), "ejemplo", "ejemplos"),
                 "engineering/digital-logic"),
                ("wave", "Señales", "Fourier · DFT · muestreo", "engineering/signals"),
                ("atom", "Física", "physics", "learn/physics"),
                ("orbit", "Aeroespacial", "Órbitas y enlaces", "engineering/aerospace")]

    # -- propiedades -------------------------------------------------------------------------
    @Property(QObject, constant=True)
    def month(self) -> CalendarBridge:
        return self._month

    @Property(str, notify=changed)
    def greeting(self) -> str:
        return H.greeting(self.now().hour, self.name)

    @Property(str, notify=changed)
    def name(self) -> str:
        return self._data.get("name", "")

    @Property(str, notify=changed)
    def summary(self) -> str:
        return self._data.get("summary", "")

    @Property(int, notify=changed)
    def pending(self) -> int:
        return self._data.get("pending", 0)

    @Property(int, notify=changed)
    def errors(self) -> int:
        """Errores del cuaderno que toca repasar hoy."""
        return self._data.get("errors", 0)

    @Property(bool, notify=changed)
    def empty(self) -> bool:
        return not self._data.get("subjects", 0)

    @Property("QVariantList", notify=changed)
    def upcoming(self) -> list[dict]:
        return self._data.get("upcoming", [])

    @Property("QVariantList", notify=changed)
    def going(self) -> list[dict]:
        return self._data.get("going", [])

    @Property("QVariantList", notify=changed)
    def recent(self) -> list[dict]:
        return self._data.get("recent", [])

    @Property("QVariantList", notify=changed)
    def tools(self) -> list[dict]:
        word = {"math": "temas", "physics": "dominios"}
        return [{"icon": self._icons[icon], "name": name, "route": route,
                 "note": note if note not in word else f"{self._topics[note]['topics']} {word[note]}"
                         if note in self._topics else ""}
                for icon, name, note, route in self._data.get("tools", [])]

    @Property("QVariantMap", notify=changed)
    def course(self) -> dict:
        """El curso y si sus días A/B están puestos."""
        if self.core is None:
            return {}
        marked = bool(self.core.school_calendar.day_types())
        year = self.nav.course.rpartition(" · ")[2]
        return {"ok": marked, "text": f"Curso {year} · " * bool(year) + ("días A/B" if marked else "sin días A/B")}

    @Property("QVariantList", notify=changed)
    def legend(self) -> list[dict]:
        """Las asignaturas con algo en el mes que se ve."""
        found = {i["subjectName"]: i["series"] for d in self._month.days if d["month"]
                 for i in d["allday"] + d["timed"] if i.get("subjectName") and i["source"] != "class"}
        return [{"name": n, "series": s} for n, s in sorted(found.items())]

    @Slot(int)
    def moveMonth(self, steps: int) -> None:
        self._month.move(steps)
        self.changed.emit()

    @Slot(str)
    def setName(self, text: str) -> None:
        self._try(lambda: H.set_name(self.core, text))
