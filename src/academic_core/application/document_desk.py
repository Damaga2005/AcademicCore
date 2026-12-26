# SPDX-License-Identifier: MIT
"""«Documentos»: escribir en Markdown sobre los documentos de ``AuthoringService``, sin tocar lo que no se cambia.

El texto se guarda en un borrador mientras se escribe; una versión solo se crea al pedirla."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from academic_core.application.forms import FormError, text as wanted
from academic_core.application.lab_note import LabNote, blocks
from academic_core.documents import ast as A
from academic_core.documents import dispatch, export, render_docx, render_markdown
from academic_core.documents.markdown_parser import parse_markdown

MAX_FILE = 40 << 20
FORMATS = {"pdf": "PDF (*.pdf)", "docx": "Word (*.docx)", "md": "Markdown (*.md)", "html": "Página web (*.html)", "tex": "LaTeX (*.tex)"}
IMPORTS = (".md", ".markdown", ".txt", ".html", ".htm", ".docx", ".odt", ".rtf", ".ipynb")
#: id → nombre, para qué, título y texto de partida
TEMPLATES = {
    "blank": ("En blanco", "Una hoja vacía", "Documento nuevo", ""),
    "notes": ("Apuntes de clase", "Ideas, fórmulas, ejemplos y dudas", "Apuntes",
              "## Ideas principales\n\n- …\n\n## Fórmulas\n\n$$E = m c^2$$\n\n## Ejemplo\n\n…\n\n## Dudas\n\n- …"),
    "lab": ("Informe de laboratorio", "Objetivo, montaje, medidas y conclusiones", "Informe de laboratorio",
            "## Objetivo\n\n…\n\n## Material y montaje\n\n- …\n\n## Procedimiento\n\n1. …\n2. …\n\n## Resultados\n\n"
            "| Magnitud | Teoría | Medida |\n| --- | --- | --- |\n| … | … | … |\n\n## Conclusiones\n\n…"),
    "exam": ("Resumen para un examen", "Temario, fórmulas y errores típicos", "Resumen de examen",
             "## Temario\n\n- …\n\n## Fórmulas clave\n\n$$X(f) = \\int_{-\\infty}^{\\infty} x(t)\\, e^{-j 2 \\pi f t}\\, dt$$\n\n"
             "## Errores que suelo hacer\n\n- …"),
    "project": ("Memoria de proyecto", "Introducción, diseño, resultados y bibliografía", "Memoria del proyecto",
                "## Introducción\n\n…\n\n## Diseño\n\n…\n\n## Implementación\n\n```\n…\n```\n\n## Resultados\n\n…\n\n## Bibliografía\n\n1. …"),
}


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    subject_id: str
    changed: datetime | None
    version: int


def _blocks(nodes) -> list[A.Node]:
    """Las secciones, abiertas: en el texto solo hay títulos y bloques."""
    out = []
    for n in nodes:
        if n.kind == "section":
            title = A.section_title(n)
            out += ([A.heading(2, [A.text(title)])] if title else []) + _blocks(n.children)
        else:
            out.append(n)
    return out


class Sheet:
    """Un documento abierto. Cada trozo de texto recuerda los bloques de los que salió, y el que no se toca los conserva
    enteros: así una tabla con celdas unidas o una imagen con tamaño no se pierden al escribir en otro sitio."""

    def __init__(self, doc: A.Document) -> None:
        self.doc = replace(doc, children=tuple(_blocks(doc.children)))
        self._parts = [(render_markdown.render(replace(doc, children=(n,))).rstrip("\n"), (n,)) for n in self.doc.children]
        self.text = "\n\n".join(t for t, _ in self._parts)

    def write(self, text: str) -> None:
        if text == self.text:
            return
        parts, first, last, rest = self._parts, 0, len(self._parts), text
        while first < last and (rest == parts[first][0] or rest.startswith(parts[first][0] + "\n\n")):
            rest = rest[len(parts[first][0]) + 2:]
            first += 1
        while last > first and rest.endswith("\n\n" + parts[last - 1][0]):
            last -= 1
            rest = rest[:-len(parts[last][0]) - 2]
        while last > first and rest == parts[last - 1][0]:
            last, rest = last - 1, ""
        middle = [(rest, parse_markdown(rest).children)] if rest.strip() else []
        doc = replace(self.doc, children=tuple(n for _, nodes in [*parts[:first], *middle, *parts[last:]] for n in nodes))
        A.validate(doc)
        self.doc, self.text, self._parts = doc, text, [*parts[:first], *middle, *parts[last:]]

    def entitle(self, title: str) -> None:
        self.doc = replace(self.doc, meta=replace(self.doc.meta, title=" ".join(title.split())))

    def to_print(self) -> A.Document:
        """Con el título delante, si el texto no empieza ya por uno."""
        first = self.doc.children[0] if self.doc.children else None
        if not self.doc.meta.title or (first is not None and first.kind == "heading" and first.attrs["level"] == 1):
            return self.doc
        return replace(self.doc, children=(A.heading(1, [A.text(self.doc.meta.title)]), *self.doc.children))


class DocumentDesk:
    def __init__(self, core) -> None:
        self.core = core
        self.service, self.store = core.authoring, core.authoring_store

    # -- la lista ------------------------------------------------------------------------------
    def subject_of(self, doc_id: str) -> str:
        return next((x["target_id"] for x in self.store.links_of(doc_id) if x["target_kind"] == "subject"), "")

    def items(self) -> list[Item]:
        when = {r["resource_id"]: r["updated_at"] for r in self.store.recent(100_000)}
        out = []
        for doc_id in self.store.authored_ids():
            if (res := self.core.records.get(doc_id)) is not None:
                out.append(Item(doc_id, res.title or "Sin título", self.subject_of(doc_id),
                                datetime.fromisoformat(when[doc_id]) if when.get(doc_id) else None, res.current_version))
        return out

    def create(self, template: str, title: str = "", subject_id: str = "") -> str:
        if template not in TEMPLATES:
            raise FormError("Esa plantilla no existe")
        _name, _hint, own, body = TEMPLATES[template]
        return self._mint(parse_markdown(body), " ".join(title.split()) or own, subject_id, "generated", f"template:{template}")

    def _mint(self, doc: A.Document, title: str, subject_id: str, origin: str, note: str) -> str:
        doc = replace(doc, meta=replace(doc.meta, title=title, language="es"))
        doc_id = self.service._mint(doc, title, origin, "general", note)
        if subject_id:
            self.service.link(doc_id, "subject", subject_id)
        return doc_id

    def write_down(self, note: LabNote, doc_id: str = "", title: str = "", subject_id: str = "") -> str:
        """Lo de un laboratorio al final de ese documento, como borrador; sin documento, en uno nuevo."""
        nodes = blocks(note, lambda data: f"cas:{self.core.blobs.put_bytes(data)}")
        if doc_id:
            sheet, _draft = self.open(doc_id)
            doc = replace(sheet.doc, children=(*sheet.doc.children, *nodes))
            A.validate(doc)
            self.keep(doc_id, Sheet(doc))
            return doc_id
        title = " ".join(title.split()) or note.title
        doc = replace(parse_markdown(""), children=tuple(nodes[title == note.title:]))
        A.validate(doc)
        return self._mint(doc, title, subject_id, "generated", "lab")

    def bring(self, path: str | Path, subject_id: str = "") -> tuple[str, list[str]]:
        """Un fichero de fuera, como documento que se puede seguir escribiendo; y los avisos de lo que no se ha podido traer."""
        path = Path(path)
        if path.suffix.lower() not in IMPORTS:
            raise FormError(f"No se puede editar un fichero {path.suffix or 'sin extensión'}. Sirven: {', '.join(IMPORTS)}")
        if path.stat().st_size > MAX_FILE:
            raise FormError("El fichero pasa de 40 MB")
        data, warnings, put = path.read_bytes(), [], self.core.blobs.put_bytes
        if dispatch.handles(path.name):
            doc, warnings, *_ = dispatch.parse(data, path.name, put=put)
        elif path.suffix.lower() in (".html", ".htm"):
            from academic_core.documents.html_parser import parse_html
            doc = parse_html(data, put=put, filename=path.name)
        else:
            try:
                doc = parse_markdown(data.decode("utf-8-sig"), path.name)
            except UnicodeDecodeError:
                doc = parse_markdown(data.decode("cp1252", errors="replace"), path.name)
        return self._mint(doc, doc.meta.title or path.stem, subject_id, "manual", f"imported:{path.name}"), list(warnings)

    def forget(self, doc_id: str) -> None:
        """Fuera de «Documentos» y del buscador. El contenido sigue en la carpeta de datos."""
        self.service.cleanup_autosave(doc_id)
        self.store.forget(doc_id)
        self.core.fts.remove(doc_id)

    def put_in(self, doc_id: str, subject_id: str) -> None:
        old = self.subject_of(doc_id)
        if subject_id and subject_id != old:
            self.service.link(doc_id, "subject", subject_id)
        if old and subject_id != old:
            self.store.remove_link(doc_id, "subject", old)

    # -- un documento --------------------------------------------------------------------------
    def open(self, doc_id: str) -> tuple[Sheet, bool]:
        """El documento, y si trae cambios escritos que aún no son una versión."""
        if self.core.records.get(doc_id) is None or doc_id not in self.store.authored_ids():
            raise FormError("Ese documento ya no existe")
        saved = self.service.open(doc_id)
        try:
            draft = self.service.recover(doc_id)
        except (ValueError, KeyError, TypeError):     # borrador a medias: vale lo guardado
            draft = None
        if draft is not None and draft.doc != saved.doc:
            return Sheet(draft.doc), True
        return Sheet(saved.doc), False

    def keep(self, doc_id: str, sheet: Sheet) -> None:
        """El borrador: lo escrito no se pierde aunque no se haga una versión."""
        self.service.autosave(_State(sheet.doc), doc_id)

    def save(self, doc_id: str, sheet: Sheet) -> tuple[int, bool]:
        """La versión que queda, y si es nueva."""
        wanted(sheet.doc.meta.title, "el título")
        report = self.service.save(_State(sheet.doc), doc_id)
        self.service.cleanup_autosave(doc_id)
        return report.version, report.outcome == "saved"

    def versions(self, doc_id: str) -> list[tuple[int, datetime]]:
        """De la más nueva a la más vieja."""
        return [(v.version, datetime.fromisoformat(v.provenance.imported_at)) for v in reversed(self.core.records.get(doc_id).versions)]

    def version(self, doc_id: str, number: int) -> Sheet:
        doc, *_ = self.service.documents.load_ast(doc_id, number)
        return Sheet(doc)

    def problems(self, sheet: Sheet) -> list[str]:
        from academic_core.documents.validate import validate_document
        return list(dict.fromkeys(_SAID[i.code] for i in validate_document(sheet.doc, self.core.blobs.exists) if i.code in _SAID))

    def picture(self, path: str | Path) -> str:
        """El Markdown que pone esa imagen en el texto."""
        path = Path(path)
        if path.stat().st_size > MAX_FILE:
            raise FormError("La imagen pasa de 40 MB")
        data = path.read_bytes()
        if export.image_type(data) is None:
            raise FormError("Solo se pueden poner imágenes PNG, JPG o GIF")
        name = re.sub(r"[\[\]]", "", path.stem)
        return f"![{name}](cas:{self.core.blobs.put_bytes(data)})"

    def image(self, ref: str) -> bytes | None:
        return self.core.documents.image_bytes(ref)

    def export(self, sheet: Sheet, kind: str) -> bytes:
        doc = sheet.to_print()
        if kind == "html":
            return export.standalone_html(doc, self.image).encode()
        if kind == "docx":
            return render_docx.render(doc, self.image)
        if kind == "tex":
            return export.standalone_latex(doc).encode()
        if kind == "md":
            return re.sub(r"\]\((cas:[0-9a-f]{64})\)", self._embed, render_markdown.render(doc)).encode()
        raise FormError("Ese formato no se puede exportar")

    def _embed(self, m: re.Match) -> str:
        data = self.image(m.group(1))
        kind = export.image_type(data) if data else None
        return f"](data:{kind[1]};base64,{base64.b64encode(data).decode()})" if kind else m.group(0)


class _State:
    """Lo que ``AuthoringService`` necesita de un documento en edición."""

    def __init__(self, doc: A.Document) -> None:
        self.doc = doc

    def mark_clean(self) -> None:
        pass


#: lo que se le dice al que escribe; lo demás de ``validate_document`` son cosas internas
_SAID = {
    "link_empty": "Hay un enlace sin dirección.", "link_unsafe": "Hay un enlace que no es seguro: no se exporta.",
    "link_shape": "Hay un enlace con una dirección rara.", "image_ref": "Hay una imagen mal escrita.",
    "image_missing": "Falta el fichero de una imagen.", "image_empty": "Hay una imagen sin fichero.",
    "equation_empty": "Hay una fórmula vacía.", "equation_braces": "En una fórmula no cuadran las llaves { }.",
    "headings": "Un título baja más de un nivel de golpe.", "oversize": "El documento es demasiado grande.",
}

__all__ = ["DocumentDesk", "FORMATS", "IMPORTS", "Item", "Sheet", "TEMPLATES"]
