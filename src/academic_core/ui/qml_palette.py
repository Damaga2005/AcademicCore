# SPDX-License-Identifier: MIT
"""UI-18: puente de la paleta Ctrl+K (``qml/Finder.qml``)."""

from __future__ import annotations

from datetime import date
from html import escape

from PySide6.QtCore import Property, QObject, Signal, Slot

from academic_core.application import palette as P
from academic_core.application.app_settings import AppSettings
from academic_core.application.circuit_examples import TITLES as CIRCUITS
from academic_core.application.statement_where import where

from . import lab_sections, routes, state_store
from .qml_bridge import Bridge

#: lo que se puede hacer desde aquí: (título, dónde, clave de Nav, también por…)
ACTIONS = (
    ("Nuevo proyecto", "Proyectos", "do:projects|new", "crear"),
    ("Exportar informe de práctica", "Proyectos › Informes y exportación", "do:reports|0", "pdf html markdown latex word"),
    ("Exportar el paso a paso (SVG, PDF, GIF, MP4)", "Proyectos › Informes y exportación", "do:reports|1", "animacion video"),
    ("Exportar netlist SPICE y lista de materiales", "Proyectos › Informes y exportación", "do:reports|2", "bom csv ngspice"),
    ("Dibujar un circuito nuevo", "Circuitos › Resolver", "do:engineering/circuits|blank", "crear esquema netlist en blanco"),
    ("Repasar los errores de hoy", "Practicar › Cuaderno de errores", "do:errors|today", "repaso fallos"),
    ("Importar el calendario académico", "Calendario", "do:calendar|setup", "pdf festivos horario"),
    ("Importar actividades de Atenea (.ics)", "Calendario", "do:calendar|ics", "moodle entregas"),
)
AERO = ("Órbitas", "Maniobras y lanzamiento", "Cobertura y visibilidad", "Balance de enlace")


def places(nav) -> list[P.Entry]:
    """Las secciones de la barra lateral; las de una asignatura o un proyecto, solo si hay uno abierto."""
    out = []
    for key, label, ids in routes.RAIL:
        out.append(P.Entry(P.PLACE, label, P.AREA, ids[0], "sección", key))
        for i in ids[1:]:
            if i in ("library/subject", "library/year", "practice/exercise"):  # hay que decir cuál
                continue
            where = label
            if i.startswith("learn/subject/"):
                where = nav.subjectName if nav.subjectId else ""
            elif i.startswith("projects/"):
                where = nav.projectName if nav.projectId else ""
            if where:
                out.append(P.Entry(P.PLACE, routes.rail_route(i).label, where, i, "sección", own=True))
    out += [P.Entry(P.PLACE, name, "Circuitos › Resolver", f"do:engineering/circuits|example|{key}", "circuito típico", "ejemplo", own=True)
            for key, name in CIRCUITS.items()]
    return out + [P.Entry(P.PLACE, name, "Laboratorios › Aeroespacial", f"do:engineering/aerospace|{n}", "sección", "espacio satélite", own=True)
                  for n, name in enumerate(AERO)]


def parts() -> list[P.Entry]:
    """Las secciones de dentro de los laboratorios, y las operaciones de Matemáticas y Física, que van con las calculadoras."""
    return [P.Entry(P.CALCULATOR if s.kind == "operación" else P.PLACE, s.title, s.where, f"part:{s.key}", s.kind, s.words, own=s.kind != "operación") for s in lab_sections.sections().values()]


