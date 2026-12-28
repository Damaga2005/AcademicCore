# SPDX-License-Identifier: MIT
"""UI-14: puente de Proyectos (``board`` en QML): la portada y el proyecto abierto en ``nav``.

Los datos son los de ``application/projects.py``; aquí solo se ponen en textos y tonos.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import Property, QBuffer, QByteArray, QIODevice, QObject, QSize, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QImage, QImageReader, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtWidgets import QFileDialog

from academic_core.application import projects as pj
from academic_core.application import subject_overview as so
from academic_core.application.search import norm
from academic_core.domain import projects as P

from .qml_subjects import DataBridge

TONES = {"planned": "mute", "active": "accent", "submitted": "warn", "graded": "ok", "cancelled": "mute",
         "archived": "mute"}
FILTERS = ("", "active", "planned", "graded")
FILE_KINDS = {"img": ("Imagen", "accent"), "code": ("Código", "warn"), "data": ("Datos", "ok"), "pdf": ("PDF", "bad"),
              "other": ("Otro", "mute")}
ITEM_TONES = {"cuaderno": "accent", "ejercicio": "warn", "informe": "ok", "banco_medida": "mute"}
TASK_STATES = {"todo": "Por hacer", "doing": "En curso", "done": "Hecho"}
TAB_NAMES = {"tasks": "Tareas", "check": "Checklist", "files": "Archivos", "circuits": "Circuitos",
             "items": "Adjuntos"}
LAB_NAMES = {"circuits": "Circuitos", "digital": "Lógica digital"}
ICONS = ("📐", "🔌", "📡", "🧪", "🛰️", "🎛️", "💡", "🔊", "🧮", "⚙️", "")
OPEN_SHOWN = 4


def size_text(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    value, unit = (n / 1024, "KB") if n < 1024 ** 2 else (n / 1024 ** 2, "MB")
    return f"{so.num(Decimal(str(value)), 1)} {unit}"


def kind_name(kind: str) -> str:
    return pj.ITEM_KINDS.get(kind) or pj.OTHER_KINDS.get(kind) or kind


def count(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def _items_text(kind: str, n: int) -> str:
    """«2 bancos de medida»: el plural va en la primera palabra; el del ejercicio, también en la segunda."""
    name = kind_name(kind).lower()
    if n == 1:
        return f"1 {name}"
    first, _space, rest = name.partition(" ")
    if first.endswith("n"):  # expresión
        first = first[:-2] + "one"
    return f"{n} {first}s {'corregidos' if rest == 'corregido' else rest}".strip()


def _number(text: str | None) -> str:
    return so.num(Decimal(text)) if text else ""


class ProjectsBridge(DataBridge):
    changed = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._filter = 0
        self._cards: list[pj.Card] = []
        self._subjects: dict = {}
        self._open = ""
        self._data: dict = {}
        self._circuits: list[pj.Circuit] | None = None  # None: hay que volver a leer los laboratorios
        self._items: list[pj.Item] = []
        self._pairs: dict[int, tuple[int, int]] = {}  # circuito → versiones que se comparan
        self._diffs: dict[tuple, str] = {}
        self._kind = self._tag = self._query = self._item_kind = ""
        self.rev = 0  # va en la dirección de las imágenes: si cambia, se vuelven a pintar
        nav.changed.connect(self._sync)
        self._sync()

    @property
    def service(self) -> pj.ProjectService:
        return self.core.projects

    @Slot()
    def _sync(self) -> None:
        if self.nav.projectId != self._open:
            self._open = self.nav.projectId
            self._kind = self._tag = self._query = self._item_kind = ""
            self._pairs = {}
            self.load()

    @Slot()
    def load(self) -> None:
        """Al entrar: lee también los laboratorios, que pueden haber cambiado desde fuera."""
        self._circuits = None
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        self._data = {}
        if self.core is not None:
            try:
                self._subjects = {s.stable_id: s for s in self.core.academic.all_subjects()}
                self._cards = self.service.cards()
                self._read()
            except Exception as exc:  # frontera con la interfaz
                self._show(exc)
        self.changed.emit()

    @Slot(str, str, str, str, result=bool)
    def saveFromLab(self, project_id: str, lab: str, title: str, content: str) -> bool:  # noqa: N802
        """Guarda un resultado de un laboratorio dentro de un proyecto y refresca la vista."""
        if self.core is None:
            return False
        ok = self._do(lambda: self.service.save_from_lab(project_id, lab, title, content), "Guardado en el proyecto")
        if ok:
            self.refresh()
        return ok

    def _do(self, fn, said: str = "", labs: bool = False) -> bool:
        """Sin formulario delante: si falla, el motivo sale como aviso."""
        if labs:
            self._circuits = None
        if self._try(fn, said):
            return True
        self.said.emit(self._form_error)
        return False

    # -- portada -----------------------------------------------------------------------------
    def _subject_name(self, subject_id: str) -> str:
        subject = self._subjects.get(subject_id)
        return subject.name if subject else "—"

    def _due(self, card: pj.Card) -> str:
        if card.due is None:
            return ""
        day = card.due.date()
        return f"{so.WEEKDAYS[day.weekday()][:3]} {so.short_day(day, self.today())}"

    def _card(self, c: pj.Card) -> dict:
        p, total = c.project, len(c.project.milestones)
        parts = [count(c.circuits, "circuito")] if c.circuits else []
        parts += [_items_text(kind, n) for kind, n in sorted(c.items.items(), key=lambda x: kind_name(x[0]))]
        return {"id": p.stable_id, "title": p.title, "icon": c.details.icon, "color": c.details.color,
                "state": p.status, "stateLabel": pj.STATES[p.status], "tone": TONES[p.status],
                "subject": self._subject_name(p.subject_id), "description": p.description,
                "side": f"nota {_number(p.score)}" if p.score else self._due(c) or "sin fecha",
                "milestones": f"{c.done}/{count(total, 'hito')}" if total else "sin hitos",
                "progress": c.done / total if total else 0, "contents": parts}

    @Property("QVariantList", notify=changed)
    def cards(self) -> list[dict]:
        state = FILTERS[self._filter]
        return [self._card(c) for c in self._cards if state in ("", c.project.status)]

    @Property(int, notify=changed)
    def total(self) -> int:
        return len(self._cards)

    @Property(int, notify=changed)
    def filter(self) -> int:
        return self._filter

    @Slot(int)
    def setFilter(self, index: int) -> None:
        self._filter = index
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def figures(self) -> list[dict]:
        def of(state: str) -> list[pj.Card]:
            return [c for c in self._cards if c.project.status == state]
        circuits, items = sum(c.circuits for c in self._cards), sum(sum(c.items.values()) for c in self._cards)
        return [{"label": "En curso", "value": str(len(of("active"))),
                 "note": " · ".join(filter(None, map(self._due, of("active"))))},
                {"label": "Planificados", "value": str(len(of("planned"))), "note": ""},
                {"label": "Calificados", "value": str(len(of("graded"))),
                 "note": " · ".join(_number(c.project.score) for c in of("graded") if c.project.score)},
                {"label": "Contenido", "value": f"{circuits} circ.", "note": count(items, "adjunto")}]

    @Property("QVariantList", notify=changed)
    def subjects(self) -> list[dict]:
        """Las que se cursan; si no hay ninguna marcada, todas."""
        every = sorted(self._subjects.values(), key=lambda s: norm(s.name))
        current = [s for s in every if s.state == "cursando"] or every
        mine = self._data.get("subject")
        return [{"id": s.stable_id, "name": s.name} for s in every if s in current or s.stable_id == mine]

    @Property("QVariantList", constant=True)
    def states(self) -> list[dict]:
        return [{"id": key, "name": name} for key, name in pj.STATES.items()]

    @Slot(str, str, str, result=bool)
    def create(self, title: str, subject: str, state: str) -> bool:
        made = []
        if not self._try(lambda: made.append(self.service.create(title, subject, state).stable_id), "Proyecto creado"):
            return False
        return self.nav.openProject(made[0])

    # -- el proyecto abierto -------------------------------------------------------------------
    def _read(self) -> None:
        card = next((c for c in self._cards if c.project.stable_id == self._open), None)
        if card is None:
            return
        s, p, d, today = self.service, card.project, card.details, self.today()
        if self._circuits is None:
            self._circuits, self._items = s.circuits(self._open), s.items(self._open)
            self.rev += 1
        tasks, files = s.tasks(self._open), s.files(self._open)
        pending = pj.priority_order([t for t in tasks if t.state != "done"])
        checked = sum(c.done for c in d.checklist)
        counts = {"tasks": str(len(pending)), "check": f"{checked}/{len(d.checklist)}", "files": str(len(files)),
                  "circuits": str(len(self._circuits)), "items": str(len(self._items))}
        due, line = self._due(card), [f"peso {_number(p.weight)} %"] if p.weight else []
        if p.score:
            line.append(f"nota {_number(p.score)}")
        line.append("entregado" if p.status in ("submitted", "graded") else f"entrega {due}" if due else "sin fecha de entrega")
        if d.members:
            line.append(", ".join(d.members))
        self._data = {
            "subject": p.subject_id, "tasks": tasks, "files": files, "details": d,
            "info": {
                **self._card(card), "subjectId": p.subject_id, "short": d.short, "notes": p.notes,
                "due": card.due.strftime("%d/%m/%Y") if card.due else "", "weight": _number(p.weight),
                "score": _number(p.score), "cover": self._picture(d.cover) if d.cover else "", "coverId": d.cover,
                "members": list(d.members), "line": " · ".join(line)},
            "tabs": [{"id": "summary", "name": "Resumen"}]
                    + [{"id": t, "name": f"{TAB_NAMES[t]} · {counts[t]}"} for t in P.TABS if t not in d.hidden_tabs]
                    + [{"id": "edit", "name": "Personalizar"}],
            "allTabs": [{"id": t, "name": TAB_NAMES[t], "on": t not in d.hidden_tabs, "count": counts[t]}
                        for t in P.TABS],
            "milestones": [{"title": m, "done": m in d.done_milestones} for m in p.milestones],
            "checks": [{"text": c.text, "done": c.done} for c in d.checklist],
            "pending": [self._task(t, today) for t in pending[:OPEN_SHOWN]],
            "more": max(0, len(pending) - OPEN_SHOWN),
            "links": [self._link(x) for x in p.links],
            "recent": [{"day": so.short_day(_local(when), today), "text": text}
                       for when, text in s.recent(self._open, self._circuits, self._items)]}

    @Property(bool, notify=changed)
    def ready(self) -> bool:
        return "info" in self._data

    def _get(self, key: str, empty):
        return self._data.get(key, empty)

    @Property("QVariantMap", notify=changed)
    def info(self) -> dict:
        return self._get("info", {})

    @Property("QVariantList", notify=changed)
    def tabs(self) -> list[dict]:
        return self._get("tabs", [])

    @Property("QVariantList", notify=changed)
    def allTabs(self) -> list[dict]:
        return self._get("allTabs", [])

    @Property("QVariantList", notify=changed)
    def milestones(self) -> list[dict]:
        return self._get("milestones", [])

    @Property("QVariantList", notify=changed)
    def checks(self) -> list[dict]:
        return self._get("checks", [])

    @Property("QVariantList", notify=changed)
    def pending(self) -> list[dict]:
        return self._get("pending", [])

    @Property(int, notify=changed)
    def more(self) -> int:
        return self._get("more", 0)

    @Property("QVariantList", notify=changed)
    def links(self) -> list[dict]:
        return self._get("links", [])

    @Property("QVariantList", notify=changed)
    def recent(self) -> list[dict]:
        return self._get("recent", [])

    def _link(self, ref: str) -> dict:
        web = ref.lower().startswith(("https://", "http://"))
        return {"ref": ref, "web": web, "text": ref.split("://", 1)[1].rstrip("/") if web else ref}

    @Slot(str)
    def openLink(self, ref: str) -> None:
        QDesktopServices.openUrl(QUrl(ref))

    @Slot(str, result=bool)
    def addLink(self, url: str) -> bool:
        return self._try(lambda: self.service.add_link(self._open, url))

    @Slot(str)
    def removeLink(self, ref: str) -> None:
        self._do(lambda: self.service.remove_link(self._open, ref))

    @Slot(str, result=bool)
    def addMilestone(self, title: str) -> bool:
        return self._do(lambda: self.service.add_milestone(self._open, title))

    @Slot(int, bool)
    def finishMilestone(self, index: int, done: bool) -> None:
        self._do(lambda: self.service.finish_milestone(self._open, self.milestones[index]["title"], done))

    @Slot(int)
    def removeMilestone(self, index: int) -> None:
        self._do(lambda: self.service.remove_milestone(self._open, self.milestones[index]["title"]))

    @Slot(str)
    def setNotes(self, text: str) -> None:
        if self.ready and text != self.info["notes"]:
            self._do(lambda: self.service.set_notes(self._open, text), "Notas guardadas")

    # -- tareas ------------------------------------------------------------------------------
    def _task(self, t: P.ProjectTask, today: date) -> dict:
        late = t.day is not None and t.day < today and t.state != "done"
        return {"id": t.id, "title": t.title, "state": t.state, "stateIndex": P.TASK_STATES.index(t.state),
                "priority": t.priority, "tone": {"alta": "bad", "media": "warn", "baja": "mute"}[t.priority],
                "day": so.short_day(t.day, today) if t.day else "", "date": t.day.strftime("%d/%m/%Y") if t.day else "",
                "who": t.who, "initial": t.who[:1].upper(), "late": late}

    @Property("QVariantList", notify=changed)
    def columns(self) -> list[dict]:
        tasks = self._get("tasks", [])
        return [{"id": key, "name": name, "tasks": [self._task(t, self.today()) for t in tasks if t.state == key]}
                for key, name in TASK_STATES.items()]

    @Property("QVariantList", notify=changed)
    def tasks(self) -> list[dict]:
        return [self._task(t, self.today()) for t in self._get("tasks", [])]

    @Property(bool, notify=changed)
    def asList(self) -> bool:
        return self.core is not None and self.service.settings.get("as_list")

    @Slot(bool)
    def setAsList(self, on: bool) -> None:
        self.service.settings.set("as_list", on)
        self.changed.emit()

    @Slot(str, str, str, str, result=bool)
    def addTask(self, title: str, priority: str, day: str, who: str) -> bool:
        return self._do(lambda: self.service.add_task(self._open, title, priority, day, who, self.today()))

    @Slot(int, str)
    def moveTask(self, task_id: int, state: str) -> None:
        self._do(lambda: self.service.change_task(task_id, state=state))

    @Slot(int, str)
    def renameTask(self, task_id: int, title: str) -> None:
        self._do(lambda: self.service.change_task(task_id, title=title))

    @Slot(int, str)
    def nextPriority(self, task_id: int, now: str) -> None:
        after = P.PRIORITIES[(P.PRIORITIES.index(now) + 1) % len(P.PRIORITIES)]
        self._do(lambda: self.service.change_task(task_id, priority=after))

    @Slot(int)
    def removeTask(self, task_id: int) -> None:
        self._do(lambda: self.service.delete_task(task_id), "Tarea borrada")

    # -- lista de entrega --------------------------------------------------------------------
    @Property(str, notify=changed)
    def template(self) -> str:
        return "\n".join(self.service.template()) if self.core is not None else ""

    @Slot(str, result=bool)
    def setTemplate(self, text: str) -> bool:
        return self._try(lambda: self.service.set_template(text), "Plantilla guardada")

    @Slot()
    def applyTemplate(self) -> None:
        added = []
        if self._do(lambda: added.append(self.service.apply_template(self._open))):
            self.said.emit(f"{count(added[0], 'punto añadido', 'puntos añadidos')}" if added[0] else "Ya estaban todos")

    @Slot(str, result=bool)
    def addCheck(self, text: str) -> bool:
        return self._do(lambda: self.service.add_check(self._open, text))

    @Slot(int, bool)
    def tickCheck(self, index: int, done: bool) -> None:
        self._do(lambda: self.service.edit_check(self._open, index, done=done))

    @Slot(int, str)
    def renameCheck(self, index: int, text: str) -> None:
        self._do(lambda: self.service.edit_check(self._open, index, text=text))

    @Slot(int, int)
    def moveCheck(self, index: int, to: int) -> None:
        if index != to and 0 <= to < len(self.checks):
            self._do(lambda: self.service.edit_check(self._open, index, to=to))

    @Slot(int)
    def removeCheck(self, index: int) -> None:
        self._do(lambda: self.service.edit_check(self._open, index, remove=True))

    @Slot()
    def uncheckAll(self) -> None:
        self._do(lambda: self.service.uncheck_all(self._open))

    @Slot()
    def dropChecked(self) -> None:
        self._do(lambda: self.service.drop_checked(self._open))

    # -- archivos ----------------------------------------------------------------------------
    @staticmethod
    def _picture(file_id: int, page: int = 0) -> str:
        return f"image://project/file/{file_id}/{page}"

    def _file(self, f: P.ProjectFile) -> dict:
        name, tone = FILE_KINDS[f.kind]
        text = ""
        if f.kind in ("code", "data"):
            try:
                text = self.service.text(f)
            except Exception:  # noqa: BLE001 - el contenido falta o está dañado: la ficha sigue saliendo
                text = "No se puede leer el contenido."
        return {"id": f.id, "name": f.name, "kind": f.kind, "kindName": name, "tone": tone, "size": size_text(f.size),
                "day": so.short_day(_local(f.added), self.today()), "tags": list(f.tags), "caption": f.caption,
                "text": text, "cut": len(text) == pj.TEXT_HEAD,
                "picture": self._picture(f.id) if f.kind in ("img", "pdf") else "",
                "cover": f.id == self._get("details", P.Details("")).cover,
                "extension": f.name.rpartition(".")[2].upper()[:5] if "." in f.name else "?"}

    @staticmethod
    def _nat_key(text: str) -> list:
        import re as _re
        return [int(p) if p.isdigit() else norm(p) for p in _re.split(r"(\d+)", text)]

    @staticmethod
    def _kind_rank(kind: str) -> int:
        order = ("pdf", "doc", "img", "code", "data", "other")
        return order.index(kind) if kind in order else len(order)

    @Property("QVariantList", notify=changed)
    def files(self) -> list[dict]:
        wanted = norm(self._query)
        found = [
            f for f in self._get("files", [])
            if self._kind in ("", f.kind)
            and (not self._tag or self._tag in f.tags)
            and wanted in norm(f"{f.name} {f.caption}")
        ]
        found.sort(key=lambda f: (
            self._nat_key(f.tags[0]) if f.tags else ["\uffff"],
            self._kind_rank(f.kind),
            self._nat_key(f.name),
        ))
        return [self._file(f) for f in found]

    @Property("QVariantList", notify=changed)
    def fileGroups(self) -> list[dict]:
        """Archivos agrupados por su primera etiqueta en orden natural (Lliurament 1, 2, 3…)."""
        items = self.files
        if not any(f["tags"] for f in items):
            return [{"name": "", "count": len(items), "files": items}] if items else []
        buckets: dict[str, list[dict]] = {}
        for item in items:
            label = item["tags"][0] if item["tags"] else "Sin etiqueta"
            buckets.setdefault(label, []).append(item)
        keys = sorted(buckets.keys(), key=lambda k: (k == "Sin etiqueta", self._nat_key(k)))
        return [{"name": k, "count": len(buckets[k]), "files": buckets[k]} for k in keys]

    @Property("QVariantList", notify=changed)
    def pictures(self) -> list[dict]:
        """Las imágenes, para el resumen y la portada."""
        return [self._file(f) for f in self._get("files", []) if f.kind == "img"]

    @Property(int, notify=changed)
    def fileCount(self) -> int:
        return len(self._get("files", []))

    @Property("QVariantList", notify=changed)
    def fileKinds(self) -> list[dict]:
        have = {f.kind for f in self._get("files", [])}
        return [{"id": "", "name": "Todo"}] + [{"id": k, "name": FILE_KINDS[k][0]} for k in FILE_KINDS if k in have]

    @Property("QVariantList", notify=changed)
    def fileTags(self) -> list[str]:
        return sorted({t for f in self._get("files", []) for t in f.tags}, key=norm)

    @Property(str, notify=changed)
    def fileKind(self) -> str:
        return self._kind

    @Property(str, notify=changed)
    def fileTag(self) -> str:
        return self._tag

    @Slot(str, str, str)
    def filterFiles(self, kind: str, tag: str, query: str) -> None:
        self._kind, self._tag, self._query = kind, tag, query
        self.changed.emit()

    @Property(int, notify=changed)
    def maxMb(self) -> int:
        return self.service.max_mb() if self.core is not None else pj.MAX_MB

    @Slot()
    def chooseFiles(self) -> None:
        paths, _filter = QFileDialog.getOpenFileNames(None, "Añadir archivos al proyecto")
        self._add([Path(p) for p in paths])

    @Slot("QVariantList")
    def dropFiles(self, urls: list) -> None:
        self._add([Path(QUrl(u).toLocalFile()) for u in urls if QUrl(u).isLocalFile()])

    def _add(self, paths: list[Path]) -> None:
        added, failed = 0, []
        for path in paths:
            try:
                self.service.add_file(self._open, path)
                added += 1
            except pj.FormError as exc:
                failed.append(str(exc))
        if paths:
            self.refresh()
            self.said.emit(" · ".join(([count(added, "archivo añadido", "archivos añadidos")] if added else []) + failed))

    @Slot(int, str)
    def setCaption(self, file_id: int, text: str) -> None:
        self._do(lambda: self.service.edit_file(self._open, file_id, caption=text))

    @Slot(int, str, bool, result=bool)
    def tagFile(self, file_id: int, tag: str, on: bool) -> bool:
        return self._do(lambda: self.service.tag_file(self._open, file_id, tag, on))

    @Slot(int)
    def setCover(self, file_id: int) -> None:
        self._do(lambda: self.service.set_cover(self._open, file_id))

    @Slot(int)
    def removeFile(self, file_id: int) -> None:
        self._do(lambda: self.service.delete_file(self._open, file_id), "Archivo borrado")

    @Slot(int)
    def saveFile(self, file_id: int) -> None:
        f = self.service.file(self._open, file_id)
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar una copia", f.name)
        if path:
            self._do(lambda: self.service.save_copy(f, path), "Copia guardada")

    @Slot(int, result=int)
    def pages(self, file_id: int) -> int:
        pdf = _pdf(self.service.content(self.service.file(self._open, file_id)))
        return pdf[0].pageCount() if pdf else 0

    # -- circuitos ---------------------------------------------------------------------------
    def _news(self, c: pj.Circuit, n: int) -> str:
        """Qué trae la versión ``n``-ésima de la lista (la más nueva es la 0) respecto de la de antes. En Lógica digital no:
        comparar comprueba si la función cambia, y con muchas versiones tardaría."""
        if c.lab != "circuits" or n + 1 >= len(c.versions):
            return ""
        new, old = c.versions[n], c.versions[n + 1]
        key = (c.lab_project, c.name, old.number, old.when, new.number, new.when)
        if key not in self._diffs:
            found = [text for _op, text in self.service.changes(c.lab, c.lab_project, c.name, old.number, new.number)]
            self._diffs[key] = "sin cambios" if not found else found[0] + (f" y {len(found) - 1} más" if len(found) > 1 else "")
        return self._diffs[key]

    def _circuit(self, index: int, c: pj.Circuit) -> dict:
        today = self.today()
        last = c.versions[0].number if c.versions else 0
        a, b = self._pairs.get(index) or (
            (last, 0) if c.unsaved else (c.versions[min(1, len(c.versions) - 1)].number, last))
        options = [{"id": v.number, "name": f"v{v.number}" + (" (actual)" if v.number == last and not c.unsaved else "")}
                   for v in reversed(c.versions)] + ([{"id": 0, "name": "ahora"}] if c.unsaved else [])
        return {
            "index": index, "name": c.name, "lab": LAB_NAMES[c.lab], "labProject": c.lab_project,
            "badge": "sin guardar como versión" if c.unsaved else f"v{last} actual", "unsaved": c.unsaved,
            "note": count(c.size, "componente"), "picture": f"image://project/circuit/{index}/{self.rev}",
            "solve": f"do:engineering/circuits|open|{c.lab_project}|{c.name}" if c.lab == "circuits" else "",
            "turn": f"do:engineering/transform|open|{c.lab_project}|{c.name}" if c.lab == "circuits" else "",
            "versions": [{"number": v.number, "label": v.label or "sin etiqueta",
                          "note": " · ".join(x for x in (count(v.size, "componente") if v.size is not None else "",
                                                         so.short_day(_local(v.when), today), self._news(c, n)) if x),
                          "current": v.number == last and not c.unsaved} for n, v in enumerate(c.versions)],
            "options": options, "a": a, "b": b,
            "changes": [{"op": op, "text": text} for op, text in
                        self.service.changes(c.lab, c.lab_project, c.name, a, b)] if c.versions else []}

    @Property("QVariantList", notify=changed)
    def circuits(self) -> list[dict]:
        if not self.ready:
            return []
        try:
            return [self._circuit(i, c) for i, c in enumerate(self._circuits or [])]
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            return []

    @Slot(int, int, int)
    def compare(self, index: int, a: int, b: int) -> None:
        self._pairs[index] = (a, b)
        self.changed.emit()

    @Slot(int, str, result=bool)
    def saveVersion(self, index: int, label: str) -> bool:
        c = self._circuits[index]
        self._pairs.pop(index, None)
        return self._do(lambda: self.service.save_version(c.lab, c.lab_project, c.name, label), "Versión guardada", labs=True)

    @Slot(int, int)
    def restoreVersion(self, index: int, number: int) -> None:
        c = self._circuits[index]
        self._pairs.pop(index, None)
        self._do(lambda: self.service.restore(c.lab, c.lab_project, c.name, number),
                 f"Ahora es como la v{number}, guardada como versión nueva", labs=True)

    @Property("QVariantList", notify=changed)
    def freeLabs(self) -> list[dict]:
        return [{"lab": lab, "name": name, "text": f"{name} · {LAB_NAMES[lab]}"}
                for lab, name in self.service.free_labs()] if self.ready else []

    @Property("QVariantList", notify=changed)
    def ownLabs(self) -> list[dict]:
        return [{"lab": lab, "name": name, "text": f"{name} · {LAB_NAMES[lab]}"}
                for lab, name in self.service.labs_of(self._open)] if self.ready else []

    @Slot(str, str, result=bool)
    def linkLab(self, lab: str, name: str) -> bool:
        self._pairs = {}
        return self._do(lambda: self.service.link_lab(self._open, lab, name), "Añadido al proyecto", labs=True)

    @Slot(str, str)
    def unlinkLab(self, lab: str, name: str) -> None:
        self._pairs = {}
        self._do(lambda: self.service.unlink_lab(lab, name), "Sigue en su laboratorio", labs=True)

    # -- adjuntos ----------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def itemKinds(self) -> list[dict]:
        have = {i.kind for i in self._items} - set(pj.ITEM_KINDS)
        return [{"id": "", "name": "Todos"}] + [{"id": k, "name": kind_name(k)} for k in (*pj.ITEM_KINDS, *sorted(have))]

    @Property("QVariantList", notify=changed)
    def attachKinds(self) -> list[dict]:
        return [{"id": k, "name": name} for k, name in pj.ITEM_KINDS.items()]

    @Property("QVariantList", notify=changed)
    def itemCounts(self) -> list[dict]:
        kinds = [i.kind for i in self._items] if self.ready else []
        return [{"id": k, "name": kind_name(k), "tone": ITEM_TONES.get(k, "mute"), "count": kinds.count(k)}
                for k in dict.fromkeys((*pj.ITEM_KINDS, *kinds)) if k in kinds]

    @Property(str, notify=changed)
    def itemKind(self) -> str:
        return self._item_kind

    @Slot(str)
    def filterItems(self, kind: str) -> None:
        self._item_kind = kind
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def items(self) -> list[dict]:
        today = self.today()
        return [{"index": n, "kind": kind_name(i.kind), "tone": ITEM_TONES.get(i.kind, "mute"), "title": i.title,
                 "mistakes": bool(i.note) and i.intact,
                 "ref": i.ref, "sha": f"{i.sha[:4]}…{i.sha[-4:]}", "day": so.short_day(_local(i.created), today),
                 "note": i.note if i.intact else "no casa con su huella: el contenido ha cambiado"}
                for n, i in enumerate(self._items) if self._item_kind in ("", i.kind)] if self.ready else []

    @Slot(int, result=str)
    def itemText(self, index: int) -> str:
        return self.service.item_text(self._items[index])

    @Slot(result=str)
    def chooseItem(self) -> str:
        path, _filter = QFileDialog.getOpenFileName(None, "Adjuntar al proyecto", "",
                                                    "Texto (*.md *.txt *.json *.html *.tex);;Todos (*)")
        return path

    @Slot(str, str, str, result=bool)
    def attach(self, kind: str, path: str, title: str) -> bool:
        def save():
            if not path:
                raise pj.FormError("Elige el fichero")
            self.service.attach(self._open, kind, path, title)
            self._circuits = None
        return self._try(save, "Adjunto guardado")

    @Slot(int)
    def removeItem(self, index: int) -> None:
        self._do(lambda: self.service.remove_item(self._items[index]), "Adjunto quitado", labs=True)

    # -- personalizar --------------------------------------------------------------------------
    @Property("QVariantList", constant=True)
    def icons(self) -> list[str]:
        return list(ICONS)

    @Slot("QVariantMap", result=bool)
    def save(self, v: dict) -> bool:
        done = self._try(lambda: self.service.update(
            self._open, title=v["title"], subject_id=v["subject"], state=v["state"], short=v["short"],
            description=v["description"], due=v["due"], weight=v["weight"], score=v["score"], today=self.today()),
            "Cambios guardados")
        if done:
            self.nav.reloadProject()
        return done

    @Slot(str)
    def setIcon(self, icon: str) -> None:
        self._do(lambda: self.service.set_details(self._open, icon=icon))

    @Slot(int)
    def setColor(self, color: int) -> None:
        self._do(lambda: self.service.set_details(self._open, color=color))

    @Slot(str, bool)
    def showTab(self, tab: str, on: bool) -> None:
        self._do(lambda: self.service.show_tab(self._open, tab, on))

    @Slot(str, result=bool)
    def addMember(self, name: str) -> bool:
        return self._do(lambda: self.service.add_member(self._open, name))

    @Slot(str)
    def removeMember(self, name: str) -> None:
        self._do(lambda: self.service.remove_member(self._open, name))

    @Slot()
    def archive(self) -> None:
        if self._do(lambda: self.service.set_state(self._open, "archived"), "Archivado: sigue en Proyectos › Todos"):
            self.nav.reloadProject()

    @Slot()
    def remove(self) -> None:
        if self._do(lambda: self.service.delete(self._open), "Proyecto borrado"):
            self.nav.reloadProject()
            self.nav.go("projects")

    @Slot()
    def export(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(None, "Exportar proyecto", f"{pj._safe(self.info['title'])}.zip",
                                                    "Proyecto (*.zip)")
        if path:
            self._do(lambda: self.service.export_zip(self._open, path), "Proyecto exportado")

    # -- imágenes ------------------------------------------------------------------------------
    def circuit_image(self, index: int, size: QSize) -> QImage:
        from . import qml_base
        c = self._circuits[index]
        return circuit_picture(self.core, c.lab, c.lab_project, c.name, size, qml_base.tokens())

    def file_image(self, file_id: int, page: int, size: QSize) -> QImage:
        f = next(f for f in self._data["files"] if f.id == file_id)
        raw = self.service.content(f)
        if f.kind == "pdf":
            pdf = _pdf(raw)
            if not pdf or page >= pdf[0].pageCount():
                return QImage()
            fit = pdf[0].pagePointSize(page).toSize().scaled(size, Qt.AspectRatioMode.KeepAspectRatio)
            shown = QImage(fit, QImage.Format.Format_ARGB32)
            shown.fill(Qt.GlobalColor.white)
            painter = QPainter(shown)
            painter.drawImage(0, 0, pdf[0].render(page, fit))
            painter.end()
            return shown
        return picture_of(raw, size)


def picture_of(raw: bytes, size: QSize) -> QImage:
    """La imagen, sin pasar de ``size``."""
    data = QByteArray(raw)
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    reader.setAutoTransform(True)
    full = reader.size()
    if full.isValid() and (full.width() > size.width() or full.height() > size.height()):
        reader.setScaledSize(full.scaled(size, Qt.AspectRatioMode.KeepAspectRatio))
    return reader.read()


def circuit_picture(core, lab: str, project: str, name: str, size: QSize, tokens) -> QImage:
    if lab == "digital":
        from PySide6.QtSvg import QSvgRenderer

        from .digital_svg import esquema_svg
        svg = QSvgRenderer(esquema_svg(core.projects.digital.abre(project, name)).encode())
        image = QImage(svg.defaultSize().scaled(size, Qt.AspectRatioMode.KeepAspectRatio), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        svg.render(painter)
        painter.end()
        return image
    from .schematic import SchematicView
    view = SchematicView()
    view.tokens = tokens
    view.resize(size)
    view.set_circuit(core.engineering.repo.load_circuit(project, name))
    image = QImage(size, QImage.Format.Format_ARGB32)
    view.render(image)
    view.deleteLater()
    return image


def _pdf(raw: bytes):
    """``(documento, buffer)``: el buffer tiene que vivir lo que el documento."""
    from PySide6.QtPdf import QPdfDocument
    data = QByteArray(raw)
    buffer = QBuffer()
    buffer.setData(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    document = QPdfDocument()
    document.load(buffer)
    return (document, buffer) if document.status() == QPdfDocument.Status.Ready else None


def _local(iso: str) -> date:
    when = datetime.fromisoformat(iso)
    return (when.astimezone() if when.tzinfo else when).date()


class Pictures(QQuickImageProvider):
    """``image://project/file/<id>/<página>`` y ``image://project/circuit/<n>/<revisión>``."""

    def __init__(self, board: ProjectsBridge) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.board = board

    def requestImage(self, address: str, size: QSize, wanted: QSize) -> QImage:  # noqa: N802 - Qt override
        kind, number, extra = address.split("/")
        box = wanted if wanted.width() > 0 and wanted.height() > 0 else QSize(1600, 1200)
        try:
            image = (self.board.circuit_image(int(number), box) if kind == "circuit"
                     else self.board.file_image(int(number), int(extra), box))
        except Exception:  # noqa: BLE001 - contenido dañado o ausente: se queda el hueco con su nombre
            image = QImage()
        if image.isNull():
            image = QImage(1, 1, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image
