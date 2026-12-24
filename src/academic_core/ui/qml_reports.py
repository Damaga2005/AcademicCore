# SPDX-License-Identifier: MIT
"""UI-15: puente de «Informes y exportación» (``report`` en QML).

Lo que se guarda y de dónde sale está en ``application/reports.py``; las páginas las pinta
``report_pages.py`` y los pasos del circuito, el mismo lienzo que Transformar (``exporta_pasos.py``).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import Property, QObject, QSize, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QImage, qGray
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtWidgets import QFileDialog

from academic_core.application import compare_table
from academic_core.application import reports as rp
from academic_core.application import subject_overview as so
from academic_core.application.forms import FormError
from academic_core.domain import reports as R
from academic_core.domain import statement as S
from academic_core.domain.circuits.circuits import dibujo as D

from . import theme
from .qml_projects import circuit_picture, count, picture_of
from .qml_subjects import DataBridge
from .report_pages import Pages

KINDS = ("inf", "pas", "net")
STATES = {"ok": ("✓", "ok"), "part": ("…", "warn"), "none": ("—", "mute"), "bad": ("!", "bad")}
PART_NAMES = {"p": "Texto", "h2": "Subapartado", "li": "Lista", "fig": "Figura", "code": "Código o datos",
              "tbl": "Tabla"}
MODES = {"continua": "Continua (DC)", "media_banda": "Media banda", "pequena_senal": "Pequeña señal",
         "transitorio": "Transitorio (t = 0⁺)", "conmutacion": "Conmutación", "thevenin": "Thévenin",
         "fasores": "Fasores", "laplace": "Laplace (s real)", "laplace_simbolico": "Laplace",
         "dos_puertos": "Dos puertos", "diodo_tramos": "Diodo por tramos"}
STEP_FORMATS = ("svg", "pdf", "gif", "mp4")
SPEEDS = (0.5, 1.0, 2.0)
PICTURE = QSize(1600, 1000)
EMPTY_GRAY = 225    # más claro que esto, en la miniatura, es papel
WAIT_MS = 350       # desde la última tecla hasta guardar y volver a paginar
DATASHEETS = "https://duckduckgo.com/?q="


def _own(style: dict) -> dict:
    return {**style, "margin": R.margin_name(style)}


class ReportsBridge(DataBridge):
    changed = Signal()     # todo
    shown = Signal()       # páginas y cobertura: lo que cambia al teclear
    stepsChanged = Signal()
    compareChanged = Signal()
    overwrite = Signal(str)  # hay ficheros con ese nombre

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._projects: list = []
        self._project = ""
        self._report: R.Report | None = None
        self._files: list = []
        self._circuits: list[tuple[str, str, str]] = []
        self._pages: Pages | None = None
        self._pictures: dict[str, QImage] = {}
        self._found_bad = ""
        self._found: dict[str, tuple] = {}     # de dónde traer teoría, simulación y medida
        self._kind = 0
        self._open = ""            # sección abierta en el editor
        self._rev = 0
        self._circuit: tuple[str, str, str] | None = None   # el de los pasos y el netlist
        self._mode, self._params = "continua", {}
        self._steps: tuple = ()
        self._frames: list[QImage] = []
        self._steps_error = ""
        self._steps_for = None
        self._frame = 0
        self._format, self._speed, self._variant = 0, 1, 0
        self._pending = ""         # ruta que espera confirmación para sobrescribir
        self._timer = QTimer(self, singleShot=True, interval=WAIT_MS)
        self._timer.timeout.connect(self.flush)
        nav.asked.connect(self._asked)

    def _asked(self, where: str, what: str) -> None:
        if where == "reports":
            self.setKind(int(what))

    @property
    def service(self) -> rp.ReportService:
        return self.core.reports

    # -- cargar y guardar ------------------------------------------------------------------------
    @Slot()
    def load(self) -> None:
        """Al entrar: el proyecto abierto en Proyectos, y los circuitos leídos otra vez."""
        self.flush()
        if self.core is not None:
            self.service.forget()
        self._pictures, self._steps_for = {}, None
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        self._report, self._pages = None, None
        if self.core is not None:
            try:
                self._projects = self.core.projects.all()
                ids = [p.stable_id for p in self._projects]
                wanted = self.nav.projectId if self.nav.projectId in ids else self._project
                if ids:
                    self._read(wanted if wanted in ids else ids[0])
            except Exception as exc:  # frontera con la interfaz
                self._show(exc)
        self._emit()

    def _read(self, project_id: str) -> None:
        if project_id != self._project:
            self._open, self._circuit = "", None
        self._project = project_id
        self._report = self.service.get(project_id, self.today())
        self._circuits = self.service.circuits(project_id)
        self._files = self.core.projects.files(project_id)
        own = [c for c in self._circuits if c[0] == "circuits"]
        if self._circuit not in own:
            self._circuit = next(iter(own), None)
        self._paginate()

    def _paginate(self) -> None:
        self._rev += 1
        blocks, toc = self.service.document(self._project, self._report)
        self._pages = Pages(self._report, blocks, toc, self._picture)

    def _emit(self) -> None:
        self.changed.emit()
        self.shown.emit()
        if self._kind == 1:
            self._compute_steps()
        self.stepsChanged.emit()

    def _change(self, fn, said: str = "", quiet: bool = False) -> bool:
        """Cambia el informe, lo guarda y vuelve a paginar. ``quiet``: el motivo del fallo va al formulario."""
        def work():
            self._timer.stop()
            fn()
            self.service.save(self._project, self._report)
        ok = self._try(work, said)
        if not ok:
            if not quiet:
                self.said.emit(self._form_error)
            self.refresh()  # lo que se cambió a medias no se queda
        return ok

    @Slot()
    def flush(self) -> None:
        """Guarda lo tecleado."""
        if not self._timer.isActive() and self.sender() is not self._timer:
            return
        self._timer.stop()
        if self._report is None:
            return
        try:
            self.service.save(self._project, self._report)
            self._paginate()
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            self.said.emit(self.errorMessage)
        self.shown.emit()

    def _type(self, fn) -> None:
        if self._report is not None:
            fn()
            self._timer.start()

    def _picture(self, ref: str) -> QImage:
        """``circuit`` (el elegido, en claro: va al papel) o ``file:<id>``; nula si no se puede."""
        key = f"circuit:{self._report.circuit}" if ref == "circuit" else ref
        if key not in self._pictures:
            try:
                if ref == "circuit":
                    image = _trim(circuit_picture(self.core, *self._report.circuit, PICTURE, theme.tokens_qml("light")))
                else:
                    image = picture_of(self.core.projects.content(
                        next(f for f in self._files if f.id == int(ref[5:]))), PICTURE)
            except Exception:  # noqa: BLE001 - contenido dañado o ausente: sale el hueco con su aviso
                image = QImage()
            self._pictures[key] = image
        return self._pictures[key]

    # -- lo común ----------------------------------------------------------------------------------
    @Property(bool, notify=changed)
    def ready(self) -> bool:
        return self._report is not None

    @Property("QVariantList", notify=changed)
    def projects(self) -> list[dict]:
        return [{"id": p.stable_id, "name": p.title} for p in self._projects]

    @Property(str, notify=changed)
    def projectId(self) -> str:
        return self._project if self._report else ""

    @Property(str, notify=changed)
    def projectName(self) -> str:
        if self._report is None:
            return ""
        return self.core.projects.details(self._project).short or self.core.projects.get(self._project).title

    @Slot(str)
    def chooseProject(self, project_id: str) -> None:
        self.flush()
        self.nav.openProjectQuietly(project_id)
        self.refresh()

    @Slot()
    def openProject(self) -> None:
        self.flush()
        self.nav.openProject(self._project)

    @Slot(str)
    def goProject(self, tab: str) -> None:
        self.openProject()
        self.nav.go(f"projects/{tab}")

    @Property(int, notify=changed)
    def kind(self) -> int:
        return self._kind

    @Slot(int)
    def setKind(self, index: int) -> None:
        self.flush()
        self._kind = index
        self._emit()

    # -- páginas -----------------------------------------------------------------------------------
    @Property(int, notify=shown)
    def pageCount(self) -> int:
        return len(self._pages.pages) if self._pages else 0

    @Property(int, notify=shown)
    def rev(self) -> int:
        return self._rev

    @Property(str, notify=shown)
    def fileName(self) -> str:
        return self.service.file_name(self._project, self._report) if self._report else ""

    def page_image(self, index: int, width: int) -> QImage:
        return self._pages.image(index, width)

    @Slot()
    def savePdf(self) -> None:
        self.flush()
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar el informe", self.fileName, "PDF (*.pdf)")
        if path:
            self._write(path, lambda: self._pages.pdf(Path(self.fileName).stem))

    @Slot()
    def saveHtml(self) -> None:
        self.flush()
        name = str(Path(self.fileName).with_suffix(".html"))
        path, _filter = QFileDialog.getSaveFileName(None, "Descargar como HTML", name, "HTML (*.html)")
        if path:
            self._write(path, self._html)

    def _html(self) -> bytes:
        from academic_core.application.report_html import data_uri, render
        blocks, toc = self.service.document(self._project, self._report)

        def picture(ref: str) -> str:
            image = self._picture(ref)
            return "" if image.isNull() else data_uri("image/png", _png(image))
        return render(self._report, blocks, toc, picture, Path(self.fileName).stem).encode()

    def _write(self, path: str, make) -> None:
        self._told(lambda: self.service._write(path, make()), f"Guardado {Path(path).name}")

    def _told(self, fn, said: str) -> bool:
        """Sin volver a leer nada: solo dice cómo ha ido."""
        try:
            fn()
        except FormError as exc:
            self.said.emit(str(exc))
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            self.said.emit(f"No se pudo guardar. {self.errorMessage}".strip())
        else:
            self.said.emit(said)
            return True
        return False

    # -- diseño --------------------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def designs(self) -> list[dict]:
        if self._report is None:
            return []
        return [{"id": d.id, "name": d.name, "origin": d.origin, "own": d.own, "on": d.id == self._report.design,
                 "color": d.style["hcol"], "cover": d.style["cover"]} for d in self.service.designs().values()]

    @Property("QVariantMap", notify=changed)
    def design(self) -> dict:
        if self._report is None:
            return {}
        d = self.service.designs().get(self._report.design)
        return {"name": d.name if d else "Propio", "note": d.note if d else "El diseño se ha borrado; el informe "
                "conserva sus valores.", "changed": self.service.changed_style(self._report), "known": d is not None}

    @Property("QVariantMap", notify=changed)
    def style(self) -> dict:
        return _own(self._report.style) if self._report else {}

    @Property("QVariantMap", constant=True)
    def choices(self) -> dict:
        return {"fonts": [{"id": k, "name": v[0]} for k, v in R.FONTS.items()],
                "colors": list(R.SWATCHES),
                "ink": {k: R.INK[k] for k in ("paper", "text", "foot", "box", "box_line")}}

    @Property("QVariantMap", notify=changed)
    def options(self) -> dict:
        r = self._report
        return {"lang": r.lang, "cover": r.cover, "toc": r.toc, "toc2": r.toc2, "box_on": r.box_on,
                "like_statement": r.like_statement} if r else {}

    @Slot(str, bool)
    def setOption(self, key: str, on: bool) -> None:
        if key in ("cover", "toc", "toc2", "box_on", "like_statement"):
            self._change(lambda: setattr(self._report, key, on))

    @Slot(str)
    def setLang(self, lang: str) -> None:
        self._change(lambda: self.service.set_lang(self._report, lang))

    @Slot(str)
    def useDesign(self, design_id: str) -> None:
        self._change(lambda: self.service.use_design(self._report, design_id))

    @Slot(str, "QVariant")
    def setStyle(self, key: str, value) -> None:
        values = dict(zip(("mt", "ms", "mb"), R.MARGINS[value])) if key == "margin" else {key: value}
        self._change(lambda: self.service.set_style(self._report, **values))

    @Slot(str, result=bool)
    def saveDesign(self, name: str) -> bool:
        return self._change(lambda: self.service.save_design(self._report, name),
                            f"Guardado como «{' '.join(name.split())}». Sale en todos los proyectos", quiet=True)

    @Slot(str)
    def deleteDesign(self, design_id: str) -> None:
        self._change(lambda: self.service.delete_design(design_id), "Diseño borrado")

    @Slot()
    def exportDesign(self) -> None:
        name = (R.ascii_name(self.design["name"]) or "diseno").lower()
        path, _filter = QFileDialog.getSaveFileName(None, "Exportar el diseño", f"{name}.academiccore-diseno.json",
                                                    "Diseño (*.json)")
        if path:
            self._told(lambda: self.service.export_design(self._report, path), f"Guardado {Path(path).name}")

    @Slot()
    def importDesign(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Importar un diseño", "", "Diseño (*.json)")
        if path:
            self.import_design(path)

    def import_design(self, path: str) -> None:
        bad: list[str] = []
        if self._change(lambda: bad.extend(self.service.import_design(self._report, path))):
            self.said.emit("Diseño importado" + (f". {count(len(bad), 'valor no valía', 'valores no valían')} y se ha"
                           f"{'' if len(bad) == 1 else 'n'} dejado como en la base" if bad else ""))

    # -- portada, cabecera y pie -----------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def meta(self) -> dict:
        return {**dict.fromkeys(R.META, ""), **self._report.meta, "box": self._report.box} if self._report else {}

    @Slot(str, str)
    def typeMeta(self, key: str, text: str) -> None:
        if key == "box":
            self._type(lambda: setattr(self._report, "box", text))
        elif key in R.META:
            self._type(lambda: self._report.meta.__setitem__(key, text))

    @Slot()
    def fillBox(self) -> None:
        self._change(lambda: self.service.fill_box(self._project, self._report))

    # -- contenido -------------------------------------------------------------------------------------
    def _part(self, p: R.Part) -> dict:
        name = {"foto": "Foto", "vídeo": "Vídeo"}.get(p.need, PART_NAMES[p.kind])
        file = next((f for f in self._files if f.id == p.file), None)
        missing = ""
        if p.need and file is None:
            what = {"gráfica": "la gráfica", "foto": "la foto", "vídeo": "un fotograma del vídeo"}[p.need]
            missing = (f"Falta: sube {what} a los archivos del proyecto y elígela aquí. Hasta entonces sale un recuadro "
                       "rojo." if p.need != "vídeo" else
                       f"Falta: sube {what} a los archivos del proyecto y elígelo aquí. Hasta entonces sale un recuadro rojo.")
        elif p.kind in ("fig", "code") and file is None:
            missing = "El archivo ya no está en el proyecto: elige otro."
        reading = {"full": "Columnas y primera columna leídas del enunciado: compruébalas con el PDF.",
                   "partial": "Columnas leídas a medias del PDF: revisa nombres y unidades.",
                   "none": "No se ha podido leer la tabla del PDF: escribe las columnas.",
                   compare_table.MARK: "Escribe tu medida y la diferencia se calcula sola. Un número sin unidad se toma en la de la teoría."}.get(p.read, "")
        return {"id": p.id, "kind": p.kind, "name": name + (f" · {p.origin}" if p.origin and p.kind != "h2" else ""),
                "text": p.text, "file": p.file if file else 0, "caption": p.caption, "ask": p.ask, "refs": list(p.refs),
                "equations": list(p.equations), "missing": missing, "pending": bool(p.need),
                "picture": f"image://report/file/{p.file}/0" if file and p.kind == "fig" else "",
                "head": [{"name": n, "unit": u} for n, u in p.head], "rows": [str(r) for r in p.rows],
                "cells": {k: str(v) for k, v in p.cells.items()}, "reading": reading, "compare": compare_table.intact(p), "warn": p.read in ("partial", "none")}

    @Property("QVariantList", notify=changed)
    def sections(self) -> list[dict]:
        if self._report is None:
            return []
        text, out = R.TEXTS[self._report.lang], []
        for s in self._report.sections:
            if s.kind == "eng":
                name = "Informe del motor · " + (self._report.circuit[2] if tuple(self._report.circuit) in self._circuits
                                                 else "sin circuito")
            else:
                name = s.title if s.kind == "cus" else text[s.kind]
            note = f"enunciado {s.origin}" if s.origin else count(len(s.parts), "bloque") if s.kind == "cus" else ""
            out.append({"id": s.id, "kind": s.kind, "name": name, "title": s.title, "note": note, "on": s.on,
                        "open": s.id == self._open, "parts": [self._part(p) for p in s.parts] if s.id == self._open else []})
        return out

    @Property("QVariantList", notify=changed)
    def addable(self) -> list[dict]:
        if self._report is None:
            return []
        have = {s.kind for s in self._report.sections}
        return [{"id": k, "name": v} for k, v in rp.ADDABLE.items() if k not in have and (k != "eng" or self._circuits)]

    @Property("QVariantList", notify=changed)
    def images(self) -> list[dict]:
        return [{"id": f.id, "name": f.name} for f in self._files if f.kind == "img"]

    @Property("QVariantList", notify=changed)
    def codes(self) -> list[dict]:
        return [{"id": f.id, "name": f.name} for f in self._files if f.kind in ("code", "data")]

    def _at(self, section_id: str) -> int:
        return next(i for i, s in enumerate(self._report.sections) if s.id == section_id)

    def _find(self, section_id: str, part_id: str) -> tuple[list, int]:
        parts = self._report.sections[self._at(section_id)].parts
        return parts, next(i for i, p in enumerate(parts) if p.id == part_id)

    @Slot(str)
    def openSection(self, section_id: str) -> None:
        self.flush()
        self._open = "" if section_id == self._open else section_id
        self.changed.emit()

    @Slot(str)
    def openOrigin(self, number: str) -> None:
        """La sección donde se contesta la pregunta ``number``."""
        found = next((s.id for s in self._report.sections for p in s.parts if p.kind == "h2" and p.origin == number), "")
        if not found:
            self.said.emit(f"{number} no está en el informe")
        elif found != self._open:
            self.openSection(found)

    @Slot(str, bool)
    def showSection(self, section_id: str, on: bool) -> None:
        self._change(lambda: setattr(self._report.sections[self._at(section_id)], "on", on))

    @Slot(str, int)
    def moveSection(self, section_id: str, step: int) -> None:
        self._change(lambda: self.service.move(self._report.sections, self._at(section_id), step))

    @Slot(str)
    def removeSection(self, section_id: str) -> None:
        self._change(lambda: self._report.sections.pop(self._at(section_id)))

    @Slot(str)
    def addSection(self, kind: str) -> None:
        def work():
            self._open = self._report.sections[self.service.add_section(self._report, kind)].id
        self._change(work)

    @Slot(str, str)
    def typeTitle(self, section_id: str, text: str) -> None:
        self._type(lambda: setattr(self._report.sections[self._at(section_id)], "title", text))

    @Slot(str, str)
    def addPart(self, section_id: str, kind: str) -> None:
        self._change(lambda: self.service.add_part(self._project, self._report, self._at(section_id), kind))

    @Slot(str, str, int)
    def movePart(self, section_id: str, part_id: str, step: int) -> None:
        self._change(lambda: self.service.move(*self._find(section_id, part_id), step))

    @Slot(str, str)
    def removePart(self, section_id: str, part_id: str) -> None:
        def work():
            parts, at = self._find(section_id, part_id)
            parts.pop(at)
        self._change(work)

    @Slot(str, str, str, str)
    def typePart(self, section_id: str, part_id: str, key: str, text: str) -> None:
        if key in ("text", "caption"):
            parts, at = self._find(section_id, part_id)
            self._type(lambda: setattr(parts[at], key, text))

    @Slot(str, str, int)
    def pickFile(self, section_id: str, part_id: str, file_id: int) -> None:
        parts, at = self._find(section_id, part_id)
        self._change(lambda: setattr(parts[at], "file", file_id))

    @Slot(str, str, int, int, str)
    def typeCell(self, section_id: str, part_id: str, row: int, column: int, text: str) -> None:
        """Fila −2: nombre de la columna; −1: su unidad; columna 0: la primera de cada fila."""
        parts, at = self._find(section_id, part_id)
        p = parts[at]

        def work():
            if row < 0:
                p.head[column][row + 2] = text
            elif column == 0:
                p.rows[row] = text
            elif text:
                p.cells[f"{row},{column}"] = text
            else:
                p.cells.pop(f"{row},{column}", None)
            if row >= 0 and column and compare_table.intact(p):
                compare_table.again(p)
        self._type(work)
        if row >= 0 and column and compare_table.intact(p):
            self.changed.emit()                              # la diferencia, a la vista

    @Slot(str, str, bool)
    def growTable(self, section_id: str, part_id: str, row: bool) -> None:
        parts, at = self._find(section_id, part_id)
        self._change(lambda: parts[at].rows.append("") if row else parts[at].head.append(["", ""]))

    @Slot(str, str, bool)
    def shrinkTable(self, section_id: str, part_id: str, row: bool) -> None:
        """Quita la última fila o columna, con lo que tenga."""
        parts, at = self._find(section_id, part_id)
        p = parts[at]

        def work():
            rows = p.rows if row else p.head
            if len(rows) < (2 if row else 3):
                raise FormError("La tabla no puede quedarse sin " + ("filas" if row else "columnas"))
            rows.pop()
            gone = str(len(rows))
            p.cells = {k: v for k, v in p.cells.items() if k.split(",")[0 if row else 1] != gone}
        self._change(work)

    # -- teoría, simulación y medida -------------------------------------------------------------------
    @Slot()
    def askCompare(self) -> None:  # noqa: N802
        """Busca de dónde se puede traer: lo que hay en las pantallas y las sesiones guardadas en el proyecto."""
        self._found = {}
        lab, sim = (getattr(self, k, None) for k in ("lab", "sim"))
        if lab is not None and lab._entries:
            self._found["lab"] = ("Laboratorio virtual: lo anotado ahora", compare_table.of_session(lab._entries))
        if sim is not None and not sim._run.error and (rows := compare_table.of_run(sim._run.kind, sim._run.data)):
            self._found["sim"] = (f"Simular y medir: {sim.view['name']}", rows)

        bad = []
        try:
            for f in self.service.lab_files(self._project):
                try:
                    self._found[f"file:{f.id}"] = (f"Archivo del proyecto: {f.name}", self.service.lab_rows(self._project, f.id))
                except FormError as exc:                      # uno estropeado no esconde los demás
                    bad.append(str(exc))
        except Exception as exc:  # frontera con la interfaz
            bad.append(f"No se han podido leer los archivos del proyecto: {exc}")
        self._found_bad = ". ".join(bad)                    # sin `_try`: rehace la pantalla y se llevaría el diálogo
        self.compareChanged.emit()

    @Property(str, notify=compareChanged)
    def compareError(self) -> str:  # noqa: N802
        return self._found_bad

    @Property("QVariantList", notify=compareChanged)
    def compareFrom(self) -> list[dict]:  # noqa: N802
        return [{"id": k, "name": name, "rows": [{"name": r.name, "said": " · ".join(f"{w} {v}" for w, v in (("teoría", r.theory), ("simulación", r.simulated), ("medida", r.measured)) if v)}
                                                 for r in rows]} for k, (name, rows) in self._found.items()]

    @Slot(str, str, str, "QVariantList", result=bool)
    def compare(self, section_id: str, part_id: str, source: str, names: list) -> bool:
        rows = [r for r in self._found.get(source, ("", []))[1] if r.name in names]
        return self._change(lambda: self.service.compare(self._report, self._at(section_id), part_id, rows), quiet=True)

    # -- informe del motor y bibliografía ------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def circuits(self) -> list[dict]:
        many = len({c[1] for c in self._circuits}) > 1
        return [{"id": n, "name": c[2] + (f" ({c[1]})" if many else "") + (" · digital" if c[0] == "digital" else ""),
                 "spice": c[0] == "circuits"} for n, c in enumerate(self._circuits)]

    @Property(int, notify=changed)
    def engineCircuit(self) -> int:
        chosen = tuple(self._report.circuit) if self._report else ()
        return self._circuits.index(chosen) if chosen in self._circuits else -1

    @Property("QVariantList", notify=changed)
    def engineOptions(self) -> list[dict]:
        if self._report is None:
            return []
        digital = self._report.circuit[:1] == ["digital"]
        return [{"id": k, "name": v, "on": bool(self._report.engine.get(k))} for k, v in rp.OPTIONS.items()
                if k == "scheme" or not digital]

    @Slot(int)
    def chooseEngine(self, index: int) -> None:
        self._change(lambda: setattr(self._report, "circuit", list(self._circuits[index]) if index >= 0 else []))

    @Slot(str, bool)
    def setEngine(self, key: str, on: bool) -> None:
        if key in rp.OPTIONS:
            self._change(lambda: self._report.engine.__setitem__(key, on))

    @Property(str, notify=changed)
    def bibliography(self) -> str:
        return "\n".join(self._report.bibliography) if self._report else ""

    @Slot(str)
    def typeBibliography(self, text: str) -> None:
        self._type(lambda: setattr(self._report, "bibliography", text.split("\n")))

    # -- lo que piden -----------------------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def pdfs(self) -> list[dict]:
        return [{"id": f.id, "name": f.name} for f in self._files if f.kind == "pdf"]

    @Property("QVariantMap", notify=shown)
    def statement(self) -> dict:
        r = self._report
        if r is None or r.statement is None:
            return {}
        q = r.statement.reading
        rows = self.service.coverage(self._project, r)
        leaves = [state for item, state, _why in rows if not item.kids]
        done = leaves.count("ok")
        pills = []
        if q.format:
            pills.append({"text": q.format, "tone": "accent"})
        if q.max_pages:
            pills.append({"text": f"{self.pageCount} de máx. {q.max_pages} págs.",
                          "tone": "bad" if self.pageCount > q.max_pages else "ok"})
        if q.due:
            pills.append({"text": f"entrega {q.due}" + (f" · {q.where}" if q.where else ""), "tone": "warn"})
        if q.file:
            pills.append({"text": self.fileName, "tone": "mute"})
        return {"source": r.statement.source, "done": done, "total": len(leaves),
                "share": done / len(leaves) if leaves else 0, "pills": pills, "include": " · ".join(q.include),
                "tables": bool(self.service.tables(r)), "built": any(s.from_statement for s in r.sections),
                "labelled": q.mode == "etiquetas", "file": r.statement.file}

    @Property("QVariantList", notify=shown)
    def asked(self) -> list[dict]:
        r = self._report
        if r is None or r.statement is None:
            return []
        out = []
        for item, state, why in self.service.coverage(self._project, r):
            mark, tone = STATES[state]
            tags = [{"text": t, "tone": "mute" if t == "opcional" else "warn" if t.startswith("antes") else "accent"}
                    for t in item.tags]
            if item.home:
                tags.append({"text": "se puede hacer en casa", "tone": "accent"})
            if item.refs:
                tags.append({"text": f"usa {', '.join(item.refs)}", "tone": "mute"})
            link = r.statement.links.get(item.id)
            out.append({"id": item.id, "number": item.number, "text": item.text, "level": item.level, "mark": mark,
                        "tone": tone, "tags": tags, "linkable": not link and not (item.kids and item.level == 1),
                        "section": link[0] if link and r.section(link[0]) else "",
                        "why": ("" if item.head else " · ".join(S.KIND_NAMES[k] for k in item.kinds) + " — ") + why})
        return out

    @Property("QVariantList", notify=changed)
    def places(self) -> list[dict]:
        """Las secciones y subapartados a los que se puede enlazar lo que piden."""
        out = []
        for s in self._report.sections if self._report else ():
            if s.kind == "cus":
                out.append({"id": f"{s.id}|", "name": s.title})
                out += [{"id": f"{s.id}|{p.id}", "name": f"   ↳ {p.text}"} for p in s.parts if p.kind == "h2"]
        return out

    def _read_said(self, q: S.Reading) -> str:
        if q.mode == "etiquetas":
            got = f"{sum(i.level == 2 for i in q.items)} preguntas en {count(len(q.top()), 'bloque')}"
        else:
            got = count(len(q.items), "apartado")
        return "Leído: " + ", ".join([got] + ([f"máx. {q.max_pages} páginas"] if q.max_pages else [])
                                     + ([f"entrega {q.due}"] if q.due else [])) \
            + ". Revisa la lista: la lectura es automática y puede fallar"

    def _statement(self, fn) -> bool:
        got: list[S.Reading] = []
        ok = self._change(lambda: got.append(fn()), quiet=True)
        self.said.emit(self._read_said(got[0]) if ok else self._form_error)
        return ok

    @Slot()
    def chooseStatement(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Enunciado de la práctica", "", "PDF (*.pdf)")
        if path:
            self.add_statement(path)

    def add_statement(self, path: str) -> bool:
        return self._statement(lambda: self.service.add_statement(self._project, self._report, path))

    @Slot(int)
    def readStatement(self, file_id: int) -> None:
        self._statement(lambda: self.service.read_statement(self._project, self._report, file_id))

    @Slot(str, result=bool)
    def pasteStatement(self, text: str) -> bool:
        return self._statement(lambda: self.service.set_statement(self._report, "texto pegado", text))

    @Slot()
    def dropStatement(self) -> None:
        self._change(lambda: self.service.drop_statement(self._report), "Enunciado quitado; las secciones se quedan")

    @Slot(str, str)
    def link(self, item_id: str, place: str) -> None:
        section, _bar, part = place.partition("|")
        self._change(lambda: self.service.link(self._report, item_id, section, part))

    @Slot()
    def buildFromStatement(self) -> None:
        got: list[tuple] = []
        if self._change(lambda: got.append(self.service.build_from_statement(self._project, self._report))):
            sections, parts, checks = got[0]
            self.said.emit(f"Añadidas {count(sections, 'sección', 'secciones')} y {count(parts, 'subapartado')}; "
                           f"{count(checks, 'punto nuevo', 'puntos nuevos')} en la checklist del proyecto"
                           if any(got[0]) else "Ya estaba todo enlazado")

    @Slot()
    def saveMeasures(self) -> None:
        self.flush()
        path, _filter = QFileDialog.getSaveFileName(None, "Hoja de medidas", "hoja_medidas.csv", "CSV (*.csv)")
        if path:
            self._told(lambda: self.service.save_measures(self._report, path), f"Guardado {Path(path).name}")

    # -- preparar la sesión --------------------------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def session(self) -> dict:
        r = self._report
        if r is None or r.statement is None or r.statement.reading.mode != "etiquetas":
            return {}
        st, q, today = r.statement, r.statement.reading, self.today()
        plan, total, optional = [], 0, 0
        for g in q.top():
            opt, mins = "opcional" in g.tags, S.minutes(g)
            total, optional = (total, optional + mins) if opt else (total + mins, optional)
            plan.append({"block": S.short_title(g), "questions": self.service.span(q, g), "optional": opt,
                         "time": "antes" if "antes de la sesión" in g.tags else f"{mins} min" if mins else "—",
                         "when": "opcional" if opt else next((t for t in g.tags if t.startswith("sesión")), "")})
        tasks = {t.id: t for t in self.core.projects.tasks(self._project)}
        mine = [tasks[row[0]] for row in st.tasks.values() if row[0] in tasks]
        return {"plan": plan, "total": (f"En el laboratorio: {total} min" + (f" + {optional} min opcionales" if optional else "")
                                        + ".") if total else "",
                "days": [{"name": s, "day": date.fromisoformat(st.sessions[s]).strftime("%d/%m/%Y")
                          if st.sessions.get(s) else ""} for s in self.service.sessions(q)],
                "tasks": [{"title": t.title, "day": so.short_day(t.day, today) if t.day else "sin fecha",
                           "dated": t.day is not None} for t in mine],
                "material": [{"text": f"Datasheet: {name}" if kind == "datasheet" else name, "on": name in st.have,
                              "search": name if kind == "datasheet" else "", "name": name} for name, kind in q.material],
                "warnings": q.warnings, "links": [{"url": u, "text": u.split("://", 1)[1]} for u in q.urls],
                "equations": [{"number": n, "page": p} for n, p in q.equations.items()]}

    @Slot(str, str)
    def setSession(self, session: str, day: str) -> None:
        self._change(lambda: self.service.set_session(self._project, self._report, session, day, self.today()))

    @Slot(str, bool)
    def haveMaterial(self, name: str, on: bool) -> None:
        st = self._report.statement
        self._change(lambda: setattr(st, "have", [x for x in st.have if x != name] + ([name] if on else [])))

    @Slot(str)
    def searchDatasheet(self, name: str) -> None:
        QDesktopServices.openUrl(QUrl(DATASHEETS + bytes(QUrl.toPercentEncoding(f"{name} datasheet")).decode()))

    @Slot(str)
    def openLink(self, url: str) -> None:
        if url.startswith(("https://", "http://")):
            QDesktopServices.openUrl(QUrl(url))

    @Slot(str)
    def openEquation(self, number: str) -> None:
        """Abre el PDF del enunciado en su página, si está en los archivos."""
        st = self._report.statement
        page = st.reading.equations.get(number) if st else None
        if page and st.file and any(f.id == st.file for f in self._files):
            self.openProject()
            self.nav.go("projects/files")
            self.nav.fileRequested.emit(st.file, page - 1)
        else:
            self.said.emit(f"La ec. ({number}) está en la página {page} del enunciado" if page
                           else f"No sé en qué página está la ec. ({number})")

    # -- paso a paso ------------------------------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def spiceCircuits(self) -> list[dict]:
        return [c for c in self.circuits if c["spice"]]

    @Property(int, notify=changed)
    def circuit(self) -> int:
        return self._circuits.index(self._circuit) if self._circuit else -1

    @Slot(int)
    def chooseCircuit(self, index: int) -> None:
        self._circuit, self._params, self._frame = self._circuits[index], {}, 0
        self._emit()

    def _model(self):
        return self.core.engineering.repo.load_circuit(*self._circuit[1:])

    def _fields(self) -> list[dict]:
        """Lo que el modo necesita además del circuito."""
        c = self._model()
        kinds = {x.ref: x.type.upper() for x in c.components}
        nets = sorted(c.nets)
        ground = "0" if "0" in nets else nets[0] if nets else ""
        other = next((n for n in reversed(nets) if n != ground), ground)

        def text(key, label, value):
            return {"key": key, "label": label, "value": self._params.get(key, value), "options": []}

        def pick(key, label, options, value):
            return {**text(key, label, value), "options": [{"id": o, "name": o} for o in options]}
        if self._mode in ("fasores", "pequena_senal"):
            return [text("f", "Frecuencia", "1 kHz")]
        initial = [text(f"c:{r}", f"{r} (condición inicial)", "0 V" if k == "C" else "0 A")
                   for r, k in kinds.items() if k in ("C", "L")]
        if self._mode in ("transitorio", "conmutacion", "laplace_simbolico", "laplace"):
            return initial + ([text("s", "s (real)", "8")] if self._mode == "laplace" else [])
        if self._mode == "thevenin":
            return [pick("polo_a", "Terminal +", nets, other), pick("polo_b", "Terminal −", nets, ground)]
        if self._mode == "dos_puertos":
            return [pick("a1", "Puerto 1 +", nets, next((n for n in nets if n != ground), ground)),
                    pick("b1", "Puerto 1 −", nets, ground), pick("a2", "Puerto 2 +", nets, other),
                    pick("b2", "Puerto 2 −", nets, ground), text("f", "Frecuencia", "1 kHz"),
                    pick("parametros", "Parámetros", ("z", "y", "h", "g", "abcd"), "z")]
        if self._mode == "diodo_tramos":
            return [pick(f"s:{r}", r, ("ON", "OFF", "Vγ"), "ON") for r, k in kinds.items() if k == "D"]
        return []

    def _compute_steps(self) -> None:
        """Los pasos y sus dibujos, si ha cambiado el circuito, el modo o sus datos."""
        key = (self._circuit, self._mode, tuple(sorted(self._params.items())))
        if key == self._steps_for:
            return
        self._steps_for, self._steps, self._frames, self._steps_error = key, (), [], ""
        if self._circuit is None:
            return
        try:
            given = {f["key"]: f["value"] for f in self._fields()}
            params = {k: v for k, v in given.items() if ":" not in k}
            for prefix, name in (("c:", "condiciones"), ("s:", "estados")):
                if some := {k[2:]: v for k, v in given.items() if k.startswith(prefix) and v.strip()}:
                    params[name] = some
            steps = tuple(D.pasos(self._model(), self._mode, **params))
            from . import exporta_pasos as X
            self._frames = X.fotogramas(steps)
            self._steps = steps
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            self._steps_error = str(exc) if isinstance(exc, ValueError) else self.errorMessage
        self._frame = min(self._frame, max(0, len(self._steps) - 1))

    @Property("QVariantList", constant=True)
    def modes(self) -> list[dict]:
        return [{"id": k, "name": v} for k, v in MODES.items()]

    @Property("QVariantMap", notify=stepsChanged)
    def steps(self) -> dict:
        """Lo elegido y lo que sale; ``frames`` va aparte."""
        from .exporta_pasos import duraciones_ms, ffmpeg
        total = sum(duraciones_ms(self._steps, SPEEDS[self._speed]))
        return {"mode": self._mode, "legend": D.LEYENDAS[self._mode], "error": self._steps_error,
                "fields": self._fields() if self._circuit and self._kind == 1 else [], "format": self._format,
                "speed": self._speed, "frame": self._frame, "count": len(self._steps),
                "seconds": f"{total / 1000:.2f}".replace(".", ",") + " s", "ffmpeg": ffmpeg() is not None}

    @Property("QVariantList", notify=stepsChanged)
    def frames(self) -> list[dict]:
        from .exporta_pasos import duraciones_ms
        return [{"title": s.titulo, "rule": s.regla, "text": s.descripcion, "ms": ms,
                 "picture": f"image://report/step/{n}/{abs(hash(self._steps_for))}"}
                for n, (s, ms) in enumerate(zip(self._steps, duraciones_ms(self._steps, SPEEDS[self._speed])))]

    def step_image(self, index: int) -> QImage:
        return self._frames[index]

    @Slot(str)
    def chooseMode(self, mode: str) -> None:
        if mode in MODES:
            self._mode, self._params, self._frame = mode, {}, 0
            self._compute_steps()
            self.stepsChanged.emit()

    @Slot(str, str)
    def setParam(self, key: str, value: str) -> None:
        self._params[key] = value
        self._compute_steps()
        self.stepsChanged.emit()

    @Slot(str, int)
    def setStep(self, key: str, value: int) -> None:
        if key in ("frame", "format", "speed"):
            setattr(self, f"_{key}", value)
            self.stepsChanged.emit()

    @Slot()
    def saveSteps(self) -> None:
        kind = STEP_FORMATS[self._format]
        name = f"{R.ascii_name('_'.join(self._circuit[2].split())) or 'circuito'}_{self._mode}.{kind}"
        path, _filter = QFileDialog.getSaveFileName(None, "Exportar el paso a paso", name, f"{kind.upper()} (*.{kind})")
        if path:
            self.save_steps(path if Path(path).suffix.lower() == f".{kind}" else f"{path}.{kind}", kind != "svg")

    def save_steps(self, path: str, confirmed: bool) -> None:
        """``confirmed``: de una serie, el diálogo solo pregunta por ``x.svg``, no por ``x_00.svg``…"""
        from .exporta_pasos import exporta_pasos
        try:
            made = exporta_pasos(self._steps, path, velocidad=SPEEDS[self._speed], sobrescribir=confirmed)
        except FileExistsError as exc:
            self._pending = path
            self.overwrite.emit(str(exc)[:1].upper() + str(exc)[1:])
        except (ValueError, RuntimeError, OSError) as exc:  # sus mensajes son para el usuario
            self.said.emit(str(exc)[:1].upper() + str(exc)[1:])
        else:
            self.said.emit(f"Guardado {made[0].name}" if len(made) == 1 else
                           f"Guardados {len(made)} ficheros: {made[0].name}…{made[-1].name}")

    @Slot()
    def confirmOverwrite(self) -> None:
        self.save_steps(self._pending, True)

    # -- netlist y materiales ------------------------------------------------------------------------------------------
    @Property(int, notify=changed)
    def variant(self) -> int:
        return self._variant

    @Slot(int)
    def setVariant(self, index: int) -> None:
        self._variant = index
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def netlist(self) -> dict:
        if self._circuit is None or self._kind != 2:
            return {"text": "", "warnings": [], "error": "", "rows": []}
        out = {"text": "", "warnings": [], "error": "", "rows": []}
        try:
            out["text"], out["warnings"] = self.service.netlist(self._circuit, rp.VARIANTS[self._variant])
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            out["error"] = str(exc) if isinstance(exc, ValueError) else self.errorMessage
        try:
            out["rows"] = [{"kind": r.tipo, "value": r.valor or "—", "unit": r.unidad or "—", "count": r.cantidad,
                            "refs": ", ".join(r.referencias)} for r in self.service.materials(self._circuit)]
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            out["error"] = out["error"] or self.errorMessage
        return out

    @Slot(bool)
    def saveNetlist(self, materials: bool) -> None:
        base = R.ascii_name("_".join(self._circuit[2].split())) or "circuito"
        name, kind = (f"{base}_materiales.csv", "CSV (*.csv)") if materials else (f"{base}.cir", "Netlist (*.cir)")
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar", name, kind)
        if path and materials:
            self._told(lambda: self.service.save_materials(self._circuit, path), f"Guardado {Path(path).name}")
        elif path:
            self._told(lambda: self.service.save_netlist(self._circuit, rp.VARIANTS[self._variant], path),
                       f"Guardado {Path(path).name}")

    # -- desde Proyectos ----------------------------------------------------------------------------------------------------
    @Slot(int, result=bool)
    def useFile(self, file_id: int) -> bool:
        """«Usar en el informe» de un archivo del proyecto abierto."""
        self.refresh()
        where: list[str] = []
        if self._change(lambda: where.append(self.service.use_file(self._project, self._report, file_id))):
            self.said.emit(f"Puesto en el informe, en «{where[0]}»")
            return True
        return False


def _png(image: QImage) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def _trim(image: QImage, margin: int = 24) -> QImage:
    """Quita el borde vacío del dibujo, que es claro; los puntos de la rejilla no cuentan."""
    small = image.scaledToWidth(200, Qt.TransformationMode.SmoothTransformation)
    xs, ys = set(), set()
    for y in range(small.height()):
        for x in range(small.width()):
            if qGray(small.pixel(x, y)) < EMPTY_GRAY:
                xs.add(x)
                ys.add(y)
    if not xs:
        return image
    k = image.width() / small.width()
    left, top = max(0, int((min(xs) - 1) * k) - margin), max(0, int((min(ys) - 1) * k) - margin)
    right = min(image.width(), int((max(xs) + 2) * k) + margin)
    return image.copy(left, top, right - left, min(image.height(), int((max(ys) + 2) * k) + margin) - top)


class ReportPictures(QQuickImageProvider):
    """``image://report/page/<n>/<revisión>``, ``…/step/<n>/<…>`` y ``…/file/<id>/0``."""

    def __init__(self, report: ReportsBridge) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.report = report

    def requestImage(self, address: str, size: QSize, wanted: QSize) -> QImage:  # noqa: N802 - Qt override
        kind, number, _rev = address.split("/")
        try:
            if kind == "page":
                image = self.report.page_image(int(number), wanted.width() if wanted.width() > 0 else R.PAGE[0])
            elif kind == "step":
                image = self.report.step_image(int(number))
                if wanted.width() > 0:
                    image = image.scaledToWidth(wanted.width(), Qt.TransformationMode.SmoothTransformation)
            else:
                image = self.report._picture(f"file:{number}")
        except Exception:  # noqa: BLE001 - la página ya no existe o el contenido falta: se queda el hueco
            image = QImage()
        if image.isNull():
            image = QImage(1, 1, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image