class PaletteBridge(Bridge):
    changed = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.nav, self.core = nav, nav.core
        self._open = False
        self._query = ""
        self._items: list[P.Entry] = []
        self._calculators: list[P.Entry] = []
        self._rows: list[tuple[str, P.Entry]] = []
        self._reader = Bridge(self)                         # lee el enunciado aparte: escribir no se para
        self._read: tuple[str, list[P.Entry]] = ("", [])    # lo escrito que ya se ha leído, y dónde se resuelve
        self._ocr_note = ""

    @Property(bool, notify=changed)
    def isOpen(self) -> bool:
        return self._open

    @Slot()
    def toggle(self) -> None:
        if self._open:
            self.close()
            return
        self.clearError()
        if not self._calculators:
            self.run(self._store, lambda: [*parts(), *P.calculators(), *P.digital_calculators(), *P.in_the_engine("")])
        self._open, self._query = True, ""
        self._items = [P.Entry(P.ACTION, t, s, go, "acción", words) for t, s, go, words in ACTIONS] + places(self.nav)
        try:
            names = P.subject_names(self.core) if self.core is not None else {}
            for source in P.SOURCES if self.core is not None else ():
                self._add(source, names)
        except Exception as exc:  # frontera con la interfaz: quedan las acciones y las secciones
            self._show(exc)
        self._find()

    def _add(self, source, names: dict[str, str]) -> None:
        try:
            self._items += source(self.core, names, date.today())
        except Exception as exc:  # frontera con la interfaz: lo demás se sigue encontrando
            self._show(exc)

    @Slot()
    def close(self) -> None:
        if self._open:
            self._open, self._items, self._rows = False, [], []
            self.changed.emit()

    def _store(self, found: list[P.Entry]) -> None:
        self._calculators = found
        if self._open:
            self._find()

    @Property(str, notify=changed)
    def query(self) -> str:
        return self._query

    @Property(str, notify=changed)
    def ocrNote(self) -> str:  # noqa: N802
        return self._ocr_note

    @Slot(str)
    def search(self, text: str) -> None:
        if text != self._query and self._open:
            self._query = text
            self._ocr_note = ""
            self._find()

    @Slot()
    def fromPhoto(self) -> None:  # noqa: N802
        from PySide6.QtWidgets import QFileDialog

        path, _f = QFileDialog.getOpenFileName(
            None,
            "Leer enunciado desde foto o PDF",
            "",
            "Imágenes y PDF (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.pdf);;Todos (*)",
        )
        if path:
            self.fromPhotoFile(path)

    @Slot(str)
    def fromPhotoFile(self, path: str) -> None:  # noqa: N802
        from pathlib import Path

        from academic_core.application import statement_ocr as O

        self.clearError()
        try:
            data = Path(path).read_bytes()
            res = O.leer_enunciado_pdf(data) if path.lower().endswith(".pdf") else O.leer_enunciado_imagen(data)
        except Exception as exc:  # noqa: BLE001 — frontera con la interfaz
            self._show(exc)
            return
        line = " ".join(res.texto.split())[:200]
        self._ocr_note = self._format_ocr_note(res)
        self._query = line
        self._read = (line, list(res.entradas))
        self._find()

    @staticmethod
    def _format_ocr_note(res) -> str:
        if res.confianza_media < 85.0 or res.palabras_baja_confianza:
            extra = f" · revisa: {', '.join(res.palabras_baja_confianza[:5])}" if res.palabras_baja_confianza else ""
            return f"OCR ({res.confianza_media:.0f} %, {res.estrategia}){extra}"
        return ""

    @Slot()
    def fromClipboard(self) -> None:  # noqa: N802
        from academic_core.application import statement_ocr as O

        from .qml_clipboard import clipboard_image_png

        self.clearError()
        data = clipboard_image_png()
        if not data:
            self._show(ValueError("No hay ninguna imagen en el portapapeles (usa Win+Shift+S para capturar)."))
            return
        try:
            res = O.leer_enunciado_imagen(data)
        except Exception as exc:  # noqa: BLE001 — frontera con la interfaz
            self._show(exc)
            return
        line = " ".join(res.texto.split())[:200]
        self._ocr_note = self._format_ocr_note(res)
        self._query = line
        self._read = (line, list(res.entradas))
        self._find()

    def _ask_where(self) -> None:
        """Mira si lo escrito es un problema; si mientras se escribe más, se lee otra vez lo último."""
        said = self._query
        if said.strip() and said != self._read[0]:
            self._reader.run(lambda found: self._heard(said, found), where, said)

    def _heard(self, said: str, found: list[P.Entry]) -> None:
        self._read = said, found
        if not self._open:
            return
        if said != self._query:
            self._ask_where()
        elif found:
            self._find()

    def _recents(self) -> list[str]:
        if self.core is None or not AppSettings(self.core.personal).get("recents"):
            return []
        return [r["ref"] for r in state_store.search_recents()]

    def _find(self) -> None:
        items = self._items + self._calculators
        if not self._query.strip():
            self._rows = P.start(items, self._recents())
        else:
            named = P.find(items, self._query)
            solve = self._read[1] if self._read[0] == self._query else []
            found = [*named, *solve] if named else [*solve]                 # lo que se llama así, delante
            if self._calculators and len(self._query.strip()) > 2:       # el índice ya está leído
                found += P.in_the_engine(self._query)
            if self.core is not None and len(self._query.strip()) > 1:
                try:
                    found += P.inside_documents(self.core, self._query)
                except Exception as exc:  # frontera con la interfaz
                    self._show(exc)
            self._rows = [(e.group, e) for e in found]
            self._ask_where()
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def rows(self) -> list[dict]:
        def rich(text: str, group: str) -> str:
            if group == P.SOLVE:                            # no está ahí por cómo se llama: marcar letras sueltas confunde
                return escape(text)
            return "".join(f"<b>{escape(part)}</b>" if on else escape(part) for part, on in P.spans(text, self._query))
        out, before = [], ""
        for group, e in self._rows:
            out.append({"head": P.GROUPS[group] if group != before else "", "title": rich(e.title, group), "note": rich(e.note, group),
                        "plain": f"{e.title}, {e.note}, {e.kind}", "kind": e.kind})
            before = group
        return out

    @Property(str, notify=changed)
    def count(self) -> str:
        n = len(self._rows)
        return "" if not self._query.strip() else f"{n} resultado" + ("" if n == 1 else "s")

    @Slot(int)
    def choose(self, index: int) -> None:
        if not 0 <= index < len(self._rows):
            return
        entry = self._rows[index][1]
        if self.core is not None and AppSettings(self.core.personal).get("recents") and entry.group != P.SOLVE:
            # sin la página: así se reconoce la próxima vez
            ref = "|".join(entry.go.split("|")[:2]) if entry.go.startswith("library:") else entry.go
            state_store.push_search_recent(entry.group, ref, entry.title)
        self.close()
        self.nav.go(entry.go)
