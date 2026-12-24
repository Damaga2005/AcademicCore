# SPDX-License-Identifier: MIT
"""«Documentos» (``desk`` en QML): escribir apuntes e informes propios. La lógica está en ``application/document_desk.py``."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Property, QObject, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtWidgets import QFileDialog

from academic_core.application.document_desk import FORMATS, IMPORTS, TEMPLATES, DocumentDesk, Sheet
from academic_core.application.forms import FormError
from academic_core.application.palette import fold

from .save_file import save
from .document_pages import WIDTH, DocumentPages
from .qml_subjects import DataBridge

WAIT_MS = 600   # desde la última tecla hasta guardar el borrador y volver a paginar


def moment(when) -> str:
    return when.astimezone().strftime("%d/%m/%Y %H:%M") if when else ""


class DocumentsBridge(DataBridge):
    changed = Signal()   # la lista
    sheetChanged = Signal()   # el documento abierto, menos su texto
    loaded = Signal()    # el texto ha cambiado sin teclear: hay que volver a ponerlo
    shown = Signal()     # las páginas

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._desk: DocumentDesk | None = None
        self._items, self._subjects = [], []
        self._query, self._only = "", ""
        self._id, self._sheet, self._draft, self._subject, self._version = "", None, False, "", 0
        self._pages: DocumentPages | None = None
        self._rev = 0
        self._typed: str | None = None
        self._timer = QTimer(self, singleShot=True, interval=WAIT_MS)
        self._timer.timeout.connect(self.flush)
        nav.asked.connect(self._asked)

    def _asked(self, where: str, what: str) -> None:
        if where == "learn/documents":
            self.load()
            self.openDocument(what)

    # -- la lista ------------------------------------------------------------------------------------
    @Slot()
    def load(self) -> None:
        self.flush()
        self.refresh()

    def refresh(self) -> None:
        if self.core is None:
            return
        try:
            self._desk = self._desk or DocumentDesk(self.core)
            self._items = self._desk.items()
            self._subjects = sorted(self.core.academic.all_subjects(), key=lambda s: (s.state != "cursando", s.name))
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
        self.changed.emit()

    def _name_of(self, subject_id: str) -> str:
        return next((s.name for s in self._subjects if s.stable_id == subject_id), "")

    @Property("QVariantList", notify=changed)
    def rows(self) -> list[dict]:
        words = fold(self._query).split()
        return [{"id": i.id, "title": i.title, "subject": self._name_of(i.subject_id), "when": moment(i.changed),
                 "version": i.version} for i in self._items
                if self._only in ("", i.subject_id) and all(w in fold(f"{i.title} {self._name_of(i.subject_id)}") for w in words)]

    @Property(int, notify=changed)
    def total(self) -> int:
        return len(self._items)

    @Property("QVariantList", notify=changed)
    def subjects(self) -> list[dict]:
        return [{"id": "", "name": "Sin asignatura"}, *({"id": s.stable_id, "name": s.name} for s in self._subjects)]

    @Property("QVariantList", notify=changed)
    def filters(self) -> list[dict]:
        used = {i.subject_id for i in self._items}
        return [{"id": "", "name": "Todas las asignaturas"}, *({"id": s.stable_id, "name": s.name} for s in self._subjects if s.stable_id in used)]

    @Property(str, notify=changed)
    def only(self) -> str:
        return self._only

    @Slot(str)
    def setOnly(self, subject_id: str) -> None:
        self._only = subject_id
        self.changed.emit()

    @Slot(str)
    def search(self, text: str) -> None:
        self._query = text
        self.changed.emit()

    @Property("QVariantList", constant=True)
    def templates(self) -> list[dict]:
        return [{"id": k, "name": name, "hint": hint, "title": title} for k, (name, hint, title, _body) in TEMPLATES.items()]

    @Property("QVariantList", constant=True)
    def formats(self) -> list[dict]:
        return [{"id": k, "name": v} for k, v in FORMATS.items()]

    @Slot(str, str, str, result=bool)
    def create(self, template: str, title: str, subject_id: str) -> bool:
        made = []
        if ok := self._desk is not None and self._try(lambda: made.append(self._desk.create(template, title, subject_id))):
            self.openDocument(made[0])
        return ok

    def write_down(self, note, doc_id: str = "", title: str = "", subject_id: str = "") -> str:
        """Lo de un laboratorio, a un documento. Si está abierto, lo escrito sin guardar va por delante."""
        self.clearError()
        self.flush()
        if self._error is not None:             # si no, al volver a abrirlo se perdería
            raise FormError("Lo que tienes escrito en el documento abierto no se ha podido guardar: revísalo antes")
        self.refresh()
        if self._desk is None:
            raise FormError("No se puede abrir tus documentos")
        made = self._desk.write_down(note, doc_id, title, subject_id)
        if made == self._id:
            self.openDocument(made)
        self.refresh()
        return made

    @Slot()
    def bring(self) -> None:
        kinds = " ".join(f"*{x}" for x in IMPORTS)
        path, _filter = QFileDialog.getOpenFileName(None, "Traer un fichero", "", f"Textos ({kinds});;Todos (*)")
        if path:
            self.bring_file(path)

    def bring_file(self, path: str) -> None:
        got = []
        if self._told(lambda: got.append(self._desk.bring(path, self._only))):
            self.refresh()
            doc_id, warnings = got[0]
            self.openDocument(doc_id)
            self.said.emit(f"Traído con avisos: {'; '.join(warnings[:2])}" if warnings else f"Traído {Path(path).name}. El fichero de origen no se toca.")

    @Slot(str)
    def remove(self, doc_id: str) -> None:
        if doc_id == self._id:
            self._timer.stop()
            self._leave()
        self._told(lambda: self._desk.forget(doc_id), "Documento quitado")
        self.refresh()

    # -- el documento abierto ------------------------------------------------------------------------
    @Slot(str)
    def openDocument(self, doc_id: str) -> None:
        self.flush()
        if self._desk is None:
            return
        got = []
        if self._told(lambda: got.append(self._desk.open(doc_id))):
            self._id = doc_id
            self._subject = self._desk.subject_of(doc_id)
            self._put(*got[0])
        else:
            self._leave()

    def _put(self, sheet: Sheet, draft: bool) -> None:
        self._sheet, self._draft, self._typed = sheet, draft, None
        self._version = self.core.records.get(self._id).current_version
        self._paginate()
        self.sheetChanged.emit()
        self.loaded.emit()

    def _leave(self) -> None:
        self._id, self._sheet, self._pages, self._typed = "", None, None, None
        self.sheetChanged.emit()
        self.shown.emit()

    @Slot()
    def close(self) -> None:
        self.flush()
        self._leave()
        self.refresh()

    def _paginate(self) -> None:
        try:
            self._pages = DocumentPages(self._sheet.to_print(), self._desk.image)
        except Exception as exc:  # frontera con la interfaz: el texto sigue ahí aunque no se pueda dibujar
            self._pages = None
            self._show(exc)
        self._rev += 1
        self.shown.emit()

    @Property(bool, notify=sheetChanged)
    def opened(self) -> bool:
        return self._sheet is not None

    @Property(str, notify=loaded)
    def text(self) -> str:
        return self._sheet.text if self._sheet else ""

    @Property(str, notify=sheetChanged)
    def title(self) -> str:
        return self._sheet.doc.meta.title if self._sheet else ""

    @Property(str, notify=sheetChanged)
    def subject(self) -> str:
        return self._subject

    @Property(bool, notify=sheetChanged)
    def draft(self) -> bool:
        return self._draft

    @Property(str, notify=sheetChanged)
    def status(self) -> str:
        if self._sheet is None:
            return ""
        return "Borrador guardado · sin versión nueva" if self._draft else f"Versión {self._version}"

    @Slot(str)
    def type(self, text: str) -> None:
        if self._sheet is not None and text != (self._sheet.text if self._typed is None else self._typed):
            self._typed = text
            self._timer.start()

    @Slot(str)
    def typeTitle(self, text: str) -> None:
        if self._sheet is not None and " ".join(text.split()) != self._sheet.doc.meta.title:
            self._sheet.entitle(text)
            self._draft = True
            self._timer.start()

    @Slot()
    def flush(self) -> None:
        """Deja en el borrador lo tecleado."""
        if not self._timer.isActive() and self.sender() is not self._timer:
            return
        self._timer.stop()
        if self._sheet is None:
            return
        try:
            if self._typed is not None:
                self._sheet.write(self._typed)
                self._typed = None
            self._desk.keep(self._id, self._sheet)
            self._draft = True
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            self.said.emit(f"No se ha podido guardar el borrador. {self.errorMessage}".strip())
        self._paginate()
        self.sheetChanged.emit()

    @Slot()
    def save(self) -> None:
        self.flush()
        got = []
        if self._sheet is not None and self._told(lambda: got.append(self._desk.save(self._id, self._sheet))):
            (self._version, new), self._draft = got[0], False
            self.said.emit(f"Guardada la versión {self._version}" if new else "No hay cambios desde la última versión")
            self.sheetChanged.emit()
            self.refresh()

    @Slot(str)
    def setSubject(self, subject_id: str) -> None:
        if self._told(lambda: self._desk.put_in(self._id, subject_id)):
            self._subject = subject_id
        self.sheetChanged.emit()
        self.refresh()

    @Property("QVariantList", notify=sheetChanged)
    def versions(self) -> list[dict]:
        if self._sheet is None:
            return []
        return [{"number": n, "when": moment(when), "current": n == self._version} for n, when in self._desk.versions(self._id)]

    @Slot(int)
    def restore(self, number: int) -> None:
        """Pone el texto de esa versión como borrador; lo que hubiera se guarda antes como versión para no perderlo."""
        self.flush()
        got = []

        def work():
            old = self._desk.version(self._id, number)
            if self._draft:
                if not self._sheet.doc.meta.title:
                    self._sheet.entitle("Sin título")
                self._desk.save(self._id, self._sheet)
            self._desk.keep(self._id, old)
            got.append(old)
        if self._sheet is not None and self._told(work, f"Recuperado el texto de la versión {number}. Guárdalo para que sea la nueva."):
            self._put(got[0], True)
            self.refresh()

    @Property("QVariantList", notify=shown)
    def problems(self) -> list[str]:
        return self._desk.problems(self._sheet) if self._sheet else []

    @Slot(result=str)
    def pickPicture(self) -> str:
        path, _filter = QFileDialog.getOpenFileName(None, "Poner una imagen", "", "Imágenes (*.png *.jpg *.jpeg *.gif)")
        return self.picture(path) if path else ""

    def picture(self, path: str) -> str:
        got = []
        return got[0] if self._told(lambda: got.append(self._desk.picture(path))) else ""

    # -- páginas y ficheros --------------------------------------------------------------------------
    @Property(int, notify=shown)
    def pageCount(self) -> int:
        return self._pages.count if self._pages else 0

    @Property(int, notify=shown)
    def rev(self) -> int:
        return self._rev

    def page_image(self, index: int, width: int) -> QImage:
        return self._pages.image(index, width)

    @Slot(str)
    def export(self, kind: str) -> None:
        self.flush()
        if self._sheet is None:
            return
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", self._sheet.doc.meta.title).strip(" .")[:80] or "documento"
        path, _filter = QFileDialog.getSaveFileName(None, "Exportar el documento", f"{name}.{kind}", FORMATS[kind])
        if path:
            self.export_to(path, kind)

    def export_to(self, path: str, kind: str) -> None:
        def work():
            if kind == "pdf" and self._pages is None:
                raise FormError("No se ha podido componer el documento en páginas")
            data = self._pages.pdf() if kind == "pdf" else self._desk.export(self._sheet, kind)
            save(path, data)
        self._told(work, f"Guardado {Path(path).name}")

    def _told(self, fn, said: str = "") -> bool:
        """Hace algo sin formulario delante: el motivo, si no sale, va en un aviso."""
        self.clearError()
        try:
            fn()
        except FormError as exc:
            self.said.emit(str(exc))
            return False
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            self.said.emit(self.errorMessage)
            return False
        if said:
            self.said.emit(said)
        return True


class DocumentPictures(QQuickImageProvider):
    """``image://desk/<página>/<revisión>``."""

    def __init__(self, desk: DocumentsBridge) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.desk = desk

    def requestImage(self, address: str, size: QSize, wanted: QSize) -> QImage:  # noqa: N802 - Qt override
        try:
            image = self.desk.page_image(int(address.split("/")[0]), wanted.width() if wanted.width() > 0 else WIDTH)
        except Exception:  # noqa: BLE001 - esa página ya no existe: se queda el hueco
            image = QImage(1, 1, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image


__all__ = ["DocumentPictures", "DocumentsBridge"]
