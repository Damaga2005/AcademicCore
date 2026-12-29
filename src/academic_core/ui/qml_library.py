# SPDX-License-Identifier: MIT
"""UI-5: puente de la Biblioteca (``shelf`` en QML): portada, cursos, asignatura, importar y visor.

Los archivos, la clasificación, la corrección y la búsqueda son de ``application/library.py``; aquí solo se
filtran, se agrupan y se ponen en textos.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html import escape
from pathlib import Path

from PySide6.QtCore import Property, QObject, QSize, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtWidgets import QFileDialog

from academic_core.application import labs_catalog
from academic_core.application import library as LB
from academic_core.application import subject_overview as so
from academic_core.application.forms import FormError
from academic_core.domain import library as L

from .save_file import save
from . import state_store
from .qml_covers import Covers
from .qml_labs import ICONS, ROUTE_OF, SERIES_OF, SERIES_OTHER
from .qml_projects import _local, _pdf, count, picture_of, size_text
from .qml_subjects import DataBridge

TAB_ICONS = {
    L.EXAMS: '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 12l2 2 4-4"/>',
    L.NOTES: '<path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
    L.PROBLEMS: ICONS["sigma"], L.LABS: ICONS["lab"],
    L.BOOKS: '<path d="M4 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4zM20 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z"/>',
}
TAB_ICONS[L.OTHER] = TAB_ICONS[L.NOTES]
NOUNS = {L.EXAMS: ("examen", "exámenes"), L.NOTES: ("apunte", "apuntes"), L.PROBLEMS: ("ejercicio", "ejercicios"),
         L.LABS: ("práctica", "prácticas")}
PREP = "prep"
LEVELS = {L.SURE: "ok", L.HALF: "warn", L.LOW: "mute"}
STATUS = {LB.NEW: ("", ""), LB.DUPLICATE: ("ya lo tienes · se omite", "warn"), LB.PAIRED: ("emparejado", "accent"),
          LB.PENDING: ("pendiente", "mute")}
STATE_TONES = {"superada": "ok", "cursando": "accent", "pendiente": "mute", "no_superada": "bad", "no_elegida": "mute"}
IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg")
DURATIONS = ((90, "1 h 30"), (120, "2 h"), (180, "3 h"))
TEXT_SHOWN = 100_000
CATEGORY_NAMES = {"": "Elegir…", **{L.CATEGORY[t]: n for t, n in L.TABS.items()}, "teoria": "Teoría", "guia_docente": "Guía docente"}


def _number(text: str, what: str) -> Decimal | None:
    """«2,5» → 2.5; vacío → None."""
    if not str(text).strip():
        return None
    try:
        value = Decimal(str(text).strip().replace(",", "."))
    except InvalidOperation:
        raise FormError(f"{what}: escribe un número") from None
    if not value.is_finite():
        raise FormError(f"{what}: escribe un número")
    return value


def _whole(text: str, what: str) -> int:
    if not str(text).strip():
        return 0
    if not str(text).strip().isdecimal():
        raise FormError(f"{what}: escribe un número entero")
    return int(text)


def marked(text: str) -> str:
    """Lo hallado, que el motor pone entre »…«, en negrita."""
    return re.sub("»([^»«]*)«", r"<b>\1</b>", escape(text))


def clock(seconds: int) -> str:
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


COVER_LIMIT = 20_000_000  # bytes: de un archivo mayor no se saca miniatura


class LibraryBridge(DataBridge):
    changed = Signal()
    sheetsChanged = Signal()
    targetChanged = Signal()
    received = Signal(str)  # la asignatura en la que ha entrado lo soltado
    importChanged = Signal()
    stepChanged = Signal()
    _told = Signal(int, int)  # desde el otro hilo
    viewerChanged = Signal()
    clockChanged = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._files: list[L.File] = []
        self._rows: list[so.Row] = []
        self.covers = Covers()
        self._sheets: dict[str, list[dict]] = {}
        self._dyes = state_store.folder_dyes()
        self._later: list[tuple[str, int, L.File]] = []  # miniaturas por hacer: de una en una, sin parar la pantalla
        self._cover_busy = False
        self._cover_timer = QTimer(self, interval=16)
        self._cover_timer.setSingleShot(True)
        self._cover_timer.timeout.connect(self._next_cover)
        self._topics: list[dict] = []
        self._shown_subject = ""
        self._tab, self._exam, self._year, self._term, self._current_only = L.EXAMS, "", "", "", False
        self._pick = ""
        self._query, self._hits = "", []
        self._proposals: list[LB.Proposal] | None = None
        self._into: tuple[int, str] | None = None  # (tema, categoría) de «+ Añadir»
        self._target, self._doubt, self._asked = "", [], 0  # lo soltado en una carpeta: en cuál, lo que hay que mirar, cuántos eran
        self._left = 0  # los que se quedaron sin importar
        self._at = (0, 0)  # por qué archivo va, y cuántos son
        self._halt = self._unwanted = False
        self._told.connect(self._tell)
        self._open: tuple[str, str] | None = None  # archivo en el visor
        self._reset_viewer()
        self._pdf_of: tuple = ("", None)
        nav.changed.connect(self._follow)
        nav.libraryFileRequested.connect(lambda rid, page: self.open(self.nav.shelfId, rid, page))
        nav.mockRequested.connect(self._mock)

    @property
    def service(self) -> LB.LibraryService:
        return self.core.library

    # -- leer -----------------------------------------------------------------------------------
    @Slot()
    def load(self) -> None:
        self._query, self._hits = "", []
        self._shown_subject = ""
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        try:
            self._files = self.service.files()
            self._rows = so.rows(self.core)
        except Exception as exc:  # frontera con la interfaz
            self._files = []
            self._show(exc)
        self._read_subject()
        self._fill_folders()
        self.changed.emit()
        self.viewerChanged.emit()

    def _follow(self) -> None:
        """Al elegir otra asignatura o curso en la columna, con la pantalla ya abierta."""
        if self.nav.current.startswith(("library/", "learn/library")) and self._rows:
            if self.nav.shelfId != self._shown_subject:
                self._query, self._hits = "", []
            self._read_subject()
            self.changed.emit()

    def _read_subject(self) -> None:
        if self.nav.current != "library/subject":
            return
        if self.nav.shelfId != self._shown_subject:
            self._shown_subject = self.nav.shelfId
            self._tab, self._exam, self._year, self._term, self._current_only, self._pick = L.EXAMS, "", "", "", False, ""
        self._topics = so.topics(self.core, self._shown_subject)
        have = Counter(f.tab for f in self._mine())
        if not (self._tab == PREP and have[L.EXAMS]) and not have[self._tab]:
            self._tab = next((t for t in L.TABS if have[t]), L.EXAMS)
        if self._pick not in {f.resource_id for f in self._mine() if f.tab == self._tab}:
            self._pick = ""

    def _mine(self) -> list[L.File]:
        return [f for f in self._files if f.subject_id == self._shown_subject]

    def _row(self, subject_id: str) -> so.Row | None:
        return next((r for r in self._rows if r.id == subject_id), None)

    @staticmethod
    def _series(row: so.Row | None) -> int:
        return SERIES_OF.get(row.code, SERIES_OTHER) if row else SERIES_OTHER

    # -- portada, cursos y favoritos ---------------------------------------------------------------
    def _counts(self, subject_id: str) -> list[dict]:
        have = Counter(f.tab for f in self._files if f.subject_id == subject_id)
        return [{"n": have[t], "name": one if have[t] == 1 else many} for t, (one, many) in NOUNS.items()]

    @Property("QVariantList", notify=changed)
    def studying(self) -> list[dict]:
        return [{"id": r.id, "name": r.name, "series": self._series(r), "counts": self._counts(r.id), "note": self._folder_note(r.id)}
                for r in sorted(self._rows, key=lambda r: r.name) if r.state == "cursando"]

    def _folder_note(self, subject_id: str) -> str:
        n = sum(f.subject_id == subject_id for f in self._files)
        return count(n, "archivo") if n else "Sin archivos"

    @staticmethod
    def _file_priority(filename: str, position: int = 0) -> tuple[int, int, list]:
        """Prioridad visual: PDF primero, luego docs, imágenes, texto, código y resto; respeta orden manual dentro del tipo."""
        low = filename.lower()
        if low.endswith(".pdf"):
            rank = 0
        elif low.endswith((".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls", ".odt", ".odp", ".ods", ".rtf")):
            rank = 1
        elif low.endswith(IMAGES):
            rank = 2
        elif low.endswith((".md", ".txt", ".tex", ".html")):
            rank = 3
        elif low.endswith((".py", ".c", ".h", ".cpp", ".vhd", ".vhdl", ".m", ".csv", ".json", ".xml")):
            rank = 4
        else:
            rank = 5
        parts = [int(p) if p.isdigit() else L.fold(p) for p in re.split(r"(\d+)", filename)]
        return (rank, position or 999999, parts)

    def _fill_folders(self) -> None:
        """Hasta cuatro archivos por carpeta: favoritos, apuntes, PDFs primero, luego lo demás."""
        self._sheets, self._later = {}, []
        for row in self._rows:
            if row.state != "cursando":
                continue
            files = sorted(
                (f for f in reversed(self._files) if f.subject_id == row.id),
                key=lambda f: (not f.meta.favourite, f.tab != L.NOTES, not f.filename.lower().endswith(".pdf")),
            )[:4][::-1]
            self._sheets[row.id] = [self.covers.ready(f.resource_id, f.label, f.filename) for f in files]
            self._later += [(row.id, n, f) for n, f in enumerate(files) if f.size <= COVER_LIMIT]
            if files and files[-1].size > COVER_LIMIT:
                self._fix_dye(row.id)
        self.sheetsChanged.emit()
        if self._later:
            self._cover_timer.start()

    def _next_cover(self) -> None:
        if self._cover_busy or not self._later:
            return
        subject_id, n, f = self._later.pop(0)
        try:
            made = self.covers.sheet(
                f.resource_id,
                self.core.records.get(f.resource_id).current_version,
                f.label,
                f.filename,
                lambda: self.service.content(f.resource_id),
            )
        except Exception:  # noqa: BLE001 - archivo ausente o dañado: se queda la portada con su nombre
            made = self._sheets[subject_id][n]
        if subject_id in self._sheets and n < len(self._sheets[subject_id]):
            if made != self._sheets[subject_id][n]:
                self._sheets[subject_id] = [made if k == n else s for k, s in enumerate(self._sheets[subject_id])]
                self.sheetsChanged.emit()
            if n == len(self._sheets[subject_id]) - 1:
                self._fix_dye(subject_id)
        if self._later:
            self._cover_timer.start(16)

    def _fix_dye(self, subject_id: str) -> None:
        """El color de la hoja de delante la primera vez que hay archivos; luego la carpeta lo mantiene, entre lo que entre."""
        if subject_id not in self._dyes:
            front = self._sheets[subject_id][-1]
            self._dyes[subject_id] = {"colors": front["colors"], "tone": front["tone"]}
            state_store.set_folder_dye(subject_id, front["colors"], front["tone"])
            self.sheetsChanged.emit()

    @Property("QVariantMap", notify=sheetsChanged)
    def dyes(self) -> dict:
        return self._dyes

    @Slot(str, str, result=bool)
    def setFolderColor(self, subject_id: str, hex_color: str) -> bool:  # noqa: N802
        """Permite elegir a mano el color de la carpeta de una asignatura en formato hexadecimal."""
        from PySide6.QtGui import QColor

        c = QColor(str(hex_color or "").strip())
        if not subject_id or not c.isValid():
            return False
        darker = c.darker(122)
        lum = 0.299 * c.redF() + 0.587 * c.greenF() + 0.114 * c.blueF()
        tone = "dark" if lum < 0.55 else "light"
        colors = [c.name(), darker.name()]
        self._dyes[subject_id] = {"colors": colors, "tone": tone}
        state_store.set_folder_dye(subject_id, colors, tone)
        self.sheetsChanged.emit()
        return True

    @Property("QVariantList", notify=viewerChanged)
    def pdfAnnotations(self) -> list[dict]:  # noqa: N802
        if self.core is None or self._open is None:
            return []
        return self.service.annotations(self._open[1])

    @Slot(int, str, result=bool)
    def addAnnotation(self, page: int, text: str) -> bool:  # noqa: N802
        if self.core is None or self._open is None:
            return False
        try:
            self.service.add_annotation(self._open[1], int(page), text)
        except FormError as exc:
            self._show(exc)
            return False
        self.viewerChanged.emit()
        return True

    @Slot(str, result=bool)
    def deleteAnnotation(self, ann_id: str) -> bool:  # noqa: N802
        if self.core is None or self._open is None:
            return False
        ok = self.service.delete_annotation(self._open[1], ann_id)
        if ok:
            self.viewerChanged.emit()
        return ok

    @Slot(str, result="QVariantMap")
    def sendPartToLab(self, text: str) -> dict:  # noqa: N802
        """Detecta el laboratorio que entiende un apartado de examen/apunte y navega hacia él."""
        target = LB.LibraryService.route_part_to_lab(text)
        if not target:
            return {}
        if self.nav is not None and target.get("route"):
            self.nav.go(target["route"])
        return target

    @Property("QVariantMap", notify=sheetsChanged)
    def sheets(self) -> dict:
        return self._sheets

    @Property("QVariantList", notify=changed)
    def years(self) -> list[dict]:
        out = []
        for year in sorted({r.course for r in self._rows}, key=lambda y: y or 99):
            rows = [r for r in self._rows if r.course == year]
            ids = {r.id for r in rows}
            done, now = (sum(r.state == s for r in rows) for s in ("superada", "cursando"))
            out.append({"year": year, "name": f"{year}.º curso" if year else "Sin curso",
                        "note": f"{count(len(rows), 'asignatura')} · {count(sum(f.subject_id in ids for f in self._files), 'archivo')}",
                        "states": f"{count(done, 'superada')} · {now} cursando"})
        return out

    @Property("QVariantList", notify=changed)
    def yearGroups(self) -> list[dict]:
        groups: dict[int, list[dict]] = {}
        for r in sorted((r for r in self._rows if r.course == self.nav.shelfYear), key=lambda r: (r.quarter or 99, r.name)):
            groups.setdefault(r.quarter, []).append({
                "id": r.id, "name": r.name, "series": self._series(r), "state": so.STATES[r.state],
                "tone": STATE_TONES[r.state], "counts": self._counts(r.id)})
        return [{"name": f"Q{q}" if q else "Sin cuatrimestre", "rows": rows} for q, rows in groups.items()]

    @Property("QVariantList", notify=changed)
    def saved(self) -> list[dict]:
        return [self._card(f, True) for f in self._files if f.meta.favourite]

    # -- asignatura ------------------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def subject(self) -> dict:
        r = self._row(self._shown_subject)
        if r is None:
            return {}
        return {"id": r.id, "name": r.name, "series": self._series(r),
                "line": " · ".join(x for x in (f"Q{r.quarter}" if r.quarter else "", f"{so.num(r.ects)} ECTS", so.STATES[r.state]) if x),
                "pending": r.state == "pendiente", "empty": not self._mine()}

    @Property("QVariantList", notify=changed)
    def tabs(self) -> list[dict]:
        have = Counter(f.tab for f in self._mine())
        return [{"id": t, "name": f"{name} · {have[t]}"} for t, name in L.TABS.items() if have[t]]

    @Property(str, notify=changed)
    def tab(self) -> str:
        return self._tab

    @Property(bool, notify=changed)
    def canPrepare(self) -> bool:
        return any(f.tab == L.EXAMS for f in self._mine())

    @Slot(str)
    def setTab(self, tab: str) -> None:
        self._tab, self._pick = tab, ""
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def filters(self) -> dict:
        exams = [f for f in self._mine() if f.tab == L.EXAMS]
        return {"exam": self._exam, "year": self._year, "term": self._term, "current": self._current_only,
                "years": sorted({f.meta.year for f in exams if f.meta.year}, reverse=True),
                "terms": len({f.meta.term for f in exams if f.meta.term}) > 1,
                "any": bool(self._exam or self._year or self._term)}

    @Slot(str, "QVariant")
    def setFilter(self, name: str, value) -> None:
        setattr(self, {"exam": "_exam", "year": "_year", "term": "_term", "current": "_current_only"}[name], value)
        self.changed.emit()

    @Slot()
    def clearFilters(self) -> None:
        self._exam = self._year = self._term = ""
        self.changed.emit()

    def _topic(self, topic_id: str) -> int:
        """Número del tema en el temario; 0 si no tiene."""
        return next((n for n, t in enumerate(self._topics, 1) if t["id"] == topic_id), 0)

    @Property("QVariantList", notify=changed)
    def groups(self) -> list[dict]:
        files = [f for f in self._mine() if f.tab == self._tab]
        if self._tab == L.EXAMS:
            files = [f for f in files if self._exam in ("", f.meta.exam) and self._year in ("", f.meta.year)
                     and self._term in ("", f.meta.term) and not (self._current_only and f.meta.old)]
            keys = sorted({f.meta.year for f in files}, reverse=True)
            found = [(y or "Sin curso", 0, "", [f for f in files if f.meta.year == y]) for y in keys]
        elif self._tab in (L.NOTES, L.PROBLEMS):
            found = [(t["title"], n, t["id"], [f for f in files if f.meta.topic == t["id"]]) for n, t in enumerate(self._topics, 1)]
            loose = [f for f in files if not self._topic(f.meta.topic)]
            found += [("Sin tema", 0, "", loose)] if loose else []
        elif self._tab == L.LABS:
            found = [(f"Práctica {n}" if n else "Sin número", 0, "", [f for f in files if f.meta.practice == n])
                     for n in sorted({f.meta.practice for f in files}, key=lambda n: n or 999)]
        else:
            found = [("", 0, "", files)] if files else []
        return [{"title": title, "number": n, "topic": topic, "addable": bool(topic), "count": len(rows),
                 "cards": [self._card(f) for f in sorted(rows, key=lambda f: self._file_priority(f.filename, f.meta.position))]}
                for title, n, topic, rows in found]

    def _card(self, f: L.File, away: bool = False) -> dict:
        m, tags = f.meta, []
        parts = [so.short_day(_local(f.added), self.today())] if f.added else []
        if f.tab == L.EXAMS:
            parts = [L.TERMS.get(m.term, "")] + (parts if not (m.term or m.year) else [])
            tags.append(("solución", "ok") if m.answers or (m.solution and m.solution_by == L.OFFICIAL)
                        else ("sol. compañero", "warn") if m.solution else ("sin solución", ""))
            if m.old:
                tags.append(("formato antiguo", ""))
            if f.mark is not None:
                tags.append((f"mi nota {so.num(f.mark)}", "accent"))
        else:
            parts = [m.source, size_text(f.size), *parts]
        row = self._row(f.subject_id)
        return {"id": f.resource_id, "subject": f.subject_id, "title": f.label if away else f.title,
                "note": " · ".join(x for x in ([row.name] if away and row else []) + parts if x),
                "tags": [{"text": t, "tone": tone} for t, tone in tags], "icon": TAB_ICONS[f.tab], "series": self._series(row),
                "favourite": m.favourite, "on": not away and f.resource_id == self._pick}

    @Slot(str)
    def pick(self, resource_id: str) -> None:
        self._pick = resource_id
        self.changed.emit()

    def _links(self, subject_id: str) -> list[dict]:
        row = self._row(subject_id)
        own = state_store.subject_tools().get(subject_id, [])
        return [{"name": name, "icon": ICONS[icon], "route": ROUTE_OF[tool], "where": labs_catalog.BY_ID[tool].where}
                for name, icon, tool in labs_catalog.links_for(row.code if row else "", own)]

    def _find(self, subject_id: str, resource_id: str) -> L.File | None:
        return next((f for f in self._files if (f.subject_id, f.resource_id) == (subject_id, resource_id)), None)

    @Property("QVariantMap", notify=changed)
    def detail(self) -> dict:
        f = self._find(self._shown_subject, self._pick)
        if f is None:
            return {}
        m = f.meta
        topic = self._topic(m.topic)
        facts = [("Archivo", f.filename), ("Fuente", m.source), ("Tema", self._topics[topic - 1]["title"] if topic else ""),
                 ("Añadido", so.short_day(_local(f.added), self.today()) if f.added else ""), ("Tamaño", size_text(f.size))]
        if f.tab == L.EXAMS:
            facts.append(("Mi intento", so.num(f.mark) if f.mark is not None else "sin hacer"))
        return {**self._card(f), "tab": f.tab, "title": f"{f.title} · {m.year}" if f.tab == L.EXAMS and m.year else f.title,
                "name": f.title, "tools": self._links(f.subject_id)[:4] if f.tab in (L.EXAMS, L.PROBLEMS) else [],
                "facts": [{"name": n, "value": v} for n, v in facts if v],
                "form": {"category": f.category, "exam": m.exam, "year": m.year, "term": m.term, "topic": m.topic,
                         "practice": str(m.practice or ""), "source": m.source, "old": m.old, "answers": m.answers,
                         "subject": f.subject_id}}

    @Slot(str, str)
    def favourite(self, subject_id: str, resource_id: str) -> None:
        f = self._find(subject_id, resource_id)
        self._do(lambda: self.service.change(subject_id, resource_id, favourite=not f.meta.favourite))

    def _do(self, fn, said: str = "") -> bool:
        """Como ``_try``, y los contadores de la columna se ponen al día."""
        ok = self._try(fn, said)
        if ok:
            self.nav.changed.emit()
        elif self.formError:
            self.said.emit(self.formError)
        return ok

    @Slot(str, result=bool)
    def rename(self, title: str) -> bool:
        return self._do(lambda: self.service.rename(self._shown_subject, self._pick, title))

    @Slot("QVariantMap", result=bool)
    def edit(self, v: dict) -> bool:
        """«Mover»: categoría, asignatura y lo que se sabe del archivo."""
        def go() -> None:
            tab = L.TAB_OF[v["category"]]
            exam = tab == L.EXAMS
            self.service.move(
                self._shown_subject, self._pick, subject=v["subject"], tab=tab,
                exam=v["exam"] if exam else "", year=v["year"].strip() if exam else "", term=v["term"] if exam else "",
                topic=v["topic"] if tab in (L.NOTES, L.PROBLEMS) else "",
                practice=_whole(v["practice"], "Práctica") if tab == L.LABS else 0,
                source=v["source"].strip(), old=bool(v["old"]) and exam, answers=bool(v["answers"]))
            if v["subject"] == self._shown_subject:
                self._tab = tab
        return self._do(go, "Guardado")

    @Slot(str, str)
    def place(self, resource_id: str, before: str) -> None:
        if resource_id != before:
            self._do(lambda: self.service.place(self._shown_subject, resource_id, before))

    @Slot()
    def remove(self) -> None:
        self._do(lambda: self.service.remove(self._shown_subject, self._pick), "Quitado de la asignatura")

    @Slot(str, str)
    def saveCopy(self, subject_id: str, resource_id: str) -> None:
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar una copia", self._find(subject_id, resource_id).filename)
        if path:
            self._do(lambda: save(path, self.service.content(resource_id)), "Copia guardada")

    @Property("QVariantList", notify=changed)
    def subjects(self) -> list[dict]:
        return [{"id": r.id, "name": r.name} for r in sorted(self._rows, key=lambda r: (r.state != "cursando", r.name))]

    @Property("QVariantList", notify=changed)
    def topics(self) -> list[dict]:
        return [{"id": "", "name": "Sin tema"}] + [{"id": t["id"], "name": f"{n} · {t['title']}"} for n, t in enumerate(self._topics, 1)]

    @Property("QVariantList", constant=True)
    def categories(self) -> list[dict]:
        return [{"id": k, "name": v} for k, v in CATEGORY_NAMES.items() if k]

    # -- buscar -----------------------------------------------------------------------------------
    @Slot(str)
    def search(self, text: str) -> None:
        self._query = text.strip()
        inside = self._shown_subject if self.nav.current == "library/subject" else ""
        try:
            self._hits = self.service.search(self._query, inside)
        except Exception as exc:  # frontera con la interfaz
            self._hits = []
            self._show(exc)
        self.changed.emit()

    @Property(str, notify=changed)
    def query(self) -> str:
        return self._query

    @Property("QVariantList", notify=changed)
    def results(self) -> list[dict]:
        out = []
        for h in self._hits:
            row = self._row(h.file.subject_id)
            topic = self._topic(h.topic) if self.nav.current == "library/subject" else 0
            out.append({"id": h.file.resource_id, "subject": h.file.subject_id, "title": h.file.label, "page": h.page,
                        "subjectName": row.name if row and self.nav.current != "library/subject" else "",
                        "icon": TAB_ICONS[h.file.tab], "series": self._series(row), "topic": topic,
                        "text": re.sub("»([^»«]*)«", r"\1", f"{h.where} — {h.snippet}"),
                        "rich": f"{escape(h.where)} — {marked(h.snippet)}"})
        return out

    # -- importar ----------------------------------------------------------------------------------
    @Slot()
    def chooseFiles(self) -> None:
        paths, _filter = QFileDialog.getOpenFileNames(None, "Importar archivos")
        self.propose([Path(p) for p in paths])

    @Slot(int)
    def chooseForTopic(self, number: int) -> None:
        self._into = (number, L.CATEGORY[self._tab])
        self.chooseFiles()

    @Slot()
    def chooseFolder(self) -> None:
        folder = QFileDialog.getExistingDirectory(None, "Importar carpeta")
        if folder:
            try:
                self.propose(self.service.files_in(folder))
            except FormError as exc:
                self.said.emit(str(exc))

    @Slot("QVariantList")
    def dropFiles(self, urls: list) -> None:
        paths = self._dropped_paths(urls)
        if paths is not None:
            self.propose(paths)

    def _dropped_paths(self, urls: list) -> list[Path] | None:
        out: list[Path] = []
        try:
            for p in (Path(QUrl(u).toLocalFile()) for u in urls if QUrl(u).isLocalFile()):
                out += self.service.files_in(p) if p.is_dir() else [p]
        except FormError as exc:
            self.said.emit(str(exc))
            return None
        return out

    @Property(str, notify=targetChanged)
    def dropTarget(self) -> str:
        return self._target

    @Slot(str, "QVariantList")
    def dropInto(self, subject_id: str, urls: list) -> None:
        """Soltado en la carpeta de una asignatura: lo que se reconoce sin dudas se guarda; lo demás se abre para revisarlo."""
        paths = self._dropped_paths(urls)
        if paths is None:
            return
        if self.busy or not paths:
            self.said.emit("Espera a que termine lo que está leyendo" if self.busy else "Ahí no hay ningún archivo de este ordenador")
            return
        self._target, self._doubt, self._asked = subject_id, [], len(paths)
        self.targetChanged.emit()
        self._begin(self._drop_read, self.service.propose, paths, subject_id)

    def _drop_read(self, found: list[LB.Proposal]) -> None:
        clear = []
        for p, state in zip(found, self.service.status(found)):
            sure = state == LB.DUPLICATE or (state != LB.PENDING and p.guess.level == L.SURE)
            (clear if sure else self._doubt).append(p)
        self._asked -= len(found)                          # los que no ha llegado a leer
        if clear:
            self._begin(lambda r: self._drop_saved(r, clear), self.service.take, clear)
        else:
            self._drop_saved(LB.Imported(), clear)

    def _drop_saved(self, r: LB.Imported, clear: list[LB.Proposal]) -> None:
        target, doubt = self._target, [*self._doubt, *r.rest]
        self.refresh()
        self.nav.changed.emit()
        row = self._row(target)
        where = f" en {row.name}" if row else ""
        if r.added == 1 == len(clear):
            first = f"«{clear[0].name}» guardado{where}: {CATEGORY_NAMES.get(clear[0].guess.category, 'Otros')}"
        else:
            first = count(r.added, "archivo guardado", "archivos guardados") + where if r.added else ""
        parts = [first, count(r.duplicates, "ya lo tenías", "ya los tenías") if r.duplicates else "",
                 count(len(doubt), "por revisar", "por revisar") if doubt else "",
                 count(self._asked, "sin leer", "sin leer") if self._asked else "", *r.failed]
        self.said.emit(" · ".join(p for p in parts if p))
        if r.added:
            self.received.emit(target)
        if doubt:
            self._proposals = [*(self._proposals or ()), *doubt]
            self.importChanged.emit()

    @Slot(object)
    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self.nav.current == "learn/library" and not self.importing:      # ahí no hay dónde leer el error
            self.said.emit(self.errorMessage)

    def propose(self, paths: list[Path]) -> None:
        """Lee los archivos en otro hilo: con muchos PDF tarda."""
        have = {p.path for p in self._proposals or ()}
        paths = [p for p in paths if str(p) not in have]
        if self.busy:
            self._into = None
            self.said.emit("Espera a que termine lo que está leyendo")
            return
        inside = self._shown_subject if self.nav.current == "library/subject" else ""
        if not paths:
            self._into = None
        else:
            self._begin(self._proposed, self.service.propose, paths, inside)

    def _begin(self, done, fn, *args) -> None:
        """Con cien PDF pasa del minuto: sin tope de tiempo, pero se ve por dónde va y se puede parar."""
        self._halt = self._unwanted = False
        self._tell(0, 0)

        def tell(at: int, of: int) -> bool:                 # corre en el otro hilo
            self._told.emit(at, of)
            return not self._halt
        self.run_long(done, fn, *args, tell=tell)

    @Slot(int, int)
    def _tell(self, at: int, of: int) -> None:
        self._at = (at, of)
        self.stepChanged.emit()

    @Property(str, notify=stepChanged)
    def step(self) -> str:
        at, of = self._at
        return f"Leyendo {at + 1} de {of}…" if of > 1 else "Leyendo los archivos…"

    @Slot()
    def stop(self) -> None:
        """Acaba el archivo que tiene entre manos y se queda con lo hecho."""
        self._halt = True

    def _proposed(self, found: list[LB.Proposal]) -> None:
        if self._unwanted:                                  # se cerró mientras leía
            self._into = None
            return
        if self._into:
            topic, category = self._into
            self._into = None
            found = [replace(p, guess=replace(p.guess, topic=topic, category=category, level=L.SURE)) for p in found]
        self._proposals = [*(self._proposals or ()), *found]
        self.importChanged.emit()

    @Slot()
    def startImport(self) -> None:
        self._proposals = []
        self.importChanged.emit()

    @Slot()
    def cancelImport(self) -> None:
        self._halt = self._unwanted = True
        self._proposals = None
        self.importChanged.emit()

    @Property(bool, notify=importChanged)
    def importing(self) -> bool:
        return self._proposals is not None

    @Property("QVariantList", notify=importChanged)
    def proposals(self) -> list[dict]:
        if not self._proposals:
            return []
        out = []
        for p, state in zip(self._proposals, self.service.status(self._proposals)):
            g, (label, tone) = p.guess, STATUS[state]
            m = g.meta
            what = [L.EXAM_TYPES.get(m.exam, ""), m.year, L.TERMS.get(m.term, ""), f"tema {g.topic}" if g.topic else "",
                    f"práctica {m.practice}" if m.practice else "", "solución" if m.answers else ""]
            out.append({"name": p.name, "subject": g.subject_id, "category": g.category, "error": p.error,
                        "note": " · ".join(x for x in what if x), "level": "" if p.error else g.level, "levelTone": LEVELS[g.level],
                        "state": p.error or label, "stateTone": "bad" if p.error else tone})
        return out

    @Property("QVariantList", notify=importChanged)
    def importSubjects(self) -> list[dict]:
        return [{"id": "", "name": "Elegir…"}, *self.subjects]

    @Property("QVariantList", constant=True)
    def importCategories(self) -> list[dict]:
        return [{"id": k, "name": v} for k, v in CATEGORY_NAMES.items()]

    @Property(int, notify=importChanged)
    def ready(self) -> int:
        return sum(s in (LB.NEW, LB.PAIRED) for s in self.service.status(self._proposals)) if self._proposals else 0

    @Slot(int, str, str)
    def setProposal(self, index: int, name: str, value: str) -> None:
        """``name``: subject_id | category. Al decidirlo el alumno deja de ser una suposición."""
        p = self._proposals[index]
        guess = replace(p.guess, **{name: value})
        if name == "category" and L.TAB_OF.get(value) != L.EXAMS:
            guess = replace(guess, meta=replace(guess.meta, exam="", year="", term=""))
        guess = replace(guess, level=L.SURE if guess.subject_id and guess.category else L.LOW)
        self._proposals[index] = replace(p, guess=guess)
        self.importChanged.emit()

    @Slot(int)
    def dropProposal(self, index: int) -> None:
        del self._proposals[index]
        self.importChanged.emit()

    @Slot()
    def take(self) -> None:
        if self._proposals:
            self._left = self.service.status(self._proposals).count(LB.PENDING)
            self._begin(self._taken, self.service.take, list(self._proposals))

    def _taken(self, r: LB.Imported) -> None:
        self._proposals = [*r.rest] if r.rest and not self._unwanted else None
        self.importChanged.emit()
        self.refresh()
        self.nav.changed.emit()
        parts = [count(r.added, "archivo importado", "archivos importados"),
                 count(r.duplicates, "duplicado omitido", "duplicados omitidos") if r.duplicates else "",
                 count(self._left + len(r.rest), "sin importar", "sin importar") if self._left or r.rest else "", *r.failed]
        self.said.emit(" · ".join(p for p in parts if p))

    # -- preparar examen ---------------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def prep(self) -> dict:
        if self._tab != PREP:
            return {}
        exams = [f for f in self._mine() if f.tab == L.EXAMS]
        coming = self.service.next_exam(self._shown_subject, self.today())
        total, seen = L.frequency(exams)
        problems = Counter(f.meta.topic for f in self._mine() if f.tab == L.PROBLEMS)
        asked = Counter(q.topic for f in exams if not f.meta.old for q in f.questions)
        out = {"total": total, "topics": [{
            "number": n, "title": t["title"], "times": seen.get(t["id"], 0), "share": seen.get(t["id"], 0) / total if total else 0,
            "problems": problems[t["id"]], "asked": asked[t["id"]],
            "groups": [{"text": text, "times": len(group), "more": max(0, len(group) - 3),
                        "exams": [{"id": f.resource_id, "page": q.page, "name": f"{f.label} · Ej. {q.number}"} for f, q in group[:3]]}
                       for text, group in L.repeated(exams, t["id"])]} for n, t in enumerate(self._topics, 1)]}
        if coming:
            done = [f for f in coming.files if f.mark is not None]
            first = next((f for f in coming.files if f.mark is None), None)
            before = (self._row(x) for x in self.core.academic.prerequisites_of(self._shown_subject))
            out["next"] = {
                "title": f"Para «{coming.title}» · {so.when(coming.day, self.today())}", "done": f"{len(done)} de {len(coming.files)} hechos",
                "share": len(done) / len(coming.files) if coming.files else 0,
                "exams": [{"id": f.resource_id, "name": f.label, "mark": so.num(f.mark) if f.mark is not None else "",
                           "solved": bool(f.meta.solution or f.meta.answers)} for f in coming.files[:4]],
                "first": first.resource_id if first else "", "firstName": first.label if first else "",
                "notes": [{"id": f.resource_id, "name": f.title} for f in self._mine() if f.tab == L.NOTES][:3],
                "before": [{"id": r.id, "name": r.name} for r in before if r]}
        return out

    # -- visor -------------------------------------------------------------------------------------
    def _reset_viewer(self) -> None:
        self._side, self._shown, self._peeked = "", "file", False
        self._scores: dict[str, str] = {}
        self._answers: dict[str, str] = {}
        self._checks: dict[str, object] = {}
        self._start: datetime | None = None
        self._found: list[L.Question] = []
        self._opened_at: datetime | None = None
        self._minutes, self._page = 120, 0

    @staticmethod
    def now() -> datetime:
        return datetime.now(timezone.utc)

    @Slot(str, str)
    @Slot(str, str, int)
    def open(self, subject_id: str, resource_id: str, page: int = 0) -> None:
        if not self._rows:
            self.refresh()
        f = self._find(subject_id, resource_id)
        if f is None:
            self.said.emit("Ese archivo ya no está en la Biblioteca")
            return
        self.close()
        self._open = (subject_id, resource_id)
        self._topics = so.topics(self.core, subject_id)
        read = self.core.course_material.progress_of(resource_id)
        self._page = page or (read.last_page if read and read.last_page else 1)
        self._opened_at = self.now()
        self._side = "parts" if f.tab == L.EXAMS else "tools" if self._links(subject_id) else "notes"
        self.viewerChanged.emit()

    @Slot()
    def close(self) -> None:
        if self._open is not None:
            spent = int((self.now() - self._opened_at).total_seconds())
            self.core.material.record_reading(self._open[1], page=self._page or 1, seconds=spent)
        self._open = None
        self._reset_viewer()
        self.viewerChanged.emit()

    @Slot(int)
    def seen(self, page: int) -> None:
        """La página que se está mirando, para volver a ella."""
        if self._shown == "file":
            self._page = page

    def _now_open(self) -> L.File | None:
        return self._find(*self._open) if self._open else None

    @Property("QVariantMap", notify=viewerChanged)
    def viewer(self) -> dict:
        f = self._now_open()
        if f is None:
            return {}
        exam, row = f.tab == L.EXAMS, self._row(f.subject_id)
        tools = self._links(f.subject_id)
        sides = ([("parts", "Apartados"), ("solution", "Solución"), ("mark", "Mi nota")] if exam else []) + \
            ([("tools", "Herram." if exam else "Herramientas")] if tools else []) + \
            ([("errata", "Erratas" + (f" {len(f.errata)}" if f.errata else ""))] if exam else [("notes", "Mis notas")])
        shown = f.resource_id if self._shown == "file" else f.meta.solution
        return {
            "id": f.resource_id, "subject": f.subject_id, "title": f.label, "exam": exam, "favourite": f.meta.favourite,
            "line": " · ".join(x for x in (row.name if row else "", L.TERMS.get(f.meta.term, "") if exam else "", f.meta.source) if x),
            "sides": [{"id": i, "name": n} for i, n in sides], "side": self._side, "tools": tools,
            "document": self._document(shown), "shown": self._shown, "startPage": self._page if self._shown == "file" else 1,
            "solution": bool(f.meta.solution), "solutionId": f.meta.solution, "answers": f.meta.answers, "mate": f.meta.solution_by == L.MATE, "peeked": self._peeked,
            "candidates": [{"id": x.resource_id, "name": f"{x.label} ({x.filename})"} for x in
                           self.service.solutions_for(f.subject_id, f.resource_id)] if exam and not f.meta.solution else [],
            "notes": f.meta.notes, "errata": [{"text": e.text, "day": so.short_day(_local(e.at), self.today())} for e in f.errata],
            "running": self._start is not None, "minutes": self._minutes,
            "attempts": [{"id": a.id, "mark": so.num(a.total), "note": " · ".join(x for x in (
                so.short_day(_local(a.at), self.today()), count(a.minutes, "minuto") if a.minutes else "",
                "con la solución a la vista" if a.seen else "") if x)} for a in f.attempts]}

    def _document(self, resource_id: str) -> dict:
        """Cómo se enseña: páginas (con su proporción), una imagen, texto, o nada."""
        res = self.core.records.get(resource_id)
        name = res.current().provenance.original_filename
        base = f"image://library/{resource_id}/{res.current_version}/"
        if res.kind == "pdf":
            pdf = self._load_pdf(resource_id)
            if pdf is None:
                return {"pages": [], "text": "", "note": "El PDF está dañado y no se puede enseñar."}
            sizes = [pdf.pagePointSize(n) for n in range(pdf.pageCount())]
            return {"pages": [{"source": base + str(n), "ratio": s.height() / s.width() if s.width() else 1.4} for n, s in enumerate(sizes)],
                    "text": "", "note": ""}
        if name.lower().endswith(IMAGES):
            image = picture_of(self.service.content(resource_id), QSize(1600, 1600))
            if not image.isNull():
                return {"pages": [{"source": base + "0", "ratio": image.height() / image.width()}], "text": "", "note": ""}
        elif res.kind in ("text", "markdown", "html") or b"\x00" not in self.service.content(resource_id)[:8192]:
            return {"pages": [], "text": self.service.content(resource_id)[:4 * TEXT_SHOWN].decode("utf-8", "replace")[:TEXT_SHOWN], "note": ""}
        return {"pages": [], "text": "", "note": "Este tipo de archivo no se puede ver aquí. Guarda una copia para abrirlo con su programa."}

    def _load_pdf(self, resource_id: str):
        if self._pdf_of[0] != resource_id:
            self._pdf_of = (resource_id, _pdf(self.service.content(resource_id)))
        return self._pdf_of[1][0] if self._pdf_of[1] else None

    def picture(self, resource_id: str, page: int, size: QSize) -> QImage:
        if self.core.records.get(resource_id).kind != "pdf":
            return picture_of(self.service.content(resource_id), size)
        pdf = self._load_pdf(resource_id)
        if pdf is None or page >= pdf.pageCount():
            return QImage()
        fit = pdf.pagePointSize(page).toSize().scaled(size, Qt.AspectRatioMode.KeepAspectRatio)
        shown = QImage(fit, QImage.Format.Format_ARGB32)
        shown.fill(Qt.GlobalColor.white)
        painter = QPainter(shown)
        painter.drawImage(0, 0, pdf.render(page, fit))
        painter.end()
        return shown

    @Slot(str)
    def setSide(self, side: str) -> None:
        self._side = side
        self.viewerChanged.emit()

    @Slot(str)
    def showDocument(self, which: str) -> None:
        """file | solution. Mirar la solución queda apuntado en el intento."""
        self._shown = which
        self._peeked = self._peeked or which == "solution"
        self.viewerChanged.emit()

    @Slot(str, bool)
    def linkSolution(self, resource_id: str, mate: bool) -> None:
        f = self._now_open()
        self._shown = "file"
        self._do(lambda: self.service.link_solution(f.subject_id, f.resource_id, resource_id, L.MATE if mate else L.OFFICIAL))

    @Slot(str)
    def saveNotes(self, text: str) -> None:
        f = self._now_open()
        if f is not None:
            self._do(lambda: self.service.change(f.subject_id, f.resource_id, notes=text))

    @Slot(str, result=bool)
    def addErratum(self, text: str) -> bool:
        return self._do(lambda: self.service.add_erratum(*self._open, text))

    @Slot(int)
    def removeErratum(self, index: int) -> None:
        self._do(lambda: self.service.remove_erratum(*self._open, index))

    # apartados
    @Property("QVariantList", notify=viewerChanged)
    def questions(self) -> list[dict]:
        f = self._now_open()
        out = []
        for q in f.questions if f else ():
            check = self._checks.get(q.number)
            topic = self._topic(q.topic)
            out.append({
                "number": q.number, "text": q.text, "points": so.num(q.points) if q.points is not None else "", "page": q.page,
                "topic": topic, "topicName": self._topics[topic - 1]["title"] if topic else "", "official": q.official,
                "checkable": LB.official_number(q.official) is not None, "answer": self._answers.get(q.number, ""),
                "score": self._scores.get(q.number, ""), "route": ROUTE_OF.get(q.tool, ""),
                "tool": labs_catalog.BY_ID[q.tool].name if q.tool else "", "result": check.text if check else "",
                "tone": "" if not check else {True: "ok", False: "bad", None: "warn"}[check.ok],
                "form": {"number": q.number, "text": q.text, "points": so.num(q.points) if q.points is not None else "",
                         "topic": q.topic, "page": str(q.page or ""), "tool": q.tool, "official": q.official, "margin": so.num(q.margin)}})
        return out

    @Property("QVariantList", constant=True)
    def tools(self) -> list[dict]:
        return [{"id": "", "name": "Ninguno"}] + [{"id": t.id, "name": t.name} for t in labs_catalog.TOOLS]

    @Slot(int, "QVariantMap", result=bool)
    def saveQuestion(self, index: int, v: dict) -> bool:
        """``index`` -1: añade uno."""
        def go() -> None:
            margin = _number(v["margin"], "Margen")
            try:
                q = L.Question(v["number"].strip(), v["text"].strip(), _number(v["points"], "Puntos"), v["topic"],
                               _whole(v["page"], "Página"), v["tool"], v["official"].strip(), Decimal(1) if margin is None else margin)
            except L.DomainError as exc:
                raise FormError(str(exc)[:1].upper() + str(exc)[1:]) from None
            mine = list(self._now_open().questions)
            mine[index if index >= 0 else len(mine):index + 1 if index >= 0 else len(mine)] = [q]
            self.service.set_questions(*self._open, mine)
            self._checks.pop(q.number, None)
        return self._try(go)

    @Slot(int)
    def removeQuestion(self, index: int) -> None:
        self._do(lambda: self.service.set_questions(*self._open, [q for n, q in enumerate(self._now_open().questions) if n != index]))

    @Slot(result=str)
    def readQuestions(self) -> str:
        """Busca los apartados en el PDF. Devuelve lo encontrado, para confirmarlo; vacío si nada."""
        try:
            self._found = self.service.read_questions(self._open[1])
        except FormError as exc:
            self.said.emit(str(exc))
            return ""
        return "\n".join(f"{q.number} · {q.text[:70]}{'…' if len(q.text) > 70 else ''}" for q in self._found[:12]) + \
            (f"\n… y {len(self._found) - 12} más" if len(self._found) > 12 else "")

    @Slot()
    def keepQuestions(self) -> None:
        self._do(lambda: self.service.set_questions(*self._open, self._found), "Apartados añadidos. Revísalos")

    @Slot(str, str)
    def write(self, number: str, text: str) -> None:
        self._answers[number] = text

    @Slot(str)
    def check(self, number: str) -> None:
        def go() -> None:
            self._checks[number] = self.service.answer(*self._open, number, self._answers.get(number, ""))
        if not self._try(go):
            self.said.emit(self.formError)

    # nota y simulacro
    @Slot(str, str)
    def score(self, number: str, text: str) -> None:
        self._scores[number] = text
        self.clockChanged.emit()

    @Property(str, notify=clockChanged)
    def total(self) -> str:
        try:
            values = [_number(v, n) for n, v in self._scores.items()]
        except FormError:
            return "—"
        return so.num(sum(v for v in values if v is not None)) if any(v is not None for v in values) else "—"

    @Slot(result=bool)
    def saveMark(self) -> bool:
        def go() -> None:
            scores = {n: v for n, text in self._scores.items() if (v := _number(text, f"Apartado {n}")) is not None}
            spent = max(1, round((self.now() - self._start).total_seconds() / 60)) if self._start else None
            self.service.grade(*self._open, scores, spent, self._peeked)
            self._scores, self._start = {}, None
        return self._do(go, "Nota guardada en tu intento")

    @Slot(int)
    def removeAttempt(self, attempt_id: int) -> None:
        self._do(lambda: self.service.repo.delete_attempt(attempt_id))

    @Property("QVariantList", constant=True)
    def durations(self) -> list[dict]:
        return [{"id": n, "name": name} for n, name in DURATIONS]

    @Slot(int)
    def setMinutes(self, minutes: int) -> None:
        self._minutes = minutes
        self.viewerChanged.emit()

    def _mock(self, minutes: int) -> None:
        if self._open is not None:
            self.setMinutes(minutes)
            self.startMock()

    @Slot()
    def startMock(self) -> None:
        """Simulacro: cuenta atrás, con la solución tapada y sin respuestas de antes."""
        self._start, self._shown, self._peeked = self.now(), "file", False
        self._answers, self._checks, self._scores = {}, {}, {}
        self.viewerChanged.emit()
        self.clockChanged.emit()

    @Slot()
    def endMock(self) -> None:
        """Deja de contar y pasa a poner la nota; el tiempo gastado se guarda con ella."""
        self._side = "mark"
        self.viewerChanged.emit()

    @Slot()
    def tick(self) -> None:
        self.clockChanged.emit()

    @Property(str, notify=clockChanged)
    def remaining(self) -> str:
        if self._start is None:
            return ""
        left = self._minutes * 60 - int((self.now() - self._start).total_seconds())
        return clock(left) if left > 0 else "Tiempo"


class LibraryPictures(QQuickImageProvider):
    """``image://library/<recurso>/<versión>/<página>``."""

    def __init__(self, shelf: LibraryBridge) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.shelf = shelf

    def requestImage(self, address: str, size: QSize, wanted: QSize) -> QImage:  # noqa: N802 - Qt override
        resource_id, _version, page = address.rsplit("/", 2)
        box = wanted if wanted.width() > 0 and wanted.height() > 0 else QSize(1600, 2200)
        try:
            image = self.shelf.picture(resource_id, int(page), box)
        except Exception:  # noqa: BLE001 - contenido dañado o ausente: se queda el hueco
            image = QImage()
        if image.isNull():
            image = QImage(1, 1, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image
